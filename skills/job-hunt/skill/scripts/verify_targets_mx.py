#!/usr/bin/env python3
"""投前邮箱清洗与 DNS MX 预检脚本（job-hunt v6.0，纯 stdlib）。

读取 Markdown 表、CSV 或 JSON，提取全部邮箱地址并按域名去重，
通过 Google DoH (https://dns.google/resolve?name=<domain>&type=MX) 并行检查 MX 记录，
标注 OK_MX / NXDOMAIN / NO_MX / ERROR，支持 --json 与退出码门禁。

退出码:
  0  门禁通过（全部邮箱域名为 OK_MX；或启用 --allow-no-mx 时仅放行 NO_MX）
  1  参数/文件读取错误，或未提取到任何邮箱
  2  门禁未通过（存在 NXDOMAIN、ERROR，或未允许的 NO_MX）
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

DOH_URL = "https://dns.google/resolve"
EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._%+-])([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})")
STRIKE_RE = re.compile(r"~~.*?~~")


def _strip_strikethrough(line: str) -> str:
    return STRIKE_RE.sub("", line)


def _extract_from_markdown(
    text: str, *, source_name: str, skip_strikethrough: bool = False
) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = _strip_strikethrough(raw_line) if skip_strikethrough else raw_line
        for m in EMAIL_RE.finditer(line):
            email = m.group(1)
            hits.append(
                {
                    "email": email,
                    "source": f"{source_name}:{line_no}",
                }
            )
    return hits


def _extract_from_csv(text: str, *, source_name: str) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    reader = csv.reader(io.StringIO(text))
    for row_no, row in enumerate(reader, start=1):
        for cell in row:
            for m in EMAIL_RE.finditer(cell):
                hits.append(
                    {
                        "email": m.group(1),
                        "source": f"{source_name}:{row_no}",
                    }
                )
    return hits


def _walk_json(obj: Any, path: str, out: list[dict[str, Any]]) -> None:
    if isinstance(obj, str):
        for m in EMAIL_RE.finditer(obj):
            out.append({"email": m.group(1), "source": path})
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _walk_json(item, f"{path}[{idx}]", out)
    elif isinstance(obj, dict):
        for key, val in obj.items():
            _walk_json(val, f"{path}.{key}", out)


def _extract_from_json(text: str, *, source_name: str) -> list[dict[str, Any]]:
    data = json.loads(text)
    hits: list[dict[str, Any]] = []
    _walk_json(data, source_name, hits)
    return hits


def detect_format(text: str, filename: str = "") -> str:
    ext = os.path.splitext(filename.lower())[1]
    if ext == ".json":
        return "json"
    if ext == ".csv":
        return "csv"
    if ext in (".md", ".markdown", ".txt"):
        return "md"
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        return "json"
    return "md"


def extract_emails(
    text: str,
    *,
    fmt: str = "auto",
    source_name: str = "<input>",
    skip_strikethrough: bool = False,
) -> list[dict[str, Any]]:
    """从文本中提取并按小写邮箱去重，保留首次出现顺序与来源列表。"""
    resolved_fmt = detect_format(text, source_name) if fmt == "auto" else fmt
    if resolved_fmt == "json":
        raw_hits = _extract_from_json(text, source_name=source_name)
    elif resolved_fmt == "csv":
        raw_hits = _extract_from_csv(text, source_name=source_name)
    else:
        raw_hits = _extract_from_markdown(
            text, source_name=source_name, skip_strikethrough=skip_strikethrough
        )

    merged: dict[str, dict[str, Any]] = {}
    for item in raw_hits:
        email = item["email"].strip()
        key = email.lower()
        domain = key.rsplit("@", 1)[1]
        if key not in merged:
            merged[key] = {
                "email": email,
                "domain": domain,
                "sources": [item["source"]],
            }
        elif item["source"] not in merged[key]["sources"]:
            merged[key]["sources"].append(item["source"])
    return list(merged.values())


def _default_doh_fetch(url: str, timeout: float) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/dns-json",
            "User-Agent": "job-hunt-mx-preflight/6.0",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def query_doh_mx(
    domain: str,
    *,
    timeout: float = 8.0,
    fetcher: Callable[[str, float], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """通过 Google DoH 查询单个域名的 MX 记录。"""
    clean_domain = domain.strip().lower().rstrip(".")
    url = f"{DOH_URL}?{urllib.parse.urlencode({'name': clean_domain, 'type': 'MX'})}"
    do_fetch = fetcher or _default_doh_fetch
    try:
        payload = do_fetch(url, timeout)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        return {
            "domain": clean_domain,
            "status": "ERROR",
            "doh_status": None,
            "mx_records": [],
            "error": str(exc),
        }

    doh_status = payload.get("Status")
    if doh_status == 3:
        return {
            "domain": clean_domain,
            "status": "NXDOMAIN",
            "doh_status": 3,
            "mx_records": [],
            "error": None,
        }
    if doh_status != 0:
        return {
            "domain": clean_domain,
            "status": "ERROR",
            "doh_status": doh_status,
            "mx_records": [],
            "error": f"DoH DNS status={doh_status}",
        }

    answers = payload.get("Answer") or []
    mx_records: list[str] = []
    for ans in answers:
        if ans.get("type") == 15:
            data = str(ans.get("data") or "").strip()
            if data:
                mx_records.append(data)

    # RFC 7505 Null MX ("0 .") 表示该域名明确不接收邮件
    non_null_mx = [r for r in mx_records if not re.fullmatch(r"0\s+\.", r)]
    status = "OK_MX" if non_null_mx else "NO_MX"
    return {
        "domain": clean_domain,
        "status": status,
        "doh_status": 0,
        "mx_records": mx_records,
        "error": None,
    }


def verify_domains(
    domains: list[str],
    *,
    workers: int = 8,
    timeout: float = 8.0,
    fetcher: Callable[[str, float], dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    """并行验证去重后的域名列表，返回 domain -> 结果字典。"""
    unique = list(dict.fromkeys(d.strip().lower().rstrip(".") for d in domains if d.strip()))
    if not unique:
        return {}
    results: dict[str, dict[str, Any]] = {}
    pool_size = max(1, min(workers, len(unique)))
    with ThreadPoolExecutor(max_workers=pool_size) as pool:
        future_map = {
            pool.submit(query_doh_mx, dom, timeout=timeout, fetcher=fetcher): dom
            for dom in unique
        }
        for fut in as_completed(future_map):
            dom = future_map[fut]
            try:
                results[dom] = fut.result()
            except Exception as exc:  # pragma: no cover - defensive
                results[dom] = {
                    "domain": dom,
                    "status": "ERROR",
                    "doh_status": None,
                    "mx_records": [],
                    "error": str(exc),
                }
    return results


def verify_targets(
    inputs: list[tuple[str, str]],
    *,
    fmt: str = "auto",
    skip_strikethrough: bool = False,
    workers: int = 8,
    timeout: float = 8.0,
    fetcher: Callable[[str, float], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """跨多个输入源提取邮箱并执行并行 MX 预检。"""
    merged: dict[str, dict[str, Any]] = {}
    for source_name, text in inputs:
        for item in extract_emails(
            text, fmt=fmt, source_name=source_name, skip_strikethrough=skip_strikethrough
        ):
            key = item["email"].lower()
            if key not in merged:
                merged[key] = item
            else:
                for src in item["sources"]:
                    if src not in merged[key]["sources"]:
                        merged[key]["sources"].append(src)

    entries = list(merged.values())
    domain_map = verify_domains(
        [e["domain"] for e in entries],
        workers=workers,
        timeout=timeout,
        fetcher=fetcher,
    )

    rows: list[dict[str, Any]] = []
    counts = {"OK_MX": 0, "NXDOMAIN": 0, "NO_MX": 0, "ERROR": 0}
    for e in entries:
        dres = domain_map[e["domain"]]
        status = dres["status"]
        counts[status] = counts.get(status, 0) + 1
        rows.append(
            {
                "email": e["email"],
                "domain": e["domain"],
                "status": status,
                "mx_records": dres["mx_records"],
                "doh_status": dres["doh_status"],
                "error": dres["error"],
                "sources": e["sources"],
            }
        )

    return {
        "summary": {
            "total_emails": len(rows),
            "unique_domains": len(domain_map),
            "ok_mx": counts["OK_MX"],
            "nxdomain": counts["NXDOMAIN"],
            "no_mx": counts["NO_MX"],
            "error": counts["ERROR"],
        },
        "results": rows,
    }


def evaluate_gate(report: dict[str, Any], *, allow_no_mx: bool = False) -> bool:
    s = report["summary"]
    if s["total_emails"] == 0:
        return False
    if s["nxdomain"] > 0 or s["error"] > 0:
        return False
    if not allow_no_mx and s["no_mx"] > 0:
        return False
    return True


def format_markdown(report: dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        "# 投前邮箱 DNS MX 预检结果",
        "",
        (
            f"- 总邮箱数：{s['total_emails']} · 唯一域名：{s['unique_domains']} · "
            f"OK_MX：{s['ok_mx']} · NXDOMAIN：{s['nxdomain']} · "
            f"NO_MX：{s['no_mx']} · ERROR：{s['error']}"
        ),
        "",
        "| 状态 | 邮箱 | 域名 | MX 记录 / 说明 | 来源 |",
        "|---|---|---|---|---|",
    ]
    for r in report["results"]:
        mx_info = ", ".join(r["mx_records"][:2]) if r["mx_records"] else (r["error"] or "-")
        sources = ", ".join(r["sources"][:3])
        lines.append(
            f"| {r['status']} | `{r['email']}` | `{r['domain']}` | {mx_info} | {sources} |"
        )
    return "\n".join(lines)


def _read_inputs(paths: list[str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for p in paths:
        if p == "-":
            out.append(("<stdin>", sys.stdin.read()))
        else:
            with open(p, encoding="utf-8") as fh:
                out.append((p, fh.read()))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="投前邮箱清洗与 Google DoH MX 预检（纯 stdlib）"
    )
    ap.add_argument("inputs", nargs="+", help="输入文件（Markdown / CSV / JSON），或 '-' 从 stdin 读取")
    ap.add_argument("--format", choices=("auto", "md", "csv", "json"), default="auto", help="输入格式（默认 auto）")
    ap.add_argument("--skip-strikethrough", action="store_true", help="跳过 Markdown 中 ~~删除线~~ 包裹的邮箱")
    ap.add_argument("--workers", type=int, default=8, help="并发 DoH 查询线程数（默认 8）")
    ap.add_argument("--timeout", type=float, default=8.0, help="单次 DoH 超时秒数（默认 8.0）")
    ap.add_argument("--json", action="store_true", help="输出结构化 JSON")
    ap.add_argument("--allow-no-mx", action="store_true", help="门禁放行 NO_MX，仅拦截 NXDOMAIN / ERROR")
    ap.add_argument("--no-gate", action="store_true", help="禁用退出码门禁（只要正常跑完即返回 0）")
    args = ap.parse_args(argv)

    try:
        inputs = _read_inputs(args.inputs)
        report = verify_targets(
            inputs,
            fmt=args.format,
            skip_strikethrough=args.skip_strikethrough,
            workers=args.workers,
            timeout=args.timeout,
        )
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        print(f"输入解析失败: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_markdown(report))

    if report["summary"]["total_emails"] == 0:
        print("未提取到任何邮箱地址", file=sys.stderr)
        return 1

    if args.no_gate:
        return 0
    return 0 if evaluate_gate(report, allow_no_mx=args.allow_no_mx) else 2


if __name__ == "__main__":
    raise SystemExit(main())
