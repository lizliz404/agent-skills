#!/usr/bin/env python3
"""mihomo 出口自动选择 —— 地区优先级 + 自动降级 + 自动恢复 + 多机场热备 + 真连验收。

为什么需要这个脚本（而不是纯配置）：
  * mihomo 的 fallback 组在成员全部失效时不会降级 —— 实测会一直锁死在
    死节点上，把整条链路带死（2026-09-14 复现）。
  * mihomo 的 url-test 组虽然会自动切换，但只按延迟排序，没法表达
    "美国 > 日本 > 新加坡 > 台湾 > 其他 > 香港"这种地区优先级；
    而且它即使内部节点全挂也永远上报 alive=true。

做法：
  出口用 select 组（policy.yaml 的 managed_groups 里声明的每一个组），本脚本
  每 10 秒跑一次，按同一套规则给每个组各自选点，各组的冷却/回避/验收状态互相
  独立。

健康数据来源（v1.19.30 实测）：
  * 主线机场的节点是内联的 → 在 GET /proxies 里，单点探测走
    GET /proxies/<name>/delay。
  * 备线机场的节点来自 proxy-provider → **不在** GET /proxies 里，单点
    /proxies/<name>/delay 会返回 Resource not found；只出现在
    GET /providers/proxies/<provider> 里，刷新健康要整家
    GET /providers/proxies/<provider>/healthcheck。

多机场热备（狡兔三窟）：
  2026-09-28 快车（主线）整体挂掉：机场域名都解析不出来了，46 个节点全超时。
  有备线 provider 在，出口会自动落到绿树上，人不用管。两家都挂时才会 ERROR，
  而且报错前先刷健康检查、再强制重拉订阅，失败后静默退避，故障详情留在日志。

多组托管（2026-12-12）：
  `节点列表` 是一个组，`AI专线` 是另一个组：Google/OpenAI 域名按规则单独走
  AI专线，它烂了不会影响别的站，别的站的健康检查也发现不了它 —— 所以每个组
  必须各自被看管。policy.yaml 的 managed_groups 是唯一入口，脚本不硬编码组名。

真连验收（2026-12-12，本条是事故驱动）：
  延迟达标 ≠ 能用。当天 `美国 凤凰城 01` 对 gstatic 204 只有 300ms、alive=true，
  但 gemini/google 的 TLS 全部超时 —— AI专线因此卡了 15 分钟没人发现，因为
  “延迟健康”在所有检查里都是绿的。所以带 `verify` 的组在切换前和定期都会用
  真实目标（gemini/google）经本机代理打一次，通才留下；不通就隔离该节点
  （QUARANTINE 秒内不再当候选）并试下一个。

出口策略：
  1. 优先级：地区优先 > 主/备机场 > 倍率低优先（美国 > 日本 > 新加坡 > 台湾 >
     其他 > 香港）。同地区里主线的健康节点优先，备线只在主线这一地区没健康
     节点时才顶上（省主线额度，语义上"备线"）。
  2. 响应慢于 MAX_DELAY 的节点，以及 history 超过 FRESHNESS 秒没刷新的节点，
     一律视为不可用 —— 节点被移出所有 url-test 组后 alive 会永久停在 true、
     history 不再刷新，只看 delay 会把它一直当成健康的。
  3. 同地区同机场同倍率之间不为几十毫秒的差异横跳。
  4. 冷却期：刚切换过 COOLDOWN 秒内，只要当前出口还能用就不动车，抑制抖动；
     当前出口挂掉时立即降级，不受冷却期限制。

用法：
  python3 auto-select.py                # 正常跑（timer 就是这么调用）
  python3 auto-select.py --dry-run      # 只打印决策，不切、不写状态
  python3 auto-select.py --group AI专线  # 只检查一个组（排障用）
"""

import datetime
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

# ── 策略：一切从 manifest 来 ──────────────────────────────────────
# policy.yaml 是唯一事实源，mihomo-manager 生成 manifest.json，本脚本只读不藏。
# 下面的默认值只在 manifest 缺失/损坏时生效（会打 WARN），不应该长期被用到。
CONFIG_PATH = os.path.expanduser("~/.config/mihomo/config.yaml")
MANIFEST_PATH = os.path.expanduser("~/.config/mihomo/manager/manifest.json")

TEST_URL = "https://www.gstatic.com/generate_204"
MAX_DELAY = 1000  # ms；响应比这还慢的节点视为不可用
PROBE_TIMEOUT = 3000  # ms；脚本自己探测单点时的超时
FRESHNESS = 150  # s；history 超过这么久没刷新就当过期，不再采信
COOLDOWN = 300  # s；切换后的冷却期，抑制节点抖动导致的反复横跳
PROBE_BUDGET = 90  # s；健康数据整体缺失时逐个实测的总预算，防止跑过头
EXIT_PROBE_TIMEOUT = 4.0  # s；经本机代理端口验出口，超时即认为这个出口此刻不能用
AVOID_SECONDS = 600  # s；刚被判定失败/很慢的节点，这么久内不再当候选（防止跳回同一个坏节点）
NODE_MS_TTL = 3600  # s；节点“真连耗时”记忆的有效期，过期的就当没测过
QUARANTINE_SECONDS = 3600  # s；真连验收失败的节点隔离更久 —— 它能骗过延迟，就别让它反复回来
VERIFY_ATTEMPTS = 2  # 真连验收失败后立刻重试一次，避免把瞬时抖动当故障
VERIFY_MISS_LIMIT = 2  # 连续这么多次定期验收不达标才切 —— 防止一个慢瞬间就把出口甩走
HOLD_AFTER_TOTAL_FAILURE = 600  # s；所有候选真连都不达标时按住这么久再试（多半是线路整体慢，不是选点问题）
VERIFY_MAX_MS = 8000  # 默认“能用”上限：真实目标超过这么久还没把首屏读回来，就不算能用
VERIFY_READ_BYTES = 65536  # 真连验收要读回这么多 body —— 只握手不读数据，测不出“能通但 20s 才出页面”
MAX_SWITCH_TRIES = 2  # 一次运行里最多试几个候选（含验真失败后的下一个）

