# SPDX-License-Identifier: GPL-3.0-only
"""The unit tests give the same answer whatever Beryllium is installed.

They ran on the build machine for the first time on 8 December 2026 and
failed there 18 times, 10 of them because the suite's gates asked that
machine's pkg which Beryllium it had, got the newest, and judged logs
made up for older builds by the newest build's rules. CI's machine has
no Beryllium, so it never saw that. machine.py is the cure; this is CI
seeing it: the same test modules, with a pkg that says a build newer
than any is installed."""

import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SUITE = os.path.abspath(os.path.join(HERE, "..", "..", "tests", "browser"))
GATE_MODULES = ("test_sandbox_gate", "test_sandbox_status", "test_lockdown_hardening")


class InstalledBuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        pkg = os.path.join(self.tmp.name, "pkg")
        with open(pkg, "w") as f:
            f.write('#!/bin/sh\n[ "$1 $2 $3" = "query %v beryllium" ] && echo 99.0.0.1\n')
        os.chmod(pkg, 0o755)
        self.env = dict(os.environ, PATH=self.tmp.name + os.pathsep + os.environ["PATH"])

    def test_the_stand_in_is_what_the_suite_would_ask(self):
        r = subprocess.run(
            [sys.executable, "-c",
             "import sys; sys.path.insert(0, sys.argv[1]); from berytest import capsicum; "
             "print(capsicum.installed_version())", SUITE],
            env=self.env, capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "(99, 0, 0, 1)", r.stderr)

    def test_the_gate_tests_pass_with_a_newer_build_installed(self):
        r = subprocess.run([sys.executable, "-m", "unittest", *GATE_MODULES], cwd=HERE,
                           env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-4000:])
        self.assertRegex(r.stderr, r"Ran \d+ tests")


if __name__ == "__main__":
    unittest.main()
