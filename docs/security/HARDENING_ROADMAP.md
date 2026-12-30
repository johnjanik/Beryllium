# Hardening roadmap

Use the [matrix](SECURITY_CONTROL_MATRIX.md) for acceptance criteria and [test plan](SECURITY_TEST_PLAN.md) for commands. Work can proceed on build assurance while runtime validation is pending.

1. **Preserve reviewed inputs.** Reject ambiguous or malformed GN policy records before generation. Compare the shipped privacy set with an independently reviewed test expectation. Keep the port copy synchronized. Valid configurations must produce identical arguments.
2. **Require trustworthy measurements.** Exercise the existing sandbox gate with synthetic observations, then repeat on 16-CURRENT with and without lockdown. Require every selected renderer to be observable. Keep diagnostic runs distinct from enforcement results.
3. **Validate each privilege boundary.** Cover replacement processes, post-launch transfers, shared memory and loopback use. Trial one utility at a time. Keep GPU and network policies separate because their required resources differ. Record rendering, media, fonts and startup regressions per backend. Require independent sandbox review before changing defaults.
4. **Qualify the release.** Close the site and extension checks, audit final ELF properties, review imported patches and rehearse signing with disposable keys. Record the compiler, linker, GN arguments and dependency revisions. Hold any new assurance claim until the corresponding target evidence exists.
5. **Evaluate optional isolation.** Trial a user-selected jail with temporary data. Consider MAC only after documenting the authority still available and the cost to desktop integration. Avoid automatic host configuration.

On regression, revert the specific change and rerun its positive and negative fixtures. Never turn a required check into a skip to qualify a release.