PRIORITY = ["美国", "日本", "新加坡", "台湾", "其他", "香港"]
FALLBACK_REGION = "其他"

# [{"label": "快车 gfw2500", "source": ""}, {"label": "绿树 lvshu", "source": "lvshu"}]
# source: "" = 内联节点（主线机场），其余是 proxy-provider 的名字。
PROVIDER_ORDER = [{"label": "主机场", "source": ""}]

# 受托管组：[{"group": "节点列表", "verify": [...], "verify_interval_s": 120, ...}]
# 正常路径读 manifest 的 managed_groups；这里只是 manifest 坏掉时的兜底。
TARGETS = [{"group": "节点列表", "verify": [], "probe_url": TEST_URL,
            "verify_interval_s": 0, "verify_timeout_s": 10, "verify_max_ms": VERIFY_MAX_MS}]

# 机场塞进来的广告/公告伪节点（不是真节点，永远不选）。下面是兜底副本，
# 正常路径读 policy.yaml 的 exclude_name_patterns。
JUNK_REGEX = [re.compile(p) for p in (
    r"^官网[:：]", r"^永久流量[:：]", r"^剩余流量[:：]", r"^流量[:：]",
    r"^到期时间[:：]", r"^套餐[:：]", r"^订阅[:：]",
)]

DRY_RUN = False


def normalize_group(raw) -> dict | None:
    """把 policy/manifest 里的一条 managed_groups 规范成脚本能吃的形状。

    容忍三种写法：`- 节点列表`、`- {group: 节点列表}`、以及完整的 verify 配置。
    返回 None 表示这条没意义（空组名），调用方负责丢掉。
    """
    if isinstance(raw, str):
        raw = {"group": raw}
    if not isinstance(raw, dict):
        return None
    name = str(raw.get("group") or raw.get("name") or "").strip()
    if not name:
        return None
    verify = raw.get("verify") or []
    if isinstance(verify, str):
        verify = [verify]
    verify = [str(u) for u in verify if isinstance(u, str) and u.startswith("http")]
    probe_url = str(raw.get("probe_url") or TEST_URL)
    if not probe_url.startswith("http"):
        probe_url = TEST_URL
    return {
        "group": name,
        "verify": verify,
        "probe_url": probe_url,
        "verify_interval_s": max(0, int(raw.get("verify_interval_s") or 0)),
        "verify_timeout_s": max(1.0, float(raw.get("verify_timeout_s") or 10)),
        "verify_max_ms": max(500, int(raw.get("verify_max_ms") or VERIFY_MAX_MS)),
    }


def load_manifest_policy() -> None:
    """把 policy.yaml 派生出的 manifest 覆盖到模块级策略上。"""
    global GROUP, MAX_DELAY, FRESHNESS, COOLDOWN, PRIORITY, FALLBACK_REGION
    global PROVIDER_ORDER, JUNK_REGEX, TARGETS
    try:
        with open(MANIFEST_PATH, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"WARN 读不到 manifest（用内置默认值）: {exc}", file=sys.stderr)
        return
    selector = data.get("selector") or {}
    MAX_DELAY = int(selector.get("max_delay_ms", MAX_DELAY))
    FRESHNESS = int(selector.get("freshness_s", FRESHNESS))
    COOLDOWN = int(selector.get("cooldown_s", COOLDOWN))
    order = data.get("region_order")
    if isinstance(order, list) and order:
        PRIORITY = order
        FALLBACK_REGION = data.get("region_fallback") or order[-1]
    providers = data.get("provider_order")
    if isinstance(providers, list) and providers:
        PROVIDER_ORDER = providers
    patterns = data.get("exclude_name_patterns")
    if isinstance(patterns, list) and patterns:
        JUNK_REGEX = [re.compile(p) for p in patterns]

    declared = data.get("managed_groups")
    if isinstance(declared, list):
        normalized = [t for t in (normalize_group(g) for g in declared) if t]
        if normalized:
            TARGETS = normalized
    else:  # 老 manifest：只有 group_name
        TARGETS = [{"group": data.get("group_name") or "节点列表", "verify": [],
                    "verify_interval_s": 0, "verify_timeout_s": 8}]
    GROUP = TARGETS[0]["group"]


def group_names() -> list:
    return [t["group"] for t in TARGETS]


load_manifest_policy()
STATE_PATH = os.path.expanduser("~/.local/state/mihomo-auto-select.json")
LOCK_PATH = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "mihomo-auto-select.lock")
API = "http://127.0.0.1:9090"


def read_secret():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as fh:
            for line in fh:
                m = re.match(r"\s*secret:\s*(.+?)\s*$", line)
                if m:
                    return m.group(1).strip("\"'")
    except OSError:
        pass
    return ""


SECRET = read_secret()


def api(path, method="GET", body=None, timeout=10):
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + SECRET, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return json.loads(raw) if raw else {}


def q(name):
    return urllib.parse.quote(name, safe="")


# ── 节点分类 ─────────────────────────────────────────────────────────────
def is_junk(name):
    return any(rx.search(name) for rx in JUNK_REGEX)


def region(name):
    """节点属于哪个地区。订阅命名五花八门（"日本一区·电信" / "🇯🇵 日本-01"），
    所以按关键字包含判断而不是前缀 —— 备线机场的名字前面是国旗 emoji。"""
    for r in PRIORITY:
        if r != FALLBACK_REGION and r in name:
            return r
    return FALLBACK_REGION


