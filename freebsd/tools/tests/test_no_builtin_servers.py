# SPDX-License-Identifier: GPL-3.0-only
"""No server of Helium's is built into Beryllium as a default (charter D3).

Helium 0.22.7 added a push server (wss://push.helium.computer/) as the
default of its web push feature and a component server as a fallback,
beside the services server Beryllium had already taken out.
patches/privacy/beryllium-services-off-by-default.patch empties all three.

This test has no browser. It applies that patch to Helium's own source
files (helium/chromium/, which the build copies into the tree) and reads
the result:

- the built-in services and push addresses are empty, and each function
  that hands out an address ends in the unreachable dummy;
- services, and push, each also need a server the user entered;
- every address of Helium's left in the patched files is on a short list
  with the reason it cannot be contacted.

It also reads all of Helium's patches and source files for addresses of
Helium's, so that the next address Helium builds in fails here by name
until someone has looked at it."""

import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
HELIUM = os.path.join(REPO, "helium")
SOURCES = os.path.join(HELIUM, "chromium")
OURS = os.path.join(REPO, "patches", "privacy", "beryllium-services-off-by-default.patch")
HELPERS_H = "components/helium_services/helium_services_helpers.h"
HELPERS_CC = "components/helium_services/helium_services_helpers.cc"
SETTINGS_PAGE = "chrome/browser/resources/settings/privacy_page/services_page.html"

HAVE_HELIUM = os.path.isfile(os.path.join(SOURCES, HELPERS_CC))

# A host of Helium's: its own domains, bare or below a name.
HOST = re.compile(r"(?<![A-Za-z0-9@.-])((?:[A-Za-z0-9-]+\.)*(?:helium\.computer|imput\.net))\b")

# Every place Helium's patches and source files name a host of Helium's
# outside a comment: (file under helium/, host) -> what becomes of it in a
# Beryllium build. A place not listed here fails the scan below.
KNOWN = {
    ("chromium/" + HELPERS_H, "services.helium.imput.net"):
        "emptied by beryllium-services-off-by-default.patch (checked below)",
    ("chromium/" + HELPERS_H, "push.helium.computer"):
        "emptied by beryllium-services-off-by-default.patch (checked below)",
    ("chromium/" + HELPERS_CC, "updates.helium.computer"):
        "compiled on macOS and Windows only (checked below); FreeBSD updates "
        "come through pkg",
    ("chromium/" + HELPERS_CC, "components.helium.computer"):
        "no longer a fallback; left only as the value a URL is compared with "
        "(checked below)",
    ("chromium/" + SETTINGS_PAGE, "services.helium.imput.net"):
        "the example in the server field; replaced by the same patch (checked below)",
    ("patches/helium/core/crash-reporting-prefs.patch", "crash.helium.computer"):
        "the crash upload address; no crash handler uploads on FreeBSD "
        "(patches/platform/beryllium-bsd-no-crashpad.patch, helium-bsd-crashpad-calls)",
    ("patches/helium/core/proxy-extension-downloads.patch", "helium.computer"):
        "limits extension update pings to that domain, so a server of the "
        "user's gets none; no request is made to it",
    ("patches/helium/linux/change-chromium-branding.patch", "helium.computer"):
        "fields of the Linux installer packages, which the port does not build",
}


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def hunks(patch_text, name):
    """The hunks a unified diff has for one file: [(old start, lines)]."""
    out, inside, current = [], False, None
    for line in patch_text.splitlines():
        if line.startswith("--- "):
            inside, current = False, None
        elif line.startswith("+++ "):
            inside = line[4:].split("\t")[0].strip() in (name, "b/" + name)
        elif inside and line.startswith("@@"):
            current = []
            out.append((int(re.match(r"@@ -(\d+)", line).group(1)), current))
        elif inside and current is not None and line[:1] in (" ", "-", "+"):
            current.append(line)
        elif inside and current is not None and line == "":
            current.append(" ")
    return out


def apply(text, file_hunks):
    """The text with the hunks applied. Each hunk must match exactly where
    it says, as it does in the build, which allows no fuzz."""
    lines, shift = text.split("\n"), 0
    for start, body in file_hunks:
        old = [l[1:] for l in body if l[:1] in " -"]
        new = [l[1:] for l in body if l[:1] in " +"]
        at = start - 1 + shift
        if lines[at:at + len(old)] != old:
            raise ValueError(f"hunk at line {start} does not match")
        lines[at:at + len(old)] = new
        shift += len(new) - len(old)
    return "\n".join(lines)


