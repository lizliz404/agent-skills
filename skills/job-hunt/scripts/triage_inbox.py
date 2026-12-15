#!/usr/bin/env python3
"""回执与退信分流脚本（job-hunt v6.0，纯 stdlib）。

调用 gws gmail 拉取近 N 天非已发邮件（默认 query: `newer_than:<N>d -in:sent`），
自动归类：
  1. 真人回复 (human_reply)
  2. 自动确认 (auto_reply)
  3. 硬退信 (hard_bounce)，细分子类：
     - NXDOMAIN
     - Address not found
     - 5.7.1 rate-block
     - Other bounce
  4. 其他通知/订阅 (other_notice，可选在 Markdown 中展示)

输出清晰 Markdown 摘要（支持 --out 落盘）或结构化 --json。
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
import re
import sys
from typing import Any, Callable

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gws_dispatch import default_gws_runner, parse_gws_json  # noqa: E402

EMAIL_FIND_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

BOUNCE_SENDER_MARKERS = (
    "mailer-daemon",
    "postmaster@",
    "mail delivery subsystem",
    "mail-daemon",
)
BOUNCE_SUBJECT_MARKERS = (
    "delivery status notification",
    "undelivered mail",
    "mail delivery failed",
    "failure notice",
    "returned mail",
    "未送达",
    "退信",
)
BOUNCE_BODY_MARKERS = (
    "delivery incomplete",
    "message not delivered",
    "address not found",
    "550 5.1.1",
    "550-5.1.1",
    "5.7.1",
    "message blocked",
    "message rejected",
    "diagnostic-code:",
    "final-recipient:",
    "domain name not found",
    "host or domain name not found",
)

RATE_BLOCK_SUBMARKERS = (
    "5.7.1",
    "message blocked",
    "message rejected",
    "answer/69585",
    "unusual rate",
    "sending limits",
    "too many messages",
)
NXDOMAIN_SUBMARKERS = (
    "nxdomain",
    "domain name not found",
    "host or domain name not found",
    "dns error",
    "no mx",
    "name or service not known",
)
NOT_FOUND_SUBMARKERS = (
    "address not found",
    "5.1.1",
    "550 5.1.1",
    "550-5.1.1",
    "user unknown",
    "does not exist",
    "no such user",
    "recipient address rejected",
    "mailbox unavailable",
    "account does not exist",
)

AUTO_REPLY_MARKERS = (
    "自动回复",
    "系统自动发送",
    "系统自动回复",
    "请勿回复",
    "请勿直接回复",
    "已收到您的简历",
    "感谢您的投递",
    "感谢投递",
    "简历已收到",
    "automatic reply",
    "auto-reply",
    "autoreply",
    "out of office",
    "this is an automated",
    "do not reply",
    "we have received your application",
    "thank you for applying",
)

BULK_NOTICE_SENDERS = (
    "notifications@github.com",
    "noreply@github.com",
    "newsletter",
    "digest@",
    "marketing@",
    "promo@",
)
BULK_NOTICE_LABELS = {
    "CATEGORY_PROMOTIONS",
    "CATEGORY_SOCIAL",
    "CATEGORY_FORUMS",
}


def _extract_sender_email(from_field: Any) -> tuple[str, str]:
    """兼容 +triage 字符串和 +read 字典格式，返回 (display, email)。"""
    if isinstance(from_field, dict):
        email = str(from_field.get("email") or "").strip()
        name = str(from_field.get("name") or "").strip()
        disp = f"{name} <{email}>" if name and email else (email or name)
        return disp, email.lower()
    raw = str(from_field or "").strip()
    m = EMAIL_FIND_RE.search(raw)
    return raw, (m.group(0).lower() if m else "")


def extract_bounced_recipient(body: str, subject: str = "") -> str:
    patterns = (
        r"wasn't delivered to\s+([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
        r"couldn't be delivered to\s+([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
        r"Final-Recipient:\s*rfc822;\s*([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
        r"Original-Recipient:\s*rfc822;\s*([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
        r"The email account that you tried to reach.*?([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
        r"收件人[：:\s]+([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
    )
    haystack = f"{subject}\n{body}"
    for pat in patterns:
        m = re.search(pat, haystack, re.IGNORECASE | re.DOTALL)
        if m:
            return m.group(1).lower()
    for m in EMAIL_FIND_RE.finditer(haystack):
        addr = m.group(0).lower()
        if not any(b in addr for b in ("mailer-daemon", "postmaster", "googlemail.com")):
            return addr
    return ""


def _snippet(body: str, limit: int = 120) -> str:
    flat = " ".join((body or "").split())
    if len(flat) <= limit:
        return flat
    return flat[: limit - 1] + "…"


def classify_message(msg: dict[str, Any]) -> dict[str, Any]:
    """将单封邮件分类为 human_reply | auto_reply | hard_bounce | other_notice。"""
    disp_from, sender_email = _extract_sender_email(msg.get("from"))
    subject = str(msg.get("subject") or "").strip()
    body = str(msg.get("body_text") or msg.get("body") or "").strip()
    labels = {str(x) for x in (msg.get("labels") or [])}
    date_str = str(msg.get("date") or "").strip()

    low_from = disp_from.lower()
    low_subj = subject.lower()
    low_body = body.lower()
    combined = f"{low_subj}\n{low_body}"

    # 1. 硬退信
    is_bounce = (
        any(m in low_from for m in BOUNCE_SENDER_MARKERS)
        or any(m in low_subj for m in BOUNCE_SUBJECT_MARKERS)
        or any(m in combined for m in BOUNCE_BODY_MARKERS)
    )
    if is_bounce:
        if any(m in combined for m in RATE_BLOCK_SUBMARKERS):
            bounce_type = "5.7.1 rate-block"
            action = "冷却后降速单发（每批 <=8 封，间隔 15-30s）"
        elif any(m in combined for m in NXDOMAIN_SUBMARKERS):
            bounce_type = "NXDOMAIN"
            action = "域名无效：剔除并反查公司官网真邮箱 + 重跑 MX 预检"
        elif any(m in combined for m in NOT_FOUND_SUBMARKERS):
            bounce_type = "Address not found"
            action = "邮箱不存在：核对官网招聘页或改走平台投递"
        else:
            bounce_type = "Other bounce"
            action = "人工查看退信诊断详情"

        recipient = extract_bounced_recipient(body, subject)
        return {
            "id": str(msg.get("id") or ""),
            "category": "hard_bounce",
            "bounce_type": bounce_type,
            "bounced_recipient": recipient,
            "from": disp_from,
            "sender_email": sender_email,
            "subject": subject,
            "date": date_str,
            "snippet": _snippet(body or subject),
            "suggested_action": action,
        }

    # 2. 自动确认 / 自动回复
    is_auto = any(m in combined for m in AUTO_REPLY_MARKERS) or (
        ("noreply" in sender_email or "no-reply" in sender_email or "donotreply" in sender_email)
        and any(k in combined for k in ("简历", "应聘", "招聘", "application", "candidate", "resume", "cv"))
    )
    if is_auto:
        return {
            "id": str(msg.get("id") or ""),
            "category": "auto_reply",
            "bounce_type": "",
            "bounced_recipient": "",
            "from": disp_from,
            "sender_email": sender_email,
            "subject": subject,
            "date": date_str,
            "snippet": _snippet(body or subject),
            "suggested_action": "已记录回执，等待后续人工评估",
        }

    # 3. 明显订阅/批量通知（不污染真人回复）
    is_bulk_notice = (
        bool(labels & BULK_NOTICE_LABELS)
        or any(b in sender_email for b in BULK_NOTICE_SENDERS)
        or (
            "unsubscribe" in low_body
            and ("noreply" in sender_email or "no-reply" in sender_email or "news@" in sender_email)
        )
    )
    if is_bulk_notice:
        return {
            "id": str(msg.get("id") or ""),
            "category": "other_notice",
            "bounce_type": "",
            "bounced_recipient": "",
            "from": disp_from,
            "sender_email": sender_email,
            "subject": subject,
            "date": date_str,
            "snippet": _snippet(body or subject),
            "suggested_action": "忽略或按需归档",
        }

    # 4. 真人回复
    return {
        "id": str(msg.get("id") or ""),
        "category": "human_reply",
        "bounce_type": "",
        "bounced_recipient": "",
        "from": disp_from,
        "sender_email": sender_email,
        "subject": subject,
        "date": date_str,
        "snippet": _snippet(body or subject),
        "suggested_action": "优先人工跟进回复",
    }


def load_sent_company_index(path: str) -> dict[str, str]:
    """可选从 sent-log (md/json) 读取 email/domain -> 公司名 映射。"""
    if not path:
        return {}
    expanded = os.path.expanduser(path)
    if not os.path.isfile(expanded):
        return {}
    with open(expanded, encoding="utf-8") as fh:
        raw = fh.read()

    mapping: dict[str, str] = {}
    if expanded.lower().endswith(".json"):
        data = json.loads(raw)
        rows = data.get("results") if isinstance(data, dict) else data
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict) and row.get("to") and row.get("company"):
                    addr = str(row["to"]).strip().lower()
                    mapping[addr] = str(row["company"]).strip()
                    if "@" in addr:
                        mapping.setdefault(addr.rsplit("@", 1)[1], str(row["company"]).strip())
        return mapping

    for line in raw.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip().strip("*`") for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        emails = EMAIL_FIND_RE.findall(line)
        if not emails:
            continue
        company = ""
        for cell in cells:
            if cell and not cell.isdigit() and "@" not in cell and cell not in ("#", "公司", "公司/团队"):
                company = cell
                break
        if company:
            for em in emails:
                em_l = em.lower()
                mapping[em_l] = company
                mapping.setdefault(em_l.rsplit("@", 1)[1], company)
    return mapping


def triage_inbox(
    *,
    days: int = 7,
    query: str = "",
    max_messages: int = 50,
    read_bodies: bool = True,
    sent_log_path: str = "",
    runner: Callable[[list[str]], tuple[int, str, str]] | None = None,
) -> dict[str, Any]:
    """拉取 Gmail 非已发邮件并分类统计。"""
    gws_run = runner or default_gws_runner
    effective_query = query.strip() or f"newer_than:{days}d -in:sent"

    triage_cmd = [
        "gws",
        "gmail",
        "+triage",
        "--query",
        effective_query,
        "--max",
        str(max_messages),
        "--labels",
        "--format",
        "json",
    ]
    rc, out, err = gws_run(triage_cmd)
    if rc != 0:
        raise RuntimeError(f"gws +triage 失败 (exit {rc}): {(err or out).strip()}")
    triage_payload = parse_gws_json(out)
    triage_msgs = triage_payload.get("messages") or []

    sent_index = load_sent_company_index(sent_log_path)
    classified: list[dict[str, Any]] = []

    for item in triage_msgs:
        msg_id = str(item.get("id") or "")
        merged_msg = dict(item)
        if read_bodies and msg_id:
            read_cmd = [
                "gws",
                "gmail",
                "+read",
                "--id",
                msg_id,
                "--headers",
                "--format",
                "json",
            ]
            r_rc, r_out, _ = gws_run(read_cmd)
            if r_rc == 0 and r_out.strip():
                try:
                    detail = parse_gws_json(r_out)
                    if isinstance(detail, dict):
                        merged_msg.update(detail)
                        merged_msg["id"] = msg_id
                except json.JSONDecodeError:
                    pass

        rec = classify_message(merged_msg)
        lookup_keys = [rec["sender_email"], rec["bounced_recipient"]]
        matched_company = ""
        for k in lookup_keys:
            if not k:
                continue
            if k in sent_index:
                matched_company = sent_index[k]
                break
            if "@" in k and k.rsplit("@", 1)[1] in sent_index:
                matched_company = sent_index[k.rsplit("@", 1)[1]]
                break
        rec["matched_company"] = matched_company
        classified.append(rec)

    human_replies = [r for r in classified if r["category"] == "human_reply"]
    auto_replies = [r for r in classified if r["category"] == "auto_reply"]
    hard_bounces = [r for r in classified if r["category"] == "hard_bounce"]
    other_notices = [r for r in classified if r["category"] == "other_notice"]

    bounce_breakdown = {
        "NXDOMAIN": sum(1 for r in hard_bounces if r["bounce_type"] == "NXDOMAIN"),
        "Address not found": sum(1 for r in hard_bounces if r["bounce_type"] == "Address not found"),
        "5.7.1 rate-block": sum(1 for r in hard_bounces if r["bounce_type"] == "5.7.1 rate-block"),
        "Other bounce": sum(1 for r in hard_bounces if r["bounce_type"] == "Other bounce"),
    }

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "query": effective_query,
        "summary": {
            "total_fetched": len(classified),
            "human_reply": len(human_replies),
            "auto_reply": len(auto_replies),
            "hard_bounce": len(hard_bounces),
            "other_notice": len(other_notices),
            "bounce_breakdown": bounce_breakdown,
        },
        "human_replies": human_replies,
        "auto_replies": auto_replies,
        "hard_bounces": hard_bounces,
        "other_notices": other_notices,
    }


def _esc_cell(text: str) -> str:
    return (text or "-").replace("|", "\\|").replace("\n", " ")


def format_triage_markdown(report: dict[str, Any], *, include_other: bool = False) -> str:
    s = report["summary"]
    bb = s["bounce_breakdown"]
    lines = [
        f"# 收件箱回执与退信分流（{report['generated_at']}）",
        "",
        f"- 查询：`{report['query']}` · 拉取：{s['total_fetched']} 封",
        (
            f"- ① 真人回复：**{s['human_reply']}** · ② 自动确认：**{s['auto_reply']}** · "
            f"③ 硬退信：**{s['hard_bounce']}** "
            f"(`NXDOMAIN` {bb['NXDOMAIN']} / `Address not found` {bb['Address not found']} / "
            f"`5.7.1 rate-block` {bb['5.7.1 rate-block']} / `Other bounce` {bb['Other bounce']}) · "
            f"④ 其他通知：{s['other_notice']}"
        ),
        "",
        "## ① 真人回复",
        "",
    ]

    if report["human_replies"]:
        lines.extend(
            [
                "| 匹配公司 | 发件人 | 主题 | 摘要 | 时间 | Message ID |",
                "|---|---|---|---|---|---|",
            ]
        )
        for r in report["human_replies"]:
            lines.append(
                f"| {_esc_cell(r['matched_company'])} | {_esc_cell(r['from'])} | "
                f"{_esc_cell(r['subject'])} | {_esc_cell(r['snippet'])} | "
                f"{_esc_cell(r['date'])} | `{r['id']}` |"
            )
    else:
        lines.append("（暂无真人回复）")

    lines.extend(["", "## ② 自动确认", ""])
    if report["auto_replies"]:
        lines.extend(
            [
                "| 发件人 | 主题 | 摘要 | 时间 | Message ID |",
                "|---|---|---|---|---|",
            ]
        )
        for r in report["auto_replies"]:
            lines.append(
                f"| {_esc_cell(r['from'])} | {_esc_cell(r['subject'])} | "
                f"{_esc_cell(r['snippet'])} | {_esc_cell(r['date'])} | `{r['id']}` |"
            )
    else:
        lines.append("（暂无自动确认回执）")

    lines.extend(["", "## ③ 硬退信（按原因分类）", ""])
    if report["hard_bounces"]:
        lines.extend(
            [
                "| 退信类型 | 原收件人 | 匹配公司 | 诊断摘要 | 建议动作 | Message ID |",
                "|---|---|---|---|---|---|",
            ]
        )
        for r in report["hard_bounces"]:
            rec_addr = f"`{r['bounced_recipient']}`" if r["bounced_recipient"] else "-"
            lines.append(
                f"| {r['bounce_type']} | {rec_addr} | {_esc_cell(r['matched_company'])} | "
                f"{_esc_cell(r['snippet'])} | {_esc_cell(r['suggested_action'])} | `{r['id']}` |"
            )
    else:
        lines.append("（暂无硬退信）")

    if include_other and report["other_notices"]:
        lines.extend(["", "## ④ 其他通知 / 订阅", ""])
        lines.extend(["| 发件人 | 主题 | 时间 | Message ID |", "|---|---|---|---|"])
        for r in report["other_notices"]:
            lines.append(
                f"| {_esc_cell(r['from'])} | {_esc_cell(r['subject'])} | "
                f"{_esc_cell(r['date'])} | `{r['id']}` |"
            )

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="拉取近 N 天 Gmail 非已发邮件并分流真人回复/自动确认/硬退信"
    )
    ap.add_argument("--days", type=int, default=7, help="回溯天数（默认 7）")
    ap.add_argument("--query", default="", help="自定义 Gmail 搜索表达式（覆盖 --days 默认查询）")
    ap.add_argument("--max", type=int, default=50, help="最多拉取邮件数（默认 50）")
    ap.add_argument("--no-read", action="store_true", help="只用 +triage 列表字段，不逐封调 +read 读正文")
    ap.add_argument("--sent-log", default="", help="可选：已发日志（.md 或 .json），用于反查公司名")
    ap.add_argument("--include-other", action="store_true", help="Markdown 中附带其他通知/订阅列表")
    ap.add_argument("--out", default="", help="将 Markdown 摘要写入文件")
    ap.add_argument("--json", action="store_true", help="输出结构化 JSON")
    args = ap.parse_args(argv)

    try:
        report = triage_inbox(
            days=args.days,
            query=args.query,
            max_messages=args.max,
            read_bodies=not args.no_read,
            sent_log_path=args.sent_log,
        )
    except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"分流失败: {exc}", file=sys.stderr)
        return 1

    md = format_triage_markdown(report, include_other=args.include_other)
    if args.out:
        out_path = os.path.expanduser(args.out)
        parent = os.path.dirname(out_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(md)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(md, end="")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