def mult(name):
    """节点名的计费倍率；没标注的排最后。"""
    m = re.search(r"(\d+)倍消耗", name)
    return int(m.group(1)) if m else 9


def _prov_sources() -> list:
    return [str(p.get("source", "")) for p in PROVIDER_ORDER]


def prov_rank(provider):
    try:
        return _prov_sources().index(provider or "")
    except ValueError:
        return len(PROVIDER_ORDER)


def prov_label(provider):
    """给人看的机场名（报告里的理由用）。"""
    for p in PROVIDER_ORDER:
        if str(p.get("source", "")) == (provider or ""):
            return str(p.get("label") or provider or "内联")
    return provider or "内联"


def tier_key(name, provider):
    """排序键：机场层级 > 地区优先 > 倍率。与延迟无关。

    机场排在地区前面，是因为「备线」就该是备线：主线还有任何健康节点时，
    绝不用备线的“更高优先级地区”抢过去。主线整体不可用才落到下一家。
    """
    return (prov_rank(provider), PRIORITY.index(region(name)), mult(name))


def rank_key(name, provider):
    return tier_key(name, provider) + (name,)


# ── 健康数据 ─────────────────────────────────────────────────────────────
def parse_time(value):
    """解析 mihomo history 里的 RFC3339 时间戳（可能带纳秒），返回 epoch 秒。"""
    if not isinstance(value, str) or not value:
        return None
    text = value.strip()
    if text[-1] in ("Z", "z"):
        text = text[:-1] + "+00:00"
    # fromisoformat 只接受 1~6 位小数秒，纳秒先截断到微秒
    text = re.sub(r"\.(\d{6})\d+", r".\1", text)
    try:
        dt = datetime.datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.timestamp()


def _ingest(health, owner, name, obj, provider):
    if not name:
        return
    if name in health and owner.get(name, "") != provider:
        return  # 同名冲突以先到的（内联节点）为准，不静默覆盖
    hist = obj.get("history") or []
    last = hist[-1] if hist else {}
    health[name] = {
        "alive": bool(obj.get("alive")),
        "delay": last.get("delay"),
        "time": parse_time(last.get("time")),
    }
    owner[name] = provider


def collect(providers):
    """内核两次读取得到内联节点、订阅节点、延迟历史和配额。刷新后重取快照。"""
    proxies = api("/proxies")["proxies"]
    snapshot = api("/providers/proxies")["providers"]
    providers.clear()
    providers.update({name: data for name, data in snapshot.items()
                      if data.get("vehicleType") not in (None, "Compatible")})
    health, owner = {}, {}
    for name, obj in proxies.items():
        if obj.get("all") is None:
            _ingest(health, owner, name, obj, "")
    for name, data in providers.items():
        for node in data.get("proxies") or []:
            _ingest(health, owner, node.get("name"), node, name)
    return proxies, health, owner


def fresh_delay(health, name, now_ts):
    """节点此刻是否健康：alive + 有 FRESHNESS 以内的记录 + 延迟达标。"""
    if is_junk(name):
        return None
    h = health.get(name)
    if not h or not h.get("alive"):
        return None
    ts = h.get("time")
    if ts is None or now_ts - ts > FRESHNESS:
        return None
    d = h.get("delay")
    return d if isinstance(d, int) and 0 < d <= MAX_DELAY else None


def subscription_issues(info, now_ts=None):
    """一家订阅的“还能不能用”提示：过期、或流量快到顶。

    为什么这件事不该只靠节点健康检查：lvshu 2026-11-07 过期、paopao 2026-12-07
    过期、smjc 82% 流量，三家只剩一家能打时，节点全绿也只是“独木桥上的绿灯”——
    换节点救不了带宽，只能叫人续费/换机场。
    """
    if not isinstance(info, dict) or not info:
        return {}
    now_ts = time.time() if now_ts is None else now_ts
    out = {}
    expire = info.get("Expire")
    if isinstance(expire, (int, float)) and 0 < expire < now_ts:
        out["expired"] = "已过期"
    total = info.get("Total")
    used = (info.get("Upload") or 0) + (info.get("Download") or 0)
    if isinstance(total, (int, float)) and total > 0:
        pct = used / total * 100
        if pct >= 85:
            out["quota"] = f"流量已用 {pct:.0f}%"
    return out


def subscription_alert(name, info, now_ts=None):
    issues = subscription_issues(info, now_ts)
    return f"{name}: " + "，".join(issues.values()) if issues else None


def check_subscriptions(state, providers):
    # 健康快照可能暂时缺头。有字段并已确认清除后，下次再超限才重新提醒。
    records = state.setdefault("subscriptions", {})
    changed = False
    notices = []
    for name, data in providers.items():
        info = data.get("subscriptionInfo")
        if not isinstance(info, dict) or not info or not (info.get("Expire") or info.get("Total")):
            continue
        old = records.get(name, {})
        old_issues = old.get("issues") if isinstance(old.get("issues"), dict) else {}
        issues = subscription_issues(info)
        if old.get("issues") is None and old.get("alert"):
            for key, field in (("expired", "Expire"), ("quota", "Total")):
                if field in info and key in subscription_issues({field: info[field]}):
                    issues.setdefault(key, old_issues.get(key, "待确认"))
        if issues == old_issues:
            continue
        changed = True
        records[name] = {"issues": issues, "alert": f"{name}: " + "，".join(issues.values()) if issues else None}
        if issues.keys() - old_issues.keys():
            notices.append(records[name]["alert"])
    if changed:
        save_state(state)
    if notices and not DRY_RUN:
        notify_send("mihomo 订阅需要处理", "；".join(notices))


