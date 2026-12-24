#!/usr/bin/env python3
"""auto-select.py 的离线测试：不连 mihomo API、不切组、不写真实状态。

重点覆盖两件最容易悄悄坏掉的事：
  * 状态/回避名单按组隔离，且老格式（v1 扁平）能迁移 —— 迁移错了就是“切换
    冷却失效、节点反复横跳”或者“一个组的坏节点把另一个组也拉黑”。
  * 真连验收闸门（verify）—— 2026-12-12 AI专线事故的正解：延迟达标但真连
    失败时必须隔离该节点、不得记账成一次成功切换。
"""

import importlib.util
import json
import shutil
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent

spec = importlib.util.spec_from_file_location(
    "autosel", SKILL_DIR / "scripts" / "auto-select.py"
)
auto = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auto)


class OfflineTests(unittest.TestCase):
    def test_skip_before_api_or_state(self):
        route = b'[{"dev":"wlan0"}]'
        for replies in ([b'[]', b'[]'], [b'[{"dev":"eth0","flags":["linkdown"]}]', b'[]'],
                        [route, b'connected:none'], [route, b'connected:portal'],
                        [route, b'connecting:unknown'], [route, b'disconnected:unknown']):
            with patch.object(auto.subprocess, 'check_output', side_effect=replies), \
                    patch.object(auto, 'collect') as collect, patch.object(auto, 'save_state') as save, \
                    patch.object(auto, 'notify_send') as send:
                self.assertEqual(auto.main([]), 0)
                collect.assert_not_called()
                save.assert_not_called()
                send.assert_not_called()

    def test_tun_only_without_hardcoded_names(self):
        with patch.object(auto.subprocess, 'check_output', return_value=b'[{"dev":"custom-tunnel"}]'), \
                patch.object(auto.os.path, 'exists', return_value=True):
            self.assertTrue(auto.offline())

    def test_reconnect_ipv6_and_unknown(self):
        for replies in ([b'[]', b'[{"dev":"wwan0"}]', b'connected:full'],
                        [b'[{"dev":"eth0"}]', b'connected:limited'], FileNotFoundError()):
            with patch.object(auto.subprocess, 'check_output', side_effect=replies):
                self.assertFalse(auto.offline())


class FakeResp:
    def __init__(self, status=200):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, n=-1):
        return b"x" * (n if isinstance(n, int) and n > 0 else 0)


