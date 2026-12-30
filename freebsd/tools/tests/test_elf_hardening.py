# SPDX-License-Identifier: GPL-3.0-only
"""Offline CLI checks for synthetic ELF headers. No browser or linker required."""

import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "check-elf-hardening"
PIE = 0x08000000
FLAGS_1 = 0x6FFFFFFB


def fixture(*, kind=3, machine=62, abi=9, stack=6, relro=64, data_flags=6,
            flags=((FLAGS_1, PIE | 1), (0, 0)), omit="", duplicate="", dynamic_addr=4096):
    """A sectionless ELF64 with header markers and no executable code."""
    interp = b"/libexec/ld-elf.so.1\0"
    table = b"".join(struct.pack("<qQ", *item) for item in flags)
    # kind, flags, file offset, virtual address, size
    segments = {
        "interp": (3, 4, 768, 768, len(interp)),
        "text": (1, 5, 0, 0, 1024),
        "data": (1, data_flags, 4096, 4096, 128),
        "dynamic": (2, 6, 4096, dynamic_addr, len(table)),
        "stack": (0x6474E551, stack, 0, 0, 0),
        "relro": (0x6474E552, 4, 4096, 4096, relro),
    }
    if omit:
        del segments[omit]
    if duplicate:
        segments["copy"] = segments[duplicate]
    data = bytearray(4096 + 128)
    ident = b"\x7fELF\x02\x01\x01" + bytes([abi])
    struct.pack_into("<16sHHIQQQIHHHHHH", data, 0, ident, kind, machine, 1,
                     896, 64, 0, 0, 64, 56, len(segments), 0, 0, 0)
    for i, (typ, perms, off, addr, size) in enumerate(segments.values()):
        struct.pack_into("<IIQQQQQQ", data, 64 + i * 56, typ, perms, off,
                         addr, 0, size, size, 1)
    data[768:768 + len(interp)] = interp
    data[4096:4096 + len(table)] = table
    return data


class ElfHardeningTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "staged browser"

    def check(self, data, status):
        if data is not None:
            self.path.write_bytes(data)
        result = subprocess.run([sys.executable, TOOL, self.path], timeout=10,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stderr + result.stdout)
        if status == 2:
            self.assertEqual(result.stdout, "")
            self.assertIn("check-elf-hardening:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        else:
            self.assertEqual(result.stderr, "")
        return result.stdout

    def test_both_freebsd_now_encodings_and_no_modifications(self):
        for flags in (((FLAGS_1, PIE | 1), (0, 0)), ((30, 8), (FLAGS_1, PIE), (0, 0))):
            with self.subTest(flags=flags):
                data = fixture(flags=flags)
                out = self.check(data, 0)
                self.assertIn("static ELF evidence only", out)
                self.assertEqual(out.count("PASS  "), 5)
                self.assertEqual(self.path.read_bytes(), data)

    def test_each_missing_marker_fails_independently(self):
        for expected, options in (
                ("PIE", dict(kind=2)),
                ("PIE", dict(flags=((FLAGS_1, 1), (0, 0)))),
                ("NX", dict(stack=7)),
                ("NX", dict(omit="stack")),
                ("RELRO", dict(omit="relro")),
                ("RELRO", dict(relro=8)),
                ("NOW", dict(flags=((FLAGS_1, PIE), (0, 0), (30, 8)))),
                ("No W+X", dict(data_flags=7))):
            with self.subTest(options=options):
                out = self.check(fixture(**options), 1)
                self.assertIn(f"FAIL  {expected}", out)
                self.assertEqual(out.count("FAIL  "), 1)

    def test_ambiguous_or_unsupported_input(self):
        for options in (dict(abi=0), dict(machine=183), dict(omit="text"),
                        dict(omit="interp"), dict(omit="dynamic"), dict(dynamic_addr=0),
                        dict(duplicate="stack"), dict(duplicate="relro"), dict(duplicate="data"),
                        dict(duplicate="dynamic"), dict(flags=((FLAGS_1, PIE | 1),)),
                        dict(flags=((30, 8), (30, 0), (FLAGS_1, PIE), (0, 0)))):
            with self.subTest(options=options):
                self.check(fixture(**options), 2)

    def test_missing_truncated_and_nonregular_inputs(self):
        self.check(None, 2)
        for size in (1, 64, 4096):
            with self.subTest(size=size):
                self.check(fixture()[:size], 2)
        self.path.unlink()
        os.mkfifo(self.path)
        self.check(None, 2)


if __name__ == "__main__":
    unittest.main()
