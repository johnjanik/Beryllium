# Updating Beryllium to a new Chromium security release

This is the procedure for bringing Beryllium up to date, written so that
the maintainer can do it alone. It was written on 7 December 2026, after
the update from Helium 0.20.3 to 0.22.7 (Chromium 156 to 158), and it
follows what that update needed. [plan/11](../plan/11-MAINTENANCE-AND-RELEASE.md)
section 9 is the record of that update. This page is the method.

How far it has been tried is said at the end, under
[What was run, and where](#what-was-run-and-where). Read that once.

## 1. What a security update is

Every security fix in Beryllium comes from Chromium. Google publishes
the fixes as a new Chromium version, about once a week. Helium and
ungoogled-chromium write no security fixes of their own. Like every
project Beryllium builds on, they move their patches to the new version:

| Layer | What it is | Where it is here | Who moves it |
|---|---|---|---|
| Chromium | The browser, with the security fixes | a source archive the port downloads; the version is in `helium/chromium_version.txt` | Google |
| FreeBSD's patches | 1,680 patches that make Chromium build and run on FreeBSD | `freebsd/ports/www/beryllium/files/patch-*`, copied from FreeBSD's `www/chromium` port | FreeBSD's port maintainers |
| Helium's series | 429 patches and 305 source files: privacy, interface, no Google services | the `helium` submodule, pinned to a release tag | Helium |
| Beryllium's series | 32 patches: FreeBSD fixes, the sandbox work, names, privacy defaults | `patches/` | you |

(The counts are those of Helium 0.22.7, FreeBSD's port of 5 December
2026 and Beryllium 0.22.7.24.) ungoogled-chromium has no row because Beryllium takes nothing
from it directly. Its patches arrive inside Helium: 83 of the 429 patches in
Helium 0.22.7's series lie in `helium/patches/ungoogled-chromium/`, and
Helium keeps them working. An ungoogled-chromium release tells you two
things: that a Chromium version is out, and that its privacy patches
have been moved to it. Use it as a signal. No step below reads its
repository.

So "applying the security patches" means building a newer Chromium with
all four layers on it. That can be done when two things are true:

1. Helium has a release tag for that Chromium version.
2. FreeBSD's port is on the same Chromium major version (the first
   number, 158 in 158.0.8127.107).

When one of them is not true yet, see
[When an upstream is behind](#when-an-upstream-is-behind).

## 2. When to update

Look once a week, and whenever you hear of a Chrome security release.
Each of these takes a minute.

What Beryllium is on:

```sh
cat helium/chromium_version.txt
```

```sh
git -C helium describe --tags
```

What Chrome's stable channel is on (the first `"version"` is the current
one):

```sh
fetch -qo - 'https://versionhistory.googleapis.com/v1/chrome/platforms/linux/channels/stable/versions?pageSize=3'
```

What Helium's newest tags are, and which Chromium one of them is for
(write the tag in place of `0.22.7`):

```sh
git -C helium fetch --tags origin
```

```sh
git -C helium tag --sort=-creatordate | head -5
```

```sh
git -C helium show 0.22.7:chromium_version.txt
```

What FreeBSD's port is on:

```sh
doas git -C /usr/ports pull
```

```sh
make -C /usr/ports/www/chromium -V PORTVERSION
```

Then read what the Chrome release fixes:

- Chrome Releases, <https://chromereleases.googleblog.com/>, the posts
  named "Stable Channel Update for Desktop". Each lists its security
  fixes with a severity. A bug that is being used in attacks has the
  sentence "Google is aware that an exploit for CVE-... exists in the
  wild."
- CISA's catalogue of exploited bugs,
  <https://www.cisa.gov/known-exploited-vulnerabilities-catalog>. Search
  it for "Chromium".
- Helium's releases, <https://github.com/imputnet/helium/releases>, and
  ungoogled-chromium's tags,
  <https://github.com/ungoogled-software/ungoogled-chromium/tags> (named
  after the Chromium version).

What to do with what you find:

