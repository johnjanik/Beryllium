# Building Beryllium with Poudriere

`www/beryllium` is a Poudriere overlay port. It builds Beryllium from
Google's official Chromium `-lite` tarball, the imported FreeBSD patch set
(`files/patch-*`), Helium's patch series and tools (fetched at the commit the
`helium` submodule pins), and Beryllium's own patches (`files/beryllium/`).
`www/beryllium-devel` is the same build under a separate package name.

Status: **builds and runs** up to 0.20.3.22. The 16.0-CURRENT build of
3 November 2026 was the first release, v0.20.3.1-1, which like every
release before 0.22.7.24 is no longer on GitHub; what works and what is
tested is in `plan/13-FEATURE-MATRIX.md`.

The port is at **0.22.7.24**: Helium 0.22.7 on Chromium 158.0.8127.107,
the security update, built and tested on 9 December 2026. Its
predecessor 0.22.7.23, the same without one patch, was built on 7
December and tested on 8 December. Steps 8 and 9 below have a part that
applies to this update only, and "What to expect from the first builds"
at the end says what the first builds showed.

`install.sh --build` at the top of the repository runs the steps below
for you (with `--dry-run` to see them first). Follow them by hand to
understand or adjust the setup.

## How to read the steps

- **Where:** every command runs from the top of your clone,
  `~/Beryllium`, unless the step says otherwise. Repository paths such as
  `freebsd/tools/sync-port` are relative to it.
- **Who:** steps marked *you* run as your normal user. Steps marked *root*
  need root; they are written with `doas`. Use `sudo` instead if that is
  what you have set up, or run them from a root shell (then type the path
  to your clone instead of `$HOME`).
- **Check:** each step ends with what you should see. If you see something
  else, stop there and send the output.

## Requirements

- amd64, 16 GB RAM or more (128 GB is comfortable), about 100 GB free disk,
  1.5 million free inodes.
- A ports tree in `/usr/ports` (a git checkout of the FreeBSD ports `main`
  branch is fine).

## One-time setup

### Step 1 (you): get the current code

```sh
cd ~/Beryllium
```

```sh
git checkout main && git pull && git submodule update --init
```

Check: `git -C helium describe --tags` prints `0.22.7`.

### Step 2 (root): host tools

```sh
doas pkg install -y poudriere git python3
```

Check: `poudriere version` prints 3.4 or newer, and `python3 --version`
prints a version.

### Step 3 (you): the port is in sync with the repository

```sh
freebsd/tools/sync-port --check
```

Check: `sync-port: port inputs are up to date`.

### Step 4 (root): Poudriere configuration

Find out whether the machine uses ZFS and what the pool is called:

```sh
zpool list -H -o name
```

Then edit `/usr/local/etc/poudriere.conf` (as root) so it contains these
lines. Use the pool name printed above for `ZPOOL`; if the command printed
nothing or failed, use `NO_ZFS=yes` instead of the `ZPOOL` line.

```sh
ZPOOL=zroot
BASEFS=/usr/local/poudriere
DISTFILES_CACHE=/usr/ports/distfiles
USE_TMPFS=no
ALLOW_MAKE_JOBS=yes
MAX_EXECUTION_TIME=172800
NOHANG_TIME=28800
```

`USE_TMPFS=no` because the build tree is tens of GB. The two time limits
allow a long first build.

Create the distfiles directory if it does not exist:

```sh
doas mkdir -p /usr/ports/distfiles
```

Check: `grep -E '^(ZPOOL|NO_ZFS|BASEFS|DISTFILES_CACHE|USE_TMPFS|ALLOW_MAKE_JOBS)' /usr/local/etc/poudriere.conf`
shows your values.

### Step 5 (root): a build jail

Build in a jail with the **same FreeBSD major version as the machine you
will install on**: `pkg` refuses a package built for another major version
("wrong architecture: FreeBSD:15:amd64 instead of FreeBSD:16:amd64").
Create the jail that matches your machine; you can have both.

