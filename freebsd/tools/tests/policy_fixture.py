# SPDX-License-Identifier: GPL-3.0-only
"""Exercise selected C++ policy functions offline, without Chromium headers."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from test_patch_workbench import HAVE_GNU_PATCH, HAVE_HELIUM, load


def applied(*paths):
    """Only for sources created by the imported patches or the two series."""
    if not HAVE_HELIUM or not HAVE_GNU_PATCH:
        raise unittest.SkipTest("need the pinned Helium tree and GNU patch")
    workbench = load()
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            workbench, "fetch", return_value=None):
        tree = Path(tmp) / "tree"
        failed, counts, skipped = workbench.build(str(tree), paths, None, lambda _: None)
        if failed or skipped or counts["fuzz"] or counts["offset"]:
            raise AssertionError((failed, counts, skipped))
        return [(tree / path).read_text(encoding="utf-8") for path in paths]


def function(source, signature):
    """Extract a top-level function with its closing brace at column 0."""
    start = source.index("\n" + signature) + 1
    return source[start:source.index("\n}", start) + 2] + "\n"


def exercise(source, *options):
    """No system policy calls. The fixture supplies all platform operations."""
    if not shutil.which("c++"):
        raise unittest.SkipTest("need a C++17 compiler")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "test"
        subprocess.run(["c++", "-std=c++17", *options, "-x", "c++", "-", "-o", exe],
                       input=source, text=True, check=True, timeout=60)
        subprocess.run([exe], check=True, cwd=tmp, timeout=10)
