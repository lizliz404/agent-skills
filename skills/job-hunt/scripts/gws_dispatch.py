#!/usr/bin/env python3
"""人类视角直投与防风控 gws 发信脚本（job-hunt v6.0，纯 stdlib）。

输入 JSON 任务列表（to, subject, body, 可选 attach / company / role / cc / bcc / from / html），
默认 --dry-run；显式传 --draft 或 --send 才调用 gws CLI 执行。

硬门禁与防风控:
  1. NDA / 隐私敏感词检查（--forbidden / --forbidden-file），命中立即全批阻断（exit 2）
  2. 附件存在性与大小校验（<= 25MB）
  3. 批内收件人去重 + 补发前查 gws `in:sent` 防重复发送
  4. 发前 DNS MX 预检（默认开启，自动跳过 NXDOMAIN 假域名）
  5. 消费级 Gmail 防 5.7.1 风控：默认 --batch-size 8、随机间隔 15-30s、
     遇到 5.7.1 / Message blocked 或连续错误 2 次立即熔断停手（exit 3）
  6. 自动将每封的 Gmail Message ID 落盘为 Markdown 回执日志

退出码:
  0  完成（含全部跳过或 dry-run 预览）
  1  参数 / 输入文件 / 依赖错误
  2  安全门禁拦截（NDA 敏感词命中或任务校验失败）
  3  触发熔断器（5.7.1 风控拦截或连续错误达到阈值）
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
import random
import subprocess
import sys
import time
from typing import Any, Callable

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_targets_mx import verify_domains  # noqa: E402

MAX_ATTACH_BYTES = 25 * 1024 * 1024
RATE_BLOCK_MARKERS = (
    "5.7.1",
    "message blocked",
    "message rejected",
    "sending limits",
    "unusual rate",
    "answer/69585",
    "rate limit",
    "too many requests",
)


def parse_gws_json(raw: str) -> Any:
    """解析 gws 输出，兼容前置提示行（如 keyring 提示）。"""
    text = (raw or "").strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        for idx, ch in enumerate(text):
            if ch in "{[":
                try:
                    return json.loads(text[idx:])
                except json.JSONDecodeError:
                    continue
        raise


def default_gws_runner(cmd: list[str], *, timeout: float = 60.0) -> tuple[int, str, str]:
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def load_tasks(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        items = data.get("tasks") if "tasks" in data else data.get("items")
        if not isinstance(items, list):
            raise ValueError("JSON 对象需包含 tasks 或 items 数组")
    else:
        raise ValueError("任务文件根结构必须是数组或包含 tasks/items 的对象")
    return [dict(x) for x in items]


def load_forbidden_terms(
    raw_terms: list[str] | None = None,
    forbidden_file: str = "",
) -> list[str]:
    terms: list[str] = []
    for chunk in raw_terms or []:
        for part in chunk.split(","):
            t = part.strip()
            if t:
                terms.append(t)
    if forbidden_file:
        with open(os.path.expanduser(forbidden_file), encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if s and not s.startswith("#"):
                    terms.append(s)
    return list(dict.fromkeys(terms))


def _normalize_attachments(raw: Any) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [str(x) for x in raw if str(x).strip()]
    raise ValueError(f"非法 attach 字段类型: {type(raw).__name__}")


def validate_tasks_and_nda(
    tasks: list[dict[str, Any]],
    forbidden_terms: list[str],
) -> list[str]:
    """校验任务必填字段、附件可读性、以及 NDA/敏感词。返回错误列表。"""
    errors: list[str] = []
    for idx, task in enumerate(tasks, start=1):
        to = str(task.get("to") or "").strip()
        subject = str(task.get("subject") or "").strip()
        body = str(task.get("body") or "").strip()
        if not to or "@" not in to:
            errors.append(f"任务 #{idx}: 缺少合法收件邮箱 to={to!r}")
        if not subject:
            errors.append(f"任务 #{idx} ({to}): subject 为空")
        if not body:
            errors.append(f"任务 #{idx} ({to}): body 为空")

        try:
            attaches = _normalize_attachments(task.get("attach"))
        except ValueError as exc:
            errors.append(f"任务 #{idx} ({to}): {exc}")
            attaches = []

        total_size = 0
        for path in attaches:
            expanded = os.path.expanduser(path)
            if not os.path.isfile(expanded):
                errors.append(f"任务 #{idx} ({to}): 附件不存在 {path}")
            else:
                total_size += os.path.getsize(expanded)
        if total_size > MAX_ATTACH_BYTES:
            errors.append(
                f"任务 #{idx} ({to}): 附件总大小 {total_size} 字节超过 25MB 上限"
            )

        haystack = "\n".join(
            [subject, body, *(os.path.basename(p) for p in attaches)]
        ).lower()
        for term in forbidden_terms:
            if term.lower() in haystack:
                errors.append(
                    f"任务 #{idx} ({to}): 命中 NDA/敏感词 {term!r}"
                )
    return errors


def is_rate_block_output(text: str) -> bool:
    low = (text or "").lower()
    return any(marker in low for marker in RATE_BLOCK_MARKERS)


def build_gws_send_cmd(
    task: dict[str, Any],
    *,
    mode: str,
) -> list[str]:
    cmd = [
        "gws",
        "gmail",
        "+send",
        "--to",
        str(task["to"]).strip(),
        "--subject",
        str(task["subject"]).strip(),
        "--body",
        str(task["body"]),
        "--format",
        "json",
    ]
    if task.get("cc"):
        cmd.extend(["--cc", str(task["cc"]).strip()])
    if task.get("bcc"):
        cmd.extend(["--bcc", str(task["bcc"]).strip()])
    from_addr = task.get("from") or task.get("from_addr")
    if from_addr:
        cmd.extend(["--from", str(from_addr).strip()])
    if task.get("html"):
        cmd.append("--html")
    for att in _normalize_attachments(task.get("attach")):
        cmd.extend(["-a", os.path.expanduser(att)])
    if mode == "draft":
        cmd.append("--draft")
    elif mode == "dry-run":
        cmd.append("--dry-run")
    return cmd


def check_already_sent(
    email: str,
    *,
    runner: Callable[[list[str]], tuple[int, str, str]],
) -> tuple[bool, list[str], str | None]:
    """查询 Gmail in:sent 是否已发过该收件人，返回 (already_sent, message_ids, error)。"""
    cmd = [
        "gws",
        "gmail",
        "+triage",
        "--query",
        f"in:sent to:{email}",
        "--max",
        "5",
        "--format",
        "json",
    ]
    rc, out, err = runner(cmd)
    if rc != 0:
        return False, [], (err or out or f"exit {rc}").strip()
    try:
        payload = parse_gws_json(out)
    except json.JSONDecodeError as exc:
        return False, [], f"解析 in:sent JSON 失败: {exc}"
    msgs = payload.get("messages") or []
    ids = [str(m.get("id")) for m in msgs if m.get("id")]
    return bool(ids), ids, None


def extract_message_id(stdout: str) -> tuple[str, str]:
    try:
        payload = parse_gws_json(stdout)
    except json.JSONDecodeError:
        return "", ""
    if not isinstance(payload, dict):
        return "", ""
    msg_id = str(payload.get("id") or "")
    thread_id = str(payload.get("threadId") or "")
    if not msg_id and isinstance(payload.get("message"), dict):
        msg_id = str(payload["message"].get("id") or "")
        thread_id = str(payload["message"].get("threadId") or thread_id)
    return msg_id, thread_id


def format_receipt_markdown(report: dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        f"# gws 发信回执日志（{report['timestamp']} · 模式: {report['mode']}）",
        "",
        (
            f"- 总任务：{s['total']} · 已执行：{s['executed']} · Dry-Run：{s['dry_run']} · "
            f"跳过：{s['skipped']} · 延后(批次上限)：{s['deferred']} · "
            f"失败：{s['failed']} · 熔断触发：{'是' if report['circuit_breaker_tripped'] else '否'}"
        ),
        "",
        "| # | 公司 | 收件邮箱 | 状态 | Gmail Message ID | 时间 | 说明 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in report["results"]:
        msg_id = f"`{r['message_id']}`" if r.get("message_id") else "-"
        company = (r.get("company") or "-").replace("|", "\\|")
        note = (r.get("note") or "-").replace("|", "\\|")
        lines.append(
            f"| {r['index']} | {company} | `{r['to']}` | {r['status']} | {msg_id} | {r.get('at', '-')} | {note} |"
        )
    return "\n".join(lines) + "\n"


def write_receipt_log(path: str, report: dict[str, Any], *, append: bool = False) -> None:
    expanded = os.path.expanduser(path)
    parent = os.path.dirname(expanded)
    if parent:
        os.makedirs(parent, exist_ok=True)
    md = format_receipt_markdown(report)
    if append and os.path.isfile(expanded):
        with open(expanded, "a", encoding="utf-8") as fh:
            fh.write("\n---\n\n" + md)
    else:
        with open(expanded, "w", encoding="utf-8") as fh:
            fh.write(md)


def probe_async_mailer_daemon(
    known_bounce_ids: set[str],
    *,
    runner: Callable[[list[str]], tuple[int, str, str]],
) -> tuple[bool, str, set[str]]:
    """查询收件箱新增的 mailer-daemon 异步退信，命中 5.7.1 / 发信限额则返回 True。"""
    params = json.dumps({"userId": "me", "q": "from:mailer-daemon newer_than:1h", "maxResults": 5})
    rc, out, _ = runner(["gws", "gmail", "users", "messages", "list", "--params", params])
    if rc != 0:
        return False, "", known_bounce_ids
    payload = parse_gws_json(out)
    msgs = payload.get("messages") if isinstance(payload, dict) else None
    if not isinstance(msgs, list):
        return False, "", known_bounce_ids
    updated = set(known_bounce_ids)
    for m in msgs:
        mid = str(m.get("id") or "")
        if not mid or mid in known_bounce_ids:
            continue
        updated.add(mid)
        gparams = json.dumps({"userId": "me", "id": mid, "format": "metadata"})
        grc, gout, _ = runner(["gws", "gmail", "users", "messages", "get", "--params", gparams])
        if grc != 0:
            continue
        detail = parse_gws_json(gout)
        snippet = str((detail or {}).get("snippet") or "")
        lower = snippet.lower()
        if is_rate_block_output(snippet) or "reached a limit for sending mail" in lower or "limit for sending" in lower:
            return True, snippet[:180], updated
    return False, "", updated


def dispatch_tasks(
    tasks: list[dict[str, Any]],
    *,
    mode: str = "dry-run",
    forbidden_terms: list[str] | None = None,
    check_mx: bool = True,
    strict_mx: bool = False,
    check_sent: bool | None = None,
    check_async_bounce: bool = False,
    async_bounce_wait: float = 5.0,
    batch_size: int = 8,
    min_delay: float = 15.0,
    max_delay: float = 30.0,
    max_consecutive_errors: int = 2,
    runner: Callable[[list[str]], tuple[int, str, str]] | None = None,
    mx_resolver: Callable[[list[str]], dict[str, dict[str, Any]]] | None = None,
    sleeper: Callable[[float], None] = time.sleep,
    rng: Callable[[float, float], float] = random.uniform,
) -> tuple[int, dict[str, Any]]:
    """执行硬门禁校验与受控发信，返回 (exit_code, report)。"""
    if mode not in ("dry-run", "draft", "send"):
        raise ValueError(f"非法模式: {mode}")
    if batch_size < 1:
        raise ValueError("batch_size 必须 >= 1")
    if min_delay < 0 or max_delay < min_delay:
        raise ValueError("要求 0 <= min_delay <= max_delay")

    gws_run = runner or default_gws_runner
    do_check_sent = (mode in ("send", "draft")) if check_sent is None else check_sent
    terms = forbidden_terms or []

    # 1. 硬门禁: 字段 / 附件 / NDA 敏感词
    validation_errors = validate_tasks_and_nda(tasks, terms)
    if validation_errors:
        return 2, {
            "mode": mode,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "validation_errors": validation_errors,
            "circuit_breaker_tripped": False,
            "summary": {
                "total": len(tasks),
                "executed": 0,
                "dry_run": 0,
                "skipped": 0,
                "deferred": 0,
                "failed": len(validation_errors),
            },
            "results": [],
        }

    # 2. 预计算域名 MX 状态
    domain_status: dict[str, dict[str, Any]] = {}
    if check_mx and tasks:
        domains = [str(t["to"]).strip().lower().rsplit("@", 1)[1] for t in tasks]
        domain_status = mx_resolver(domains) if mx_resolver else verify_domains(domains)

    # 3. 去重与逐条分发
    seen_recipients: set[str] = set()
    known_bounce_ids: set[str] = set()
    if mode == "send" and check_async_bounce:
        _, _, known_bounce_ids = probe_async_mailer_daemon(set(), runner=gws_run)
    results: list[dict[str, Any]] = []
    sent_count = 0
    consecutive_errors = 0
    tripped = False
    trip_reason = ""
    counts = {"executed": 0, "dry_run": 0, "skipped": 0, "deferred": 0, "failed": 0}

    for idx, task in enumerate(tasks, start=1):
        to = str(task["to"]).strip()
        norm_to = to.lower()
        domain = norm_to.rsplit("@", 1)[1]
        company = str(task.get("company") or "")
        now_str = datetime.now().strftime("%H:%M:%S")

        if tripped:
            counts["skipped"] += 1
            results.append(
                {
                    "index": idx,
                    "company": company,
                    "to": to,
                    "status": "ABORTED_CIRCUIT_BREAKER",
                    "message_id": "",
                    "at": now_str,
                    "note": trip_reason,
                }
            )
            continue

        if norm_to in seen_recipients:
            counts["skipped"] += 1
            results.append(
                {
                    "index": idx,
                    "company": company,
                    "to": to,
                    "status": "SKIP_DUPLICATE_IN_BATCH",
                    "message_id": "",
                    "at": now_str,
                    "note": "本批次重复收件人",
                }
            )
            continue
        seen_recipients.add(norm_to)

        if check_mx:
            dinfo = domain_status.get(domain, {})
            mxs = dinfo.get("status")
            if mxs == "NXDOMAIN":
                counts["skipped"] += 1
                results.append(
                    {
                        "index": idx,
                        "company": company,
                        "to": to,
                        "status": "SKIP_NXDOMAIN",
                        "message_id": "",
                        "at": now_str,
                        "note": f"域名 {domain} DNS 不存在 (NXDOMAIN)",
                    }
                )
                continue
            if strict_mx and mxs in ("NO_MX", "ERROR"):
                counts["skipped"] += 1
                results.append(
                    {
                        "index": idx,
                        "company": company,
                        "to": to,
                        "status": f"SKIP_{mxs}",
                        "message_id": "",
                        "at": now_str,
                        "note": dinfo.get("error") or f"strict-mx 拦截 ({mxs})",
                    }
                )
                continue

        if do_check_sent:
            already, existing_ids, check_err = check_already_sent(to, runner=gws_run)
            if check_err:
                counts["failed"] += 1
                consecutive_errors += 1
                results.append(
                    {
                        "index": idx,
                        "company": company,
                        "to": to,
                        "status": "ERROR_CHECK_SENT",
                        "message_id": "",
                        "at": now_str,
                        "note": check_err[:160],
                    }
                )
                if consecutive_errors >= max_consecutive_errors:
                    tripped = True
                    trip_reason = f"连续错误 {consecutive_errors} 次，触发熔断"
                continue
            if already:
                counts["skipped"] += 1
                results.append(
                    {
                        "index": idx,
                        "company": company,
                        "to": to,
                        "status": "SKIP_ALREADY_SENT",
                        "message_id": existing_ids[0],
                        "at": now_str,
                        "note": f"in:sent 已有记录 ({', '.join(existing_ids[:2])})",
                    }
                )
                continue

        if sent_count >= batch_size:
            counts["deferred"] += 1
            results.append(
                {
                    "index": idx,
                    "company": company,
                    "to": to,
                    "status": "DEFERRED_BATCH_LIMIT",
                    "message_id": "",
                    "at": now_str,
                    "note": f"超过单批上限 {batch_size}，留待下一批冷却后发送",
                }
            )
            continue

        if mode == "dry-run":
            sent_count += 1
            counts["dry_run"] += 1
            cmd = build_gws_send_cmd(task, mode="dry-run")
            results.append(
                {
                    "index": idx,
                    "company": company,
                    "to": to,
                    "status": "DRY_RUN_READY",
                    "message_id": "",
                    "at": now_str,
                    "note": "MX/去重/NDA 门禁通过",
                    "command": cmd,
                }
            )
            continue

        # 真实 send / draft 前的防风控随机抖动间隔（第一封不等待）
        if sent_count > 0 and max_delay > 0:
            delay = rng(min_delay, max_delay)
            if delay > 0:
                sleeper(delay)

        cmd = build_gws_send_cmd(task, mode=mode)
        rc, out, err = gws_run(cmd)
        combined = f"{out}\n{err}".strip()

        if is_rate_block_output(combined):
            counts["failed"] += 1
            tripped = True
            trip_reason = "检测到 Gmail 5.7.1 / 风控拦截，立即熔断停手"
            results.append(
                {
                    "index": idx,
                    "company": company,
                    "to": to,
                    "status": "CIRCUIT_BREAKER_571",
                    "message_id": "",
                    "at": now_str,
                    "note": combined[:180],
                }
            )
            continue

        if rc != 0:
            counts["failed"] += 1
            consecutive_errors += 1
            results.append(
                {
                    "index": idx,
                    "company": company,
                    "to": to,
                    "status": "ERROR_SEND",
                    "message_id": "",
                    "at": now_str,
                    "note": (err or out or f"exit {rc}").strip()[:180],
                }
            )
            if consecutive_errors >= max_consecutive_errors:
                tripped = True
                trip_reason = f"连续发送失败 {consecutive_errors} 次，触发熔断"
            continue

        consecutive_errors = 0
        sent_count += 1
        counts["executed"] += 1
        msg_id, thread_id = extract_message_id(out)
        row = {
            "index": idx,
            "company": company,
            "to": to,
            "status": "DRAFT_SAVED" if mode == "draft" else "SENT_OK",
            "message_id": msg_id,
            "thread_id": thread_id,
            "at": datetime.now().strftime("%H:%M:%S"),
            "note": "已存草稿" if mode == "draft" else "gws 发送成功",
        }
        if mode == "send" and check_async_bounce:
            if async_bounce_wait > 0:
                sleeper(async_bounce_wait)
            blocked, bounce_snip, known_bounce_ids = probe_async_mailer_daemon(
                known_bounce_ids, runner=gws_run
            )
            if blocked:
                counts["executed"] -= 1
                counts["failed"] += 1
                tripped = True
                trip_reason = "收件箱检测到 Gmail 异步退信（5.7.1 / 发信限额），立即熔断停手"
                row["status"] = "ASYNC_BOUNCE_RATE_LOCK"
                row["note"] = bounce_snip
        results.append(row)

    report = {
        "mode": mode,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "validation_errors": [],
        "circuit_breaker_tripped": tripped,
        "trip_reason": trip_reason,
        "summary": {
            "total": len(tasks),
            **counts,
        },
        "results": results,
    }
    return (3 if tripped else 0), report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="人类视角直投与防风控 gws 发信脚本（默认 dry-run）"
    )
    ap.add_argument("--tasks", required=True, help="JSON 任务文件路径")
    ap.add_argument("--dry-run", action="store_true", help="仅校验与预览，不实际发信（默认行为）")
    ap.add_argument("--draft", action="store_true", help="写入 Gmail 草稿箱（需显式指定）")
    ap.add_argument("--send", action="store_true", help="实际发送邮件（需显式指定）")
    ap.add_argument("--forbidden", action="append", default=[], help="NDA/隐私敏感词（逗号分隔，可多次传）")
    ap.add_argument("--forbidden-file", default="", help="敏感词文件（每行一个词）")
    ap.add_argument("--no-check-mx", action="store_true", help="跳过发前 DNS MX 预检")
    ap.add_argument("--strict-mx", action="store_true", help="除 NXDOMAIN 外，也跳过 NO_MX / ERROR")
    ap.add_argument("--check-sent", dest="check_sent", action="store_true", default=None, help="强制查 gws in:sent 去重")
    ap.add_argument("--no-check-sent", dest="check_sent", action="store_false", help="跳过 gws in:sent 去重")
    ap.add_argument("--no-check-async-bounce", action="store_true", help="关闭发后收件箱 mailer-daemon 异步限额退信探针")
    ap.add_argument("--async-bounce-wait", type=float, default=5.0, help="发后等待异步退信探针秒数（默认 5）")
    ap.add_argument("--batch-size", type=int, default=8, help="单批最多发送/存草稿数（默认 8）")
    ap.add_argument("--min-delay", type=float, default=15.0, help="每封最小随机间隔秒（默认 15）")
    ap.add_argument("--max-delay", type=float, default=30.0, help="每封最大随机间隔秒（默认 30）")
    ap.add_argument("--max-consecutive-errors", type=int, default=2, help="连续错误熔断阈值（默认 2）")
    ap.add_argument("--log-out", default=None, help="Markdown 回执日志路径（send/draft 默认 sent-log-YYYY-MM-DD.md；传 '' 禁用）")
    ap.add_argument("--append-log", action="store_true", help="追加到已有回执日志")
    ap.add_argument("--json", action="store_true", help="输出结构化 JSON")
    args = ap.parse_args(argv)

    if args.dry_run or (not args.send and not args.draft):
        mode = "dry-run"
    elif args.draft:
        mode = "draft"
    else:
        mode = "send"

    try:
        tasks = load_tasks(args.tasks)
        terms = load_forbidden_terms(args.forbidden, args.forbidden_file)
        code, report = dispatch_tasks(
            tasks,
            mode=mode,
            forbidden_terms=terms,
            check_mx=not args.no_check_mx,
            strict_mx=args.strict_mx,
            check_sent=args.check_sent,
            check_async_bounce=(mode == "send" and not args.no_check_async_bounce),
            async_bounce_wait=args.async_bounce_wait,
            batch_size=args.batch_size,
            min_delay=args.min_delay,
            max_delay=args.max_delay,
            max_consecutive_errors=args.max_consecutive_errors,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"执行失败: {exc}", file=sys.stderr)
        return 1

    if report.get("validation_errors"):
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print("发前门禁拦截（未发送任何邮件）：", file=sys.stderr)
            for err in report["validation_errors"]:
                print(f"  - {err}", file=sys.stderr)
        return code

    log_path = args.log_out
    if log_path is None and mode in ("send", "draft"):
        log_path = f"sent-log-{datetime.now().strftime('%Y-%m-%d')}.md"
    if log_path:
        write_receipt_log(log_path, report, append=args.append_log)
        report["log_path"] = log_path

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_receipt_markdown(report), end="")
        if report.get("trip_reason"):
            print(f"\n[熔断] {report['trip_reason']}", file=sys.stderr)

    return code


if __name__ == "__main__":
    raise SystemExit(main())