class FakeOpener:
    """按顺序返回状态码；status 为 Exception 时抛出。"""

    def __init__(self, statuses, calls=None):
        self.statuses = list(statuses)
        self.calls = calls if calls is not None else []

    def open(self, req, timeout=None):
        self.calls.append((req.full_url, timeout))
        item = self.statuses.pop(0) if self.statuses else 200
        if isinstance(item, Exception):
            raise item
        return FakeResp(item)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="autosel-test-"))
        self._saved = {}
        for key, value in {
            "STATE_PATH": str(self.tmp / "state.json"),
            "CONFIG_PATH": str(self.tmp / "config.yaml"),
        }.items():
            self._saved[key] = getattr(auto, key)
            setattr(auto, key, value)
        (self.tmp / "config.yaml").write_text("mixed-port: 7890\n", encoding="utf-8")
        self._sleep = auto.time.sleep
        auto.time.sleep = lambda *a, **k: None

    def tearDown(self):
        auto.time.sleep = self._sleep
        for key, value in self._saved.items():
            setattr(auto, key, value)
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestRecovery(Base):
    def test_snapshot_reads_two_cached_endpoints(self):
        providers = {}
        snapshots = [{"proxies": {"local": {"alive": True}}}, {"providers": {
            "remote": {"vehicleType": "HTTP", "proxies": [{"name": "remote1"}], "subscriptionInfo": {"Total": 100}},
            "shadow": {"vehicleType": "Compatible"}}}]
        with patch.object(auto, 'api', side_effect=snapshots) as api:
            _, _, owner = auto.collect(providers)
            self.assertEqual([c.args[0] for c in api.call_args_list], ['/proxies', '/providers/proxies'])
            self.assertEqual(owner, {'local': '', 'remote1': 'remote'})
            self.assertEqual(providers['remote']['subscriptionInfo']['Total'], 100)

    def test_outage_silent_backoff_then_recovery(self):
        cfg = auto.normalize_group('test')
        with patch.object(auto, 'LOCK_PATH', str(self.tmp / 'lock')), patch.object(auto, 'TARGETS', [cfg]), \
                patch.object(auto, 'offline', return_value=False), patch.object(auto, 'notify_send') as notify, \
                patch.object(auto.time, 'time', return_value=10000) as clock, \
                patch.object(auto, 'collect', return_value=({'test': {'all': []}}, {}, {})) as collect:
            for n, delay in enumerate([30, 60, 120, 240, 300, 300], 1):
                self.assertEqual(auto.main([]), 1)
                self.assertEqual(auto.load_state()['groups']['test']['retry_at'], clock.return_value + delay)
                clock.return_value += delay - 1
                self.assertEqual(auto.main([]), 0)
                self.assertEqual(collect.call_count, n)
                clock.return_value += 1
            with patch.object(auto, 'decide', return_value=0):
                self.assertEqual(auto.main([]), 0)
            self.assertNotIn('retry_at', auto.load_state()['groups']['test'])
            notify.assert_not_called()

    def test_expired_days_do_not_renotify(self):
        state = {}
        def update(expire):
            auto.check_subscriptions(state, {'test': {'subscriptionInfo': {'Expire': expire, 'Total': 100, 'Download': 50}}})
        with patch.object(auto, 'notify_send') as send, \
                patch.object(auto.time, 'time', side_effect=lambda: 200000):
            update(199999)
        with patch.object(auto, 'notify_send') as send, \
                patch.object(auto.time, 'time', side_effect=lambda: 286400):
            update(199999)
            send.assert_not_called()

    def test_subscription_transitions_only(self):
        state = {}
        def update(**info):
            auto.check_subscriptions(state, {'test': {'subscriptionInfo': info}})
        with patch.object(auto, 'notify_send') as send:
            update(Total=100, Download=85)
            update(Total=100, Download=95)
            update()
            update(Total=100, Download=99)
            self.assertEqual(send.call_count, 1)
            update(Total=100, Download=99, Expire=10)
            update(Total=100, Download=99, Expire=10)
            self.assertEqual(send.call_count, 2)
            update(Total=100, Download=0, Expire=9999999999)
            update(Total=100, Download=85, Expire=9999999999)
            self.assertEqual(send.call_count, 3)

    def test_shared_refresh_budget(self):
        state = {}
        with patch.object(auto, 'offline', return_value=False), patch.object(auto, 'update_provider') as update, \
                patch.object(auto, 'collect', return_value=({}, {}, {})):
            for _ in range(3):
                auto.resync({'provider': {}}, ['node'], state)
            update.assert_called_once_with('provider')

    def test_good_exit_does_not_force_refresh_when_history_is_empty(self):
        with patch.object(auto, 'exit_probe', return_value=True), patch.object(auto, 'ladder') as ladder:
            cfg = auto.normalize_group('test')
            self.assertEqual(auto.decide(cfg, {}, {'test': {'all': ['node'], 'now': 'node'}}, {}, {}, {}), 0)
            ladder.assert_not_called()


class TestNormalizeGroup(Base):
    def test_string_form(self):
        g = auto.normalize_group("AI专线")
        self.assertEqual(g["group"], "AI专线")
        self.assertEqual(g["verify"], [])
        self.assertEqual(g["verify_interval_s"], 0)
        self.assertEqual(g["verify_max_ms"], auto.VERIFY_MAX_MS)
        self.assertEqual(g["probe_url"], auto.TEST_URL)

    def test_full_form_keeps_verify(self):
        g = auto.normalize_group({
            "group": "AI专线",
            "verify": ["https://gemini.google.com/"],
            "verify_interval_s": 120,
            "verify_timeout_s": 10,
        })
        self.assertEqual(g["verify"], ["https://gemini.google.com/"])
        self.assertEqual(g["verify_interval_s"], 120)
        self.assertEqual(g["verify_timeout_s"], 10.0)

    def test_non_http_targets_are_dropped(self):
        g = auto.normalize_group({"group": "x", "verify": ["gemini.google.com", "https://ok/"]})
        self.assertEqual(g["verify"], ["https://ok/"])

    def test_empty_name_is_none(self):
        self.assertIsNone(auto.normalize_group({"group": "  "}))
        self.assertIsNone(auto.normalize_group(42))


