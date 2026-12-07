# SPDX-License-Identifier: GPL-3.0-only
"""A stand-in for a hardware token, for tests.

A FIDO token holds an Ed25519 key and signs, with each signature, whether
it was touched and whether the PIN was given. OpenSSH wraps that as a key
of type sk-ssh-ed25519@openssh.com. Here openssl holds the key, and the
public key and the signatures are put together the way OpenSSH's
PROTOCOL.u2f and PROTOCOL.sshsig describe them, so that the real
ssh-keygen -Y verify, which the installer runs, takes them for a token's.
Nothing here is the token's hardware: it shows that the installer and the
key lists handle that type of key, not that a token works."""

import base64
import hashlib
import os
import shutil
import struct
import subprocess

KEYTYPE = b"sk-ssh-ed25519@openssh.com"
HAVE_OPENSSL = shutil.which("openssl") is not None
TOUCHED, PIN_GIVEN = 0x01, 0x04


def string(b):
    return struct.pack(">I", len(b)) + b


class SoftToken:
    def __init__(self, directory, name="token", application=b"ssh:"):
        self.dir = directory
        self.pem = os.path.join(directory, name + ".pem")
        if not os.path.exists(self.pem):   # a token that is there already keeps its key
            subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", self.pem],
                           check=True, capture_output=True)
        der = subprocess.run(["openssl", "pkey", "-in", self.pem, "-pubout", "-outform", "DER"],
                             check=True, capture_output=True).stdout
        self.public = der[-32:]
        self.application = application
        self.pub = os.path.join(directory, name + ".pub")
        with open(self.pub, "w") as f:   # as ssh-keygen -t ed25519-sk writes it
            f.write(self.public_line() + " release@beryllium\n")

    def blob(self):
        return string(KEYTYPE) + string(self.public) + string(self.application)

    def public_line(self):
        return KEYTYPE.decode() + " " + base64.b64encode(self.blob()).decode()

    def fingerprint(self):
        digest = base64.b64encode(hashlib.sha256(self.blob()).digest()).decode().rstrip("=")
        return "SHA256:" + digest

    def sign(self, message, namespace, flags=TOUCHED | PIN_GIVEN, counter=1):
        """An armoured SSH signature of message, as ssh-keygen -Y sign makes."""
        ns = namespace.encode()
        wrapped = (b"SSHSIG" + string(ns) + string(b"") + string(b"sha512") +
                   string(hashlib.sha512(message).digest()))
        # What the token signs: the application, its flags and counter, the data.
        signed = (hashlib.sha256(self.application).digest() + bytes([flags]) +
                  struct.pack(">I", counter) + hashlib.sha256(wrapped).digest())
        scratch = os.path.join(self.dir, "to-sign")
        with open(scratch, "wb") as f:
            f.write(signed)
        raw = subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", self.pem, "-rawin",
                              "-in", scratch], check=True, capture_output=True).stdout
        signature = string(KEYTYPE) + string(raw) + bytes([flags]) + struct.pack(">I", counter)
        out = (b"SSHSIG" + struct.pack(">I", 1) + string(self.blob()) + string(ns) +
               string(b"") + string(b"sha512") + string(signature))
        b64 = base64.b64encode(out).decode()
        lines = [b64[i:i + 70] for i in range(0, len(b64), 70)]
        return ("-----BEGIN SSH SIGNATURE-----\n" + "\n".join(lines) +
                "\n-----END SSH SIGNATURE-----\n")
