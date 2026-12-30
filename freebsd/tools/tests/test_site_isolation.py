# SPDX-License-Identifier: GPL-3.0-only
"""Run the site isolation test against synthetic DevTools replies."""

import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

SUITE = Path(__file__).resolve().parents[2] / "tests" / "browser"
sys.path.insert(0, str(SUITE))
spec = importlib.util.spec_from_file_location("test_51_sandbox", SUITE / "tests/test_51_sandbox.py")
isolation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(isolation)

BASE = "http://127.0.0.1:8123/"
SAME = BASE + "isolation-child.html"
CROSS = SAME.replace("127.0.0.1", "localhost")
CHILD = {"type": "iframe", "parentFrameId": "parent", "targetId": "child", "url": CROSS}


class SiteIsolationEvidence(unittest.TestCase):
    def check_frames(self, targets, readable=None):
        test = isolation.SiteIsolation("test_cross_site_iframe_has_its_own_target")
        test.ctx = Mock()
        test.ctx.fixtures.return_value.url.side_effect = lambda name="": BASE + name
        test.ctx.add_fixture.return_value = SAME
        test.browser = Mock()
        page = test.browser.new_page.return_value
        page.target_id = "parent"
        page.eval.return_value = [True, False] if readable is None else readable
        page.send.return_value = {"frameTree": {"frame": {"id": "parent",
                                                           "url": BASE + "blank.html"}}}
        test.browser.conn.send.return_value = {"targetInfos": targets}
        try:
            test.test_cross_site_iframe_has_its_own_target()
        finally:
            test.browser.close_page.assert_called_once_with(page)
        test.browser.conn.send.assert_called_once_with("Target.getTargets")
        self.assertIn(SAME, page.eval.call_args.args[0])
        self.assertIn(CROSS, page.eval.call_args.args[0])

    def test_distinct_cross_site_child_and_unrelated_tab(self):
        self.check_frames([CHILD, dict(CHILD, type="page", targetId="other")])

    def test_missing_unrelated_or_ambiguous_target_fails(self):
        for targets in ([], [dict(CHILD, type="page")], [dict(CHILD, url=SAME)],
                        [dict(CHILD, parentFrameId="other")], [dict(CHILD, targetId="")],
                        [dict(CHILD, targetId="parent")], [CHILD, dict(CHILD, url=SAME)]):
            with self.subTest(targets=targets), self.assertRaises(AssertionError):
                self.check_frames(targets)

    def test_targets_alone_do_not_establish_document_access(self):
        for readable in ([False, False], [True, True], []):
            with self.subTest(readable=readable), self.assertRaises(AssertionError):
                self.check_frames([CHILD], readable)


if __name__ == "__main__":
    unittest.main()