def without_comments(text):
    """C++ or HTML text with // comments, /* */ and <!-- --> taken out.
    A // inside a string literal is kept: every address has one."""
    text = re.sub(r"/\*.*?\*/|<!--.*?-->", "", text, flags=re.S)
    out = []
    for line in text.split("\n"):
        kept, quoted, i = [], False, 0
        while i < len(line):
            c = line[i]
            if c == '"' and (i == 0 or line[i - 1] != "\\"):
                quoted = not quoted
            if not quoted and line.startswith("//", i):
                break
            kept.append(c)
            i += 1
        out.append("".join(kept))
    return "\n".join(out)


def function(text, signature):
    """The body of the function whose definition starts with `signature`."""
    start = text.index(signature)
    brace = text.index("{", start)
    depth, i = 0, brace
    while True:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[brace:i + 1]
        i += 1


class ToolsOfThisTest(unittest.TestCase):
    def test_apply_changes_what_the_hunk_says_and_refuses_a_mismatch(self):
        patch = "--- a/f\n+++ b/f\n@@ -2,3 +2,3 @@\n b\n-c\n+C\n d\n"
        self.assertEqual(apply("a\nb\nc\nd\n", hunks(patch, "f")), "a\nb\nC\nd\n")
        with self.assertRaises(ValueError):
            apply("a\nb\nx\nd\n", hunks(patch, "f"))

    def test_a_later_hunk_follows_the_lines_an_earlier_one_added(self):
        patch = "+++ b/f\n@@ -1,1 +1,2 @@\n a\n+a2\n@@ -3,1 +4,1 @@\n-c\n+C\n"
        self.assertEqual(apply("a\nb\nc", hunks(patch, "f")), "a\na2\nb\nC")

    def test_comments_go_and_addresses_in_strings_stay(self):
        text = 'a = "https://x.example/"; // see https://y.example\n/* z */ b;'
        self.assertEqual(without_comments(text), 'a = "https://x.example/"; \n b;')

    def test_host_pattern(self):
        found = lambda s: HOST.findall(s)
        self.assertEqual(found('"wss://push.helium.computer/"'), ["push.helium.computer"])
        self.assertEqual(found("https://helium.computer"), ["helium.computer"])
        self.assertEqual(found("helium@imput.net"), [])
        self.assertEqual(found("net.imput.helium"), [])
        self.assertEqual(found("nothelium.computers"), [])


