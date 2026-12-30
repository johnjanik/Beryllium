# Defensive regression and qualification plan

Use the [control IDs](SECURITY_CONTROL_MATRIX.md) and attach results to the exact revision under review. The [changelog](SECURITY_CHANGELOG.md) records which checks have actually run. Test on an isolated host with disposable data and loopback fixtures. Keep production profiles, private signing keys, public services and external test targets outside the test.

## 1. Review every change

Start at the repository root with the exact Helium submodule, Python 3.11 or newer, a C++17 compiler named `c++`, GNU patch (`gpatch` on FreeBSD), POSIX sh and OpenSSH with signing support. Confirm the submodule matches the gitlink. The [CI workflow](../../.github/workflows/freebsd-checks.yml) discovers the Python tests automatically. Use the same commands locally.

```sh
git rev-parse HEAD
git submodule status helium
freebsd/tools/sync-port --check
freebsd/tools/feature-matrix --check
freebsd/tools/gnargs-from-flags check
freebsd/tools/helium-linux-conditions
freebsd/tools/helium-bsd-crashpad-calls
python3 -W error::ResourceWarning -m unittest discover -s freebsd/tools/tests -v
freebsd/tests/browser/run --list
```

Review every skip. The artwork and noise self-tests have extra font and browser dependencies. Skips for missing Helium, GNU patch, compiler or signing tools leave the corresponding checks open. A successful Linux run leaves the native kernel test open. Check imported patch review debt separately with `freebsd/tools/import-bsd-patches check`. The existing review ledger is advisory.

| IDs | Automated cases in [freebsd/tools/tests](../../freebsd/tools/tests/) | Required observation and scope |
| --- | --- | --- |
| 01–03 | `test_lockdown_policy.py`, `test_lockdown_hardening.py` | Compile the applied initialization functions with controlled system responses. Check ordinary startup, single thread, order, failed snapshot, failed close, rights or stdio, missing or unsuccessful privilege controls, process limits, tracing, entry and mode readback. Required failure must return false to the checked caller. |
| 06–08 | `test_descriptor_policy.py` | Check the rights table and exercise the applied sender, receiver and socket-pair decisions. Cover direct and marked peers, permitted, unknown and directory descriptors, inert fallback, a mixed batch and a failed fallback. No batch may reach the simulated queue after an unresolved reduction. The simulated stop represents a fatal check. |
| 01–03, 06–09 | `test_sandbox_gate.py`, `test_soak.py` | Simulate live, absent, delayed and unreadable process evidence. Check mandatory test discovery, missing rows, skips, failures, hangs, changed options, previous gates, unknown versions and streak resets. |
| 12 | `test_site_isolation.py` | Test frame ownership and target selection with synthetic DevTools replies. Run the live fixture separately. |
| 13–14 | `test_gnargs.py`, `test_elf_hardening.py` | Check the port's requested release options. Exercise both NOW encodings, missing markers, truncated or inconsistent headers, wrong architecture and non-regular files. Ensure the inspector leaves the fixture unchanged. |
| 15–16, 18 | `test_patch_workbench.py`, `test_install_sh.py`, `test_release_key.py` | Validate ordering, source and package identity, modified patch sets, clean build requirements, signed release acceptance and rejection cases using test keys and substitute system commands. No release is published. |
| 17 | `test_service_url_policy.py`, `test_no_builtin_servers.py` | Check empty defaults and the combination of validity, scheme, locality, enablement and consent. The fixture substitutes URL parsing and host classification. |

For a source refresh use [UPDATING.md](../../freebsd/UPDATING.md). Set `CHROMIUM_CACHE` to the directory containing the versioned source cache. Replay the modified paths in a new temporary directory. The tool may retrieve missing Chromium sources. Verify the source version before using the cache.

