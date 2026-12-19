#!/usr/bin/env python3
"""腾讯元宝 全量对话导出 —— 直连网页版内部接口。

覆盖两块：
  1. 未分组会话（左侧 Recent）      —— /api/user/agent/conversation/v3/list
  2. 分组（Group / 项目）里的会话     —— /api/v5/projectLogic/project/get-user-projects-with-convs
                                         再按 project_id 过滤 v3/list 拉全

用法:
  1. 浏览器登录 https://yuanbao.tencent.com，导出 cookies 为 yuanbao-cookies.json
  2. python3 export.py        （已导出的会话自动跳过，可反复跑做增量）

产出:
  raw/<日期>_<标题>_<id8>.json   每会话一份接口原始响应（_meta 里带 _group）
  index.json                     会话清单
"""
import json, os, re, sys, time, urllib.request, urllib.error
from datetime import datetime
from pathlib import Path

_SKILL = Path(__file__).resolve().parents[2]
if str(_SKILL) not in sys.path:
    sys.path.insert(0, str(_SKILL))
from archive_paths import split_roots

BASE = "https://yuanbao.tencent.com"
AGENT_ID = "naQivTmsDa"
CONTENT, META = split_roots("YUANBAO_OUT", "YUANBAO_META", Path(__file__).resolve().parent.name)
OUT = str(CONTENT)
RAW = os.path.join(OUT, "raw")
CK = os.environ.get("YUANBAO_COOKIES") or os.path.join(OUT, "yuanbao-cookies.json")

os.makedirs(RAW, exist_ok=True)
JAR = "; ".join(f'{c["name"]}={c["value"]}' for c in json.load(open(CK)))


def api(path, body, tries=4, timeout=60):
    last = None
    for i in range(tries):
        req = urllib.request.Request(
            BASE + path, data=json.dumps(body).encode(),
            headers={
                "Content-Type": "application/json",
                "Cookie": JAR,
                "Origin": BASE,
                "Referer": f"{BASE}/chat/{AGENT_ID}",
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                              "(KHTML, like Gecko) Chrome/141.0 Safari/537.36",
            })
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 500, 502, 503):
                time.sleep(1.5 * (i + 1)); continue
            raise
        except Exception as e:
            last = e
            time.sleep(1.0 * (i + 1))
    raise last


def conv_list(project_id=None, label=""):
    """游标分页拉会话列表；project_id 为空 = 未分组。"""
    out, seen, cursor = [], set(), 0
    while True:
        b = {"agent_id": AGENT_ID, "page_size": 40, "action": 1,
             "last_replied_at": cursor, "top_time": 0}
        if project_id:
            b["project_id"] = project_id
        r = api("/api/user/agent/conversation/v3/list", b)
        L = (r.get("data") or {}).get("list") or []
        total = (r.get("data") or {}).get("total_count")
        new = [x for x in L if x["id"] not in seen]
        for x in new:
            seen.add(x["id"]); out.append(x)
        print(f"  {label} {len(out)}/{total}", flush=True)
        if not L or not new:
            break
        cursor = L[-1]["lastRepliedAt"]
        time.sleep(0.12)
    return out


def projects():
    d = api("/api/v5/projectLogic/project/get-user-projects-with-convs",
            {"offset": 0, "page_size": 50, "conv_count": 100})["data"]
    return d.get("items") or []


def detail(cid, cap=200):
    convs, seen, offset = [], set(), 0
    while True:
        d = api("/api/user/agent/conversation/v1/detail",
                {"conversationId": cid, "offset": offset, "limit": cap, "agentId": AGENT_ID})
        got = d.get("convs") or []
        fresh = [c for c in got if c.get("id") not in seen]
        for c in fresh:
            seen.add(c.get("id")); convs.append(c)
        if not fresh or not d.get("hasMore") or len(got) < cap:
            d["convs"] = convs
            return d
        offset += len(got)
        time.sleep(0.1)


def slug(s, n=40):
    s = re.sub(r"[\\/:*?\"<>|\n\r\t]", " ", s or "untitled").strip()
    return (re.sub(r"\s+", "_", s)[:n] or "untitled")


def main():
    print("① 未分组会话…", flush=True)
    metas = conv_list(None, "未分组")
    print(f"   {len(metas)} 条\n")

    print("② 分组（项目）…", flush=True)
    pjs = projects()
    grouped = 0
    for p in pjs:
        pid, name = p["project_id"], p["name"]
        got = conv_list(pid, f"[{name[:10]}]")
        for x in got:
            x["_group"] = name
        metas += got
        grouped += len(got)
        print(f"   {name[:12]}: {len(got)} 条", flush=True)
        time.sleep(0.15)
    print(f"   分组会话合计 {grouped} 条 / {len(pjs)} 个分组\n")
    print(f"总计 {len(metas)} 条会话（含未分组 {len(metas)-grouped}）\n")

    index, ok, fail = [], 0, []
    for i, m in enumerate(metas, 1):
        cid = m["id"]
        ts = m.get("firstRepliedAt") or m.get("lastRepliedAt") or 0
        date = datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else "0000-00-00"
        fn = f"{date}_{slug(m.get('title') or m.get('sessionTitle'))}_{cid[:8]}.json"
        path = os.path.join(RAW, fn)
        m["_group"] = m.get("_group", "")
        if os.path.exists(path) and os.path.getsize(path) > 200:
            d = json.load(open(path))
            if d.get("_meta", {}).get("_group") != m["_group"]:
                d["_meta"] = m
                json.dump(d, open(path, "w"), ensure_ascii=False)
            ok += 1
            index.append({"file": fn, "id": cid, "title": m.get("title"),
                          "group": m["_group"], "turns": len(d.get("convs") or [])})
            continue
        try:
            d = detail(cid)
            d["_meta"] = m
            json.dump(d, open(path, "w"), ensure_ascii=False)
            ok += 1
            index.append({"file": fn, "id": cid, "title": m.get("title"),
                          "group": m["_group"], "turns": len(d.get("convs") or [])})
            print(f"[{i}/{len(metas)}] {len(d.get('convs') or []):>3} 轮 "
                  f"{(m['_group'] or '未分组')[:8]:<8} {fn[:60]}", flush=True)
        except Exception as e:
            fail.append({"id": cid, "title": m.get("title"), "err": repr(e)[:200]})
            print(f"[{i}/{len(metas)}] FAIL {cid} {e!r}"[:200], flush=True)
        time.sleep(0.12)

    json.dump({"exported_at": datetime.now().isoformat(), "agent_id": AGENT_ID,
               "total": len(metas), "ok": ok, "failed": len(fail),
               "conversations": index, "failures": fail},
              open(os.path.join(META, "index.json"), "w"), ensure_ascii=False, indent=1)
    print(f"\n完成：{ok}/{len(metas)}，失败 {len(fail)}")


if __name__ == "__main__":
    main()