def mixed_port() -> int:
    """本机代理入口端口（mixed-port）。"""
    try:
        with open(CONFIG_PATH, encoding="utf-8") as fh:
            for line in fh:
                m = re.match(r"\s*mixed-port:\s*(\d+)", line)
                if m:
                    return int(m.group(1))
    except OSError:
        pass
    return 7890


def local_opener():
    proxy = f"http://127.0.0.1:{mixed_port()}"
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy, "https": proxy})
    )


def exit_probe(url: str = TEST_URL, attempts: int = 1) -> bool:
    """经本机代理端口打一次探测：这是用户真正能感觉到的出口健康，
    和 mihomo 最多 FRESHNESS 秒前的缓存无关。两次都失败才判死。

    为什么要它：出口刚断时，mihomo 的健康检查要再跑一轮才反映出来，
    只读 history 会让切换晚 1~2 分钟——这就是“不够丝滑”的真正来源。

    探测 URL 必须按规则走**被测的那个组**（每组的 probe_url 单独配）：
    拿 gstatic 去测 `节点列表` 其实测的是 `AI专线`，会得出反的结论。
    """
    opener = local_opener()
    for _ in range(attempts):
        try:
            with opener.open(url, timeout=EXIT_PROBE_TIMEOUT) as resp:
                if resp.status < 400:
                    return True
        except Exception:
            continue
    return False


def verify_targets(urls, timeout, deadline=None, max_ms=None) -> tuple:
    """经本机代理逐个访问真实业务目标：全通且够快才算这个出口对这类服务可用。

    这是“延迟达标 ≠ 能用”的验收闸门。目标必须按规则真的走被测组，否则等于
    在测别的组（policy.yaml 里写了这条约束）。

    timeout 是**每个目标**的超时（gemini 正常也要 3~6s，给小了会把好节点误判成
    坏节点）；deadline 是整轮的硬截止（monotonic 时间）。max_ms 是这个组认可的
    “能用”上限：真的把首包 + 一小段 body 读回来，超过就算不能用 —— 有的节点
    能建 TLS、能回 200，但下一页要 15s，那就是不能用。
    """
    if not urls:
        return True, "no-target", 0
    opener = local_opener()
    max_ms = int(max_ms or VERIFY_MAX_MS)
    worst_ms = 0
    for url in urls:
        budget = float(timeout)
        if deadline is not None:
            left = deadline - time.monotonic()
            if left <= 0:
                return False, f"验收预算用尽（{url} 未测）", worst_ms
            budget = min(budget, left)
        start = time.monotonic()
        got = 0
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "mihomo-auto-select/1", "Accept": "*/*"}
            )
            with opener.open(req, timeout=budget) as resp:
                if resp.status >= 400:
                    return False, f"{url} -> HTTP {resp.status}", int((time.monotonic() - start) * 1000)
                # 读回首屏这么多字节：只握手不读数据，测不出“能通但 20s 才出页面”
                while got < VERIFY_READ_BYTES:
                    chunk = resp.read(min(16384, VERIFY_READ_BYTES - got))
                    if not chunk:
                        break
                    got += len(chunk)
        except Exception as exc:
            return False, f"{url} -> {type(exc).__name__}: {exc}", int((time.monotonic() - start) * 1000)
        elapsed_ms = (time.monotonic() - start) * 1000
        worst_ms = max(worst_ms, elapsed_ms)
        if elapsed_ms > max_ms:
            return False, (f"{url} -> {elapsed_ms:.0f}ms / {got // 1024}KB "
                           f"（超过 {max_ms}ms 不算能用）"), int(elapsed_ms)
    return True, "ok", int(worst_ms)


def verify_confirmed(urls, timeout, max_ms=None) -> tuple:
    """一次不通就再确认一次：瞬时抖动不该触发切节点。

    整轮预算 = timeout × 目标数：失败得快（TLS EOF、连接被拒）就有钱重试；
    真的卡满一个目标的超时就认为不是抖动，不再烧时间。
    """
    if not urls:
        return True, "no-target", 0
    deadline = time.monotonic() + float(timeout) * len(urls)
    ok, why, ms = verify_targets(urls, timeout, deadline, max_ms)
    for _ in range(VERIFY_ATTEMPTS - 1):
        if ok:
            break
        if time.monotonic() >= deadline:
            break
        if offline():
            raise NetworkUnavailable
        time.sleep(min(1.0, max(0.0, deadline - time.monotonic())))
        ok, why, ms = verify_targets(urls, timeout, deadline, max_ms)
    if not ok and offline():
        raise NetworkUnavailable
    return ok, why, ms


def probe(name):
    """单点实测（只对内联节点可用），返回延迟 ms；失败返回 None。"""
    u = urllib.parse.quote(TEST_URL, safe="")
    try:
        r = api(f"/proxies/{q(name)}/delay?timeout={PROBE_TIMEOUT}&url={u}")
    except Exception:
        return None
    d = r.get("delay")
    return d if isinstance(d, int) and 0 < d <= MAX_DELAY else None


def refresh_provider(provider):
    """provider 节点没法单点探测：整家刷一次健康检查（一次 API，n 个节点）。"""
    try:
        api(f"/providers/proxies/{q(provider)}/healthcheck")
        return True
    except Exception:
        return False


def update_provider(provider):
    """强制重拉订阅（拉新的用新的；拉失败 mihomo 保留上一次的好快照）。"""
    try:
        api(f"/providers/proxies/{q(provider)}", method="PUT")
        return True
    except Exception as exc:
        print(f"WARN 重拉订阅 {provider} 失败: {exc}", file=sys.stderr)
        return False


