# Security regression plan

Run from a clean checkout with the pinned Helium submodule initialized. Record the commit and keep skipped checks separate from passes.

## Portable checks

```sh
python3 -W error::ResourceWarning -m unittest discover -s freebsd/tools/tests -v
freebsd/tools/gnargs-from-flags check
freebsd/tools/sync-port --check
freebsd/tools/feature-matrix --check
freebsd/tools/helium-linux-conditions
freebsd/tools/helium-bsd-crashpad-calls
freebsd/tools/check-man --require-mandoc
shellcheck -s sh install.sh freebsd/tools/publish-release freebsd/tools/gpu-probe
```

- test_gnargs.py exercises check and gen. Bad policy input must return nonzero and emit no arguments. Review changes to the 13-key expectation independently of the policy file. Compare gen --format json against the previous tool with the same --repo and --var inputs.
- test_lockdown_hardening.py supplies synthetic proccontrol answers. Under lockdown, require a renderer reading and fail on missing readings from live children. An exited helper is allowed. Keep the browser exempt.
- test_sandbox_gate.py covers mixed confinement, unreadable rights and launcher evidence. test_install_sh.py and test_release_key.py exercise installer and key decisions. These fixtures establish how tooling interprets observations.

## FreeBSD 16-CURRENT amd64

Build and install the reviewed revision on a disposable test machine. Record freebsd-version -ku, package revision, build manifest, GPU driver and desktop backend. Run as an ordinary user with throwaway profiles.

```sh
freebsd/tests/browser/run
freebsd/tests/browser/run --lockdown
```

Preserve each report separately. In the first run record actual defaults, including absence of confinement. In the second require every selected renderer in capability mode, readable policy evidence in the traceable diagnostic run, and tracing disabled in the separate normal lockdown test. Compare the GPU status with the kernel. Require successful local navigation, fonts, media and rendering. Missing observations, skips or unsupported build versions leave the corresponding claim open.

## Additional target fixtures still required

Use generated data and loopback-only servers. For each [matrix](SECURITY_CONTROL_MATRIX.md) row, record expected behavior, observed behavior, process identity and disposition. Repeat after a normal tab replacement. Test file grants on fresh temporary objects and keep a permitted operation as a positive control. Use two distinct test sites for frame placement and host permission checks. Capture the final binary properties separately from compiler intent. Record unresolved cases in the release review and redact local identifiers before sharing reports.
