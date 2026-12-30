# SPDX-License-Identifier: GPL-3.0-only
"""The sandbox tests as a gate (plan/16 BER-04).

freebsd/tests/browser/tests/test_50_sandbox.py surveys when the browser runs
with its defaults (no process confined) and must fail, not skip or pass, on
anything short of complete confinement when the run requests the lockdown
(--browser-arg=--enable-features=BerylliumCapsicumRenderer). These tests
run its methods against controlled observations: the three scenarios of
the adversarial review of 7 November 2026 (every renderer unconfined, one
confined and one not, rights unreadable for one renderer) and a few more.
"""

import argparse
import importlib.util
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SUITE = os.path.join(REPO, "freebsd", "tests", "browser")
sys.path.insert(0, SUITE)

spec = importlib.util.spec_from_file_location(
    "test_50_sandbox", os.path.join(SUITE, "tests", "test_50_sandbox.py"))
sandbox = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sandbox)

sys.path.insert(0, HERE)
import machine  # noqa: E402

# The machine's own installed Beryllium is not asked which build this is.
setUpModule, tearDownModule = machine.no_installed_build(sandbox.capsicum)

LOCKDOWN = ["--enable-features=BerylliumCapsicumRenderer"]
RIGHTS_OK = {"10": {"type": "h", "rights": ["rd", "wr", "se", "mm", "fs", "fc"], "name": ""}}


def case(method, browser_args, processes, grace=0):
    """A SandboxHonesty test case wired to fake observations."""
    t = sandbox.SandboxHonesty(method)
    t.GRACE_SECONDS = grace
    t.browser = mock.Mock()
    t.browser.conn.send.return_value = {"processInfo": processes}
    t.browser.log_lines.return_value = []
    t.browser.log_context.return_value = []
    t.ctx = mock.Mock()
    t.ctx.options = argparse.Namespace(browser_args=list(browser_args))
    return t


class modes:
    """Patches the kernel's answers: by_pid maps a pid to its capability mode,
    or to a list of answers given in turn (the last one repeats). Processes
    not listed are gone. Time is simulated so a grace period costs nothing."""

    def __init__(self, by_pid):
        self.by_pid = {pid: list(v) if isinstance(v, list) else [v] for pid, v in by_pid.items()}
        self.clock = 0.0

    def answer(self, pid):
        answers = self.by_pid.get(pid, [None])
        return answers.pop(0) if len(answers) > 1 else answers[0]

    def __enter__(self):
        c = sandbox.capsicum
        self.patches = [
            mock.patch.object(sandbox, "capability_mode", side_effect=self.answer),
            mock.patch.object(c, "capability_mode", side_effect=self.answer),
            mock.patch.object(c, "process_alive", side_effect=lambda pid: pid in self.by_pid),
            mock.patch.object(c, "_clock", side_effect=lambda: self.clock),
            mock.patch.object(c, "_sleep", side_effect=self.advance),
        ]
        for p in self.patches:
            p.start()
        return self

    def advance(self, seconds):
        self.clock += seconds

    def __exit__(self, *exc):
        for p in reversed(self.patches):
            p.stop()
        return False


RENDERERS = [{"type": "browser", "id": 1}, {"type": "renderer", "id": 2},
             {"type": "renderer", "id": 3}]