# ── 状态（按组隔离；老状态自动迁移到第一组） ────────────────────────────
def load_state():
    try:
        with open(STATE_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_state(state):
    if DRY_RUN:
        return
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    os.replace(tmp, STATE_PATH)


def group_state(state, group):
    """取（必要时新建）某个组自己的状态桶。"""
    groups = state.get("groups")
    if not isinstance(groups, dict):
        groups = state["groups"] = {}
    bucket = groups.get(group)
    if not isinstance(bucket, dict):
        bucket = groups[group] = {}
    return bucket


def migrate_state(state):
    """v1 的扁平状态（last_switch/avoid/notified_at 在顶层）搬到第一组的桶里。"""
    if isinstance(state.get("groups"), dict):
        return state
    legacy_keys = ("last_switch", "from", "to", "last_ok", "avoid", "notified_at")
    if not any(k in state for k in legacy_keys):
        return state
    bucket = {}
    for key in legacy_keys:
        if key in state:
            bucket[key] = state.pop(key)
    state["groups"] = {GROUP: bucket}
    return state


def active_avoid(state, group, now_ts):
    """这个组当前生效的回避名单（过期项顺手清掉，不在内存里越积越多）。"""
    bucket = group_state(state, group)
    avoid = {n: until for n, until in (bucket.get("avoid") or {}).items()
             if isinstance(until, (int, float)) and until > now_ts}
    bucket["avoid"] = avoid
    return avoid


def notify_send(title, body):
    """发一条桌面提醒（不做限频，8 秒后自动消失；没有 notify-send 就静默）。"""
    if not shutil.which("notify-send"):
        return
    try:
        subprocess.run(
            ["notify-send", "-u", "normal", "-t", "8000", "-e",
             "-a", "mihomo", title, body],
            timeout=5,
            check=False,
        )
    except Exception:
        pass


def record_retry(bucket):
    failures = min(5, int(bucket.get("failures", 0)) + 1)
    bucket["failures"] = failures
    bucket["retry_at"] = time.time() + min(300, 30 * 2 ** (failures - 1))


def _avoid(state, group, name, seconds, now=None):
    """把刚失败的节点拉黑一会儿，避免“切走又切回同一个坏节点”的死循环。
    seconds 区别对待：连不通是短线（AVOID），真连验收失败是长隔离（QUARANTINE）。"""
    if not name or DRY_RUN:
        return
    ts = now or time.time()
    bucket = group_state(state, group)
    avoid = {n: until for n, until in (bucket.get("avoid") or {}).items()
             if isinstance(until, (int, float)) and until > ts}
    avoid[name] = ts + seconds
    bucket["avoid"] = avoid
    save_state(state)


def put_selector(group, target):
    """切组（DRY_RUN 时只打印）。"""
    if DRY_RUN:
        print(f"[dry-run] PUT /proxies/{group} -> {target}")
        return
    api(f"/proxies/{q(group)}", method="PUT", body={"name": target})


# ── 选择 ─────────────────────────────────────────────────────────────────
def pick_fresh(members, health, owner, now_ts, avoid=None, prefer_ms=None):
    """现有健康数据里挑：按 tier 排序后第一个新鲜健康、且不在回避名单里的节点。

    prefer_ms（{节点: {"ms": 真连耗时}}）只影响**同一层级内部**的顺序：机场/地区/
    倍率完全相同时，优先挑过去把真实目标读得最快的那个。这样不会为了 204 延迟
    选上一个 gemini 要 20s 的节点，也不会跨层级抢优先级。

    回避名单空了就退回全量候选 —— 宁可回到窄路，也不能没有出口。
    """
    avoid = avoid or set()
    ordered = sorted(members, key=lambda n: rank_key(n, owner.get(n, "")))
    fresh = []
    for name in ordered:
        d = fresh_delay(health, name, now_ts)
        if d is not None:
            fresh.append((name, d))
    if not fresh:
        return None, None
    pool = [x for x in fresh if x[0] not in avoid] or fresh  # 回避名单空了就退回全量
    if prefer_ms:
        pool.sort(key=lambda nd: (
            tier_key(nd[0], owner.get(nd[0], "")),
            int((prefer_ms.get(nd[0]) or {}).get("ms") or 10 ** 9),
            nd[1], nd[0],
        ))
    return pool[0]


def ladder(providers, members, health, owner, now_ts):
    """健康数据整体缺失/过期时的恢复阶梯，不做全量扫描：

    1. 按地区优先级，每个地区挑一个代表实测（`地区数 × timeout` 就能把每个
       地区、含兜底地区都摸一遍）；
    2. 还有预算就把剩余候选按 tier 顺序补测 —— 已经试过的地区里的第二个健康
       节点不会被漏掉。
    单点探测只对内联节点可用；provider 节点靠整家刷新健康检查拿数据（每个
    provider 每次运行最多刷一次，刷完重新快照）。
    """
    deadline = time.time() + PROBE_BUDGET
    seen = set()
    refreshed = set()

    def evaluate(name):
        nonlocal health, owner
        if name in seen or time.time() > deadline:
            return None
        seen.add(name)
        provider = owner.get(name, "")
        if provider and provider not in refreshed:
            refreshed.add(provider)
            if refresh_provider(provider):
                time.sleep(1.5)
                _, health, owner = collect(providers)
        d = fresh_delay(health, name, now_ts)
        if d is None and not provider:
            d = probe(name)
        return d

    ordered = sorted(members, key=lambda n: rank_key(n, owner.get(n, "")))
    for r in PRIORITY:  # 1) 每个地区一个代表
        rep = next((n for n in ordered if region(n) == r), None)
        if rep:
            d = evaluate(rep)
            if d is not None:
                return rep, d
    for name in ordered:  # 2) 剩余候选
        d = evaluate(name)
        if d is not None:
            return name, d
    return None, None


def resync(providers, members, state):
    """ladder 已经刷新过健康。多个组共享一次订阅更新，持续失败时最多每小时一次。"""
    now = time.time()
    if offline():
        raise NetworkUnavailable
    if not providers or DRY_RUN or now - state.get("provider_update_at", 0) < 3600:
        return None, None
    state["provider_update_at"] = now
    save_state(state)
    for name in providers:
        update_provider(name)
    time.sleep(2)
    _, health, owner = collect(providers)
    return pick_fresh(members, health, owner, time.time())


# ── 单组决策 ─────────────────────────────────────────────────────────────
class Target:
    """一个受托管出口组的运行期上下文（少传一堆参数）。"""

    def __init__(self, cfg, proxies, health, owner, state):
        self.cfg = cfg
        self.group = cfg["group"]
        self.verify = cfg["verify"]
        self.probe_url = cfg.get("probe_url") or TEST_URL
        self.verify_timeout = cfg["verify_timeout_s"]
        self.verify_max_ms = cfg.get("verify_max_ms") or VERIFY_MAX_MS
        self.verify_interval = cfg["verify_interval_s"]
        self.state = state
        self.bucket = group_state(state, self.group)
        self.group_obj = proxies.get(self.group) or {}
        self.members = [m for m in self.group_obj.get("all") or [] if not is_junk(m)]
        self.current = self.group_obj.get("now") or ""
        self.health = health
        self.owner = owner
        self.now = time.time()
        self.avoid = active_avoid(state, self.group, self.now)

    def mark_ok(self):
        self.bucket.pop("failures", None)
        self.bucket.pop("retry_at", None)
        self.bucket.update({"last_ok": self.now, "nodes": len(self.members),
                            "target": self.current, "current": self.current})
        self.bucket.pop("error", None)
        save_state(self.state)

    def note_switch(self, target):
        self.bucket.update({"last_switch": time.time(), "from": self.current, "to": target,
                            "current": target, "target": target})
        if self.verify:
            self.bucket["verify_ok_at"] = time.time()
        save_state(self.state)

    def verify_exit(self) -> tuple:
        """当前出口按真实目标验收：成功刷新 verify_ok_at、清零连续不达标计数。"""
        ok, why, ms = verify_confirmed(self.verify, self.verify_timeout, self.verify_max_ms)
        if ok:
            self.bucket["verify_ok_at"] = time.time()
            self.bucket["verify_miss"] = 0
            self.bucket.pop("hold_until", None)  # 它能用了，按住期提前结束
            self.bucket.pop("verify_fail", None)
            self.remember_ms(self.current, ms)
        else:
            self.bucket["verify_miss"] = int(self.bucket.get("verify_miss") or 0) + 1
            self.bucket["verify_fail"] = {self.current: time.time()}
        save_state(self.state)
        return ok, why

    def remember_ms(self, name, ms):
        """记住某个节点把真实目标读回来要多久：同一层级要换人时，按这个挑而不是按 204 延迟。"""
        if not self.verify or not name or not ms:
            return
        marks = {n: v for n, v in (self.bucket.get("node_ms") or {}).items()
                 if isinstance(v, dict) and self.now - float(v.get("ts", 0)) < NODE_MS_TTL}
        marks[name] = {"ms": int(ms), "ts": self.now}
        self.bucket["node_ms"] = marks

    def verify_missed(self) -> int:
        return int(self.bucket.get("verify_miss") or 0)

    def verify_due(self) -> bool:
        """到点了没：切换后立刻验过（note_switch 里写了时间），平时按间隔轮询。"""
        if not self.verify:
            return False
        last = float(self.bucket.get("verify_ok_at") or 0)
        return (self.now - last) > max(0, self.verify_interval)

    def try_switch(self, candidate, delay, reason, revert_to="") -> int:
        """切过去，必要时用真实目标验收；验收失败就退回并隔离该节点。"""
        try:
            put_selector(self.group, candidate)
        except Exception as exc:
            print(f"ERROR 切换失败: {exc}", file=sys.stderr)
            return 1
        if not self.verify or DRY_RUN:
            self.note_switch(candidate)
            print(f"SWITCH {self.current or '(none)'} -> {candidate} ({delay}ms) —— {reason}")
            return 0
        try:
            ok, why, ms = verify_confirmed(self.verify, self.verify_timeout, self.verify_max_ms)
        except NetworkUnavailable:
            if self.current:
                put_selector(self.group, self.current)
            raise
        if ok:
            self.remember_ms(candidate, ms)
            self.note_switch(candidate)
            print(f"SWITCH {self.current or '(none)'} -> {candidate} ({delay}ms) —— {reason}"
                  f"（真连验收通过）")
            return 0
        self.bucket["verify_fail"] = {candidate: time.time()}
        _avoid(self.state, self.group, candidate, QUARANTINE_SECONDS)
        self.avoid[candidate] = time.time() + QUARANTINE_SECONDS
        print(f"REJECT {candidate} ({delay}ms) 延迟达标但真连失败：{why}")
        if revert_to:
            try:
                put_selector(self.group, revert_to)
                print(f"REVERT -> {revert_to}（候选验收失败，先保住能用的出口）")
            except Exception as exc:
                print(f"ERROR 回退失败: {exc}", file=sys.stderr)
                return 1
        return 1

    def no_exit_error(self):
        self.bucket.update({"last_error": time.time(), "error": "没有任何健康节点可用",
                            "nodes": len(self.members)})
        save_state(self.state)
        print(f"ERROR [{self.group}] 没有任何健康节点可用"
              f"（{len(self.members)} 个节点，等待重新检查）", file=sys.stderr)


def decide(cfg, providers, proxies, health, owner, state) -> int:
    """一个组的一次决策：评估当前出口 → 挑候选 → （验真）切换 → 记账。"""
    t = Target(cfg, proxies, health, owner, state)
    if not t.group_obj:
        print(f"ERROR [{t.group}] 找不到这个组", file=sys.stderr)
        return 1
    if not t.members:
        print(f"ERROR [{t.group}] 组里一个节点都没有（订阅/配置是空的）", file=sys.stderr)
        return 1

    # 当前出口的判断，三个读数都算数：
    #   1) 端到端实测（经本机代理端口打一次 204）—— 出口刚断时这是唯一及时的读数。
    #   2) mihomo 的 history —— 用来拿延迟值，并作为第二意见。
    #   3) 真实目标验收（组配了 verify 才有）—— 延迟绿但 ginmi/google 打不开的
    #      节点，只有这一关能看出来（2026-12-12 事故）。
    hist_delay = fresh_delay(t.health, t.current, t.now) if t.current else None
    cur_delay = hist_delay
    cur_alive = bool(t.current) and hist_delay is not None
    slow_exit = False
    e2e_ok = bool(t.current) and exit_probe(t.probe_url)
    if e2e_ok:
        cur_alive = True  # 端到端通：以实测为准。缓存里的“死”只是还没刷新。
    elif offline():
        raise NetworkUnavailable
    elif t.current:
        if cur_alive:
            slow_exit = True
        else:
            provider = t.owner.get(t.current, "")
            if provider:
                if refresh_provider(provider):
                    time.sleep(1.5)
                    _, t.health, t.owner = collect(providers)
                    cur_delay = fresh_delay(t.health, t.current, time.time())
            else:
                cur_delay = probe(t.current)
            cur_alive = cur_delay is not None

    if t.verify and t.current and (not cur_alive or t.verify_due() or slow_exit or t.bucket.get("failures")):
        was_due = t.verify_due()
        ok, why = t.verify_exit()
        if ok:
            cur_alive, slow_exit = True, False
            if was_due:
                print(f"VERIFY [{t.group}] {t.current} 真连通过（{', '.join(t.verify)}）")
        else:
            misses = t.verify_missed()
            hold_until = float(t.bucket.get("hold_until") or 0)
            if e2e_ok and hold_until > t.now:
                # 204 通、只是真连不达标，而且整组刚试过一轮候选全不达标：
                # 这时再撤节点只会换汤不换药。按住到 hold_until，交给人判断。
                print(f"HOLD  [{t.group}] {t.current} 真连仍不达标，但整条线刚整体失败过一轮"
                      f"（{int(hold_until - t.now)}s 内不再折腾）：{why}")
                return 1
            elif misses < VERIFY_MISS_LIMIT:
                print(f"VERIFY [{t.group}] {t.current} 本次不达标（第 {misses}/{VERIFY_MISS_LIMIT} 次）：{why}")
                if t.bucket.get("failures"):
                    return 1
            else:
                cur_alive, slow_exit = False, False
                print(f"VERIFY [{t.group}] {t.current} 真连失败（连续 {misses} 次）：{why}")

    # 出口实测失败时，不能用同一节点旧的绿色历史推翻真实结果。
    candidates = t.members if cur_alive else [n for n in t.members if n != t.current]
    if not candidates:
        return 1
    target, target_delay = pick_fresh(candidates, t.health, t.owner, t.now, set(t.avoid),
                                       t.bucket.get("node_ms"))
    if target is None and cur_alive and e2e_ok:
        # 内核刚启动或测速历史过期时，当前真实请求仍成功，无需批量刷新。
        t.mark_ok()
        return 0
    if target is None:
        target, target_delay = ladder(providers, candidates, t.health, t.owner, t.now)

    if target is None:  # 没有健康记录，给内核和订阅自身的更新留出时间
        target, target_delay = resync(providers, candidates, state)
        if target is None:
            t.no_exit_error()
            return 1
        print(f"RECOVER [{t.group}] 更新订阅后拿到健康节点")
        return 0 if t.try_switch(target, target_delay, "全挂自救后接回") == 0 else 1

    if target == t.current:
        t.mark_ok()
        print(f"OK    [{t.group}] {t.current} ({target_delay}ms) 已是最优先的健康节点")
        return 0

    # 当前出口不可用：立即降级，不受冷却期限制；候选要验真才会留下。
    if not cur_alive:
        original = t.current
        _avoid(state, t.group, t.current, AVOID_SECONDS, t.now)
        tries = 0
        while target is not None and tries < MAX_SWITCH_TRIES:
            # 当前出口已经死了，没有回退价值：验收失败就让下一轮循环试下一个候选。
            code = t.try_switch(target, target_delay, "当前出口实测不通，立即转到下一家")
            if code == 0:
                return 0
            tries += 1
            candidates.remove(target)
            target, target_delay = pick_fresh(candidates, t.health, t.owner, t.now, set(t.avoid),
                                       t.bucket.get("node_ms"))
        # 所有候选都过不了验收：退回原来的（至少不比开工前更差）。
        # 不记“上次可用”节点：对带 verify 的组，只有验真过的才算可用，而验真过的
        # 还得先经过一轮才能确认 —— 拿个旧名字回退，等于用一个没验过的节点顶包。
        t.bucket["hold_until"] = time.time() + HOLD_AFTER_TOTAL_FAILURE
        save_state(t.state)
        if original:
            try:
                put_selector(t.group, original)
                print(f"RECOVER [{t.group}] 候选全过不了真连验收（线路整体慢？），"
                      f"退回 {original}，{HOLD_AFTER_TOTAL_FAILURE}s 内不再折腾")
                return 1
            except Exception:
                pass
        t.no_exit_error()
        return 1

    cur_ms = f"{cur_delay}ms" if cur_delay is not None else "实测通"

    if slow_exit:
        since = t.now - float(t.bucket.get("last_switch", 0) or 0)
        if since < COOLDOWN:
            t.mark_ok()
            print(f"HOLD  [{t.group}] {t.current} ({cur_ms}) 保持 —— 出口实测很慢但未到必换，"
                  f"距上次切换 {since:.0f}s（冷却 {COOLDOWN}s）")
            return 0
        code = t.try_switch(target, target_delay, f"更健康的节点（本出口实测 {cur_ms} 不通畅）",
                            revert_to=t.current)
        if code == 0:
            _avoid(state, t.group, t.current, AVOID_SECONDS, t.now)
        return code

    current_provider = t.owner.get(t.current, "")
    target_provider = t.owner.get(target, "")
    t_key, c_key = tier_key(target, target_provider), tier_key(t.current, current_provider)
    if t_key > c_key:
        t.mark_ok()
        print(f"HOLD  [{t.group}] {t.current} ({cur_ms}) 保持 —— "
              f"候选 {target} ({target_delay}ms) 优先级不高于当前")
        return 0
    if t_key == c_key:
        t.mark_ok()
        print(f"HOLD  [{t.group}] {t.current} ({cur_ms}) 保持 —— 同地区同机场同倍率候选 "
              f"{target} ({target_delay}ms)，不切换")
        return 0

    if t_key[0] < c_key[0]:
        why = (f"更高层级机场可用（{prov_label(target_provider)} → "
               f"{prov_label(current_provider)} 降为备线）")
    elif t_key[1] < c_key[1]:
        why = f"同机场内更高优先级地区 {region(target)}"
    else:
        why = f"同机场同地区更低倍率 {mult(target)}倍"

    since = t.now - float(t.bucket.get("last_switch", 0) or 0)
    if since < COOLDOWN:
        t.mark_ok()
        print(f"HOLD  [{t.group}] {t.current} ({cur_ms}) 保持 —— 更优的 {target} "
              f"({target_delay}ms) 存在（{why}），但距离上次切换仅 {since:.0f}s（冷却 {COOLDOWN}s）")
        return 0
    return t.try_switch(target, target_delay, why, revert_to=t.current)


class NetworkUnavailable(Exception):
    """网络在探测期间消失。中止本轮，不把本机故障记到节点上。"""


def offline():
    """只读本机状态。未知时保留原有自愈，不能用代理自己的探测结果判断断网。"""
    try:
        def has_route(family):
            routes = json.loads(subprocess.check_output(
                ["ip", "-j", family, "route", "show", "table", "main", "default"],
                stderr=subprocess.DEVNULL, timeout=2))
            return any(r.get("dev") not in (None, "lo") and "linkdown" not in r.get("flags", [])
                       and not os.path.exists(f"/sys/class/net/{r['dev']}/tun_flags") for r in routes)

        if not has_route("-4") and not has_route("-6"):
            return True
        status = subprocess.check_output(
            ["nmcli", "-t", "-f", "STATE,CONNECTIVITY", "general"],
            env={**os.environ, "LC_ALL": "C"}, stderr=subprocess.DEVNULL, timeout=2)
        state, _, connectivity = status.strip().partition(b":")
        return state in (b"asleep", b"disconnected", b"connecting", b"disconnecting") or connectivity in (b"none", b"portal")
    except (OSError, subprocess.SubprocessError, ValueError):
        return False


def main(argv=None):
    global DRY_RUN
    argv = list(sys.argv[1:] if argv is None else argv)
    only = None
    if "--dry-run" in argv:
        DRY_RUN = True
        argv.remove("--dry-run")
    if "--group" in argv:
        i = argv.index("--group")
        try:
            only = argv[i + 1]
        except IndexError:
            print("ERROR --group 需要一个组名", file=sys.stderr)
            return 2
    elif argv:
        print(f"ERROR 未知参数: {' '.join(argv)}", file=sys.stderr)
        return 2

    if only and only not in group_names():
        print(f"ERROR 没有托管组叫 {only}（现有: {', '.join(group_names())}）", file=sys.stderr)
        return 2
    if offline():
        return 0

    with open(LOCK_PATH, "w") as lock_fh:
        try:
            fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("OK    另一次运行还在进行，本次跳过")
            return 0
        return run_cycle(only)


def run_cycle(only):
    state = migrate_state(load_state())
    now = time.time()
    due = [cfg for cfg in TARGETS if (not only or cfg["group"] == only)
           and (only or DRY_RUN or group_state(state, cfg["group"]).get("retry_at", 0) <= now)]
    if not due:
        return 0
    providers = {}
    try:
        proxies, health, owner = collect(providers)
    except Exception as exc:
        print(f"ERROR 连不上 mihomo API: {exc}", file=sys.stderr)
        for cfg in due:
            record_retry(group_state(state, cfg["group"]))
        save_state(state)
        return 1

    check_subscriptions(state, providers)
    code = 0
    for cfg in due:
        bucket = group_state(state, cfg["group"])
        try:
            rc = decide(cfg, providers, proxies, health, owner, state)
        except NetworkUnavailable:
            return code
        except Exception as exc:
            print(f"ERROR [{cfg['group']}] 决策异常: {exc}", file=sys.stderr)
            rc = 1
        if rc:
            record_retry(bucket)
            save_state(state)
        else:
            bucket.pop("failures", None)
            bucket.pop("retry_at", None)
            save_state(state)
        code = code or rc
    return code


if __name__ == "__main__":
    sys.exit(main())
