# SPDX-License-Identifier: GPL-3.0-only
"""patch-workbench replays the build's patch stages on single files.

freebsd/UPDATING.md uses it for two things after a Helium update: to say
whether every Beryllium patch still applies (--series), and to give the
file a patch has to be rewritten against. Both are wrong if the tool's
order differs from the port's, so the order is what these tests fix:
the Chromium file, the BSD patch, Helium's own files copied whole,
Helium's series, Beryllium's series."""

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


def load():
    loader = importlib.machinery.SourceFileLoader(
        "patch_workbench", os.path.join(REPO, "freebsd", "tools", "patch-workbench"))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def gnu_patch():
    for name in ("gpatch", "patch"):
        path = shutil.which(name)
        if path and "GNU patch" in subprocess.run(
                [path, "--version"], capture_output=True, text=True).stdout:
            return path
    return None


HAVE_GNU_PATCH = gnu_patch() is not None
HAVE_HELIUM = os.path.isdir(os.path.join(REPO, "helium", "chromium"))


def lines(*items):
    return "".join(i + "\n" for i in items)


BASE = lines("one", "two", "three", "four", "five", "six", "seven", "eight")

# Stage 2, in the form of FreeBSD's files/patch-*: -p0, no a/ b/.
BSD_PATCH = lines("--- a.cc.orig", "+++ a.cc", "@@ -1,3 +1,3 @@",
                  " one", "-two", "+two bsd", " three")

HELIUM_PATCH = lines("--- a/a.cc", "+++ b/a.cc", "@@ -6,3 +6,3 @@",
                     " six", "-seven", "+seven helium", " eight")

OWN = lines("helium line 1", "helium line 2", "helium line 3")

BERYLLIUM_PATCH = lines(
    "Beryllium: a test patch",
    "",
    "--- a/a.cc", "+++ b/a.cc", "@@ -3,3 +3,3 @@",
    " three", "-four", "+four beryllium", " five",
    "--- a/own/file.cc", "+++ b/own/file.cc", "@@ -1,3 +1,3 @@",
    " helium line 1", "-helium line 2", "+beryllium line 2", " helium line 3",
    "--- /dev/null", "+++ b/new.cc", "@@ -0,0 +1 @@", "+made by beryllium")


