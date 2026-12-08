# SPDX-License-Identifier: GPL-3.0-only
"""A child process reads fontconfig's files before it is confined.

Chromium 158 hands fontconfig's start to the thread pool. FreeBSD's port
calls it for a renderer just before the sandbox, so in a renderer under
the lockdown it then ran after cap_enter() and every file it asked for
was refused: 198 calls in 9 renderers in the first lockdown run of
0.22.7.23 (8 December 2026, test_nothing_is_refused_after_the_lockdown).
patches/security/beryllium-fonts-before-lockdown.patch keeps a child
process on the synchronous branch.

Nothing here compiles or runs the browser: that test of the suite is the
proof, on a build. This keeps the patch what it is meant to be."""

import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
NAME = "security/beryllium-fonts-before-lockdown.patch"


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as f:
        return f.read()


class Patch(unittest.TestCase):
    def setUp(self):
        self.text = read("patches", *NAME.split("/"))
        self.body = self.text[self.text.index("--- a/"):]
        self.added = [l[1:] for l in self.body.splitlines()
                      if l.startswith("+") and not l.startswith("+++")]
        self.removed = [l[1:] for l in self.body.splitlines()
                        if l.startswith("-") and not l.startswith("---")]

    def test_it_is_in_the_series_and_in_the_port(self):
        series = read("patches", "series").split()
        self.assertIn(NAME, series)
        port = os.path.join(REPO, "freebsd", "ports", "www", "beryllium", "files", "beryllium",
                            "patches", *NAME.split("/"))
        with open(port, encoding="utf-8") as f:
            self.assertEqual(f.read(), self.text, "run freebsd/tools/sync-port")

    def test_it_changes_one_file(self):
        self.assertEqual(re.findall(r"(?m)^\+\+\+ b/(\S+)", self.body), ["ui/gfx/font_util.cc"])

    def test_a_child_process_does_not_take_the_asynchronous_branch(self):
        added = "\n".join(self.added)
        self.assertIn('base::CommandLine::ForCurrentProcess()->HasSwitch("type")', added)
        self.assertRegex(added, r"if \(!child_process &&\s+"
                                r"base::FeatureList::IsEnabled\(features::kAsyncFontconfigInitialization\)\)")
        self.assertIn('#include "base/command_line.h"', self.added)
        # The one line that goes is the condition that sent every process
        # to the thread pool.
        self.assertEqual([l.strip() for l in self.removed],
                         ["if (base::FeatureList::IsEnabled(features::kAsyncFontconfigInitialization)) {"])

    def test_the_browser_keeps_its_asynchronous_start(self):
        # Both branches stand as they were: unchanged lines of the patch.
        context = [l[1:] for l in self.body.splitlines() if l.startswith(" ")]
        self.assertIn("    InitializeGlobalFontConfigAsync();", context)
        self.assertIn("  } else {", context)

    def test_only_a_bsd_is_changed(self):
        added = "\n".join(self.added)
        guarded = added[added.index("#if BUILDFLAG(IS_BSD)"):added.index("#endif")]
        self.assertIn("const bool child_process =\n      base::CommandLine", guarded)
        self.assertIn("#else\n  const bool child_process = false;", guarded)

    def test_the_header_says_what_was_and_was_not_tried(self):
        head = self.text[:self.text.index("--- a/")]
        for needle in ("S-REN-02", "test_nothing_is_refused_after_the_lockdown",
                       "Not built or run", "Refreshed against: Chromium 158.0.8127.107"):
            self.assertIn(needle, head)


if __name__ == "__main__":
    unittest.main()
