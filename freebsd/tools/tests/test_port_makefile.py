# SPDX-License-Identifier: GPL-3.0-only
"""Checks that the port installs what the patched Chromium tree builds."""

import importlib.machinery
import importlib.util
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PORT = os.path.join(REPO, "freebsd", "ports", "www", "beryllium")
HELIUM = os.path.join(REPO, "helium", "patches")
PRUNED = "ungoogled-chromium/fix-building-with-prunned-binaries.patch"


def helium_series():
    with open(os.path.join(HELIUM, "series"), encoding="utf-8") as f:
        return [l.split("#", 1)[0].strip() for l in f if l.split("#", 1)[0].strip()]


@unittest.skipUnless(os.path.exists(os.path.join(HELIUM, "series")),
                     "helium submodule not checked out")
class ChromedriverTests(unittest.TestCase):
    def test_chromedriver_install_matches_build_output(self):
        """Sixth Poudriere build (3 November 2026) failed in stage on
        chromedriver.unstripped, which this tree never produces."""
        linux_branch_disabled = False
        if PRUNED in helium_series():
            with open(os.path.join(HELIUM, PRUNED), encoding="utf-8") as f:
                text = f.read()
            section = text.split("+++ b/chrome/test/chromedriver/BUILD.gn", 1)
            linux_branch_disabled = (len(section) == 2 and
                                     "-if (is_linux) {\n+if (false) {" in section[1])
        with open(os.path.join(PORT, "Makefile"), encoding="utf-8") as f:
            m = re.search(r"^post-install-DRIVER-on:\n\t\$\{INSTALL_PROGRAM\} "
                          r"\$\{WRKSRC\}/out/\$\{BUILDTYPE\}/(\S+)", f.read(), re.M)
        self.assertIsNotNone(m)
        expected = "chromedriver" if linux_branch_disabled else "chromedriver.unstripped"
        self.assertEqual(m.group(1), expected)


def makefile():
    with open(os.path.join(PORT, "Makefile"), encoding="utf-8") as f:
        return f.read()


def load_tool(name):
    loader = importlib.machinery.SourceFileLoader(
        name.replace("-", "_"), os.path.join(REPO, "freebsd", "tools", name))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


HAVE_HELIUM = os.path.exists(os.path.join(HELIUM, "series"))
STAGE = "${WRKDIR}/helium-stage"