class TestStateIsolation(Base):
    def test_legacy_flat_state_migrates_to_first_group(self):
        legacy = {"last_switch": 111.0, "avoid": {"a": 9999999999}, "notified_at": 5.0,
                  "last_ok": 1.0}
        state = auto.migrate_state(dict(legacy))
        bucket = state["groups"][auto.GROUP]
        self.assertEqual(bucket["last_switch"], 111.0)
        self.assertEqual(bucket["avoid"], {"a": 9999999999})
        self.assertNotIn("last_switch", state)

    def test_migration_is_idempotent(self):
        state = auto.migrate_state({"last_switch": 1.0})
        again = auto.migrate_state(state)
        self.assertEqual(again["groups"][auto.GROUP]["last_switch"], 1.0)

    def test_groups_do_not_share_avoid_lists(self):
        state = {}
        auto._avoid(state, "节点列表", "坏节点A", 600)
        auto._avoid(state, "AI专线", "坏节点B", 600)
        self.assertIn("坏节点A", auto.group_state(state, "节点列表")["avoid"])
        self.assertNotIn("坏节点A", auto.group_state(state, "AI专线")["avoid"])
        self.assertIn("坏节点B", auto.group_state(state, "AI专线")["avoid"])

    def test_expired_avoid_entries_are_dropped(self):
        state = {"groups": {"AI专线": {"avoid": {"old": 1.0, "new": 9999999999}}}}
        avoid = auto.active_avoid(state, "AI专线", now_ts=100.0)
        self.assertEqual(set(avoid), {"new"})
        self.assertEqual(set(auto.group_state(state, "AI专线")["avoid"]), {"new"})

    def test_dry_run_does_not_persist(self):
        auto.DRY_RUN = True
        try:
            state = {}
            auto._avoid(state, "节点列表", "x", 600)
            self.assertEqual(state, {})
        finally:
            auto.DRY_RUN = False


class TestHealthRules(Base):
    def setUp(self):
        super().setUp()
        self._junk = auto.JUNK_REGEX

    def tearDown(self):
        auto.JUNK_REGEX = self._junk
        super().tearDown()

    def test_fresh_delay_requires_alive_and_fresh(self):
        now = 1000.0
        health = {
            "ok": {"alive": True, "delay": 300, "time": now - 10},
            "stale": {"alive": True, "delay": 300, "time": now - auto.FRESHNESS - 1},
            "dead": {"alive": False, "delay": 300, "time": now},
            "slow": {"alive": True, "delay": auto.MAX_DELAY + 1, "time": now},
        }
        self.assertEqual(auto.fresh_delay(health, "ok", now), 300)
        self.assertIsNone(auto.fresh_delay(health, "stale", now))
        self.assertIsNone(auto.fresh_delay(health, "dead", now))
        self.assertIsNone(auto.fresh_delay(health, "slow", now))
        self.assertIsNone(auto.fresh_delay(health, "missing", now))

    def test_junk_nodes_are_never_healthy(self):
        health = {"官网：x": {"alive": True, "delay": 100, "time": 1000.0}}
        self.assertIsNone(auto.fresh_delay(health, "官网：x", 1000.0))

    def test_provider_tier_beats_region(self):
        """备线机场的美国节点，不能盖过主线的香港节点（主线优先级更高）。"""
        saved = auto.PROVIDER_ORDER
        auto.PROVIDER_ORDER = [{"label": "主线", "source": "main"},
                               {"label": "备线", "source": "backup"}]
        try:
            main_hk = auto.tier_key("香港原生 01", "main")
            backup_us = auto.tier_key("美国 凤凰城 01", "backup")
            self.assertLess(main_hk, backup_us)
        finally:
            auto.PROVIDER_ORDER = saved


