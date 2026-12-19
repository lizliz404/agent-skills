#!/usr/bin/env python3
"""One-command Doubao Voice Minutes (volc.lark.minutes) pipeline for a single personal recording.

probe -> ADTS remux (verified) -> private R2 upload -> rclone presigned link -> full download verify
-> submit (receipt first, TaskID persisted) -> poll (>30 s, bounded) -> download Data.Result.* files
-> validate -> render 转录纪要.md + 录音清单.md drafts -> delete the R2 temp object.

Idempotent: every stage records itself in <workdir>/state.json. Re-running with the same --workdir
resumes; once a TaskID exists the script only queries/downloads and NEVER resubmits. If a submit
response was lost (state 'submitting' without task id) it stops and asks for a human decision.

Secrets: key read from ~/.agents/secrets/bytedance-volcengine-doubao.env (override: $DOUBAO_ENV_FILE;
a DOUBAO_API_KEY already in the environment wins), never printed. Only --workdir/--title are optional now:
workdir defaults to ~/.cache/doubao-minutes/<file-stem>, title to the file stem. The
presigned URL lives only in <workdir>/.presigned-url (0600) and is removed with the R2 object.

Why upload at all: the minutes submit API takes Input.Offline.FileURL only (no base64/binary field in the
official docs), so a URL the Volcengine side can fetch is a hard requirement, not our choice.

Examples:
  doubao-minutes rec.m4a                                            # everything else is defaulted
  doubao-minutes --check                                            # offline preflight: key/ffmpeg/rclone, prints no secrets
  minutes-run.py rec.m4a --workdir /tmp/rec --title "26.12.19-看完美剧硅谷复盘" --label 看完美剧硅谷复盘
  minutes-run.py --workdir /tmp/rec --title T --render-only        # offline, from results/*.json (fixtures)
  minutes-run.py rec.m4a --workdir /tmp/rec --dry-run              # offline: probe + plan, no network/API
"""
import argparse, hashlib, json, os, re, subprocess, sys, time, urllib.request, uuid
from datetime import datetime, timezone

HOST = "https://openspeech.bytedance.com"
RESULT_FILES = ("AudioTranscriptionFile", "SummarizationFile", "ChapterFile", "InformationExtractionFile")
# Fixed location of the Doubao key file on this host. Read it directly; never ask where it is, never print it.
SECRET = os.path.expanduser(os.environ.get("DOUBAO_ENV_FILE", "~/.agents/secrets/bytedance-volcengine-doubao.env"))


def log(*a):
    print(datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class State:
    def __init__(self, wd):
        self.p = os.path.join(wd, "state.json")
        self.d = json.load(open(self.p)) if os.path.exists(self.p) else {}

    def set(self, **kw):
        self.d.update(kw)
        json.dump(self.d, open(self.p, "w"), indent=2, ensure_ascii=False)


# ---------- stages ----------
def probe(src):
    r = sh(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
            "stream=codec_name,sample_rate,channels:format=duration,size", "-of", "json", src])
    j = json.loads(r.stdout)
    s, f = j["streams"][0], j["format"]
    return dict(codec=s["codec_name"], sample_rate=s["sample_rate"], channels=s["channels"],
                duration=float(f["duration"]), size=int(f["size"]), sha256=sha256(src))


def decoded_bytes(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-f", "s16le", "-"],
                       stdout=subprocess.PIPE, check=True)
    return len(r.stdout)


def remux(src, dst, codec):
    if codec != "aac":
        sys.exit(f"source codec {codec!r} is not AAC: pick an explicit recognition copy by hand (lossy), not auto")
    sh(["ffmpeg", "-y", "-v", "error", "-i", src, "-map", "0:a:0", "-c:a", "copy", "-f", "adts", dst], check=True)
    a, b = decoded_bytes(src), decoded_bytes(dst)
    if a != b:
        sys.exit(f"remux not lossless: decoded bytes {a} != {b}")
    return b


