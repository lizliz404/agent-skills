#!/usr/bin/env python3
"""把 raw/*.json 渲染成可读 Markdown（含思考过程、引用来源、附件），下载图片/附件，并重建 README/INDEX 路由。"""
import json, os, glob, re, sys, urllib.request, urllib.parse
from datetime import datetime
from pathlib import Path

_SKILL = Path(__file__).resolve().parents[2]
if str(_SKILL) not in sys.path:
    sys.path.insert(0, str(_SKILL))
from archive_paths import split_roots


def lnk(rel):
    return urllib.parse.quote(rel)

CONTENT, META = split_roots("YUANBAO_OUT", "YUANBAO_META", Path(__file__).resolve().parent.name)
OUT, META_S = str(CONTENT), str(META)
RAW, MD, FILES = (os.path.join(OUT, d) for d in ("raw", "md", "files"))
for d in (MD, FILES):
    os.makedirs(d, exist_ok=True)

JAR = "; ".join(f'{c["name"]}={c["value"]}' for c in json.load(open(os.path.join(OUT, "yuanbao-cookies.json"))))
MEDIA = json.load(open(os.path.join(META_S, "media.json"))) if os.path.exists(os.path.join(META_S, "media.json")) else {}
HDRS = {"Cookie": JAR, "Referer": "https://yuanbao.tencent.com/",
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/141.0 Safari/537.36"}


def grab(url, name):
    """下载附件，已存在则跳过；返回相对路径。"""
    safe = re.sub(r"[\\/:*?\"<>|]", "_", name)[:120]
    dst = os.path.join(FILES, safe)
    if not os.path.exists(dst) or os.path.getsize(dst) < 100:
        try:
            req = urllib.request.Request(url, headers=HDRS)
            with urllib.request.urlopen(req, timeout=90) as r, open(dst, "wb") as f:
                f.write(r.read())
        except Exception as e:
            return None, repr(e)[:120]
    return os.path.join("files", safe), None


def human_text(c):
    if c.get("displayPrompt"):
        return c["displayPrompt"]
    if c.get("speech") and not c.get("speechesV2"):
        return c["speech"]
    parts = []
    for s in c.get("speechesV2") or []:
        for b in s.get("content") or []:
            if b.get("type") == "text":
                parts.append(b.get("msg") or "")
    t = "\n\n".join(p for p in parts if p.strip())
    return t or c.get("speech") or ""


def render(c, conv_id):
    spk = c.get("speaker")
    ts = c.get("createTime")
    when = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else ""
    body, refs, notes = [], [], []

    for s in c.get("speechesV2") or []:
        for b in s.get("content") or []:
            t = b.get("type")
            if t == "text":
                if b.get("msg", "").strip():
                    body.append(b["msg"])
            elif t == "think":
                body.append(f"> **{b.get('title') or '思考过程'}**\n>\n" +
                            "\n".join("> " + ln for ln in (b.get("content") or "").splitlines()))
            elif t == "searchGuid":
                docs = b.get("docs") or []
                if docs:
                    refs.append((b.get("title") or "引用", docs))
            elif t in ("image", "pdf", "file", "doc", "video", "audio"):
                rec = MEDIA.get(b.get("mediaId") or "") or {}
                rel = rec.get("rel")
                label = b.get("fileName") or rec.get("name") or t
                if rel and os.path.exists(os.path.join(OUT, rel)):
                    body.append(f"![{label}]({lnk(rel)})" if t == "image" else f"[📎 {label}]({lnk(rel)})")
                else:
                    body.append(f"[📎 {label}]({b.get('url','')})  <!-- 未落盘: {rec.get('status')} -->")
            elif t == "prompt_url_card":
                body.append(f"[🔗 {b.get('title')}]({b.get('url')})"
                            + (f" — {b.get('source')}" if b.get("source") else ""))
            else:
                notes.append(f"未渲染块类型: {t}")

        # 卡片通道（视频/音乐/书/影/文章解析），信息只在 extra 里
        ex = s.get("extra") or {}
        cards = []
        for r in (ex.get("replaces") or []):
            cards += (r.get("multimedias") or [])
        for m in (ex.get("multiMediaParseResultList") or []):
            cards.append(m.get("multimedia") or {})
        for m in (ex.get("extractMultiMedia") or []):
            cards.append(m)
        for m in cards:
            title = m.get("title") or m.get("fileName") or m.get("type")
            link = m.get("jumpUrl") or m.get("url") or ""
            rec = MEDIA.get(m.get("mediaId") or "") or {}
            desc = (m.get("desc") or m.get("description") or "").strip().replace("\n", " ")
            icept = f"![{title}]({lnk(rec['rel'])})" if rec.get("rel") and os.path.exists(os.path.join(OUT, rec["rel"])) and str(rec.get("status")) == "ok" else ""
            body.append(f"{icept}\n\n[▶ {title}]({link})" + (f"\n> {desc[:180]}" if desc else ""))

    head = "## 👤 我" if spk == "human" else "## 🤖 元宝"
    if when:
        head += f"　`{when}`"
    out = [head, ""] + body
    for title, docs in refs:
        out += ["", f"**{title}**", ""]
        for i, d in enumerate(docs, 1):
            out.append(f"{i}. [{d.get('title')}]({d.get('url')})"
                       + (f"（{d.get('sourceName')}）" if d.get("sourceName") else ""))
    if notes:
        out += ["", "<!-- " + " | ".join(notes) + " -->"]
    return "\n\n".join(out) + "\n"


def main():
    files = sorted(glob.glob(os.path.join(RAW, "*.json")),
                   key=lambda p: (json.load(open(p)).get("_meta") or {}).get("firstRepliedAt") or 0)
    rows, stats = [], {"conv": 0, "turn": 0, "attach": 0, "attfail": 0}
    for p in files:
        d = json.load(open(p))
        m = d.get("_meta") or {}
        convs = sorted(d.get("convs") or [], key=lambda c: c.get("index") or 0)
        if not convs:
            continue
        ts = m.get("firstRepliedAt") or m.get("lastRepliedAt") or 0
        date = datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else "0000-00-00"
        title = m.get("title") or m.get("sessionTitle") or "未命名"
        when = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else ""
        model = m.get("chatModelId") or m.get("modelId") or ""
        group = m.get("_group") or "未分组"
        doc = [f"# {title}", "",
               f"- 时间：{when}　·　模型：`{model}`　·　{len(convs)} 轮　·　分组：**{group}**",
               f"- id：`{d.get('id')}`", "", "---", ""]
        for c in convs:
            doc.append(render(c, d.get("id") or ""))
            doc.append("---\n")
        mdname = os.path.splitext(os.path.basename(p))[0] + ".md"
        open(os.path.join(MD, mdname), "w").write("\n".join(doc))
        stats["conv"] += 1
        stats["turn"] += len(convs)
        rows.append((date, title, len(convs), model, group, mdname))
        print(f"{mdname[:70]}", flush=True)

    archive = os.path.basename(os.path.abspath(OUT))
    today = datetime.now().strftime("%Y-%m-%d")
    exported = datetime.now().strftime("%Y-%m-%d %H:%M")
    readme = f"""---
title: "腾讯元宝对话导出｜{archive}"
description: "tencent-yuanbao export. Use the machine index first, then open only selected conversations."
type: readme
scope: export
source: tencent-yuanbao
archive_id: {archive}
status: export
updated: "{today}"
---

# 腾讯元宝对话导出｜{archive}

> 这是导出的聊天记录。先用 `index.json` 或 `INDEX.md` 定位，再读单个 `md/` 文件。同一份对话只留 Markdown。

- 账号：账号身份未写入索引；不要仅凭目录名猜具体邮箱
- 导出时间：{exported}
- 规模：{stats['conv']} 会话 / {stats['turn']} 轮
- 机器索引：`{archive}/index.json`
- 人类目录：`{archive}/INDEX.md`

## 结构

| 路径 | 内容 |
|---|---|
| `md/` | 渲染后的可读 Markdown |
| `files/` | 对话里的图片与 PDF 等附件 |
| `index.json` | 机器会话清单（id / 标题 / 分组 / 轮次 / 文件名） |
| `INDEX.md` | 人类浏览用分组汇总与详细会话目录 |

## 定位方式

```bash
jq -r '.conversations[] | [.file[0:10], .group, .title, ("md/" + (.file | sub("\\\\.json$"; ".md")))] | @tsv' {archive}/index.json | head
rg -n --color=never '关键词' {archive}/md
```

## 边界

- 这里的内容是历史证据；引用进 notes/writing 时保留来源路径，不把整份导出复制进 active surface。
- cookie / credential 文件只应留在本机并被 `.gitignore` 忽略；不得写入索引或正文。
- 分组名在 `groups.json`。不再另放 `raw/` 或 `groups/`。
"""

    bygroup = {}
    for date, title, n, model, group, mdname in rows:
        bygroup.setdefault(group, []).append((date, title, n, mdname))
    detail = ["## 分组", "", "| 分组 | 会话数 | 轮次 |", "|---|---|---|"]
    for g, items in sorted(bygroup.items(), key=lambda kv: -len(kv[1])):
        detail.append(f"| {g.replace('|','｜')} | {len(items)} | {sum(x[2] for x in items)} |")
    detail.append(f"\n合计 **{stats['conv']} 条会话 / {stats['turn']} 轮**\n")
    detail.extend(["## 全部会话", "", "| 日期 | 标题 | 分组 | 轮次 | 模型 | 文件 |", "|---|---|---|---|---|---|"])
    for date, title, n, model, group, mdname in rows:
        detail.append(f"| {date} | {title.replace('|','｜')} | {group.replace('|','｜')} | {n} | `{model}` | [{mdname}](md/{urllib.parse.quote(mdname)}) |")

    index_doc = f"""---
title: "腾讯元宝会话目录｜{archive}"
description: "Human-readable detailed catalog for the tencent-yuanbao export. Use index.json for machine filtering when available."
type: index
scope: export
source: tencent-yuanbao
archive_id: {archive}
status: export
updated: "{today}"
---

# 腾讯元宝会话目录｜{archive}

> 这是详细目录，放在单独文件里，避免 README 变成几百行的上下文墙。机器筛选优先用 `index.json`；本文件适合人类浏览和确认候选。

{chr(10).join(detail)}
"""
    with open(os.path.join(META_S, "README.md"), "w", encoding="utf-8") as f:
        f.write(readme)
    with open(os.path.join(META_S, "INDEX.md"), "w", encoding="utf-8") as f:
        f.write(index_doc)
    removed = 0
    for p in files:
        stem = os.path.splitext(os.path.basename(p))[0]
        if os.path.isfile(os.path.join(MD, stem + ".md")):
            os.remove(p)
            removed += 1
    print(f"\n{stats['conv']} 会话 / {stats['turn']} 轮 → md/、README.md 与 INDEX.md；去掉 {removed} 份已有 Markdown 的 JSON")


if __name__ == "__main__":
    import urllib.parse
    main()
