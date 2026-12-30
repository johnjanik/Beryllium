# Threat model for the FreeBSD desktop build

**Scope** FreeBSD 16.0-CURRENT amd64, a regular desktop user, the overlay port, launcher, installed package and signed binary update path. Read this with the [architecture](SECURITY_ARCHITECTURE.md) and [numbered controls](SECURITY_CONTROL_MATRIX.md). Security reports follow the private process in [SECURITY.md](../../SECURITY.md).

## What matters

- Protect cookies, passwords, private tabs, local files, device access and the distinction between profiles and sites.
- Keep web input from obtaining arbitrary file, process, network, display or extension authority.
- Prevent involuntary service enrollment, unwanted disclosure in logs and unattended installation of unverified code.
- Preserve a usable browser and explicit diagnostics. When a required control fails, sacrificing that child or message is preferable to granting broader access.

## Assumptions and limits

Treat web content, subframes, downloads, extensions outside their grants, remote responses and incoming IPC arguments as untrusted. Model a renderer as potentially compromised after initialization. Assume other local accounts may exist. Parent-controlled policy, trustworthy OS credentials, kernel enforcement, the verified toolchain, authorized signing process and secure installation of the initial verifier are prerequisites.

The browser runs with the user's identity. The default development profile cannot promise OS containment of web content. Even requested renderer lockdown does not contain a compromised browser, GPU driver, network service, privileged native host or kernel. A malicious session owner can change startup options and replace their own files. X11 and access to shared desktop sockets extend the trusted environment. Device and display permissions need separate review even inside a jail.

## Decisions at trust boundaries

| Boundary and harm to prevent | Required decision | Remaining exposure and evidence |
| --- | --- | --- |
| Site A embeds site B. Avoid cross-site data disclosure. | Chromium must apply the site lock, origin checks and storage partition of the actual committed document, including redirects. | A separate iframe target covers one placement case. Verify navigations, process reuse, private windows and containers separately. Controls 01, 12. |
| Browser starts a child. Prevent ambient authority at first use. | For a requested lockdown require single-threaded setup, completed descriptor and process controls and successful capability mode. Hold the invitation for kernel confirmation. No unrestricted retry. | Feature switches, early initialization and the browser's own authority remain relevant. Check the live process and invitation order. Controls 01–03. |
| A privileged service passes a handle. Limit access to the intended object. | Validate caller, current frame, origin, permission and requested operation at the broker. Restrict the descriptor before transfer. Refuse the batch if no safe rights set is confirmed. | Type and rights checks cannot establish ownership, content or lifetime. IPC errors can interrupt a service. Test grants, denial and reclamation separately. Controls 06–07. |
| Renderer requests network, storage, media or a device. Protect user data and machine resources. | Send authorized requests through the owning service. Avoid renderer access to devices, profile directories or preconnected network sockets. | Services remain powerful. Capability mode does not police the semantics of valid IPC, resource exhaustion or timing channels. Controls 04–09. |
| Extension contacts a native program. Prevent user-level access beyond explicit grants. | Check declared permission, native host allowlisted origins, user-host policy, manifest location and executable ownership. | Compatibility lookup includes Chrome paths. Treat native binaries as separate trusted software. Controls 10–11. |
| Settings enable a remote service. Prevent ambient disclosure. | Require affirmative enablement, consent and a permitted configured server. Test push and component routing independently. | A configured operator sees requests. An idle proxy sample cannot rule out future traffic, DNS or direct sockets. Control 17. |
| Source or package crosses a machine boundary. Prevent silent substitution or rollback. | Pin dependencies, review local deltas, inspect built output, verify the release manifest and matched artifact, and record its version. | A compromised build host, bootstrap verifier or authorized signer is outside signature-only guarantees. Older signed releases can remain authentic. Controls 13–16, 18. |

## Operational response

For missing enforcement evidence, mark the control unverified, retain the candidate privately and repeat the smallest affected fixture in a clean environment. For a reproducible mismatch hold promotion, notify the maintainer through the project's private process and record the corrected commit and retest. Never publish raw profiles, kernel traces or logs containing URLs, user paths or identifying machine data.

Revisit the threat model when Chromium changes process assignment or Mojo transport, Helium changes services or component privileges, FreeBSD changes kernel ABI or graphics drivers, or a release changes its installer, trust roots or build environment.
