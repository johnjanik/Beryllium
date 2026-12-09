# Beryllium: Maintenance Cadence and Release Process

**Status:** Draft plan, no code written
**Date:** 18 October 2026; amended 1 November 2026 (RT-10, RT-11, owner decisions)
**Implements:** spec sections 11.3, 12 (Phase 6) and 14

---

## 1. What drives the cadence

Three upstream clocks tick independently:

| Clock | Typical rhythm | Beryllium response |
|---|---|---|
| Chromium stable releases | a major every four weeks, security point releases weekly or faster | Helium tracks these; Beryllium follows Helium |
| Helium releases | follows Chromium, a few days behind (exact lag to be measured over Phase 0 from the releases page); three tags and a Chromium major between 18 October and 1 November 2026 | move the submodule to the release tag, run the update procedure |
| FreeBSD and OpenBSD `www/chromium` updates | FreeBSD was one major behind Helium at the snapshot and on the same major (156) on 1 November; OpenBSD was level at the snapshot | determines how much BSD forward-porting Beryllium does itself |
| FreeBSD security advisories | irregular | a Capsicum or kernel advisory triggers the advisory checklist below |

The realistic steady-state commitment is one Beryllium release per Helium
release, plus out-of-band builds when a Chromium security fix is rated high
and Helium has not yet shipped it. Measuring the time between a Chromium stable
security release and a Beryllium package being published is the project's
primary health metric and is recorded in every release note.

Freshness is a security property (RT-11): a sandboxed browser on an old V8 can
be less safe than an unsandboxed current one. Therefore:

- **Turnaround target:** a package within 72 hours of a Helium tag that
  carries security fixes. Missing it is a release-gate failure that needs a
  written exception in the release notes.
- **Builder:** the owner's FreeBSD 16.0-CURRENT host (128 GB RAM, 24 cores,
  about 7 TB) is the dedicated builder; packages for users are built in
  14.x and 15.x Poudriere jails on it. A security tag triggers an immediate
  build rather than waiting for the nightly run.
- **Build-age warning:** Chromium's outdated-build detection is adapted to
  key on the build date and tell the user to run `pkg upgrade`, so stale
  installs warn their users even when the repository is not configured.
- **Fast path:** the hand forward-port path for when the BSD ports lag the pin
  (05 section 7, step 3) is rehearsed before it is needed.

## 2. Roles

Even with a single maintainer the roles are named so the handover criterion of
Phase 6 ("a maintainer other than the original author can update") is
meaningful:

- **Release maintainer**: runs the update procedure, signs packages.
- **Security reviewer**: second reader for any patch with
  `security-review: required`; can be the same person only for non-release
  work.
- **BSD patch importer**: runs the import tool and reconciles with FreeBSD
  and OpenBSD ports; files upstream bugs.

## 3. Update procedure (per Helium release)

The procedure as it is carried out, command by command, is
[freebsd/UPDATING.md](../freebsd/UPDATING.md), written on 7 December
2026 after the first real update (section 9). The list below is the
plan it grew from; where the two differ, that page is right.

1. Move the `helium` submodule to the new Helium release tag. Nothing inside
   `helium/` is edited, so there is nothing to merge; Beryllium patches that
   no longer apply are refreshed in step 3.
2. Run `freebsd/tools/import-bsd-patches` for the new Chromium version;
   record the FreeBSD and OpenBSD ports commits; review the diff of every
   patch under the security-relevant paths and commit a review record for each
   (RT-10, 05 section 5). Once per Chromium version, cross-check the base
   tarball against an independent source.
3. Run stages 0 to 6 locally; refresh failing patches with quilt.
4. Regenerate the patch matrix and the flag diff; review.
5. Build in Poudriere for every supported branch.
6. Run the sandbox, privacy, functional, resource and build suites.
7. Update the descriptor allowlist only with a written rationale per new
   entry; never widen rights to make a test pass.
8. Bump `revision.txt`, write the changelog entry (including the
   Chromium security notes link and any sandbox or privacy change), write the
   build manifest.
9. Tag `v<helium-version>.<platform-revision>`, publish packages to the
   signed repository, publish release notes with the sandbox status table.

## 4. Advisory checklist

When FreeBSD publishes an advisory that touches Capsicum, process control,
signals, shared memory, jails, `rctl`, the dynamic linker or the graphics
stack (the June 2026 `SA-26:28.capsicum` `sigqueue` case is the model):

1. Add the advisory to `freebsd/ADVISORIES.md` with the fixed branch
   versions.
2. Add or extend an oracle test in `capsicum-standalone/` that detects the
   unfixed kernel.
3. Update the preflight check so the browser's `chrome://sandbox` page and the
   package's `pkg-message` warn when the running kernel predates the fix.
   The browser does not refuse to run on an unpatched kernel (that would push
   users toward other browsers with no sandbox at all) but it reports the
   weakened status honestly.
4. If the advisory affects the test infrastructure, patch the test hosts
   first and re-run the oracle.

## 5. Package distribution

- Packages are built in Poudriere from a clean 14.x or 15.x jail on the
  owner's build host by an unprivileged build account and published to a
  repository signed with a key kept off the build host (`pkg` repository
  signing with `signing_command`).
- No SUID binaries, no world-writable directories, no in-browser updater.
  The `pkg-message` tells users that updates arrive through `pkg upgrade`.