@unittest.skipUnless(HAVE_HELIUM, "helium submodule not checked out")
class HeliumSourceFilesTests(unittest.TestCase):
    """Since Helium 0.22.7 its own source files are not made by its patches.
    They lie in the chromium/ directory of its archive, and its patch script
    copies them into the tree from the directory beside the patches
    directory it is given. The port gives it a staged copy of the patches
    (with Beryllium's refreshed ones laid over), so the source files have to
    be staged beside that copy, or the first patch that changes one of them
    stops the build."""

    def test_helium_looks_for_its_files_beside_the_patches(self):
        # The fact the staging relies on, read from Helium's scripts.
        with open(os.path.join(REPO, "helium", "utils", "mount.py"), encoding="utf-8") as f:
            mount = f.read()
        self.assertIn("SOURCES_DIR = 'chromium'", mount)
        self.assertIn("patches_dir.resolve().parent / SOURCES_DIR", mount)
        with open(os.path.join(REPO, "helium", "utils", "patches.py"), encoding="utf-8") as f:
            self.assertIn("_mount_sources_for(patch_paths, tree_path)", f.read())

    def test_patches_and_source_files_are_staged_side_by_side(self):
        text = makefile()
        self.assertIn("${CP} -R ${WRKSRC_helium}/patches " + STAGE + "/patches\n", text)
        self.assertIn("${CP} -R ${WRKSRC_helium}/chromium " + STAGE + "/chromium\n", text)

    def test_the_refreshed_patches_go_over_the_staged_copy_not_the_distfile(self):
        self.assertIn("${CP} -R ${BERYLLIUM_FILES}/helium-refresh/ " + STAGE + "/patches/;",
                      makefile())

    def test_the_patches_are_applied_from_the_staged_copy(self):
        m = re.search(r"utils/patches\.py apply \$\{WRKSRC\} (\S+) \\\n\t\t(\S+)\n", makefile())
        self.assertIsNotNone(m)
        self.assertEqual(m.groups(), (STAGE + "/patches", "${BERYLLIUM_FILES}/patches"))

    def test_staging_comes_before_the_patches_are_applied(self):
        text = makefile()
        self.assertLess(text.index(STAGE + "/chromium\n"), text.index("utils/patches.py apply"))

    def test_the_build_stops_if_the_files_were_not_copied(self):
        m = re.search(r"@\$\{TEST\} -f \$\{WRKSRC\}/(\S+) \|\| \\\n\t\t\(.*; \$\{FALSE\}\)",
                      makefile())
        self.assertIsNotNone(m)
        # The file it looks for is one of Helium's own, and no patch of
        # Helium's makes it, so only the copy can have put it there.
        self.assertTrue(os.path.isfile(os.path.join(REPO, "helium", "chromium", m.group(1))))
        for patch in helium_series():
            with open(os.path.join(HELIUM, patch), encoding="utf-8") as f:
                self.assertNotIn("+++ b/" + m.group(1) + "\n", f.read(), patch)

    def test_nothing_named_chromium_lies_beside_berylliums_patches(self):
        # The same script applies Beryllium's series and would copy such a
        # directory into the tree.
        self.assertFalse(os.path.exists(os.path.join(PORT, "files", "beryllium", "chromium")))
        self.assertFalse(os.path.exists(os.path.join(REPO, "chromium")))

    def test_none_of_heliums_files_is_also_made_by_a_bsd_patch(self):
        # Helium's script refuses to copy over a file that is already in
        # the tree with other content.
        files = os.path.join(PORT, "files")
        made = set()
        for name in os.listdir(files):
            if not name.startswith("patch-"):
                continue
            with open(os.path.join(files, name), encoding="utf-8", errors="replace") as f:
                head = f.read(400)
            m = re.search(r"^--- (\S+)\.orig\b.*\n\+\+\+ (\S+)", head, re.M)
            if m and re.search(r"^@@ -0,0 ", head, re.M):
                made.add(m.group(2))
        self.assertTrue(made)
        ours = os.path.join(REPO, "helium", "chromium")
        both = [m for m in sorted(made) if os.path.exists(os.path.join(ours, m))]
        self.assertEqual(both, [])


@unittest.skipUnless(HAVE_HELIUM, "helium submodule not checked out")
class InstallTests(unittest.TestCase):
    def test_the_browser_is_installed_from_the_name_helium_builds_it_under(self):
        with open(os.path.join(HELIUM, "helium", "linux", "rename-chrome-binary.patch"),
                  encoding="utf-8") as f:
            m = re.search(r'^\+\s+_chrome_output_name = "(\w+)"$', f.read(), re.M)
        self.assertIsNotNone(m)
        self.assertIn("${BERYLLIUM_INSTALL_BROWSER} ${WRKSRC}/out/${BUILDTYPE}/" + m.group(1) +
                      " \\\n\t\t${STAGEDIR}${DATADIR}/beryllium\n", makefile())
        self.assertNotIn("out/${BUILDTYPE}/chrome ", makefile())

    def test_the_packing_list_names_the_logo_the_build_copies(self):
        # Helium's Linux branding makes the build copy the 256 pixel logo
        # beside the executable where Chromium copied the 48 pixel one, and
        # the port installs out/*.png.
        with open(os.path.join(HELIUM, "helium", "linux", "change-chromium-branding.patch"),
                  encoding="utf-8") as f:
            m = re.search(r'^\+\s+"//chrome/app/theme/\$branding_path_component/linux/'
                          r'(product_logo_\d+\.png)",$', f.read(), re.M)
        self.assertIsNotNone(m)
        with open(os.path.join(PORT, "pkg-plist"), encoding="utf-8") as f:
            logos = re.findall(r"^%%DATADIR%%/(product_logo_\d+\.png)$", f.read(), re.M)
        self.assertEqual(logos, [m.group(1)])
        self.assertIn("${INSTALL_DATA} ${WRKSRC}/out/${BUILDTYPE}/*.png ${STAGEDIR}${DATADIR}",
                      makefile())

    def test_that_logo_is_berylliums(self):
        with open(os.path.join(REPO, "branding", "chromium", "beryllium_resources.txt"),
                  encoding="utf-8") as f:
            replaced = {line.split()[1]: line.split()[0] for line in f
                        if line.strip() and not line.startswith("#")}
        self.assertEqual(replaced.get("chrome/app/theme/chromium/linux/product_logo_256.png"),
                         "icons/beryllium-256.png")