**16-CURRENT machine** (the project's build host). This downloads a recent
16.0-CURRENT snapshot of the base system:

```sh
doas poudriere jail -c -j 160amd64 -v 16.0-CURRENT -a amd64
```

A jail must not be newer than the running kernel. Compare the two numbers
these print; the first (the jail) must not be larger than the second (your
kernel):

```sh
grep -m1 '^#define __FreeBSD_version' /usr/local/poudriere/jails/160amd64/usr/include/sys/param.h
```

```sh
uname -K
```

If the jail is newer, update the machine to a current 16.0-CURRENT first,
or delete the jail (`doas poudriere jail -d -j 160amd64`) and build it from
the machine's own sources instead (about an hour):
`doas poudriere jail -c -j 160amd64 -b -m src=/usr/src -v 16.0-CURRENT`.

**FreeBSD 15.x machine** (the release target):

```sh
doas poudriere jail -c -j 151amd64 -v 15.1-RELEASE -a amd64
```

Check: `doas poudriere jail -l` lists the jail you created. The steps below
show both jails; use the one that matches your machine.

### Step 6 (root): the ports tree

Reuse your existing `/usr/ports` checkout:

```sh
doas poudriere ports -c -p default -m null -M /usr/ports
```

Check: `doas poudriere ports -l` lists `default` with method `null`.

### Step 7 (root): the Beryllium overlay

`$HOME` is expanded by your shell before `doas` runs, so this points at your
clone:

```sh
doas poudriere ports -c -p beryllium -m null -M "$HOME/Beryllium/freebsd/ports"
```

Check: `doas poudriere ports -l` now also lists `beryllium`.

## Before each build

### Step 8 (you): the port is still in sync

Repeat step 3 after every `git pull`:

```sh
freebsd/tools/sync-port --check
```

After a Chromium update, also bring `/usr/ports` up to date. The port is
derived from FreeBSD's `www/chromium` at a ports commit of that week
(for 0.22.7.23 and 0.22.7.24: `e4a0447f`, 5 December 2026) and expects the build
dependencies of that tree. With an older tree Poudriere finds the
official packages newer than its ports, and compiles the dependencies
itself or fails on one.

```sh
doas git -C /usr/ports pull
```

### Step 9 (root, then you): only after a Helium update

Moving Beryllium to a new Helium and Chromium release is a procedure of
its own, [../UPDATING.md](../UPDATING.md). This step is what the build
machine needs after such a move, and for Helium 0.22.7 in particular.

After the `helium` submodule moves to a new Helium release, the
distfiles change: a new Chromium tarball, a new Helium source archive,
and whatever else Helium and FreeBSD's port pinned anew. `distinfo` has
to hold a checksum for each. This step downloads them all (about 1.2 GB
for Helium 0.22.7, mostly the Chromium tarball) into the cache Poudriere
uses, and checks them.

**For Helium 0.22.7 `distinfo` is already written, and one line of it is
unconfirmed.** Every checksum in it was taken from a file that was
downloaded and hashed, or from FreeBSD's own `distinfo`, except the
Helium source archive (`imputnet-helium-9182fe6c...`): the place this
update was prepared in could not download it. Its checksum was computed
from the tagged commit, the way GitHub makes the archive. The same
computation gives the pinned checksum of the 0.20.3 archive exactly, so
it should be right. The fetch decides.

Fetch everything and check it against `distinfo`, changing nothing:

```sh
doas make -C freebsd/ports/www/beryllium PORTSDIR=/usr/ports DISTDIR=/usr/ports/distfiles checksum
```

Check: it ends without a `Checksum mismatch` line. Then skip to step 10.

If the only mismatch is the `imputnet-helium-...` archive, GitHub's
archive is not byte for byte the one computed. Compare its contents with
the submodule before trusting it:

```sh
mkdir -p /tmp/helium-archive && tar -xzf /usr/ports/distfiles/imputnet-helium-9182fe6c33ea1a8d6cd6e2ee698579e626889ddc_GH0.tar.gz -C /tmp/helium-archive
```

```sh
diff -r -x .git /tmp/helium-archive/helium-9182fe6c33ea1a8d6cd6e2ee698579e626889ddc helium && echo same contents
```

If that prints `same contents`, record the checksum of the archive as
fetched:

```sh
doas make -C freebsd/ports/www/beryllium PORTSDIR=/usr/ports DISTDIR=/usr/ports/distfiles makesum
```

`makesum` rewrote `distinfo` as root; give it back to yourself:

```sh
doas chown "$(id -un)" freebsd/ports/www/beryllium/distinfo
```

Then check that only the Helium lines and the timestamp changed:

```sh
git diff freebsd/ports/www/beryllium/distinfo
```

Check: the diff changes only the two `imputnet-helium-...` lines (SHA256
and SIZE) and `TIMESTAMP`. A mismatch on any other file, or any other
changed line, means a downloaded file differs from what was pinned: stop
and send the output. The Chromium tarball's line must stay
`660ab903396da3b8fbcbf3a19cc14843ba50925aeb4a2ec9d7d0885cfa94d6a6`
(Google's published hash for `chromium-158.0.8127.107-lite.tar.xz`).

## Build

### Step 10 (root): build

16-CURRENT machine:

```sh
doas poudriere bulk -j 160amd64 -p default -O beryllium -b latest www/beryllium
```

FreeBSD 15.x machine:

```sh
doas poudriere bulk -j 151amd64 -p default -O beryllium -b latest www/beryllium
```

`-b latest` takes every dependency from the official `latest` package
repository, so only Beryllium itself is compiled. Expect several hours.

Check: the summary at the end says `Built: 1` (success) or `Failed: 1`.

Poudriere keeps one log directory per run; `latest` always points at the
current or most recent one. Progress of a running build (the newest
`[NN% step/total]` line; for the 15.x jail, write `151amd64` for
`160amd64`):

```sh
doas tail -1 /usr/local/poudriere/data/logs/bulk/160amd64-default/latest/logs/beryllium-0*.log
```

`doas poudriere status` summarises the running build. If the build failed,
send that log file, or the part from the first `Error`, `FAILED` or `***`
line back to the start of that build phase (the phases are marked
`=======<phase: ...>`).

### Step 11 (root): install and run

16-CURRENT machine:

```sh
doas pkg add /usr/local/poudriere/data/packages/160amd64-default/All/beryllium-0*.pkg
```

FreeBSD 15.x machine:

```sh
doas pkg add /usr/local/poudriere/data/packages/151amd64-default/All/beryllium-0*.pkg
```

Then, as you:

```sh
beryllium
```

**If `pkg` answers `Missing shlib NAME required by beryllium`.** One of
Beryllium's dependencies is installed on this machine in an older version
than the one the build used. `pkg add` installs the dependencies that are
absent and leaves the ones that are present as they are, and from version
2.7 it refuses a package whose libraries no installed package provides.
(First seen on 7 December 2026: FreeBSD's ports had moved sndio from
1.10.0 to 1.11.0 four days earlier, the first change to it in two years,
and the package needed `libsndio.so.9.0`.)

The version the build used is in the same directory as the package,
whether Poudriere fetched it or built it. Find it (write the library's
name in place of `libsndio.so.9.0`, and `151amd64` for `160amd64` on a
15.x machine):

```sh
for f in /usr/local/poudriere/data/packages/160amd64-default/All/*.pkg; do pkg query -F "$f" '%b' | grep -qxF libsndio.so.9.0 && echo "$f"; done
```

Install the file it prints, then Beryllium's package again:

```sh
doas pkg add /usr/local/poudriere/data/packages/160amd64-default/All/sndio-1.11.0.pkg
```

`pkg add` stops at the first library it misses. This lists all of them at
once, and prints nothing when none is missing:

```sh
for l in $(pkg query -F /usr/local/poudriere/data/packages/160amd64-default/All/beryllium-0*.pkg '%B'); do [ -e /lib/$l ] || [ -e /usr/lib/$l ] || [ -n "$(pkg shlib -qP "$l")" ] || echo "$l"; done
```

Other programs on the machine that use the older library are not changed
by this. `doas pkg upgrade` brings them and every other package up to
date, once FreeBSD's package servers have the new version (they follow the
ports tree by some days). `sh install.sh --build` does the steps above by
itself. Before a release, see also step 13 of [UPDATING.md](../UPDATING.md):
a package that needs a library FreeBSD's servers do not have yet cannot be
installed by anyone else.

Beryllium uses `~/.config/beryllium` and `/usr/local/share/beryllium`, so it
does not touch a stock `chromium` installation or its profile.

### Testing a 15.x package on a 16-CURRENT machine

For release testing only; for everyday use, build in the 16-CURRENT jail.
Programs built for 15.x run on 16-CURRENT, but `pkg` needs to be told to
accept the package, and its dependencies should come from your machine's
own (16) repository rather than from Poudriere's 15.x copies.

As root, install the dependencies from the 16 repository:

```sh
doas pkg install -y $(pkg query -F /usr/local/poudriere/data/packages/151amd64-default/All/beryllium-0*.pkg '%dn')
```

Then the package, accepting the 15.x ABI and OS version for this one
command (`OSVERSION` is the 15.1 value; without it `pkg` guesses 1500000 and
then asks whether to ignore the mismatch):

```sh
doas pkg -o ABI=FreeBSD:15:amd64 -o OSVERSION=1501000 add /usr/local/poudriere/data/packages/151amd64-default/All/beryllium-0*.pkg
```

`pkg` may also print "Major OS version upgrade detected. Running pkg
bootstrap -f recommended". That is a side effect of the override; do not
run `pkg bootstrap -f` for it.

Check that every library is found (no output means all are):

```sh
ldd /usr/local/share/beryllium/beryllium | grep 'not found'
```

If a FreeBSD base library is reported missing, `doas pkg install
compat15x-amd64` provides the 15.x versions.

## Faster test builds with a compiler cache

Every Poudriere build starts from a clean tree and compiles all of Chromium
again, about 55,000 steps, even when one patch changed. A compiler cache
(`devel/ccache`) keeps what the compiler produced; the next build runs the
compiler only for files whose source, headers, flags or compiler changed.
The installer sets it up when asked:

```sh
sh install.sh --build --ccache
```

**The first build with a cache is slower, not faster.** It compiles every
file as usual and stores each result as well. The saving comes with the
second build, and only for files whose inputs did not change. The first
use, build 0.20.3.21 on 15 November 2026, took longer than a build
without the cache (the owner's observation; the times were not
recorded), and because that build compiled at the first attempt there
was no second one to gain from. So the cache pays when a build is
expected to be repeated with small changes, and costs when it is not.
How much a second build saves has still not been measured.

**For test builds only.** A release is a clean build: every object file in
it came from the compiler during that build (plan/04). After a test
build that passes, the release is built again without the cache:
`sh install.sh --build`. It builds the same version, because the version
comes from `revision.txt`, and Poudriere builds it because the release's
package directory does not have that version yet. The two kinds of
build are kept apart in three ways:

- The cache belongs to its own Poudriere build set, `ccache`. Only a build
  started with `-z ccache` reads `ccache-poudriere.conf`; a build without
  it, such as step 10, uses no cache.
- The set has its own packages and logs, in
  `/usr/local/poudriere/data/packages/160amd64-default-ccache/` and
  `.../logs/bulk/160amd64-default-ccache/`. The path in "Publishing a
  release" below never names a cached build.
- The package says how it was built: `compiler_cache` in its
  `BUILD-MANIFEST.json` is `ccache` instead of `none`, and
  `freebsd/tools/publish-release` refuses such a package.

The same by hand, as root (the build runs as `nobody` unless
`poudriere.conf` says otherwise):

```sh
doas mkdir -p /usr/local/poudriere/ccache-beryllium
```

```sh
echo 'max_size = 30G' | doas tee /usr/local/poudriere/ccache-beryllium/ccache.conf
```

```sh
doas chown -R nobody:nobody /usr/local/poudriere/ccache-beryllium
```

```sh
printf 'CCACHE_DIR=/usr/local/poudriere/ccache-beryllium\nCCACHE_DIR_NON_ROOT_SAFE=yes\n' | doas tee -a /usr/local/etc/poudriere.d/ccache-poudriere.conf
```

```sh
doas poudriere bulk -j 160amd64 -p default -z ccache -O beryllium -b latest www/beryllium
```

`max_size` matters: ccache's own limit is 5 GB, less than one build of the
browser, so it would throw results away while the build is still running.
To move the cache, change `CCACHE_DIR` in `ccache-poudriere.conf`; the
installer uses the directory named there. To start again from nothing,
delete the directory and run the installer again.

What to expect:

- The first build with the cache takes as long as any build, and fills the
  cache. It also fetches the dependencies again, into the set's own package
  directory.
- Later builds skip the compiler for unchanged C and C++ files. They still
  run everything else: the code generators and scripts, the Rust compiler,
  the linker, and the extract, patch, configure, stage and package phases.
- A new `llvm` package makes every earlier result unusable, and a new
  Chromium version most of them; that build fills the cache again.

Check that it works, after the second build (`pkg install ccache` on the
build machine gives the same tool the jail uses):

```sh
CCACHE_DIR=/usr/local/poudriere/ccache-beryllium ccache -s
```

After a second build of the same source, `cache hit (direct)` should be
far larger than `cache miss`, and `unsupported compiler option` near zero.
The numbers add up over all builds. The installed package answers whether
a cache was used:

```sh
grep compiler_cache /usr/local/share/beryllium/BUILD-MANIFEST.json
```

State on 11 November 2026: written, not yet run on FreeBSD. Checked by
reading, against the source of Poudriere 3.4.8, the ports framework
(`Mk/bsd.ccache.mk`, `Mk/bsd.port.mk`) and ccache 3.7.12 with FreeBSD's
patch: Poudriere mounts the directory and sets `WITH_CCACHE_BUILD`; the
framework puts ccache's `cc` and `c++` ahead of the port's own links on
`PATH`, and ccache finds the port's clang behind them; none of the compiler
options in the 4,478 compile lines of the 2 November build log (the first
fifth of a build) is one ccache refuses to cache. How much time it saves
has not been measured.

## What to expect from the first builds

- **The first build of Chromium 158, 0.22.7.23, went through** (7
  December 2026). Two things came after the build:
  - *install*: `pkg add` refused the package with `Missing shlib
    libsndio.so.9.0`. The machine had an older sndio than the build
    used. Step 11 says what to do;
  - *test*: with the renderer lockdown on, fontconfig's start-up ran
    after the lockdown and was refused its files. One patch more
    (`security/beryllium-fonts-before-lockdown.patch`) made the tree
    0.22.7.24, which built on 9 December 2026 and passed the suite with
    and without the lockdown.

  Before that build every patch had been applied to the real
  158.0.8127.107 source outside a build: FreeBSD's 1,680 (two
  refreshed), Helium's 429 and Beryllium's 31, with no failure. Where a
  build of a new Chromium is most likely to stop, in the order the
  phases run:
  - *fetch or checksum*: the Helium archive's checksum (step 9), or a
    crate that crates.io no longer serves;
  - *patch*: a patch that GNU patch on FreeBSD treats differently from
    GNU patch on Linux, where the patches were applied. The log names
    the patch and the file;
  - *configure*: the Rust tool the port now builds before GN
    (`cc_bindings_from_rs`, 94 crates, taken over from `www/chromium`
    158). If the cargo step fails, the lines before the first `error` say
    whether it is a crate or the Rust version. Then GN itself: an
    argument Chromium 158 no longer knows is named in GN's message;
  - *build*: a compile error in a file Helium's or Beryllium's patches
    change. Helium's Linux patches now take effect on FreeBSD, so its
    code is built here in places where it was not before;
  - *stage*: a file the packing list names that the build no longer
    makes, or the reverse. `check-plist` names them.

  Whatever stops it, send the log from the first `Error`, `FAILED` or
  `***` line back to the start of that phase.