- `beryllium` (production) and `beryllium-devel` (debug switches retained,
  sandbox hooks compiled in) are separate ports sharing a `Makefile` via a
  slave-port arrangement, with distinct package names and `CONFLICTS`.
- Debug symbols are produced as a separate `beryllium-dbg` package or a
  downloadable symbol archive referenced by the build manifest, so that crash
  and sandbox triage is possible without shipping 1 GB binaries by default.
- The port is offered to the FreeBSD ports tree once Phase 2 exit criteria are
  met; until then the overlay in `freebsd/ports/` is the distribution channel
  and the README explains how to use it with Poudriere (`-O` overlay).

## 6. Security policy and disclosure

`SECURITY.md` at the repository root (written 9 November 2026) states:

- Supported versions: the latest Beryllium release only, on the FreeBSD
  branches listed in the release notes.
- Reporting channel: GitHub's private vulnerability reporting for the
  repository, which reaches the maintainer alone and can become a
  published advisory with credit. The dedicated email address with a
  published PGP key that this section first called for is deferred until
  the project has a second maintainer to hold the key; `SECURITY.md` says
  there is none yet. The policy that Chromium engine bugs are redirected
  to Chromium and FreeBSD kernel bugs to FreeBSD, while bugs in the
  inherited privacy patch set, the sandbox, packaging and FreeBSD-specific
  issues are handled here (Beryllium does not forward reports to Helium,
  charter D8).
- Response targets: acknowledgement in 3 days, assessment in 7, fix or
  mitigation timeline communicated after assessment, publication 90 days
  after receipt or earlier by agreement.
- The sandbox status table (what is enforced, what is configured but not
  tested, what is aspirational) is published with every release and linked
  from `SECURITY.md`, so that the project never overstates its protection;
  a false security claim is in scope as a vulnerability.
- Dependencies: `.github/dependabot.yml` watches the commit-pinned GitHub
  Actions; the Helium submodule and the FreeBSD patch set are moved by the
  update procedure (section 3), not by Dependabot, whose submodule updates
  follow a branch head rather than releases.

## 7. Handover test

Before the first public release, a person other than the original author
follows `freebsd/UPDATING.md` from a clean machine to update to a newer Helium
tag, build, test and produce a signed package, with the author only answering
questions in writing. Every question asked becomes a documentation fix. This is
the Phase 6 exit criterion made concrete.

## 8. First rehearsal of an update: Helium 0.20.3 to 0.21.3 (15 November 2026)

Helium tagged 0.21.3 on 12 November 2026. It was the first release after
Beryllium's own, so the update procedure of section 3 was rehearsed
against it, away from the repository, to find out what an update costs.
Nothing was changed here: the pin is still 0.20.3. Numbers are from that
rehearsal; how each was obtained is in its report, which is not kept in
the repository.

**What the release is.** Chromium 156.0.8078.79 to 157.0.8103.78, a new
major. Helium's series went from 346 to 354 patches: 13 added, 5
removed, 252 files under `patches/` changed. Between 0.20.2 and 0.20.3,
a point release, 8 patch files had changed. So updates come in two
sizes, and this was the large one.

**The BSD patch set is the deciding fact.** On 15 November FreeBSD's
`www/chromium` was still at 156.0.8078.79_1. OpenBSD's was at
157.0.8103.78 since 13 November. FreeBSD's port has taken 151, 152, 154
and 156 this autumn and skipped 153 and 155; OpenBSD took every version
within two days of Helium's tag since 21 October. So on a new Chromium
major the set has to come from OpenBSD (05 section 5), and Beryllium is
then ahead of the FreeBSD port, building what nobody has built on
FreeBSD.

| Step | Result |
|---|---|
| The current 1,696 FreeBSD patches applied to Chromium 157 | 1,309 clean, 280 with a line offset, 40 with fuzz, 67 failed |
| FreeBSD's and OpenBSD's sets compared at 156 | the same 1,696 files, 1,695 identical and 1 differing in a line number; OpenBSD has 8 more. No FreeBSD-only patch, so nothing to merge by hand |
| OpenBSD's 157 set, renamed to FreeBSD's form (1,676 patches), applied to Chromium 157 | 1,675 clean, 1 with an offset, 0 failed |
| Of the 217 patches on security paths (RT-10) | 202 unchanged, 12 changed, 3 new: 15 to read |
| Helium 0.21.3 on that set | 11 failing sections in 9 patches of 2,561; `patch-conflicts` wrote 7 refreshes by three-way merge, 0 by hand; then no failure |
| The 10 existing refreshes | 1 still matched its original; 9 had to be deleted first, or the tool applies them in place of Helium's changed patches |
| Beryllium's 20 patches | all apply: 9 clean, 11 with a line offset |
| The repository's checks with the pin moved | `helium-linux-conditions`, `helium-bsd-crashpad-calls` and the GN argument check pass unchanged; the matrix names a patch Helium removed (`prefer-https-by-default`, which Chromium 157 makes unnecessary) |
| Machine time for all of the above | about 17 minutes |

**What is real work.**

1. *A second built-in server.* Helium 0.21.3 adds web push with its own
   default server (`wss://push.helium.computer/`). It is behind a feature
   that is off and behind the services switch that Beryllium keeps off,
   so a new profile still contacts nobody. But a user who turns services
   on with a server of their own would reach Helium's push server once
   Helium enables the feature. `beryllium-services-off-by-default.patch`
   has to empty that default as it did the first, with a test.
