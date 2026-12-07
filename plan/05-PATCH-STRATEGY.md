# Beryllium: Source Layering and Patch Strategy

**Status:** Draft plan, no code written
**Date:** 18 October 2026; amended 1 November 2026
**Depends on:** [01-PROJECT-CHARTER.md](01-PROJECT-CHARTER.md) decisions D1 and D4

---

## 1. The problem

Beryllium has to combine four patch sources that were never designed to be
applied together, on one Chromium tree, in an order that is reproducible from a
clean FreeBSD port build:

| Source | Form | Applied by | Count at snapshot |
|---|---|---|---|
| Helium product patches (includes ungoogled-chromium, Inox, Iridium, Bromite, Debian, Brave patches) | quilt-style unified diffs listed in `helium/patches/series`, `-p1` | `utils/patches.py apply` | 347 files, 370-line series |
| FreeBSD BSD adaptations | `files/patch-<path with _ for />` unified diffs, `-p0` style (`--- file.orig` / `+++ file`) | FreeBSD ports framework `do-patch` | 1,659 files for Chromium 154 at the 18 Oct snapshot; the port is at 156.0.8078.47 on 1 Nov (count to be re-measured by the import tool) |
| OpenBSD BSD adaptations (origin of most of the above) | OpenBSD ports `patches/patch-*` | OpenBSD ports framework | tracked Chromium 155 at the snapshot; needed only when FreeBSD lags the pin |
| Beryllium security and platform patches | new, quilt-style, listed in `patches/series` | `helium/utils/patches.py apply` (second patch directory) | none yet |

Plus two tree rewrites that are not patches: Helium's binary pruning
(`pruning.list`, 1.26 MB of paths) and domain substitution
(`domain_substitution.list`, 17,490 entries, `domain_regex.list`), both of which
assume the file layout of Helium's prepared tarball.

## 2. Existing precedent: how `www/ungoogled-chromium` does it

The FreeBSD `www/ungoogled-chromium` port is the only existing example of the
ungoogled tooling inside the ports framework. Its Makefile runs, in
`pre-patch`, on the official `chromium-<ver>-lite.tar.xz`:

1. `utils/prune_binaries.py ${WRKSRC} pruning.list`
2. `PATCH_BIN=gpatch utils/patches.py apply ${WRKSRC} patches`
3. `utils/domain_substitution.py apply -r domain_regex.list -f domain_substitution.list -c ${WRKSRC}/domsubcache.tar.gz ${WRKSRC}`

and then the framework applies `files/patch-*`, which is a near-verbatim copy
of `www/chromium/files/` (1,602 files versus 1,659; the difference is the
subset that no longer applied or was not needed). The GN flags from
ungoogled's `flags.gn` are copied into the Makefile by hand ("sync with
flags.gni" comment).

What this precedent teaches:

- The ungoogled tooling works unmodified inside a port build. Python is a
  `PATCH_DEPENDS`, `gpatch` is required.
- Copying the BSD patch directory is a maintenance trap: the ungoogled port is
  three Chromium majors behind the main port precisely because every update
  means re-copying and re-fuzzing 1,600 files by hand.
- Hand-copying `flags.gn` into the Makefile invites drift. Beryllium will
  generate the GN args from `flags.gn` plus a FreeBSD fragment instead.

## 3. Beryllium layering order

The final tree is built in six stages. Each stage is reproducible on its own
and leaves a marker so the next one can refuse to run twice.

```text
Stage 0  Extract Chromium source tarball                    (ports: do-extract)
Stage 1  Prune binaries                        pruning.list (ports: pre-patch)
Stage 2  Apply BSD platform patches            files/patch-* (ports: do-patch)
Stage 3  Apply Helium series                   helium/patches/series (ports: post-patch)
Stage 4  Apply Beryllium series                patches/series (ports: post-patch)
Stage 5  Domain substitution                   domain_substitution.list (ports: post-patch)
Stage 6  Name substitution (Chromium -> Helium) utils/name_substitution.py --sub (ports: post-patch)
Stage 7  i18n, version, resources, downloaded deps (ports: post-patch / pre-configure)
```

Stages 1, 3, 5, 6 and 7 are exactly helium-linux's `shared.sh` sequence
(prune, patches, domsub, name substitution, i18n, version, resources); stage 2
and stage 4 are the Beryllium insertions.

Why this order and not the ungoogled port's order:

