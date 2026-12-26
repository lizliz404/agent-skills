#!/usr/bin/env python3
"""幕布导出重构：把 8 层深的原始树压成 3 层、9 个桶，并重写图片链接。

输入  ~/thinkerdoerprompter/pre-notes/mubu/manifest.json，正文在同一目录
输出  内容目录下的 _v2/。没有 raw 的文档不复制 JSON。
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

_SKILL = Path(__file__).resolve().parents[2]
if str(_SKILL) not in sys.path:
    sys.path.insert(0, str(_SKILL))
from archive_paths import mubu

SRC = mubu()
MANIFEST = SRC / "manifest.json"
OUT = SRC / "_v2"
IMG = SRC / "images"

# ---- 目录映射：源目录前缀 → 目标桶（按长度倒序匹配）----
M = [
    # 00
    ("_今日速记", "00 · 速记"),
    # 01 学习与方法
    ("以前/以前  1/大学", "01 · 学习与方法/大学"),
    ("以前/以前  1/英语  1.0", "01 · 学习与方法/英语"),
    ("以前/以前  1/树成林课程", "01 · 学习与方法/树成林课程"),
    ("以前/以前  1/23 暑", "01 · 学习与方法/假期规划"),
    ("以前/以前  1/24 冬", "01 · 学习与方法/假期规划"),
    ("以前/以前  1/自我介绍", "01 · 学习与方法/自我介绍"),
    # 02 读书与影视
    ("以前/以前  1/读书/虚构类/龙族", "02 · 读书与影视/虚构 · 龙族"),
    ("以前/以前  1/读书/虚构类", "02 · 读书与影视/虚构 · 其他"),
    ("以前/以前  1/读书", "02 · 读书与影视/非虚构"),
    ("以前/以前  1/预看书的导图", "02 · 读书与影视/导图笔记"),
    ("以前/以前2/句池", "02 · 读书与影视/句池"),
    ("以前/以前2/电影     音乐/电影", "02 · 读书与影视/影视 · 电影"),
    ("以前/以前2/电影     音乐/番剧", "02 · 读书与影视/影视 · 番剧"),
    ("以前/以前2/电影     音乐/纪录片", "02 · 读书与影视/影视 · 纪录片"),
    ("以前/以前2/电影     音乐", "02 · 读书与影视/音乐"),
    ("读书", "02 · 读书与影视/非虚构"),
    # 03 观察
    ("观察/观察 - I 类/观察 - 大牌", "03 · 观察/大牌"),
    ("观察/观察 - I 类/市场", "03 · 观察/市场"),
    ("观察/观察 - I 类/现实服务", "03 · 观察/现实服务"),
    ("观察/观察 - I 类/职场", "03 · 观察/职场"),
    ("观察/观察 - I 类/需求需求需求", "03 · 观察/需求"),
    ("观察/观察 - I 类", "03 · 观察/大牌"),
    ("观察/观察 - II 类/自己", "00 · 自己"),
    ("观察/观察 - II 类/学习", "03 · 观察/学习"),
    ("观察/观察 - II 类", "00 · 自己"),
    ("观察/穷", "00 · 穷"),
    ("观察/自我思考", "00 · 自我思考"),
    ("观察/观察 - 其他", "03 · 观察/城市与其他"),
    ("观察", "03 · 观察/城市与其他"),
    # 04 生产
    ("生产/代写/黑奴  2.0", "04 · 生产/代写 · 黑奴"),
    ("生产/代写/黑奴", "04 · 生产/代写 · 黑奴"),
    ("生产/代写/代写Roadmap", "04 · 生产/代写 · Roadmap"),
    ("生产/代写/运营", "04 · 生产/代写 · 运营"),
    ("生产/代写", "04 · 生产/代写 · 黑奴"),
    ("生产/Dev", "04 · 生产/Dev"),
    ("生产/投资", "04 · 生产/投资"),
    ("生产/决策", "04 · 生产/决策"),
    ("生产/百忧解", "04 · 生产/百忧解"),
    ("生产/AI - MultiModal", "04 · 生产/AI 与多模态"),
    ("生产/其他/项目 - 曾经", "04 · 生产/短视频与带货"),
    ("生产/其他", "04 · 生产/其他"),
    ("生产", "04 · 生产/其他"),
    # 05 IP
    ("以前/以前2/IP 1.0/IP  高考/#高考/杂/阶段1️⃣：前12", "05 · IP/历史 · 高考期/阶段1 前12"),
    ("以前/以前2/IP 1.0/IP  高考/#高考/杂/前期（xhs）", "05 · IP/历史 · 高考期/前期 xhs"),
    ("以前/以前2/IP 1.0/IP  高考/#高考/杂/拉片", "05 · IP/历史 · 高考期/拉片"),
    ("以前/以前2/IP 1.0/IP  高考/#高考/杂", "05 · IP/历史 · 高考期/杂"),
    ("以前/以前2/IP 1.0/IP  高考/#高考/阶段2️⃣/短&技巧类", "05 · IP/历史 · 高考期/阶段2 短技巧"),
    ("以前/以前2/IP 1.0/IP  高考/#高考/阶段2️⃣/抄2.0", "05 · IP/历史 · 高考期/阶段2 抄2"),
    ("以前/以前2/IP 1.0/IP  高考/#高考/阶段2️⃣/抄", "05 · IP/历史 · 高考期/阶段2 抄"),
    ("以前/以前2/IP 1.0/IP  高考/#高考/阶段2️⃣/情绪类", "05 · IP/历史 · 高考期/阶段2 情绪"),
    ("以前/以前2/IP 1.0/IP  高考/#高考/阶段2️⃣/Matt类", "05 · IP/历史 · 高考期/阶段2 Matt"),
    ("以前/以前2/IP 1.0/IP  高考/#高考/阶段2️⃣/长", "05 · IP/历史 · 高考期/阶段2 长"),
    ("以前/以前2/IP 1.0/IP  高考/#高考/阶段2️⃣", "05 · IP/历史 · 高考期/阶段2 杂"),
    ("以前/以前2/IP 1.0/IP  高考/#高考/迭代", "05 · IP/历史 · 高考期/迭代"),
    ("以前/以前2/IP 1.0/IP  高考/前期/产品思维导图", "05 · IP/历史 · 高考期/前期 产品思维导图"),
    ("以前/以前2/IP 1.0/IP  高考/前期/小红书", "05 · IP/历史 · 高考期/前期 小红书"),
    ("以前/以前2/IP 1.0/IP  高考/前期", "05 · IP/历史 · 高考期/前期 杂"),
    ("以前/以前2/IP 1.0/IP  高考", "05 · IP/历史 · 高考期/杂"),
    ("以前/以前2/IP 1.0/干货&思考类", "05 · IP/历史 · 高考期/干货与思考"),
    ("以前/以前2/IP 1.0", "05 · IP/历史 · 高考期/杂"),
    ("以前/以前2/文字/已发", "05 · IP/历史 · 早期文字/已发"),
    ("以前/以前2/文字", "05 · IP/历史 · 早期文字"),
    ("以前/以前2/自文  （24", "00 · 自述"),
    ("IP/IP - 观察/样本库/样本 - 大IP", "05 · IP/观察 · 样本库/大IP"),
    ("IP/IP - 观察/样本库", "05 · IP/观察 · 样本库"),
    ("IP/IP - 观察", "05 · IP/观察 · 样本库"),
    ("IP/输出/文章 + 灵感/AI", "05 · IP/输出 · AI"),
    ("IP/输出/文章 + 灵感/发疯", "05 · IP/输出 · 发疯"),
    ("IP/输出/文章 + 灵感/语言", "05 · IP/输出 · 语言"),
    ("IP/输出/文章 + 灵感/IP", "05 · IP/输出 · IP"),
    ("IP/输出/文章 + 灵感/区块链", "05 · IP/输出 · 区块链"),
    ("IP/输出/文章 + 灵感/孵化", "05 · IP/输出 · 孵化"),
    ("IP/输出/文章 + 灵感", "05 · IP/输出 · 文章与灵感"),
    ("IP/输出/素材 _ 灵感", "05 · IP/输出 · 素材与灵感"),
    ("IP/输出/私教", "05 · IP/输出 · 私教"),
    ("IP/输出", "05 · IP/输出"),
    ("IP/RoadMap", "05 · IP/RoadMap"),
    ("IP", "05 · IP/输出"),
    # 06 日志
    ("以前/思幸/随记/24，1.13 - 6.20", "06 · 日志/随记 · 思幸/24 1.13-6.20"),
    ("以前/思幸/随记/24，6.20 - 10.1", "06 · 日志/随记 · 思幸/24 6.20-10.1"),
    ("以前/思幸/随记/24，10.2 - 1.4", "06 · 日志/随记 · 思幸/24 10.2-1.4"),
    ("以前/思幸/随记", "06 · 日志/随记 · 思幸"),
    ("以前/思幸/反思+小确幸（23暑）/反思", "06 · 日志/反思与小确幸/反思"),
    ("以前/思幸/反思+小确幸（23暑）/小确幸", "06 · 日志/反思与小确幸/小确幸"),
    ("以前/思幸/反思+小确幸（23暑）", "06 · 日志/反思与小确幸"),
    ("以前/思幸", "06 · 日志/随记 · 思幸"),
    ("日志/日📝记/日记  大", "06 · 日志/日记/大日记"),
    ("日志/日📝记/日记 - 深圳", "06 · 日志/日记/深圳"),
    ("日志/日📝记", "06 · 日志/日记"),
    ("日志/25初 Turmoil Phase", "00 · Turmoil Phase"),
    ("日志/日志 - 心", "00 · 心"),
    ("日志/奇思 - 妙想", "06 · 日志/奇思与多棱镜"),
    ("日志/多棱镜", "06 · 日志/奇思与多棱镜"),
    ("日志/晨 - 练", "06 · 日志/晨练"),
    ("日志", "06 · 日志/日记"),
    # 07 反思
    ("反思/反思 - 时刻", "07 · 反思/时刻反思"),
    ("反思", "07 · 反思/大复盘"),
    # 08 交流
    ("交流/24/交流 - 杭师大", "08 · 交流/24 · 杭师大"),
    ("交流/24", "08 · 交流/24"),
    ("交流/25", "08 · 交流/25"),
    ("交流/Productive", "08 · 交流/Productive"),
    ("交流/长谈", "08 · 交流/长谈"),
    ("交流", "08 · 交流"),
    # 09 档案
    ("以前/做法", "09 · 档案/生活做法"),
    ("以前/以前2/杂", "09 · 档案/杂"),
    ("以前/以前2/实验思维", "09 · 档案/实验思维"),
    ("以前/以前  1/骚钱树林", "09 · 档案/骚钱树林"),
    ("以前", "09 · 档案/早期杂项"),
]
M = sorted(((a, b) for a, b in M), key=lambda x: -len(x[0]))

SERIES = re.compile(r"^(.*?)(\d{1,2})$")


def target_group(rel_parent: str) -> str:
    for pre, dst in M:
        if rel_parent == pre or rel_parent.startswith(pre + "/"):
            return dst
    return "02 · 读书与影视/未收纳"


def clean(name: str) -> str:
    name = re.sub(r"[\s\u3000]+", " ", name).strip()
    return name.strip(" .")


def first_text(nodes):
    stack = list(nodes)
    while stack:
        n = stack.pop(0)
        t = re.sub(r"<[^>]+>", "", n.get("text") or "").strip()
        if t:
            return t
        stack = (n.get("children") or []) + stack
    return ""


def main():
    man = json.loads(MANIFEST.read_text())
    docs = man["docs"]
    plans = []
    for m in docs:
        src_md = Path(m["md"])
        rel_parent = str(src_md.parent.relative_to("md"))
        rel_parent = "" if rel_parent == "." else rel_parent
        group = target_group(rel_parent)
        stem = src_md.stem
        name = clean(stem)
        src_raw = Path(m["raw"]) if m.get("raw") else None
        if name.startswith("untitled") and src_raw and (SRC / src_raw).is_file():
            raw = json.loads((SRC / src_raw).read_text())
            t = first_text(raw.get("nodes") or [])
            name = "空文档 " + m["docId"] if not t else clean(re.sub(r"<[^>]+>", "", t))[:40]
        plans.append({"docId": m["docId"], "group": group, "name": name,
                      "src_md": src_md, "src_raw": src_raw})

    # 同名去重（同组内）
    seen = defaultdict(int)
    for p in plans:
        seen[(p["group"], p["name"])] += 1
    for p in plans:
        if seen[(p["group"], p["name"])] > 1:
            p["name"] = f"{p['name']} {p['docId']}"

    # 数字系列补零（同组同前缀 ≥3 个）
    buckets = defaultdict(list)
    for p in plans:
        mm = SERIES.match(p["name"])
        if mm:
            buckets[(p["group"], mm.group(1))].append(p)
    for (grp, pre), items in buckets.items():
        if len(items) >= 3:
            width = max(len(SERIES.match(i["name"]).group(2)) for i in items)
            for i in items:
                n = SERIES.match(i["name"]).group(2)
                i["name"] = f"{pre}{n.zfill(max(2, width))}"

    (OUT / "md").mkdir(parents=True, exist_ok=True)
    out_docs = []
    for p in plans:
        dst_dir = OUT / "md" / p["group"]
        dst_dir.mkdir(parents=True, exist_ok=True)
        md_path = dst_dir / f"{p['name']}.md"
        text = (SRC / p["src_md"]).read_text(encoding="utf-8")
        prefix = os.path.relpath(IMG, md_path.parent)
        text = text.replace("](images/", f"]({prefix}/")
        md_path.write_text(text, encoding="utf-8")

        entry = {"docId": p["docId"], "name": p["name"], "group": p["group"],
                 "md": str(md_path.relative_to(OUT))}
        src_raw = p["src_raw"]
        if src_raw and (SRC / src_raw).is_file():
            raw_dir = OUT / "raw" / p["group"]
            raw_dir.mkdir(parents=True, exist_ok=True)
            (raw_dir / f"{p['name']}.json").write_text((SRC / src_raw).read_text(encoding="utf-8"),
                                                       encoding="utf-8")
            entry["raw"] = str(raw_dir.relative_to(OUT) / f"{p['name']}.json")
        out_docs.append(entry)

    (OUT / "manifest.json").write_text(json.dumps({
        "exportedAt": man.get("exportedAt"), "restructuredAt": __import__("subprocess").run(
            ["date", "-Iseconds"], capture_output=True, text=True).stdout.strip(),
        "stats": man["stats"], "docs": out_docs}, ensure_ascii=False, indent=1), encoding="utf-8")

    c = Counter(d["group"] for d in out_docs)
    print(f"生成 {len(out_docs)} 篇 → {OUT}")
    for k in sorted(c):
        print(f"  {k:44s} {c[k]:4d}")


if __name__ == "__main__":
    main()
