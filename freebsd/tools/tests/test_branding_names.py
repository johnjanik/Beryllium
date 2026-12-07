# SPDX-License-Identifier: GPL-3.0-only
"""Beryllium keeps its own names where Helium's Linux patches put Helium's.

Since Helium 0.22.7 its Linux patches are part of the main series, and they
take effect on FreeBSD because GN's is_linux is true there. They name the
profile directory net.imput.helium, the desktop file helium.desktop and the
icon helium. A Beryllium build that kept those names would not find an
existing user's profile (~/.config/beryllium) and would not match the
desktop file and icons the port installs.

patches/platform/beryllium-paths-and-branding.patch puts Beryllium's names
back. This test reads Helium's patches and that patch, with no browser:

- every line Helium adds with its name in a file the browser is built from
  is either taken out again by Beryllium's patch or listed below with the
  reason it may stay;
- Beryllium's patch puts in the names the port installs.

A new Helium version that names itself in one more place fails the first
check and says where."""

import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PORT = os.path.join(REPO, "freebsd", "ports", "www", "beryllium")
HELIUM_PATCHES = os.path.join(REPO, "helium", "patches")
OURS = os.path.join(REPO, "patches", "platform", "beryllium-paths-and-branding.patch")

# Helium's patches that name the product outside translated text.
NAMING = (
    "helium/core/change-chromium-branding.patch",
    "helium/linux/change-chromium-branding.patch",
    "helium/linux/rename-chrome-binary.patch",
)

# Lines with Helium's name that Beryllium leaves, by file, each with the
# reason. A file listed here is not looked at line by line.
LEFT_AS_IT_IS = {
    "chrome/BUILD.gn":
        "the executable's name in the build directory; the port installs it "
        "as beryllium (test_port_makefile.py)",
    "chrome/installer/linux/BUILD.gn":
        "Linux installer packages, which the port does not build",
    "chrome/installer/linux/common/chromium-browser.info":
        "Linux installer packages, which the port does not build",
    "components/crash/core/app/BUILD.gn":
        "the crash handler's file name in the build directory; the port does "
        "not install it (the plist is checked below)",
    "components/crash/core/app/crashpad_linux.cc":
        "not compiled on FreeBSD: its BUILD.gn lists it only when !is_bsd",
    "chrome/app/chrome_crash_reporter_client.cc":
        "the product name sent with a crash report; nothing is uploaded on "
        "FreeBSD (feature matrix P-CRASH rows, helium-bsd-crashpad-calls)",
}

HAVE_HELIUM = os.path.isdir(HELIUM_PATCHES)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def changes(patch_text):
    """{file: (removed lines, added lines)} of a unified diff, each line
    without its sign and surrounding blanks."""
    out, current = {}, None
    for line in patch_text.splitlines():
        if line.startswith("+++ "):
            name = line[4:].split("\t")[0].strip()
            current = out.setdefault(name[2:] if name[:2] in ("a/", "b/") else name,
                                     ([], []))
        elif line.startswith("--- "):
            continue
        elif current is not None and line[:1] == "-":
            current[0].append(line[1:].strip())
        elif current is not None and line[:1] == "+":
            current[1].append(line[1:].strip())
    return out


def code(line):
    """The line without a trailing // comment."""
    return re.sub(r"\s*//.*$", "", line)


class ChangesTests(unittest.TestCase):
    def test_reads_a_diff_by_file(self):
        got = changes("header\n--- a/x/y.cc\n+++ b/x/y.cc\n@@ -1,2 +1,2 @@\n context\n"
                      "-  old();\n+  new();\n--- a/z\n+++ b/z\n@@ -1 +1 @@\n-a\n+b\n")
        self.assertEqual(got, {"x/y.cc": (["old();"], ["new();"]), "z": (["a"], ["b"])})