- **BSD patches before Helium patches (stage 2 before 3).** The BSD set is
  imported from FreeBSD/OpenBSD and must keep applying to a pristine Chromium
  tree so it can be re-synced mechanically. Helium's 347 patches are the
  smaller and more actively curated set, and Helium's maintainers already
  refresh them against every Chromium bump; rebasing them over the BSD set is
  the cheaper direction. Conflicts between the two are expected to be rare,
  since Helium's patches touch UI, prefs and services while the BSD set touches
  `base/`, `sandbox/`, build files and `*_linux.cc`; the 2 Helium patches that
  touch Linux-specific files (`chrome/common/chrome_paths_linux.cc`,
  `components/crash/core/app/crashpad_linux.cc`,
  `chrome/browser/ui/color/linux/native_chrome_color_mixer_linux.cc`,
  `chrome/common/importer/firefox_importer_utils_linux.cc`,
  `chrome/browser/extensions/api/messaging/launch_context_posix.cc`) are the
  first candidates for the conflict matrix.
- **Beryllium security patches after both (stage 4).** The Capsicum code
  modifies `sandbox/policy/freebsd/sandbox_freebsd.cc`, a file that only exists
  after the BSD patch that creates it. It also touches process launching and
  shared memory, which the BSD set modifies.
- **Domain substitution last (stage 5).** Substitution rewrites Google
  hostnames across the tree into `qjz9zk` placeholders. Running it last means
  the BSD patches cannot reintroduce unsubstituted hostnames and the
  substitution list only ever has to match one final layout. The FreeBSD port's
  own `google_api_key` is dropped, not substituted; see
  [07-PRIVACY-INVARIANTS-PLAN.md](07-PRIVACY-INVARIANTS-PLAN.md).

This differs from the ungoogled port, which patches before the BSD set and
substitutes before the BSD set. The choice is deliberate and must be validated
in Phase 1 by building both orders once if stage 3 produces more than a handful
of conflicts; the roadmap budgets that experiment.

## 4. Where each layer lives in the repository

```text
Beryllium/
  helium/                             # submodule: Helium's patches/series, flags.gn, lists, utils/ (never edited);
                                      # from 0.22.7 also chromium/: Helium's own source files, whole
  patches/
    series                            # Beryllium series, applied after helium/patches/series
    platform/                         # FreeBSD counterparts of helium-linux's 7 platform patches
                                      # (branding, binary rename, default theme, crash, paths)
    branding/                         # Beryllium naming, icons, credits
    ui/                               # fixes to Helium's interface code (not FreeBSD-specific)
    privacy/                          # Beryllium's privacy defaults over Helium's (services off, no Helium servers)
    security/
      capsicum/                       # renderer and utility confinement
      launcher/                       # descriptor hygiene at child launch
      shm/                            # capability-safe shared memory
      diagnostics/                    # chrome://sandbox status, structured failure logs
  flags.freebsd.gn                    # FreeBSD GN fragment
  revision.txt                        # Beryllium platform revision
  freebsd/ports/www/beryllium/
    Makefile, distinfo, pkg-descr, pkg-plist, pkg-message
    files/
      patch-*                         # imported BSD set, never hand-edited
      beryllium.in, beryllium.desktop.in
    files/IMPORTED-FROM               # FreeBSD ports commit + OpenBSD ports commit + date
  freebsd/tools/
    import-bsd-patches                # sync files/patch-* from a ports checkout, record provenance,
                                      # emit the security-path review diff (RT-10)
    gnargs-from-flags                 # emit GN args from helium/flags.gn + flags.freebsd.gn
    patch-matrix                      # produce the conflict matrix (section 6)
    build-manifest                    # emit the per-build provenance manifest
```

Since Helium 0.22.7 (5 December 2026) a layer has a second form. The
files that are Helium's own, 305 of them, are no longer made by its
patches: they lie whole in `helium/chromium/`, and Helium's patch script
copies them into the tree before the first patch of stage 3, from the
`chromium/` directory beside the patches directory it is given. Its
Linux, macOS and Windows patches are part of the one series, and the
Linux ones take effect on FreeBSD wherever they use GN's `is_linux`.
Three things follow for Beryllium. The port stages `chromium/` beside
its staged copy of the patches, and stops if the copy did not happen.
A Beryllium patch can change one of those files like any other, since
stage 4 comes after the copy. And every tool that reads Helium's code
has to read the whole files as well as the patches
(`helium-linux-conditions`, `helium-bsd-crashpad-calls`, and the two
tests `test_branding_names.py` and `test_no_builtin_servers.py`).

Rules:

1. `files/patch-*` is write-only for the import tool. A FreeBSD-specific fix
   that is not yet in FreeBSD ports goes into `patches/platform/` and
   is submitted upstream to `chromium@FreeBSD.org`; when it lands, the next
   import removes the local copy.
2. Every Beryllium patch starts with a header block: purpose, which stage it
   depends on, upstream bug or thread if any, the Chromium revision it was last
   refreshed against, and the test that covers it. Helium's
   `devutils/validate_patches.py` and `check_patch_files.py` are extended to
   require that header for Beryllium's `patches/` (run from the submodule
   against Beryllium's directory, never by editing Helium's copies).
