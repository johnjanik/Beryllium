# SPDX-License-Identifier: GPL-3.0-only
"""freebsd/tools/release-key keeps every copy of the release keys equal.

A release key is named in seven files: the two lists, the two lists
inside install.sh, and the fingerprints in four documents. Adding a
hardware token's key or withdrawing a key by hand means seven edits that
must agree, one of them inside the script every user runs. The tool
makes them from the lists.

The token here is softtoken.SoftToken: a key of a token's type made
with openssl, which the real ssh-keygen takes for one. The last class
runs the repository's own install.sh against a release signed with it."""

import base64
import contextlib
import datetime
import importlib.machinery
import importlib.util
import io
import os
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest import mock

import softtoken
from softtoken import SoftToken

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
HAVE_SSH_KEYGEN = shutil.which("ssh-keygen") is not None
NEEDS_OPENSSL = unittest.skipUnless(softtoken.HAVE_OPENSSL, "needs openssl")

BEGIN = "release-keys: begin (written by freebsd/tools/release-key; do not edit)"
END = "release-keys: end"
MD = f"<!-- {BEGIN} -->\n<!-- {END} -->\n"
FILE_KEY = ("ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIIsdyAeLdF0QS0/rhJhIO4pIgWgWY4kKoeVM5oOpYll3")
FILE_FP = "SHA256:WqmnUvCQV4s8rrrKuaM7zov/qa8jzHgTPQPfkJI99lc"
FILE_LINE = ('release@beryllium namespaces="beryllium-release",valid-after="20261111",'
             'valid-before="20270101" ' + FILE_KEY)
INSTALLER = """#!/bin/sh
allowed_signers() {
\tcat <<'EOF'
stale line
EOF
}

revoked_keys() {
\tcat <<'EOF'
EOF
}
echo the rest of the installer
"""
TODAY = datetime.date(2026, 12, 8)