@unittest.skipUnless(HAVE_HELIUM, "helium submodule not checked out")
class PatchedHelpers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        patch = read(OURS)
        cls.patched = {
            name: without_comments(apply(read(os.path.join(SOURCES, name)), hunks(patch, name)))
            for name in (HELPERS_H, HELPERS_CC, SETTINGS_PAGE)}
        cls.h, cls.cc = cls.patched[HELPERS_H], cls.patched[HELPERS_CC]

    def test_the_patch_changes_all_three_files(self):
        patch = read(OURS)
        for name in (HELPERS_H, HELPERS_CC, SETTINGS_PAGE):
            self.assertTrue(hunks(patch, name), name)

    def test_helium_still_builds_its_servers_in(self):
        # What this test guards against is still there to guard against.
        self.assertIn('"wss://push.helium.computer/"', read(os.path.join(SOURCES, HELPERS_H)))
        self.assertIn("return GURL(kComponentServerUrl);",
                      read(os.path.join(SOURCES, HELPERS_CC)))

    def test_no_services_server_and_no_push_server_is_built_in(self):
        self.assertRegex(self.h, r'const char kHeliumDefaultOrigin\[\] = "";')
        self.assertRegex(self.h, r'const char kHeliumDefaultPushServer\[\] = "";')

    def test_the_header_names_no_host_of_helium(self):
        self.assertEqual(HOST.findall(self.h), [])

    def test_the_dummy_address_cannot_be_resolved(self):
        # .qjz9zk is the suffix domain substitution uses for hosts that must
        # not exist.
        self.assertRegex(self.h, r'kHeliumDummyOrigin\[\] =\s*"https://[a-z-]+\.qjz9zk";')

    def test_services_need_a_server_the_user_entered(self):
        body = function(self.cc, "bool ShouldAccessServices(const PrefService& prefs)")
        self.assertIn("prefs.GetBoolean(prefs::kHeliumServicesEnabled) &&", body)
        self.assertIn("prefs.GetBoolean(prefs::kHeliumServicesConsented) &&", body)
        self.assertRegex(body, r"&&\s*\(GURL\(kHeliumDefaultOrigin\)\.is_valid\(\) \|\|\s*"
                               r"GetValidUserOverridenURL\(prefs\)\.has_value\(\)\);")

    def test_push_needs_services_the_switch_and_a_push_server_of_the_users(self):
        body = function(self.cc, "bool ShouldAccessPushService(const PrefService& prefs)")
        self.assertIn("ShouldAccessServices(prefs) &&", body)
        self.assertIn("prefs.GetBoolean(prefs::kHeliumWebPushEnabled) &&", body)
        self.assertRegex(body, r"&&\s*\(GURL\(kHeliumDefaultPushServer\)\.is_valid\(\) \|\|\s*"
                               r"GetValidUserPushServer\(prefs\)\.has_value\(\)\);")

    def test_a_push_server_must_be_wss_or_ws_on_this_machine(self):
        body = function(self.cc, "static std::optional<GURL> GetValidUserPushServer(")
        self.assertRegex(body, r"user_url\.is_valid\(\) &&\s*"
                               r"\(user_url\.SchemeIs\(url::kWssScheme\) \|\|\s*"
                               r"\(user_url\.SchemeIs\(url::kWsScheme\) && "
                               r"net::IsLocalhost\(user_url\)\)\)")
        self.assertTrue(body.rstrip("} \n").endswith("return std::nullopt;"))

    def test_each_address_function_ends_in_the_dummy(self):
        for signature, last in (
                ("GURL GetServicesBaseURL(const PrefService& prefs)",
                 "return built_in.is_valid() ? built_in : GetDummyURL();"),
                ("GURL GetPushServiceURL(const PrefService& prefs)",
                 "return built_in.is_valid() ? built_in : GetDummyURL();"),
                ("GURL GetComponentUpdateURL(const PrefService* prefs)",
                 "return GetDummyURL();")):
            body = function(self.cc, signature)
            self.assertTrue(body.rstrip("} \n").endswith(last), signature)

    def test_the_push_address_is_the_dummy_unless_push_may_be_used(self):
        body = function(self.cc, "GURL GetPushServiceURL(const PrefService& prefs)")
        self.assertRegex(body, r"^\{\s*if \(!ShouldAccessPushService\(prefs\)\) \{\s*"
                               r"return GetDummyURL\(\);")

    def test_the_component_server_is_only_compared_with(self):
        uses = re.findall(r".*\bkComponentServerUrl\b.*", self.cc)
        self.assertEqual([u.strip() for u in uses], [
            'constexpr char kComponentServerUrl[] = "https://components.helium.computer/";',
            "return url == GURL(kComponentServerUrl);"])

    def test_the_update_server_is_compiled_on_macos_and_windows_only(self):
        self.assertRegex(self.cc, r"#if defined\(CPU_ARCH_STR\) && "
                                  r"\(BUILDFLAG\(IS_MAC\) \|\| BUILDFLAG\(IS_WIN\)\)\n"
                                  r"#define UPDATES_SUPPORTED\n#endif")
        self.assertEqual(self.cc.count("#define UPDATES_SUPPORTED"), 1)
        before, _, rest = self.cc.partition("#if defined(UPDATES_SUPPORTED)\n")
        guarded, _, after = rest.partition("#endif")
        self.assertIn("kUpdateBaseUrl", guarded)
        self.assertNotIn("updates.helium.computer", before + after)
        # Used once more, again inside the same condition.
        self.assertEqual(after.count("kUpdateBaseUrl"), 1)
        use = after[:after.index("kUpdateBaseUrl")]
        self.assertTrue(use.rstrip().rsplit("#", 1)[1].startswith("if defined(UPDATES_SUPPORTED)"))

    def test_only_those_two_hosts_are_left_in_the_source(self):
        self.assertEqual(sorted(set(HOST.findall(self.cc))),
                         ["components.helium.computer", "updates.helium.computer"])

    def test_the_settings_page_shows_no_server_of_helium(self):
        page = self.patched[SETTINGS_PAGE]
        self.assertEqual(HOST.findall(page), [])
        self.assertIn('placeholder="https://services.example.org"', page)


@unittest.skipUnless(HAVE_HELIUM, "helium submodule not checked out")
class EveryHostHeliumNames(unittest.TestCase):
    def found(self):
        """{(file under helium/, host)} outside comments: in Helium's source
        files, and in the lines its patches add."""
        out = set()
        for top, _, names in os.walk(SOURCES):
            for name in names:
                path = os.path.join(top, name)
                try:
                    text = read(path)
                except UnicodeDecodeError:
                    continue
                for host in HOST.findall(without_comments(text)):
                    out.add((os.path.relpath(path, HELIUM), host))
        patches = os.path.join(HELIUM, "patches")
        for entry in read(os.path.join(patches, "series")).split():
            added = "\n".join(l[1:] for l in read(os.path.join(patches, entry)).splitlines()
                              if l.startswith("+") and not l.startswith("+++"))
            for host in HOST.findall(without_comments(added)):
                out.add((os.path.join("patches", entry), host))
        return out

    def test_every_host_of_helium_has_been_looked_at(self):
        new = sorted(self.found() - set(KNOWN))
        self.assertEqual(new, [], "Helium names a host of its own in a place nobody "
                                  "has reviewed for Beryllium")

    def test_the_reviewed_list_has_nothing_stale(self):
        self.assertEqual(sorted(set(KNOWN) - self.found()), [])


if __name__ == "__main__":
    unittest.main()