- **BSD patches against a newer point release.** The imported set is
  FreeBSD's for Chromium 158.0.8127.36; Beryllium builds 158.0.8127.107.
  All of it was applied to the .107 source and two patches were
  refreshed for it.
- **Helium patches against the `-lite` tarball.** Helium's patches and lists
  are made against Helium's own tarball. A patch that touches a file the
  `-lite` tarball lacks fails in `post-patch`; `tools/prune-existing` already
  handles absent pruning entries, and domain substitution skips absent
  files.
- **Packing list.** Helium adds components (for example the uBlock Origin
  fork) that may install files `pkg-plist` does not list yet. `stage-qa`
  and `check-plist` will name them.
- **Branding.** The build installs Beryllium's icons and logos from
  `branding/` (see `branding/README.md`); Helium's generic page favicons are
  kept.

## Publishing a release (maintainer)

`install.sh` installs packages from this repository's GitHub releases, and
fetches itself from the `main` branch. After a successful build, bring
`main` up to date and push it, then publish from the top of your clone on
`main`. The release names the current commit as the package's source, so
that commit must contain the port the package was built from; commits that
change only documentation since the build are fine.

```sh
freebsd/tools/publish-release --key ~/.ssh/beryllium-release-token1 v0.22.7.N /usr/local/poudriere/data/packages/160amd64-default/All/beryllium-0*.pkg
```

