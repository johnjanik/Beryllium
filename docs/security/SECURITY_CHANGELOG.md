# Security engineering changes

## 2026-12-30 · Review based on 87cd85e

- Added the [architecture review](SECURITY_ARCHITECTURE.md), [control matrix](SECURITY_CONTROL_MATRIX.md), [threat model](THREAT_MODEL.md), [roadmap](HARDENING_ROADMAP.md) and [test plan](SECURITY_TEST_PLAN.md).
- The GN tool rejects duplicate keys, malformed policy entries, an empty privacy record and unsupported privacy literals before generating output. A separate test pins the 13 reviewed settings. Future intentional changes must update that expectation. Regenerated the port copy.
- The browser test suite requires child privilege evidence when renderer lockdown is requested. A live child with no reading or a run with no measured renderer fails that check. The default survey retains its skip behavior.
- No changes to browser runtime defaults, kernel policy or package versions. AI-assisted work by OpenAI Codex.

Linux verification at 5d4f0aa ran 747 tests with 745 passes and two skips (branding master reproduction lacked uharfbuzz and the optional browser battery lacked BATTERY_TEST_BROWSER). Port synchronization, both GN policy checks, feature matrix, Helium conditions and Crashpad checks passed. Generated GN JSON matched the baseline byte for byte with identical placeholder inputs. Shell syntax and manual structure passed. ShellCheck and mandoc were unavailable. No FreeBSD build, browser run, kernel observation or release signing was performed.
