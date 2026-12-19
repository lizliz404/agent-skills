import json, glob, sys, time, threading, requests
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_SKILL = Path(__file__).resolve().parents[2]
if str(_SKILL) not in sys.path:
    sys.path.insert(0, str(_SKILL))
from archive_paths import mubu

ROOT = mubu()
IMG = ROOT / "images"
tok = open('/tmp/tok.txt').read().strip()
H = {"Jwt-Token": tok, "Referer": "https://mubu.com/",
     "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36"}

uris = []
for p in glob.glob(str(ROOT / "raw/**/*.json"), recursive=True):
    d = json.load(open(p))
    def w(n):
        for im in n.get("images") or []:
            u = im.get("uri") if isinstance(im, dict) else im
            if u:
                uris.append(u if u.startswith("http") else "https://api2.mubu.com/v3/" + u.lstrip("/"))
        for c in n.get("children") or []:
            w(c)
    for n in d.get("nodes") or []:
        w(n)

uris = list(dict.fromkeys(uris))
missing = [u for u in uris if not (IMG / u.rsplit("/", 1)[-1]).exists()]
print(f"唯一图 {len(uris)}，已有 {len(uris)-len(missing)}，待下 {len(missing)}")
ok = fail = 0
lock = threading.Lock()

def grab(u):
    global ok, fail
    fname = u.rsplit("/", 1)[-1]
    dst = IMG / fname
    for attempt in range(3):
        try:
            r = requests.get(u, headers=H, timeout=45)
            if r.status_code == 200 and r.content:
                tmp = dst.with_suffix(dst.suffix + ".part")
                tmp.write_bytes(r.content)
                tmp.replace(dst)
                with lock:
                    ok += 1
                return
            if r.status_code in (429, 500, 502, 503):
                time.sleep(1.5 * (attempt + 1))
                continue
            break
        except Exception:
            time.sleep(1.0 * (attempt + 1))
    with lock:
        fail += 1

with ThreadPoolExecutor(max_workers=6) as pool:
    list(pool.map(grab, missing))
total = sum(f.stat().st_size for f in IMG.iterdir() if f.is_file())
print(f"补下完成: 成功 {ok} / 失败 {fail} / 目录现有 {len(list(IMG.iterdir()))} 张 / {total/1048576:.0f} MB")
