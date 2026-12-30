# FreeBSD hardening roadmap

The [matrix](SECURITY_CONTROL_MATRIX.md) identifies the starting state. This order follows authority and the quality of the available evidence. [Changelog](SECURITY_CHANGELOG.md) records actual delivery. No step changes the upstream pin, trust roots or release status implicitly.

## P0 · Before depending on the affected control

1. **Release maintainer, controls 15, 16, 18.** In parallel with every change, compare Chromium, Helium, FreeBSD advisories and the ports import against the exact candidate. The baseline README already records a lag. Record disposition and exposure dates using [the maintenance plan](../../plan/11-MAINTENANCE-AND-RELEASE.md). Expedite a compatible security refresh independently of sandbox work. Check the actual signed package and manifest in a clean build. Escalate unresolved patch or version decisions to the maintainer.
2. **Sandbox maintainer, 01–03.** Convert the recorded one-thread assumption into a required precondition for requested renderer and utility lockdown. Reject unreadable counts. Require the documented no-new-privileges step when hardening is selected. Preserve the ordinary launch path and diagnostic visibility. Test the applied initialization logic with synthetic system-call outcomes before a native build.
3. **IPC maintainer, 06–07.** Keep the existing per-kind reductions and inert descriptor fallback. Require a successful outcome before the transport accepts the batch. Propagate failure to ipcz and prevent further local use after unresolved reduction. Exercise direct and broker-marked peers, ordinary transfers and partial failures. Review against the pinned Chromium ownership contract. Require a second reader.
4. **Test maintainer, 01–03, 06–09, 12.** Do not count vanished or unreadable samples as proof of confinement. Add a cross-site subframe control that needs no external network or process-model switch. Verify application order and logs with offline fixtures. Repeat in both modes on the target. Preserve the distinction between survey and gate.

## P1 · Next independent changes

- **Privacy maintainer, 17.** Align the service URL consumer with its HTTPS and loopback HTTP policy. Preserve disabled defaults and test both valid and invalid profiles.
- **Port maintainer, 13–14.** Start with a read-only staged executable check and fixtures. Capture compiler and linker invocations separately. Investigate missing properties before enabling package rejection. Trial allocator hardening, then ThinLTO/CFI, with separate build and memory budgets.
- **Browser maintainer, 08–11.** Classify child environments and trusted native hosts. Design a compatibility path for existing integrations before dropping lookup roots. Measure each service separately, starting with compute-only utilities. Test a broker for storage and DNS. Keep GPU limitations visible until per-driver device permissions are measured.
- **Release maintainer, 15–18.** Track review status by imported patch digest. Require review of new security-sensitive changes while paying down old reviews. Record a build inventory, compiler versions and effective options. Evaluate authenticated metadata freshness and key recovery without adding background traffic.

## P2 · Optional outer isolation

For 04–05, trial a dedicated UID, minimal read-only jail mounts, a private profile, explicit devfs rules and restricted networking on a disposable 16-CURRENT system. Add an administrator-managed MAC policy only where the trial shows a measurable benefit. Confirm the browser works with the restricted resources. Retain Capsicum checks inside the jail. Do not change a user's global kernel settings to obtain a test pass.

## Promotion and rollback

The first implementation set targets steps 2–4 and the independent service URL and binary checks. It does not qualify a release. Keep renderer and utility experiments separate. A candidate for default renderer lockdown must meet [the project's existing criterion](../../README.md#experimental-renderer-lockdown) of 100 consecutive clean runs of the same candidate, with full logs and no unaccounted skips. Verify default switches, kernel support, failure behavior and functional coverage on FreeBSD 16-CURRENT amd64. Preserve the project's independent review requirement.

For a regression, retain the exact candidate identifier, toolchain, role, failure and sanitized logs. Hold the affected release. Revert the responsible source change and regenerate the port and ledger together, then repeat the affected tests. Never respond to a required lockdown failure by silently relaunching that process unconfined.
