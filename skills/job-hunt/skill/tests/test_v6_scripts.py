#!/usr/bin/env python3
"""job-hunt v6.0 新增脚本单元测试与 CLI 冒烟测试（纯 stdlib，全 mock/dry-run）。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import gws_dispatch  # noqa: E402
import triage_inbox  # noqa: E402
import verify_targets_mx  # noqa: E402


class TestVerifyTargetsMx(unittest.TestCase):
    def test_extract_formats_and_strikethrough(self) -> None:
        md = (
            "| 公司 | 邮箱 | 状态 |\n"
            "|---|---|---|\n"
            "| 示例A | `hr@example-ok.com` | 活跃 |\n"
            "| ~~已淘汰~~ | ~~`old@dead.example`~~ | 已招满 |\n"
            "| 示例B | `hr@example-ok.com` | 重复 |\n"
        )
        all_emails = verify_targets_mx.extract_emails(md, fmt="md", skip_strikethrough=False)
        self.assertEqual([e["email"] for e in all_emails], ["hr@example-ok.com", "old@dead.example"])

        filtered = verify_targets_mx.extract_emails(md, fmt="md", skip_strikethrough=True)
        self.assertEqual([e["email"] for e in filtered], ["hr@example-ok.com"])

        csv_text = "company,email\nAlpha,jobs@alpha.example\nBeta,hi@beta.example\n"
        csv_emails = verify_targets_mx.extract_emails(csv_text, fmt="csv")
        self.assertEqual([e["email"] for e in csv_emails], ["jobs@alpha.example", "hi@beta.example"])

        json_text = json.dumps([{"to": "team@gamma.example"}, {"nested": {"email": "Team@Gamma.example"}}])
        json_emails = verify_targets_mx.extract_emails(json_text, fmt="json")
        self.assertEqual(len(json_emails), 1)
        self.assertEqual(json_emails[0]["email"], "team@gamma.example")

    def test_doh_statuses_and_gate(self) -> None:
        def fake_fetcher(url: str, timeout: float) -> dict:
            if "ok.example" in url:
                return {"Status": 0, "Answer": [{"type": 15, "data": "10 mx.ok.example."}]}
            if "nx.example" in url:
                return {"Status": 3}
            if "nomx.example" in url:
                return {"Status": 0, "Answer": [{"type": 1, "data": "1.2.3.4"}]}
            if "nullmx.example" in url:
                return {"Status": 0, "Answer": [{"type": 15, "data": "0 ."}]}
            raise TimeoutError("simulated timeout")

        report = verify_targets_mx.verify_targets(
            [
                (
                    "targets.md",
                    "a@ok.example\nb@nx.example\nc@nomx.example\nd@nullmx.example\ne@err.example\n",
                )
            ],
            fetcher=fake_fetcher,
        )
        statuses = {r["email"]: r["status"] for r in report["results"]}
        self.assertEqual(statuses["a@ok.example"], "OK_MX")
        self.assertEqual(statuses["b@nx.example"], "NXDOMAIN")
        self.assertEqual(statuses["c@nomx.example"], "NO_MX")
        self.assertEqual(statuses["d@nullmx.example"], "NO_MX")
        self.assertEqual(statuses["e@err.example"], "ERROR")
        self.assertFalse(verify_targets_mx.evaluate_gate(report))

        ok_only = verify_targets_mx.verify_targets(
            [("ok.md", "a@ok.example\nc@nomx.example\n")],
            fetcher=fake_fetcher,
        )
        self.assertFalse(verify_targets_mx.evaluate_gate(ok_only, allow_no_mx=False))
        self.assertTrue(verify_targets_mx.evaluate_gate(ok_only, allow_no_mx=True))

    def test_cli_stdin_mocked(self) -> None:
        fake_payload = {"Status": 0, "Answer": [{"type": 15, "data": "10 mx.example.com."}]}
        with mock.patch.object(verify_targets_mx, "_default_doh_fetch", return_value=fake_payload):
            with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as tf:
                tf.write("| 公司 | 邮箱 |\n|---|---|\n| Demo | `jobs@example.com` |\n")
                tmp_path = tf.name
            try:
                buf = subprocess.io if hasattr(subprocess, "io") else None
                del buf
                import io
                from contextlib import redirect_stdout

                out = io.StringIO()
                with redirect_stdout(out):
                    rc = verify_targets_mx.main([tmp_path, "--json"])
                self.assertEqual(rc, 0)
                parsed = json.loads(out.getvalue())
                self.assertEqual(parsed["summary"]["ok_mx"], 1)
            finally:
                os.unlink(tmp_path)


class TestGwsDispatch(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.attach_path = os.path.join(self.tmpdir.name, "resume.pdf")
        with open(self.attach_path, "wb") as fh:
            fh.write(b"%PDF-1.4\n%mock\n")

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def _task(self, to: str, company: str = "DemoCo", subject: str = "应聘 AI 实习", body: str = "你好，附上简历。") -> dict:
        return {
            "company": company,
            "to": to,
            "subject": subject,
            "body": body,
            "attach": self.attach_path,
        }

    def test_nda_forbidden_gate_blocks_all(self) -> None:
        tasks = [self._task("hr@good.example", body="我做过 SecretClient 的项目")]
        called = []

        def fake_runner(cmd: list[str]) -> tuple[int, str, str]:
            called.append(cmd)
            return 0, "{}", ""

        code, report = gws_dispatch.dispatch_tasks(
            tasks,
            mode="send",
            forbidden_terms=["SecretClient"],
            runner=fake_runner,
        )
        self.assertEqual(code, 2)
        self.assertEqual(len(report["validation_errors"]), 1)
        self.assertEqual(called, [])

    def test_dry_run_dedup_and_nxdomain_skip(self) -> None:
        tasks = [
            self._task("hr@good.example", company="GoodCo"),
            self._task("HR@good.example", company="DupCo"),
            self._task("hr@fake.example", company="FakeCo"),
        ]

        def fake_mx(domains: list[str]) -> dict[str, dict]:
            return {
                "good.example": {"domain": "good.example", "status": "OK_MX", "mx_records": ["10 mx.good.example."], "error": None},
                "fake.example": {"domain": "fake.example", "status": "NXDOMAIN", "mx_records": [], "error": None},
            }

        runner_calls = []

        def fake_runner(cmd: list[str]) -> tuple[int, str, str]:
            runner_calls.append(cmd)
            return 0, "{}", ""

        code, report = gws_dispatch.dispatch_tasks(
            tasks,
            mode="dry-run",
            mx_resolver=fake_mx,
            runner=fake_runner,
        )
        self.assertEqual(code, 0)
        self.assertEqual(runner_calls, [])
        statuses = [r["status"] for r in report["results"]]
        self.assertEqual(statuses, ["DRY_RUN_READY", "SKIP_DUPLICATE_IN_BATCH", "SKIP_NXDOMAIN"])

    def test_send_in_sent_dedup_batch_limit_jitter_and_log(self) -> None:
        tasks = [
            self._task("sent@ok.example", company="AlreadyCo"),
            self._task("one@ok.example", company="OneCo"),
            self._task("two@ok.example", company="TwoCo"),
            self._task("three@ok.example", company="ThreeCo"),
        ]

        def fake_mx(domains: list[str]) -> dict[str, dict]:
            return {d: {"domain": d, "status": "OK_MX", "mx_records": ["10 mx."], "error": None} for d in set(domains)}

        sent_cmds = []

        def fake_runner(cmd: list[str]) -> tuple[int, str, str]:
            sent_cmds.append(cmd)
            if "+triage" in cmd:
                q_idx = cmd.index("--query") + 1
                if "sent@ok.example" in cmd[q_idx]:
                    return 0, json.dumps({"messages": [{"id": "oldmsg123"}]}), ""
                return 0, json.dumps({"messages": []}), ""
            to_idx = cmd.index("--to") + 1
            recip = cmd[to_idx]
            return 0, f"Using keyring backend: keyring\n{json.dumps({'id': f'msg_{recip}', 'threadId': 'th1'})}", ""

        sleeps = []
        code, report = gws_dispatch.dispatch_tasks(
            tasks,
            mode="send",
            batch_size=2,
            min_delay=15.0,
            max_delay=30.0,
            mx_resolver=fake_mx,
            runner=fake_runner,
            sleeper=sleeps.append,
            rng=lambda a, b: 19.5,
        )
        self.assertEqual(code, 0)
        self.assertEqual(sleeps, [19.5])  # 只在第 2 封前等待一次
        statuses = [r["status"] for r in report["results"]]
        self.assertEqual(
            statuses,
            ["SKIP_ALREADY_SENT", "SENT_OK", "SENT_OK", "DEFERRED_BATCH_LIMIT"],
        )
        self.assertEqual(report["results"][1]["message_id"], "msg_one@ok.example")

        log_path = os.path.join(self.tmpdir.name, "sent-log.md")
        gws_dispatch.write_receipt_log(log_path, report)
        log_text = Path(log_path).read_text(encoding="utf-8")
        self.assertIn("msg_one@ok.example", log_text)
        self.assertIn("DEFERRED_BATCH_LIMIT", log_text)

    def test_circuit_breaker_on_571_and_consecutive_errors(self) -> None:
        tasks = [
            self._task("a@ok.example", company="A"),
            self._task("b@ok.example", company="B"),
            self._task("c@ok.example", company="C"),
        ]

        def fake_mx(domains: list[str]) -> dict[str, dict]:
            return {d: {"domain": d, "status": "OK_MX", "mx_records": ["10 mx."], "error": None} for d in set(domains)}

        def runner_571(cmd: list[str]) -> tuple[int, str, str]:
            if "+triage" in cmd:
                return 0, '{"messages": []}', ""
            return 1, "", "550 5.7.1 Message rejected due to unusual rate"

        code, report = gws_dispatch.dispatch_tasks(
            tasks,
            mode="send",
            mx_resolver=fake_mx,
            runner=runner_571,
            sleeper=lambda _: None,
        )
        self.assertEqual(code, 3)
        self.assertTrue(report["circuit_breaker_tripped"])
        self.assertEqual(
            [r["status"] for r in report["results"]],
            ["CIRCUIT_BREAKER_571", "ABORTED_CIRCUIT_BREAKER", "ABORTED_CIRCUIT_BREAKER"],
        )

        def runner_2err(cmd: list[str]) -> tuple[int, str, str]:
            if "+triage" in cmd:
                return 0, '{"messages": []}', ""
            return 1, "", "transient network failure"

        code2, report2 = gws_dispatch.dispatch_tasks(
            tasks,
            mode="draft",
            max_consecutive_errors=2,
            mx_resolver=fake_mx,
            runner=runner_2err,
            sleeper=lambda _: None,
        )
        self.assertEqual(code2, 3)
        self.assertTrue(report2["circuit_breaker_tripped"])
        self.assertEqual(
            [r["status"] for r in report2["results"]],
            ["ERROR_SEND", "ERROR_SEND", "ABORTED_CIRCUIT_BREAKER"],
        )

    def test_cli_dry_run_subprocess(self) -> None:
        tasks_file = os.path.join(self.tmpdir.name, "tasks.json")
        with open(tasks_file, "w", encoding="utf-8") as fh:
            json.dump([self._task("hr@example.com", company="ExampleCo")], fh, ensure_ascii=False)

        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "gws_dispatch.py"),
                "--tasks",
                tasks_file,
                "--no-check-mx",
                "--forbidden",
                "ConfidentialProject",
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["mode"], "dry-run")
        self.assertEqual(data["results"][0]["status"], "DRY_RUN_READY")


class TestTriageInbox(unittest.TestCase):
    def test_triage_classification_and_markdown(self) -> None:
        triage_list = {
            "messages": [
                {"id": "m_human", "from": "HR <hiring@studio.example>", "subject": "Re: 应聘 AI 实习", "date": "Mon, 14 Dec 2026 10:00:00 +0800", "labels": ["INBOX"]},
                {"id": "m_auto", "from": "jobs@ats.example", "subject": "感谢您的投递", "date": "Mon, 14 Dec 2026 10:05:00 +0800", "labels": ["INBOX"]},
                {"id": "m_nx", "from": "Mail Delivery Subsystem <mailer-daemon@googlemail.com>", "subject": "Delivery Status Notification (Failure)", "date": "Mon, 14 Dec 2026 10:10:00 +0800", "labels": ["INBOX"]},
                {"id": "m_nf", "from": "mailer-daemon@googlemail.com", "subject": "Delivery Status Notification (Failure)", "date": "Mon, 14 Dec 2026 10:11:00 +0800", "labels": ["INBOX"]},
                {"id": "m_571", "from": "mailer-daemon@googlemail.com", "subject": "Delivery Status Notification (Failure)", "date": "Mon, 14 Dec 2026 10:12:00 +0800", "labels": ["INBOX"]},
                {"id": "m_promo", "from": "newsletter@digest.example", "subject": "Weekly AI Digest", "date": "Mon, 14 Dec 2026 10:15:00 +0800", "labels": ["CATEGORY_PROMOTIONS"]},
            ]
        }
        bodies = {
            "m_human": {
                "from": {"name": "HR", "email": "hiring@studio.example"},
                "subject": "Re: 应聘 AI 实习",
                "body_text": "你好，简历已看，明天下午方便聊 20 分钟吗？",
            },
            "m_auto": {
                "from": {"name": "ATS", "email": "jobs@ats.example"},
                "subject": "感谢您的投递",
                "body_text": "系统自动发送，请勿回复。已收到您的简历。",
            },
            "m_nx": {
                "from": {"name": "Mail Delivery Subsystem", "email": "mailer-daemon@googlemail.com"},
                "subject": "Delivery Status Notification (Failure)",
                "body_text": "Your message wasn't delivered to hr@fake-domain.example because the domain name not found (NXDOMAIN).",
            },
            "m_nf": {
                "from": {"name": "Mail Delivery Subsystem", "email": "mailer-daemon@googlemail.com"},
                "subject": "Delivery Status Notification (Failure)",
                "body_text": "Address not found: Your message wasn't delivered to nobody@real-domain.example. 550 5.1.1 user unknown.",
            },
            "m_571": {
                "from": {"name": "Mail Delivery Subsystem", "email": "mailer-daemon@googlemail.com"},
                "subject": "Delivery Status Notification (Failure)",
                "body_text": "Message blocked for hr@k2.example. 550 5.7.1 See support.google.com/mail/?p=69585",
            },
            "m_promo": {
                "from": {"name": "Digest", "email": "newsletter@digest.example"},
                "subject": "Weekly AI Digest",
                "body_text": "Click unsubscribe anytime.",
            },
        }

        def fake_runner(cmd: list[str]) -> tuple[int, str, str]:
            if "+triage" in cmd:
                return 0, f"Using keyring backend: keyring\n{json.dumps(triage_list)}", ""
            if "+read" in cmd:
                msg_id = cmd[cmd.index("--id") + 1]
                return 0, json.dumps(bodies[msg_id]), ""
            raise AssertionError(f"unexpected cmd: {cmd}")

        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as tf:
            tf.write("| # | 公司 | 收件邮箱 |\n|---|---|---|\n| 1 | StudioCo | `hiring@studio.example` |\n| 2 | FakeCo | `hr@fake-domain.example` |\n")
            sent_log = tf.name

        try:
            report = triage_inbox.triage_inbox(
                days=3,
                sent_log_path=sent_log,
                runner=fake_runner,
            )
        finally:
            os.unlink(sent_log)

        s = report["summary"]
        self.assertEqual(s["human_reply"], 1)
        self.assertEqual(s["auto_reply"], 1)
        self.assertEqual(s["hard_bounce"], 3)
        self.assertEqual(s["other_notice"], 1)
        self.assertEqual(s["bounce_breakdown"]["NXDOMAIN"], 1)
        self.assertEqual(s["bounce_breakdown"]["Address not found"], 1)
        self.assertEqual(s["bounce_breakdown"]["5.7.1 rate-block"], 1)
        self.assertEqual(report["human_replies"][0]["matched_company"], "StudioCo")

        recipients = {b["bounce_type"]: b["bounced_recipient"] for b in report["hard_bounces"]}
        self.assertEqual(recipients["NXDOMAIN"], "hr@fake-domain.example")
        self.assertEqual(recipients["Address not found"], "nobody@real-domain.example")
        self.assertEqual(recipients["5.7.1 rate-block"], "hr@k2.example")

        md = triage_inbox.format_triage_markdown(report)
        self.assertIn("StudioCo", md)
        self.assertIn("NXDOMAIN", md)
        self.assertIn("Address not found", md)
        self.assertIn("5.7.1 rate-block", md)


class TestAsyncBounceBreaker(unittest.TestCase):
    def test_async_mailer_daemon_bounce_trips_circuit_breaker(self) -> None:
        tasks = [
            {"company": "FirstCo", "to": "a@first.example", "subject": "S1", "body": "B1"},
            {"company": "SecondCo", "to": "b@second.example", "subject": "S2", "body": "B2"},
        ]
        state = {"sent": 0}

        def fake_runner(cmd: list[str]) -> tuple[int, str, str]:
            if "+send" in cmd:
                state["sent"] += 1
                return 0, json.dumps({"id": f"sent-{state['sent']}"}), ""
            if "list" in cmd:
                if state["sent"] == 0:
                    return 0, json.dumps({"messages": []}), ""
                return 0, json.dumps({"messages": [{"id": "bounce-new-1"}]}), ""
            if "get" in cmd:
                return 0, json.dumps({"snippet": "You have reached a limit for sending mail. Your message was not sent."}), ""
            return 0, "{}", ""

        code, report = gws_dispatch.dispatch_tasks(
            tasks,
            mode="send",
            check_mx=False,
            check_sent=False,
            check_async_bounce=True,
            async_bounce_wait=0,
            min_delay=0,
            max_delay=0,
            runner=fake_runner,
            sleeper=lambda _: None,
        )
        self.assertEqual(code, 3)
        self.assertTrue(report["circuit_breaker_tripped"])
        self.assertEqual(state["sent"], 1)
        self.assertEqual(report["results"][0]["status"], "ASYNC_BOUNCE_RATE_LOCK")
        self.assertEqual(report["results"][1]["status"], "ABORTED_CIRCUIT_BREAKER")


class TestSkillDocIntegrity(unittest.TestCase):
    """Mechanical guards for the skill docs: frontmatter, link targets, size budget."""

    def test_skill_frontmatter_and_reference_links(self) -> None:
        skill_dir = Path(__file__).resolve().parent.parent
        skill_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(len(skill_md.splitlines()) <= 500, True, "SKILL.md must stay under 500 lines")
        frontmatter = skill_md.split("---", 2)[1]
        self.assertIn("name: job-hunt", frontmatter)
        self.assertRegex(frontmatter, r"version:\s*6\.1\.\d+")
        self.assertRegex(frontmatter, r'description:\s*"Use when ')

        import re

        links = re.findall(r"\]\((references/[^)]+\.md)\)", skill_md)
        self.assertTrue(links, "SKILL.md should link its references")
        for rel in set(links):
            self.assertTrue((skill_dir / rel).is_file(), f"missing reference file: {rel}")

        version = re.search(r"version:\s*([0-9.]+)", frontmatter).group(1)
        readme = (skill_dir / "README.md").read_text(encoding="utf-8")
        pack = (skill_dir.parent / "README-PACK.md").read_text(encoding="utf-8")
        self.assertIn(f"v{version}", readme)
        self.assertIn(f"v{version}", pack)


class TestCliHelpSmoke(unittest.TestCase):
    def test_all_scripts_help(self) -> None:
        for name in (
            "verify_targets_mx.py",
            "gws_dispatch.py",
            "triage_inbox.py",
            "geo_job_hunt.py",
            "apply_batch.py",
            "apply_tracker.py",
            "ensure_amap_timeout.py",
            "probe_limit.py",
        ):
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / name), "--help"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"{name} --help failed: {proc.stderr}")


if __name__ == "__main__":
    unittest.main()