| You find | Do |
|---|---|
| Helium has a tag on a newer Chromium than Beryllium's, and Chrome's notes for the versions in between list security fixes | Update. The target is a package within 72 hours of Helium's tag (plan/11 section 1) |
| One of the missing fixes is for a bug used in attacks | The same day: [tell users](#telling-users-that-a-release-is-vulnerable) first, then update |
| Chrome is ahead and Helium has no tag for it yet | [When an upstream is behind](#when-an-upstream-is-behind) |
| Helium is ahead of FreeBSD's port by a major version | [When an upstream is behind](#when-an-upstream-is-behind) |
| Helium has a new tag on the same Chromium version | No security reason to update. Take it with the next one |

## 3. Two sizes of update

The steps are the same for both. In a small update most of them report
nothing to do.

- **Small: the same Chromium major.** For example 158.0.8127.88 to
  158.0.8127.107. Helium changes a few patches (8 files between 0.20.2
  and 0.20.3), FreeBSD's port changes little or nothing, and the tools
  do nearly all of it.
- **Large: a new Chromium major.** Helium changes most of its patches,
  FreeBSD's port changes hundreds of its own and sometimes how the port
  builds, and some of Beryllium's patches have to be rewritten by hand.
  The update of 5 December 2026 crossed two majors and had six pieces of
  hand work (plan/11 section 9). The first build may fail.

## 4. What you need

- Your clone in `~/Beryllium` on the build machine, set up as
  [the build guide](ports/README.md) describes (steps 1 to 7 there are
  done once).
- GNU patch. The tools below need it, and FreeBSD's own `patch` is a
  different program:

  ```sh
  doas pkg install -y patch
  ```

  Check: `gpatch --version` prints `GNU patch`.
- A directory for the tools' output, on a disk with 10 GB free. Do not
  use `/tmp` if it is a memory file system:

  ```sh
  mkdir -p ~/beryllium-work
  ```

Every command below runs from the top of the clone, `~/Beryllium`, as
your normal user unless it starts with `doas`. Each step ends with a
**Check**. If you see something else, stop there.

## 5. The update, step by step

### Step 1: start a branch and note where you are

```sh
git checkout main && git pull && git submodule update --init
```

```sh
git checkout -b update-helium
```

```sh
git -C helium describe --tags
```

```sh
head -2 freebsd/ports/www/beryllium/files/IMPORTED-FROM
```

Write down the Helium tag (called OLD below) and the `ports_commit`
(called OLDPORTS below). You need both later.

### Step 2: move the Helium pin

Use a tag that Helium's releases page lists as a release. Write it in
place of `0.22.7`:

```sh
git -C helium checkout 0.22.7
```

Check: `git -C helium describe --tags` prints the tag,
`cat helium/chromium_version.txt` prints the Chromium version you
expect, and `git status --short` shows ` M helium`.

Nothing inside `helium/` is ever edited. From here on the repository's
checks fail until the steps below are done. That is expected.

### Step 3: read what Helium changed

Write the two tags in place of OLD and NEW:

```sh
git -C helium diff --stat OLD NEW -- flags.gn deps.ini patches/series
```

```sh
git -C helium diff OLD NEW -- flags.gn deps.ini
```

```sh
git -C helium diff OLD NEW -- patches/series
```

Look for three things:

- **`flags.gn`**: build settings. A changed or removed line that has to
  do with Google services, telemetry, safe browsing or updates is a
  privacy question. Step 9's `gnargs-from-flags check` compares them
  with the recorded privacy keys, but read the change yourself.
- **`deps.ini`**: the other archives Helium's build downloads. A new
  version there changes `distinfo` in step 6. A new section is a new
  download that the port's `Makefile` has to learn.
- **`patches/series`**: new patches. A name that mentions a service, a
  server, sync, push, updates or crash reports deserves a read of the
  patch.

### Step 4: bring in FreeBSD's patch set

```sh
doas git -C /usr/ports pull
```

```sh
make -C /usr/ports/www/chromium -V PORTVERSION
```

Check: the first number is the same as in `helium/chromium_version.txt`.
The last number may be lower; step 7 deals with that. If the first
number is lower, stop and read
[When an upstream is behind](#when-an-upstream-is-behind).

```sh
freebsd/tools/import-bsd-patches import --ports /usr/ports
```

This replaces every `files/patch-*` with FreeBSD's and prints what
changed. From the update of 5 December 2026:

```text
imported 1680 patches from www/chromium at e4a0447fbcaa: 49 added, 539 changed, 65 removed; 223 on security-review paths
of those 223: 19 to read (9 new, 10 changed in what they do), 61 moved only, 143 unchanged
  new     patch-base_memory_reentrancy__guard.cc
  changed patch-chrome_app_chrome__main__delegate.cc
  ...
```

Keep the list of patches "to read" for step 8. If the port has not
changed since the last import, every count is 0 and the rest of this
step can be skipped.

FreeBSD's port is more than its patches. See what else its maintainers
changed since the last import (OLDPORTS from step 1):

```sh
git -C /usr/ports diff OLDPORTS HEAD -- www/chromium/Makefile www/chromium/Makefile.crates www/chromium/pkg-plist www/chromium/files/chrome.in
```

If git says it does not know OLDPORTS, your ports tree is a shallow
copy. Fetch that one commit and run the command again:

```sh
doas git -C /usr/ports fetch --depth 1 origin OLDPORTS
```

Carry each change over by hand:

| In FreeBSD's port | Goes into | How |
|---|---|---|
| `Makefile.crates` | `freebsd/ports/www/beryllium/Makefile.crates` | Copy the whole file |
| `Makefile`: dependencies (`BUILD_DEPENDS`, `LIB_DEPENDS`, `USES`), versions (`LLVM_DEFAULT`, `TSV`, `PULSEV`, the commits in `GH_TUPLE`), the `CARGO_` lines, and the commands in `pre-configure`, `do-configure` and `pre-build` | the same places in `freebsd/ports/www/beryllium/Makefile` | Make the same change. Leave alone what is Beryllium's: `MASTER_SITES`, `DISTFILES`, the Helium stages in `post-patch`, `GNARGS_CMD`, `do-install` |
| `Makefile`: `GN_ARGS` | `flags.freebsd.gn` | Its header says which keys are left out (the ones Helium sets, and the privacy keys) |
| `pkg-plist` | `freebsd/ports/www/beryllium/pkg-plist` | Add and remove the same files, with Beryllium's names |
| `files/chrome.in` | `freebsd/ports/www/beryllium/files/beryllium.in` | Make the same change if it applies |

Then bring the version and commit in the comment at the top of
Beryllium's `Makefile` and of `flags.freebsd.gn` up to date. In a small
update this diff is usually empty.

### Step 5: clear the refreshes Helium has overtaken

Some of Helium's patches do not apply on top of FreeBSD's. Beryllium
keeps corrected copies of those in `patches/helium-refresh/`. When
Helium changes one of the originals, the copy is out of date and must
go before a new one is made.

```sh
freebsd/tools/sync-port
```

If it prints `Beryllium refreshes of Helium patches need attention`,
remove the ones it lists:

```sh
freebsd/tools/sync-port | awk '/redo the refresh|no longer in Helium/ { sub(/:$/, "", $1); print "patches/helium-refresh/" $1 }' | xargs git rm -q
```

```sh
freebsd/tools/sync-port
```

Check: the last line is `sync-port: updated N file(s)`. This also wrote
the new versions into the port (`Makefile.helium`).

### Step 6: fetch the new sources and record their checksums

```sh
doas make -C freebsd/ports/www/beryllium PORTSDIR=/usr/ports DISTDIR=/usr/ports/distfiles makesum
```

This downloads every source archive the port names (about 1.2 GB, most
of it Chromium) and writes their checksums into `distinfo`, as root.
Give the file back to yourself and look at what changed:

```sh
doas chown "$(id -un)" freebsd/ports/www/beryllium/distinfo
```

```sh
git diff freebsd/ports/www/beryllium/distinfo
```

`makesum` records whatever it downloaded, so check the two archives
that matter against a second source.

Chromium, against the checksum Google publishes. The two lines must
show the same `sha256`:

```sh
fetch -qo - "https://commondatastorage.googleapis.com/chromium-browser-official/chromium-$(cat helium/chromium_version.txt)-lite.tar.xz.hashes" | grep sha256
```

```sh
grep "SHA256 (chromium-$(cat helium/chromium_version.txt)-lite" freebsd/ports/www/beryllium/distinfo
```

Helium, against the submodule, which you checked out from Helium's own
repository:

```sh
mkdir -p ~/beryllium-work/helium-archive && tar -xzf "/usr/ports/distfiles/imputnet-helium-$(git -C helium rev-parse HEAD)_GH0.tar.gz" -C ~/beryllium-work/helium-archive
```

```sh
diff -r -x .git "$HOME/beryllium-work/helium-archive/helium-$(git -C helium rev-parse HEAD)" helium && echo same contents
```

Check: the Chromium checksums agree, the second command prints
`same contents`, and every other changed line in the `distinfo` diff
belongs to something you saw change in step 3 or 4 (a dependency in
`deps.ini`, a crate). A changed checksum for a file whose version did
not change is a reason to stop.

### Step 7: rehearse the patch phase

The build applies FreeBSD's patches, then Helium's, then Beryllium's.
Two tools do the same on the files concerned, in about a minute and
without root, so a patch that fails is found now and not some way into
a build.

Unpack the Chromium source once for each Chromium version. It takes a
few minutes and 8.5 GB:

```sh
mkdir -p ~/beryllium-work/cache/$(cat helium/chromium_version.txt)
```

```sh
tar -xf "/usr/ports/distfiles/chromium-$(cat helium/chromium_version.txt)-lite.tar.xz" -C ~/beryllium-work/cache/$(cat helium/chromium_version.txt) --strip-components 1
```

(Without it the tools fetch single files from Google's server as they
need them. That works for a few files and is far too slow for all of
them. Older versions under `~/beryllium-work/cache/` can be deleted.)

**7a. Helium's patches on FreeBSD's.**

```sh
freebsd/tools/patch-conflicts --cache ~/beryllium-work/cache --write-refresh
```

From the update of 5 December 2026:

```text
patch-conflicts: 194 files, 542 sections applied, 16 refreshable by three-way merge, 2 need a hand merge, 1 fail without the BSD set
  REFRESH helium: ungoogled-chromium/disable-ai.patch on chrome/browser/chrome_browser_interface_binders.cc
          review: Helium deletes base lines 403-429, dropping a BSD edit inside them
  ...
  MANUAL  beryllium: platform/beryllium-paths-and-branding.patch on chrome/common/channel_info_posix.cc
  BROKEN  bsd: patch-chrome_browser_ui_actions_chrome__action__id.h on chrome/browser/ui/actions/chrome_action_id.h
  wrote patches/helium-refresh/helium/core/custom-keyboard-shortcuts.patch
  ...
```

| Line | Meaning | Do |
|---|---|---|
| `REFRESH helium` | A Helium patch that failed on FreeBSD's version of the file. The tool merged the two and wrote a corrected copy | Nothing, unless a `review:` line follows |
| `review:` | Helium deletes a block that FreeBSD had changed, and the merge let Helium win | Open the written file and check that deleting is right on FreeBSD too. So far it always was: Helium removed a feature whole |
| `MANUAL beryllium` | One of Beryllium's patches fails | Step 7c |
| `BROKEN bsd` | A FreeBSD patch does not apply to this Chromium version | Step 7c |
| `MANUAL helium` | The tool could not merge | [If something goes wrong](#if-something-goes-wrong) |
| `BROKEN helium` | A Helium patch fails even without FreeBSD's | [If something goes wrong](#if-something-goes-wrong) |

**7b. Everything, in the build's order.**

```sh
freebsd/tools/patch-workbench --cache ~/beryllium-work/cache --out ~/beryllium-work/all --bsd-set --series
```

It prints only what did not apply cleanly, then a summary. From the
same update, before any patch was rewritten:

```text
  FAILED stage 2: patch-chrome_browser_ui_actions_chrome__action__id.h
  FAILED stage 2: patch-ui_accessibility_ax__tree.cc
  FAILED Beryllium: platform/beryllium-paths-and-branding.patch (chrome/common/channel_info_posix.cc)
  FAILED Beryllium: platform/beryllium-paths-and-branding.patch (chrome/common/chrome_paths_linux.cc)
  FAILED Beryllium: privacy/beryllium-services-off-by-default.patch (chrome/browser/resources/settings/privacy_page/services_page.html)
  FAILED Beryllium: ui/beryllium-toolbar-buttons-zero-height.patch (chrome/browser/ui/views/toolbar/toolbar_view.cc)
patch-workbench: 1712 files, 2340 patch sections applied (2268 clean, 56 with an offset, 16 with fuzz), 6 failed
```

`stage 2` lines are FreeBSD's patches. After the summary it prints what
`patch` said about each failure. A file stops at its first failure, so
fix what is listed and run it again.

**7c. Rewrite each patch that failed.** One at a time, in the order
they were listed. The name is the FreeBSD patch's file name, or the
Beryllium patch as `patches/series` names it. Use a new output
directory for each:

```sh
freebsd/tools/patch-workbench --cache ~/beryllium-work/cache --out ~/beryllium-work/p1 --refresh platform/beryllium-paths-and-branding.patch
```

It makes two copies of the patch's files:

- `~/beryllium-work/p1/tree`: the files exactly as the patch will meet
  them in the build. Do not edit these.
- `~/beryllium-work/p1/new`: the same files with every part of the
  patch that still applies already applied. Each part that did not
  apply is in a `.rej` file beside the file it was meant for.

For each `.rej` file the tool lists:

1. Read it. Lines starting with `-` are what the patch removes, `+`
   what it adds, the others are the lines it expected around them.
2. Open the file beside it (the same name without `.rej`), find where
   that code is now, and make the same change by hand.
3. Delete the `.rej` file.

Then write the patch:

```sh
freebsd/tools/patch-workbench --cache ~/beryllium-work/cache --out ~/beryllium-work/p1 --write platform/beryllium-paths-and-branding.patch
```

It replaces the patch with the difference between `tree` and `new` and
keeps the patch's header. For a Beryllium patch, bring the header's
`Refreshed against:` line up to date. For a FreeBSD patch it also notes
in `files/IMPORTED-FROM` that this patch is no longer FreeBSD's text;
FreeBSD's own version replaces it at the next import.

Three cases need a decision from you:

- **The code the patch changes is gone.** Find out why before you
  decide. In the last update Helium had made the same fix itself
  (`ui/beryllium-toolbar-buttons-zero-height.patch`), so the patch was
  dropped: its line removed from `patches/series`, the file removed
  with `git rm`, and its row in `plan/feature-matrix.toml` pointed at
  Helium's patch. If the code only moved to another file, the patch
  has to follow it there (next case).
- **The patch has to change a file it did not change before.** Give
  that file's path after the patch's name in the `--refresh` command.
  It is then in `tree` and `new` like the others.
- **An earlier patch fails on the same files.** The tool says so and
  stops. Rewrite the earlier one first.

**7d.** Run 7a and 7b again until 7b ends with `0 failed`.

**7e. Read the `[fuzz]` lines of the last run.** Fuzz means a patch
applied although a line it expected nearby had changed. In the last
update ten Helium patches applied with fuzz and all were harmless:
FreeBSD had added `|| BUILDFLAG(IS_BSD)` to a neighbouring line. For
each, open the file under
`~/beryllium-work/all/tree/` and check that the patch's change sits
where it should.

### Step 8: read what no tool can check

A patch that applies is not yet a patch that is right. This step is
reading, and it is where the last update's real problems were found.

- **FreeBSD's security patches.** For each patch step 4 listed as
  `changed`, see what changed:

  ```sh
  git diff HEAD -- freebsd/ports/www/beryllium/files/patch-chrome_app_chrome__main__delegate.cc
  ```

  Read each `new` one whole. They touch how processes start, what they
  share and what they may open. Ask one question of each: does this
  change something one of Beryllium's `patches/security/` patches
  relies on? `freebsd/PATCH-MATRIX.md` (step 10) lists the files that
  FreeBSD's patches and Beryllium's both change. Record what you read
  in `freebsd/ports/www/beryllium/bsd-patch-reviews.json`, in the form
  its first line describes.
- **Patches that only add code.** Such a patch applies whatever
  happened to the code it calls. In the last update
  `privacy/beryllium-noise-webgl-readpixels.patch` applied cleanly and
  called two functions Helium had removed. For each Beryllium patch,
  look at the files it touches under `~/beryllium-work/all/tree/` and
  check that the functions and names its added lines use are still
  there. `grep -rn NAME ~/beryllium-work/cache/VERSION/` finds a
  Chromium name, `grep -rn NAME helium/chromium helium/patches` a
  Helium one. The compiler is the last judge: a missing name stops the
  build at that file and the error names it.
- **Anything in step 3 that looked like a new service.** Read the
  patch or the file. Step 9's tests catch a new server address and a
  new use of Helium's name, and they only know the places they were
  taught.

### Step 9: copy to the port and run the checks

```sh
freebsd/tools/sync-port
```

```sh
python3 -W error::ResourceWarning -m unittest discover -s freebsd/tools/tests
```

```sh
freebsd/tools/gnargs-from-flags check
```

```sh
freebsd/tools/helium-linux-conditions
```

```sh
freebsd/tools/helium-bsd-crashpad-calls
```

```sh
freebsd/tools/feature-matrix --check
```

After an update some of them fail, and each failure is a finding about
the new Helium. Do not make a check pass by editing its list before you
have read what it found.

| Check | What a failure means after an update | What to do |
|---|---|---|
| `gnargs-from-flags check` | Helium's `flags.gn` now disagrees with a recorded privacy key, sets a key `flags.freebsd.gn` also sets, or no longer sets a key listed in `freebsd/gn-port-keys.json` | A privacy key: stop and understand why Helium changed it. A duplicate: remove it from `flags.freebsd.gn`, or list it in `gn-port-keys.json` with the reason if the port must decide it. A stale port key: remove it from that list |
| `helium-linux-conditions` | Helium added or changed code that is compiled only "on Linux". FreeBSD is not Linux to that code, so it would take the Windows or macOS branch | For each line it prints: if FreeBSD should behave as Linux does, add `\|\| BUILDFLAG(IS_BSD)` in `patches/platform/beryllium-bsd-helium-linux-conditions.patch` and record `bsd-like-linux` in `freebsd/helium-linux-conditions.json`; if not, record `linux-only` with the reason |
| `helium-bsd-crashpad-calls` | Helium calls a crash reporting function that does not exist on FreeBSD. The build would fail at the very end | Add a definition to `crashpad_bsd.cc` in `patches/platform/beryllium-bsd-no-crashpad.patch` |
| unit test `test_no_builtin_servers` | Helium names one of its own servers in a place nobody has reviewed | Read how it is used. If a default profile, or a user who set a server of their own, could reach it, empty it in `patches/privacy/beryllium-services-off-by-default.patch`. Then add it to the test's `KNOWN` list with what you found |
| unit test `test_branding_names` | Helium names itself in a new place that reaches a FreeBSD build | Put Beryllium's name back in `patches/platform/beryllium-paths-and-branding.patch`, or list the file in the test with the reason it may stay |
| unit test `test_port_makefile` | The port no longer matches what the new Helium builds (a file's name, where Helium's own files lie) | Change the port `Makefile` or `pkg-plist` to match |
| `feature-matrix --check` | A row in `plan/feature-matrix.toml` names a patch that no longer exists | Find where the behaviour lives now, point the row there, and run `freebsd/tools/feature-matrix` |

Check: all six end without an error, and
`freebsd/tools/sync-port --check` prints
`sync-port: port inputs are up to date`.

### Step 10: bring the records up to date

The patch matrix:

```sh
freebsd/tools/patch-matrix --bsd-files freebsd/ports/www/beryllium/files \
  --meta "FreeBSD ports commit=$(sed -n 's/^ports_commit: //p' freebsd/ports/www/beryllium/files/IMPORTED-FROM) ($(sed -n 's/^port: //p' freebsd/ports/www/beryllium/files/IMPORTED-FROM))" \
  --meta "Helium=$(git -C helium describe --tags) (Chromium $(cat helium/chromium_version.txt))" \
  --meta "Beryllium patches=patches/series at this commit" > freebsd/PATCH-MATRIX.md
```

Look at `git diff freebsd/PATCH-MATRIX.md` for new rows marked
`unassessed` on a security path. Those are files that FreeBSD and
Beryllium (or Helium) now both change. Read the two patches side by
side and write what you found in `freebsd/patch-matrix-notes.json`.

The version. `revision.txt` holds Beryllium's own number, the last part
of the version. It has to be higher than that of any package that was
built and installed or published. If the number in it was never built,
keep it. Otherwise raise it by one and run `freebsd/tools/sync-port`
again. The rest of the version comes from Helium by itself.

The documents, briefly: the status paragraph at the top of
`freebsd/ports/README.md`, a new entry in `plan/11` saying what this
update needed, and the build table in `plan/18`. The README's release
sections wait until the build is tested (step 13).

### Step 11: commit, push, and let CI run

```sh
git add -A
```

```sh
git status --short | grep -v 'files/patch-'
```

Check: the list has ` M helium` (the pin) and nothing you do not
recognise.

```sh
git commit
```

In the message say the versions before and after, which patches you
rewrote by hand, what you read, and that nothing has been compiled yet.
Push the branch and open a pull request. CI runs the checks of step 9
again on Linux, and the Capsicum tests on FreeBSD 14 and 15. Merge when
all three jobs pass.

### Step 12: build

Follow [the build guide](ports/README.md) from step 8. In short, after
the merge:

```sh
git checkout main && git pull && git submodule update --init
```

```sh
freebsd/tools/sync-port --check
```

```sh
doas poudriere bulk -j 160amd64 -p default -O beryllium -b latest www/beryllium
```

A build that is meant for release is made without the compiler cache.
While you are still finding out whether it builds at all, a cached
build (the guide's "Faster test builds") saves hours on the second and
later attempts.

If it stops, the log's last phase marker (`=======<phase: ...>`) says
where:

| Phase | Likely cause | Do |
|---|---|---|
| fetch, checksum | An archive changed or is gone | Step 6 again |
| patch | GNU patch on FreeBSD judged a patch differently from the rehearsal, or a patch touches a file the `-lite` archive lacks | The log names the patch and file: step 7c |
| configure | A dependency or command of FreeBSD's port that was not carried over (step 4), or a GN argument this Chromium no longer knows | Compare with `www/chromium/Makefile` again. GN names the argument |
| build | A name that no longer exists (step 8), or Helium code that needs a FreeBSD condition (step 9) | The error names the file. Rewrite that patch, start again at step 7b |
| stage | The packing list names a file the build no longer makes, or the reverse | `pkg-plist`, as the message says |

Each fix is a commit, a push and a new build. The new package needs no
new revision number until one has been installed or published.

### Step 13: test, then release

Install the package (build guide, step 11). After an update of the
ports tree the build may have used a newer version of a dependency than
your machine has, and `pkg` then answers `Missing shlib NAME required by
beryllium`. Step 11 of the guide says what to do; the first install of
0.22.7.23 needed it for sndio.

Then, as your normal user in your desktop session:

```sh
freebsd/tests/browser/run
```

The lockdown run reads the renderers' descriptors with `procstat`, and
the system lets a user do that to their own processes only while one
setting is 1. Look first:

```sh
sysctl security.bsd.unprivileged_proc_debug
```

If it prints 0, set it for the run, and back afterwards if 0 is how you
keep the machine:

```sh
doas sysctl security.bsd.unprivileged_proc_debug=1
```

```sh
freebsd/tests/browser/run --lockdown
```

Check: each run ends with a line of counts that has no `FAIL` and no
`ERROR` in it. With the setting at 0 the lockdown run fails five or six
tests for that reason alone; the report's header then has a line
`unprivileged_proc_debug: 0` that says so. The first lockdown run of
0.22.7.23 went that way.

After a large update also run the canvas noise battery
(`freebsd/privacy/noise-hash/README.md`) and the repeated lockdown runs
(`freebsd/tests/browser/run --lockdown --repeat N`, then `run --tally`),
because every measured result in `plan/13-FEATURE-MATRIX.md` was taken
on the old base.

When the suite passes:

1. Check that other people can install it, before anything tells them
   that the release is there. The package needs the versions of its
   libraries that the build used, and users get those from FreeBSD's
   package servers, which follow the ports tree by some days. List what
   the servers offer, then what the package needs and they do not have:

   ```sh
   doas pkg update
   ```

   ```sh
   pkg rquery -U -a '%b' | sort -u > ~/beryllium-work/repo-libs
   ```

   ```sh
   pkg query -F /usr/local/poudriere/data/packages/160amd64-default/All/beryllium-0*.pkg '%B' > ~/beryllium-work/needed-libs
   ```

   ```sh
   wc -l ~/beryllium-work/repo-libs ~/beryllium-work/needed-libs
   ```

   Check: the first list has thousands of lines (11,182 on 9 December
   2026) and the second has dozens (65 for 0.22.7.24, 8 of them
   libraries of the base system). An empty list would make the next
   command print nothing whatever the servers have.

   ```sh
   for l in $(cat ~/beryllium-work/needed-libs); do [ -e /lib/$l ] || [ -e /usr/lib/$l ] || grep -qxF "$l" ~/beryllium-work/repo-libs || echo "$l"; done
   ```

   Check: the last command prints nothing. A library it prints is one
   the servers do not offer yet. Nobody but you could install the
   release, so wait a day and run the commands again. Leave the
   README and its security notice as they are until this check passes.

   If `pkg update` asks whether to ignore a newer FreeBSD version for a
   package, that is about your machine's own packages and not about
   this check: the list of libraries is the same either way.
2. In `README.md`, write the new release into the Status section and
   remove the security notice if one is there. In `SECURITY.md`, move
   the section "Known vulnerabilities in the latest release" under
   "Past notices" and bring its last paragraphs up to date.
3. Bring `plan/feature-matrix.toml` up to date with what was measured
   on this build and run `freebsd/tools/feature-matrix`.
4. Commit, push, merge.
5. Publish, from `main`, with the package of a clean build. The
   release is signed with a hardware token: [SIGNING.md](SIGNING.md),
   part D, is this step in full, with a rehearsal first.

   ```sh
   freebsd/tools/publish-release --key ~/.ssh/beryllium-release-token1 v0.22.7.24 /usr/local/poudriere/data/packages/160amd64-default/All/beryllium-0*.pkg
   ```

6. Write into the release notes and into `plan/11` how many days passed
   between Chrome's release and this package. That number is the
   project's measure of how well this procedure is working.

(Until 9 December 2026 this list had the check for other people after
the README's change. The first release made with it showed the fault:
the notice would have gone from the README before anyone knew whether
the release could be installed.)

## When an upstream is behind

**Chrome has a fix and Helium has no tag for it yet.** Wait for
Helium. It has been quick: Chrome fixed the bug that was being
exploited on 9 November 2026 and Helium's tag with that fix came on 10
November. If the missing fix is for a bug used in attacks,
[tell users](#telling-users-that-a-release-is-vulnerable) while you
wait. An ungoogled-chromium tag for the new version tells you the
privacy patches have been moved and Helium's tag is probably close. It
cannot stand in for Helium: 321 of Helium's 429 patches are its own.
Building a newer Chromium than the one Helium's tag names is not
something the tools support (the Chromium version is read from the
submodule), and it has not been tried.

**FreeBSD's port is on an earlier version of the same major.** This is
the usual state, and no reason to wait: on 5 December 2026 the port was
at 158.0.8127.36 and Helium at 158.0.8127.107. Of 1,680 patches, two
did not apply and were rewritten in step 7c.

**FreeBSD's port is a whole major behind Helium.** Then there is no
patch set to import. OpenBSD's port usually has the new major within
days and its patches are of the same family, but
`import-bsd-patches` cannot read OpenBSD's port, and the one time this
route was tried (plan/11 section 8) it was done by hand, away from the
repository. So: tell users if the gap matters, and wait for FreeBSD.
Its port does not take every major: in the autumn of 2026 it skipped
153 and 155, was at 156 on 15 November and at 158 on 5 December. A
Helium tag on a major the port skips cannot be built here, and the
next one can. Chrome's Extended Stable branch is no easy way out
either; plan/11 section 9 says why.

## Telling users that a release is vulnerable

`SECURITY.md` promises this: when the latest release is known to lack
the fix for a bug that is being used in attacks, the README and
`SECURITY.md` say so. Do it the day you know, before the update work.

- **README.md**: a `> [!CAUTION]` box at the top of the Status section.
  Say which release, which Chromium version it is on, the CVE, who says
  it is exploited, what users should do until the next release, and
  where the update stands.
- **SECURITY.md**: a section "Known vulnerabilities in the latest
  release", put before "Past notices", with the dates, Chrome's own
  counts, and links to Chrome's release posts and CISA's catalogue.

The notice of 5 December 2026 is a model. It is in the repository's
history:

```sh
git show 4d2be4f:README.md | sed -n '/CAUTION/,/^$/p'
```

Say only what the sources say. Google restricts the details of most
bugs, so do not write that Beryllium's settings make a bug harmless
unless that has been shown. Commit the notice straight to `main`: it is
a document change, and it protects nobody while it waits on a branch.
In step 13 the README's notice is removed and the section in
`SECURITY.md` moves under "Past notices", where the one of 5 December
2026 now stands.

## If something goes wrong

| What you see | What it means | Do |
|---|---|---|
| A tool says `GNU patch was not found` | It found only FreeBSD's `patch` | `doas pkg install -y patch` |
| `patch-workbench` says a `tree` "was not made by this tool" | The `--out` directory has a `tree` from somewhere else | Give another `--out` |
| `patch-workbench --refresh` says `new` "may hold your edits" | You ran `--refresh` twice with one `--out` | Finish with `--write`, or use a new `--out` |
| `patch-conflicts` prints `MANUAL helium` | A Helium patch and a FreeBSD patch change the same lines in ways the tool cannot merge. This has not happened in the three updates measured so far | `patch-conflicts --only THE/FILE --report ~/beryllium-work/conflict.md` shows both sides. Write the corrected copy by hand at `patches/helium-refresh/` plus the patch's path in Helium, starting with the four header lines an existing refresh has. `Original sha256:` is the `sha256` of Helium's file |
| `patch-conflicts` prints `BROKEN helium` | A Helium patch fails on plain Chromium. Most likely it touches a file the `-lite` archive lacks | See whether the file exists under `~/beryllium-work/cache/`. If it does not, the patch needs a refresh without that file's section |
| `sync-port` keeps listing a refresh | A refresh you wrote names the wrong `Original sha256:` | `sha256 helium/patches/THE/PATCH` and correct the line |
| `makesum` fails to fetch a crate or an archive | The `Makefile` names something the new versions no longer have | Step 4: compare with FreeBSD's `Makefile` and `Makefile.crates` |
| A check in step 9 fails and its message makes no sense | The tool itself may not understand something new in Helium's layout (this happened once: Helium 0.22.7 moved its own files out of patches) | Read the tool's first comment block in `freebsd/tools/`. Each says what it reads |
| The lockdown run fails several tests with `procstat could not read renderer descriptors` | `security.bsd.unprivileged_proc_debug` is 0 on the machine. Nothing about the browser | Step 13: set it to 1 for the run and run it again |
| `test_nothing_is_refused_after_the_lockdown` fails after a move to a new Chromium | Something a renderer reads from the system now happens after the lockdown. The report gives the call and the stack that made it. With Chromium 158 it was fontconfig's start, moved to a background thread | Find what starts it and have it happen before the lockdown, in a patch of its own (`patches/security/beryllium-fonts-before-lockdown.patch` is the model). It needs a new build |
| `pkg add` says `Missing shlib NAME required by beryllium` | A dependency is installed in an older version than the build used. `pkg add` does not update a dependency that is present | Build guide, step 11: install the copy of that dependency that lies beside the package |
| You want to give up on this update for now | Nothing outside your branch has changed | `git checkout main`. The branch can wait |

## The short list

For when you have done this before.

1. Branch. Note the old Helium tag and ports commit.
2. `git -C helium checkout TAG`.
3. Read Helium's `flags.gn`, `deps.ini` and `patches/series` changes.
4. `git -C /usr/ports pull`, `import-bsd-patches import`, carry over the
   port's `Makefile`, `Makefile.crates`, `GN_ARGS` and `pkg-plist`
   changes.
5. `sync-port`; remove the refreshes it lists; `sync-port`.
6. `make makesum`; check Chromium's checksum against Google's and
   Helium's archive against the submodule.
7. Unpack the source into the cache. `patch-conflicts --write-refresh`,
   `patch-workbench --bsd-set --series`, then `--refresh` and `--write`
   for each failure, until `0 failed`. Read the fuzz lines.
8. Read the security-path patches marked new or changed, and the
   Beryllium patches that only add code.
9. `sync-port`, the unit tests and the four checks. Each failure is a
   finding.
10. Patch matrix, `revision.txt`, documents.
11. Commit, push, pull request, CI.
12. Build. Fix and build again.
13. Install and test, update the README and `SECURITY.md`, check that
    FreeBSD's servers offer the package's libraries, publish, record
    the days it took.

## What was run, and where

So that you know how much to trust each part of this page.

- **The patch tools' commands** (steps 2, 4, 5, 7 and 10) were run on
  7 December 2026 on a copy of the repository as it was before the
  update of 5 December, on Linux, with the real Chromium
  158.0.8127.107 source and FreeBSD's real port. They gave the same 13
  refreshed Helium patches that update committed, and found both
  FreeBSD patches that had to be rewritten and the Beryllium patches
  that failed. One patch of each kind was put through `--refresh` and
  `--write` with the same hand edits the committed patch makes, and
  came out as the same text. The outputs quoted above are from those
  runs.
- **The checks of step 9** run in CI on every push.
- **Not run by the author:** every command that starts with `doas`,
  `make`, `fetch`, `pkg` or `poudriere`, the `tar` commands as FreeBSD's
  `tar` runs them, and the patch tools on FreeBSD itself. The `pkg`
  commands of step 13 were written from pkg's manual pages and source
  (version 2.8.0) after the first install of 0.22.7.23 failed. The
  maintainer ran the library check for 0.22.7.24 on 9 December 2026:
  11,182 libraries offered, nothing missing. The same answer came from
  FreeBSD's public catalogue read on Linux: 57 of the package's 65
  libraries are provided by packages and 8 by the base system. The `make` and
  `poudriere` commands are those of the build guide. The first update
  you do with this page is its first real test. Where a step did not
  go as written, correct the page in the same pull request.
- **What the tools still cannot do:** import OpenBSD's port, or tell
  you that a patch which applies is also correct. Step 8 is reading for
  that reason.
