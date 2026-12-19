#!/usr/bin/env python3
"""Arena.ai 全量对话导出 —— 直连内部 REST 接口。

接口（2026-12 实测）:
  列表  GET /api/history/unified?limit=50&includeArchived=true&cursor=<cursor>
  详情  GET /api/evaluation/<id>
  账号  GET /api/me

认证: cookie `arena-auth-prod-v1.0`（base64 里套 JWT）+ `cf_clearance`。
坑: edge 有路由白名单，未知 /api/* 一律 403 {"error":"Route not allowed"}，
    所以 403 不等于没权限，别靠猜路径。

用法:
  /// 从浏览器导出 cookie（[{"name","value"}] 的 JSON）→ ./arena-cookies.json
  python3 export.py                 # 全量导出（已存在则跳过，可重复跑）
  python3 export.py --verify-only   # 只校验已有产物
输出:
  md/    可读版 Markdown（每条回复标注模型名），写到内容目录
  files/ 会话里的附件（>50MB 只记链接），写到内容目录
  index.json / README.md / INDEX.md  与 Markdown 同一目录。ARENA_META 才能把索引分开
  raw/   导出过程中的接口响应；Markdown 写好后删掉
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

_SKILL = Path(__file__).resolve().parents[2]
if str(_SKILL) not in sys.path:
    sys.path.insert(0, str(_SKILL))
from archive_paths import split_roots

CONTENT, META = split_roots("ARENA_OUT", "ARENA_META", Path(__file__).resolve().parent.name)
OUT = CONTENT
RAW, MD, FILES = OUT / "raw", OUT / "md", OUT / "files"
CK = Path(os.environ.get("ARENA_COOKIES") or OUT / "arena-cookies.json")
BASE = "https://arena.ai"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36")
MAX_BYTES = 50 * 1024 * 1024
SLEEP = 0.3

for d in (RAW, MD, FILES):
    d.mkdir(parents=True, exist_ok=True)


def load_cookie() -> str:
    if not CK.exists():
        sys.exit(f"缺少 cookie 文件: {CK}（导出浏览器 cookie 为 [{{'name','value'}}] JSON）")
    jar = json.loads(CK.read_text())
    return "; ".join(f"{c['name']}={c['value']}" for c in jar)


JAR = load_cookie()


def api(path: str, tries: int = 3):
    url = path if path.startswith("http") else BASE + path
    last = None
    for i in range(tries):
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept": "application/json, text/plain, */*",
            "Cookie": JAR, "Referer": BASE + "/",
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 500, 502, 503):
                time.sleep(1.5 * (i + 1)); continue
            raise
        except Exception as e:  # noqa: BLE001
            last = e; time.sleep(1.0 * (i + 1))
    raise last


def safe(s: str, n: int = 40) -> str:
    s = re.sub(r"[\r\n\t]+", " ", s or "")
    s = re.sub(r"[\\/:*?\"<>|`#]", "_", s).strip()
    s = re.sub(r"\s+", " ", s)
    return (s[:n].strip() or "untitled")


def stem_for(conv) -> str:
    date = (conv.get("createdAt") or "")[:10] or "0000-00-00"
    # UUIDv7 前 8 位是时间戳，同一小时的会话会撞名；取尾部随机位
    return f"{date}_{safe(conv.get('title'))}_{conv['id'].replace('-', '')[-8:]}"


def grab_attachment(url: str, name: str):
    """返回 (文件名|None, 状态)"""
    if not url or not url.startswith("http"):
        return None, "skip:no_url"
    fn = f"{hashlib.md5(url.encode()).hexdigest()[:8]}_{safe(name or url.rsplit('/', 1)[-1], 40)}"
    dst = FILES / fn
    if dst.exists() and dst.stat().st_size > 0:
        return fn, "cached"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Cookie": JAR,
                                                   "Referer": BASE + "/"})
        with urllib.request.urlopen(req, timeout=60) as r:
            ct = r.headers.get("Content-Type", "")
            cl = r.headers.get("Content-Length")
            if cl and cl.isdigit() and int(cl) > MAX_BYTES:
                return None, f"skip:too_large({int(cl)//1048576}MB)"
            buf = bytearray()
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                buf.extend(chunk)
                if len(buf) > MAX_BYTES:
                    return None, "skip:too_large"
            if "text/html" in ct:
                return None, "link:html"
            dst.write_bytes(bytes(buf))
            return fn, "ok"
    except Exception as e:  # noqa: BLE001
        return None, f"fail:{type(e).__name__}"


def split_content(m):
    """content 可能是字符串，也可能是块数组（text / image / file）。

    返回 (正文, [附件块])。块数组的原样保留在 raw 里，渲染只做可读化。
    """
    c = m.get("content")
    if isinstance(c, str):
        return c, []
    if isinstance(c, list):
        texts, atts = [], []
        for part in c:
            if not isinstance(part, dict):
                texts.append(str(part)); continue
            t = part.get("type")
            if t == "text" or (part.get("text") and not part.get("image") and not part.get("url")):
                texts.append(part.get("text") or "")
            else:
                atts.append(part)
        return "\n\n".join(x for x in texts if x), atts
    if isinstance(c, dict):
        return c.get("text") or "", []
    return str(c or ""), []


def att_url(part):
    if not isinstance(part, dict):
        return None
    return part.get("image") or part.get("url") or part.get("file") or part.get("href")


def render(conv, att_map) -> str:
    models = {m["id"]: (m.get("displayName") or m.get("publicName") or m["id"])
              for m in (conv.get("revealedModels") or [])}
    lines = [f"# {conv.get('title') or conv['id']}", ""]
    meta = [f"创建 {(conv.get('createdAt') or '')[:19]}", f"{len(conv.get('messages') or [])} 条消息"]
    if conv.get("mode"):
        meta.append(f"模式 {conv['mode']}")
    if conv.get("archivedAt"):
        meta.append("已归档")
    lines += [f"- {' · '.join(meta)}", f"- id `{conv['id']}`", "", "---", ""]
    for m in conv.get("messages") or []:
        role = m.get("role")
        if role == "assistant":
            name = models.get(m.get("modelId")) or "model"
            head = f"## 🤖 {name}"
        elif role == "user":
            head = "## 👤 我"
        else:
            head = f"## {role}"
        lines += [head, ""]
        if m.get("participantPosition"):
            lines += [f"<sub>位置 {m['participantPosition']}</sub>", ""]
        body, block_atts = split_content(m)
        lines += [body.strip() if body.strip() else "_（空）_", ""]
        for part in block_atts:
            url = att_url(part) or ""
            fn = att_map.get(url)
            label = part.get("name") or (url.rsplit("/", 1)[-1].split("?")[0] if url else part.get("type"))
            if fn:
                lines += [f"![{label}](files/{urllib.parse.quote(fn)})", ""]
            elif url:
                lines += [f"- 附件（{part.get('type','file')}，未下载）: [{label}]({url})", ""]
        for a in m.get("experimental_attachments") or []:
            url = a.get("url") or a.get("href") or ""
            fn = att_map.get(url)
            a_name = a.get("name") or url.rsplit("/", 1)[-1]
            if fn:
                lines += [f"![{a_name}](files/{urllib.parse.quote(fn)})", ""]
            elif url:
                lines += [f"- 附件（未下载）: [{a_name}]({url})", ""]
        if m.get("failureReason"):
            lines += [f"> ⚠️ 失败原因: {m['failureReason']}", ""]
    for f in conv.get("pairwiseFeedbacks") or []:
        lines += [f"> 投票: {json.dumps(f, ensure_ascii=False)[:200]}", ""]
    return "\n".join(lines).rstrip() + "\n"


def fetch_list() -> list:
    out, cursor, page = [], None, 0
    while page < 200:
        params = {"limit": "50", "includeArchived": "true"}
        if cursor:
            params["cursor"] = cursor
        d = api("/api/history/unified?" + urllib.parse.urlencode(params))
        batch = d.get("entries") or []
        out += batch
        pg = d.get("pagination") or {}
        page += 1
        print(f"  列表第 {page} 页: +{len(batch)}（累计 {len(out)}）", flush=True)
        if not pg.get("hasMore") or not pg.get("cursor"):
            break
        cursor = pg["cursor"]
        time.sleep(SLEEP)
    return out


def export():
    print("拉列表 …")
    entries = fetch_list()
    print(f"共 {len(entries)} 条")
    index = []
    for i, e in enumerate(entries, 1):
        cid = e["id"]
        raw_path = RAW / f"{stem_for(e)}.json"
        if raw_path.exists():
            conv = json.loads(raw_path.read_text())
            status = "cached"
        else:
            try:
                conv = api(f"/api/evaluation/{cid}")
                raw_path.write_text(json.dumps(conv, ensure_ascii=False, indent=1), encoding="utf-8")
                status = "ok"
                time.sleep(SLEEP)
            except Exception as ex:  # noqa: BLE001
                print(f"[{i}/{len(entries)}] ✗ {cid} {type(ex).__name__}")
                continue
        att_map = {}
        for m in conv.get("messages") or []:
            pending = [(a.get("url") or a.get("href"), a.get("name") or "")
                       for a in m.get("experimental_attachments") or []]
            pending += [(att_url(p), (p or {}).get("name") or "") for p in split_content(m)[1]]
            for url, nm in pending:
                if url and url not in att_map:
                    fn, st = grab_attachment(url, nm)
                    att_map[url] = fn
                    if fn:
                        status += f"|att:{st}"
        md_path = MD / (raw_path.stem + ".md")
        md_path.write_text(render(conv, att_map), encoding="utf-8")
        if raw_path.exists():
            raw_path.unlink()
        index.append({
            "id": cid, "title": conv.get("title") or e.get("title"),
            "mode": conv.get("mode"), "createdAt": conv.get("createdAt"),
            "updatedAt": conv.get("updatedAt"),
            "archived": bool(conv.get("archivedAt")),
            "models": [m.get("displayName") or m.get("publicName")
                       for m in (conv.get("revealedModels") or [])],
            "messages": len(conv.get("messages") or []),
            "md": str(md_path.relative_to(OUT)),
        })
        cur = index[-1]
        print(f"[{i}/{len(entries)}] {status:12s} {len(cur['models'])}模型 "
              f"{cur['messages']:3d}条 {(cur['title'] or '')[:40]}")
    me = api("/api/me").get("user", {})
    total_msgs = sum(x["messages"] for x in index)
    (META / "index.json").write_text(json.dumps({
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "account": {"email": me.get("email"), "id": me.get("id")},
        "total": len(index), "total_messages": total_msgs,
        "archived": sum(1 for x in index if x["archived"]),
        "conversations": index,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    write_readme(me, index, total_msgs)
    print(f"\n完成: {len(index)} 条会话 / {total_msgs} 条消息 → {OUT}")


def write_readme(me, index, total_msgs):
    archive = OUT.name
    today = datetime.now().strftime("%Y-%m-%d")
    exported = datetime.now().strftime("%Y-%m-%d %H:%M")
    archived = sum(1 for x in index if x["archived"])
    account = f"{me.get('email') or '?'}（`{me.get('id')}`）"

    readme = f"""---
