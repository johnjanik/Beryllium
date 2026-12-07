# SPDX-License-Identifier: GPL-3.0-only
"""import-bsd-patches says which security-path patches have to be read.

After an import most patches differ from the previous import in their
line numbers only. A list that calls all of those changed is not read.
The tool sorts them: new, changed (what the patch adds or removes
differs), moved (only its place or the lines around it), unchanged.
freebsd/UPDATING.md tells the maintainer to read the first two."""

import contextlib
import importlib.machinery
import importlib.util
import io
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
HAVE_GIT = shutil.which("git") is not None


def load():
    loader = importlib.machinery.SourceFileLoader(
        "import_bsd_patches", os.path.join(REPO, "freebsd", "tools", "import-bsd-patches"))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def patch(path, at, removed, added, context=" keep\n"):
    return (f"--- {path}.orig\t2026-01-01 00:00:00 UTC\n+++ {path}\n"
            f"@@ -{at},3 +{at},3 @@\n{context}-{removed}\n+{added}\n")


# Paths under sandbox/ are on the security-review list; ui/ is not.
OLD = {
    "patch-sandbox_same.cc": patch("sandbox/same.cc", 10, "a", "b"),
    "patch-sandbox_moved.cc": patch("sandbox/moved.cc", 10, "a", "b"),
    "patch-sandbox_changed.cc": patch("sandbox/changed.cc", 10, "a", "b"),
    "patch-sandbox_gone.cc": patch("sandbox/gone.cc", 10, "a", "b"),
    "patch-ui_other.cc": patch("ui/other.cc", 10, "a", "b"),
}
NEW = {
    "patch-sandbox_same.cc": OLD["patch-sandbox_same.cc"],
    # Another place, another date, another line around it: the same change.
    "patch-sandbox_moved.cc": patch("sandbox/moved.cc", 42, "a", "b", " kept\n").replace(
        "2026-01-01", "2026-02-02"),
    "patch-sandbox_changed.cc": patch("sandbox/changed.cc", 10, "a", "c"),
    "patch-sandbox_new.cc": patch("sandbox/new.cc", 10, "a", "b"),
    "patch-ui_other.cc": patch("ui/other.cc", 10, "a", "z"),
}


@unittest.skipUnless(HAVE_GIT, "needs git")
class ImportTests(unittest.TestCase):
    def setUp(self):
        self.tool = load()
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        port_dir = os.path.join(self.dir, "repo", "port")
        self.files = os.path.join(port_dir, "files")
        os.makedirs(self.files)
        for name, text in OLD.items():
            with open(os.path.join(self.files, name), "w", encoding="utf-8") as f:
                f.write(text)
        self.ports = os.path.join(self.dir, "ports")
        src = os.path.join(self.ports, "www", "chromium", "files")
        os.makedirs(src)
        for name, text in NEW.items():
            with open(os.path.join(src, name), "w", encoding="utf-8") as f:
                f.write(text)
        with open(os.path.join(self.ports, "www", "chromium", "Makefile"), "w",
                  encoding="utf-8") as f:
            f.write("PORTVERSION=\t9.8.7.6\nPORTREVISION=\t2\n")
        git = ["git", "-C", self.ports, "-c", "user.name=t", "-c", "user.email=t@example.org",
               "-c", "commit.gpgsign=false"]
        subprocess.run([*git[:3], "init", "-q"], check=True)
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-q", "-m", "ports"], check=True)
        for name, value in (
                ("FILES_DIR", self.files),
                ("REVIEW_MD", os.path.join(port_dir, "BSD-PATCH-REVIEW.md")),
                ("PROVENANCE", os.path.join(self.files, "IMPORTED-FROM"))):
            patcher = mock.patch.object(self.tool, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_import(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = self.tool.do_import(self.ports, "www/chromium")
        self.assertEqual(rc, 0)
        return out.getvalue()

    def review(self):
        with open(self.tool.REVIEW_MD, encoding="utf-8") as f:
            return {line.split("`")[1]: line.split("|")[2].strip()
                    for line in f if line.startswith("| `patch-")}

    def test_the_set_is_replaced_by_the_ports_set(self):
        self.run_import()
        names = sorted(n for n in os.listdir(self.files) if n.startswith("patch-"))
        self.assertEqual(names, sorted(NEW))
        for name, text in NEW.items():
            with open(os.path.join(self.files, name), encoding="utf-8") as f:
                self.assertEqual(f.read(), text)

    def test_each_security_path_patch_is_sorted_by_what_happened_to_it(self):
        self.run_import()
        self.assertEqual(self.review(), {
            "patch-sandbox_same.cc": "unchanged",
            "patch-sandbox_moved.cc": "moved",
            "patch-sandbox_changed.cc": "changed",
            "patch-sandbox_new.cc": "new",
        })

    def test_the_ones_to_read_are_named(self):
        out = self.run_import()
        self.assertIn("5 patches from www/chromium", out)
        self.assertIn("of those 4: 2 to read (1 new, 1 changed in what they do), "
                      "1 moved only, 1 unchanged", out)
        self.assertIn("  changed patch-sandbox_changed.cc\n", out)
        self.assertIn("  new     patch-sandbox_new.cc\n", out)
        self.assertNotIn("patch-sandbox_moved.cc", out)
        self.assertNotIn("patch-ui_other.cc", out)

    def test_the_record_names_the_ports_commit_and_version(self):
        self.run_import()
        commit = subprocess.run(["git", "-C", self.ports, "rev-parse", "HEAD"],
                                capture_output=True, text=True, check=True).stdout.strip()
        with open(self.tool.PROVENANCE, encoding="utf-8") as f:
            record = f.read()
        self.assertIn(f"ports_commit: {commit}\n", record)
        self.assertIn("port: www/chromium 9.8.7.6_2\n", record)
        self.assertIn("patches: 5 (added 1, changed 3, removed 1)\n", record)
        # A note that patches were rewritten for an earlier version is gone.
        self.assertNotIn("refreshed_", record)


class ChangesTests(unittest.TestCase):
    def test_what_a_patch_does_is_its_added_and_removed_lines(self):
        tool = load()
        with tempfile.TemporaryDirectory() as tmp:
            a, b = os.path.join(tmp, "a"), os.path.join(tmp, "b")
            with open(a, "w", encoding="utf-8") as f:
                f.write(patch("x/y.cc", 10, "old", "new"))
            with open(b, "w", encoding="utf-8") as f:
                f.write(patch("x/y.cc", 99, "old", "new", " other context\n"))
            self.assertEqual(tool.changes(a), ["+new\n", "-old\n"])
            self.assertEqual(tool.changes(a), tool.changes(b))


if __name__ == "__main__":
    unittest.main()