class Repo:
    """A repository of the shape the tool reads, in a temporary directory."""

    def __init__(self, test, beryllium=BERYLLIUM_PATCH, upstream=None, more=()):
        self.wb = load()
        self.dir = tempfile.mkdtemp()
        test.addCleanup(shutil.rmtree, self.dir)
        self.upstream = {"a.cc": BASE} if upstream is None else upstream
        self.write("helium/chromium_version.txt", "1.2.3.4\n")
        self.write("helium/patches/series", "h/one.patch\n")
        self.write("helium/patches/h/one.patch", HELIUM_PATCH)
        self.write("helium/chromium/own/file.cc", OWN)
        self.write("patches/series", "".join(n + "\n" for n in ("b/one.patch", *more)))
        self.write("patches/b/one.patch", beryllium)
        self.write("freebsd/ports/www/beryllium/files/patch-a.cc", BSD_PATCH)
        for name, value in (
                ("REPO", self.dir),
                ("BSD_FILES", self.path("freebsd/ports/www/beryllium/files")),
                ("HELIUM_SOURCES", self.path("helium/chromium")),
                ("REFRESH_DIR", self.path("patches/helium-refresh")),
                ("fetch", lambda path, version, cache: (
                    self.upstream[path].encode() if path in self.upstream else None))):
            patcher = mock.patch.object(self.wb, name, value)
            patcher.start()
            test.addCleanup(patcher.stop)

    def path(self, rel):
        return os.path.join(self.dir, rel)

    def write(self, rel, text):
        os.makedirs(os.path.dirname(self.path(rel)), exist_ok=True)
        with open(self.path(rel), "w", encoding="utf-8") as f:
            f.write(text)

    def run(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = self.wb.main(["--out", self.path("out"), *args])
        return rc, out.getvalue()

    def tree(self, rel):
        with open(self.path(os.path.join("out", "tree", rel)), encoding="utf-8") as f:
            return f.read()


@unittest.skipUnless(HAVE_GNU_PATCH, "needs GNU patch")
class StageOrderTests(unittest.TestCase):
    def test_every_layer_lands_on_the_file(self):
        repo = Repo(self)
        rc, out = repo.run("a.cc")
        self.assertEqual(rc, 0, out)
        self.assertEqual(repo.tree("a.cc"), lines(
            "one", "two bsd", "three", "four beryllium", "five", "six",
            "seven helium", "eight"))
        self.assertIn("3 patch sections applied (3 clean", out)

    def test_the_layers_are_applied_in_the_ports_order(self):
        repo = Repo(self)
        _, out = repo.run("a.cc")
        order = [out.index("stage 2: patch-a.cc"), out.index("Helium: h/one.patch"),
                 out.index("Beryllium: b/one.patch")]
        self.assertEqual(order, sorted(order))

    def test_a_refreshed_copy_takes_the_place_of_heliums_patch(self):
        repo = Repo(self)
        repo.write("patches/helium-refresh/h/one.patch",
                   HELIUM_PATCH.replace("seven helium", "seven refreshed"))
        rc, _ = repo.run("a.cc")
        self.assertEqual(rc, 0)
        self.assertIn("seven refreshed\n", repo.tree("a.cc"))

    def test_a_file_only_a_patch_makes(self):
        repo = Repo(self)
        rc, out = repo.run("new.cc")
        self.assertEqual(rc, 0, out)
        self.assertIn("new.cc: not in Chromium 1.2.3.4; expecting a patch to create it", out)
        self.assertEqual(repo.tree("new.cc"), "made by beryllium\n")

    def test_a_patch_that_moved_is_said_to_have_an_offset(self):
        repo = Repo(self, upstream={"a.cc": lines("zero", "zero") + BASE})
        repo.write("freebsd/ports/www/beryllium/files/patch-a.cc", "")
        os.unlink(repo.path("freebsd/ports/www/beryllium/files/patch-a.cc"))
        rc, out = repo.run("a.cc")
        self.assertEqual(rc, 0, out)
        self.assertIn("Helium: h/one.patch (a.cc) [offset]", out)
        self.assertIn("2 patch sections applied (0 clean, 2 with an offset", out)


@unittest.skipUnless(HAVE_GNU_PATCH, "needs GNU patch")
class HeliumOwnFilesTests(unittest.TestCase):
    """Since Helium 0.22.7 its own files are not made by its patches."""

    def test_the_file_is_copied_from_the_submodule_and_then_patched(self):
        repo = Repo(self)
        rc, out = repo.run("own/file.cc")
        self.assertEqual(rc, 0, out)
        self.assertIn("own/file.cc: one of Helium's own files (helium/chromium/)", out)
        self.assertEqual(repo.tree("own/file.cc"),
                         lines("helium line 1", "beryllium line 2", "helium line 3"))

    def test_the_copy_comes_before_heliums_patches(self):
        # A Helium patch may change one of Helium's own files.
        repo = Repo(self)
        repo.write("helium/patches/series", "h/one.patch\nh/two.patch\n")
        repo.write("helium/patches/h/two.patch", lines(
            "--- a/own/file.cc", "+++ b/own/file.cc", "@@ -1,3 +1,3 @@",
            " helium line 1", " helium line 2", "-helium line 3", "+helium line 3b"))
        rc, out = repo.run("own/file.cc")
        self.assertEqual(rc, 0, out)
        self.assertEqual(repo.tree("own/file.cc"),
                         lines("helium line 1", "beryllium line 2", "helium line 3b"))

    def test_a_file_chromium_also_has_with_other_content_stops_as_the_build_would(self):
        repo = Repo(self, upstream={"a.cc": BASE, "own/file.cc": "chromium's\n"})
        rc, out = repo.run("own/file.cc")
        self.assertEqual(rc, 1)
        self.assertIn("FAILED Helium's own file: own/file.cc", out)
        self.assertIn("already in the tree with other content", out)

    def test_the_same_content_in_chromium_is_no_conflict(self):
        repo = Repo(self, upstream={"a.cc": BASE, "own/file.cc": OWN})
        rc, out = repo.run("own/file.cc")
        self.assertEqual(rc, 0, out)


@unittest.skipUnless(HAVE_GNU_PATCH, "needs GNU patch")
class SeriesTests(unittest.TestCase):
    def test_series_takes_every_file_berylliums_patches_touch(self):
        repo = Repo(self)
        self.assertEqual(repo.wb.series_paths(repo.path("patches")),
                         ["a.cc", "own/file.cc", "new.cc"])
        rc, out = repo.run("--series")
        self.assertEqual(rc, 0, out)
        self.assertIn("patch-workbench: 3 files, 5 patch sections applied", out)
        self.assertIn("0 failed", out)

    def test_no_path_and_no_series_is_an_error(self):
        repo = Repo(self)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            repo.run()

    def test_a_patch_that_fails_is_named_and_the_other_files_go_on(self):
        stale = BERYLLIUM_PATCH.replace("-four\n", "-vier\n")
        repo = Repo(self, beryllium=stale)
        rc, out = repo.run("--series")
        self.assertEqual(rc, 1)
        self.assertIn("FAILED Beryllium: b/one.patch (a.cc)", out)
        self.assertIn("Beryllium: b/one.patch (a.cc) does not apply:", out)
        self.assertIn("1 failed", out)
        # The other two files of the same patch were still done.
        self.assertEqual(repo.tree("new.cc"), "made by beryllium\n")
        self.assertIn("beryllium line 2\n", repo.tree("own/file.cc"))
        self.assertNotIn("tree ready", out)

    def test_later_patches_on_a_failed_file_are_listed_as_not_tried(self):
        stale = BERYLLIUM_PATCH.replace("-four\n", "-vier\n")
        repo = Repo(self, beryllium=stale, more=("b/two.patch",))
        repo.write("patches/b/two.patch", lines(
            "--- a/a.cc", "+++ b/a.cc", "@@ -1,2 +1,2 @@", "-one", "+uno", " two bsd"))
        rc, out = repo.run("--series")
        self.assertEqual(rc, 1)
        self.assertIn("not tried, on a file an earlier patch failed on: 1", out)
        self.assertIn("  Beryllium: b/two.patch (a.cc)", out)
        self.assertNotIn("uno", repo.tree("a.cc"))


@unittest.skipUnless(HAVE_GNU_PATCH, "needs GNU patch")
class WholeSetTests(unittest.TestCase):
    def test_bsd_set_takes_the_file_of_every_imported_patch(self):
        repo = Repo(self)
        repo.write("freebsd/ports/www/beryllium/files/patch-dir_b__c.h",
                   lines("--- dir/b_c.h.orig", "+++ dir/b_c.h", "@@ -0,0 +1 @@", "+x"))
        repo.write("freebsd/ports/www/beryllium/files/IMPORTED-FROM", "port: x\n")
        self.assertEqual(repo.wb.bsd_set_paths(), ["a.cc", "dir/b_c.h"])
        rc, out = repo.run("--bsd-set")
        self.assertEqual(rc, 0, out)
        self.assertEqual(repo.tree("dir/b_c.h"), "x\n")

    def test_a_bsd_patch_not_named_after_its_file_is_refused(self):
        repo = Repo(self)
        repo.write("freebsd/ports/www/beryllium/files/patch-other", BSD_PATCH)
        with self.assertRaises(SystemExit) as stop:
            repo.wb.bsd_set_paths()
        self.assertIn("named after its one file", str(stop.exception))

    def test_a_whole_set_prints_only_what_needs_a_reader(self):
        repo = Repo(self)
        _, out = repo.run("--series")
        self.assertNotIn("fetched", out)
        self.assertNotIn("stage 2:", out)
        self.assertIn("patch-workbench: 3 files", out)

    def test_the_tree_is_made_anew_on_every_run(self):
        repo = Repo(self)
        repo.run("new.cc")
        # A second run would otherwise meet the file the first one made,
        # and the patch that makes it would fail.
        rc, out = repo.run("new.cc")
        self.assertEqual(rc, 0, out)

    def test_a_tree_the_tool_did_not_make_is_not_removed(self):
        repo = Repo(self)
        repo.write("out/tree/mine.txt", "keep\n")
        with self.assertRaises(SystemExit) as stop:
            repo.run("a.cc")
        self.assertIn("was not made by this tool", str(stop.exception))
        self.assertTrue(os.path.exists(repo.path("out/tree/mine.txt")))


STALE = BERYLLIUM_PATCH.replace("-four\n", "-vier\n")


@unittest.skipUnless(HAVE_GNU_PATCH, "needs GNU patch")
class RefreshBerylliumPatchTests(unittest.TestCase):
    """Rewriting a patch whose context an update changed."""

    def fix(self, repo):
        path = repo.path("out/new/a.cc")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace("four\n", "four beryllium\n"))
        os.unlink(path + ".rej")

    def test_tree_is_the_file_as_the_patch_meets_it_and_new_has_what_still_applies(self):
        repo = Repo(self, beryllium=STALE)
        rc, out = repo.run("--refresh", "b/one.patch")
        self.assertEqual(rc, 0, out)
        self.assertEqual(repo.tree("a.cc"), lines(
            "one", "two bsd", "three", "four", "five", "six", "seven helium", "eight"))
        self.assertEqual(repo.tree("own/file.cc"), OWN)
        self.assertFalse(os.path.exists(repo.path("out/tree/new.cc")))
        with open(repo.path("out/new/own/file.cc"), encoding="utf-8") as f:
            self.assertIn("beryllium line 2\n", f.read())
        self.assertTrue(os.path.exists(repo.path("out/new/a.cc.rej")))
        self.assertIn("1 file(s) have parts that no longer apply", out)
        self.assertIn("--write b/one.patch", out)

    def test_write_waits_until_the_rejects_are_dealt_with(self):
        repo = Repo(self, beryllium=STALE)
        repo.run("--refresh", "b/one.patch")
        rc, out = repo.run("--write", "b/one.patch")
        self.assertEqual(rc, 1)
        self.assertIn("a.cc.rej", out)
        with open(repo.path("patches/b/one.patch"), encoding="utf-8") as f:
            self.assertEqual(f.read(), STALE)

    def test_the_rewritten_patch_keeps_its_header_and_applies(self):
        repo = Repo(self, beryllium=STALE)
        repo.run("--refresh", "b/one.patch")
        self.fix(repo)
        rc, out = repo.run("--write", "b/one.patch")
        self.assertEqual(rc, 0, out)
        with open(repo.path("patches/b/one.patch"), encoding="utf-8") as f:
            text = f.read()
        self.assertTrue(text.startswith("Beryllium: a test patch\n\n--- a/a.cc\n+++ b/a.cc\n"))
        self.assertIn("--- /dev/null\n+++ b/new.cc\n", text)
        self.assertEqual([p for p, _ in repo.wb.split_git_patch(text)],
                         ["a.cc", "own/file.cc", "new.cc"])
        rc, out = repo.run("--series")
        self.assertEqual(rc, 0, out)
        self.assertIn("four beryllium\n", repo.tree("a.cc"))

    def test_the_series_stops_before_the_patch_being_rewritten(self):
        two = lines("--- a/a.cc", "+++ b/a.cc", "@@ -1,2 +1,2 @@", "-one", "+uno", " two bsd")
        repo = Repo(self, more=("b/two.patch",))
        repo.write("patches/b/two.patch", two)
        repo.run("--refresh", "b/one.patch")
        self.assertNotIn("uno", repo.tree("a.cc"))
        self.assertNotIn("four beryllium", repo.tree("a.cc"))
        shutil.rmtree(repo.path("out/new"))
        repo.run("--refresh", "b/two.patch")
        self.assertIn("four beryllium\n", repo.tree("a.cc"))
        self.assertNotIn("uno", repo.tree("a.cc"))

    def test_new_is_never_overwritten(self):
        repo = Repo(self, beryllium=STALE)
        repo.run("--refresh", "b/one.patch")
        with self.assertRaises(SystemExit) as stop:
            repo.run("--refresh", "b/one.patch")
        self.assertIn("may hold your edits", str(stop.exception))

    def test_an_earlier_patch_that_fails_has_to_be_done_first(self):
        repo = Repo(self, beryllium=STALE, more=("b/two.patch",))
        repo.write("patches/b/two.patch", lines(
            "--- a/a.cc", "+++ b/a.cc", "@@ -1,2 +1,2 @@", "-one", "+uno", " two bsd"))
        rc, out = repo.run("--refresh", "b/two.patch")
        self.assertEqual(rc, 1)
        self.assertIn("Refresh that one first", out)
        self.assertFalse(os.path.exists(repo.path("out/new")))

    def test_a_file_can_be_added_to_the_patch(self):
        two = lines("--- a/a.cc", "+++ b/a.cc", "@@ -1,2 +1,2 @@", "-one", "+uno", " two bsd")
        repo = Repo(self, more=("b/two.patch",))
        repo.write("patches/b/two.patch", two)
        rc, out = repo.run("--refresh", "b/two.patch", "own/file.cc")
        self.assertEqual(rc, 0, out)
        # In tree as the patch before it left it, so the difference is an
        # edit and not a whole new file.
        self.assertIn("beryllium line 2\n", repo.tree("own/file.cc"))
        with open(repo.path("out/new/own/file.cc"), "a", encoding="utf-8") as f:
            f.write("added by two\n")
        rc, out = repo.run("--write", "b/two.patch")
        self.assertEqual(rc, 0, out)
        with open(repo.path("patches/b/two.patch"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("--- a/own/file.cc\n+++ b/own/file.cc\n", text)
        self.assertIn("+added by two\n", text)
        self.assertNotIn("Made by this patch", out)
        self.assertEqual(repo.run("--series")[0], 0)

    def test_a_file_that_was_not_in_tree_is_pointed_out(self):
        repo = Repo(self)
        repo.run("--refresh", "b/one.patch")
        repo.write("out/new/extra.cc", "x\n")
        rc, out = repo.run("--write", "b/one.patch")
        self.assertEqual(rc, 0, out)
        self.assertIn("Made by this patch, as whole new files: new.cc, extra.cc", out)

    def test_an_editors_backup_file_is_not_written_into_the_patch(self):
        repo = Repo(self)
        repo.run("--refresh", "b/one.patch")
        repo.write("out/new/a.cc~", "backup\n")
        rc, out = repo.run("--write", "b/one.patch")
        self.assertEqual(rc, 1)
        self.assertIn("a.cc~", out)

    def test_nothing_to_write_is_an_error(self):
        repo = Repo(self)
        repo.run("--refresh", "b/one.patch")
        shutil.rmtree(repo.path("out/new"))
        shutil.copytree(repo.path("out/tree"), repo.path("out/new"))
        with self.assertRaises(SystemExit) as stop:
            repo.run("--write", "b/one.patch")
        self.assertIn("nothing to write", str(stop.exception))

    def test_a_name_that_is_no_patch_is_refused(self):
        repo = Repo(self)
        with self.assertRaises(SystemExit) as stop:
            repo.run("--refresh", "b/none.patch")
        self.assertIn("neither in patches/series", str(stop.exception))


@unittest.skipUnless(HAVE_GNU_PATCH, "needs GNU patch")
class RefreshBsdPatchTests(unittest.TestCase):
    """A FreeBSD patch made for an earlier point release of Chromium."""

    def stale(self):
        repo = Repo(self)
        repo.write("freebsd/ports/www/beryllium/files/patch-a.cc",
                   BSD_PATCH.replace("-two\n", "-zwei\n"))
        repo.write("freebsd/ports/www/beryllium/files/IMPORTED-FROM",
                   "ports_commit: abc\nport: www/chromium 1.2.3.0\n")
        return repo

    def test_it_is_rewritten_in_freebsds_form_and_recorded(self):
        repo = self.stale()
        self.assertEqual(repo.run("a.cc")[0], 1)
        rc, out = repo.run("--refresh", "patch-a.cc")
        self.assertEqual(rc, 0, out)
        self.assertEqual(repo.tree("a.cc"), BASE)  # as Chromium has it
        path = repo.path("out/new/a.cc")
        with open(path, "w", encoding="utf-8") as f:
            f.write(BASE.replace("two\n", "two bsd\n"))
        os.unlink(path + ".rej")
        rc, out = repo.run("--write", "patch-a.cc")
        self.assertEqual(rc, 0, out)
        with open(repo.path("freebsd/ports/www/beryllium/files/patch-a.cc"),
                  encoding="utf-8") as f:
            text = f.read().splitlines()
        self.assertRegex(text[0], r"^--- a\.cc\.orig\t\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC$")
        self.assertEqual(text[1], "+++ a.cc")
        self.assertIn("+two bsd", text)
        with open(repo.path("freebsd/ports/www/beryllium/files/IMPORTED-FROM"),
                  encoding="utf-8") as f:
            record = f.read()
        self.assertIn("ports_commit: abc\n", record)
        self.assertIn("refreshed_for: chromium 1.2.3.4 ", record)
        self.assertIn("refreshed_patches: patch-a.cc\n", record)
        rc, out = repo.run("a.cc")
        self.assertEqual(rc, 0, out)

    def test_the_record_lists_every_patch_rewritten_for_this_version(self):
        repo = self.stale()
        repo.wb.record_bsd_refresh("patch-b", "1.2.3.4")
        repo.wb.record_bsd_refresh("patch-a", "1.2.3.4")
        repo.wb.record_bsd_refresh("patch-a", "1.2.3.4")
        with open(repo.path("freebsd/ports/www/beryllium/files/IMPORTED-FROM"),
                  encoding="utf-8") as f:
            record = f.read()
        self.assertEqual(record.count("refreshed_for:"), 1)
        self.assertTrue(record.endswith("refreshed_patches: patch-a patch-b\n"))

    def test_a_list_for_another_chromium_version_is_over(self):
        repo = self.stale()
        repo.wb.record_bsd_refresh("patch-old", "1.2.3.3")
        repo.wb.record_bsd_refresh("patch-a", "1.2.3.4")
        with open(repo.path("freebsd/ports/www/beryllium/files/IMPORTED-FROM"),
                  encoding="utf-8") as f:
            record = f.read()
        self.assertNotIn("patch-old", record)
        self.assertNotIn("1.2.3.3", record)
        self.assertIn("refreshed_for: chromium 1.2.3.4 ", record)
        self.assertTrue(record.endswith("refreshed_patches: patch-a\n"))

    def test_no_file_can_be_added_to_a_bsd_patch(self):
        repo = self.stale()
        with self.assertRaises(SystemExit) as stop:
            repo.run("--refresh", "patch-a.cc", "own/file.cc")
        self.assertIn("changes its one file", str(stop.exception))


class PatchProgramTests(unittest.TestCase):
    def test_a_patch_that_is_not_gnu_patch_is_not_used(self):
        wb = load()
        with tempfile.TemporaryDirectory() as tmp:
            fake = os.path.join(tmp, "gpatch")
            with open(fake, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\necho 'patch 2.0-12u11 FreeBSD'\n")
            os.chmod(fake, 0o755)
            with mock.patch.dict(os.environ, {"PATH": tmp}), \
                    mock.patch.dict(os.environ, {"PATCH_BIN": ""}), \
                    self.assertRaises(SystemExit) as stop:
                wb.patch_bin()
        self.assertIn("GNU patch was not found", str(stop.exception))
        self.assertIn("pkg install patch", str(stop.exception))

    @unittest.skipUnless(HAVE_GNU_PATCH, "needs GNU patch")
    def test_gpatch_is_preferred_and_patch_bin_before_both(self):
        wb = load()
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("gpatch", "patch", "other"):
                os.symlink(gnu_patch(), os.path.join(tmp, name))
            with mock.patch.dict(os.environ, {"PATH": tmp, "PATCH_BIN": ""}):
                self.assertEqual(wb.patch_bin(), os.path.join(tmp, "gpatch"))
            wb = load()
            with mock.patch.dict(os.environ, {"PATH": tmp, "PATCH_BIN": "other"}):
                self.assertEqual(wb.patch_bin(), os.path.join(tmp, "other"))


@unittest.skipUnless(HAVE_GNU_PATCH and HAVE_HELIUM,
                     "needs GNU patch and the helium submodule")
class RepositoryTests(unittest.TestCase):
    """The real series on Helium's real files, with nothing fetched."""

    def test_berylliums_patch_applies_to_heliums_own_services_files(self):
        wb = load()
        own = ["components/helium_services/helium_services_helpers.h",
               "components/helium_services/helium_services_helpers.cc"]
        self.assertTrue(set(own) <= set(wb.series_paths(os.path.join(REPO, "patches"))))
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(wb, "fetch", lambda *a: None), \
                contextlib.redirect_stdout(out):
            rc = wb.main(["--out", tmp, *own])
            with open(os.path.join(tmp, "tree", own[0]), encoding="utf-8") as f:
                header = f.read()
        self.assertEqual(rc, 0, out.getvalue())
        self.assertIn("Beryllium: privacy/beryllium-services-off-by-default.patch",
                      out.getvalue())
        self.assertIn('kHeliumDefaultOrigin[] = "";', header)


if __name__ == "__main__":
    unittest.main()