The release is signed with the hardware token whose key file `--key`
names (it asks for the token's PIN and a touch;
[SIGNING.md](../SIGNING.md) is the walkthrough), and nothing is
published without a signature. Without `--key` or
`BERYLLIUM_RELEASE_KEY` the tool takes the one key file in `~/.ssh`
named `beryllium-release*` whose key the installer accepts, and where
there are two it lists them and stops. Before uploading,
the tool runs this checkout's `install.sh --verify-only` on the files it
made; after uploading, it runs it again on what GitHub serves, and says
so if that fails. [freebsd/release-keys](../release-keys/README.md) has
the keys and the rules for them.

The packages must come from clean builds: one built with a compiler cache
(`--ccache`, above) is refused. Give it the packages from every jail you
built (for example the 151amd64 one too). It names each `beryllium-FreeBSD-<major>-amd64.pkg`, writes
the signed manifest `RELEASE`, `SHA256SUMS` and release notes that name the commit as the corresponding
source, and creates the release with the GitHub CLI (`pkg install gh`,
then `gh auth login` once). `--draft` creates it unpublished, and
`--dry-run` only prepares the files. Without `gh`, it leaves the files in
a directory to upload on the releases page.

Before building the next release, raise the number in `revision.txt` at
the top of the repository and run `freebsd/tools/sync-port`, which writes
it into the port as `BERYLLIUM_REVISION` (for example 0.20.3.3 becomes 0.20.3.4). The
new package then has a higher version and `pkg` treats it as an update.