3. A patch that touches process creation, IPC, descriptor passing, shared
   memory, the GPU process, the network service or sandbox setup carries a
   `security-review: required` line and cannot merge without a second reader
   (spec section 14).

## 5. Importing the BSD set

The FreeBSD port's `files/` and the OpenBSD port's `patches/` are the same
lineage; FreeBSD's copies carry the OpenBSD `.orig` timestamps, and the files
`patch-sandbox_policy_openbsd_sandbox__openbsd.{cc,h}` are present in the
FreeBSD port unchanged.

On 1 November 2026 FreeBSD's port is at 156.0.8078.47 and the pin at
156.0.8078.79, so the first import is a copy of the FreeBSD set plus fixes
for any patch the point-release difference breaks; the OpenBSD step is not
needed. The procedure below is kept for the case where FreeBSD lags a major
again. At the 18 October snapshot (OpenBSD at 155, FreeBSD at 154) it would
have combined:

- the OpenBSD 155 set, converted to FreeBSD naming
  (`patch-path_with_underscores`) and `-p0` form, as the base, and
- the FreeBSD-only deltas from the 154 set (anything in FreeBSD's `files/`
  whose OpenBSD counterpart is absent or different: FreeBSD-specific files such
  as `patch-base_process_process__metrics__freebsd.cc`,
  `patch-base_system_sys__info__freebsd.cc`, the `sandbox_freebsd.*` stub, the
  ALSA/OSS and `libepoll-shim` bits, and anything referencing `${LOCALBASE}`).

The import tool records the two source commits and produces three lists:
applied cleanly, applied with fuzz, failed. Fuzzed and failed patches are
reviewed by hand and the result is committed with the provenance file.

"Never hand-edited" must not mean "never read" (RT-10). The import tool also
emits the diff, against the previous import, of every patch that touches a
security-relevant path: `sandbox/`, `base/process/`, `base/memory/`,
`mojo/`, `ipc/`, `content/browser/child_process_*`,
`content/browser/renderer_host/`, `services/network/`,
`third_party/boringssl/`. CI refuses the import until a review record
(reviewer, date, notes) exists for each changed patch in that set. Every
upstream reference (ports commits, Helium tag) is pinned by commit hash, since
tags can be moved. From
then on the FreeBSD port's own catch-up to 155 (which will happen on its own
schedule) is diffed against Beryllium's import and reconciled.

When Beryllium and FreeBSD are on the same Chromium version, the import is a
straight copy and the OpenBSD step is skipped.

## 6. The patch conflict matrix

Phase 0 produces `freebsd/PATCH-MATRIX.md`, generated by `freebsd/tools/patch-matrix`.
One row per (patch, file) pair where more than one layer touches the same file:

| Column | Meaning |
|---|---|
| File | Chromium path |
| Layers | Which of BSD / Helium / Beryllium touch it |
| Hunk overlap | none / adjacent / overlapping (computed from hunk ranges) |
| Semantic risk | none / build-only / behavioural (hand-assessed) |
| Resolution | which layer owns the merged hunk, or "split" |
| Test | the test that proves the merged behaviour |

The matrix is regenerated on every Chromium bump and the diff is part of the
update review. Rows with behavioural risk that have no test block the update.

Expected hot spots, from the file inventories collected at the snapshot:

- `components/crash/core/app/crashpad_linux.cc` and the crashpad `BUILD.gn`
  files: Helium's `crash-reporter-privacy-tweaks` and `crash-reporting-prefs`
  versus the BSD crashpad build patches. Beryllium's platform decision (crash
  uploads off, local dumps on) is implemented here.
- `chrome/common/chrome_paths_linux.cc`: Helium's profile naming versus the BSD
  path patches. Beryllium's profile directory name goes here too.
- `sandbox/policy/sandbox_type.cc` and the `*_sandbox_hook_linux.cc` files:
  BSD stubs versus the Capsicum policies.
- `base/memory/platform_shared_memory_region_posix.cc`: BSD adds the
  `executable` parameter; Beryllium changes the creation path to a
  capability-safe one.
- `content/browser/child_process_launcher_helper_linux.cc`: BSD removes the
  zygote; Beryllium adds descriptor hygiene at launch.

## 7. Refresh procedure per Chromium update

The procedure as it is carried out, command by command, is
[freebsd/UPDATING.md](../freebsd/UPDATING.md) (7 December 2026). The
steps below are the plan it grew from.

1. Helium publishes a release tag with a new `chromium_version.txt` and a
   refreshed series. Beryllium moves the `helium` submodule to that tag; there
   is no merge.
2. Fetch the new Chromium tarball, run stages 0 to 1.
3. Re-import the BSD set for the new version (section 5). If neither BSD port
   has reached the version yet, Beryllium waits unless a security advisory
   forces the update, in which case the maintainer forward-ports the failing
   BSD patches by hand and tags the build as `prerelease`. This fast path is
   rehearsed before it is needed, since the turnaround target for security
   releases (document 11, RT-11) depends on it.
