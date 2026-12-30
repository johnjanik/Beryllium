# Beryllium security architecture

**Target** FreeBSD 16.0-CURRENT on amd64. **Review base** [87cd85e](https://github.com/johnjanik/Beryllium/tree/87cd85ec558d41edd95865941f839f8da290b4cf), 30 December 2026. This is a source review. [Changes and evidence](SECURITY_CHANGELOG.md) track subsequent work. See the [control matrix](SECURITY_CONTROL_MATRIX.md), [threat model](THREAT_MODEL.md), [roadmap](HARDENING_ROADMAP.md) and [test plan](SECURITY_TEST_PLAN.md).

**At this revision a normal launch gives web renderers the user's ambient authority.** Multiple processes separate address spaces. The FreeBSD kernel restricts a renderer's namespace access only when experimental lockdown is enabled and succeeds. Even then the browser, GPU, network and storage services retain substantial authority. Keep the development warning in the [README](../../README.md) and package message.

## What gets built

1. [Makefile.helium](../../freebsd/ports/www/beryllium/Makefile.helium) identifies Chromium 158.0.8127.107, Helium 0.22.7 at [9182fe6c](https://github.com/imputnet/helium/tree/9182fe6c33ea1a8d6cd6e2ee698579e626889ddc), uBlock 1.77.4-4 and Beryllium revision 24. These identify the checkout. They say nothing about the latest secure upstream version.
2. The [port](../../freebsd/ports/www/beryllium/Makefile) applies FreeBSD's imported patches, copies Helium sources, applies Helium's series with local refreshes, then [Beryllium's series](../../patches/series). The import is based on www/chromium 158.0.8127.36_2 with two refreshes for .107. Review the resulting functions in that order. A patch header or an earlier hunk alone can describe superseded behavior.
3. [sync-port](../../freebsd/tools/sync-port) mirrors the authoritative inputs into the isolated port. Edit the originals and regenerate the mirror. [gnargs-from-flags](../../freebsd/tools/gnargs-from-flags) merges Helium, FreeBSD and option values and enforces the [privacy keys](../../freebsd/privacy/gn-privacy-keys.json). GN requests, compiled code, ELF properties and running kernel state require separate checks.
4. The [wrapper](../../freebsd/ports/www/beryllium/files/beryllium.in) checks a shared memory setting, requests no core dumps, optionally reads the foreign CDM setup and forwards arguments. It adds no sandbox switches. A Poudriere build jail ends at packaging. There is no installed runtime jail or Beryllium MAC policy.

## Where authority lives

| Principal | Authority and isolation at the review base | Checks and remaining trust |
| --- | --- | --- |
| Browser and privileged WebUI | Owns the profile, child launch, permission decisions, windows and external helpers. Runs as the desktop user. | Trust the browser to associate each IPC endpoint with its site, document and profile. The browser can still access user data. |
| Web and extension renderers | Separate Chromium processes where selected by the process model. Capsicum off unless `BerylliumCapsicumRenderer` is requested. | Site locks, origin checks and extension grants still matter inside the OS boundary. Their effective FreeBSD behavior needs integration evidence. |
| GPU and media | GPU process accesses device nodes and driver APIs. WebGPU is off by default, WebGL remains. The lockdown path avoids device-backed video frames. | Driver files, display server and device ioctls remain trusted. The GPU status patch reports this limit. |
| Network and storage | Make connections and open profile data by path. No Beryllium Capsicum policy for either service. | Chromium mediates requests and storage partitions. A privacy preference cannot confine the service process. |
| Other utilities | `BerylliumCapsicumUtilities` is off. DataDecoderService, Unzipper and FilePatcher are candidates, with an explicit test list override. Audio and capture normally have ambient access. | A utility label alone says nothing about confinement. Require a launched service, requested lockdown, kernel evidence and a working task for each one. |
| Native messaging and desktop helpers | External programs started under the user's identity. Helium also looks in Chrome host directories. BSD requests `allow_new_privs` for native messaging. | These are outside the ordinary child lockdown path. Review host manifests, allowed origins, paths, environment and inherited descriptors separately. |

The [Chromium sandbox design](https://chromium.googlesource.com/chromium/src/+/main/docs/design/sandbox.md) provides the broker/target model. Its OS implementations differ. The imported [FreeBSD sandbox file](../../freebsd/ports/www/beryllium/files/patch-sandbox_policy_freebsd_sandbox__freebsd.cc) retains the name `SandboxLinux`, preinitialization and resource-limit hooks. It supplies neither Linux namespaces nor seccomp. Chromium's [site isolation](https://www.chromium.org/Home/chromium-security/site-isolation/) can place cross-site frames out of process. Process count alone cannot establish the site lock or the absence of shared data.

## From launch to the first message

These steps refer to the applied sources in [patches/security](../../patches/security). The ordinary development path and requested lockdown have different guarantees.

1. At browser startup `CheckKernelForConfinement` uses a short-lived child to check capability mode and two signal-zero denials. It reports unknown, yes or no. This diagnostic does not certify the kernel patch level or gate the whole application.
2. `CloseSuperfluousFds` keeps standard streams and deliberate remaps, closing the rest with individual closes and `closefrom`. The launcher registers a requested confined peer. A selected utility also receives an explicit lockdown switch.
3. The child warms up resources including fonts. With lockdown requested, `LockDownRenderer` samples thread count, starts descriptor enforcement, inspects the file table, limits standard streams, applies process hardening and calls `cap_enter` followed by `cap_getmode`. The caller uses `PCHECK`. A failure on that path must end the child. At the base revision the thread count is recorded for tests. The ordinary unconfined child requests no new privileges where compiled in and logs failure. Early sandbox bypasses and diagnostic switches still exist.
4. With the default invitation feature, the launcher waits for a live child's kernel credential flag before releasing its Mojo invitation. Unknown state or a normal timeout ends the attempt. Debugger waits have separate timing. The renderer has a further channel-connect check. Selected utilities rely on the invitation check. The browser renders its measurements and limitations on `beryllium://sandbox`. Neither child logs nor an invitation prove a correct descriptor inventory.

## What the file descriptor policy covers

[Capability mode](https://man.freebsd.org/cgi/man.cgi?query=cap_enter&sektion=2) blocks global namespace operations while retaining access through open handles. [Descriptor rights](https://man.freebsd.org/cgi/man.cgi?query=cap_rights_limit&sektion=2) can only shrink. [procctl](https://man.freebsd.org/cgi/man.cgi?query=procctl&sektion=2) addresses separate concerns such as tracing and privilege gain on exec.

- Startup policy uses kernel descriptor types and socket attributes. Directories, writable regular files and devices are outside the normal renderer launch set. The policy permits read-only assets, selected unnamed Unix sockets, events, kqueues and shared memory. A type check cannot establish the user's intent to share a particular file.
- `PolicyFor` and `LimitDescriptorRights` restrict operations, fcntls and ioctls. A file explicitly delivered later can be writable. The browser must authorize the object and operation before transfer. Restricting a descriptor cannot correct an incorrect grant.
- The browser identifies confined peers by registration. Broker-created child links carry a confinement marker. Sender checks run before queueing or writing. The receiving child normally repeats limits. Check both restriction and removal outcomes. A sender must never depend on cooperative receiver code.
- Non-executable shared memory uses size-sealed memfds with a rights-limited read-only twin. The executable path is separate. Blink disk parking is disabled by default at a memory cost. This does not control OS swap or all profile writes.

## Privacy, installation and evidence

The pinned Helium tree carries extension and content-blocking changes, storage containers, and optional services. Beryllium removes built-in service, push and component fallbacks, changes fingerprinting defenses and disables crash reporting paths. Safe Browsing mode is zero. The absence of related requests trades away a protection. A local proxy observation covers only visible traffic during its sample.

[build-manifest](../../freebsd/tools/build-manifest) records inputs. [check-provenance](../../freebsd/tools/check-provenance) compares selected fields against the checkout. [publish-release](../../freebsd/tools/publish-release) signs a RELEASE manifest, which binds package digests. [install.sh](../../install.sh) verifies the signature, identity, namespace, revocations and matching asset digest for current signed installs. Trust begins with the installer and keys. A signature alone cannot prove freshness or build integrity. No in-browser updater is supplied.

The [feature ledger](../../plan/13-FEATURE-MATRIX.md), [kernel samples](../../freebsd/results/) and README report earlier runs. The 9 December package report is from one FreeBSD 16-CURRENT NVIDIA/Wayland machine. The checked-in 1 November oracle is a standalone kernel sample. Neither validates a later patch or a different kernel. Review new changes with a second person before merge as required by [CONTRIBUTING](../../CONTRIBUTING.md).
