<div align="center">
    <picture>
        <source media="(prefers-color-scheme: dark)"
            srcset="artwork/wordmark/beryllium-wordmark-on-dark.svg" />
        <img src="artwork/wordmark/beryllium-wordmark-on-light.svg"
            title="Beryllium Browser" alt="Beryllium Browser" width="420" />
    </picture>
    <p>
        A privacy-focused browser for FreeBSD.
        <br>
        Built natively, to be confined with FreeBSD's own security primitives.
    </p>
</div>

Beryllium is a Chromium-based browser built from source as a native FreeBSD
application and installed as an ordinary `pkg` package. Its privacy patch
set is derived from the GPL-3.0 code of the Helium browser. Its goal is to
give Chromium on FreeBSD the process sandbox it lacks today, built on
Capsicum. Beryllium is an independent project; see
[Origin and independence](#origin-and-independence).

## Status

> [!WARNING]
> **Development build, no sandbox yet.** Beryllium works for everyday
> browsing, but by default no Beryllium process is confined: like the
> stock FreeBSD Chromium, a compromised web page has the same access to
> your files and network as you do. `beryllium://gpu` says so
> ("Sandboxed: false"). An experimental renderer lockdown can be switched
> on ([below](#experimental-renderer-lockdown)); it is not yet a complete
> sandbox. Do not rely on Beryllium to contain an attack yet.

Current release: **Beryllium 0.22.7.24**, based on Chromium 158.0.8127.107
and Helium 0.22.7. It is a security update: if you run 0.20.3.21 or an
earlier release, install this one
([New in 0.22.7.24](#new-in-022724-since-020321)).

It is the one release to install, and the one the installer takes. The
releases up to 0.20.3.19 are no longer on GitHub; the key that signed them was withdrawn on
9 December 2026, and the installer refuses them ([Install](#install)).
The notes on the older releases have been removed as these releases were not signed with hardware encryption keys. 

- **Packages:** FreeBSD 16.0-CURRENT, amd64. Other FreeBSD versions: build from source (below).
- **Checked on:** FreeBSD 16.0-CURRENT, NVIDIA GeForce RTX 5090 Laptop GPU (driver 595.99.02), KDE Plasma on Wayland. On the package of 0.22.7.24 the test suite passes in two runs, one without the renderer lockdown and one with it (9 December 2026): 35 tests passed in the first and 42 in the second, and none failed. In the run without the lockdown, two tests that read the renderers' descriptors did not run, because the machine was not letting `procstat` read processes at the time; both passed in the lockdown run. YouTube was not part of these runs (see [Known issues](#known-issues)).
- **Works:** browsing; video playback in every format the suite tests (H.264, VP9 and AV1 with AAC and Opus, as files and through Media Source); WebGL; text in Chinese, Japanese, Korean and emoji, with the fonts the package brings; the toolbar in all of Helium's layouts; Beryllium's own name, logo and icons, `beryllium://` pages and profile folder.
- **Privacy check:** a fresh browser, idle and showing a local page, contacts no outside server; online services are off in a new profile, and even when switched on, with consent given, they contact nothing until a server is entered (test suite, `privacy` group).
- **Not yet:** a sandbox on by default; WebGPU (off unless you switch it on, and then no adapter is found).

### New in 0.22.7.24 (since 0.20.3.21)

A security update, and the sandbox patches written since 0.20.3.21.

- **Chromium 158.0.8127.107 in place of 156.0.8078.79.** Chrome's
  stable channel had six security releases between the two. One of the
  bugs they fix, CVE-2026-125350 (a use-after-free in XML), is being
  used in attacks: Google said so on 9 November 2026, and CISA lists it
  as exploited. 0.20.3.21 and every earlier release lack that fix and
  several hundred others. **If you run one of them, update.** This
  page carried a notice about it from 5 December until this release;
  the notice, with its dates, counts and sources, is kept in
  [SECURITY.md](SECURITY.md#past-notices). The fix had been public for
  30 days when this release had it. What went wrong, and what changed
  because of it, is in
  [plan/11](plan/11-MAINTENANCE-AND-RELEASE.md), section 9.
- **Not in this release: Chrome 159.** Google made Chrome
  159.0.8154.58 its stable release on 8 December 2026, the day before
  this release was tested. Its notes list 273 security fixes, 6 of
  them rated Critical, and say of none that it is being used in
  attacks; CISA's catalogue had no new Chromium entry on that day
  either. This release does not have those fixes. The next update
  follows Helium 0.23.0, which is built on Chrome 159, and it waits
  for FreeBSD's Chromium port, which was still on 158 on 9 December.
- **Helium 0.22.7 in place of 0.20.3.** Helium's own changes between
  the two come with it; its
  [releases page](https://github.com/imputnet/helium/releases) lists
  them. Beryllium's patches were moved to the new base. The suite's
  tests of media, fonts, the toolbar's layouts, the canvas noise and
  the privacy checks pass as they did on 0.20.3.21. The
  [noise battery](freebsd/privacy/noise-hash/README.md) has not been
  run on this build.

The sandbox patches. They act when the experimental renderer lockdown
is on ([below](#experimental-renderer-lockdown)), except where an item
says otherwise.

- **A renderer is sent nothing until the kernel vouches for it.** In
  0.20.3.21 the browser asked the kernel when a renderer connected and
  ended one that was not in capability mode, but by then it had sent
  the renderer its first messages. Now it holds everything back, the
  invitation to connect included, until the kernel says the renderer
  is in capability mode. In the lockdown run 8 renderers were invited
  35 to 62 ms after their launch. In a run made so that no renderer
  could lock down, the browser ended all 15 before they were sent
  anything.
- **A renderer gives up more at its lockdown:** gaining privileges,
  writing a core file, making processes, and being traced by another
  process of the same user. The last also stops `procstat -f` on it,
  so the suite's tests that read descriptors ask for a traceable
  renderer (`--enable-features=BerylliumRendererTraceable`), and one
  test requires that the default cannot be read: `procstat` read 180
  of the browser's own descriptors and none of four renderers'.
- **Every child process gives up the means to gain privileges,** with
  the lockdown or without it: the renderers, the GPU process, the
  network service and the storage service, in both runs.
- **Nothing is refused after the lockdown.** One call used to be,
  `cpuset_getaffinity`; it is answered before the lockdown now. And
  `--enable-features=BerylliumCapsicumTrap` no longer ends a renderer
  at its first refused call: the renderer writes a line for each, with
  the code that made the call, and goes on. That switch found a fault
  in the first build of this update. Chromium 158 starts fontconfig on
  a background thread, which in a renderer came after the lockdown, so
  every file it asked for was refused: 198 calls in 9 renderers. This
  release has a renderer read those files before its lockdown. In the
  lockdown run, 9 renderers reported no refused call.
- **The browser checks the kernel when it starts.** In a child process
  it tries whether the kernel has capability mode and whether a
  confined process is refused signals to others
  (FreeBSD-SA-26:28.capsicum), and says so in the log and on
  `beryllium://sandbox`.
- **`beryllium://sandbox` says "starting".** A renderer that has not
  locked down yet is listed as "not yet (starting)" and counted apart,
  where 0.20.3.21 listed it as not confined. The page also has a
  statement for each kind of process that is not confined, as has
  `beryllium-sandbox(7)`.
- **No video frames in GPU memory buffers** in a confined renderer, on
  every driver: such a buffer is a device descriptor.
- **An experiment, off by default.**
  `--enable-features=BerylliumCapsicumUtilities` locks down three
  utility services as renderers are: the data decoder, the unzipper
  and the file patcher. None of them started in the suite's runs, so
  nothing is known yet about how they fare.

In the repository since 0.20.3.21, and not part of the package:

- `install.sh` looks, before it installs, for libraries the package
  needs that no installed package provides, and updates Beryllium's
  dependencies first. This release was built with sndio 1.11.0, which
  FreeBSD's ports took up in the first days of December 2026, and
  `pkg add` alone refuses the package on a machine that has the older
  one (see [Known issues](#known-issues));
- `freebsd/UPDATING.md` and `freebsd/SIGNING.md` are the maintainer's
  step by step procedures for moving to a new Chromium and for signing
  a release with a hardware token, and `freebsd/tools/release-key`
  keeps the release keys equal in every place that names them;
- the first hardware token's key is the one key the installer accepts
  ([freebsd/release-keys](freebsd/release-keys/README.md)). It is in
  the installer since 8 December 2026. The key file that signed the
  releases before this one was withdrawn on 9 December, once this
  release was out and checked. Each release's notes name the key that
  signed it.

It is the fourth signed release, and the first signed with a hardware
token: the key cannot be copied off the token, and each signature needs
the token, its PIN and a touch. Checked as GitHub serves it, the day it
was published (9 December 2026):

- the signature verifies against
  [freebsd/release-keys](freebsd/release-keys/README.md) with the
  token's key, `SHA256:bNW/rhVdAwEqBmetjxyR9PUuGoscxCt+xWqMiKMOKs8`, and
  carries the token's own record that it was touched and its PIN given;
- the package has the SHA-256 the signed file lists;
- its build manifest, which is the same file inside the package and
  beside it, lists 32 patches with the digests of this repository's at
  the commit the release names, and no compiler cache;
- `install.sh` accepts the release, and refuses it as a downgrade,
  under another tag, with one bit of the package changed, and with the
  signed file changed (off FreeBSD, with stand-ins for `pkg` and
  `fetch`, as for the earlier releases);
- every one of the 65 libraries the package needs is either in the
  base system (8) or provided by a package in FreeBSD's catalogue for
  16.0-CURRENT of 7 December 2026 (57), sndio 1.11.0 among them.

### New in 0.20.3.21 (since 0.20.3.20)

Five patches, all in the sandbox work. Without the lockdown switched on,
two things change: WebGPU is off, and `beryllium://sandbox` is a new
page. The rest acts when the experimental renderer lockdown is on
([below](#experimental-renderer-lockdown)).

- **The browser asks the kernel about each renderer.** Until now the
  browser took a renderer's own word that it had locked down. With the
  lockdown on, the browser now asks the kernel whether each renderer is
  in capability mode when the renderer connects, and ends one the kernel
  does not vouch for. In the lockdown run on the released package the
  browser attested all 7 renderers and ended none. In a run made so that
  no renderer could lock down (the lockdown on together with
  `--no-sandbox`) it ended all 13, and the test's page was gone before
  it answered a script. So the lockdown and `--no-sandbox` do not go
  together: no page loads. What the browser sends a renderer before the
  kernel has answered is not held back yet
  ([Still to finish](#still-to-finish), item 2).
- **`beryllium://sandbox`.** A plain page, written by the browser each
  time it is loaded, with one line for every process: its kind, its
  process ID, and whether the kernel has it in capability mode, which
  you can compare with `procstat -s`. It also says whether the lockdown
  is on, how many renderers the kernel attested and how many were ended
  in this session, and whether a switch that weakens a sandbox is in
  effect. The suite compares every line with `procstat`. One line can
  mislead; see [Known issues](#known-issues).
- **Other processes cut what they send a renderer.** The browser already
  cut the rights on every descriptor before sending it to a confined
  renderer. The GPU process, the network service and the storage service
  now do the same on their direct connections to one. In the lockdown
  run on the released package, 274 of the 275 cuts were the browser's
  and 1 was the GPU process's.
- **A test switch for the receiver's half.**
  `--disable-features=BerylliumReceiveSideLimits` turns off the limits a
  renderer applies to what it receives, so that a test can see whether
  the senders' cut is enough without them. It is: in that run every
  descriptor of the 5 renderers read stayed inside the policy. The
  switch is for tests; a renderer started with it says so in the log.
- **WebGPU is off by default.** It found no adapter in any release, and
  the decision was to keep its interface to the GPU process closed to
  pages until that process has a policy. `beryllium://gpu` now lists
  WebGPU as disabled. `--enable-features=WebGPUService` turns it back
  on, with no adapter, as before.

It is the third signed release. Checked as GitHub
serves it, the day it was published (16 November 2026): the signature
verifies against [freebsd/release-keys](freebsd/release-keys/README.md),
the package has the SHA-256 the signed file lists, its build manifest
lists 25 patches with the digests of this repository's and no compiler
cache, and `install.sh` accepts the release and refuses it as a
downgrade or under another tag (off FreeBSD, with stand-ins for `pkg`
and `fetch`, as for 0.20.3.19).

0.20.3.20 (12 November 2026) changed nothing in the browser: it was
0.20.3.19 built again with the version number raised.

### New in 0.20.3.19 (since 0.20.3.18)

The first signed release. The browser itself is that of 0.20.3.18, built
again: no patch's code changed.

- **The release is signed.** Beside the package the release carries
  `RELEASE`, which names the release (version, tag, source commit, date)
  and lists the SHA-256 of each of its files, and `RELEASE.sig`, a
  signature on it made with a key that is not on GitHub. `install.sh`
  verifies the signature against the keys it carries, then that the
  release is the one asked for, that it is not older than the one
  installed, and that the package has the digest the signed file gives
  it. It installs nothing that fails one of these.
  `sh install.sh --verify-only` makes the checks and installs nothing.
  The key's fingerprint and how to check by hand are under
  [Install](#install).
- **The build manifest says whether a compiler cache was used.** A
  release is built without one, and its manifest says
  `"compiler_cache": "none"`; the release tool refuses a package built
  with one.

Checked on the release as GitHub serves it, the day it was published
(12 November 2026): the signature verifies with `ssh-keygen` against
[freebsd/release-keys](freebsd/release-keys/README.md); the package has
the SHA-256 the signed file lists, which is also the SHA-256 of the file
on the build machine; and `install.sh` accepts the release, refuses it as
a downgrade when a newer version is installed, and refuses it when
another tag was asked for. That last check was made off FreeBSD, with
stand-ins for `pkg` and `fetch`. On the build machine the release tool
runs the installer's checks on the files before it uploads them, and
publishes nothing that fails.

The signing key was then a file on the build machine. That key was
withdrawn on 9 December 2026, and the installer no longer accepts the
releases it signed, 0.20.3.19 to 0.20.3.21. From 0.22.7.24 releases are
signed with a hardware token (see [Still to finish](#still-to-finish)).

### New in 0.20.3.18 (since 0.20.3.17)

Two changes, both to the canvas fingerprinting noise that Beryllium takes
from Helium. Nothing changes in the renderer lockdown.

- **One noise for a canvas.** `toDataURL`, `toBlob` and `convertToBlob`
  now change the same pixels, in the same way, as `getImageData`. Up to
  0.20.3.17 they noised the picture with red and blue exchanged, so one
  site could read two different noisings of one canvas in one session.
- **Noise on what WebGL reads back.** `readPixels` in the usual format,
  four bytes a pixel, carries the site's canvas noise. That covers a
  WebGL scene read back, which is the other picture fingerprinting
  scripts hash, and a 2D canvas copied into a WebGL texture, which came
  back with every pixel exact in 0.20.3.17. An area of one exact colour
  still reads back exact, so pages that pick an object by the colour
  under the pointer keep working.

Both were measured on this build with the
[test battery](freebsd/privacy/noise-hash/README.md) in two runs, and held
in 60 readbacks of 60. What the noise still does not cover is under
[Known issues](#known-issues).

In the repository since 0.20.3.17, and not part of the package:

- `freebsd/privacy/noise-hash/battery` measures the canvas noise of
  Beryllium or Helium on FreeBSD, Linux and macOS, and compares machines;
- `freebsd/tests/browser/run --repeat N` runs the suite N times and keeps
  a ledger; `run --tally` adds it up;
- the suite's lockdown gate reads the whole of the lockdown's log (it
  read only the end of it before: see Known issues);
- `freebsd/tools/gpu-probe` says which GPU driver a machine would use;
- `sh install.sh --build --ccache` makes a test build with a compiler
  cache, so the next one compiles only what changed.

### New in 0.20.3.17 (since 0.20.3.12)

For everyday browsing:

- **Fonts for Chinese, Japanese, Korean and emoji** come with the package.
  A FreeBSD desktop installs none by itself, and 0.20.3.12 drew those
  scripts as blanks or boxes. (When building the port, the `FONTS` options
  choose which fonts it depends on.)
- **Manual pages.** `man beryllium` covers the command, its options, the
  environment and the files; `man beryllium-sandbox` states what is
  confined, by what means, and how to check it yourself. Earlier releases
  shipped Chromium's generic page.
- **Canvas noise that follows the whole site token.** Helium's
  fingerprinting noise picks the pixels of a canvas readback to change
  from a per-site token. Its hash let only two bits of that token pick
  them: a flat area moved one of four sets of pixels, the same four in
  every browser with this code, and two sites moved the same pixels in
  one session of four. Every draw now depends on the whole token.
- **Thread names where FreeBSD's tools look.** `procstat -t`, `top -H` and
  a debugger show Chromium's names for its threads, such as
  `CrRendererMain`, instead of `beryllium` for every one of them.

For the renderer lockdown, which stays opt-in:

- **The browser cuts what it sends.** Every descriptor the browser passes
  to a confined renderer is limited to the rights its kind needs before
  it is sent, so the renderer never holds it with more. 0.20.3.12 cut on
  arrival only.
- **One thread at the lockdown point.** The descriptor sweep at the
  lockdown is complete only if no other thread exists yet, and one did:
  Chromium's tracing thread, whose deferral the FreeBSD port had put in a
  code path FreeBSD never runs. It now starts after the lockdown, as on
  Linux, and the lockdown logs how many threads it found and their names.
- **The gate checks more, and passes.** With the lockdown on, the suite
  also fails on a renderer that has a second thread at its lockdown point,
  and it lists the threads there from their stacks. On 0.20.3.17 the
  whole suite passes with the lockdown on (two runs so far).
  (Found on 12 November 2026: in those runs the gate read only the end of
  the lockdown's log. See [Known issues](#known-issues).)

For anyone running the test suite: `run --lockdown` switches the lockdown
on; a browser that dies under a test is reported with its exit status or
signal, the kernel's line and the lines of its log that say why; and the
report names the GPU and the render node in use.

### New in 0.20.3.12 (since 0.20.3.7)

Everything in that release is about the renderer lockdown and about being
able to check it. Nothing changes for everyday browsing unless you switch
the lockdown on.

- **Least rights on every descriptor.** With the lockdown on, every file,
  socket, kqueue, eventfd and shared memory object a renderer holds is
  cut to the rights its kind needs, with Capsicum: at the lockdown point
  for what the renderer already has, at creation for what it makes
  afterwards (the message pump's kqueue and eventfd, shared memory), and
  on arrival for what the browser passes it over Mojo.
- **Admission by place and shape.** At the lockdown a read-only file is
  accepted only under `/usr/local/share/beryllium/` (the browser's own
  resources); a socket only as an unnamed Mojo socket pair, bound and
  connected to no path; a directory is closed; anything else ends the
  renderer instead of running unconfined. A failure to limit the standard
  streams ends it too. These came out of an external adversarial review of
  the code ([plan/16](plan/16-ADVERSARIAL-REVIEW-2026-11-07.md)), which
  also found that the test suite could pass with no renderer confined.
- **The sandbox tests are a gate.** Run with the lockdown switched on, the
  suite fails if any renderer is not in capability mode by the kernel's
  answer, if its descriptors cannot be read, if any descriptor is outside
  the policy, or if the lockdown's own log shows a refused descriptor.
  Without the switch it surveys and skips, as before.
- **Release provenance.** Every package carries a build manifest (version,
  Chromium and Helium versions, the imported FreeBSD patch set, the SHA-256
  of every Beryllium patch). The release tool refuses a package that was
  not built from the commit it names, and publishes the manifest with the
  release as `BUILD-MANIFEST-FreeBSD-16-amd64.json`.
- **No renderer spins on its kqueue.** 0.20.3.8 withheld one right from
  the message pump's kqueue and every confined renderer polled instead of
  sleeping; a test now watches idle CPU.

### New since 0.20.3.1 (releases 0.20.3.2 to 0.20.3.7)

- **New logo and icons.** The logo is rebuilt as vector artwork from the
  same design, and the 16, 22, 24 and 32 px icons are drawn pixel by pixel
  so they stay sharp in panels and menus.
- **Online services off by default.** No server is built in, and nothing
  is sent to Helium's servers unless you enter their address yourself (see
  [Using Beryllium](#using-beryllium)).
- **Beryllium's name throughout.** The flags page and the services
  settings say Beryllium instead of Helium.
- **Child processes start clean.** Chromium's launcher on FreeBSD closed
  nothing, so every child process inherited the browser's open files and
  directories, including `/` and the profile databases. Each child now
  keeps only what is passed to it on purpose: about 30 descriptors in a
  renderer instead of about 120.
- **Shared memory without files.** Chromium kept the memory its processes
  share as deleted files in `/tmp`, so page content could reach the disk
  and any process holding one could rewrite or resize it. It is now
  anonymous memory, sealed against resizing, and read-only where it should
  be, enforced by Capsicum rights.
- **No page data in `/tmp`.** Chromium gives each renderer a file in
  `/tmp`, deleted as soon as it is created, where the renderer stores
  compressed page data, such as the scripts of tabs that have been in the
  background for a while. Beryllium hands out no such file: that data
  stays compressed in memory, as Chromium already does in Incognito
  windows. `--enable-features=BerylliumRendererSwapFile` brings the file
  back.
- **Experimental renderer lockdown**, off by default (below).

### Sandbox status of this release

Each release states what is enforced, so you can check it yourself with
`procstat -s` (a `C` in the flags column means Capsicum capability mode).
From 0.20.3.21 the browser shows the same at `beryllium://sandbox`: one
line for each process with the kernel's answer.

| Process | Status |
|---|---|
| Browser | not confined |
| Renderers (web pages) | not confined by default; experimental lockdown below |
| GPU | not confined (reported honestly at `beryllium://gpu`) |
| Network, audio, other utilities | not confined |

In every process, inherited descriptors are closed at launch, and shared
memory is anonymous, with its size sealed and read-only regions enforced
by Capsicum rights. These limit what a compromised process can reach, but
they do not confine it.

#### Experimental renderer lockdown

Start Beryllium with

```sh
beryllium --enable-features=BerylliumCapsicumRenderer
```

and every renderer enters Capsicum capability mode before it handles a
web page: it can no longer open files by path, open new network
connections or signal other processes, and it holds no directory and no
writable file.
If the lockdown fails, the renderer ends instead of running unconfined. To check it while pages are open:

```sh
procstat -s $(pgrep -f -- --type=renderer)
```

It is off by default because it is not yet a complete sandbox. What it
does today: every descriptor a confined renderer holds is cut to the
rights its kind needs; the browser, the GPU process, the network service
and the storage service cut what they send such a renderer before
sending it; the renderer is the only thread in its process when it locks
down; a renderer that cannot be confined ends; at its lockdown the
renderer also gives up gaining privileges, core files, making processes
and being traced; the browser sends a renderer nothing until the kernel
says it is in capability mode, and ends one that is not; and the suite
checks all of it from outside with `procstat`. Do not combine it with `--no-sandbox`: no renderer can lock
down then, and the browser ends every one. What is still missing is listed
under [Still to finish](#still-to-finish). An external
adversarial review of the lockdown, its tests and the release tools
(7 November 2026), and what changed because of it, is recorded in
[plan/16](plan/16-ADVERSARIAL-REVIEW-2026-11-07.md). Reports of anything
that breaks with it on are welcome; the test suite runs with it on through
`freebsd/tests/browser/run --lockdown`, which also turns its sandbox tests
into a gate that fails on any unconfined renderer.

#### Still to finish

In the order they are planned.
[plan/18](plan/18-REMAINING-WORK.md) takes each item in turn: where it
stands, the design, the work, the tests, and how it is to be attacked.
[plan/14](plan/14-RENDERER-SANDBOX.md) has the results of each build.

Nine patches were written for 0.20.3.22, a test build of 16 November
2026 that was not released. They are in 0.22.7.24, with two more: the
correction of an error that test build showed (without the lockdown a
renderer could still gain privileges) and the patch that has a renderer
read fontconfig's files before its lockdown. Each item below says what
the releases do. Where a result is from the test build and was not
measured again on 0.22.7.24, it says so.

1. **What other child processes send a renderer.** In 0.20.3.21 the GPU
   process, the network service and the storage service cut every
   descriptor they send a confined renderer before sending it, as the
   browser did already, and a test that switches the receiver's half off
   passes: every descriptor of every renderer read stayed inside the
   policy. In the runs so far the GPU process made one or two such cuts
   and the two services none; whether those services sent a renderer any
   descriptor is not known from the runs. *From 0.22.7.24* a
   confined renderer keeps video frames out of GPU memory buffers on
   every driver, since such a buffer is a device descriptor. Left after
   that: a list, kept in the repository and checked by a test, of which
   kinds of process may hold a connection to a renderer; the cut tried
   on its own, outside the browser, on FreeBSD 14, 15 and 16; and a run
   on a Mesa driver.
2. **The kernel's word on each renderer.** In 0.20.3.21 the browser asks
   the kernel about each renderer when it connects, and ends one that is
   not in capability mode: it attested every renderer in each lockdown
   run and, in the runs where no renderer could lock down, ended all 13.
   `beryllium://sandbox` lists every process with the kernel's answer.
   Two things were left in that release: the page showed a renderer
   that was still starting as not confined, and a renderer that skipped
   its lockdown could read what the browser had sent it in the moment
   before it was ended. *0.22.7.24 closes both:* the page calls such a
   renderer "starting", and the browser sends a renderer nothing, not
   even the invitation to connect, until the kernel says the renderer
   is in capability mode. In its lockdown run 8 renderers were invited
   35 to 62 ms after their launch, and where no renderer could lock
   down, 15 were ended before they were sent anything. This item is
   done.
3. **On by default, fail closed.** The lockdown becomes the default when
   a release candidate passes the whole suite with the lockdown on 100
   times in a row, over at least three boots (the suite keeps the count:
   `run --lockdown --repeat 100`, then `run --tally`). 0.20.3.17,
   0.20.3.18 and 0.20.3.19 pass the gate in every run made: two, four and
   one. In the last run on 0.20.3.18 and in the run on 0.20.3.19 the gate
   read the whole of the lockdown's log (Known issues); the others were
   made before that, several at the same time, and the tally leaves them
   out. 0.20.3.21 passes with the lockdown in two runs, one on the test
   build and one on the released package, each with the whole log read;
   a run before them failed on the test of the status page (Known
   issues). 0.22.7.24 passes with the lockdown in one run (9 December
   2026), with the whole log read, 343 lines. The 100 are counted on
   the build that is to carry the default. Up to 0.20.3.21 one call was
   still refused after the lockdown, `cpuset_getaffinity`, once in each
   of 20 renderers in the survey of 0.20.3.19; it did no harm, and it
   had to go before a refused call could be treated as an alarm. *From
   0.22.7.24:*
   - that call is answered before the lockdown. It comes from
     `sysconf(_SC_NPROCESSORS_ONLN)`, which on FreeBSD asks for the root
     CPU set first. In the test build the survey of 21 renderers showed
     nothing refused after the lockdown. The survey has not been run on
     0.22.7.24, where 9 renderers with the trap switch on reported no
     refused call;
   - `BerylliumCapsicumTrap` no longer ends a renderer at its first
     refused call: the renderer writes a line for each, with the code
     that made the call, and goes on. The suite fails on any such line.
     That is how the first build on Chromium 158 was found to start
     fontconfig after the lockdown;
   - at its lockdown a renderer also gives up new privileges, core
     files, the making of processes and being traced. The last stops
     `procstat -f` on it, so the tests that read descriptors ask for a
     traceable renderer (`BerylliumRendererTraceable`) and one test
     requires that the default cannot be read;
   - when it starts, the browser tries in a child process whether the
     kernel has capability mode and whether a confined process is
     refused signals to others (FreeBSD-SA-26:28.capsicum), and says so
     in the log and on `beryllium://sandbox`.

   Not written: a message in the browser's window when the kernel fails
   that check; the hand checklist of what the suite does not exercise
   (calls with a camera, printing, extensions, long sessions); and the
   default itself, which waits for the 100 runs. There will be one
   package: the switches that undo the sandbox will come to need a file
   only an administrator can create, which is not written either.
4. **The other processes.** Decided on 12 November 2026, following what
   Chromium on Linux, OpenBSD's port and Firefox do: a policy for the
   utilities that only compute, for the storage service, and for the
   Widevine process before it is supported; an explicit statement that
   they are not confined for the browser, the network service, video
   capture and the GPU process with NVIDIA's driver; a statement now and
   a policy later for audio. *From 0.22.7.24:*
   - the statements, on `beryllium://sandbox` and in
     `beryllium-sandbox(7)`, one for each kind of process that is not
     confined, and a test that requires one for every unconfined process
     the page lists;
   - every child process gives up the means to gain privileges, confined
     or not;
   - as an experiment that is off by default
     (`--enable-features=BerylliumCapsicumUtilities`), three utility
     services are locked down as renderers are: the data decoder, the
     unzipper and the file patcher. They are chosen by what they are for.
     None has been measured after its start, and none started in the
     suite's runs, on the test build or on 0.22.7.24;
   - every process marks where its sandbox would begin, so the survey
     can say for each utility service what capability mode would refuse
     it. That is what decides which services can be confined. Its first
     answers, on the test build: the print compositor asks for one file after its start,
     and the storage service for nothing by path, because the browser
     already hands it its files. Both can be tried under the lockdown.

   Not written: the storage service in the mode where the browser opens
   its files; the other mitigations for the GPU process (no forking, no
   tracing, a clean environment, no connection to the X server under
   Wayland), each of which needs a run on the NVIDIA driver first; the
   table of what each unconfined process may hold; audio.
5. **Signed releases.** In place from 0.20.3.19 (12 November 2026): the
   release tool signs and refuses to publish unsigned, `install.sh`
   verifies before it installs, and the first signed release verifies as
   GitHub serves it. 0.22.7.24 (9 December 2026) is the first release
   signed with a hardware token. The key file that signed 0.20.3.19 to
   0.20.3.21 was withdrawn the same day: the token's key is the one key
   the installer accepts, and it refuses those three releases. Still to
   do: add the second token, since with one there is no spare, and
   publish the fingerprints somewhere this repository's credentials do
   not reach. After that, a signed package repository, so that
   `pkg upgrade` updates Beryllium.
6. **Assurance.** A FreeBSD test machine for CI, review records for the
   223 imported FreeBSD patches on security paths, and the allocator
   hardening flags the review named as the main deficit.
7. **WebGPU** finds no adapter. Chromium gives Linux and BSD a WebGPU
   adapter only when the GPU process uses Vulkan, which it does not here.
   Decided: WebGPU is off by default, with a switch for those who want
   it, until the GPU process has a policy. Done in 0.20.3.21: its GPU
   page lists WebGPU as disabled, and `--enable-features=WebGPUService`
   turns it on. Making WebGPU work is not being pursued now.

## Install

On FreeBSD 16 (amd64), download the installer, read it, then run it as your
normal user. It asks for root through `doas` or `sudo` only for the steps
that need it.

```sh
fetch -o install.sh https://raw.githubusercontent.com/johnjanik/Beryllium/main/install.sh
```

```sh
sh install.sh
```

(`curl -fsSL -o install.sh` with the same URL works too.)

The installer downloads the package for your FreeBSD version from this
repository's [releases](https://github.com/johnjanik/Beryllium/releases),
verifies the release's signature and the package's digest (below),
installs its dependencies from the official FreeBSD package repository,
and installs the package. The
dependencies include the Noto fonts for Chinese, Japanese, Korean and
emoji (about 215 MB, shared with the rest of the desktop).

| Command | What it does |
|---|---|
| `sh install.sh` | install or update to the latest release |
| `sh install.sh --verify-only` | check the latest release's signature and package, and install nothing |
| `sh install.sh --build` | build from source with Poudriere and install (several hours, about 100 GB of disk); for FreeBSD versions without a package |
| `sh install.sh --uninstall` | remove Beryllium; your profile stays |
| `sh install.sh --dry-run` | show every command that would change the system, and change nothing |

`sh install.sh --help` lists the other options. To update, run
`sh install.sh` again when a new release is out; there is no in-browser
updater.

Releases are signed with a key that is not on GitHub: it is held in a
hardware token, and each signature needs the token, its PIN and a touch.
The installer verifies the signature, that the release is the one asked
for and not older than the one installed, and the package's digest, and
installs nothing that fails. The keys it accepts, by fingerprint:

<!-- release-keys: begin (written by freebsd/tools/release-key; do not edit) -->
- `SHA256:bNW/rhVdAwEqBmetjxyR9PUuGoscxCt+xWqMiKMOKs8`: YubiKey 5C NFC, token 1 (ED25519-SK, a hardware token). Accepted from 7 December 2026.
- `SHA256:9zkU3B7YoVUfovVInqwiTDmBSBGvAsPewIU6C5ZYjds`: YubiKey 5C NFC, token 2 (ED25519-SK, a hardware token). Accepted from 8 December 2026.
<!-- release-keys: end -->

The same fingerprints are in [SECURITY.md](SECURITY.md) and in
`man beryllium`, each release's notes name the key that signed it, and
[freebsd/release-keys](freebsd/release-keys/README.md) says how to check a
release by hand. The manual page installed with 0.22.7.24 was built
before the key file was withdrawn and still names its key, as accepted
until 1 January 2027. It is not: the list above is the one in force.

0.22.7.24 is the first release signed with a key on that list, and so
the one release the installer takes. The releases before it:

- 0.20.3.19 and every earlier release are no longer on GitHub. Asked for
  one by name, the installer finds no release.
- 0.20.3.20 and 0.20.3.21 are still on GitHub. They were signed with a
  key file, which was withdrawn on 9 December 2026, and the installer
  refuses them: `the signature on the release manifest does not verify`.
  Install neither: both lack the fix for a browser bug that is being
  used in attacks ([SECURITY.md](SECURITY.md#past-notices)).

One option of the installer skips the signature check for a release
asked for by name, `--allow-unsigned`. It was made for the releases from
before signing began, and none of those is left; what it still does is
said in [SECURITY.md](SECURITY.md#verifying-a-release).

A Beryllium that is already installed is not touched by any of this. It
goes on running, and `sh install.sh` updates it to the current release.

Beryllium needs `kern.ipc.shm_allow_removed=1`. The installer offers to
set it, and the launcher will not start the browser without it.

## Using Beryllium

- Start it from your desktop menu, or run `beryllium`. `man beryllium`
  describes the command, its options and its files.
- Internal pages use the `beryllium://` scheme: `beryllium://settings`,
  `beryllium://version`, `beryllium://gpu`.
- Your profile is in `~/.config/beryllium` (set `BERYLLIUM_CONFIG_HOME` to
  use another folder), separate from Chromium's and Helium's.
- Wayland is recommended. Under X11, any program in your session can read
  input from and inject input into other windows.
- Online services (extension proxy, `!bangs` list, filter-list and
  component updates, dictionaries) need a server, and Beryllium runs none
  of its own yet. They are off in a new profile, and no server is built
  in: they work only after you turn them on and enter a server at
  `beryllium://settings/privacy/services`, either your own instance of the
  open-source services (HTTPS, or `http://localhost` for a test server on
  your machine) or, as a deliberate choice, Helium's
  (`https://services.helium.imput.net`). Allowing them on the setup page
  alone contacts nothing. After an update from 0.20.3.1, a profile that
  never changed the setting has services off; one that turned them on
  keeps them on, with no server until you enter one. What each service
  does is in [the privacy plan](plan/07-PRIVACY-INVARIANTS-PLAN.md).
- Managed policies go in `/usr/local/etc/beryllium/policies/managed/`.
- **A key that quits.** Like Chromium on Linux and the BSDs, Beryllium has
  no key that quits the whole browser. To have one, open Settings, then
  Keyboard shortcuts, find Exit and give it a shortcut such as Ctrl+Q
  (checked by hand on FreeBSD, November 2026). It is not set by default
  because it acts without asking: every window closes at once, and Ctrl+Q
  sits next to Ctrl+W. Firefox and LibreWolf do set Ctrl+Q by default,
  and they ask before quitting.

### Known issues

- **Text in a script with no installed font shows as blanks or boxes.**
  The package brings fonts for Latin, Greek, Cyrillic, Chinese, Japanese,
  Korean and emoji. Other scripts (Arabic, Hebrew, Devanagari, Thai and
  the rest) are drawn with whatever fonts are installed, and a FreeBSD
  desktop installs few by itself; `pkg install noto-extra` brings the Noto
  fonts FreeBSD packages for 24 of them, or install one, such as
  `noto-sans-arabic`, and restart the browser. The test suite's `fonts`
  group fails on any script drawn without its glyphs and names the
  package. (Releases up to 0.20.3.12 brought no font for Chinese,
  Japanese, Korean or emoji: `pkg install noto-sans-sc noto-emoji` there.)
- **WebGPU** is off from 0.20.3.21. Switched on with
  `--enable-features=WebGPUService`, it finds no adapter, as in every
  earlier release, where it was on.
- **`pkg add` says `Missing shlib libsndio.so.9.0 required by
  beryllium`.** 0.22.7.24 was built with sndio 1.11.0, and a machine
  whose packages are older than the first days of December 2026 has
  sndio 1.10.0. `pkg add` does not update a dependency that is already
  installed. `sh install.sh` updates Beryllium's dependencies first;
  by hand, `pkg upgrade sndio` (or a full `pkg upgrade`) and then the
  `pkg add` again.
- **In 0.20.3.21, `beryllium://sandbox` shows a starting renderer as
  not confined.** Corrected in 0.22.7.24, where the page calls such a
  renderer "not yet (starting)" and counts it apart. In 0.20.3.21,
  with the lockdown on, a renderer the browser has just launched is
  listed as "capability mode by the kernel: no" and "attested at
  connect: no" until it has locked down, which takes a moment. The page
  is written while its own renderer is starting, so each time it is
  opened in a new tab it lists that one renderer this way, and the
  summary counts it as not in capability mode. The line is true of that
  instant and reads like a failure. Reload the page, or run
  `procstat -s` on the process ID: the renderer is confined by then, or
  it was ended. The suite's first run on the test
  build of 0.20.3.21 failed on this: its test compared the page with a
  `procstat` reading made a moment later. The test was corrected the
  same evening (15 November 2026) to judge a renderer caught starting
  by a later reading of the page, and has passed in both lockdown runs
  since.
- **The canvas noise can still be read around.** Helium applies its
  canvas noise when a page reads a canvas through `getImageData`,
  `toDataURL`, `toBlob` or `convertToBlob`. 0.20.3.18 adds WebGL
  `readPixels` in its usual format. Still without noise in 0.20.3.18 and
  in 0.20.3.19, 0.20.3.20 and 0.20.3.21, whose noise code is the same,
  and in 0.22.7.24, where the same patches were moved to Helium 0.22.7
  and the battery has not been run again,
  measured on 0.20.3.18 in 60
  readbacks of 60 each (12 November 2026): a canvas copied
  into a video frame, and a canvas read through WebGL one pixel at a
  time, which is exact because an area of one colour is left exact. Not
  tried: WebGL reads in other formats or into a buffer object,
  `captureStream`, `createImageBitmap`, WebGPU. So a script that hashes a
  canvas or a WebGL scene in the usual ways gets noise, and a page
  written to get round the noise still can. In releases up to 0.20.3.17,
  and in Helium 0.21.2.1 as measured on macOS and Linux, `readPixels` is
  not noised at all, a canvas copied into a WebGL texture reads back
  exact, and `toDataURL` and `toBlob` give other noise than
  `getImageData` (red and blue exchanged). The measurements, the patches'
  limits and the test battery are in
  [freebsd/privacy/noise-hash](freebsd/privacy/noise-hash/README.md).
- **The lockdown gate read only the end of the log.** With the lockdown
  on, the suite checks three things: the kernel's answer for every
  renderer, every descriptor a renderer holds, and the lockdown's own
  log, where a renderer reports its lockdown and a refused descriptor is
  written down. The third check read the last 200 lines of that log, and
  since 0.20.3.13, when the browser began to write a line for each
  descriptor it cuts, the log is longer than that. So from 0.20.3.13 to
  0.20.3.18 each run saw three or four of about eight lockdown reports
  (on 0.20.3.17 and 0.20.3.18 each with one thread) and no refused
  descriptor in what it read; what stood earlier in the log was not
  checked. The first two checks do not use the log and were complete.
  Found on 12 November 2026 in the reports of 0.20.3.18 and
  corrected in the suite the same day (the suite is in the repository,
  not in the package). 0.20.3.18 then passed with the corrected check:
  340 lines read, the whole log; a lockdown report from each of the
  eight renderers, each with one thread; no refused descriptor. 0.20.3.19
  passed the same way, with 310 lines, the released package of
  0.20.3.21 with 315, and 0.22.7.24 with 343. Releases before 0.20.3.18
  have not been run again.
- **YouTube under the test suite.** YouTube plays in ordinary use
  (checked by hand on 0.20.3.17; not checked again on 0.22.7.24, which
  has a new Chromium, and the suite's YouTube test was not run on it).
  In the suite's session, a new profile
  driven over DevTools, the video plays for about 45 seconds and then
  YouTube's streaming server rejects the session: the player shows
  "Something went wrong. Refresh or try again later." (error code
  `ump.spsrejectfailure`), which is what that server does to a session it
  cannot attest as an ordinary browser. The test judges playback up to
  that point and notes the rejection; on 0.20.3.18 it passed that way,
  after 44 seconds of video. If you see that message in ordinary
  use, it is worth reporting, with the "Copy debug info" text from the
  player's right-click menu.
- **Two GPUs.** On Wayland the browser renders on the GPU the desktop's
  compositor announces as its own. `--render-node-override` names another,
  and that works only if the compositor can import that GPU's buffers. On
  a laptop with an NVIDIA and an Intel GPU (KDE Plasma on Wayland, both
  drivers loaded) it could not: with the switch naming the Intel GPU,
  Intel's driver supported none of the buffer layouts the desktop offered,
  the desktop refused the buffer the browser sent instead (`importing the
  supplied dmabufs failed` in the browser's log), and the browser stopped
  at its first frame, as Chromium does on any Wayland error. Naming the
  NVIDIA GPU works there, and so does a start without the switch, which
  uses it. If the window closes right after it opens, start the browser
  without the switch.
- **NVIDIA graphics.** NVIDIA's FreeBSD driver handles two parts of
  Chromium's graphics path differently from the Intel and AMD drivers, and
  Beryllium works around both when it detects an NVIDIA driver:
  - Video frames are not written into GPU memory buffers, which crashed
    every video tab ("Error code 11"). The stock FreeBSD Chromium has the
    same crash; to avoid it there, start it with
    `--disable-gpu-memory-buffer-video-frames`.
  - On Wayland, the window flickered when the mouse moved, because the
    desktop could show a frame the GPU was still drawing. Beryllium now
    waits for the GPU to finish each frame first, which ended the flicker
    on the test machine.
    `--disable-features=BerylliumWaylandWaitForGpu` turns the wait off.

## Documentation

- **Manual pages**, written for Beryllium in mdoc: `beryllium(1)` covers
  the command, its options, the features Beryllium and Helium define,
  the environment and the files; `beryllium-sandbox(7)` states what is
  confined, by what means, and how to check it with `procstat`. They are
  installed with the package since 0.20.3.17 (`man beryllium`,
  `man beryllium-sandbox`); earlier releases shipped Chromium's generic
  page. From a checkout on FreeBSD: `man man/beryllium.1`.
- **This README** for status, install and known issues,
  [SECURITY.md](SECURITY.md) for reporting vulnerabilities, and
  [CONTRIBUTING.md](CONTRIBUTING.md) for sending a report or a change.
- **The plan documents** in [plan/](plan/00-INDEX.md), with the
  [feature matrix](plan/13-FEATURE-MATRIX.md) of what is implemented,
  built and tested, and the
  [documentation plan](plan/17-DOCUMENTATION.md) for what is still to be
  written.
- **The test suite's guide**,
  [freebsd/tests/browser/README.md](freebsd/tests/browser/README.md), and
  the build guide for the port,
  [freebsd/ports/README.md](freebsd/ports/README.md).

## Reporting a problem

Open an [issue](https://github.com/johnjanik/Beryllium/issues). For a
security problem, something exploitable or a false security claim, use
private reporting instead, as [SECURITY.md](SECURITY.md) describes. The
browser test suite collects most of what is needed: it runs the installed
Beryllium in throwaway profiles (your own profile is never opened) and
writes a report.

```sh
freebsd/tests/browser/run
```

Attach `report.txt` from the results directory it prints. `run --list`
shows every test; [its README](freebsd/tests/browser/README.md) explains
the options, such as `--my-settings` to check the toolbar with a copy of
your own settings and `--cores` to get backtraces from a crash.

## Build from source

Beryllium builds in a [Poudriere](https://github.com/freebsd/poudriere) jail
from this repository's port, `freebsd/ports/www/beryllium`. The full
walkthrough, from installing Poudriere to installing the package, is
[freebsd/ports/README.md](freebsd/ports/README.md); `sh install.sh --build`
follows it for you, and `sh install.sh --build --ccache` makes a test build
with a compiler cache, so that the next one compiles only what changed (a
release is always built without it). With the jail and ports trees set up
as described there, a build is:

```sh
doas poudriere bulk -j 160amd64 -p default -O beryllium -b latest www/beryllium
```

Build in a jail of the same FreeBSD major version as the machine that will
run the package (`160amd64` for 16.0-CURRENT, `151amd64` for 15.1).

The tree builds 0.22.7.24, on Chromium 158.0.8127.107 and Helium
0.22.7. Its predecessor 0.22.7.23, the same sources without one patch,
was built on 7 December 2026;
[plan/11](plan/11-MAINTENANCE-AND-RELEASE.md) sections 9 to 14 say what
the move to Chromium 158 needed and what the two builds and their tests
showed.

## Why Beryllium exists

Chromium already runs on FreeBSD through the `www/chromium` port, but
without kernel-enforced process confinement. The port's FreeBSD sandbox
code lowers one memory limit and returns. There is no zygote, no seccomp
equivalent and no Capsicum, so a compromised renderer has the same access
to files, sockets and processes as the user who started the browser.

No privacy-focused Chromium derivative offered a FreeBSD build. Beryllium
fills that gap first, and then works on the sandbox.

## Privacy features

From Helium's open-source patch set, Beryllium keeps:

- the patch set, defaults and build flags, including the ungoogled-chromium
  base;
- the bundled uBlock Origin, its filter defaults and CNAME uncloaking;
- native `!bangs`, fingerprinting noise, and the other privacy settings.
  The canvas noise changes one channel of about one pixel in four of a
  flat area by one level on every readback, the same within a session
  and different per site; `beryllium://flags/#helium-noise-canvas`
  turns it off. In releases up to 0.20.3.12, which pixels of a flat area
  move follows only two bits of the site's 64-bit noise token, so two
  sites move the same pixels in one session of four; since 0.20.3.17 a
  Beryllium patch makes every draw depend on the whole token. Since
  0.20.3.18 every call that reads a 2D canvas gives the same noise, and
  WebGL `readPixels` is noised too; what is left open is under
  [Known issues](#known-issues).

What differs:

- Beryllium does not use Helium's service endpoints: online services are
  off in a new profile and no server is built in. Beryllium will host its
  own instance of the open-source services; until then you can enter a
  server yourself (see [Using Beryllium](#using-beryllium)).
- Updates come through `pkg`.
- Crash reports are never uploaded: there is no crash reporter on FreeBSD.

## What Beryllium adds

| Layer | Purpose |
|---|---|
| **Capsicum renderer sandbox** | Every renderer enters capability mode with an audited, rights-limited set of file descriptors: no path access, no direct network sockets, no access to other processes. Sandbox setup failure is fatal in production builds. This is the central milestone; 0.22.7.24 has the lockdown as an opt-in whose tests pass, and not yet on by default. |
| **Per-process policies** | Separate confinement for PDF, print, audio, network, GPU and media utility processes, each with its own tests or a published risk statement. |
| **Process hardening** | Tracing disabled, no privilege gain, calibrated resource limits per process type. |
| **Optional jail profile** | An administrator-managed whole-browser jail as an outer perimeter. Never a substitute for the renderer sandbox and never installed automatically. |
| **Resource profiles** | Measured `rctl` rule sets for jail deployments. |
| **Kernel-attested status** | Status pages report what the kernel says about each process, which you can check yourself with `procstat`. In this release: `beryllium://gpu` reports the GPU process's real state, and `beryllium://sandbox` lists every process with the kernel's answer, with a renderer that is still starting counted apart, and has a statement for each kind of process that is not confined. |
| **MAC module study** | An optional, administrator-loaded policy that narrows what sandboxed processes can reach in the kernel. Not required for a first release. |

## Roadmap

| Phase | Outcome | Status |
|---|---|---|
| 0. Baseline | Reproduce the FreeBSD Chromium build and record what is actually sandboxed | mostly done; the per-process baseline of the stock Chromium remains |
| 1. Native build | `www/beryllium` builds and runs on FreeBSD with the inherited privacy behaviour and no false sandbox claims | in progress: packages build and run |
| 2. Capsicum renderer | Renderers confined in capability mode and verified by tests | in progress: in 0.22.7.24, clean descriptors at launch, anonymous shared memory, no swap file, an opt-in lockdown with least rights on every descriptor, admission by place and shape, the browser and the other processes that connect to a renderer cutting what they send it, a single thread at the lockdown, the browser sending a renderer nothing until the kernel says it is confined and ending one that is not, no call refused after the lockdown in the run made, and a test suite that is a gate and passes; still to come, 100 passing runs in a row with the lockdown on and the rest of item 3 under [Still to finish](#still-to-finish), and then on by default |
| 3. Other processes | Utility, audio, network and GPU policies | planned |
| 4. Jail and resources | Optional jail profile and measured resource limits | planned |
| 5. MAC module study | Decision memo, prototype if justified | planned |
| 6. Release engineering | Signed packages, CI, and a maintenance process another person can follow | started (CI, installer, test suite, build manifests checked before publishing, releases signed, from 0.22.7.24 with a hardware token); a signed package repository is still to come |

Every feature the project must implement, build and test, with its status,
is in the [feature matrix](plan/13-FEATURE-MATRIX.md). Details are in the
[roadmap](plan/09-ROADMAP.md) and the rest of
[`plan/`](plan/00-INDEX.md); the engineering specification is
[helium-freebsd-security-port-spec.md](helium-freebsd-security-port-spec.md).

## Targets

- FreeBSD amd64: 16.0-CURRENT (where development happens) and the supported
  stable branches (14.x and 15.x), with kernels patched for
  FreeBSD-SA-26:28.capsicum. Packages are published for the versions the
  project has built and checked; the others build from source.
- Wayland (recommended) and X11.
- `aarch64` later, once CI covers it.

## Repository layout

The upstream patch set is a git submodule pinned at a release tag and never
edited; Beryllium's changes are separate patches applied after it.

| Path | Contents |
|---|---|
| `helium/` | Submodule: [imputnet/helium](https://github.com/imputnet/helium) at release tag `0.22.7`, commit `9182fe6c` (Chromium 158.0.8127.107). The current release, 0.22.7.24, is built from it |
| `patches/` | Beryllium's patches, applied after the upstream series: branding, FreeBSD platform fixes, security, and interface fixes |
| `flags.freebsd.gn` | FreeBSD build flags appended to the upstream `flags.gn` |
| `freebsd/ports/` | The Poudriere port, with the imported FreeBSD Chromium patch set |
| `freebsd/UPDATING.md` | How the maintainer brings Beryllium to a new Chromium security release, step by step |
| `freebsd/SIGNING.md` | How the maintainer signs a release with a hardware token, step by step |
| `freebsd/tests/` | The browser test suite and the Capsicum kernel tests |
| `freebsd/tools/` | Build, patch, release and checking tools |
| `artwork/` | Vector masters of the logo and wordmark, the icons, and the source art sheet (CC BY 4.0) |
| `design-intake/` | Artwork review rounds: how the vector logo was made and approved |
| `branding/` | Tools that prepare the artwork, and the branding files the build uses |
| `install.sh` | The installer |
| `plan/` | Design and planning documents |
| `LICENSES/` | Licence texts other than the GPL-3.0 in `LICENSE` |

Clone with the submodule:

```sh
git clone --recurse-submodules https://github.com/johnjanik/Beryllium.git
```

## Origin and independence

Beryllium is an independent project. It is derived from the GPL-3.0 source
code of the Helium browser by imput, as the licence permits, but it is not
affiliated with, endorsed by, or operated together with Helium or imput, and
it does not use Helium's names, logos or online services. Report problems
with Beryllium here, not to the Helium project. Beryllium does not plan to
send changes upstream.

## Contributing

Issues and pull requests are welcome, and test reports from other
machines most of all: the browser has been tested on one.
[CONTRIBUTING.md](CONTRIBUTING.md) says what helps, what to check before
writing a change, and what a change needs before it is merged. In short:
ask in an issue before changing how the browser behaves, run the checks,
and say what you built and tested. Changes that touch process creation,
IPC, file descriptors, shared memory, the GPU process, the network service
or sandbox setup require a security review before merging. How patches are
layered is described in [the patch strategy](plan/05-PATCH-STRATEGY.md).

## Credits

- **[Helium](https://github.com/imputnet/helium)** by imput, whose GPL-3.0
  patch set and tooling Beryllium's code is derived from.
- **[The Chromium Project](https://www.chromium.org/)**, at the core of
  Helium and Beryllium.
- **[ungoogled-chromium](https://github.com/ungoogled-software/ungoogled-chromium)**,
  which Helium is based on.
- **Other Chromium browsers** whose patches the upstream set includes:
  [Inox patchset](https://github.com/gcarq/inox-patchset),
  [Debian](https://tracker.debian.org/pkg/chromium-browser),
  [Bromite](https://github.com/bromite/bromite),
  [Iridium Browser](https://iridiumbrowser.de/) and
  [Brave](https://github.com/brave/brave-core).
  These patches are sorted by vendor in [helium/patches/](https://github.com/imputnet/helium/tree/main/patches).
- **The FreeBSD and OpenBSD Chromium ports**, maintained at
  `chromium@FreeBSD.org` and in OpenBSD ports, whose BSD patch set makes a
  FreeBSD build possible.
- **Earlier Capsicum work on Chromium**: the 2010 Capsicum paper by Watson,
  Anderson, Laurie and Kennaway, and the FreeBSD Capsicum sandbox efforts
  tracked in FreeBSD bug 269234.

## License

All code, patches, modified portions of imported code or patches, and any
other content unique to Helium or Beryllium and not imported from other
repositories is licensed under GPL-3.0. See [LICENSE](LICENSE).

The exception is Beryllium's artwork: the logo, wordmark and icons in
[`artwork/`](artwork/README.md), and the branding files generated from them
in `branding/chromium/` (and their copy in the FreeBSD port), are licensed
under Creative Commons Attribution 4.0 International. See
[LICENSES/CC-BY-4.0.txt](LICENSES/CC-BY-4.0.txt).

The Beryllium name and logo identify the project; neither licence grants
trademark rights. See [TRADEMARKS.md](TRADEMARKS.md).

Helium, included as a submodule, is under its own licenses: GPL-3.0 for
Helium's code, with imported content keeping its original license. For
example, original unmodified code imported from ungoogled-chromium remains
under its
[BSD 3-Clause license](https://github.com/imputnet/helium/blob/main/LICENSE.ungoogled_chromium).