@unittest.skipUnless(HAVE_HELIUM, "helium submodule not checked out")
class GnArgumentTests(unittest.TestCase):
    """The arguments the port's options add must merge with Helium's and
    Beryllium's, or the configure step stops."""

    @classmethod
    def setUpClass(cls):
        cls.gnargs = load_tool("gnargs-from-flags")
        text = makefile().replace("\\\n", " ")
        cls.on, cls.off = {}, {}
        for m in re.finditer(r"^(\w+)_VARS(_OFF)?=\s*(.*)$", text, re.M):
            args = re.findall(r"GN_OPTION_ARGS\+=(\S+)", m.group(3))
            (cls.off if m.group(2) else cls.on)[m.group(1)] = args
        with open(os.path.join(REPO, "flags.freebsd.gn"), encoding="utf-8") as f:
            cls.variables = {n: "x" for n in cls.gnargs._PLACEHOLDER_RE.findall(f.read())}

    def collect(self, chosen):
        args = [a for name in sorted(set(self.on) | set(self.off))
                for a in (self.on if name in chosen else self.off).get(name, [])]
        return self.gnargs.collect_details(REPO, args, self.variables)

    def test_the_port_passes_the_list_of_keys_it_decides(self):
        self.assertIn("--port-keys ${BERYLLIUM_FILES}/gn-port-keys.json \\\n", makefile())
        sync = load_tool("sync-port")
        self.assertEqual(sync.COPIES["freebsd/gn-port-keys.json"], "gn-port-keys.json")
        self.assertEqual(sync.COPIES["freebsd/privacy/gn-privacy-keys.json"],
                         "gn-privacy-keys.json")

    def test_the_options_were_read(self):
        self.assertIn("proprietary_codecs=true", self.on["CODECS"])
        self.assertIn("symbol_level=0", self.off["DEBUG"])

    def test_every_choice_of_options_gives_arguments(self):
        names = sorted(set(self.on) | set(self.off))
        for chosen in ([], names, [n for n in names if n != "DEBUG"], ["DEBUG"], ["LTO"],
                       ["CODECS", "CUPS", "KERBEROS", "PIPEWIRE", "SNDIO", "ALSA", "PULSEAUDIO"]):
            d = self.collect(chosen)
            self.assertEqual(d["stale_port_keys"], [], chosen)
            self.assertEqual(d["args"]["chrome_pgo_phase"], "0", chosen)

    def test_a_release_build_is_an_official_build_without_symbols(self):
        args = self.collect(["CODECS"])["args"]
        self.assertEqual((args["is_official_build"], args["is_debug"], args["symbol_level"]),
                         ("true", "false", "0"))

    def test_the_codecs_option_decides_the_codecs_not_helium(self):
        d = self.collect([])
        self.assertEqual(d["args"]["proprietary_codecs"], "false")
        self.assertEqual(d["args"]["ffmpeg_branding"], '"Chromium"')
        self.assertEqual(d["origin"]["proprietary_codecs"], "--arg")

    def test_siso_is_off(self):
        # Helium turns Chromium's own build runner on; the port runs ninja.
        d = self.collect(["CODECS"])
        self.assertEqual(d["args"]["use_siso"], "false")
        self.assertEqual(d["yielded"]["use_siso"]["helium"], "true")


if __name__ == "__main__":
    unittest.main()
