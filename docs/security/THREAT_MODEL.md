# Threat model for FreeBSD desktop builds

Protect profile secrets, the user's files, network identity, device access and the integrity of installed code. Assume trusted kernel, administrator, initial checkout and installer. Treat page content, media, extensions and downloaded packages as untrusted. Assume a content process can misbehave. The default build offers no kernel containment guarantee for that case.

| Boundary | Required property | Evidence to collect |
|---|---|---|
| Site to renderer | Distinct sites receive the expected process assignments and access decisions. | Site and frame IDs mapped to processes in a synthetic two-site fixture. |
| Browser to selected child | No page work before kernel confirmation. A failed launch cannot silently fall back to unrestricted operation. | Launcher events, kernel mode and replacement process state. |
| Child to privileged service | Each grant is scoped to the object and requested operation. | Descriptor class and rights before and after transfer, including subsequent transfers. |
| Extension to page | Consent limits host access and revocation takes effect. | Outcomes before, during and after an explicit grant. |
| Profile to network | Optional services stay inactive without configuration. | Local traffic observations with a new profile and a separate consented run. |
| Build inputs to package | A reviewed policy produces the intended arguments and signed bytes match the installed artifact. | Source revisions, policy checks, build manifest, signature and digest results. |

A trusted browser, display server or release signer can exercise authority beyond these child policies. Keep those dependencies explicit in release notes. Do not distribute real profiles or raw traces containing personal data. Use the private process in [SECURITY.md](../../SECURITY.md) for sensitive reports.
