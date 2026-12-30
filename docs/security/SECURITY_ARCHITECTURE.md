# FreeBSD security architecture

Review baseline [87cd85e](https://github.com/johnjanik/Beryllium/tree/87cd85e), FreeBSD 16-CURRENT amd64. This is a source review of the port and patch series. The packaged binary, kernel and full patched Chromium tree were unavailable. See the [control matrix](SECURITY_CONTROL_MATRIX.md) for verification work.

**Default launches have no Beryllium process confinement.** The browser retains the user's authority. Separate processes, child hardening and web permission checks each address a different part of the problem. Treat the experimental renderer mode as an additional layer with limited coverage.

## From checkout to installed code

The port in [freebsd/ports/www/beryllium](../../freebsd/ports/www/beryllium) combines Chromium distfiles, imported BSD patches, the Helium submodule (9182fe6), and [Beryllium's ordered patches](../../patches/series). Review the series in order because later patches change earlier launch and IPC decisions. Edit the original inputs and run freebsd/tools/sync-port to reproduce the packaged copies.

Helium supplies privacy patches and GN inputs. The port generates arguments with freebsd/tools/gnargs-from-flags, combining those inputs with flags.freebsd.gn and port options. The privacy record pins values even when Helium omits them. Review the generated arguments and the resulting executable separately.

For release installs, install.sh checks the SSH signature on RELEASE against its signer and revocation policy and compares the package digest with the signed record. This depends on obtaining a trusted installer. Local builds and explicit unsigned installs have different trust assumptions. See [signing](../../freebsd/SIGNING.md).

## Process boundaries

| Component | Authority and data flow |
|---|---|
| Browser | Owns profile, windows and launcher decisions. Grants children access through Mojo messages and descriptors. Remains outside capability mode. |
| Renderer | Processes web content. Chromium site assignment separates sites where active. Only an explicitly selected lockdown requests kernel confinement. |
| Utility | The optional BerylliumCapsicumUtilities policy selects DataDecoderService, Unzipper and FilePatcher. A test selector also exists. Network, storage and audio need separate policies. |
| GPU | Receives rendering work and uses driver resources. WebGPU defaults off. GPU sandbox status reporting confers no isolation. |
| Desktop | Display server, file chooser and external helpers sit outside the renderer policy. Record X11 or Wayland and the actual backend when testing. |

## An opted-in launch

1. The launcher selects a policy before sending the Mojo invitation. Child descriptor cleanup and the child no-new-privileges feature also apply independently of renderer confinement.
2. The renderer prepares resources such as fonts, checks inherited descriptors, reduces rights, limits standard streams and applies process restrictions. It enters capability mode and checks the mode locally.
3. The browser waits for kernel confirmation before releasing the invitation. The ordinary gated path discards the pending invitation on failure or timeout. Check debugger-specific behavior separately. Review beryllium-invite-after-lockdown.patch together with beryllium-utility-lockdown.patch in [patches/security](../../patches/security).
4. Once connected, shared memory and transferred descriptors carry authority. Anonymous memory, sender rights reduction and receive checks address different stages. Mode confirmation alone cannot establish that every later grant is appropriate.

The [sandbox manual](../../man/beryllium-sandbox.7) describes release behavior. Use Chromium's [sandbox design](https://chromium.googlesource.com/chromium/src/+/HEAD/docs/design/sandbox.md) for design context and [site isolation](https://www.chromium.org/Home/chromium-security/site-isolation/) for web boundaries. Verify FreeBSD behavior independently with the target kernel.
