# Security engineering changelog

## 30 December 2026 · Unreleased FreeBSD 16.0-CURRENT amd64 work

Review base [87cd85e](https://github.com/johnjanik/Beryllium/tree/87cd85ec558d41edd95865941f839f8da290b4cf). Source pins remain Chromium 158.0.8127.107 and Helium 0.22.7 at 9182fe6c. The [architecture and assessment](https://github.com/johnjanik/Beryllium/commit/9e90b18a8232067c00875313b71b67ea97a15016) and [priority order](https://github.com/johnjanik/Beryllium/commit/0185f92beb8f296b92eb6e71450607166efebdf8) preceded implementation. See the [updated matrix](SECURITY_CONTROL_MATRIX.md) for the scope of each control.

**Release status** No package was built, signed, installed or released. Renderer and utility lockdown remain opt-in. The normal desktop launch still lacks Capsicum confinement. No trust root, kernel setting or upstream pin changed.

### Changes to review

| Revision | Behavior and compatibility |
| --- | --- |
| [43762e2](https://github.com/johnjanik/Beryllium/commit/43762e2430d97d12591be0ccf20067791954c5dd) | Requested lockdown requires a single observed thread before the descriptor sweep and requires successful directory closes and rights limits. Hardening requires the no-new-privileges control. Affected children can stop at startup on an incompatible kernel or if thread timing changes. |
| [08efd84](https://github.com/johnjanik/Beryllium/commit/08efd84eaaa532b993974fdf5479308b44f87f15) | Keep the allowed descriptor kinds. If the normal limit fails, an inert descriptor is acceptable only after confirmed removal of all rights. Refuse the entire outgoing batch before queueing or writing if that fails. Checked receive and socket-pair paths stop on unresolved removal. The FreeBSD driver returns a failure on any false transport result, including an already closed channel. |
| [d81c32d](https://github.com/johnjanik/Beryllium/commit/d81c32d2e40fec87eb5bc4f6cc891e23419793e5) and [9be77d2](https://github.com/johnjanik/Beryllium/commit/9be77d26aa226e1141b3340a2a3a645bcfb6b4b1) | Strengthen live process, descriptor, GPU and privilege observations. Check a local cross-site iframe against a same-origin control. A host that cannot expose required observations cannot qualify. |
| [ce44177](https://github.com/johnjanik/Beryllium/commit/ce441773fb8ee562311acd72d65273760e2e303f) and [ab2382a](https://github.com/johnjanik/Beryllium/commit/ab2382ae335f5b6f399f87426190776c341caee1) | Gate 3 requires positive results for 14 named tests, a known package to meet the threshold and only the standard user-supplied lockdown switch. Old ledger entries remain available as history. |
| [76058d7](https://github.com/johnjanik/Beryllium/commit/76058d763ab16f20092463ad160166c072dff9ac) | Add release GN input assertions and a read-only FreeBSD amd64 ELF inspector. The inspector is an explicit review step. It does not run automatically during packaging. |
| [f354e02](https://github.com/johnjanik/Beryllium/commit/f354e0261671f018061de71ae82a5b9ff518e290) | Accept HTTPS or HTTP classified as local by Chromium for the optional services origin. Preserve explicit enablement, consent and empty defaults. Other saved schemes cease to work. Push uses its own validation. |
| [452cc1d](https://github.com/johnjanik/Beryllium/commit/452cc1d7af0f5204bca4304422d386fc0addd311) | Exercise web permission state for two local origins in a temporary profile, including denial, grant, revocation and reset. This test makes no location request. |

The three browser patches are listed in [patches/series](../../patches/series) and mirrored by [sync-port](../../freebsd/tools/sync-port). All three require independent review.

### Evidence collected

Host was Linux x86_64 with Python 3.12.16, GCC 14.2.0 and GNU patch. The full tool run included Inter 4.0 OTF fonts, uharfbuzz 0.57.0 and a local Chromium Headless Shell for the optional noise self-test.

| Check | Observed result |
| --- | --- |
| Tool and policy suite through unittest discovery | 775 tests, 774 passed, 1 skipped, 0 failures or errors. The skip was `test_native_read_only_and_empty_rights`, which requires FreeBSD. No target browser was involved. |
| Applied C++ policy fixtures | Passed synthetic initialization and failure decisions, sender and local handle decisions, and 112 combinations of URL and consent inputs. These use extracted functions and substitute dependencies. |
| Selected source replay | 35 patch sections applied across the seven paths in the [test plan](SECURITY_TEST_PLAN.md), zero offsets, fuzz or failures. Used the pinned Chromium files for transport, driver and launcher, empty starting files for three patch-created sources, and the Helium helper from the submodule. This covers only those paths. |
| Port and metadata | Port mirror, 171 feature entries, both GN checks with 48 arguments, 23 Helium conditions, 11 Crashpad calls and four definitions passed. Browser test discovery, two manual pages, shell syntax and ShellCheck passed. |
| BSD patch review ledger | 223 security-path imports lack a review of their current content. The ledger counts outstanding reviews. It makes no determination of defects. |

**Separate live browser controls.** The full desktop Chromium launch could not create its process singleton socket in this environment. Used Linux Chromium Headless Shell 156.0.8078.159 with background networking disabled and a loopback proxy for non-local requests. These runs used the local harness and throwaway pages. They do not measure the target browser.

- With no site-isolation override, the process list passed. Both local iframe documents answered and the document access check passed. The cross-site target assertion **failed** because the parent had no separate iframe target.
- With `--site-per-process` added for comparison, the process list and frame fixture both passed. Eight FreeBSD-only class setups were skipped in each sandbox run. Neither run qualifies for promotion.
- The independent permissions group passed without a site-isolation override. It measured exposed permission state under synthetic browser decisions. Extension grants and user prompts remain unverified.

### Required before release or stronger claims

1. Review the upstream update gap in [SECURITY.md](../../SECURITY.md) against current advisories and resolve the candidate's dependency disposition. No upstream security refresh was attempted here.
2. Build the complete port on FreeBSD 16.0-CURRENT amd64. Require the native rights test, kernel and process evidence, staged ELF and actual compiler inspection, provenance and signed-package verification. Exercise ordinary and lockdown configurations on real desktops, including GPU and media workloads.
3. Verify IPC handle ownership, shutdown and recovery with native integration tests. The pinned [ipcz driver contract](https://chromium.googlesource.com/chromium/src/+/refs/tags/158.0.8127.107/third_party/ipcz/include/ipcz/ipcz.h) calls for an error on failed transmission. A [NodeLink call site](https://chromium.googlesource.com/chromium/src/+/refs/tags/158.0.8127.107/third_party/ipcz/src/ipcz/node_link.cc) does not inspect the result. The tested batch refusal establishes no guarantee of peer disconnection or timely recovery.
4. Complete independent review and the [promotion tests](SECURITY_TEST_PLAN.md#4-promotion-is-a-separate-decision) before enabling renderer confinement by default. No qualifying FreeBSD runs were collected here.

For future entries record the revision, threat boundary, changed behavior, compatibility cost, exact host and package, passed and failed controls, skips, independent review and rollback decision. Follow the [roadmap](HARDENING_ROADMAP.md) and use the private reporting process for sensitive evidence.