@unittest.skipUnless(HAVE_HELIUM, "helium submodule not checked out")
class HeliumNamesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ours = changes(read(OURS))
        cls.series = read(os.path.join(HELIUM_PATCHES, "series")).split()

    def named_by_helium(self):
        """(patch, file, line) for each line Helium adds with its name."""
        for patch in NAMING:
            for name, (_, added) in changes(read(os.path.join(HELIUM_PATCHES, patch))).items():
                for line in added:
                    if "helium" in code(line).lower():
                        yield patch, name, line

    def test_the_naming_patches_are_in_helium_series(self):
        for patch in NAMING:
            self.assertIn(patch, self.series)

    def test_helium_names_something_at_all(self):
        # The check below would pass on an empty list.
        files = {name for _, name, _ in self.named_by_helium()}
        self.assertIn("chrome/common/chrome_paths_linux.cc", files)
        self.assertIn("chrome/app/theme/chromium/BRANDING", files)

    def test_every_helium_name_is_taken_out_or_listed_with_a_reason(self):
        kept = []
        for patch, name, line in self.named_by_helium():
            if name in LEFT_AS_IT_IS:
                continue
            removed = self.ours.get(name, ([], []))[0]
            if line not in removed:
                kept.append(f"{patch}: {name}: {line}")
        self.assertEqual(kept, [], "Helium's name stays in a Beryllium build here")

    def test_the_list_of_exceptions_has_nothing_stale(self):
        files = {name for _, name, _ in self.named_by_helium()}
        self.assertEqual(sorted(set(LEFT_AS_IT_IS) - files), [])

    def test_no_file_is_both_patched_and_excused(self):
        self.assertEqual(sorted(set(LEFT_AS_IT_IS) & set(self.ours)), [])

    def test_the_crash_handler_source_really_is_left_out_on_bsd(self):
        # The reason given above for crashpad_linux.cc, read from the FreeBSD
        # patch that makes it so.
        bsd = read(os.path.join(PORT, "files", "patch-components_crash_core_app_BUILD.gn"))
        self.assertRegex(bsd, r"\+\s*if \(\(is_linux \|\| is_chromeos\) && !is_bsd\) \{\n"
                              r"\s+sources \+= \[ \"crashpad_linux\.cc\" \]")

    def test_the_port_installs_no_crash_handler(self):
        self.assertNotIn("crashpad_handler", read(os.path.join(PORT, "pkg-plist")))


class BerylliumNamesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ours = changes(read(OURS))

    def added(self, name):
        return [code(l) for l in self.ours[name][1]]

    def test_the_profile_directory_is_the_one_every_release_used(self):
        added = self.added("chrome/common/chrome_paths_linux.cc")
        self.assertIn('std::string data_dir_basename = "beryllium";', added)

    def test_both_profile_lookups_read_berylliums_variable(self):
        # GetDefaultUserDataDirectory() and the lookup made for another
        # environment must agree, or a profile moved with the variable is
        # found by one and not the other.
        added = self.added("chrome/common/chrome_paths_linux.cc")
        self.assertEqual(added.count('env->GetVar("BERYLLIUM_CONFIG_HOME");'), 2)

    def test_the_desktop_file_is_the_one_the_port_installs(self):
        added = self.added("chrome/common/channel_info_posix.cc")
        self.assertIn('return "beryllium.desktop";', added)
        self.assertIn("share/applications/beryllium.desktop",
                      read(os.path.join(PORT, "pkg-plist")).split())

    def test_the_window_class_follows_the_desktop_file(self):
        # Chromium takes the window class from the desktop file's name, and
        # the desktop matches windows to the launcher by it.
        desktop = read(os.path.join(PORT, "files", "beryllium.desktop.in"))
        self.assertIn("StartupWMClass=beryllium\n", desktop)

    def test_the_icon_name_is_the_one_the_port_installs(self):
        self.assertIn('return "beryllium";',
                      self.added("chrome/browser/shell_integration_linux.cc"))
        self.assertIn("Icon=beryllium\n",
                      read(os.path.join(PORT, "files", "beryllium.desktop.in")))
        self.assertRegex(read(os.path.join(PORT, "pkg-plist")),
                         r"share/icons/hicolor/\d+x\d+/apps/beryllium\.png")

    def test_the_sound_mixer_and_the_memory_page_name_beryllium(self):
        pulse = self.added("media/audio/pulse/pulse_util.cc")
        self.assertIn('constexpr char kBrowserDisplayName[] = "beryllium";', pulse)
        self.assertIn('#define PRODUCT_STRING "Beryllium"', pulse)
        self.assertIn('current_browser.process_name = u"beryllium";',
                      self.added("chrome/browser/memory_details_linux.cc"))

    def test_the_system_directories_are_berylliums(self):
        self.assertIn('const char kPolicyPath[] = "/usr/local/etc/beryllium/policies";',
                      self.added("components/policy/core/common/policy_paths.cc"))
        paths = "\n".join(self.added("chrome/common/chrome_paths.cc"))
        self.assertIn("/usr/local/etc/beryllium/native-messaging-hosts", paths)
        self.assertIn("/usr/local/share/beryllium/extensions", paths)

    def test_the_patch_adds_no_helium_or_chromium_name(self):
        for name, (_, added) in self.ours.items():
            for line in added:
                lowered = code(line).lower()
                self.assertNotIn("helium", lowered, f"{name}: {line}")
                self.assertNotIn("chromium", lowered, f"{name}: {line}")

    def test_branding_file_names_beryllium_and_no_team_of_anyone(self):
        added = self.added("chrome/app/theme/chromium/BRANDING")
        self.assertIn("PRODUCT_FULLNAME=Beryllium", added)
        self.assertIn("MAC_TEAM_ID=", added)


if __name__ == "__main__":
    unittest.main()
