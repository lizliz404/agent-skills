#!/usr/bin/env python3
"""幕布全量导出 v2：Markdown + 原始节点 JSON + 图片文件 + manifest。

相对仓库自带 export-tree 的增量：
  - 图片节点（node["images"]）下载到 images/，Markdown 里改成本地相对链接
  - 无标题文档命名为 untitled-<docId>；同名冲突追加 docId，绝不覆盖
  - heading / taskStatus / deadline / remindAt 保留
  - 空文档（0 节点）单独计入 manifest，不算失败

用法: python mubu_full_export.py [输出目录]
"""
import importlib.util
import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import requests  # noqa: E402

from mubu.client import MubuClient  # noqa: E402
from mubu.convert import _safe_filename  # noqa: E402

_paths_file = Path(__file__).resolve().parents[2] / "archive_paths.py"
_spec = importlib.util.spec_from_file_location("archive_paths", _paths_file)
_paths = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_paths)

OUT = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else _paths.mubu()
META = Path(os.environ["MUBU_META"]) if os.environ.get("MUBU_META") else _paths.mubu()
MD, RAW, IMG = OUT / "md", OUT / "raw", OUT / "images"
for d in (MD, RAW, IMG):
    d.mkdir(parents=True, exist_ok=True)

client = MubuClient()
if not client.token:
    sys.exit("没有可用 token：先跑 /tmp/mubu_grab.py 从浏览器取 token")

stats = {"docs": 0, "empty": 0, "folders": 0, "errors": 0,
         "images": 0, "images_failed": 0, "image_bytes": 0, "collisions": 0}
manifest, img_lock, patched = [], threading.Lock(), set()


def fetch_image(uri: str) -> str | None:
    """下载单张图，返回文件名；失败返回 None。"""
    fname = uri.rsplit("/", 1)[-1]
    dst = IMG / fname
    with img_lock:
        if fname in patched or dst.exists():
            patched.add(fname)
            return fname
    try:
        r = requests.get(uri, headers={"Jwt-Token": client.token,
                                       "Referer": "https://mubu.com/"}, timeout=40)
        if r.status_code != 200 or not r.content:
            with img_lock:
                stats["images_failed"] += 1
            return None
        tmp = dst.with_suffix(dst.suffix + ".part")
        tmp.write_bytes(r.content)
        tmp.replace(dst)
        with img_lock:
            patched.add(fname)
            stats["images"] += 1
            stats["image_bytes"] += len(r.content)
        return fname
    except Exception:  # noqa: BLE001
        with img_lock:
            stats["images_failed"] += 1
        return None


def render(node: dict, level: int, pool: ThreadPoolExecutor, out: list[str]) -> None:
    text = (node.get("text") or "").replace("\n", " ").strip()
    indent = "  " * level
    heading = node.get("heading")
    task = node.get("taskStatus") or node.get("finish") or node.get("checked")
    body = f"**{text}**" if heading else text
    if task:
        done = node.get("finish") is True or node.get("checked") is True or node.get("taskStatus") in (1, True)
        body = f"[{'x' if done else ' '}] {body}"
    if node.get("deadline"):
        body += f"  ⏰{node['deadline']}"
    out.append(f"{indent}- {body}" if body else f"{indent}-")

    for uri in node.get("images") or []:
        if isinstance(uri, dict):
            uri = uri.get("uri")
        if not uri:
            continue
        out.append(f"{indent}  ![{Path(uri).stem}](images/{uri.rsplit('/', 1)[-1]})")
        pool.submit(fetch_image, uri)

    for child in node.get("children") or []:
        render(child, level + 1, pool, out)

    note = node.get("note")
    if note:
        for line in str(note).splitlines():
            out.append(f"{indent}> {line}")
    out.append("")


_reserved: set[Path] = set()


def unique(path: Path, doc_id: str) -> Path:
    """拼路径时先占位，避免"检查时都还不存在 → 后写覆盖先写"。"""
    if path not in _reserved and not path.exists():
        _reserved.add(path)
        return path
    stats["collisions"] += 1
    alt = path.with_name(f"{path.stem}-{doc_id}{path.suffix}")
    _reserved.add(alt)
    return alt


raw_docs: list[tuple[str, str, list[dict], Path, Path]] = []


def walk(folder_id: str, md_dir: Path, raw_dir: Path) -> None:
    md_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    try:
        data = client.get_list(folder_id)
    except Exception as e:  # noqa: BLE001
        print(f"  ! 列目录失败 {folder_id}: {e}", file=sys.stderr)
        stats["errors"] += 1
        return
    for d in data.get("documents") or data.get("docs") or []:
        doc_id, name = d.get("id"), (d.get("name") or "").strip()
        try:
            doc = client.get_doc(doc_id)
        except Exception as e:  # noqa: BLE001
            print(f"  ! 读取失败 {doc_id} {name}: {e}", file=sys.stderr)
            stats["errors"] += 1
            continue
        stem = _safe_filename(name) if name else f"untitled-{doc_id}"
        raw_docs.append((doc_id, name or stem, doc.get("nodes") or [],
                         unique(md_dir / f"{stem}.md", doc_id),
                         unique(raw_dir / f"{stem}.json", doc_id)))
    for f in data.get("folders") or []:
        fname = (f.get("name") or "").strip() or f"folder-{f.get('id')}"
        sub = _safe_filename(fname)
        stats["folders"] += 1
        walk(f.get("id"), md_dir / sub, raw_dir / sub)


print("遍历根目录 0 …")
walk("0", MD, RAW)
print(f"拿到 {len(raw_docs)} 篇，开始渲染 + 下图片 …")

with ThreadPoolExecutor(max_workers=8) as pool:
    for doc_id, name, nodes, md_path, raw_path in raw_docs:
        raw_path.write_text(json.dumps({"docId": doc_id, "name": name, "nodes": nodes},
                                       ensure_ascii=False, indent=1), encoding="utf-8")
        lines = [f"# {name}", ""]
        for n in nodes:
            render(n, 0, pool, lines)
        md_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
        stats["docs"] += 1
        if not nodes or not any(n.get("children") or (n.get("text") or "").strip() for n in nodes):
            stats["empty"] += 1
        manifest.append({"docId": doc_id, "name": name,
                         "md": str(md_path.relative_to(OUT)), "raw": str(raw_path.relative_to(OUT))})

(META / "manifest.json").write_text(json.dumps({
    "exportedAt": __import__("subprocess").run(["date", "-Iseconds"], capture_output=True,
                                               text=True).stdout.strip(),
    "source": "mubu.com / api2.mubu.com v3",
    "stats": stats, "docs": manifest,
}, ensure_ascii=False, indent=1), encoding="utf-8")

print(f"完成: {stats['docs']} 篇（空文档 {stats['empty']}）/ {stats['folders']} 文件夹 / "
      f"{stats['errors']} 个读取错误 / 同名冲突改名 {stats['collisions']}")
print(f"图片: {stats['images']} 张（{stats['image_bytes'] / 1048576:.0f} MB）"
      f"，失败 {stats['images_failed']}")
print(f"输出: {OUT}")