title: "Arena.ai 对话导出｜{archive}"
description: "arena.ai export. Use the machine index first, then open only selected conversations."
type: readme
scope: export
source: arena.ai
archive_id: {archive}
status: export
updated: "{today}"
---

# Arena.ai 对话导出｜{archive}

> 这是导出的聊天记录。先用 `index.json` 或 `INDEX.md` 定位，再读单个 `md/` 文件。同一份对话只留 Markdown。

- 账号：{account}
- 导出时间：{exported}
- 规模：{len(index)} 会话 / {total_msgs} 消息 / {archived} 归档
- 机器索引：`{archive}/index.json`
- 人类目录：`{archive}/INDEX.md`

## 结构

| 路径 | 内容 |
|---|---|
| `md/` | 可读版 Markdown，每条回复标注模型名 |
| `files/` | 会话附件；本机保留，当前不进 Git |
| `index.json` | 机器会话清单（id / 标题 / 时间 / 模型 / 消息数 / 文件路径） |
| `INDEX.md` | 人类浏览用详细会话目录 |

## 定位方式

```bash
jq -r '.conversations[] | [(.createdAt // "")[0:10], .title, .md] | @tsv' {archive}/index.json | head
rg -n --color=never '关键词' {archive}/md
```

## 边界

- 这里的内容是历史证据；引用进 notes/writing 时保留来源路径，不把整份导出复制进 active surface。
- cookie / credential 文件只应留在本机并被 `.gitignore` 忽略；不得写入索引或正文。
"""

    catalog = ["## 会话清单", "",
               "| 日期 | 标题 | 模型 | 消息 | 归档 |", "|---|---|---|---|---|"]
    for x in sorted(index, key=lambda y: y["createdAt"] or "", reverse=True):
        t = (x["title"] or "").replace("|", "/").replace("\n", " ")[:60]
        catalog.append(f"| {(x['createdAt'] or '')[:10]} | {t} | {', '.join(m or '?' for m in x['models'][:2])} "
                       f"| {x['messages']} | {'是' if x['archived'] else ''} |")

    detail = "\n".join(catalog)
    index_doc = f"""---