class CapabilityModeTest(unittest.TestCase):
    def run_case(self, browser_args, by_pid):
        t = case("test_capability_mode_per_process", browser_args, RENDERERS)
        with modes(by_pid):
            t.test_capability_mode_per_process()

    def test_survey_records_an_unconfined_default(self):
        self.run_case([], {1: False, 2: False, 3: False})

    def test_gate_fails_when_every_renderer_is_unconfined(self):
        with self.assertRaises(AssertionError) as e:
            self.run_case(LOCKDOWN, {1: False, 2: False, 3: False})
        self.assertIn("2: 'not in capability mode', 3: 'not in capability mode'", str(e.exception))

    def test_gate_fails_on_one_unconfined_renderer(self):
        with self.assertRaises(AssertionError) as e:
            self.run_case(LOCKDOWN, {1: False, 2: True, 3: False})
        self.assertIn("{3: 'not in capability mode'}", str(e.exception))

    def test_gate_fails_on_an_unreadable_renderer(self):
        with self.assertRaises(AssertionError):
            self.run_case(LOCKDOWN, {1: False, 2: True, 3: None})

    def test_gate_fails_without_any_answer(self):
        with self.assertRaises(AssertionError):
            self.run_case(LOCKDOWN, {})

    def test_survey_skips_without_any_answer(self):
        with self.assertRaises(unittest.SkipTest):
            self.run_case([], {})

    def test_gate_passes_when_every_renderer_is_confined(self):
        self.run_case(LOCKDOWN, {1: False, 2: True, 3: True})

    def test_gate_waits_for_a_renderer_that_is_still_starting(self):
        """The browser lists a renderer before it reaches its lockdown point."""
        t = case("test_capability_mode_per_process", LOCKDOWN, RENDERERS, grace=5.0)
        with modes({1: False, 2: True, 3: [False, False, True]}) as m:
            t.test_capability_mode_per_process()
        self.assertGreater(m.clock, 0)
        self.assertLess(m.clock, 5.0)

    def test_gate_fails_on_a_renderer_still_unconfined_after_the_grace(self):
        t = case("test_capability_mode_per_process", LOCKDOWN, RENDERERS, grace=5.0)
        with modes({1: False, 2: True, 3: False}) as m, self.assertRaises(AssertionError) as e:
            t.test_capability_mode_per_process()
        self.assertAlmostEqual(m.clock, 5.0, places=3)
        self.assertIn("3: 'not in capability mode'", str(e.exception))

    def test_gate_ignores_a_renderer_that_ended(self):
        t = case("test_capability_mode_per_process", LOCKDOWN, RENDERERS, grace=1.0)
        with modes({1: False, 2: True}):  # 3 is gone: procstat answers nothing
            t.test_capability_mode_per_process()

    def test_the_browser_alone_cannot_prove_renderer_capability_mode(self):
        for args, error in [(LOCKDOWN, AssertionError), ([], unittest.SkipTest)]:
            with self.subTest(args=args), self.assertRaisesRegex(error, "live renderer"):
                self.run_case(args, {1: False})

    def test_gate_fails_on_a_live_unreadable_renderer(self):
        t = case("test_capability_mode_per_process", LOCKDOWN, RENDERERS, grace=1.0)
        with modes({1: False, 2: True, 3: None}), self.assertRaises(AssertionError) as e:
            t.test_capability_mode_per_process()
        self.assertIn("3: 'unreadable'", str(e.exception))


class GpuStatusTest(unittest.TestCase):
    def run_case(self, args, status, actual):
        t = case("test_gpu_sandbox_claim_matches_kernel", args, [])
        t.browser.conn.send.side_effect = [
            {"gpu": {"auxAttributes": status}},
            {"processInfo": [{"type": "GPU", "id": 9}]},
        ]
        with modes({9: actual}):
            t.test_gpu_sandbox_claim_matches_kernel()

    def test_explicit_false_and_true_must_agree_with_the_kernel(self):
        for value in [False, True]:
            self.run_case(LOCKDOWN, {"sandboxed": value}, value)
            with self.assertRaisesRegex(AssertionError, "does not match"):
                self.run_case(LOCKDOWN, {"sandboxed": value}, not value)

    def test_missing_or_non_boolean_observations_cannot_confirm_gpu_status(self):
        for args, error in [(LOCKDOWN, AssertionError), ([], unittest.SkipTest)]:
            for status in [{}, {"sandboxed": 0}, {"sandboxed": "false"}]:
                with self.subTest(args=args, status=status), self.assertRaisesRegex(error, "boolean"):
                    self.run_case(args, status, False)
            with self.subTest(args=args), self.assertRaisesRegex(error, "procstat"):
                self.run_case(args, {"sandboxed": False}, None)