2. *Fifteen changed patches on security paths to read,* among them
   `sandbox/policy/sandbox_type.cc`, `content/utility/utility_main.cc`
   and `chrome/app/chrome_main_delegate.cc`, which Beryllium's own
   patches sit beside.
3. *A Rust tool the port must build.* OpenBSD's 157 port builds
   `cc_bindings_from_rs` (crubit) inside the port: a new distfile, 94
   crates, and two GN arguments. It took OpenBSD three commits over six
   days. Whether FreeBSD's `lang/rust` can build it is not known.
4. *The build.* Nobody has compiled Chromium 157 with this set on
   FreeBSD as far as the ports tree shows. Each failed attempt costs
   hours on the build machine.

**What the tools lack.** `import-bsd-patches` takes a FreeBSD ports
checkout only: it needs an OpenBSD mode (the renaming, the header line,
the OpenBSD commit in `IMPORTED-FROM`). Its review record is keyed by a
file's SHA-256 and would list 214 of 217 patches as changed where 15
are; it should compare hunks. `patch-conflicts` should ignore a refresh
whose `Original sha256` no longer matches. `distinfo` for the Helium
tarball has to be made on the build machine.

**What this says about cadence.** Helium made 16 tags in nine weeks,
with a new Chromium major about every two weeks. The patch work of an
update is small and mostly done by the tools. The cost is the build and,
on a new major, being ahead of FreeBSD's port. Two ways to keep up
follow from that, and the choice is the owner's:

- *Follow FreeBSD's port.* Update when `www/chromium` reaches Helium's
  Chromium version. The patch set has then been built on FreeBSD by its
  maintainers. Beryllium is as current as FreeBSD's own Chromium and no
  more, and waits when the port skips a major.
