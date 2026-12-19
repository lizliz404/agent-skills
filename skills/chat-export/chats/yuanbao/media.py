#!/usr/bin/env python3
"""把所有媒体通道的资源落盘：content 块 + speechesV2[].extra.{replaces,parse,extract}。

命名规则 <mediaId8>_<安全文件名>，杜绝同名覆盖。
产出 media.json: key -> {rel, type, name, url, status, bytes}
status: ok / link_only(视频等只记链接) / fail
"""
import json, os, glob, re, hashlib, sys, urllib.request, urllib.error, collections
from pathlib import Path

_SKILL = Path(__file__).resolve().parents[2]
if str(_SKILL) not in sys.path:
    sys.path.insert(0, str(_SKILL))
from archive_paths import split_roots

CONTENT, META = split_roots("YUANBAO_OUT", "YUANBAO_META", Path(__file__).resolve().parent.name)
OUT, META_S = str(CONTENT), str(META)
RAW, FILES = os.path.join(OUT, "raw"), os.path.join(OUT, "files")
os.makedirs(FILES, exist_ok=True)
JAR = "; ".join(f'{c["name"]}={c["value"]}' for c in json.load(open(os.path.join(OUT, "yuanbao-cookies.json"))))
HDRS = {"Cookie": JAR, "Referer": "https://yuanbao.tencent.com/",
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/141.0 Safari/537.36"}
LINK_ONLY = {"video", "videoBoxV2", "audio", "music", "film", "book", "live", "miniprogram"}


def safe(s, n=90):
    s = re.sub(r"[\\/:*?\"<>|\n\r\t]", "_", s or "").strip()
    return s[:n] or "file"


def key_of(media_id, url):
    return media_id or hashlib.md5(url.encode()).hexdigest()[:12]


# 单个附件上限：超过就只留链接，不落盘。
# 由来：2025-09 那批会话里挂着 torch.save 的模型权重（单文件 1–3GB），
# 一次全量下载吃掉 15.3GB；旧实现 r.read() 还会把整个文件塞进内存。
MAX_BYTES = 50 * 1024 * 1024


def get(url, dst=None):
    """返回 (content_type, data|None, size)。data 为 None 表示超过上限、未下载。"""
    req = urllib.request.Request(url, headers=HDRS)
    with urllib.request.urlopen(req, timeout=120) as r:
        ct = r.headers.get("Content-Type", "")
        cl = r.headers.get("Content-Length")
        if cl and cl.isdigit() and int(cl) > MAX_BYTES:
            return ct, None, int(cl)
        buf = bytearray()
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            buf.extend(chunk)
            if len(buf) > MAX_BYTES:
                return ct, None, len(buf)
        return ct, bytes(buf), len(buf)


def grab_media(mid, name, url, kind):
    """返回 (rel, status, bytes, ct)"""
    key = key_of(mid, url)
    fn = f"{key[:8]}_{safe(name)}"
    dst = os.path.join(FILES, fn)
    if os.path.exists(dst) and os.path.getsize(dst) > 100:
        return os.path.join("files", fn), "ok", os.path.getsize(dst), "cached"
    try:
        ct, data, size = get(url)
    except urllib.error.HTTPError as e:
        return None, f"fail:{e.code}", 0, ""
    except Exception as e:
        return None, f"fail:{type(e).__name__}", 0, ""
    if data is None:
        return None, f"skip:too_large({size // 1048576}MB)", 0, ct
    if "text/html" in ct:
        return None, "fail:html", 0, ct
    if kind in LINK_ONLY and len(data) > 3_000_000:
        return None, "link_only", len(data), ct
    if not fn.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf")) and "/" in ct:
        ext = ct.split("/")[-1].split(";")[0]
        if ext and len(ext) < 6:
            fn = f"{key[:8]}_{safe(name)}.{ext}"
            dst = os.path.join(FILES, fn)
    with open(dst, "wb") as f:
        f.write(data)
    return os.path.join("files", fn), "ok", len(data), ct


def main():
    media = {}
    cnt = collections.Counter()
    seen_media = collections.defaultdict(list)   # mid -> [paths]
    for path in sorted(glob.glob(os.path.join(RAW, "*.json"))):
        d = json.load(open(path))
        conv = os.path.basename(path)
        for c in d.get("convs") or []:
            for s in (c.get("speechesV2") or []):
                # A. content 块
                for b in (s.get("content") or []):
                    if b.get("type") not in ("image", "pdf", "file", "doc", "video", "audio", "ppt", "word", "excel"):
                        continue
                    mid = b.get("mediaId")
                    key = key_of(mid, b.get("url", ""))
                    rel, st, n, ct = grab_media(mid, b.get("fileName") or b["type"], b.get("url", ""), b["type"])
                    media.setdefault(key, {"channel": "content", "type": b["type"], "name": b.get("fileName"),
                                           "url": b.get("url"), "rel": rel, "status": st, "bytes": n, "conv": conv})
                    cnt["content:" + st] += 1
                    seen_media[key].append(conv)
                # B. extra 通道
                ex = s.get("extra") or {}
                cards = []
                for r in (ex.get("replaces") or []):
                    for m in (r.get("multimedias") or []):
                        cards.append(("extra.replaces", m))
                for m in ((ex.get("multiMediaParseResultList") or [])):
                    cards.append(("extra.parse", m.get("multimedia") or {}))
                for m in ((ex.get("extractMultiMedia") or [])):
                    cards.append(("extra.extract", m))
                for ch, m in cards:
                    url = m.get("url") or m.get("resourceUrl") or ""
                    mid = m.get("mediaId") or ""
                    if not url:
                        continue
                    key = key_of(mid, url)
                    if key in media:
                        continue
                    kind = m.get("type") or m.get("mediaType") or "link"
                    is_card = kind in LINK_ONLY or ch != "extra.replaces"
                    if is_card:
                        # 卡片：只取封面图（url 是图就存，是视频就只记链接）
                        rel, st, n, ct = grab_media(mid, (m.get("title") or kind)[:40] + ".jpg", url, kind)
                        media[key] = {"channel": ch, "type": kind, "name": m.get("title"),
                                      "url": url, "jumpUrl": m.get("jumpUrl"), "desc": (m.get("desc") or m.get("description") or "")[:200],
                                      "rel": rel, "status": st if st != "ok" or "image" in ct else "link_only",
                                      "bytes": n, "conv": conv}
                    else:
                        rel, st, n, ct = grab_media(mid, m.get("fileName") or kind, url, kind)
                        media[key] = {"channel": ch, "type": kind, "name": m.get("fileName"),
                                      "url": url, "rel": rel, "status": st, "bytes": n, "conv": conv}
                    cnt[f"{ch}:{media[key]['status']}"] += 1
        print(".", end="", flush=True)
    json.dump(media, open(os.path.join(META_S, "media.json"), "w"), ensure_ascii=False, indent=1)

    print("\n\n=== 媒体落盘统计 ===")
    for k, v in sorted(cnt.items()):
        print(f"  {k:<28} {v}")
    print("\n=== 同名文件冲突检查 ===")
    names = collections.Counter(os.path.basename(v["rel"]) for v in media.values() if v.get("rel"))
    dup = [(n, c) for n, c in names.items() if c > 1]
    print("  重名:", dup if dup else "无")
    print("\n=== 唯一 mediaId 数 vs 落盘文件数 ===")
    print("  media.json 条目:", len(media), "| files/ 文件:", len(os.listdir(FILES)))
    bad = {k: v for k, v in media.items() if v["status"].startswith("fail")}
    if bad:
        print("\n  失败条目:")
        for k, v in list(bad.items())[:10]:
            print(f"   {k[:8]} {v['status']} {str(v['name'])[:40]} {str(v['url'])[:70]}")


if __name__ == "__main__":
    main()