class PolicyTest(unittest.TestCase):
    def run_case(self, browser_args, by_pid, rights_by_pid, problems=(), exited=()):
        t = case("test_confined_renderer_descriptors_follow_the_policy", browser_args, RENDERERS)
        with modes(by_pid), \
                mock.patch.object(sandbox.capsicum, "process_alive",
                                  side_effect=lambda pid: pid in by_pid and pid not in exited), \
                mock.patch.object(sandbox.capsicum, "descriptors", return_value=[]), \
                mock.patch.object(sandbox.capsicum, "socket_peers", return_value={}), \
                mock.patch.object(sandbox.capsicum, "threads", return_value=[]), \
                mock.patch.object(sandbox.capsicum, "rights",
                                  side_effect=lambda pid: rights_by_pid.get(pid, {})), \
                mock.patch.object(sandbox.capsicum, "policy_problems", return_value=list(problems)):
            t.test_confined_renderer_descriptors_follow_the_policy()
        return t.ctx.note.call_args[0][1]

    def test_survey_skips_when_nothing_is_confined(self):
        with self.assertRaises(unittest.SkipTest):
            self.run_case([], {2: False, 3: False}, {})

    def test_gate_fails_when_nothing_is_confined(self):
        with self.assertRaises(AssertionError):
            self.run_case(LOCKDOWN, {2: False, 3: False}, {})

    def test_survey_inspects_the_confined_renderer_only(self):
        self.run_case([], {2: True, 3: False}, {2: RIGHTS_OK})

    def test_gate_fails_on_a_mixed_set(self):
        with self.assertRaises(AssertionError) as e:
            self.run_case(LOCKDOWN, {2: True, 3: False}, {2: RIGHTS_OK, 3: RIGHTS_OK})
        self.assertIn("{3: 'not in capability mode'}", str(e.exception))

    def test_survey_tolerates_one_unreadable_renderer(self):
        self.run_case([], {2: True, 3: True}, {2: RIGHTS_OK})

    def test_gate_fails_on_one_unreadable_renderer(self):
        with self.assertRaises(AssertionError) as e:
            self.run_case(LOCKDOWN, {2: True, 3: True}, {2: RIGHTS_OK})
        self.assertIn("unreadable for renderers [3]", str(e.exception))

    def test_gate_ignores_a_confined_renderer_that_ended_before_it_was_read(self):
        """modes() answers True for 3 but it is gone when its descriptors are read."""
        note = self.run_case(LOCKDOWN, {2: True, 3: True}, {2: RIGHTS_OK}, exited=[3])
        self.assertIn("ended before they were read: [3]", note)

    def test_gate_fails_when_no_renderer_is_readable(self):
        with self.assertRaises(AssertionError):
            self.run_case(LOCKDOWN, {2: True, 3: True}, {})

    def test_gate_fails_when_every_renderer_ended_before_mode_was_read(self):
        with self.assertRaisesRegex(AssertionError, "no confined renderer"):
            self.run_case(LOCKDOWN, {}, {})

    def test_no_descriptor_evidence_when_all_confined_renderers_exit(self):
        for args, error in [(LOCKDOWN, AssertionError), ([], unittest.SkipTest)]:
            with self.subTest(args=args), self.assertRaisesRegex(error, "no confined renderer"):
                self.run_case(args, {2: True, 3: True}, {}, exited=[2, 3])

    def test_survey_skips_when_no_renderer_is_readable(self):
        with self.assertRaises(unittest.SkipTest):
            self.run_case([], {2: True, 3: True}, {})

    def test_policy_problems_fail_either_way(self):
        for args in ([], LOCKDOWN):
            with self.assertRaises(AssertionError) as e:
                self.run_case(args, {2: True, 3: True}, {2: RIGHTS_OK, 3: RIGHTS_OK},
                              problems=["fd 7: socket has cd"])
            self.assertIn("fd 7", str(e.exception))

    def test_gate_passes_when_every_renderer_is_confined_and_clean(self):
        self.run_case(LOCKDOWN, {2: True, 3: True}, {2: RIGHTS_OK, 3: RIGHTS_OK})

    def test_unlimited_sockets_say_where_they_lead(self):
        t = case("test_confined_renderer_descriptors_follow_the_policy", LOCKDOWN, RENDERERS)
        rights = {"13": {"type": "s", "rights": sorted(sandbox.capsicum.UNLIMITED_MARKERS | {"rd"}),
                         "name": ""}}
        socks = {2: {"13": {"domain": "local", "type": "stream", "pcb": "a13", "peer": "b88",
                            "conn": "<->"}},
                 1: {"88": {"domain": "local", "type": "stream", "pcb": "b88", "peer": "a13",
                            "conn": "<->"}}}
        with modes({1: False, 2: True, 3: True}), \
                mock.patch.object(sandbox.capsicum, "descriptors", return_value=[]), \
                mock.patch.object(sandbox.capsicum, "socket_peers",
                                  side_effect=lambda pid: socks.get(pid, {})), \
                mock.patch.object(sandbox.capsicum, "threads", return_value=[
                    {"tid": "1", "name": "ThreadPoolForeg", "state": "sleep", "wchan": "sbwait"}]), \
                mock.patch.object(sandbox.capsicum, "rights",
                                  side_effect=lambda pid: rights if pid == 2 else RIGHTS_OK), \
                self.assertRaises(AssertionError):
            t.test_confined_renderer_descriptors_follow_the_policy()
        noted = t.ctx.note.call_args[0][1]
        self.assertIn("fd 13: socket with every right: unix stream, other end: browser pid 1 fd 88",
                      noted)
        self.assertIn("threads waiting on a socket: ThreadPoolForeg", noted)
        self.assertIn("fd 13 (s): rights not limited", noted)