class TestVerifyGate(Base):
    def test_verify_targets_passes_when_all_ok(self):
        self._opener = FakeOpener([200, 204])
        auto.local_opener = lambda: self._opener
        ok, why, ms = auto.verify_targets(["https://gemini.google.com/", "https://www.google.com/"], 8)
        self.assertTrue(ok, why)

    def test_verify_targets_fails_on_http_error(self):
        auto.local_opener = lambda: FakeOpener([403])
        ok, why, ms = auto.verify_targets(["https://gemini.google.com/"], 8)
        self.assertFalse(ok)
        self.assertIn("403", why)

    def test_verify_targets_fails_on_timeout(self):
        auto.local_opener = lambda: FakeOpener([TimeoutError("timed out")])
        ok, why, ms = auto.verify_targets(["https://gemini.google.com/"], 8)
        self.assertFalse(ok)
        self.assertIn("TimeoutError", why)

    def test_verify_confirmed_retries_before_declaring_dead(self):
        opener = FakeOpener([TimeoutError("blip"), 200])
        auto.local_opener = lambda: opener
        ok, _, _ = auto.verify_confirmed(["https://gemini.google.com/"], 8)
        self.assertTrue(ok, "第一次抖动不该判死")
        self.assertEqual(len(opener.calls), 2)

    def test_slow_response_is_not_usable(self):
        """能建 TLS、能回 200，但慢到 8s 以上 —— 也算不能用。"""
        import unittest.mock as mock
        auto.local_opener = lambda: FakeOpener([200])
        # deadline=None 时不查剩余预算：(1) 起点 (2) 结束时 elapsed=9s > 8s 上限
        with mock.patch("time.monotonic", side_effect=[0.0, 9.0]):
            ok, why, ms = auto.verify_targets(["https://gemini.google.com/"], 10, None, 8000)
        self.assertFalse(ok)
        self.assertIn("不算能用", why)

    def test_no_targets_means_no_gate(self):
        ok, why, _ = auto.verify_targets([], 8)
        self.assertTrue(ok)
        self.assertEqual(why, "no-target")


class TestSwitchVerification(Base):
    def make_target(self, verify=("https://gemini.google.com/",)):
        proxies = {"AI专线": {"all": ["节点A", "节点B"], "now": "节点A"}}
        cfg = {"group": "AI专线", "verify": list(verify), "probe_url": auto.TEST_URL,
               "verify_interval_s": 120, "verify_timeout_s": 8}
        state = {}
        return auto.Target(cfg, proxies, {}, {}, state)

    def test_rejected_candidate_is_quarantined_and_not_recorded(self):
        t = self.make_target()
        saved = auto.put_selector
        auto.put_selector = lambda group, name: None
        auto.local_opener = lambda: FakeOpener([TimeoutError("tls timeout")] * 3)
        try:
            code = t.try_switch("节点B", 300, "test")
        finally:
            auto.put_selector = saved
        self.assertEqual(code, 1)
        self.assertNotIn("last_switch", t.bucket)
        self.assertIn("节点B", auto.group_state(t.state, "AI专线")["avoid"])
        self.assertGreater(t.bucket["verify_fail"]["节点B"], 0)

    def test_verified_candidate_is_recorded(self):
        t = self.make_target()
        saved = auto.put_selector
        auto.put_selector = lambda group, name: None
        auto.local_opener = lambda: FakeOpener([200])
        try:
            code = t.try_switch("节点B", 300, "test")
        finally:
            auto.put_selector = saved
        self.assertEqual(code, 0)
        self.assertIsInstance(t.bucket["last_switch"], float)
        self.assertGreater(t.bucket["verify_ok_at"], 0)
        self.assertNotIn("节点B", auto.group_state(t.state, "AI专线").get("avoid", {}))

    def test_consecutive_misses_are_counted_and_reset(self):
        """单次不达标只记一笔，连续才算死；一次成功就清零。"""
        t = self.make_target()
        auto.local_opener = lambda: FakeOpener([TimeoutError("dead")] * 2)
        t.verify_exit()
        self.assertEqual(t.verify_missed(), 1)
        t.verify_exit()
        self.assertEqual(t.verify_missed(), 2)
        auto.local_opener = lambda: FakeOpener([200])
        t.verify_exit()
        self.assertEqual(t.verify_missed(), 0)

    def test_group_without_verify_switches_without_probing(self):
        t = self.make_target(verify=())
        saved = auto.put_selector
        auto.put_selector = lambda group, name: None
        auto.local_opener = lambda: FakeOpener([500])  # 不该被调用
        try:
            code = t.try_switch("节点B", 300, "test")
        finally:
            auto.put_selector = saved
        self.assertEqual(code, 0)
        self.assertEqual(t.bucket["to"], "节点B")