4. Apply stage 3 and 4 with `utils/patches.py apply`; refresh failed patches
   with quilt as Helium's CONTRIBUTING guide describes.
5. Regenerate the matrix and `flags` diff; review both.
6. Run the sandbox and privacy regression suites
   ([08-TESTING-AND-VERIFICATION.md](08-TESTING-AND-VERIFICATION.md)).
7. Update `freebsd/ports/www/beryllium/distinfo`, bump the platform revision,
   write the build manifest, tag.

## 7a. Conflicts between the BSD set and Helium's series (as built, 2 November 2026)

The first Poudriere builds showed the order in section 3 works for the BSD
set (all 1,696 patches applied to Chromium 156.0.8078.79) and that Helium's
patches, written against unmodified Chromium, can fail where a BSD patch
changed their context lines (typically `|| BUILDFLAG(IS_BSD)` added to an
`#if`). Since nothing in `helium/` is edited, such a Helium patch gets a
Beryllium **refresh**: a corrected copy at
`patches/helium-refresh/<same path as in helium/patches>`, which the port
lays over a copy of Helium's patch directory before applying the series.

- `freebsd/tools/patch-conflicts` replays every file both layers touch,
  with Helium's patch options, and finds the failures without a full
  checkout. With `--write-refresh` it writes refreshes by three-way line
  merge: edits on different lines merge even when adjacent; where Helium
  deletes a block containing a BSD edit, or rewrites it with code free of
  platform conditionals, Helium's version wins and the tool lists it for
  review; anything else is left for a hand merge. A section a refresh
  leaves out is one the BSD set already makes identically.
- Each refresh starts with `Original sha256:` of the Helium patch it
  replaces. `freebsd/tools/sync-port --check` (and CI) fails when Helium
  changes a refreshed patch, so a refresh never silently outlives its
  original.
- Per Chromium or Helium update, step 4 of section 7 becomes: run
  `patch-conflicts`, review its notes, `--write-refresh`, then `sync-port`.

First result (Helium 0.20.3 on the BSD set from ports `6ad3e0c8`): 13 failing
sections in 10 Helium patches, all refreshed mechanically, 4 by the
"Helium's version wins" rule (each checked by hand: Helium removes the same
`#if` guards on Linux), 0 hand merges; 449 sections then apply.

The second kind of conflict does not fail at patch time. Code that Helium
*adds* is written for Linux, Windows and macOS, so its
`BUILDFLAG(IS_LINUX)` conditions are false on FreeBSD and the code takes
the Windows/macOS branch, while GN (`is_linux` true on BSD) still compiles
the Linux source files. The fourth build stopped at 89% on exactly this
(Helium's importer called `GetArcUserDataFolder()`, which exists only on
Windows and macOS). `patches/platform/beryllium-bsd-helium-linux-conditions.patch`
adds `|| BUILDFLAG(IS_BSD)` to every such condition, as the FreeBSD port
does for Chromium's own code, and `freebsd/tools/helium-linux-conditions`
(run in CI) fails when a Helium update adds or changes one, until it is
reviewed in `freebsd/helium-linux-conditions.json` (`bsd-like-linux`,
checked against the patch, or `linux-only` with a reason). GN's and grit's
`is_linux` need no change: GN's is true on BSD, and the BSD set already
patches grit's.

A third kind fails only at the final link: Helium code calling functions
whose only definition is in a file the BSD set removes from the build. The
fifth build compiled all 54,881 steps and then could not link `chrome`
because Helium's crash reporting calls four functions from `crashpad.cc`,
which FreeBSD does not build (there is no Crashpad on FreeBSD).
`patches/platform/beryllium-bsd-no-crashpad.patch` adds `crashpad_bsd.cc`
with definitions that state the FreeBSD situation (no reports, no uploads),
and `freebsd/tools/helium-bsd-crashpad-calls` (run in CI) fails when Helium
calls a `crash_reporter::` function that has neither a FreeBSD definition
nor a reviewed reason to link.

## 8. Upstreaming policy

| Change type | Destination |
|---|---|
| Generic FreeBSD build or runtime fix | FreeBSD ports `www/chromium` (and OpenBSD when relevant), via `chromium@FreeBSD.org` |
| Capsicum sandbox implementation | Beryllium first; offered to FreeBSD ports once stable, since `www/chromium` would benefit directly. Chromium upstream acceptance is unlikely without a Chromium-side owner and is not planned. |
| Helium feature adaptations that are platform-neutral | Stay in Beryllium; no upstream contributions are planned (charter D8, decided 1 November 2026) |
| Beryllium branding and policy defaults | Stay in Beryllium |