def presign(remote, wd):
    r = sh(["rclone", "link", remote, "--expire", "3h"], timeout=120)
    url = (r.stdout.strip().splitlines() or [""])[-1].strip()
    if not url.startswith("http"):
        sys.exit("rclone link failed: " + r.stderr[:300])
    p = os.path.join(wd, ".presigned-url")
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(fd, url.encode()); os.close(fd)
    return url


def verify_download(url, local):
    t = time.time()
    with urllib.request.urlopen(url, timeout=180) as r:
        data = r.read()
    ok = hashlib.sha256(data).hexdigest() == sha256(local)
    log(f"download verify {len(data)} B in {time.time()-t:.1f}s sha_match={ok}")
    if not ok:
        sys.exit("presigned download does not match local copy")


def api_key():
    for n in ("DOUBAO_API_KEY", "DOUBAO_SPEECH_API_KEY", "DOUBAO_TTS2_API_KEY"):
        if os.environ.get(n):
            return os.environ[n]
    if not os.path.exists(SECRET):
        sys.exit(f"Doubao key file missing: {SECRET} (set $DOUBAO_ENV_FILE or $DOUBAO_API_KEY)")
    env = {}
    for line in open(SECRET):
        m = re.match(r"\s*(?:export\s+)?([A-Z0-9_]+)\s*=\s*(.+)", line.strip())
        if m:
            env[m.group(1)] = m.group(2).strip().strip("\"'")
    k = env.get("DOUBAO_API_KEY") or env.get("DOUBAO_SPEECH_API_KEY") or env.get("DOUBAO_TTS2_API_KEY")
    if not k:
        sys.exit(f"no Doubao API key in {SECRET}")
    return k