class TestCandidatePreference(Base):
    def test_same_tier_prefers_known_fast_node(self):
        members = ["美国 凤凰城 05", "美国 凤凰城 06"]
        health = {n: {"alive": True, "delay": 300, "time": 1000.0} for n in members}
        owner = {n: "" for n in members}
        saved = auto.PROVIDER_ORDER
        auto.PROVIDER_ORDER = [{"label": "内联", "source": ""}]
        try:
            name, _ = auto.pick_fresh(members, health, owner, 1000.0)
            self.assertEqual(name, "美国 凤凰城 05")  # 无数据时按名字顺序
            name, _ = auto.pick_fresh(
                members, health, owner, 1000.0,
                prefer_ms={"美国 凤凰城 06": {"ms": 3200, "ts": 999.0}},
            )
            self.assertEqual(name, "美国 凤凰城 06")  # 有数据时按真连耗时
        finally:
            auto.PROVIDER_ORDER = saved

    def test_preference_never_crosses_tier(self):
        """备线的“更快”节点不能抢主线的位置（层级优先于耗时）。"""
        members = ["香港原生 01", "美国 凤凰城 06"]
        health = {n: {"alive": True, "delay": 300, "time": 1000.0} for n in members}
        owner = {"香港原生 01": "main", "美国 凤凰城 06": "backup"}
        saved = auto.PROVIDER_ORDER
        auto.PROVIDER_ORDER = [{"label": "主线", "source": "main"}, {"label": "备线", "source": "backup"}]
        try:
            name, _ = auto.pick_fresh(
                members, health, owner, 1000.0,
                prefer_ms={"美国 凤凰城 06": {"ms": 500, "ts": 999.0}},
            )
            self.assertEqual(name, "香港原生 01")
        finally:
            auto.PROVIDER_ORDER = saved


class TestSubscriptionAlert(Base):
    def test_expired_subscription_is_flagged(self):
        now = 1797084000.0
        msg = auto.subscription_alert("lvshu", {"Expire": 1793981683, "Total": 100, "Upload": 0, "Download": 0}, now)
        self.assertIn("已过期", msg)

    def test_quota_threshold_is_flagged(self):
        now = 1797084000.0
        info = {"Total": 1000, "Upload": 400, "Download": 500, "Expire": 0}
        self.assertIn("90%", auto.subscription_alert("smjc", info, now))

    def test_healthy_subscription_is_quiet(self):
        now = 1797084000.0
        info = {"Total": 1000, "Upload": 100, "Download": 100, "Expire": now + 86400 * 10}
        self.assertIsNone(auto.subscription_alert("good", info, now))

    def test_missing_info_is_quiet(self):
        self.assertIsNone(auto.subscription_alert("x", {}, 1797084000.0))
        self.assertIsNone(auto.subscription_alert("x", None, 1797084000.0))


class TestManifestTargets(Base):
    def test_manifest_managed_groups_drive_targets(self):
        manifest = self.tmp / "manifest.json"
        manifest.write_text(json.dumps({
            "group_name": "节点列表",
            "managed_groups": [
                {"group": "节点列表", "verify": []},
                {"group": "AI专线", "verify": ["https://gemini.google.com/"],
                 "verify_interval_s": 120, "verify_timeout_s": 10},
            ],
        }), encoding="utf-8")
        saved = auto.MANIFEST_PATH
        saved_targets = auto.TARGETS
        try:
            auto.MANIFEST_PATH = str(manifest)
            auto.load_manifest_policy()
            self.assertEqual(auto.group_names(), ["节点列表", "AI专线"])
            ai = auto.TARGETS[1]
            self.assertEqual(ai["verify"], ["https://gemini.google.com/"])
            self.assertEqual(auto.GROUP, "节点列表")
        finally:
            auto.MANIFEST_PATH = saved
            auto.TARGETS = saved_targets

    def test_old_manifest_without_managed_groups(self):
        manifest = self.tmp / "manifest.json"
        manifest.write_text(json.dumps({"group_name": "节点列表"}), encoding="utf-8")
        saved = auto.MANIFEST_PATH
        saved_targets = auto.TARGETS
        try:
            auto.MANIFEST_PATH = str(manifest)
            auto.load_manifest_policy()
            self.assertEqual(auto.group_names(), ["节点列表"])
            self.assertEqual(auto.TARGETS[0]["verify"], [])
        finally:
            auto.MANIFEST_PATH = saved
            auto.TARGETS = saved_targets


if __name__ == "__main__":
    unittest.main()
