# Security policy

Beryllium is a development-stage browser. By default no Beryllium process
is confined, which the [README](README.md#status) says first and which
`beryllium://gpu` confirms; an experimental renderer lockdown exists and
is off by default. The README's
[sandbox status table](README.md#sandbox-status-of-this-release) says,
for every release, what is enforced and what is not; the
[feature matrix](plan/13-FEATURE-MATRIX.md) says the same per feature,
with what is implemented, built and tested. Please read them before
reporting: much of what a sandbox would prevent is known, documented and
being built, and the list of what is still missing is kept current in the
README under "Still to finish".

## Supported versions

Only the latest release is supported. A fix ships as a new release; older
releases are not patched.

| Version | Supported |
|---|---|
| The latest release (FreeBSD 16.0-CURRENT amd64 packages); the README names it | yes |
| earlier releases | no: update |

Packages are published for FreeBSD 16.0-CURRENT on amd64. Building from
source on other FreeBSD versions is supported on a best-effort basis.

When the latest release is known to lack the fix for a bug that is being
used in attacks, the README and a section here, "Known vulnerabilities
in the latest release", say so, from the day it is known until a
release has the fix. There is no such section now: as of 9 December
2026 no bug that is being used in attacks is known to be unfixed in the
latest release, 0.22.7.24. That release is not level with Chrome,
though. Chrome 159.0.8154.58 became Chrome's stable release on 8
December 2026 with 273 security fixes, 6 of them rated Critical, which
0.22.7.24 does not have; Google's notes say of none that it is being
used in attacks, and CISA's catalogue listed no new Chromium entry that
day. The next update follows Helium 0.23.0, which is built on Chrome
159, once FreeBSD's Chromium port has reached 159. The notices of the
past are kept below.

## Past notices

### 5 to 9 December 2026: 0.20.3.21 and CVE-2026-125350

This stood here and at the top of the README from 5 December 2026 until
0.22.7.24, which has the fixes. It is kept as it was written, with its
last three paragraphs brought up to date.

**0.20.3.21 lacks the fix for a browser bug that is being used in
attacks, and several hundred other security fixes.** It was released on
16 November 2026 and is built on Chromium 156.0.8078.79, which Google
published on 29 October 2026. Every earlier release lacks them too.

- **CVE-2026-125350, use after free in XML, rated High.** Fixed in
  Chrome 157.0.8103.50 on 9 November 2026. Google's release note says:
  "Google is aware that an exploit for CVE-2026-125350 exists in the
  wild." CISA added it to its Known Exploited Vulnerabilities catalogue
  on 10 November 2026 and describes it as letting a remote attacker
  "execute arbitrary code inside the sandbox via a specially crafted
  webpage". Google also fixed it on the Chromium 156 branch
  (156.0.8078.96, 9 November), which shows that 156.0.8078.79 has the
  bug.
- **What that means in Beryllium.** "Inside the sandbox" is the process
  that shows the page. By default Beryllium confines no process, so code
  running there has your account's access to your files and the network.
  Chrome's sandbox would stand between such code and the system;
  Beryllium's default has nothing there.
- **The other fixes.** Chrome's stable channel has had six security
  releases since 156.0.8078.79: 157.0.8103.38 (3 November), 157.0.8103.50
  (9 November), 157.0.8103.78 (11 November), 158.0.8127.36 (17
  November), 158.0.8127.88 (23 November) and 158.0.8127.107 (1
  December). Their notes count 211, 9, 83, 204, 1 and 229 security
  fixes, 737 together, and rate 40 of them Critical. One of the Critical
  ones is CVE-2026-134401, improper input validation in Variations (23
  November). Some of the 737 are for code newer than 156. In the same
  weeks Google made five updates to the Chromium 156 branch itself, the
  last one 156.0.8078.129 on 1 December, with 314 fixes, 23 of them
  rated Critical; 0.20.3.21 has none of those either. Google keeps the
  details of most of these bugs restricted, so nothing is known here
  about whether Beryllium's configuration changes what any of them can
  reach. Assume it does not.

**What to do.** Update to 0.22.7.24 or a later release. 0.20.3.21 was
not patched: as the table above says, a fix ships as a new release. It
and every earlier release were taken down from GitHub on 9 December
2026.
Until you have updated, do not open web pages you do not trust in
0.20.3.21 or an earlier release. The experimental renderer lockdown
(`--enable-features=BerylliumCapsicumRenderer`, described in the
README) puts the process that shows a page in capability mode, where
it cannot open a file by name or make a network connection. It was not
tried against this exploit, it is not a complete sandbox, and it does
not fix the bug.

**The update.** 0.22.7.24 is based on Helium 0.22.7 and Chromium
158.0.8127.107, which has every fix named above. Its sources were in
this repository from 5 December 2026. A first build, 0.22.7.23, was
made on 7 December and tested on 8 December; with the experimental
lockdown on, one test found a fault, which 0.22.7.24 corrects. On
0.22.7.24 the test suite passed with default settings and with the
lockdown on 9 December 2026.

**How late this was.** The fix for the exploited bug was public on 9
November, and Helium had it on 10 November (0.21.2). Beryllium released
0.20.3.21 a week later without it, and nothing in the project's process
noticed until 5 December. 0.22.7.24 was tested on 9 December: 30 days
after the fix was public, 8 days after the Chrome release it is built
on, and 5 days after Helium's tag for that release. The target is a
release within 72 hours of a Helium release that carries security
fixes ([plan/11](plan/11-MAINTENANCE-AND-RELEASE.md) section 1);
section 9 there records this miss and what changed, and
[freebsd/UPDATING.md](freebsd/UPDATING.md) is the procedure written
because of it.

Sources: Chrome Releases, "Stable Channel Update for Desktop" of
[3 November](https://chromereleases.googleblog.com/2026/11/stable-channel-update-for-desktop.html),
[9 November](https://chromereleases.googleblog.com/2026/11/stable-channel-update-for-desktop_018223192.html),
[11 November](https://chromereleases.googleblog.com/2026/11/stable-channel-update-for-desktop_01744469280.html),
[17 November](https://chromereleases.googleblog.com/2026/11/stable-channel-update-for-desktop_01699533288.html),
[23 November](https://chromereleases.googleblog.com/2026/11/stable-channel-update-for-desktop_01734282054.html)
and
[1 December 2026](https://chromereleases.googleblog.com/2026/12/stable-channel-update-for-desktop.html),
and "Extended Stable Update for Desktop" of 9, 11, 17 and 23 November and
[1 December 2026](https://chromereleases.googleblog.com/2026/12/extended-stable-update-for-desktop.html);
CISA's
[Known Exploited Vulnerabilities catalogue](https://www.cisa.gov/known-exploited-vulnerabilities-catalog),
version 2026.12.04. The counts are those the release notes state, read
on 5 December 2026.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting for this repository:
<https://github.com/johnjanik/Beryllium/security/advisories/new>. It
reaches the maintainer and nobody else, and the report can become a
published advisory later with credit to you. Do not open a public issue
for something exploitable; ordinary bugs go in
[issues](https://github.com/johnjanik/Beryllium/issues) as the README
describes.

A useful report says:

- the Beryllium version (`beryllium://version`, or `pkg info beryllium`)
  and the FreeBSD version (`freebsd-version -ku`);
- whether the renderer lockdown was switched on
  (`--enable-features=BerylliumCapsicumRenderer`);
- what you did, what happened, and what the impact is (what a page or a
  compromised process can reach that it should not);
- if the test suite is relevant, its `report.txt`
  (`freebsd/tests/browser/run`; it uses throwaway profiles and reads
  nothing of yours. The report does hold your machine's host name, on its
  third line, and the diagnostic survey holds paths with your user name;
  remove them if you prefer).

What to expect: an acknowledgement within 3 days and an assessment
within 7; the timeline for a fix or a mitigation is told to you after the
assessment, and the report is published 90 days after it was received
whatever the state of the fix, or earlier by agreement. Beryllium has one
volunteer maintainer, so these are targets, not guarantees; a report that
is being worked on gets an update at least every two weeks. Credit is
given in the release notes and the advisory unless you ask otherwise.

There is no separate email address or PGP key yet; when there is, it will
be listed here.

## What is in scope

- Beryllium's own patches (`patches/`), the FreeBSD port
  (`freebsd/ports/www/beryllium`), the tools (`freebsd/tools/`,
  `branding/tools/`), `install.sh`, the release process
  (`freebsd/tools/publish-release`) and the browser test suite.
- A way past the renderer lockdown when it is switched on: a confined
  renderer reaching a file, a socket, a process or a kernel service that
  the policy in [plan/06](plan/06-SECURITY-MODEL.md) says it must not.
- A false security claim: a status page, a release note, the README or a
  test saying something is confined, limited or verified when it is not.
  Beryllium's position is that an honest "not confined" is a feature and
  a false "confined" is a vulnerability.
- Anything in the build or release path that would let a package differ
  from the commit it claims to be built from (see "Verifying a release").

## What is upstream

Beryllium is Chromium, built from [Helium](https://github.com/imputnet/helium)
with Beryllium's patches on top. Most of the code is not ours.

- **Chromium** vulnerabilities (V8, Blink, the network stack, codecs...):
  report to the [Chromium security team](https://www.chromium.org/Home/chromium-security/reporting-security-bugs/).
  Beryllium follows Helium's Chromium version and rebuilds when Helium
  does ([plan/11](plan/11-MAINTENANCE-AND-RELEASE.md) section 1); the
  Chromium version of each release is in the README and in the release's
  build manifest. A Chromium security release therefore reaches Beryllium
  users with a lag, which the project treats as a security property to
  measure and shorten, not as acceptable.
- **Helium's patches**, as shipped in Beryllium (the privacy features,
  the services switch, the user interface changes): handled here, like
  Beryllium's own patches. Beryllium is independent of Helium and does
  not forward reports to it ([charter D8](plan/01-PROJECT-CHARTER.md));
  if the problem is in Helium's code and affects Helium too, you are
  welcome to tell Helium yourself.
- **FreeBSD** (the kernel, Capsicum, the ports framework): report to the
  [FreeBSD security team](https://www.freebsd.org/security/). A FreeBSD
  advisory that touches Capsicum, process control, descriptors or shared
  memory triggers the checklist in plan/11 section 4 and is recorded in
  [freebsd/ADVISORIES.md](freebsd/ADVISORIES.md).

If you are not sure where a problem belongs, send it here. If it belongs
to Chromium or FreeBSD you will be told where, and with your consent the
maintainer files it there.

## Verifying a release

- Releases are signed with a key that is not on GitHub. From 0.22.7.24
  the key is held in a hardware token. A release carries `RELEASE`,
  which names it (version, tag, commit, date) and lists the SHA-256 of
  each of its files, and
  `RELEASE.sig`, the signature of that file. `install.sh` verifies the
  signature, then that the release is the one asked for and not older
  than the one installed, then the package's digest and version, before
  anything runs with privileges, and installs nothing that fails.
  `sh install.sh --verify-only` does the checks and stops.
- The release keys are listed by fingerprint under
  [The release keys](#the-release-keys) below. How to check a release by
  hand and how a key is withdrawn are in
  [freebsd/release-keys](freebsd/release-keys/README.md).
- What signing does not cover: whoever can change this repository's main
  branch can change the installer and the key list together, and a
  compromised build machine builds a package that is then signed.
- Which releases the installer takes: 0.22.7.24, the first release
  signed with a hardware token's key, and what follows it. Every
  release before it was taken down from GitHub on 9 December 2026.
  0.20.3.19 to 0.20.3.21 were signed with a key file on the build
  machine. That key was withdrawn the same day, and the installer
  refuses a release signed with it, wherever a copy comes from. The
  releases before those were not signed.
- One option of the installer skips the signature check:
  `--allow-unsigned`, which goes only with `--release TAG` and never
  with the latest release or with `--from`. It was made for the
  releases from before signing began. It takes the named release from
  GitHub on the checksum file published beside it and nothing more, and
  prints that it does. No release is left on GitHub that needs it. The
  installer also still carries the SHA-256 of the package of 0.20.3.18,
  the last unsigned release, which it took by name without that option;
  with that release gone the digest matches nothing.
- Every package carries `/usr/local/share/beryllium/BUILD-MANIFEST.json`,
  also published with the release: the version, the Chromium and Helium
  versions, the imported FreeBSD patch set and the SHA-256 of every
  Beryllium patch. The release tool refuses a package whose manifest does
  not match the commit the release names
  (`freebsd/tools/check-provenance`). It also refuses a package built with
  a compiler cache (`compiler_cache` in the manifest, from 0.20.3.19): in a
  release, every object file came from the compiler during that build.

### The release keys

All sign under the name `release@beryllium`:

<!-- release-keys: begin (written by freebsd/tools/release-key; do not edit) -->
- `SHA256:bNW/rhVdAwEqBmetjxyR9PUuGoscxCt+xWqMiKMOKs8`: YubiKey 5C NFC, token 1 (ED25519-SK, a hardware token). Accepted from 7 December 2026.
- `SHA256:9zkU3B7YoVUfovVInqwiTDmBSBGvAsPewIU6C5ZYjds`: YubiKey 5C NFC, token 2 (ED25519-SK, a hardware token). Accepted from 8 December 2026.
<!-- release-keys: end -->

A hardware token's key cannot leave the token, and each signature needs
the token, its PIN and a touch. A key that is a file can be copied by
code running as the maintainer on the build machine. The first three
signed releases, 0.20.3.19 to 0.20.3.21, were signed with such a file
(`SHA256:WqmnUvCQV4s8rrrKuaM7zov/qa8jzHgTPQPfkJI99lc`). It was accepted
until 1 January 2027 at the latest, and was withdrawn on 9 December
2026, the day the first release signed with the token was out: the
installer refuses every signature made with it. Two tokens are meant to
be on the list above, one of them kept elsewhere as a spare: while there
is one, losing it means no release can be signed before a new key has
been added here.

The same fingerprints are in the manual page installed with the package
(`man beryllium`), and the notes of each release name the key that
signed it; compare them. The manual page of 0.22.7.24 was built before
the withdrawal and still names the key file's key, as accepted until
1 January 2027. The list here is the one in force.
- The design, with what was tried against it, is in
  [plan/18](plan/18-REMAINING-WORK.md) section 5 (review finding BER-06
  of [plan/16](plan/16-ADVERSARIAL-REVIEW-2026-11-07.md)).

## Reviews

Read the [FreeBSD security architecture](docs/security/SECURITY_ARCHITECTURE.md)
and [control matrix](docs/security/SECURITY_CONTROL_MATRIX.md) for the scope
of each protection. The [test plan](docs/security/SECURITY_TEST_PLAN.md)
and [change record](docs/security/SECURITY_CHANGELOG.md) separate source
checks from evidence collected on the target system.

Changes that touch process creation, IPC, file descriptors, shared memory,
the GPU process, the network service or sandbox setup are marked
`security-review: required` in their patch header and need a second
reader before they ship. External reviews are welcome: the first, an
adversarial assessment of 7 November 2026, and what changed because of it,
is recorded in [plan/16](plan/16-ADVERSARIAL-REVIEW-2026-11-07.md), and
future ones will be recorded the same way.

## Dependencies

What Beryllium is built from is pinned in the repository: the Helium
commit (the `helium` submodule, with its Chromium version), the FreeBSD
ports patch set (`freebsd/ports/www/beryllium/files/IMPORTED-FROM`) and
the GitHub Actions used by CI (by commit). Dependabot watches the Actions
(`.github/dependabot.yml`). The Python and Node tools used to generate
artwork and check the repository take their libraries from FreeBSD
packages or the developer's system and are not part of the browser.