def post(key, path, payload, rid):
    req = urllib.request.Request(HOST + path, data=json.dumps(payload).encode(), method="POST", headers={
        "Content-Type": "application/json", "X-Api-Key": key, "X-Api-Resource-Id": "volc.lark.minutes",
        "X-Api-Request-Id": rid, "X-Api-Sequence": "-1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def submit_body(url):
    return {"Input": {"Offline": {"FileURL": url, "FileType": "audio"}},
            "Params": {"AllActivate": True, "SourceLang": "zh_cn", "AudioTranscriptionEnable": True,
                       "AudioTranscriptionParams": {"SpeakerIdentification": True, "NumberOfSpeaker": 0,
                                                    "NeedWordTimeSeries": True, "HotWords": ""},
                       "TranslationEnable": False, "InformationExtractionEnabled": True,
                       "InformationExtractionParams": {"Types": ["todo_list", "question_answer"]},
                       "SummarizationEnabled": True, "SummarizationParams": {"Types": ["summary"]},
                       "ChapterEnabled": True}}


def poll(key, tid, wd, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            q = post(key, "/api/v3/auc/lark/query", {"TaskID": tid}, str(uuid.uuid4()))
        except Exception as e:  # transient: keep polling, never resubmit
            log("query error, retrying:", type(e).__name__); time.sleep(35); continue
        st = str((q.get("Data") or {}).get("Status", ""))
        log("query status:", st)
        if st in ("success", "failed"):
            json.dump(q, open(os.path.join(wd, "query-final.json"), "w"), ensure_ascii=False, indent=2)
            return q
        time.sleep(35)
    sys.exit(f"poll timeout; task {tid} still running: re-run with same --workdir to resume (no resubmit)")


def download_results(q, wd):
    # Real shape: Data.Result.<FileName> (URLs). Tolerate Data.<FileName> too.
    data = q.get("Data") or {}
    res = data.get("Result") or data
    os.makedirs(os.path.join(wd, "results"), exist_ok=True)
    for n in RESULT_FILES:
        u = res.get(n) or data.get(n)
        if not u:
            sys.exit(f"result {n} missing; keys={list(res)[:10]}")
        with urllib.request.urlopen(u, timeout=180) as r:
            blob = r.read()
        open(os.path.join(wd, "results", n + ".json"), "wb").write(blob)
        log(n, len(blob), "B")


# ---------- validate + render ----------
def load(wd):
    b = os.path.join(wd, "results")
    return [json.load(open(os.path.join(b, n + ".json"))) for n in RESULT_FILES]


def count_chapters(nodes):
    return sum(1 + count_chapters(n.get("children_paras") or []) for n in nodes)


def validate(tr, chap, extr, duration):
    ms = duration * 1000
    starts = [int(s["start_time"]) for s in tr]
    mono = all(a <= b for a, b in zip(starts, starts[1:]))
    inside = all(0 <= int(s["start_time"]) <= int(s["end_time"]) <= ms + 1000 for s in tr)
    spk = {str(s.get("speaker", "")) for s in tr}
    top = chap.get("chapter_summary", [])
    over = [n["title"] for n in top if int(n["end_time"]) > ms + 1000]
    stats = dict(sentences=len(tr), words=sum(len(s.get("words") or []) for s in tr), speakers=len(spk),
                 chapters_top=len(top), chapters_total=count_chapters(top),
                 todos=len(extr.get("todo_list") or []), qa=len(extr.get("question_answer") or []),
                 monotonic=mono, inside_duration=inside, chapters_over_duration=over)
    if not (mono and inside and tr):
        sys.exit("validation failed: " + json.dumps(stats, ensure_ascii=False))
    return stats


def ts(ms):  # [mm:ss.mmm], ms==0 omitted, hour only if >=1h
    ms = int(ms); h, m, s, r = ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000
    core = f"{m:02d}:{s:02d}" + (f".{r:03d}" if r else "")
    return f"{h}:{core}" if h else core


def ts_ch(ms):
    ms = int(ms); return f"{ms // 60000:02d}:{ms // 1000 % 60:02d}"


def render_minutes(title, summ, chap, extr, tr, fixes):
    def fix(t):
        for a, b in fixes:
            t = t.replace(a, b)
        return t
    o = [f"# {title}\n", "## 智能纪要（豆包语音妙记原始结果）\n", "### 全文总结\n", (summ.get("paragraph") or "").strip() + "\n",
         "### 章节总结\n"]

    def render(nodes, prefix=None):
        for i, n in enumerate(nodes, 1):
            rng = f"{ts_ch(n.get('start_time', 0))} → {ts_ch(n.get('end_time', 0))}"
            num = f"{prefix}.{i}" if prefix else str(i)
            o.append(f"{'#####' if prefix else '####'} {num} · {rng} · {n.get('title', '')}\n")
            if (n.get("summary") or "").strip():
                o.append(n["summary"].strip() + "\n")
            render(n.get("children_paras") or [], num)
    render(chap.get("chapter_summary", []))
    o.append("### 待办提取\n")
    todos = extr.get("todo_list") or []
    o += [f"- {((t.get('polished_res') or {}).get('content') or t.get('content') or '').strip()}\n" for t in todos] \
        or ["接口未返回条目；未自行补写。\n"]
    o.append("### 问答提取\n")
    o += [f"- {q}\n" for q in (extr.get("question_answer") or [])] or ["接口未返回条目；未自行补写。\n"]
    o.append("## 原始转录\n")
    o += [f"[{ts(s['start_time'])} → {ts(s['end_time'])}]\n{fix(s['content'].strip())}\n" for s in tr]
    return "\n".join(o)


def render_manifest(title, st, stats, fixes):
    s = st.d
    return f"""# 录音清单

> 草稿：由 `minutes-run.py` 生成，事实栏取自实测；「内容概述」「读取边界」中的人工判断需 Liz/整理者补写。

## 技术元数据

| 项 | 值 |
|---|---|
| 原文件 | `{s.get('src_name')}`（{s.get('probe',{}).get('codec')} / {s.get('probe',{}).get('sample_rate')} Hz / {s.get('probe',{}).get('channels')} ch） |
| 大小 | {(s.get('probe',{}).get('size') or 0):,} B |
| SHA-256 | `{s.get('probe',{}).get('sha256')}` |
| 音频时长 | {s.get('probe',{}).get('duration')} s |
| 投递 ADTS AAC | `{s.get('aac_name')}`（{s.get('aac_size')} B，无损重封装，解码字节数一致，SHA-256 `{s.get('aac_sha256')}`） |
| 妙记 task ID | `{s.get('task_id')}` |

## 识别链路

`POST {HOST}/api/v3/auc/lark/submit` + `/query`，`X-Api-Resource-Id: volc.lark.minutes`；投递走私有 R2 临时对象 + `rclone link --expire 3h` 预签名（提交前全量下载核验），任务成功后已删除临时对象。参数：`AllActivate=true`、`SourceLang=zh_cn`、说话人自动、词级时间轴、全文总结、章节、待办/问答；未翻译、未合并。

产物统计（实测）：{stats['sentences']} 句 / {stats['words']} 词级条目 / {stats['speakers']} 个说话人 / {stats['chapters_top']} 个主章节（含子章共 {stats['chapters_total']}）/ {stats['todos']} 条待办 / {stats['qa']} 条问答。

## 读取边界

- 逐句起点单调：{stats['monotonic']}；全部落在源时长内：{stats['inside_duration']}；章节越界：{stats['chapters_over_duration'] or '无'}。
- 已应用专名修正（仅原始转录正文）：{', '.join(f'{a}→{b}' for a, b in fixes) or '无'}；智能纪要照接口原值。
- 转录纪要结构：智能纪要在前、原始转录在后；不记说话人。
- 原始音频字节未改；过程 JSON 与回执留在私有临时区，不入仓。
"""


def preflight(remote):
    """Offline-ish readiness report. Booleans only: no secret value is ever printed."""
    import shutil
    rows = []
    try:
        api_key(); rows.append(("api key", True, f"found (value hidden), file {SECRET}"))
    except SystemExit as e:
        rows.append(("api key", False, str(e)))
    for t in ("ffmpeg", "ffprobe", "rclone"):
        rows.append((t, bool(shutil.which(t)), shutil.which(t) or "not on PATH"))
    name = remote.split(":")[0] + ":"
    r = sh(["rclone", "listremotes"]) if shutil.which("rclone") else None
    rows.append((f"rclone remote {name}", bool(r and name in r.stdout.split()), "configured" if r and name in r.stdout.split() else "missing"))
    for n, ok, d in rows:
        print(f"{'OK  ' if ok else 'FAIL'} {n}: {d}")
    return all(ok for _, ok, _ in rows)


# ---------- main ----------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", nargs="?", help="source recording (m4a/aac)")
    ap.add_argument("--workdir", help="default: ~/.cache/doubao-minutes/<file-stem>")
    ap.add_argument("--title", help="event name, e.g. 26.12.19-看完美剧硅谷复盘 (default: file stem)")
    ap.add_argument("--check", action="store_true", help="preflight only: key file, ffmpeg, rclone remote; no network upload, no secrets printed")
    ap.add_argument("--out-dir", help="where to write the .md drafts (default: workdir/out)")
    ap.add_argument("--remote", default="r2:lizliz-media/video-minutes", help="rclone remote prefix for the temp object")
    ap.add_argument("--fixes", help="JSON file: [[wrong, right], ...] applied to 原始转录 only")
    ap.add_argument("--poll-timeout", type=int, default=1800)
    ap.add_argument("--dry-run", action="store_true", help="offline: probe + print plan, no network/API/upload")
    ap.add_argument("--render-only", action="store_true", help="skip everything, build md from workdir/results/*.json")
    a = ap.parse_args()

    if a.check:
        sys.exit(0 if preflight(a.remote) else 1)
    stem = os.path.splitext(os.path.basename(a.src))[0] if a.src else None
    if not a.workdir:
        if not stem:
            sys.exit("--workdir required with --render-only")
        a.workdir = os.path.join(os.path.expanduser("~/.cache/doubao-minutes"), stem)
    a.title = a.title or stem
    if not a.title:
        sys.exit("--title required with --render-only")
    wd = os.path.abspath(a.workdir); os.makedirs(wd, exist_ok=True)
    st = State(wd)
    out = os.path.abspath(a.out_dir or os.path.join(wd, "out")); os.makedirs(out, exist_ok=True)
    fixes = json.load(open(a.fixes)) if a.fixes else []

    if not a.render_only:
        if not a.src:
            sys.exit("src required unless --render-only")
        src = os.path.abspath(a.src)
        if "probe" not in st.d:
            st.set(probe=probe(src), src_name=os.path.basename(src))
        pr = st.d["probe"]
        log(f"probe: {pr['codec']} {pr['duration']:.1f}s {pr['size']} B sha={pr['sha256'][:12]}")
        if pr["duration"] > 7200 or pr["size"] > (1 << 30):
            sys.exit("exceeds API limits (2h / 1GB)")
        aac = os.path.join(wd, os.path.splitext(os.path.basename(src))[0] + ".aac")
        key_name = f"{datetime.now():%Y-%m-%d}-{hashlib.sha1(pr['sha256'].encode()).hexdigest()[:8]}/{os.path.basename(aac)}"
        remote = f"{a.remote}/{key_name}"
        if a.dry_run:
            log("DRY-RUN plan: remux ->", aac, "| upload ->", remote, "| presign 3h | submit | poll 35s | download Data.Result.* | render | delete R2")
            log("existing task id:", st.d.get("task_id") or "none (would submit once)")
            return
        if "aac_sha256" not in st.d:
            t0 = time.time(); n = remux(src, aac, pr["codec"])
            st.set(aac_name=os.path.basename(aac), aac_size=os.path.getsize(aac), aac_sha256=sha256(aac), decoded_bytes=n)
            log(f"remux lossless ok ({time.time()-t0:.1f}s)")
        if not st.d.get("task_id"):
            if st.d.get("submit_state") == "submitting":
                sys.exit("previous submit has no TaskID (response lost?). DO NOT auto-resubmit: check console/billing, then set task_id in state.json")
            if not st.d.get("uploaded"):
                t0 = time.time(); r = sh(["rclone", "copyto", aac, remote, "--transfers", "1"])
                if r.returncode: sys.exit("upload failed: " + r.stderr[:300])
                st.set(uploaded=remote, remote=remote); log(f"upload ok ({time.time()-t0:.1f}s)")
            url = presign(st.d["remote"], wd)
            verify_download(url, aac)
            key = api_key(); rid = str(uuid.uuid4())
            st.set(submit_state="submitting", request_uuid=rid, submitted_at=datetime.now(timezone.utc).isoformat())
            resp = post(key, "/api/v3/auc/lark/submit", submit_body(url), rid)
            json.dump(resp, open(os.path.join(wd, "submit-response.json"), "w"), ensure_ascii=False, indent=2)
            tid = (resp.get("Data") or {}).get("TaskID")
            if not tid:
                sys.exit("no TaskID in submit response: see submit-response.json (do not resubmit blindly)")
            st.set(task_id=str(tid), submit_state="submitted"); log("task id:", tid)
        if not os.path.exists(os.path.join(wd, "results", RESULT_FILES[0] + ".json")):
            q = poll(api_key(), st.d["task_id"], wd, a.poll_timeout)
            if str((q.get("Data") or {}).get("Status")) != "success":
                sys.exit("task failed: " + json.dumps(q, ensure_ascii=False)[:600])
            download_results(q, wd)

    tr, summ, chap, extr = load(wd)
    duration = st.d.get("probe", {}).get("duration") or (int(tr[-1]["end_time"]) / 1000)
    stats = validate(tr, chap, extr, duration)
    log("validated:", json.dumps(stats, ensure_ascii=False))
    open(os.path.join(out, f"{a.title}-转录纪要.md"), "w").write(render_minutes(a.title, summ, chap, extr, tr, fixes))
    open(os.path.join(out, "录音清单.md"), "w").write(render_manifest(a.title, st, stats, fixes))
    log("drafts written to", out)

    if st.d.get("uploaded") and not st.d.get("cleaned") and not a.render_only:
        sh(["rclone", "deletefile", st.d["remote"]]); st.set(cleaned=True)
        p = os.path.join(wd, ".presigned-url")
        if os.path.exists(p): os.remove(p)
        log("R2 temp object deleted, presigned URL file removed")
    log("DONE. Next: 文字整理师 writes 整理稿 (not this script).")


if __name__ == "__main__":
    main()
