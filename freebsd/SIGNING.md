# Signing a release with a hardware token

This is the procedure for signing a Beryllium release with a YubiKey,
written on 7 December 2026, the day the first token arrived. It replaces
the four lines that stood under "When the hardware tokens arrive" in
[release-keys/README.md](release-keys/README.md).

Parts A to E were done with the first token: its key is on the main
branch since 8 December 2026, 0.22.7.24 was signed with it and
published on 9 December, and the key file was withdrawn the same day.
Users' installers now accept hardware tokens' keys and no others. Part
F, the second token, is the one part not recorded as done here. How far
each part was tried is said at the end, under
[What was run, and where](#what-was-run-and-where). Read that once.

## 1. What changes

Up to 0.20.3.21 `publish-release` signed with a key file,
`~/.ssh/beryllium-release`. A file can be copied by any program that
runs as you. That is why users' installers were to stop accepting that
key on 1 January 2027, and with it every release it signed. A release
signed with the token had to be out before that day. 0.22.7.24 was that
release, and the key file was withdrawn as soon as it was out
(part E): since 9 December 2026 the installer takes releases signed
with a token and no others.

With the token:

- The private key is made inside the YubiKey and cannot be read out of
  it. A small file on your disk tells the token which key to use. The
  file signs nothing without the token.
- Every signature needs three things: the token in a USB port, its PIN,
  and a touch of its gold contact. The token itself refuses to sign
  without the PIN.
- Users' installers have to know the new public key before they will
  take a release signed with it. They get the key list from
  `install.sh` on the main branch, so adding the key is a commit.

The parts, in order:

| Part | What | How often |
|---|---|---|
| A | Let your account use the token | once per machine |
| B | Set the PIN, make the key, try it | once per token |
| C | Add the key to the repository and merge | once per token |
| D | Sign and publish a release | every release |
| E | Withdraw the key file | once, after the first release from D. Done on 9 December 2026 |
| F | The second token | when it arrives |

Parts A to C take about half an hour. They can be done while the
release build is still being tested.

## 2. What you need

- The YubiKey 5C NFC.
- The build machine, FreeBSD 15 or later. This page was written for
  16.0-CURRENT. Its own OpenSSH can use the token; no other SSH is
  needed. Check:

  ```sh
  ssh -Q key | grep sk-ssh-ed25519
  ```

  Check: it prints `sk-ssh-ed25519@openssh.com` (and a second line that
  ends in `-cert-v01@openssh.com`).
- One package, for the tool that sets the PIN and shows what the token
  can do:

  ```sh
  doas pkg install -y libfido2
  ```

- Your clone in `~/Beryllium`, and the directory `~/beryllium-work`
  from [UPDATING.md](UPDATING.md) for scratch files.

Commands run from the top of the clone, as your normal user unless they
start with `doas`. Each step ends with a **Check**. If you see something
else, stop there and look under
[If something goes wrong](#if-something-goes-wrong).

## A. Let your account use the token

FreeBSD has had its own driver for these tokens, `u2f`, since 15.0. It
is meant to load by itself when a token is plugged in, and the device
it makes belongs to the group `u2f`. So the work is to be in that
group. The `u2f-devd` package that older instructions name is not
needed.

### Step A1: plug the token in and look for its device

```sh
ls -l /dev/u2f/
```

Check: one line like `crw-rw----  1 root u2f  ... 0`.

If the directory is not there, load the driver, pull the token out and
plug it in again:

```sh
doas kldload u2f
```

If that was needed, have it loaded at every boot:

```sh
doas sysrc kld_list+="u2f"
```

### Step A2: join the group

```sh
id -Gn | tr ' ' '\n' | grep -x u2f
```

If that prints `u2f`, you are in the group already. If it prints
nothing:

```sh
doas pw groupmod u2f -m "$(id -un)"
```

Then log out of your desktop session and in again. A new terminal is
not enough: the group is given at login.

Check: the `id` command above prints `u2f`.

### Step A3: see the token as your own user

```sh
fido2-token -L
```

Check: one line that names Yubico, like
`/dev/uhid0: vendor=0x1050, product=0x0407 (Yubico YubiKey OTP+FIDO+CCID)`.
The first word, up to the colon, is the token's device. Below it is
written `/dev/uhid0`; use what your machine printed.

## B. Set the PIN, make the key, try it

### Step B1: look at the token

```sh
fido2-token -I /dev/uhid0
```

Three lines matter:

| Line | Meaning |
|---|---|
| `algorithms:` holds `eddsa` | The token can make the kind of key used here |
| `options:` holds `noclientPin` | No PIN is set yet: do step B2 |
| `options:` holds `clientPin` | A PIN is set: skip step B2 and use that PIN |

### Step B2: set the PIN

```sh
fido2-token -S /dev/uhid0
```

It asks for the new PIN twice. Letters are allowed, so a short sentence
you will remember is better than four digits.

Know these three rules before you choose it:

- The PIN is the token's own. If you also use this token to sign in to
  web sites, they ask for the same PIN.
- After three wrong PINs the token has to be pulled out and plugged in
  again before it listens.
- After eight wrong PINs in a row the token locks. Only a reset opens
  it, and a reset destroys the release key. You would then start again
  at step B3 with a new key, and part C again. Write the PIN down and
  keep the paper somewhere that is not beside the token.

Check: `fido2-token -I /dev/uhid0` now shows `clientPin` in `options:`,
and a line `pin retries: 8`.

### Step B3: make the key

```sh
ssh-keygen -t ed25519-sk -O verify-required -O write-attestation="$HOME/.ssh/beryllium-release-token1.attestation" -C release@beryllium -f ~/.ssh/beryllium-release-token1
```

What each part is for:

| Part | Meaning |
|---|---|
| `-t ed25519-sk` | A key that lives on a token |
| `-O verify-required` | The token asks for the PIN at every signature, and refuses without it |
| `-O write-attestation=...` | Keeps the token's own statement that it made this key. It can only be had now. Keep the file; nothing uses it yet |
| `-C release@beryllium` | A label, the name releases are signed under |
| `-f ...-token1` | Where the two key files go |

What happens:

1. It says you may need to touch the token, and asks
   `Enter PIN for authenticator:`. Type the PIN.
2. The token blinks. Touch its gold contact.
3. It asks for a passphrase for the key file, twice. Press Enter both
   times. The file is useless without the token and the PIN, and a
   passphrase would be a third thing to type at every release.
4. It prints where the files are and the key's fingerprint, a line that
   starts with `SHA256:`.

Check:

```sh
ssh-keygen -lf ~/.ssh/beryllium-release-token1.pub
```

prints one line that ends in `(ED25519-SK)`. Its second word is the
fingerprint. Write it on the paper with the PIN. You compare against it
three times below.

You now have three files in `~/.ssh`:

| File | What it is | If it is lost |
|---|---|---|
| `beryllium-release-token1` | Tells the token which key to use. Not secret enough to sign with, but keep it to yourself | The token can no longer make this key's signatures. Start again at B3 |
| `beryllium-release-token1.pub` | The public key | It can be had again: `ssh-keygen -y -f ~/.ssh/beryllium-release-token1` |
| `beryllium-release-token1.attestation` | The token's statement about the key | It cannot be had again. Nothing depends on it |

### Step B4: copy the three files somewhere else

Copy them to a USB stick or another machine now. A disk failure on the
build machine would otherwise take the release key with it, with the
token still in your hand.

### Step B5: try a signature

Sign a scratch file. The name after `-n` keeps this trial apart from
real releases, which are signed under `beryllium-release`:

```sh
date > ~/beryllium-work/trial.txt
```

```sh
ssh-keygen -Y sign -f ~/.ssh/beryllium-release-token1 -n trial ~/beryllium-work/trial.txt
```

It asks `Enter PIN for ED25519-SK key:`, then prints
`Confirm user presence for key ED25519-SK SHA256:...` and the token
blinks. Touch it.

Check the signature, and see what the token recorded:

```sh
ssh-keygen -vv -Y check-novalidate -n trial -s ~/beryllium-work/trial.txt.sig < ~/beryllium-work/trial.txt 2>&1 | grep -e Good -e 'signature details'
```

Check: two lines.

```text
debug2: sig_verify: signature details: counter = 3, flags = 0x05
Good "trial" signature with ED25519-SK key SHA256:...
```

The fingerprint is the one on your paper. `flags = 0x05` is the token
saying that it was touched (1) and that the PIN was given (4). The
counter is any number.

Then pull the token out and run the `ssh-keygen -Y sign` command once
more. Check: it asks for the PIN and then fails. Nothing on the disk can
sign without the token.

## C. Add the key to the repository

A release key is named in several files, one of them `install.sh`
itself. A tool writes all of them so that they cannot disagree.

### Step C1: add the key on a branch

```sh
git checkout main && git pull && git checkout -b add-token1
```

```sh
freebsd/tools/release-key add --name "YubiKey 5C NFC, token 1" ~/.ssh/beryllium-release-token1.pub
```

Check: it prints `release-key: accepting ED25519-SK key SHA256:...`
with the fingerprint on your paper, and the files it wrote. The key is
accepted from the day before, so that it holds in every time zone at
once. Give it the `.pub` file: the tool refuses the other one.

### Step C2: look at what changed and run the tests

```sh
freebsd/tools/release-key list
```

Check: the new key under `Accepted:`, with any key that was there
before, and the last line
`install.sh and the documents agree with the lists.` (For the first
token the other key was the key file, which has been withdrawn since.
For the second it is the first token.)

```sh
git status --short
```

Check: these seven files and no others.

```text
 M README.md
 M SECURITY.md
 M freebsd/ports/www/beryllium/files/beryllium/man/beryllium.1
 M freebsd/release-keys/README.md
 M freebsd/release-keys/allowed_signers
 M install.sh
 M man/beryllium.1
```

```sh
python3 -W error::ResourceWarning -m unittest discover -s freebsd/tools/tests
```

Check: it ends with `OK`.

### Step C3: commit, push, merge

```sh
git add -u && git commit -m "Release keys: accept the first hardware token"
```

(`-u` takes the files that changed and nothing new. This step makes no
new file.)

Push the branch, open a pull request, and merge when CI passes. From
the merge on, a copy of `install.sh` fetched from the main branch
accepts both keys.

A package that is already built does not have to be built again for
a new key. `publish-release` compares a package's patches and versions
with the checkout, and this commit changes neither. The manual page
inside such a package names the keys of the day it was built; the
release notes name the key that signed.

Also put the token's fingerprint somewhere your GitHub login does not
reach, a page of your own for example. Whoever takes over the
repository can change the key list, and a fingerprint elsewhere is how
a careful user finds out.

## D. Sign and publish a release

This is step 13 of [UPDATING.md](UPDATING.md) with the token's key. Do
that step's checks first: the suite passes, the README is up to date,
FreeBSD's servers offer the package's libraries. The tag in the
commands below is the one of the release you are publishing: `v` and
the package's version.

### Step D1: be on the merged main

```sh
git checkout main && git pull && git submodule update --init
```

```sh
freebsd/tools/release-key list
```

Check: the token is under `Accepted:`.

### Step D2: rehearse

Plug the token in. `--dry-run` does everything except the upload: it
makes the release files, signs them with the token, and runs this
checkout's installer on them.

```sh
freebsd/tools/publish-release --dry-run --key ~/.ssh/beryllium-release-token1 v0.22.7.24 /usr/local/poudriere/data/packages/160amd64-default/All/beryllium-0*.pkg
```

It asks for the PIN and a touch, as in step B5.

`--key` names the key file of the token that is plugged in. Give the
file that belongs to that token: the tool cannot see which token is in
the port, and a PIN typed for another token's key may count against the
tries of the one that is plugged in. Without `--key` the tool looks in
`~/.ssh` for key files named `beryllium-release*` whose key the
installer accepts. If there is one, it signs with it and says so first. If there are two, as when both tokens' files lie there, it
lists them with their fingerprints and stops.

Check, in its output:

- `Signature verified: Good "beryllium-release" signature for release@beryllium with ED25519-SK key SHA256:...`
  with the fingerprint on your paper;
- `publish-release: release files in ..., signed with SHA256:...`, the
  same fingerprint;
- a last line that starts with `+ gh release create v0.22.7.24`.

Nothing was uploaded.

### Step D3: publish

The same command without `--dry-run`. It asks for the PIN and a touch
again, because it signs again:

```sh
freebsd/tools/publish-release --key ~/.ssh/beryllium-release-token1 v0.22.7.24 /usr/local/poudriere/data/packages/160amd64-default/All/beryllium-0*.pkg
```

Check: the last line is
`publish-release: v0.22.7.24 is published and verifies`. The tool has
by then fetched the release back from GitHub and run the installer's
checks on it.

### Step D4: check it as a user would

In an empty directory, with the installer as users get it:

```sh
mkdir -p ~/beryllium-work/as-user && cd ~/beryllium-work/as-user && fetch -o install.sh https://raw.githubusercontent.com/johnjanik/Beryllium/main/install.sh && sh install.sh --verify-only
```

Check: `Signature verified:` names `ED25519-SK key` and the fingerprint
on your paper, and the last line starts with `Verified:`.

### Step D5: put the token away

Pull it out. It is plugged in to sign and at no other time.

For later releases only part D is needed. `--key` can be left out
where `~/.ssh` holds one accepted key file (step D2). Where it holds
two, name the file each time, or put the token you sign with in your
shell's start file (`~/.profile` for sh):

```sh
export BERYLLIUM_RELEASE_KEY="$HOME/.ssh/beryllium-release-token1"
```

`--key` on the command line still wins over it, for the day the other
token signs.

## E. Withdraw the key file

Done on 9 December 2026, after step D4 had passed for 0.22.7.24. This
part is kept as the record of what was run, and as the pattern for
withdrawing any key.

It was done after step D4 and not before: until then the key file was
the only way back.

The key file would have stopped being accepted on 1 January 2027 by
itself. Withdrawing it did the same at once and for good: installers
fetched after the merge refuse every release it signed (0.20.3.19 to
0.20.3.21). A browser that is already installed is not touched.

```sh
git checkout main && git pull && git checkout -b withdraw-key-file
```

```sh
freebsd/tools/release-key withdraw SHA256:WqmnUvCQ
```

Check: it prints `withdrawing ED25519 key SHA256:WqmnUvCQ...` and
`Build machine key`. Then `freebsd/tools/release-key list` shows the
key under `Withdrawn:` and the token alone under `Accepted:`.
`git status --short` shows the seven files of step C2 and
`freebsd/release-keys/revoked_keys`.

Then the tests as in step C2, a commit with `git add -u` as in step C3,
push, merge.

The key file signs nothing that anyone accepts any more. If it is still
on the build machine, or in a copy made of it, delete it:

```sh
rm ~/.ssh/beryllium-release ~/.ssh/beryllium-release.pub
```

`publish-release` no longer looks for that file. Until 9 December 2026
it was what the tool signed with when no key was named; since then it
passes over any key file whose key is not on the list (step D2).

Check, after the merge and in the directory of step D4:

```sh
fetch -o install.sh https://raw.githubusercontent.com/johnjanik/Beryllium/main/install.sh && sh install.sh --verify-only
```

still ends with `Verified:`. A release the withdrawn key signed is
refused with `the signature on the release manifest does not verify`.
That was seen for 0.20.3.21 while it was still on GitHub. The releases
the key file signed were taken down the same day, so asking for one by
name (`--release v0.20.3.21`) now ends with
`no published Beryllium release found`.

## F. The second token

With one token there is no spare, and since part E there is no key
file to fall back on either. If the token is lost, breaks, or locks
after eight wrong PINs, no release can be signed until a new key has
been added by a commit, which needs a new token in your hand. The
installer and the list lose nothing by that; it costs days, and a
security update would wait for them.

When the second token arrives, do parts A3 to C with it, with `token2`
in place of `token1` in every file name and
`--name "YubiKey 5C NFC, token 2"`. Give it a PIN of its own. Then keep
it somewhere else. Either token can then sign a release.

Three things differ from the first time:

- Have the second token alone in a port while you make its key. With
  one token plugged in there is no question which one answers.
- In step B5 sign a new scratch file, `trial2.txt`, so that the first
  token's trial signature is not in the way. In part C the branch is
  `add-token2` and the commit message
  `Release keys: accept the second hardware token`.
- Afterwards the key files of both tokens are in `~/.ssh`, and
  `publish-release` asks which to use when none is named (step D2).
  Name the file each time, set `BERYLLIUM_RELEASE_KEY` to the token
  you sign with (step D5), or keep the spare's three files with the
  spare and off the build machine.

If a token is lost or you think someone else has had it:

```sh
freebsd/tools/release-key withdraw SHA256:THE-LOST-TOKENS-FINGERPRINT
```

and commit and merge the same day. The tool refuses to withdraw the
last key, so the other token has to be on the list first.

## If something goes wrong

| What you see | What it means | Do |
|---|---|---|
| `ls /dev/u2f/` says no such file | The driver is not loaded, or the token was plugged in before it was | `doas kldload u2f`, then pull the token out and plug it in again |
| `fido2-token -L` prints nothing, `/dev/u2f/0` is there | Your login session is not in the group `u2f` | Step A2, and log out and in |
| `pw` says the group `u2f` is unknown | The system's group file is older than the driver | `doas pw groupadd u2f -g 116`, then step A2 again |
| `ssh-keygen` says `Key enrollment failed: device not found` | It cannot reach the token | Steps A1 to A3 |
| `Key enrollment failed: requested feature not supported` | The token cannot make this kind of key | Step B1: `eddsa` must be in `algorithms:` |
| `Key enrollment failed: invalid format` | What `ssh-keygen` says for everything else the token refused. Most often: no PIN is set, or the touch came too late | Step B1: `clientPin` must be in `options:`. Run the command again and touch when it blinks. `ssh-keygen -vvv` with the same arguments shows the token's own error |
| `PIN incorrect`, or signing fails with `incorrect passphrase supplied to decrypt private key` | The PIN was wrong. Each try counts against the eight | Stop and think before the next try. `fido2-token -I /dev/uhid0` shows `pin retries:` |
| The token no longer answers after three wrong PINs | The token wants to be plugged in again | Pull it out and plug it in |
| `pin retries: 0` | The token is locked | `fido2-token -R /dev/uhid0`, in the first seconds after plugging it in, resets it. That destroys the release key and every web site login kept on the token. Then B2, B3 and part C with the new key, and withdraw the old one |
| `release-key add` says the file `is the private half` | You gave the file without `.pub` | Give the `.pub` file |
| `publish-release` says `2 key files in ... hold a key that users' installers accept` | Both tokens' key files are in `~/.ssh` and none was named | Run it again with `--key` and the file of the token that is plugged in |
| `publish-release` says `no key was named` | No key file named `beryllium-release*` in `~/.ssh` has a key on the list | `--key FILE` if the file is elsewhere. If the key is not on the list yet, part C |
| `publish-release` says the key `is not in freebsd/release-keys/allowed_signers` | Part C is not merged, or this checkout is older than the merge | Step D1 |
| `publish-release` says `install.sh does not accept the signed release` | The key is listed and the installer still refuses: a first day in the future, or a withdrawn key | `freebsd/tools/release-key list` shows each key's dates |
| `sh install.sh --verify-only` refuses the new release on another machine | That copy of `install.sh` is older than the merge of part C | Fetch `install.sh` again |
| The token blinks and nothing happens | It is waiting for the touch | Touch the gold contact. It gives up after some seconds; run the command again |

## The short list

For when you have done this before.

1. Token in. `ls -l /dev/u2f/`, `id -Gn`, `fido2-token -L`.
2. New token only: `fido2-token -S DEVICE`, then
   `ssh-keygen -t ed25519-sk -O verify-required -O write-attestation=... -C release@beryllium -f ~/.ssh/beryllium-release-tokenN`,
   copy the three files elsewhere, trial signature.
3. New token only: `freebsd/tools/release-key add --name "..." FILE.pub`,
   tests, commit, merge.
4. `freebsd/tools/publish-release --dry-run --key ~/.ssh/beryllium-release-token1 TAG PACKAGE`,
   then without `--dry-run`.
5. `sh install.sh --verify-only` with a fresh `install.sh`.
6. Token out.

## What was run, and where

So that you know how much to trust each part of this page.

- **Part C, and the installer's side of D and E,** were run on 7
  December 2026 on Linux with a stand-in for the token: a key of the
  token's type, held by `openssl`, whose public key and signatures are
  put together the way OpenSSH documents them
  (`freebsd/tools/tests/softtoken.py`). The real `ssh-keygen` takes them
  for a token's. With it, `release-key add` and `withdraw` were run on
  a copy of this repository, and the repository's own `install.sh` then
  accepted a release signed by the stand-in, refused one signed by
  another, and refused the stand-in's after its key was withdrawn.
  `publish-release --dry-run` was run with the stand-in answering for
  the token: it refused the key before it was on the list, and after
  that printed the three lines step D2 names. These runs are tests now
  and run in CI.
- **The check of step B5** (`flags = 0x05`) was run the same way.
  OpenSSH also calls a signature good whose flags say that nobody
  touched the token. So the installer cannot tell, and does not need
  to: a signature cannot be made without the token at all, and the
  token is what insists on the PIN and the touch.
- **Read in source, not run:** parts A and B. The driver, its device
  and its group are from FreeBSD's source tree as it was on 7 December
  2026 (`sys/dev/hid/u2f.c`, `etc/group`). The prompts and options of
  `ssh-keygen` are from the OpenSSH in that tree (10.6p2), and those of
  `fido2-token` from libfido2 1.16. That the token refuses to sign
  without the PIN is OpenSSH asking for it when the key is made
  (`sk-usbhid.c`, the credential protection it sets for
  `verify-required`).
- **Not run by the author:** every command with a YubiKey in it, every
  command on FreeBSD, and `publish-release` signing with a token's key
  file. Its signing line is the same for a key file, which is how every
  release before 0.22.7.24 was signed. The PIN rules in step B2 are those of the
  FIDO2 standard; `fido2-token -I` shows your token's own numbers.

- **8 December 2026, the first time through, on the build machine:**
  steps C1 and C2 with a real token's key. `release-key add` changed
  the seven files step C2 lists. The unit tests then failed 18 times,
  and none of the 18 was about the key. Four were this page's own
  tests: they added a stand-in key under the name step C1 gives the
  real one, to a copy of the repository's list that now held it. The
  other fourteen were older tests that had only ever run on CI's
  machine and took their answers from the machine they ran on: the
  installed Beryllium's version, a ports tree in `/usr/ports`, a cache
  directory that was already there, and how FreeBSD's terminals drop
  unread output. All were corrected the same day, and CI now runs the
  first kind against a stand-in for an installed build
  (`freebsd/tools/tests/test_machine.py`). `git status` also showed the
  port's `work` directory, which the repository now ignores.
- **The same day, after the corrections:** the tests passed on the
  build machine (728 run, 38 skipped, 35 of those because GNU patch is
  not installed there, which only the patch tools of
  [UPDATING.md](UPDATING.md) need). The key was committed and merged.
  The main branch accepts the token's key,
  `SHA256:bNW/rhVdAwEqBmetjxyR9PUuGoscxCt+xWqMiKMOKs8`, from 7 December
  2026, and `release-key list` finds every copy in agreement. That the
  key is of the token's type, made for `ssh:`, is what the tool checked
  when it took it. Whether each step of parts A and B went exactly as
  written is not recorded here.

- **9 December 2026, part D:** 0.22.7.24 was signed with the token and
  published. As GitHub serves it, `ssh-keygen` reports a good signature
  with the ED25519-SK key `SHA256:bNW/rhVdAwEqBmetjxyR9PUuGoscxCt+xWqMiKMOKs8`,
  with `flags = 0x05` (touched, PIN given), and the repository's
  installer accepts the release. Whether the rehearsal of step D2 was
  made, and whether any step differed from the page, is not recorded
  here.
- **The same day, part E:** the key file's key was withdrawn and the
  change merged, within the hour after the release was published. It
  changed the seven files of step C2 and `revoked_keys`. On the main
  branch `release-key list` shows the token's key alone under
  `Accepted:` and the `Build machine key` under `Withdrawn:`, and finds
  every copy in agreement. The main branch's `install.sh` was then run
  on Linux, with stand-ins for `pkg` and `fetch`, on the files GitHub
  serves: it verifies 0.22.7.24, and refuses 0.20.3.21 with
  `the signature on the release manifest does not verify`. Whether the
  key file itself was deleted from the build machine is not recorded
  here.
- **Later that day:** the owner took the last two older releases,
  0.20.3.20 and 0.20.3.21, down from GitHub as well, so 0.22.7.24 is
  the one release there. `publish-release` was changed to find the
  accepted key file by itself (step D2). And part F was rehearsed on
  Linux with a stand-in for a second token: `release-key add` changed
  the seven files of step C2, `release-key list` showed two keys under
  `Accepted:`, and the unit tests and the repository's checks passed.
  The steps with the real token are the owner's.

Where a step does not go as written, correct the page in the same pull
request.