def load():
    loader = importlib.machinery.SourceFileLoader(
        "release_key", os.path.join(REPO, "freebsd", "tools", "release-key"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def file_key_pub(directory, name="filekey"):
    """A public key file of the type ssh-keygen -t ed25519 writes."""
    blob = struct.pack(">I", 11) + b"ssh-ed25519" + struct.pack(">I", 32) + os.urandom(32)
    path = os.path.join(directory, name + ".pub")
    with open(path, "w") as f:
        f.write("ssh-ed25519 " + base64.b64encode(blob).decode() + " someone@example\n")
    return path


class Fixture(unittest.TestCase):
    """A repository with the seven files and one key, the key file."""

    def setUp(self):
        self.tool = load()
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.keys = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.keys)
        self.put("freebsd/release-keys/allowed_signers",
                 f"# anything\n\n# Build machine key\n# {FILE_FP}\n{FILE_LINE}\n")
        self.put("freebsd/release-keys/revoked_keys", "# nothing yet\n")
        self.put("install.sh", INSTALLER)
        for name in ("README.md", "SECURITY.md", "freebsd/release-keys/README.md"):
            self.put(name, f"Before.\n\n{MD}\nAfter.\n")
        self.put("man/beryllium.1", f'.Sh FILES\n.\\" {BEGIN}\n.\\" {END}\n.Pp\nAfter.\n')
        for name, value in (("REPO", self.root),):
            patcher = mock.patch.object(self.tool, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(self.tool, "today", lambda: TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)

    def put(self, name, text):
        path = os.path.join(self.root, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def get(self, name):
        with open(os.path.join(self.root, *name.split("/"))) as f:
            return f.read()

    def run_tool(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = self.tool.main(list(argv))
        return rc, out.getvalue() + err.getvalue()

    def key_lines(self, name):
        return [l for l in self.get(name).splitlines() if l.strip() and not l.startswith("#")]

    def embedded(self, name):
        text = self.get("install.sh")
        body = text.split(f"\n{name}() {{\n\tcat <<'EOF'\n")[1].split("EOF\n}\n")[0]
        return body.splitlines()


@NEEDS_OPENSSL
class AddTests(Fixture):
    def add(self, pub=None, name="YubiKey 5C NFC, token 1", *more):
        self.token = getattr(self, "token", None) or SoftToken(self.keys)
        return self.run_tool("add", "--name", name, *more, pub or self.token.pub)

    def test_a_token_key_reaches_every_copy(self):
        rc, out = self.add()
        self.assertEqual(rc, 0, out)
        fp = self.token.fingerprint()
        self.assertIn(f"accepting ED25519-SK key {fp}", out)
        # Accepted from the day before, with no end, for releases only.
        line = ('release@beryllium namespaces="beryllium-release",valid-after="20261207" ' +
                self.token.public_line())
        self.assertEqual(self.key_lines("freebsd/release-keys/allowed_signers"),
                         [FILE_LINE, line])
        self.assertIn(f"\n# YubiKey 5C NFC, token 1\n# {fp}\n{line}\n",
                      self.get("freebsd/release-keys/allowed_signers"))
        self.assertEqual(self.embedded("allowed_signers"), [FILE_LINE, line])
        self.assertEqual(self.embedded("revoked_keys"), [])
        for name in ("README.md", "SECURITY.md"):
            self.assertIn(f"- `{fp}`: YubiKey 5C NFC, token 1 (ED25519-SK, a hardware token). "
                          "Accepted from 7 December 2026.\n", self.get(name))
            self.assertIn(f"- `{FILE_FP}`: Build machine key (ED25519, a key file). Accepted "
                          "from 11 November 2026 until 1 January 2027.\n", self.get(name))
            self.assertTrue(self.get(name).startswith("Before.\n"))
            self.assertTrue(self.get(name).endswith("\nAfter.\n"))
        self.assertIn(f"| YubiKey 5C NFC, token 1 | `{fp}` | ED25519-SK, a hardware token | "
                      "from 7 December 2026 |\n", self.get("freebsd/release-keys/README.md"))
        self.assertIn(f".Bd -literal -offset indent\n{FILE_FP}\n", self.get("man/beryllium.1"))
        self.assertIn(f"{fp}\n    ED25519-SK, a hardware token: YubiKey 5C NFC, token 1\n"
                      "    accepted from 7 December 2026\n.Ed\n", self.get("man/beryllium.1"))
        self.assertIn("echo the rest of the installer\n", self.get("install.sh"))

    @unittest.skipUnless(HAVE_SSH_KEYGEN, "needs ssh-keygen")
    def test_the_fingerprint_is_the_one_ssh_keygen_prints(self):
        self.add()
        out = subprocess.run(["ssh-keygen", "-lf", self.token.pub], capture_output=True,
                             text=True, check=True).stdout
        self.assertEqual(out.split()[1], self.token.fingerprint())
        self.assertIn("(ED25519-SK)", out)
        self.assertIn(out.split()[1], self.get("SECURITY.md"))

    def test_nothing_is_changed_by_a_key_that_is_refused(self):
        before = {n: self.get(n) for n in ("install.sh", "README.md",
                                           "freebsd/release-keys/allowed_signers")}
        self.token = SoftToken(self.keys)
        private = os.path.join(self.keys, "private")
        with open(private, "w") as f:
            f.write("-----BEGIN OPENSSH PRIVATE KEY-----\nb3Blbn\n-----END OPENSSH PRIVATE KEY-----\n")
        rsa = os.path.join(self.keys, "rsa.pub")
        with open(rsa, "w") as f:
            f.write("ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAAAgQC7 someone\n")
        nist = os.path.join(self.keys, "nist.pub")
        with open(nist, "w") as f:
            f.write("sk-ecdsa-sha2-nistp256@openssh.com AAAAInNrLWVjZHNh someone\n")
        cut = os.path.join(self.keys, "cut.pub")
        with open(cut, "w") as f:
            f.write(self.token.public_line()[:-12] + " someone\n")
        elsewhere = SoftToken(self.keys, "web", application=b"https://example.org")
        cases = (
            (private, "is the private half"),
            (rsa, "a key of type ssh-rsa is not accepted"),
            (nist, "a key of type sk-ecdsa-sha2-nistp256@openssh.com is not accepted"),
            (cut, "release-key: "),
            (elsewhere.pub, 'application is not "ssh:"'),
            (os.path.join(self.keys, "missing.pub"), "cannot read"),
            (file_key_pub(self.keys), "A key file can be copied"),
        )
        for pub, why in cases:
            rc, out = self.add(pub)
            self.assertEqual(rc, 1, pub)
            self.assertIn(why, out, pub)
        for bad in ("x", "a name with `backticks`", "\\fBbold\\fR", "n" * 41, "two\nlines"):
            rc, out = self.add(self.token.pub, bad)
            self.assertEqual(rc, 1, bad)
            self.assertIn("the name is what the documents call the key", out)
        for name, text in before.items():
            self.assertEqual(self.get(name), text, name)

    def test_a_key_is_taken_once(self):
        self.assertEqual(self.add()[0], 0)
        rc, out = self.add(name="The same token again")
        self.assertEqual(rc, 1)
        self.assertIn("is already accepted", out)
        other = SoftToken(self.keys, "other")
        rc, out = self.add(other.pub)
        self.assertEqual(rc, 1)
        self.assertIn('another key is already called "YubiKey 5C NFC, token 1"', out)

    def test_a_key_file_needs_an_end(self):
        pub = file_key_pub(self.keys)
        rc, out = self.add(pub, "Spare key file", "--file-key-until", "20270301")
        self.assertEqual(rc, 0, out)
        self.assertIn('valid-after="20261207",valid-before="20270301" ssh-ed25519 ',
                      self.key_lines("freebsd/release-keys/allowed_signers")[1])
        rc, out = self.add(None, "Token", "--file-key-until", "20270301")
        self.assertEqual(rc, 1)
        self.assertIn("a token's key has no end date", out)

    def test_the_first_day_can_be_named(self):
        rc, out = self.add(None, "YubiKey 5C NFC, token 1", "--valid-after", "20261201")
        self.assertEqual(rc, 0, out)
        self.assertIn('valid-after="20261201" sk-ssh-ed25519@openssh.com',
                      self.get("install.sh"))
        rc, out = self.run_tool("add", "--name", "Other", "--valid-after", "1 December",
                                SoftToken(self.keys, "other").pub)
        self.assertEqual(rc, 1)
        self.assertIn("is not a date of the form YYYYMMDD", out)


@NEEDS_OPENSSL
class WithdrawTests(Fixture):
    def setUp(self):
        super().setUp()
        self.token = SoftToken(self.keys)
        rc, out = self.run_tool("add", "--name", "YubiKey 5C NFC, token 1", self.token.pub)
        self.assertEqual(rc, 0, out)

    def test_a_withdrawn_key_moves_to_the_other_list_everywhere(self):
        rc, out = self.run_tool("withdraw", "SHA256:WqmnUvCQ")
        self.assertEqual(rc, 0, out)
        self.assertIn(f"withdrawing ED25519 key {FILE_FP}", out)
        token_line = self.key_lines("freebsd/release-keys/allowed_signers")
        self.assertEqual(len(token_line), 1)
        self.assertIn(self.token.public_line(), token_line[0])
        self.assertEqual(self.key_lines("freebsd/release-keys/revoked_keys"), [FILE_KEY])
        self.assertIn("# Build machine key, withdrawn 2026-12-08\n",
                      self.get("freebsd/release-keys/revoked_keys"))
        self.assertEqual(self.embedded("allowed_signers"), token_line)
        self.assertEqual(self.embedded("revoked_keys"), [FILE_KEY])
        for name in ("README.md", "SECURITY.md", "man/beryllium.1"):
            self.assertNotIn(FILE_FP, self.get(name), name)
            self.assertIn(self.token.fingerprint(), self.get(name), name)
        self.assertIn(f"| Build machine key | `{FILE_FP}` | ED25519, a key file | **withdrawn** "
                      "on 8 December 2026: no release signed with it is accepted |\n",
                      self.get("freebsd/release-keys/README.md"))
        # And it does not come back.
        pub = os.path.join(self.keys, "old.pub")
        with open(pub, "w") as f:
            f.write(FILE_KEY + " release@beryllium\n")
        rc, out = self.run_tool("add", "--name", "Old key", "--file-key-until", "20270601", pub)
        self.assertEqual(rc, 1)
        self.assertIn("was withdrawn", out)

    def test_the_last_key_stays(self):
        self.assertEqual(self.run_tool("withdraw", FILE_FP)[0], 0)
        rc, out = self.run_tool("withdraw", self.token.fingerprint())
        self.assertEqual(rc, 1)
        self.assertIn("is the only key", out)
        self.assertEqual(len(self.embedded("allowed_signers")), 1)

    def test_the_key_has_to_be_named_exactly_enough(self):
        for wanted, why in (("SHA256:Wqm", "at least its first 8 characters"),
                            ("SHA256:AAAAAAAAAAAA", "0 accepted keys"),
                            ("", "at least its first 8 characters")):
            rc, out = self.run_tool("withdraw", wanted)
            self.assertEqual(rc, 1, wanted)
            self.assertIn(why, out)
        self.assertEqual(len(self.embedded("allowed_signers")), 2)


class CopiesTests(Fixture):
    def test_sync_writes_what_differs_and_then_nothing(self):
        rc, out = self.run_tool("check")
        self.assertEqual(rc, 1)
        self.assertIn("install.sh differs from the key lists", out)
        rc, out = self.run_tool("sync")
        self.assertEqual(rc, 0, out)
        self.assertIn("wrote install.sh", out)
        self.assertEqual(self.embedded("allowed_signers"), [FILE_LINE])
        self.assertEqual(self.run_tool("check"), (0, "release-key: OK (1 accepted, 0 withdrawn)\n"))
        rc, out = self.run_tool("sync")
        self.assertIn("every copy already agrees", out)

    def test_a_hand_edit_of_any_copy_is_found(self):
        self.run_tool("sync")
        for name in ("install.sh", "README.md", "SECURITY.md", "man/beryllium.1",
                     "freebsd/release-keys/README.md", "freebsd/release-keys/allowed_signers"):
            good = self.get(name)
            self.put(name, good.replace("WqmnUvCQ", "WqmnUvCX").replace("AAAAC3Nz", "AAAAC3Nx", 1)
                     if name != "freebsd/release-keys/allowed_signers"
                     else good.replace("# Build machine key\n", "# Build machine key\n#\n"))
            rc, out = self.run_tool("check")
            self.assertEqual(rc, 1, name)
            self.assertIn(f"{name} differs", out)
            rc, out = self.run_tool("list")
            self.assertEqual(rc, 1, name)
            self.put(name, good)
        self.assertEqual(self.run_tool("check")[0], 0)

    def test_a_document_without_its_marks_is_said(self):
        self.put("SECURITY.md", "No marks here.\n")
        rc, out = self.run_tool("sync")
        self.assertEqual(rc, 1)
        self.assertIn("SECURITY.md: the lines that mark where the release keys go", out)

    def test_a_list_the_installer_could_not_use_is_refused(self):
        bad = {
            "a key for anything": FILE_LINE.replace('namespaces="beryllium-release",', ""),
            "a key file with no end": FILE_LINE.replace(',valid-before="20270101"', ""),
            "another signer": FILE_LINE.replace("release@beryllium", "someone@example"),
            "no key at all": "",
        }
        for what, line in bad.items():
            self.put("freebsd/release-keys/allowed_signers", f"# x\n{line}\n")
            rc, out = self.run_tool("sync")
            self.assertEqual(rc, 1, what)
            self.assertIn("release-key: ", out)
            self.assertIn("stale line", self.get("install.sh"), what)

    def test_list_says_when_a_key_is_about_to_end(self):
        self.run_tool("sync")
        rc, out = self.run_tool("list")
        self.assertEqual(rc, 0, out)
        self.assertIn(f"  {FILE_FP}  ED25519, a key file\n"
                      "      Build machine key; from 11 November 2026 until 1 January 2027\n", out)
        self.assertIn("stops being accepted on 1 January 2027, in 24 day(s)", out)
        self.assertIn("no hardware token is listed yet", out)
        self.assertIn("install.sh and the documents agree with the lists.", out)
        with mock.patch.object(self.tool, "today", lambda: datetime.date(2027, 1, 2)):
            self.assertIn("is no longer accepted", self.run_tool("list")[1])


class RepositoryTests(unittest.TestCase):
    def test_every_copy_in_the_repository_agrees(self):
        r = subprocess.run([os.path.join(REPO, "freebsd", "tools", "release-key"), "check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_walkthrough_names_the_tool_and_the_key_type(self):
        with open(os.path.join(REPO, "freebsd", "SIGNING.md")) as f:
            text = f.read()
        for needle in ("ssh-keygen -t ed25519-sk -O verify-required",
                       "freebsd/tools/release-key add", "freebsd/tools/release-key withdraw",
                       "freebsd/tools/publish-release --dry-run --key"):
            self.assertIn(needle, text)


try:
    from test_install_sh import Harness, NAMESPACE
except ImportError:   # run from another directory
    Harness = None


@unittest.skipUnless(Harness is not None and HAVE_SSH_KEYGEN and softtoken.HAVE_OPENSSL,
                     "needs ssh-keygen and openssl")
class InstallerTests(Harness if Harness is not None else unittest.TestCase):
    """The repository's own install.sh, after release-key has added a
    token's key to a copy of the repository, and a release signed with
    that token.

    The copy has the repository's installer and documents and a key list
    of the test's own. With the repository's list these tests failed on
    the day the first real token was added to it (8 December 2026): the
    key they add had the name the walkthrough gives the real one."""

    def setUp(self):
        super().setUp()
        self.tool = load()
        self.copy = os.path.join(self.tmp, "copy")
        for name in ("install.sh", "README.md", "SECURITY.md", "man/beryllium.1",
                     "freebsd/release-keys/README.md", "freebsd/release-keys/allowed_signers",
                     "freebsd/release-keys/revoked_keys"):
            dest = os.path.join(self.copy, *name.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy(os.path.join(REPO, *name.split("/")), dest)
        with open(os.path.join(self.copy, "freebsd", "release-keys", "allowed_signers"), "w") as f:
            f.write(f"# A key file\n# {FILE_FP}\n{FILE_LINE}\n")
        with open(os.path.join(self.copy, "freebsd", "release-keys", "revoked_keys"), "w") as f:
            f.write("# none\n")
        patcher = mock.patch.object(self.tool, "REPO", self.copy)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.assertEqual(self.tool_run("sync"), 0)
        self.token = SoftToken(self.tmp)
        self.installer = os.path.join(self.copy, "install.sh")

    def tool_run(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return self.tool.main(list(argv))

    def release_signed_by(self, token, **how):
        self.publish()
        path = os.path.join(self.release, "RELEASE")
        with open(path, "rb") as f:
            manifest = f.read()
        with open(path + ".sig", "w") as f:
            f.write(token.sign(manifest, NAMESPACE, **how))

    def install(self):
        return self.run_sh(self.installer, "--dry-run", "--yes")

    def test_a_release_signed_with_the_token_installs_once_its_key_is_added(self):
        self.release_signed_by(self.token)
        r = self.install()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("does not verify against Beryllium's\nrelease keys", r.stderr)
        self.assertNotIn("pkg add", r.stdout)

        self.assertEqual(self.tool_run("add", "--name", "Stand-in token", self.token.pub), 0)
        r = self.install()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('Signature verified: Good "beryllium-release" signature for '
                      f"release@beryllium with ED25519-SK key {self.token.fingerprint()}",
                      r.stdout)
        self.assertRegex(r.stdout, r"\+ doas pkg add \S+/beryllium-FreeBSD-16-amd64\.pkg\n")

    def test_another_token_and_a_changed_manifest_are_refused(self):
        self.assertEqual(self.tool_run("add", "--name", "Stand-in token", self.token.pub), 0)
        self.release_signed_by(SoftToken(self.tmp, "thief"))
        self.assertNotEqual(self.install().returncode, 0)
        self.release_signed_by(self.token)
        with open(os.path.join(self.release, "RELEASE"), "a") as f:
            f.write("sha256 " + "0" * 64 + "  extra.pkg\n")
        r = self.install()
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("pkg add", r.stdout)

    def test_a_withdrawn_token_signs_nothing_that_installs(self):
        spare = SoftToken(self.tmp, "spare")
        for name, token in (("Stand-in token", self.token), ("Stand-in spare", spare)):
            self.assertEqual(self.tool_run("add", "--name", name, token.pub), 0)
        self.release_signed_by(self.token)
        self.assertEqual(self.install().returncode, 0)
        self.assertEqual(self.tool_run("withdraw", self.token.fingerprint()), 0)
        r = self.install()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Nothing was installed", r.stderr)
        self.release_signed_by(spare)
        self.assertEqual(self.install().returncode, 0)

    def test_the_key_file_is_refused_from_the_commit_that_withdraws_it(self):
        # A release the key file signed cannot be made here (its private
        # half is not here), so the list is the test.
        self.assertEqual(self.tool_run("add", "--name", "Stand-in token", self.token.pub), 0)
        self.assertEqual(self.tool_run("withdraw", FILE_FP), 0)
        with open(self.installer) as f:
            text = f.read()
        allowed = text.split("\nallowed_signers() {\n\tcat <<'EOF'\n")[1].split("EOF\n}\n")[0]
        revoked = text.split("\nrevoked_keys() {\n\tcat <<'EOF'\n")[1].split("EOF\n}\n")[0]
        self.assertNotIn(FILE_KEY, allowed)
        self.assertEqual(revoked, FILE_KEY + "\n")
        self.release_signed_by(self.token)
        self.assertEqual(self.install().returncode, 0)


if __name__ == "__main__":
    unittest.main()
