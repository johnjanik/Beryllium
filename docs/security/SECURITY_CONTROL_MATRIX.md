# Security control matrix

Baseline [architecture](SECURITY_ARCHITECTURE.md) at 87cd85e. This review groups the [project feature register](../../plan/13-FEATURE-MATRIX.md) by trust boundary. Present means source evidence only. Partial means limited coverage or optional enforcement. Planned means no deployed control credited. Inherited means upstream design with local behavior unverified. P0 blocks a confinement claim, P1 concerns release assurance, P2 covers optional layers. Paths beginning with beryllium- refer to patches/security/*.patch.

| Control | Source assessment | Next acceptance test or decision |
|---|---|---|
| P0 Browser and renderer separation | Partial. beryllium-close-inherited-descriptors and beryllium-renderer-hardening limit child authority. Browser keeps profile access. | Compare child and browser privilege flags and descriptor classes on a fresh launch. |
| P0 Chromium launch gate | Partial. beryllium-invite-after-lockdown holds opted-in invitations. | Simulate confirmation, indeterminate status and timeout. Only confirmation may release the invitation. |
| P0 Capsicum | Partial. beryllium-capsicum-renderer and beryllium-kernel-check implement entry and observation. Default off. | Independently confirm every selected PID and repeat after renderer replacement. |
| P0 Mojo and IPC | Partial. beryllium-sender-side-rights, beryllium-sender-cut-on-child-links and beryllium-receive-limits-switch cover descriptor transfers. | Compare real received rights to a per-class allowlist on browser and child links. |
| P0 Files | Partial. beryllium-descriptor-rights and beryllium-anonymous-shared-memory restrict selected handles. | Check read-only and writable temporary regions separately, including resize restrictions. |
| P0 Network | Partial. The utility policy in beryllium-utility-lockdown excludes the ordinary network service. | Separate renderer denial checks from browser-mediated loopback navigation. Track inherited socket rights. |
| P0 GPU | Partial. beryllium-honest-gpu-sandbox-status and beryllium-webgpu-off-by-default limit claims and exposure. | Compare GPU PID status to the UI and exercise WebGL and video on each supported backend. |
| P1 Site isolation | Inherited. S-REN-12 lists testing as planned. | Observe distinct renderer assignments for distinct sites, including an embedded cross-site frame. |
| P1 Extensions | Inherited. F-WEB-10 tracks functionality. No permission enforcement result credited. | Use a local test extension to check a denied host, one explicit host grant and revocation. |
| P1 Memory safety | Partial. flags.freebsd.gn enables PartitionAlloc but disables the shim, malloc replacement and BackupRefPtr support. | Stage allocator changes separately and measure browser stability, memory use and build compatibility. |
| P1 Compiler and linker | Partial. flags.freebsd.gn selects Clang and LLD. S-SUP-02/03 leave CFI and binary evidence open. | Record final GN values and inspect installed ELF files for PIE, RELRO, immediate binding and stack protection. |
| P1 Dependencies | Partial. Helium gitlink, port distinfo and freebsd/ports/www/beryllium/BSD-PATCH-REVIEW.md record inputs. Imported patch review is advisory in CI. | Reconcile hashes on each update and require independent signoff for security-sensitive changes. |
| P1 Updates and signatures | Present for normal release installs. install.sh verifies RELEASE and package digest. Explicit exceptions exist. | Run test_install_sh.py and test_release_key.py with synthetic releases. Check refusal before installation. |
| P1 Privacy | Present. freebsd/privacy/gn-privacy-keys.json and patches/privacy/beryllium-services-off-by-default.patch govern different layers. Safe Browsing mode is 0. | Protect all 13 reviewed values and separately measure fresh-profile traffic. Disclose the loss of remote reputation checks. |
| P1 Build and release | Partial. freebsd/tools/build-manifest and freebsd/tools/publish-release support provenance. | Match source pins, generated arguments, artifact digest and signed release on an independent machine. |
| P2 Jail | Planned. S-JAL-01 describes an optional wrapper. | Test profile persistence, display access and cleanup with a disposable jail. |
| P2 MAC | Planned study under S-MAC-01. | Document residual authority and compatibility costs before proposing a kernel policy. |

The [threat model](THREAT_MODEL.md) and [roadmap](HARDENING_ROADMAP.md) describe the scope of these decisions. A passing source test never promotes a runtime status.