def log_of(lines):
    """browser.log_lines as the real one answers: the last 200 unless the
    caller asks for all."""
    def log_lines(needle, limit=200):
        found = [l for l in lines if needle in l]
        return found if limit is None else found[-limit:]
    return log_lines


class LogTest(unittest.TestCase):
    def run_case(self, browser_args, lines):
        t = case("test_lockdown_log", browser_args, RENDERERS)
        t.browser.log_lines.side_effect = log_of(list(lines))
        t.test_lockdown_log()
        return t.ctx.note.call_args[0][1]

    LOCKED = "[1:1:1107/000000.000000:WARNING:sandbox_freebsd.cc(400)] beryllium-sandbox: renderer pid=2 capability_mode=1 closed_directories=0 limited=12 threads=1"
    THREADED = "[1:1:1107/000000.000000:WARNING:sandbox_freebsd.cc(400)] beryllium-sandbox: renderer pid=3 capability_mode=1 closed_directories=0 limited=12 threads=2"
    CUT = "[1:5:1109/000000.000000:VERBOSE1:capsicum_rights.cc(360)] beryllium-sandbox: cut shared memory (fd 71) bound for confined renderer pid 2"
    REFUSED_SEND = "[1:5:1109/000000.000000:ERROR:capsicum_rights.cc(372)] beryllium-sandbox: device (fd 81) bound for confined renderer pid 2, which it may not hold: every right removed before sending"
    RECEIVED = "[2:5:1107/000000.000000:ERROR:capsicum_rights.cc(330)] beryllium-sandbox: received device (fd 40), which a confined process may not hold: every right removed"

    def test_gate_needs_lockdown_reports(self):
        with self.assertRaises(AssertionError):
            self.run_case(LOCKDOWN, [])
        self.run_case(LOCKDOWN, [self.LOCKED, self.CUT])

    def test_gate_needs_the_browser_to_have_cut_something_on_a_build_that_reports_threads(self):
        with self.assertRaises(AssertionError) as e:
            self.run_case(LOCKDOWN, [self.LOCKED])
        self.assertIn("cut no descriptor before sending", str(e.exception))
        old_build = self.LOCKED.replace(" threads=1", "")
        self.run_case(LOCKDOWN, [old_build])  # 0.20.3.12 and before: nothing to check

    def test_gate_fails_when_the_browser_refused_a_descriptor_outright(self):
        with self.assertRaises(AssertionError) as e:
            self.run_case(LOCKDOWN, [self.LOCKED, self.CUT, self.REFUSED_SEND])
        self.assertIn("the policy has no kind for", str(e.exception))

    def test_gate_fails_on_a_received_descriptor_outside_the_policy(self):
        with self.assertRaises(AssertionError) as e:
            self.run_case(LOCKDOWN, [self.LOCKED, self.CUT, self.RECEIVED])
        self.assertIn("received descriptors outside the policy", str(e.exception))

    def test_gate_rejects_failed_rights_reduction_and_removal(self):
        for outcome in ["could not be limited", "could not be stripped"]:
            failure = "beryllium-sandbox: socket (fd 9) bound for confined renderer pid 2 " + outcome
            with self.subTest(outcome=outcome), self.assertRaisesRegex(AssertionError, outcome):
                self.run_case(LOCKDOWN, [failure, self.LOCKED, self.CUT])
            self.assertIn(failure, self.run_case([], [failure]))

    def test_gate_reads_the_whole_log_not_its_end(self):
        """From 0.20.3.13 the browser logs every descriptor it cuts, some
        180 lines a session, and the gate read the last 200 lines: three or
        four of eight lockdown reports, and nothing that came before them
        (found on 12 November 2026, in the reports of 0.20.3.18). A problem
        early in a long log must fail the gate."""
        long_tail = [self.CUT] * 300
        for early, message in [(self.RECEIVED, "received descriptors outside the policy"),
                               (self.REFUSED_SEND, "the policy has no kind for"),
                               (self.THREADED, "other threads at its lockdown point")]:
            with self.assertRaises(AssertionError, msg=early) as e:
                self.run_case(LOCKDOWN, [early] + long_tail + [self.LOCKED])
            self.assertIn(message, str(e.exception))
        reports = [self.LOCKED.replace("pid=2", f"pid={n}") for n in range(2, 10)]
        noted = self.run_case(LOCKDOWN, reports[:5] + long_tail + reports[5:])
        self.assertIn("308 lines of the lockdown's log read, all of it: 8 lockdown reports",
                      noted)
        self.assertIn("threads at the lockdown point: [1, 1, 1, 1, 1, 1, 1, 1]", noted)

    def test_the_browsers_log_can_be_read_whole(self):
        sys.path.insert(0, SUITE)
        from berytest import browser as browser_module
        import tempfile
        b = browser_module.Browser.__new__(browser_module.Browser)
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as f:
            f.write("".join(f"beryllium-sandbox: line {n}\nother {n}\n" for n in range(450)))
        b.log_path = f.name
        try:
            self.assertEqual(len(b.log_lines("beryllium-sandbox")), 200)
            self.assertEqual(b.log_lines("beryllium-sandbox")[-1], "beryllium-sandbox: line 449")
            whole = b.log_lines("beryllium-sandbox", limit=None)
            self.assertEqual(len(whole), 450)
            self.assertEqual(whole[0], "beryllium-sandbox: line 0")
            self.assertEqual(b.log_lines("nothing like it", limit=None), [])
        finally:
            os.unlink(f.name)

    def test_survey_only_records(self):
        self.run_case([], [])
        self.run_case([], [self.RECEIVED])

    def test_socket_pairs_made_are_recorded_by_site_and_thread(self):
        made = ("[2:7:1108/120000.000000:WARNING:capsicum_rights.cc(340)] beryllium-sandbox: "
                "socket pair made at mojo::PlatformChannel on thread 'Compositor' "
                "(fd 19, fd 22): limited")
        # the stack of the first pair at a place is not a second pair
        frames = ("[2:7:1108/120000.000001:WARNING:capsicum_rights.cc(344)] beryllium-sandbox: "
                  "the first socket pair made at mojo::PlatformChannel on thread 'Compositor' "
                  "came from frames: beryllium+0xa4b9434 beryllium+0x3881532")
        t = case("test_lockdown_log", LOCKDOWN, RENDERERS)
        t.browser.log_lines.side_effect = log_of([self.LOCKED, made, frames, self.CUT])
        t.test_lockdown_log()
        noted = t.ctx.note.call_args[0][1]
        self.assertIn("1 socket pairs made by confined processes: "
                      "{'mojo::PlatformChannel on Compositor': 1}", noted)
        self.assertIn("threads at the lockdown point: [1]", noted)
        self.assertIn("cut before sending, per renderer: {2: 1}", noted)

    def test_gate_fails_when_a_renderer_locked_down_with_other_threads(self):
        with self.assertRaises(AssertionError) as e:
            self.run_case(LOCKDOWN, [self.LOCKED, self.THREADED, self.CUT])
        self.assertIn("other threads at its lockdown point", str(e.exception))
        self.run_case([], [self.LOCKED, self.THREADED])  # a survey only records it