- *Follow Helium, from OpenBSD's set.* Update within days of each tag.
  Beryllium carries every Chromium security fix sooner, and pays for it
  in failed builds and in port work the FreeBSD maintainers have not
  done yet (the Rust tool is this release's example).

The 72-hour target of section 1 assumes the second. It has not been met
for 0.21.1 (4 November), 0.21.2 (10 November) or 0.21.3.

## 9. The update to Helium 0.22.7 and Chromium 158 (5 December 2026)

The first real update. Section 8 rehearsed one and changed nothing; this
one moved the pin. It was made late, and for a reason the cadence above
was meant to prevent, so the lateness is recorded first.

**How late, and why.** 0.20.3.21 was released on 16 November 2026 on
Chromium 156.0.8078.79 (29 October). By then Chrome had fixed
CVE-2026-125350, a use-after-free in XML that Google says is exploited
(157.0.8103.50, 9 November; CISA listed it on 10 November), and Helium
had the fix in 0.21.2 on 10 November. Beryllium's builds 0.20.3.17 to
0.20.3.22 were made between 10 and 16 November, all on 156.0.8078.79,
and all for the sandbox work. Nothing in the process compared the pin
with Chrome's releases: the owner noticed on 5 December, 26 days after
the fix was public and six Chrome stable security releases behind
(SECURITY.md has the list and the counts). The 72-hour target of
section 1 was missed for each of the six Helium tags that brought a new
Chromium version: 0.21.1, 0.21.2, 0.21.3, 0.22.0, 0.22.4 and 0.22.6.

What changes:

- A release that lacks the fix for an exploited bug is said to do so in
  the README and in SECURITY.md from the day it is known. Done for
  0.20.3.21 on 5 December.
- Proposed, not built: a scheduled check that reads Chrome's release
  feed and CISA's catalogue, compares them with `helium/chromium_version.txt`,
  and opens an issue when the pin is behind a release that fixes an
  exploited bug or more than one stable security release behind. It
  needs the owner's decision on where it runs.
- The choice left open at the end of section 8 (follow FreeBSD's port,
  or follow Helium from OpenBSD's set) was not made, and that cost three
  weeks: FreeBSD's port reached 158 on its own in that time, and this
  update uses its set.

**What the release is.** Helium 0.20.3 to 0.22.7 (tag of 4 December,
commit `9182fe6c`), Chromium 156.0.8078.79 to 158.0.8127.107: two
majors. Helium's series went from 346 to 429 patches, because its Linux,
macOS and Windows patches are now part of the one series. Its own
source files are no longer made by patches: 305 files lie in a
`chromium/` directory and its patch script copies them into the tree
first. `flags.gn` was rewritten.

**The BSD patch set.** FreeBSD's `www/chromium` at ports commit
`e4a0447f` is 158.0.8127.36_2. Its 1,680 patches were applied to the
158.0.8127.107 source: 1,678 apply as they are and 2 were refreshed
(`chrome/browser/ui/actions/chrome_action_id.h`,
`ui/accessibility/ax_tree.cc`). The port also brought a Rust tool built
inside the port (crubit's `cc_bindings_from_rs`: a new distfile and 94
crates), as section 8 expected from OpenBSD's port.

| Step | Result |
|---|---|
| FreeBSD's 1,680 patches on Chromium 158.0.8127.107 | 1,678 as they are, 2 refreshed, 0 failed |
| Of the 223 patches on security paths (RT-10) | 143 unchanged, 61 moved only, 10 changed in content, 9 new: 19 read. Nothing in them weakens a Beryllium patch |
| Helium 0.22.7's 429 patches on that set | 400 clean, 19 with an offset, 10 with fuzz, 0 failed, with 13 refreshed copies in place of Helium's |
| The 10 patches that applied with fuzz | each read: the cause is a FreeBSD `IS_BSD` condition in a context line, and each change landed in the right place |
| Helium's 305 own files against the BSD-patched tree | none collides with a file a BSD patch makes or with the unpacked content blocker |
| Beryllium's 32 patches | 1 dropped (the toolbar height fix, which Helium now makes itself), 26 moved only, 5 changed in content |
| Every name Beryllium's added lines use, and every function they call | exist in 158 with the declarations the calls need, apart from the two cases below, which are fixed |
| The repository's checks | all pass after the changes below; 651 unit tests |

**What was real work.**

1. *A patch that applied and would not have compiled.* Helium rewrote
   its canvas noise between the two versions.
   `beryllium-noise-webgl-readpixels.patch` only adds a function, so it
   applied without complaint, and the function called two functions
   that no longer exist. Found by rebuilding Helium 0.20.3's noise files
   from its patches and comparing. The function was rewritten on the new
   interface, compiled outside the tree against Chromium 158's real
   headers, and run on 295 cases against the model in
   `freebsd/privacy/noise-hash`, also under the sanitizers. A clean
   application says nothing about a patch that only adds code: after an
   update, every name such a patch uses has to be looked up in the new
   tree. That check was made by script for all 31 patches.
2. *A renamed parameter.* Mojo's transport renamed `is_source_trusted`
   to `is_source_at_least_as_privileged`;
   `beryllium-sender-cut-on-child-links.patch` follows it.
3. *Helium's names on FreeBSD.* With Helium's Linux patches in the main
   series, and GN's `is_linux` true on FreeBSD, a build would have kept
   its profile in `~/.config/net.imput.helium` and answered to
   `helium.desktop`. Every existing user would have started with an
   empty profile. `beryllium-paths-and-branding.patch` puts Beryllium's
   names back, and `test_branding_names.py` fails on any name of
   Helium's that the patch does not take out.
4. *Two more built-in servers.* The push server section 8 foresaw, and
   a component server as a fallback.
   `beryllium-services-off-by-default.patch` empties both;
   `test_no_builtin_servers.py` applies the patch to Helium's files and
   also fails on any host of Helium's that turns up in a place nobody
   has reviewed.
5. *Helium's flags.* Its new `flags.gn` no longer states six of the
   thirteen privacy keys (their values are GN's defaults) and sets five
   keys that are the port's to decide. The generator now writes the
   recorded value of a privacy key Helium does not state, and
   `freebsd/gn-port-keys.json` lists the five with reasons; a privacy
   key cannot be put on that list.
6. *The port.* Helium's files are staged beside the staged patches so
   that its script finds them; the build stops if they were not copied;
   the executable is installed from its new name in the build directory
   (`helium`); the packing list names the logo the build now copies.

**What the tools lacked, and now have.** `helium-linux-conditions` and
`helium-bsd-crashpad-calls` read patches only. With Helium's crash
dialog and settings code in whole files, the Crashpad guard saw 2 of 11
calls and would have passed anything. Both now read `helium/chromium/`
too. Still lacking on 5 December, as section 8 said: `import-bsd-patches`
keyed its review record by a file's hash and listed all 223
security-path patches as unreviewed where 19 changed. Section 10 says
what was done about it.

**What was not done here and only the build can show.** No part of
Chromium was compiled in a Chromium build. Not known until Poudriere
runs: whether the ports framework's cargo step builds the Rust tool;
whether the Helium archive's checksum in `distinfo`, which was computed
from the tagged commit and not fetched, is what the fetch gives; whether
the 31 patches and Helium's 429 compile together on FreeBSD; what the
test suite and the noise battery say. The sandbox suite, the lockdown
runs and the noise battery have to be run again on the first build
before a release.

**If the build of 158 stalls.** Two fallbacks, neither prepared:

- *Helium 0.22.6* (2 December) is on the same Chromium and has the old
  layout, without the `chromium/` directory: the smaller step if the
  new layout is what fails.
- *Chromium 156's own branch.* Google's Extended Stable branch for 156
  has the fix for the exploited bug from 156.0.8078.96 and is at
  156.0.8078.129 since 1 December (314 fixes since .79). Helium 0.20.3
  and the patch set of 0.20.3.21 would be kept and only the Chromium
  source changed. Two things stand in the way: the `-lite` source
  archive the port fetches is not published for those versions (the
  full archive is, at `chromium-linux-tarballs` on GitHub), and nobody
  has applied the patch sets to .129. It also lacks 20 of the 40 fixes
  rated Critical that Chrome 157 and 158 received.

**Against the rehearsal.** Section 8's figures held for what the tools
do: the BSD set, Helium's series and the refreshes took minutes of
machine time. The work was in the six items above, none of which a
tool reported: each was found by reading.

## 10. The procedure written down (7 December 2026)

The update of section 9 was made with scripts that were never part of
the repository: one to apply the whole FreeBSD set to the new source,
one to replay Beryllium's series, one to tell patches that moved from
patches that changed. Nobody else could have repeated it. The owner
asked for a procedure they can follow alone, and
[freebsd/UPDATING.md](../freebsd/UPDATING.md) is it. Section 7's
handover test names that file.

What the tools gained so that the page needs nothing outside the
repository:

- `patch-workbench` copies Helium's own files from `helium/chromium/`
  before Helium's patches, as the build does. Without that it failed on
  every file Helium ships whole, which since 0.22.7 includes files
  Beryllium's patches change.
- `patch-workbench --bsd-set --series` replays the patch phase for
  every file a FreeBSD patch or a Beryllium patch touches: 1,718 files
  and 2,364 patch sections in under a minute on the unpacked source,
  with no root and no ports framework. A file stops at its first
  failure and the others go on, so one run lists every patch that
  needs work.
- `patch-workbench --refresh PATCH` and `--write PATCH` prepare and
  write the rewrite of a patch that no longer applies, a Beryllium
  patch or a FreeBSD one. A rewritten FreeBSD patch is recorded in
  `files/IMPORTED-FROM`, which is the one exception to rule 1 of 05
  section 4 and lasts until the next import.
- Both patch tools look for GNU patch (`gpatch` on FreeBSD) and say so
  when only FreeBSD's `patch` is there, which lacks options they use.
- `import-bsd-patches` sorts the security-path patches into new,
  changed in what they add or remove, moved only, and unchanged, and
  names the first two. Section 9 called for that: the list of 5
  December would have had 80 entries where 19 mattered.

How it was tried: on a copy of the repository as it was before section
9's update, with the real Chromium 158.0.8127.107 source and FreeBSD's
port at `e4a0447f`. `import-bsd-patches` gave section 9's figures (19 to
read: 9 new and 10 changed; 61 moved; 143 unchanged). `patch-conflicts`
wrote the same 13 refreshes that are in the repository, byte for byte
apart from the date line. `patch-workbench --bsd-set --series` reported
six failures: the two FreeBSD patches that section 9 rewrote, and
three Beryllium patches on four files, the ones section 9 rewrote or
dropped for that reason. One FreeBSD patch and one Beryllium patch
were then put through `--refresh` and `--write`, with the hand edits
the committed patches make, and came out identical to the committed
ones (the Beryllium patch in all nine of its file sections). That
shows the tool writes the right patch from the right edits. It does
not show that a second person would have made the same edits.

What it does not show. All of that ran on Linux. The page's `make`,
`fetch`, `tar` and `poudriere` commands were not run by its author; the
`make` and `poudriere` ones are the build guide's. The three Beryllium
patches that section 9 changed without any failure to prompt it (the
canvas noise function, the renamed Mojo parameter, the Linux
conditions) are still found only by reading, and the page says so in
its step 8. And there is still no route for a FreeBSD port that is a
major version behind: `import-bsd-patches` cannot read OpenBSD's port.

## 11. The first build of 0.22.7.23 installs only after sndio is updated (7 December 2026)

The owner's first build of the update compiled and packaged. The
install on the build machine stopped:

```text
pkg: Missing shlib libsndio.so.9.0 required by beryllium
```

What happened:

- FreeBSD's ports moved `audio/sndio` from 1.10.0 to 1.11.0 about 3
  December 2026, its first change since August 2024. The new version's
  library is `libsndio.so.9.0`. The package was built with it. The
  machine had the older sndio installed.
- `pkg add` installs the dependencies of a package file that are
  absent. One that is present is left as it is, whatever its version.
- pkg 2.7 and later then check that every library the package needs is
  provided by the base system or an installed package, and refuse the
  package if one is not. pkg 2.3 to 2.6 had no such check: the package
  would have installed and the browser would not have started.

So the package is sound, and every earlier install had worked because
no dependency had changed its library version between the machine's
last package update and a build. The update procedure pulls the ports
tree, which makes that gap likely.

What changed:

- `install.sh` looks, before it installs, for libraries the package
  needs that nothing installed provides. After a build it installs the
  dependency packages Poudriere left beside the package that provide
  them. Otherwise, and for a release, it updates Beryllium's
  dependencies from the machine's package repository. If a library is
  still missing it says which, and why, and installs nothing.
- The build guide's step 11 and UPDATING.md's step 13 say what the
  message means and what to do.
- UPDATING.md's step 13 has a new check before publishing: that
  FreeBSD's package servers offer every library the package needs. A
  release built days after a library change in the ports tree could
  otherwise be installed by nobody but its builder.

How far this is tried: the installer's new step runs in CI against a
stand-in for pkg (10 tests). No pkg command of it has run on FreeBSD.
The first note written for the owner had pkg's two query letters the
wrong way round (`%B` is what a package needs, `%b` what it provides);
that was found by reading pkg's manual page and source before anything
was committed, and it is the reason every pkg command here was then
checked against them.

Not done: a check in `publish-release` that refuses a package whose
libraries the servers do not offer. It would turn step 13's new check
into a rule, and it wants a run on FreeBSD first.

## 12. The unit tests on the build machine (8 December 2026)

`freebsd/tools/tests` had run on CI's Linux machine at every push and
never on the build machine. Both walkthroughs tell the maintainer to run
it there (UPDATING.md step 9, SIGNING.md step C2). The first such run,
with the first hardware token's key just added, failed 18 times of 725.
The key was not at fault in any of them.

| Failures | Cause | Correction |
|---|---|---|
| 10 | The suite's gates ask `pkg` which Beryllium is installed, to know what its log must hold. The unit tests hand those gates made-up logs for older builds. With 0.22.7.23 installed they were judged by the newest rules | `tests/machine.py`: a test module that runs the gates has the version answered as unknown unless a test names a build. `test_machine.py` runs those modules in CI with a stand-in `pkg` that reports a newer build |
| 4 | The new tests for `release-key` added a stand-in key to a copy of the repository's own key list, under the name the walkthrough gives the real token. Once the real one was there, the name was taken | The copy gets a key list of the test's own. The same tests would have failed again on the day the key file is withdrawn |
| 3 | `install.sh --build` looks at the machine for a ports tree and for the compiler cache's directory, and uses what it finds. The tests expected a machine with neither | The tests give Poudriere a place of their own for the cache, expect the machine's ports tree where there is one, and one test is skipped on a machine that has the cache directory |
| 1 | The stand-in for `lldb` wrote its last output to the terminal and closed it in one step, in the reader's own thread. FreeBSD waits one second for a closing terminal's output to be read and then discards it; Linux keeps it | The stand-in ends one poll after its last output, as a process does |

Three of the four causes were reproduced on Linux by imitating the
machine (a `pkg` that reports 0.22.7.23, `/usr/ports/Mk/bsd.port.mk`,
the cache directory, the token's key added): 17 of the 18 failed there
before the corrections and none after, also with the key file
withdrawn. The terminal's behaviour cannot be imitated on Linux; that
correction rested on reading what FreeBSD's close does. The next run on
the build machine, the same day, was its test: 728 tests, all passing,
38 skipped (35 of them the patch tools' tests, which need GNU patch,
not installed there yet).

What this says about the suite: a test that passes on CI has been shown
to pass on a machine with no Beryllium, no ports tree and no Poudriere.
The build machine has all three, and it is the only place where the
walkthroughs' checks are run by a person waiting for `OK`.

The same run showed `freebsd/ports/www/beryllium/work/` as an untracked
directory: the ports framework's work directory, left by running `make`
in the port itself. `git add -A`, which UPDATING.md's step 11 uses,
would have taken it into a commit. The repository ignores it now.

## 13. The first test runs of 0.22.7.23 (8 December 2026)

The browser suite ran three times on the first build of the update, on
the build machine (16.0-CURRENT, NVIDIA, KDE Plasma on Wayland).

| Run | Pass | Fail | Skipped |
|---|---|---|---|
| Default settings, 19:30 | 35 | 0 | 11 |
| With the renderer lockdown, 19:34 | 36 | 6 | 4 |
| With the renderer lockdown and `procstat` allowed to read, 21:24 | 41 | 1 | 4 |

**Default settings: everything that ran passed.** Media, rendering,
fonts, the privacy group (canvas noise per site, nothing contacted when
idle, services off in a new profile), the toolbar in ten layouts and
the stability group behave on Chromium 158 as they did on 156.

**The first lockdown run, five of the six failures: the machine.**
`security.bsd.unprivileged_proc_debug` was 0 during the run, so
`procstat` could not read the renderers' descriptors and `lldb` could
not attach. The gate counts a renderer it cannot read as a failure when
the lockdown was asked for, and five tests read descriptors. The
terminal said so before the first test. The report did not, and the
walkthrough's step 13 did not say to look. Both do now: the report's
header has a line for the setting, and step 13 has the check.

Run again with the setting at 1, all five passed. What they read, on
Chromium 158 for the first time:

- four renderers' descriptors, 20 to 36 each, none outside the policy,
  and the same for five renderers whose own limits were switched off,
  so that the browser's cut before sending stands alone;
- eight renderers holding no directory and no writable file, and their
  shared memory anonymous with the rights the policy names;
- one thread in a renderer when `RendererMain` begins and one at the
  lockdown point, under `lldb`;
- 180 of the browser's own descriptors, and none of four renderers that
  had given up being traced.

The lockdown's log in that run: 8 reports, 8 renderers attested by the
kernel when they connected, 32 to 82 ms from launch to that, no
descriptor received outside the policy.

**The sixth failure: the browser.** `test_nothing_is_refused_after_the_lockdown`
found 198 calls that capability mode refused, 22 in each of 9
renderers: `access` and `fstatat` from libfontconfig, under
`gfx::InitializeGlobalFontConfigAsync` on a pool thread. Both lockdown
runs show the same count and the same eight stacks, and nothing else
was refused in either.

- FreeBSD's port warms a renderer up before its sandbox:
  `PreinitializeSandbox()` calls `gfx::InitializeFonts()`. In Chromium
  156 that read fontconfig's configuration on the calling thread,
  before the lockdown.
- Chromium 158 has a feature, on by default, that hands this to the
  thread pool. A renderer has one thread at its lockdown, so the task
  ran afterwards and was refused every file.
- Pages drew with the same fonts as in the run without the lockdown
  (the fonts test names the font for each of eleven scripts, and the
  two lists are equal): a renderer matches fonts through the browser.
  What a renderer's own empty fontconfig would break was not looked
  for.

The correction is `patches/security/beryllium-fonts-before-lockdown.patch`:
a child process takes the synchronous branch, the browser keeps the
asynchronous start. It makes the tree 0.22.7.24. It was written against
the source as the build has it and has not been compiled; the same test
is its proof.

What this adds to section 9's list of what an update needs: a new
Chromium can move work behind the lockdown without touching any file
Beryllium patches. No patch failed to apply, no check failed, and the
default run passed. Only the lockdown run's own gate saw it, which is
what the gate is for, and it is one more reason that the lockdown run
is part of step 13 and not an extra.

Also seen that day: Helium tagged 0.23.0 on 7 December, on Chromium
159.0.8154.58. Asked on 8 December, Chrome's version history still
gave 158.0.8127.107 as the newest stable version for Linux, and this
section first said that there was nothing newer to ship. That was out
of date within hours: Chrome's release blog announced 159 as stable
the same day (section 14).

## 14. 0.22.7.24 built and tested (9 December 2026)

The owner merged the fontconfig patch, built 0.22.7.24 and ran the
suite twice on it the next morning.

| Run | Pass | Fail | Skipped |
|---|---|---|---|
| Default settings, 09:12 | 35 | 0 | 11 |
| With the renderer lockdown, 09:19 | 42 | 0 | 4 |

**The patch is proved by the test that found the fault.**
`test_nothing_is_refused_after_the_lockdown`: 9 renderers with the trap
switch on reported no refused call, where 0.22.7.23 had 198 in the same
test. The patch compiled at the first attempt. It had been written
against the source as the build has it, without a compiler.

**The rest of the lockdown run** is as in section 13's second run:
descriptors within the policy in every renderer read (4, and 5 with
their own limits off), no directory or writable file in 8 renderers,
one thread at the lockdown point, 8 renderers attested and invited 35
to 62 ms after their launch, 15 ended before they were sent anything
where none could lock down, 180 of the browser's descriptors read and
none of four untraceable renderers'. The log was read whole, 343 lines.

**The default run was made with `procstat` not allowed to read
processes** (the report's new header line says so:
`unprivileged_proc_debug: 0`). Two tests that read descriptors were
skipped in it for that reason; both passed in the lockdown run, where
the setting was 1. The README says this where it says what was checked.

Not run on this build: the noise battery, the repeated lockdown runs,
the Capsicum survey, and the YouTube test (it needs `--network`).

**How long it took.** Counted to 9 December, the day the package
passed its tests:

| From | Days |
|---|---|
| The fix for the exploited bug was public (Chrome 157.0.8103.50, 9 November) | 30 |
| Chrome 158.0.8127.107, the version this release is built on (1 December) | 8 |
| Helium's tag for it (0.22.7, 4 December) | 5 |
| The day the miss was noticed and the notice went up (5 December) | 4 |

The target in section 1 is 72 hours from Helium's tag. This update
took 5 days from the tag to a tested package, of which the move to
Chromium 158 took one, the first build and its install two, and the
lockdown fault and its second build two. The next update has the
procedure of section 10 to follow, which this one did not have when it
began.

**Chrome 159 became stable the day before.** Chrome's release blog,
8 December 2026: "Stable Channel Update for Desktop", 159.0.8154.58
for Linux, 273 security fixes (6 Critical, 100 High, 100 Medium, 67
Low, counted from the post), no statement that any is exploited; and
an Extended Stable update, 156.0.8078.149, with 25. CISA's catalogue
of 8 December lists no Chromium entry newer than CVE-2026-125350. So
0.22.7.24 closes the gap that the notice of 5 December was about, and
is one Chrome security release behind on the day it is tested. The
README's notes for the release and SECURITY.md say so.

Where the next update stands by the table in UPDATING.md: Helium has a
tag on Chrome 159 (0.23.0, 7 December). FreeBSD's `www/chromium` was
at 158.0.8127.36_3 on 9 December, a major version behind Helium, so
there is no patch set to import yet. That is the case "FreeBSD's port
is a whole major behind": watch the port, and move the day it reaches
159. No notice is due under SECURITY.md's rule, which is about bugs
used in attacks.

**One fault in the procedure itself,** found while preparing the
release: step 13 changed the README and removed the security notice
before it checked that FreeBSD's package servers offer the libraries
the package needs. The check comes first now.

## 15. 0.22.7.24 published (9 December 2026)

Published on 9 December 2026 at 08:26 UTC from commit `94a5c54`, with
the package tested that day. It is the fourth signed release and the
first signed with a hardware token.

**Before publishing, the check for other people** (UPDATING.md step
13): the maintainer's machine listed 11,182 libraries offered by
FreeBSD's package servers, and the comparison with the package's own
list printed nothing. Printing nothing is also what an empty list would
give, and the step did not look; it counts both lists now. The answer
was confirmed afterwards from FreeBSD's public catalogue for
16.0-CURRENT (dated 7 December 2026, 38,696 packages, the same 11,182
libraries): of the 65 libraries the package's manifest names, 57 are
provided by packages, `libsndio.so.9.0` by sndio 1.11.0 among them, and
8 belong to the base system.

**The release as GitHub serves it,** checked the same day on Linux:

- `ssh-keygen -Y verify` against the repository's list: a good
  signature with the ED25519-SK key `SHA256:bNW/rhVdAwEqBmetjxyR9PUuGoscxCt+xWqMiKMOKs8`,
  the first token's, with `flags = 0x05`: touched, PIN given;
- the package's SHA-256 is the one the signed file lists
  (`cc2f066d...760c9ab9`), and so is the build manifest's;
- the build manifest inside the package is the published one, and
  `check-provenance` finds it built from the release commit: 32
  patches, Chromium 158.0.8127.107, Helium `9182fe6c`, no compiler
  cache;
- the package's own manifest says beryllium 0.22.7.24 for
  FreeBSD:16:amd64;
- the repository's `install.sh`, with stand-ins for `pkg` and `fetch`,
  accepts the release; refuses it when a newer version is installed;
  refuses it when another tag was asked for; refuses the package with
  one bit changed; and refuses the signed file with its version
  changed.

So SIGNING.md's part D has been done once with a real token, and the
project met the date it had set itself: a release signed with a token
before the key file was to stop being accepted on 1 January 2027.
Part E (withdraw the key file) was done the same day (section 16);
part F (the second token) is open.

**Open after this release:** Chrome 159 (section 14); the key file's
withdrawal (done the same day, section 16); the runs that were not made on this build (the noise
battery, the survey, the repeated lockdown runs, YouTube); and the
check in `publish-release` that would make step 13's library check a
rule, which has now been seen to work on FreeBSD by hand.

## 16. The key file withdrawn, the older releases taken down (9 December 2026)

What the owner did the day 0.22.7.24 was published, and what it leaves.

**The key file.** Its key was withdrawn with `release-key withdraw`
and the change merged within the hour after the release (SIGNING.md's
part E). On the main branch the first token's key is the one key the
installer accepts, the `Build machine key` is in `revoked_keys`, and
`release-key list` finds every copy in agreement. The main branch's
`install.sh`, run on Linux with stand-ins for `pkg` and `fetch` on the
files GitHub serves:

- verifies 0.22.7.24: a good signature with the token's key, and the
  package's SHA-256;
- refuses 0.20.3.21: `the signature on the release manifest does not
  verify`. 0.20.3.20 was signed with the same key.

**The older releases.** The owner took every release before 0.22.7.24
down from GitHub, on purpose: none was signed with a hardware token.
The releases up to 0.20.3.19 went first, with their tags. 0.20.3.20 and
0.20.3.21 followed in the afternoon; their tags, `v0.20.3.20` and
`v0.20.3.21`, were still in the repository when this was written, with
no release behind them. `v0.22.7.24` is the one release. Asked for one
that is gone, the installer says it finds no published release and
installs nothing. The commits those releases were built from are in the
history of the main branch as before. The notes on the older releases
were taken out of the README the same day; they are in its history
(commit `b44fb31` has them).

**So the installer takes one release, 0.22.7.24.** A Beryllium that is
installed already is not touched: it runs on, and `sh install.sh`
updates it.

**What this leaves in `install.sh`,** made for releases that are gone:

- the SHA-256 by which it knew the package of 0.20.3.18, the last
  unsigned release, when asked for it by name. With that release gone
  it matches nothing;
- `--allow-unsigned`, which with `--release TAG` takes a release on the
  checksum file beside it and checks no signature. It does not look at
  whether the release has one. Tried on a release signed with a key the
  installer does not accept: refused without the option, taken with it,
  under the line `NOT VERIFIED BY SIGNATURE`. While 0.20.3.20 and
  0.20.3.21 were on GitHub it was the one way left to install either
  with the installer. With them gone it reaches no release that needs
  it.

Neither was changed here. Whether the option goes is the owner's to
decide; SECURITY.md says what it does.

**`publish-release` and the key file.** Without `--key` the tool
signed with `~/.ssh/beryllium-release`, the key file. After the
withdrawal that default could only fail: with the file gone the tool
stopped, and with the file there the installer's own check refused what
it signed. Changed the same day: named by neither `--key` nor
`BERYLLIUM_RELEASE_KEY`, the key is the one key file in `~/.ssh` called
`beryllium-release*` whose key `allowed_signers` holds. With two such
files, one for each token, the tool lists them with their fingerprints
and stops. It does not try them in turn: it cannot see which token is
in the port, and with a single token plugged in OpenSSH sends the PIN to
that token without first asking whether the key is its own
(`sk-usbhid.c`, read and not run), so a PIN typed for the other token's
key may cost the plugged-in token one of its eight tries. Three tests
cover the choice, and five deliberate faults in it were each caught.

**The manual pages.** The page inside the package of 0.22.7.24 was
built before the withdrawal: it names the key file's key as accepted
until 1 January 2027. The page says its list is that of its release and
points to the repository for the list in force; README and SECURITY.md
say so too. Both pages also dated what 0.22.7.24 brought from
"0.20.3.22", the test build of 16 November that was never released.
Corrected in the repository the same day: the pages name 0.22.7.24,
say that releases are signed with a hardware token and that the
earlier ones are withdrawn, and `beryllium-sandbox(7)` names the font
configuration among what a renderer reads before its lockdown. A
package cannot be changed after it is signed, so the corrected pages
reach users with the next package. Publishing one for the pages alone
would mean a full build and a new revision; the next update
(Chromium 159) brings them anyway.

**The second token** (SIGNING.md's part F) was rehearsed with a
stand-in key on the main branch as it stood that afternoon:
`release-key add` changed the same seven files, the unit tests passed,
and so did the checks of the port, the key lists, the manual pages and
the feature matrix. The steps with the real token are the owner's.

**Open:** the second token until its key is merged. With one token and
no key file, a lost or locked token means no release, a security update
included, until a new token's key has been added by a commit. And the
fingerprints published somewhere this repository's credentials do not
reach.
