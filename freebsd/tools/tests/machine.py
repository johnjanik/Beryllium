# SPDX-License-Identifier: GPL-3.0-only
"""Keeping the machine the unit tests run on out of their results.

The browser suite's gates ask the machine questions: which Beryllium is
installed (pkg query), so that a log is judged by what that build has to
write. A unit test hands such a gate a log it made up, for a build it has
in mind. On a machine with no Beryllium, CI's, the answer is "unknown" and
the gates fall back to the oldest rules, which is what those tests were
written against. On the build machine, with the newest Beryllium
installed, the same tests judged their made-up logs by the newest rules
and failed (8 December 2026, the first run of this directory there).

A test module that runs the suite's gates says, once:

    setUpModule, tearDownModule = machine.no_installed_build(capsicum)

and from then on a test names the build it is about (a patch of
installed_version inside the test), or gets "unknown"."""

from unittest import mock


def no_installed_build(capsicum):
    """(setUpModule, tearDownModule) that make capsicum.installed_version()
    answer "unknown" for a test module, whatever the machine has."""
    patcher = mock.patch.object(capsicum, "installed_version", return_value=())
    return patcher.start, patcher.stop