```sh
work=$(mktemp -d)
freebsd/tools/patch-workbench --out "$work" --cache "$CHROMIUM_CACHE" \
  sandbox/policy/freebsd/sandbox_freebsd.cc \
  base/posix/capsicum_rights.cc base/posix/capsicum_rights.h \
  mojo/core/ipcz_driver/transport.cc mojo/core/ipcz_driver/driver.cc \
  content/browser/child_process_launcher_helper.cc \
  components/helium_services/helium_services_helpers.cc
```

Inspect the output in `$work/tree`. Require clean context, review every offset, reject fuzz or a skipped file, then rehearse the whole series before a build. The [fixture helper](../../freebsd/tools/tests/policy_fixture.py) uses only locally provided sources and applies patches to selected files. A successful extraction does not establish that the Chromium translation units compile.

## 2. Require native FreeBSD 16.0-CURRENT amd64 evidence

Record `uname -a`, `uname -K`, machine architecture, package version and digest, source revision, compiler, port options, graphics driver, display protocol and boot ID. Use an unprivileged test account. Retain kernel defaults and any site policy. If required observations are unavailable, report the test as blocked.

**Kernel rights, 03 and 07.** Run the following test on the target. Require an explicit pass for `test_native_read_only_and_empty_rights`.

```sh
python3 -m unittest discover -s freebsd/tools/tests -p 'test_descriptor_policy.py' -v
```

The native case builds a disposable child using the applied rights functions. It limits a temporary file, enters capability mode, reads back the mode, reads a byte, checks the rights ceiling, expects a write to fail with `ENOTCAPABLE` and confirms removal of all rights. Only the child enters capability mode. This covers one file policy. Inspect real browser descriptors separately.

**Build and provenance, 13–16 and 18.** Use a clean Poudriere build without compiler cache. Keep the effective GN configuration, representative compiler and linker invocations, patch log and package manifest. Supply the actual staging root and package version. Adjust the path for a non-default prefix.

```sh
binary="$STAGEDIR/usr/local/share/beryllium/beryllium"
freebsd/tools/check-elf-hardening "$binary"
freebsd/tools/check-provenance --version "$PKGVERSION" "$STAGEDIR/usr/local/share/beryllium/BUILD-MANIFEST.json"
```

The read-only [ELF inspector](../../freebsd/tools/check-elf-hardening) checks ET_DYN with DF_1_PIE, RW non-executable GNU stack, RELRO covering PT_DYNAMIC, immediate binding and absence of writable executable load segments. Exit 0 means all five markers were found, 1 means evidence is missing, 2 means unsupported, ambiguous or unreadable input. This is a manual review step. Investigate any nonzero result with the linker map and native ELF tools. Check stack protection, allocator selection, loaded libraries, live ASLR, JIT behavior and any CFI separately. Compare the packaged binary with the staged one.