if __name__ == "__main__":
    unittest.main()


class LogContext(unittest.TestCase):
    """browser.context_lines: a log line and the unprefixed lines of the
    same message after it (a stack trace), stopping at the next record."""

    def test_trace_block_ends_at_the_next_record(self):
        from berytest import browser
        lines = [
            "[1:2:1110/065457.967895:WARNING:capsicum_rights.cc(426)] beryllium-sandbox: socket pair made at mojo::PlatformChannel on thread 'Compositor' (fd 17, fd 18): limited",
            "[1:2:1110/065457.967933:WARNING:capsicum_rights.cc(430)] beryllium-sandbox: the first socket pair made at mojo::PlatformChannel on thread 'Compositor' came from:",
            "#0 0x000000000001 base::debug::CollectStackTrace()",
            "#1 0x000000000002 mojo::PlatformChannel::PlatformChannel()",
            "#2 0x000000000003 viz::Something()",
            "[1:3:1110/065458.000000:INFO:other.cc(1)] unrelated",
            "#0 not part of a trace",
        ]
        blocks = browser.context_lines(lines, "came from:", after=16)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].count("\n"), 3)
        self.assertIn("mojo::PlatformChannel::PlatformChannel()", blocks[0])
        self.assertNotIn("unrelated", blocks[0])

    def test_after_limits_the_block(self):
        from berytest import browser
        lines = ["[x] beryllium-sandbox: came from:"] + [f"#{i} frame" for i in range(30)]
        blocks = browser.context_lines(lines, "came from:", after=5)
        self.assertEqual(blocks[0].count("\n"), 5)

    def test_no_match_no_block(self):
        from berytest import browser
        self.assertEqual(browser.context_lines(["[x] nothing here"], "came from:"), [])
