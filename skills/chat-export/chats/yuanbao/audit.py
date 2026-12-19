#!/usr/bin/env python3
"""导出完整性审计：会话级对账 / 轮次级断档 / 重取实验 / 资源(附件+URL)普查。"""
import json, os, glob, re, collections, urllib.request, urllib.error, time, sys
from pathlib import Path

_SKILL = Path(__file__).resolve().parents[2]
if str(_SKILL) not in sys.path:
    sys.path.insert(0, str(_SKILL))
from archive_paths import split_roots

CONTENT, _META = split_roots("YUANBAO_OUT", "YUANBAO_META", Path(__file__).resolve().parent.name)
OUT = str(CONTENT)
RAW, FILES = os.path.join(OUT, "raw"), os.path.join(OUT, "files")
JAR = "; ".join(f'{c["name"]}={c["value"]}' for c in json.load(open(os.path.join(OUT, "yuanbao-cookies.json"))))
AGENT = "naQivTmsDa"

def api(path, body, tries=3):
    for i in range(tries):
        req = urllib.request.Request("https://yuanbao.tencent.com" + path, data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Cookie": JAR, "Origin": "https://yuanbao.tencent.com",
                     "Referer": f"https://yuanbao.tencent.com/chat/{AGENT}"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(1.5)

def conv_list(pid=None):
    out, seen, cur = [], set(), 0
    while True:
        b = {"agent_id": AGENT, "page_size": 40, "action": 1, "last_replied_at": cur, "top_time": 0}
        if pid: b["project_id"] = pid
        r = api("/api/user/agent/conversation/v3/list", b)
        L = (r.get("data") or {}).get("list") or []
        total = (r.get("data") or {}).get("total_count")
        new = [x for x in L if x["id"] not in seen]
        for x in new: seen.add(x["id"]); out.append(x)
        if not L or not new: return out, total
        cur = L[-1]["lastRepliedAt"]; time.sleep(0.1)

def main():
    print("=" * 70)
    print("【A】会话级对账：远端总数 vs 本地落盘")
    ungrouped, t_ung = conv_list(None)
    pjs = api("/api/v5/projectLogic/project/get-user-projects-with-convs",
              {"offset": 0, "page_size": 50, "conv_count": 100})["data"]["items"]
    remote, bad_proj = set(x["id"] for x in ungrouped), []
    t_proj = 0
    for p in pjs:
        got, tot = conv_list(p["project_id"])
        t_proj += tot or 0
        if len(got) != (tot or 0):
            bad_proj.append((p["name"], len(got), tot))
        remote |= {x["id"] for x in got}
        time.sleep(0.1)
    local = {json.load(open(f))["id"] for f in glob.glob(os.path.join(RAW, "*.json"))}
    print(f"  未分组 远端 {len(ungrouped)}/{t_ung}   分组 远端 {t_proj}（{len(pjs)} 个分组）")
    print(f"  远端合计 {len(remote)}   本地落盘 {len(local)}")
    print(f"  远端有本地无: {len(remote - local)}   本地有远端无: {len(local - remote)}")
    print(f"  分组内条数与 total_count 不符的: {bad_proj if bad_proj else '无'}")

    print("\n" + "=" * 70)
    print("【B】轮次级：本地轮次 vs 列表 maxIndex")
    files = glob.glob(os.path.join(RAW, "*.json"))
    tot_got = tot_max = 0
    gaps = []
    unflagged = 0
    for f in files:
        d = json.load(open(f)); m = d.get("_meta") or {}
        n = len(d.get("convs") or []); mi = m.get("maxIndex") or 0
        tot_got += n; tot_max += max(n, mi)
        if n < mi:
            gaps.append((mi - n, mi, n, m.get("title"), f))
        if n > mi: unflagged += 1
    print(f"  会话 {len(files)}   本地轮次 {tot_got}   maxIndex 合计 {tot_max}")
    print(f"  有断档的会话 {len(gaps)} / {len(files)}  ({len(gaps)/len(files)*100:.0f}%)")
    print(f"  命名空间缺口 {sum(g[0] for g in gaps)} 槽位  =  总数的 {sum(g[0] for g in gaps)/tot_max*100:.0f}%")
    # 缺口奇偶性：Q/A 成对删除 → 缺口应为偶数
    even = sum(1 for g in gaps if g[0] % 2 == 0)
    print(f"  缺口为偶数(成对)的会话: {even}/{len(gaps)}  ← 成对=整轮被删，非抓取丢失")

    print("\n" + "=" * 70)
    print("【C】重取实验：对缺口最大的 15 条换策略重拉")
    gaps.sort(reverse=True)
    for extra, label in ((200, "limit=200 单次"), (500, "limit=500 单次")):
        pass
    improved = 0
    for gap, mi, n, title, f in gaps[:15]:
        cid = json.load(open(f))["id"]
        best = n
        for lim in (200, 500):
            d = api("/api/user/agent/conversation/v1/detail",
                    {"conversationId": cid, "offset": 0, "limit": lim, "agentId": AGENT})
            best = max(best, len(d.get("convs") or []))
        # offset 分页合并
        seen, off = set(), 0
        while True:
            d = api("/api/user/agent/conversation/v1/detail",
                    {"conversationId": cid, "offset": off, "limit": 50, "agentId": AGENT})
            got = d.get("convs") or []
            for c in got: seen.add(c["id"])
            if not got or not d.get("hasMore"): break
            off += len(got)
        best = max(best, len(seen))
        if best > n:
            improved += 1
            print(f"  ⚠ {title[:26]:<26} 本地 {n} → 重取 {best}（maxIndex {mi}）")
        else:
            print(f"  ✓ {title[:26]:<26} 本地 {n} = 重取上限 {best}（maxIndex {mi}，稳定缺席 {mi-best}）")
        time.sleep(0.1)
    print(f"  重取能变多的会话: {improved}/15")

    print("\n" + "=" * 70)
    print("【D】资源普查：raw 里出现的所有 URL")
    urls = collections.Counter()
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("url", "coverUrl", "icon", "iconUrl") and isinstance(v, str) and v.startswith("http"):
                    urls[re.sub(r"^(https?://[^/]+)/.*", r"\1", v)] += 1
                walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    for f in files:
        walk(json.load(open(f)))
    for host, n in urls.most_common():
        print(f"  {n:>4}  {host}")
    have = set(os.listdir(FILES)) if os.path.isdir(FILES) else set()
    print(f"  本地 files/ 实际文件: {len(have)}")

if __name__ == "__main__":
    main()