Verify the release signature and package digest using [SECURITY.md](../../SECURITY.md#verifying-a-release) and independently trusted keys. With disposable fixtures also record the outcomes for an older signed version, an unexpected ABI, a withdrawn key and altered bytes. Record historical exceptions separately. Successful provenance and signature checks alone cannot establish freshness.

**Browser and renderer, 01–03, 06–10 and 12.** Use a verified installed package in a desktop session with ffmpeg. Run the [browser suite](../../freebsd/tests/browser/README.md) with temporary profiles, local fixtures and no live-site options. Run once with the shipped settings and once with renderer lockdown requested. Keep the reports separate.

```sh
results=$(mktemp -d)
freebsd/tests/browser/run sandbox permissions --results "$results/default" --ledger "$results/survey.jsonl"
freebsd/tests/browser/run sandbox permissions --lockdown --results "$results/locked" --ledger "$results/survey.jsonl"
```

- Compare each live role and the sandbox status pages with kernel evidence. Require a live renderer, successful startup log, kernel confirmation before invitation, descriptor limits and child privilege state for requested lockdown. Account for every unobservable process. Verify the existing negative initialization control records rejection before a page answers. Any unrestricted retry fails qualification.
- Descriptor inspection uses the suite's traceable renderer configuration. A separate test checks that the ordinary locked renderer resists inspection. The ledger's switch restriction applies to user-supplied arguments. Keep the harness's per-test configurations in the evidence.
- [The permission test](../../freebsd/tests/browser/tests/test_61_permissions.py) checks the fresh geolocation state on both loopback origins. Synthetic browser decisions deny, grant, revoke and reset one origin while leaving the other unchanged. It never requests a location. Permission prompts and extension grants require independent tests.
- [The frame test](../../freebsd/tests/browser/tests/test_51_sandbox.py) requires receipts from two local child documents, same-origin access only, and one distinct cross-site iframe target under the correct parent. It uses 127.0.0.1 and localhost. Validate process locks and frame-to-process assignment separately with a native instrumented build. Include redirects, navigations, process reuse and private windows.
- In a native Mojo test harness use controlled operation results on disposable handles. Verify failed reduction plus failed removal produces zero writes and zero pending messages for the batch. Check exactly-once handle disposal, channel shutdown and absence of hung waiters for active and pending links. Test successful grants and sender-only enforcement separately. A returned error alone does not prove peer teardown.
- Exercise normal text, media, shared memory and authorized file selection. Record rejects, crashes, latency and peak memory differences. Confirm the GPU report agrees with a readable process and that a renderer retains no device node. Run Mesa and NVIDIA separately.

## 3. Additional acceptance cases awaiting target work

| IDs | Controlled fixture | Acceptance condition |
| --- | --- | --- |
| 01, 04–05 | Disposable account, synthetic environment marker, optional test jail and administrator-managed MAC trial | Inventory variables per role. Record UID, mount, device, network and label scope, one permitted task, one expected policy denial and clean rollback. Repeat the renderer checks inside the jail. No shipped runtime profile is assumed. |
| 06–08 | Temporary picker file, local HTTP server, test resolver and proxy | Denial leaves the file unchanged. Limit grant to the selected file and document. Verify revocation, brokered network use and socket inventory. Separate DNS and direct traffic from proxy observations. |
| 09–11 | Local graphics and media fixtures, unpacked test extension, inert native host | Check WebGPU defaults and WebGL behavior. Refuse optional access before grant and after revocation. Exercise restart, private windows, allowed and disallowed origins, host lookup and user-host policy. |
| 13, 17 | Fresh profile and disposable saved settings, local TLS and HTTP endpoints | Compare allocator workloads and V8 startup. Verify actual GURL classification, no automatic enrollment, no fallback server, rejection of invalid schemes and expected opt-in only. Check push and component traffic separately. |
| 15–16, 18 | Clean rebuild of pinned sources, synthetic manifests and updates | Resolve version and patch review exceptions explicitly. Compare signed package contents to build records. Do not publish test artifacts or change trust roots. |

## 4. Promotion is a separate decision

Set `CANDIDATE_LEDGER` to a new private ledger path for each exact candidate. Run batches across at least three actual boots. Preserve the same ledger and use fresh results directories. For example, issue this command for one batch in a desktop session and retain its report.

```sh
freebsd/tests/browser/run --lockdown --repeat 20 --ledger "$CANDIDATE_LEDGER"
freebsd/tests/browser/run --tally --ledger "$CANDIDATE_LEDGER"
```

[Gate 3](../../freebsd/tests/browser/berytest/soak.py) requires 100 consecutive clean whole-suite lockdown runs, three boots and at least 20 windowed runs. All 14 required tests must pass. Extra supplied browser switches, missing results, required skips, failures, hangs and crashes interrupt the streak. The debugger survey and experimental utility check may skip. Named groups and ordinary launches do not qualify. Prior gates and unknown package versions cannot satisfy the criterion.

Review the actual binary, switches, test logs, boot records and ledger completeness. The tally groups by version and relies on local reports. It cannot bind a report to a binary digest or recover missing ledger writes. Investigate every gap. Retain sanitized evidence privately. Meet the [roadmap](HARDENING_ROADMAP.md) requirements and obtain independent review before any default or release decision.
