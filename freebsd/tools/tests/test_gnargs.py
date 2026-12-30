# SPDX-License-Identifier: GPL-3.0-only
"""Tests for freebsd/tools/gnargs-from-flags. Run from the repository root:

    python3 -m unittest discover -s freebsd/tools/tests
"""

import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TOOL = os.path.join(HERE, "..", "gnargs-from-flags")

_loader = importlib.machinery.SourceFileLoader("gnargs", TOOL)
_spec = importlib.util.spec_from_loader("gnargs", _loader)
gnargs = importlib.util.module_from_spec(_spec)
_loader.exec_module(gnargs)

PRIVACY = {"google_api_key": '""', "enable_mdns": "false"}
HELIUM = 'google_api_key=""\nenable_mdns=false\nenable_widevine=true\n'


class Fixture:
    def __init__(self, fragment, helium=HELIUM, privacy=PRIVACY, port_keys=None):
        self.dir = tempfile.TemporaryDirectory()
        d = self.dir.name
        self.helium = os.path.join(d, "flags.gn")
        self.fragment = os.path.join(d, "flags.freebsd.gn")
        self.privacy = os.path.join(d, "keys.json")
        # No file unless a test asks for one: the tool then knows no key the
        # port decides.
        self.port_keys = os.path.join(d, "port-keys.json")
        with open(self.helium, "w") as f:
            f.write(helium)
        with open(self.fragment, "w") as f:
            f.write(fragment)
        with open(self.privacy, "w") as f:
            json.dump(privacy, f)
        if port_keys is not None:
            with open(self.port_keys, "w") as f:
                json.dump(port_keys, f)

    def paths(self):
        return dict(fragment_path=self.fragment, helium_path=self.helium,
                    privacy_path=self.privacy, port_keys_path=self.port_keys)

    def collect(self, extra=(), variables=None):
        return gnargs.collect(self.dir.name, list(extra), variables or {},
                              **self.paths())

    def details(self, extra=(), variables=None):
        return gnargs.collect_details(self.dir.name, list(extra), variables or {},
                                      **self.paths())

    def main(self, command, *more):
        """Run the tool's command line on this fixture's files. Returns
        (exit status, standard output, standard error)."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = gnargs.main([command, "--repo", self.dir.name,
                                  "--helium-flags", self.helium,
                                  "--fragment", self.fragment,
                                  "--privacy-keys", self.privacy,
                                  "--port-keys", self.port_keys, *more])
        return status, out.getvalue(), err.getvalue()


class ParseTests(unittest.TestCase):
    def test_hash_inside_string_is_not_a_comment(self):
        pairs = gnargs.parse_gn('extra_cxxflags="-DX=#1 -O2"  # note\n', "t")
        self.assertEqual(pairs, [("extra_cxxflags", '"-DX=#1 -O2"')])

    def test_trailing_garbage_rejected(self):
        with self.assertRaises(gnargs.GnArgsError):
            gnargs.parse_gn("a=true false\n", "t")

    def test_unterminated_string_rejected(self):
        with self.assertRaises(gnargs.GnArgsError):
            gnargs.parse_gn('a="abc\n', "t")


class PolicyTests(unittest.TestCase):
    def fixture(self, *a, **kw):
        fx = Fixture(*a, **kw)
        self.addCleanup(fx.dir.cleanup)
        return fx

    def test_bad_policy_stops_check_and_generation_without_output(self):
        fx = self.fixture("")
        for raw in ('[]', '{}', '{"_comment":"only"}', '{"bad key":"false"}',
                    '{"a":false}', '{"a":"false","a":"true"}',
                    '{"a":"false extra"}', '{"a":"01"}'):
            with open(fx.privacy, "w") as f:
                f.write(raw)
            for command in ("check", "gen"):
                with self.subTest(raw=raw, command=command):
                    status, out, err = fx.main(command)
                    self.assertEqual(status, 1)
                    self.assertEqual(out, "")
                    self.assertIn(fx.privacy, err)

    def test_port_keys_require_unique_keys_and_reasons(self):
        fx = self.fixture("")
        for raw in ('{"a":"one","a":"two"}', '{"a":" "}'):
            with open(fx.port_keys, "w") as f:
                f.write(raw)
            with self.assertRaises(gnargs.GnArgsError):
                fx.collect()

    def test_clean_merge(self):
        fx = self.fixture("use_lld=true\n")
        args, origin = fx.collect(["use_sndio=true"])
        self.assertEqual(args["use_lld"], "true")
        self.assertEqual(origin["use_sndio"], "--arg")
        self.assertEqual(origin["google_api_key"], "helium/flags.gn")

    def test_fragment_cannot_set_privacy_key(self):
        # Any value will do: a fragment may not set a privacy-tagged key at
        # all. Not a key-shaped string, so that secret scanning has nothing
        # to flag in this repository.
        fx = self.fixture('google_api_key="a-fragment-may-not-set-this"\n')
        with self.assertRaisesRegex(gnargs.GnArgsError, "privacy-tagged"):
            fx.collect()

    def test_option_cannot_set_privacy_key(self):
        fx = self.fixture("use_lld=true\n")
        with self.assertRaisesRegex(gnargs.GnArgsError, "privacy-tagged"):
            fx.collect(["enable_mdns=true"])

    def test_fragment_cannot_override_helium(self):
        fx = self.fixture("enable_widevine=false\n")
        with self.assertRaisesRegex(gnargs.GnArgsError, "only one source"):
            fx.collect()

    def test_helium_privacy_drift_detected(self):
        fx = self.fixture("use_lld=true\n",
                     helium='google_api_key=""\nenable_mdns=true\n')
        with self.assertRaisesRegex(gnargs.GnArgsError, "privacy key enable_mdns"):
            fx.collect()

    def test_privacy_key_helium_does_not_state_is_set_from_the_record(self):
        # Helium 0.22.7 stopped stating six privacy keys because their values
        # are GN's defaults. The build must not depend on a default staying
        # what it is, so the recorded value is written out.
        fx = self.fixture("use_lld=true\n", helium='google_api_key=""\n')
        d = fx.details()
        self.assertEqual(d["args"]["enable_mdns"], "false")
        self.assertEqual(d["origin"]["enable_mdns"], gnargs.PRIVACY_SOURCE)
        self.assertEqual(d["pinned"], ["enable_mdns"])
        self.assertEqual(d["origin"]["google_api_key"], "helium/flags.gn")

    def test_a_key_helium_states_is_not_reported_as_set_here(self):
        fx = self.fixture("use_lld=true\n")
        self.assertEqual(fx.details()["pinned"], [])

    def test_fragment_cannot_set_a_privacy_key_helium_does_not_state(self):
        fx = self.fixture("enable_mdns=false\n", helium='google_api_key=""\n')
        with self.assertRaisesRegex(gnargs.GnArgsError, "privacy-tagged"):
            fx.collect()

    def test_option_cannot_set_a_privacy_key_helium_does_not_state(self):
        fx = self.fixture("use_lld=true\n", helium='google_api_key=""\n')
        with self.assertRaisesRegex(gnargs.GnArgsError, "privacy-tagged"):
            fx.collect(["enable_mdns=false"])

    def test_unfilled_placeholder(self):
        fx = self.fixture('rust_sysroot_absolute="@LOCALBASE@"\n')
        with self.assertRaisesRegex(gnargs.GnArgsError, "@LOCALBASE@"):
            fx.collect()

    def test_placeholder_escaped_inside_string(self):
        fx = self.fixture('extra_ldflags="@LDFLAGS@"\n')
        args, _ = fx.collect(variables={"LDFLAGS": '-L/x "y" $z'})
        self.assertEqual(args["extra_ldflags"], '"-L/x \\"y\\" \\$z"')


class PortKeyTests(unittest.TestCase):
    """Keys the port decides (freebsd/gn-port-keys.json): Helium's value is
    dropped and reported, and the fragment or an option may set the key."""

    HELIUM = HELIUM + 'use_siso=true\nsymbol_level=1\n'
    PORT = {"_comment": "not a key", "use_siso": "the port runs ninja",
            "symbol_level": "the DEBUG option decides"}

    def fixture(self, fragment, **kw):
        kw.setdefault("helium", self.HELIUM)
        kw.setdefault("port_keys", self.PORT)
        fx = Fixture(fragment, **kw)
        self.addCleanup(fx.dir.cleanup)
        return fx

    def test_without_the_list_helium_wins_as_before(self):
        fx = self.fixture("use_siso=false\n", port_keys=None)
        with self.assertRaisesRegex(gnargs.GnArgsError, "only one source"):
            fx.collect()

    def test_fragment_may_set_a_port_key(self):
        fx = self.fixture("use_siso=false\n")
        d = fx.details()
        self.assertEqual(d["args"]["use_siso"], "false")
        self.assertEqual(d["origin"]["use_siso"], "flags.freebsd.gn")
        self.assertEqual(d["yielded"]["use_siso"], {"helium": "true", "used": "false"})

    def test_option_may_set_a_port_key(self):
        fx = self.fixture("use_siso=false\n")
        d = fx.details(["symbol_level=0"])
        self.assertEqual(d["origin"]["symbol_level"], "--arg")
        self.assertEqual(d["yielded"]["symbol_level"], {"helium": "1", "used": "0"})

    def test_a_port_key_nobody_sets_is_left_to_gn(self):
        fx = self.fixture("use_siso=false\n")
        d = fx.details()
        self.assertNotIn("symbol_level", d["args"])
        self.assertEqual(d["yielded"]["symbol_level"], {"helium": "1", "used": None})

    def test_a_port_key_still_has_only_one_source_among_ours(self):
        fx = self.fixture("use_siso=false\n")
        with self.assertRaisesRegex(gnargs.GnArgsError, "only one source"):
            fx.collect(["use_siso=true"])

    def test_the_other_helium_keys_still_cannot_be_overridden(self):
        fx = self.fixture("use_siso=false\nenable_widevine=false\n")
        with self.assertRaisesRegex(gnargs.GnArgsError, "only one source"):
            fx.collect()

    def test_a_privacy_key_cannot_be_made_a_port_key(self):
        fx = self.fixture("use_lld=true\n",
                          port_keys={"enable_mdns": "would let an option turn it on"})
        with self.assertRaisesRegex(gnargs.GnArgsError, "privacy-tagged and cannot"):
            fx.collect(["enable_mdns=true"])

    def test_comment_entries_are_not_keys(self):
        fx = self.fixture("use_siso=false\n")
        self.assertEqual(fx.details()["stale_port_keys"], [])

    def test_check_passes_and_names_what_the_port_decided(self):
        fx = self.fixture("use_siso=false\n", helium='google_api_key=""\n'
                          'use_siso=true\nsymbol_level=1\n')
        status, out, err = fx.main("check")
        self.assertEqual((status, err), (0, ""))
        self.assertIn("set here because helium/flags.gn does not: enable_mdns", out)
        self.assertIn("the port decides use_siso: Helium true, used false", out)
        self.assertIn("the port decides symbol_level: Helium 1, used GN default", out)

    def test_check_fails_on_a_port_key_helium_no_longer_sets(self):
        # An entry with nothing to do would hide the day Helium sets the key
        # again with another meaning.
        fx = self.fixture("use_siso=false\n", helium=HELIUM + "use_siso=true\n")
        self.assertEqual(fx.details()["stale_port_keys"], ["symbol_level"])
        status, out, err = fx.main("check")
        self.assertEqual(status, 1)
        self.assertIn("no longer sets symbol_level", err)
        self.assertNotIn("OK", out)

    def test_gen_still_works_with_a_stale_port_key(self):
        # Only `check` refuses: a build is not stopped by a list entry that
        # has nothing to do.
        fx = self.fixture("use_siso=false\n", helium=HELIUM + "use_siso=true\n")
        status, out, _ = fx.main("gen")
        self.assertEqual(status, 0)
        self.assertIn("use_siso=false\n", out)

    def test_json_names_what_was_dropped_and_what_was_set_here(self):
        fx = self.fixture("use_siso=false\n", helium='google_api_key=""\n'
                          'use_siso=true\nsymbol_level=1\n')
        status, out, _ = fx.main("gen", "--format", "json", "--arg", "symbol_level=0")
        self.assertEqual(status, 0)
        data = json.loads(out)
        self.assertEqual(data["pinned"], ["enable_mdns"])
        self.assertEqual(data["yielded"], {
            "use_siso": {"helium": "true", "used": "false"},
            "symbol_level": {"helium": "1", "used": "0"}})
        self.assertEqual(data["origin"]["enable_mdns"], gnargs.PRIVACY_SOURCE)

    def test_args_gn_output_has_each_key_once(self):
        fx = self.fixture("use_siso=false\n")
        status, out, _ = fx.main("gen", "--arg", "symbol_level=0")
        self.assertEqual(status, 0)
        keys = [line.split("=", 1)[0] for line in out.splitlines()]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(keys.count("use_siso"), 1)


class RepositoryTests(unittest.TestCase):
    """The real helium/flags.gn and flags.freebsd.gn must pass the policy."""

    @unittest.skipUnless(os.path.exists(os.path.join(REPO, "helium", "flags.gn")),
                         "helium submodule not checked out")
    def test_reviewed_privacy_baseline(self):
        # Independent of the file used to generate build arguments.
        expected = dict.fromkeys((
            "enable_hangout_services_extension", "enable_mdns", "enable_remoting",
            "enable_reporting", "enable_service_discovery", "use_official_google_api_keys",
            "use_unofficial_version_number"), "false")
        expected.update(chrome_pgo_phase="0", safe_browsing_mode="0",
                        disable_fieldtrial_testing_config="true", google_api_key='""',
                        google_default_client_id='""', google_default_client_secret='""')
        path = os.path.join(REPO, "freebsd", "privacy", "gn-privacy-keys.json")
        self.assertEqual(gnargs.load_privacy_keys(path), expected)

    def test_repository_check(self):
        self.assertEqual(gnargs.main(["check", "--repo", REPO]), 0)

    def test_every_key_the_port_decides_has_a_reason_and_is_not_a_privacy_key(self):
        port = gnargs.load_port_keys(os.path.join(REPO, "freebsd", "gn-port-keys.json"))
        privacy = gnargs.load_privacy_keys(
            os.path.join(REPO, "freebsd", "privacy", "gn-privacy-keys.json"))
        self.assertTrue(port)
        for key, reason in port.items():
            self.assertNotIn(key, privacy)
            self.assertNotIn(key, gnargs.HARDENING_KEYS)
            self.assertGreater(len(reason.split()), 5, key)

    @unittest.skipUnless(os.path.exists(os.path.join(REPO, "helium", "flags.gn")),
                         "helium submodule not checked out")
    def test_every_privacy_key_reaches_the_build_with_its_recorded_value(self):
        with open(os.path.join(REPO, "flags.freebsd.gn")) as f:
            names = set(gnargs._PLACEHOLDER_RE.findall(f.read()))
        d = gnargs.collect_details(REPO, [], {n: "x" for n in names})
        privacy = gnargs.load_privacy_keys(
            os.path.join(REPO, "freebsd", "privacy", "gn-privacy-keys.json"))
        for key, want in privacy.items():
            self.assertEqual(d["args"].get(key), want, key)
        self.assertEqual(d["stale_port_keys"], [])

    def test_port_api_key_not_in_fragment(self):
        with open(os.path.join(REPO, "flags.freebsd.gn")) as f:
            text = f.read()
        keys = {k for k, _ in gnargs.parse_gn(text, "flags.freebsd.gn")}
        self.assertNotIn("google_api_key", keys)
        self.assertNotIn("enable_hangout_services_extension", keys)


if __name__ == "__main__":
    unittest.main()