title: "Arena.ai 会话目录｜{archive}"
description: "Human-readable detailed catalog for the arena.ai export. Use index.json for machine filtering when available."
type: index
scope: export
source: arena.ai
archive_id: {archive}
status: export
updated: "{today}"
---

# Arena.ai 会话目录｜{archive}

> 这是详细目录，放在单独文件里，避免 README 变成几百行的上下文墙。机器筛选优先用 `index.json`；本文件适合人类浏览和确认候选。

{detail}
"""
    (META / "README.md").write_text(readme, encoding="utf-8")
    (META / "INDEX.md").write_text(index_doc, encoding="utf-8")


def verify():
    idx = json.loads((META / "index.json").read_text())
    convs = idx["conversations"]
    bad = []
    for c in convs:
        mp = OUT / c["md"]
        if not mp.exists():
            bad.append((c["id"], "missing md")); continue
        raw_rel = c.get("raw")
        if not raw_rel:
            continue
        rp = OUT / raw_rel
        if not rp.exists():
            continue
        d = json.loads(rp.read_text())
        msgs = d.get("messages") or []
        md = re.sub(r"\s+", " ", mp.read_text(encoding="utf-8"))
        for m in msgs:
            txt = split_content(m)[0].strip()
            if len(txt) < 20:
                continue
            if re.sub(r"\s+", " ", txt)[:120] not in md:
                bad.append((c["id"], "content missing in md"))
                break
    print(f"index {len(convs)} 条 | raw {len(list(RAW.glob('*.json')))} | md {len(list(MD.glob('*.md')))} "
          f"| files {len(list(FILES.iterdir()))} | 问题 {len(bad)}")
    for b in bad[:5]:
        print("  ", b)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify-only", action="store_true")
    a = ap.parse_args()
    verify() if a.verify_only else (export(), verify())
