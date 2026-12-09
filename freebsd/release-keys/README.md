# Release signing keys

Every Beryllium release from 0.20.3.19 carries two small files beside the
package: `RELEASE`, which names the release and lists the SHA-256 of each
file in it, and `RELEASE.sig`, the signature of `RELEASE` made with a key
that is not on GitHub. `install.sh` checks the signature, then the
release's name and version, then the package's digest, and installs
nothing if any of them fails. The design, what it protects against and
what it does not, is in [plan/18](../../plan/18-REMAINING-WORK.md)
section 5.

## The keys

All sign under the name `release@beryllium`.

<!-- release-keys: begin (written by freebsd/tools/release-key; do not edit) -->
| Key | Fingerprint | Kind | Accepted |
|---|---|---|---|
| YubiKey 5C NFC, token 1 | `SHA256:bNW/rhVdAwEqBmetjxyR9PUuGoscxCt+xWqMiKMOKs8` | ED25519-SK, a hardware token | from 7 December 2026 |
| Build machine key | `SHA256:WqmnUvCQV4s8rrrKuaM7zov/qa8jzHgTPQPfkJI99lc` | ED25519, a key file | **withdrawn** on 9 December 2026: no release signed with it is accepted |
<!-- release-keys: end -->

Hardware tokens (YubiKey 5C NFC) replace the key file. The first
arrived on 7 December 2026 and signed its first release, 0.22.7.24, on
9 December; [SIGNING.md](../SIGNING.md) is the walkthrough for putting
a token to use.

The key file was the first stage. It protects a release against someone
who gets at the GitHub account, or a token for it, and nothing else. It
does not protect against code running as the maintainer on the build
machine, which can read the file. That is why it stops being accepted on
1 January 2027 without anyone having to remove it. A release signed
with a hardware token had to be out before that day, or the installer
would have refused the latest release from then on; 0.22.7.24 is that
release. **From 1 January 2027 the installer refuses the releases the
key file signed, 0.20.3.19 to 0.20.3.21.**

A token's key cannot be read off the token. Each signature needs the
token, its PIN, which the token itself checks, and a touch.

`allowed_signers` and `revoked_keys` in this directory are the lists.
`install.sh` carries the same lines inside itself, because it is fetched
alone. `freebsd/tools/release-key` writes the lists, the installer's
copy and the fingerprints in the documents together, and
`freebsd/tools/tests` fails if any of them differs.

Whoever can change this repository's main branch can change both the
installer and these lists. Signing does not help against that. Compare
the fingerprint above with the one in `SECURITY.md`, in the manual page
(`man beryllium`, installed with the package), and in the notes of each
release.

## Checking a release by hand

Download `RELEASE`, `RELEASE.sig` and the package from the release, and
`allowed_signers` from this directory. Then:

```sh
ssh-keygen -Y verify -f allowed_signers -I release@beryllium -n beryllium-release -s RELEASE.sig < RELEASE
```

It must print `Good "beryllium-release" signature for release@beryllium`
with a fingerprint from the table above (`ED25519-SK key` for a hardware
token). Then compare the package with
the line for it in `RELEASE`:

```sh
sha256 beryllium-FreeBSD-16-amd64.pkg
```

```sh
grep beryllium-FreeBSD-16-amd64.pkg RELEASE
```

The installer does the same without installing anything:

```sh
sh install.sh --verify-only
```

## Signing a release (maintainer)

[SIGNING.md](../SIGNING.md) is the walkthrough: setting up a token,
making its key, getting the installer to accept it, signing, and
retiring the key file.

`freebsd/tools/publish-release` signs with the key named by `--key FILE`
or `BERYLLIUM_RELEASE_KEY` (by default `~/.ssh/beryllium-release`) and
refuses to publish without a signature. It refuses before it signs if
that key is not in `allowed_signers`. Before it uploads anything it runs
this checkout's `install.sh --verify-only` on the files it made, and
after the upload it runs it again on what GitHub serves.

Nothing that runs unattended (a nightly test job, a build jail) runs as
a user that can read a key file, and a token is plugged in only to sign.

## Adding and withdrawing a key

```sh
freebsd/tools/release-key list
```

```sh
freebsd/tools/release-key add --name "YubiKey 5C NFC, token 1" ~/.ssh/beryllium-release-token1.pub
```

```sh
freebsd/tools/release-key withdraw SHA256:WqmnUvCQ
```

`add` takes a hardware token's public key and accepts it from the day
before, so that it holds in every time zone at once. `withdraw` moves a
key to `revoked_keys`: the installer then refuses every release signed
with it, the old ones too. Both write this directory's lists,
`install.sh` and the fingerprints in the documents, and neither reaches
a user before the commit is on the main branch.
