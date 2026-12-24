# ThoxOS Mobile for Pixel 7 Pro

**2026.12.24-thox1 · 0.1.1 · cheetah · ARM64**

The Pixel kernel and initramfs mounted the ThoxOS root under QEMU. A temporary user signed in through the serial console. ThoxMind rendered its start screen offscreen after a second model check. This is an unsigned engineering image. The physical Pixel bootloader, display, login and recovery remain untested. Keep it off daily-use phones. Installation erases user data and upstream reports that emergency calling does not work.

## Image identity

| Component | Value |
| --- | --- |
| Linux | `7.3.0-rc6-omamobile-g00860bdedea4` |
| Kernel package | `linux-omamobile-7.3.0rc6.r906.g00860bdedea4-1` |
| Boot input | `omamobile-device-cheetah-0.1.63-1` |
| Root input | [Omamobile 2026.11.24](https://pkgs.omamobile.org/releases/cheetah/2026.11.24/manifest.json), stable, cheetah |
| Original compressed root SHA-256 | `4486dfc2454d6c9c78469c029ed5c84c2c652abd88f64be948173b02f0a7c86f` |
| THOX packages Git tree | `869ad2b7546fa284383f2cbb234f1e84b66e7fc8` |
| THOX compressed root SHA-256 | `e6d6b6ddbbad46955950c14de234de150977a036ff93cb6f49798d025498bf2e` |
| THOX raw ext4 SHA-256 | `0dd680756bc5331f75f43215b337315ac76d33c36aae8a84969ab8ff050344bd` |
| Size | 3,631,611,111 bytes compressed, 11,475,615,744 bytes raw |

The upstream signature covers the original release. The five boot images were rebuilt from signed binary packages and compared byte for byte with that release. No kernel source build was required. Android v4 headers, the boot and init_boot AVB footers with the pinned AOSP test key, both GS201 device trees and the board overlay were checked. The original root includes device package 0.1.61-1. Its boot inputs, descriptor and 15 overlays match the newer package. The modified filesystem and combined bundle carry no release signature.

## Assembly and runtime

The builder verified the upstream root, then staged the package install outputs on a disposable ext4 copy with debugfs. It recorded the local files and dependencies in the package database with validation set to none. It applied the THOX identity, changed the hostname and rebuilt the manifest. The checks covered all 411 staged paths, ownership, symlink targets, target executables, the first-boot placeholders, enabled services, the model checksum and a read-only five-pass e2fsck. Decompressing the result reproduced the raw bytes.

The six archived components are Settings 0.1.9, shell 0.2.187, the 0.1.2 AI supervisor, CPU llama.cpp at `98d67c8`, ThoxAssist at `911e45c` and ThoxOS Mobile 0.1.1. The llama.cpp build uses ARMv8.2-A with dot product and FP16. Settings links against the image's Qt 6.12.0. The image uses Python 3.14 with application-local AArch64 bindings and system Qt plugins. The normal [local build](THOXOS-MOBILE.md#prepare-a-local-arm64-build) uses the distribution's PySide6 package. Avoid mixing the two or applying stable-channel package upgrades. The latter have not been qualified for this overlay.

| Python wheel input | SHA-256 |
| --- | --- |
| PySide6 Essentials 6.12.0, cp310-abi3 manylinux_2_39_aarch64 | `08c5841063fc1df69b7fa1ee405f539e66576a83fc48004be3e2c5e35ccbfa69` |
| Shiboken6 6.12.0, cp310-abi3 manylinux_2_39_aarch64 | `ff72a72b3277b418902d562b987b33a6f6818bed9fe40a49d634d09bc67f620e` |

ARM64 user-mode emulation passed Settings `--check`, seven Rust tests and three offscreen UI tests covering six layouts. A separate host Qt client received two local replies from the ARM64 supervisor and ARM64 llama-server using the installed model's verified bytes. No phone performance figures can be inferred from those tests.

## Boot results and limits

The first ARM64 snapshot reached Basic System. A repeat with 384 MiB of VM memory took 120.864 seconds. A multi-user boot started the Omamobile AI supervisor, finished systemd startup in 141.531 seconds and displayed the ThoxOS console login prompt. That run used the empty first-boot placeholders and created no user. A serial prompt does not establish successful login or graphics.

Three diagnostics remain in the multi-user log. The automatic GPT generator returned status 1 with the guarded synthetic disk. Systemd reported that the upstream wait-online unit is masked. The boot-success service cannot mark a slot in a VM without Android slot metadata or a devinfo partition. Leave that guard and the real slot handling unchanged. These results do not establish slot persistence or peripheral support on a handset.

### Provisioning test

A separate, single-core test with 384 MiB of guest RAM and temporary answers reached a login prompt. The boot splash process crashed, the modem bridge repeatedly timed out, the network dispatcher timed out and wireless regulatory setup failed. We stopped that attempt before a user could sign in. This generic virtual board has neither a Pixel display nor a modem. The results leave those failures open for hardware investigation.

A two-core headless run reached the login prompt and timed out after 25 minutes during provisioning. The source filesystem still matched the pinned digest. The headless `--session` profile uses a single virtual core, 640 MiB of file-backed RAM and no network interface. Its kernel command line disables Plymouth and masks the modem bridge only for this run. It keeps the original initramfs, storage guard, account setup and AI service. These VM settings do not change the image or device configuration.

In the isolated single-core run, the image created a temporary user, completed startup, accepted the password and removed the answer file. The user had the password lock settings and both firstboot and the AI supervisor were active. Only the Android slot confirmation unit remained failed when the test inspected systemd. Settings passed `--check`.

The first model check failed on the first two cold starts. In a live session we then queried the supervisor. The two health reads took 2.387 and 2.997 seconds. The model catalog and properties each returned in under 10 ms. The next application check discovered ThoxAssist-0.8B, and the installed QML rendered a 390 × 780 window. The PNG captured in the VM has SHA-256 `158191f0032ba3ffc8edb5600ca4dc16a736e7e690ac6f041f414df9f6cc5b10`. A fresh end-to-end run of `--session` reproduced the initial failure, invoked the visible Retry button and passed model discovery and frame checks. The raw filesystem digest did not change. This tests the Qt app offscreen. The graphical login manager, physical display, touch and text generation on a booted handset remain untested.

### Supervisor follow-up

The archived thox1 image contains supervisor 0.1.2. Its health route waits for the optional power-profile helper without a deadline. In a separate controlled test, an eight-second delay in that helper caused the packaged ARM64 supervisor to miss the client's four-second deadline. This reproduces a failure mode seen at first launch. It does not prove the precise cause of each failed cold check.

The 0.1.3 source limits the power-profile query to 500 ms, stops a delayed helper and returns `unknown` for that field. The same client found the model in 0.68 seconds under the injected delay with the new ARM64 test build. Nine supervisor tests passed under ARM64 user-mode emulation. Under the same injected delay the Linux Qt client completed two local generations with the patched ARM64 service, the ARM64 llama-server and the verified model. The reply preserved the prototype bench test and changed the requested time from 3 PM to 4 PM. These timings describe the test environment only. The original archive is unchanged. Rebuild and verify the complete image before any device release.

## Installer and packaging checks

The offline installer verified the boot set, module release and root checksum. At `d33bda9d`, the following six suites passed individually with synthetic inputs. The phone was a stand-in. A separate, networkless x86 VM ran GnuPG 2.4.7 for operations requiring an agent. Its signing keys were temporary test fixtures.

| Suite | Checks passed |
| --- | ---: |
| `tests/install-phone` | 43 |
| `tests/install-guided` | 53 |
| `tests/make-bundle` | 23 |
| `tests/build-packages-host-tools` | 5 |
| `tests/stage-boot-files` | 5 |
| `tests/local-builds` | 20 |

The combined `tests/all` run lost its connection to the GnuPG guest during `local-builds`. A follow-up guided run timed out after 39 checks. The complete, standalone run above passed all 53. The Docker and package repository tests need a host with the Arch container image and `repo-add`. The full run, release signing, updates and recovery still require independent verification.

The initramfs installer suite passed 13 checks. In a single-user namespace that cannot represent UID 0, the synthetic vendor registry fixture now uses the test user. The real extractor is unchanged. Its 94 applicable tests passed, with the optional FAT case skipped. The separate first-boot harness and read-only inspection suites passed seven and eight tests respectively.

## Repeat the offline checks

Use an unprivileged Linux account, Python 3.11+, GNU tools, zstd, e2fsprogs, cpio, LZ4, QEMU system AArch64 and AOSP unpack_bootimg. Keep the root image, sidecars and boot directory together. Set BUNDLE to the absolute directory containing them. Use a new location for the decompressed file with at least 12 GB available. Run from the source checkout.

```bash
set -eu
dir="${BUNDLE:?set BUNDLE to the extracted directory}"
root="$dir/omamobile-rootfs-cheetah-2026.12.24-thox1-aarch64"
boot="$dir/ThoxOS-Mobile-cheetah"
echo "e6d6b6ddbbad46955950c14de234de150977a036ff93cb6f49798d025498bf2e  $root.img.zst" | sha256sum -c -
bash "$boot/install" --verify-only --unsigned
test ! -e "$root.img"
zstd -d "$root.img.zst" -o "$root.img"
echo "0dd680756bc5331f75f43215b337315ac76d33c36aae8a84969ab8ff050344bd  $root.img" | sha256sum -c -
e2fsck -fn "$root.img"
tests/rootfs-smoke "$root.img" "$root.MANIFEST"
tests/thoxos-image "$root.img"
python3 tests/thoxos-qemu.py "$boot/images" --rootfs "$root.img" --login --timeout 300
```

The validator pins all five images, extracts the kernel and ramdisk and starts a generic virt board without networking. It maps a snapshot of the root as a synthetic GPT userdata partition. A sentinel partition must become read-only while userdata stays writable. The original image hash must remain unchanged. QEMU uses a smaller contiguous memory allocation for this test. It skips board-specific display setup and the physical bring-up probe. Omit `--login` to stop at the basic target. Supplying just the images directory tests the initramfs only.

To exercise the additional headless profile, use OpenSSL with `passwd -6` support and a private temporary directory with 2 GB free. Run from this checkout. The original archive predates the session test.

```bash
python3 -I tests/thoxos-session-test.py
python3 -I tests/cheetah-inspect.py
python3 -I tests/thoxos-qemu.py "$boot/images" --rootfs "$root.img" --session --timeout 3600
```

The first-boot service has a 45-minute timeout. Allow up to an hour for the entire VM check. The helper accepts only the raw filesystem digest above for this mode. It verifies the 4 KiB placeholder and maps a substitute block into the VM snapshot. The test password is generated for one run. The helper checks the storage guard, waits for systemd startup, signs in through the serial console and checks the ordinary user's password settings, local AI discovery and offscreen Qt window. If discovery fails, the test reports the failure and tries the visible Retry control once. A successful retry still leaves the initial failure in the output. Each successful run must finish with the original raw filesystem checksum. No prompt is sent for text generation in this profile.

To rebuild the boot images, use the extracted **original** release directory with signed SHA256SUMS, the two package archives named in [rebuild-boot](../tools/cheetah/rebuild-boot) and their detached signatures. Supply the pinned AOSP toolchain in OMAMOBILE_TOOLCHAIN, GnuPG, gpgv and the device-tree utilities. The destination must be new.

```bash
tools/cheetah/rebuild-boot "$PWD" "$ORIGINAL" "$PACKAGE_CACHE" "$NEW_OUTPUT"
```

Stop on any failed signature, checksum, storage guard or missing boot milestone. Retain the known-good inputs and discard the failed scratch copy. The [release gates](THOXOS-MOBILE.md#release-gates) cover separately approved handset work. Do not use the upstream web installer for this fork.

## Read-only hardware inspection

Use this only when a spare Pixel 7 Pro is **already** at the bootloader fastboot screen. The command needs Python 3.9+ and the Android platform tools on the computer.

```bash
python3 tools/cheetah/inspect-phone
```

The tool accepts no device or command arguments. It checks for one USB transport, pins each read to that device, then compares two samples of the product, mode, unlock state, slot count and slot flags. It prints only known field values or a short stop reason. It never reboots, unlocks, switches slots or writes to the phone.

Exit zero means that the observed fields were stable and consistent with the expected starting state on stock slot A. A locked device, missing field, wrong mode, inconsistent reply or disconnect stops the check. Leave the device unchanged. The result always says `"installation": "hold"`. Bootloader version parity, backups, physical boot and recovery are separate [release gates](THOXOS-MOBILE.md#release-gates).
