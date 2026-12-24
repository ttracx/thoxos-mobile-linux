# ThoxOS Mobile 0.1.1

Developer preview · 24 December 2026

## Scope

This fork descends from Omamobile main at `0abae365dc980cf8b0531dbd43cb5b54ff49a92e`. It preserves the original kernel interfaces, package names, service paths, storage guard and recovery rules. The initial build profile targets the Pixel 7 Pro only. Other upstream devices have no THOX qualification.

| Part | Implementation |
| --- | --- |
| System | [Image builder](../rootfs/build-inside) writes a branded manifest and hostname. [Release metadata](../rootfs/thoxos-release) preserves the distro ID. Settings shows the preview, support limits and credits. |
| Shell | [First login](../packages/omamobile-shell/bin/omamobile-setup-user) applies the packaged theme to a new default profile. The [home model](../packages/omamobile-shell/plugins/omamobile.home/HomeModel.js) includes ThoxMind. Existing custom themes and saved layouts stay intact. |
| Chat | [Qt app](../packages/thoxos-mobile/app) runs as an ordinary user. It checks service readiness, keeps a failed draft and asks before clearing a conversation. Each request includes up to four preceding question and answer pairs. |
| Inference | [ThoxAssist](../packages/thoxassist) installs the verified model, profile and systemd service override. The Rust supervisor launches a CPU-only llama.cpp process on demand. The profile requests two threads, one slot, 8,192 tokens and a 180-second idle timeout. Measure these defaults on a phone before tuning. |

The pinned [ThoxAssist-0.8B Q4_K_M](https://huggingface.co/Thox-ai/ThoxAssist-0.8B/tree/911e45c0008be0e8be5fe8d8e79731ab47ff7dfe) weighs 529,288,992 bytes. The [package recipe](../packages/thoxassist/PKGBUILD) verifies SHA-256 before installation. The source tree excludes weights, compiled binaries, signing keys, firmware and phone data.

### Privacy and failure behavior

ThoxMind talks directly to loopback at `127.0.0.1:8080` on the device. It ignores proxy configuration and has no redirect, hosted provider, file access tool or message dispatch path. The app writes no chat history. Its Clear action discards the displayed session. No secure erasure of OS memory, swap or inference caches is claimed.

The local service has no per-app authentication in this profile. Another local process could reach it. Keep development devices single-user, avoid sensitive prompts and review isolation and logging before a pilot. Typed launcher search requires a separate confirmation before handing text to a configured coding agent. Voice, coding agents, browser, weather and package updates have independent network behavior.

## Run the chat on Linux

Use a Linux workstation with Git, Bash, Python 3.11 or newer, Qt runtime dependencies, a C++17 compiler, CMake, make or Ninja, recent stable Rust with Cargo, curl and GNU coreutils. Use a checkout on a filesystem that preserves symlinks and executable modes. Run as a regular user. Reserve several GiB for build files. Downloads occur during setup and compilation.

```bash
tools/thoxos plan
python3 -m venv out/host-venv
source out/host-venv/bin/activate
python -m pip install PySide6-Essentials==6.12.1
tools/thoxos check
tools/thoxos-host-build
```

The last command verifies the pinned model and llama.cpp archive, compiles the server and supervisor and drives the Qt Send button twice offscreen. Expect two local responses. If compilation runs short of memory, retry with `JOBS=2 tools/thoxos-host-build`. Stop on a checksum mismatch. Remove only the failed download and fetch it again from the pinned source.

To open a new interactive session in the same environment, run the following command from the checkout.

```bash
tools/thoxos-host \
  --supervisor out/thoxos-host/rust/debug/omamobile-ai \
  --llama out/thoxos-host/llama/bin/llama-server \
  --model out/thoxos-host/ThoxAssist-0.8B.Q4_K_M.gguf
```

The host uses temporary loopback ports and refuses an installed system override directory. Closing the app ends the temporary supervisor. To repeat the automated example, append `--smoke --captures out/chat-capture` with an unused output directory. The example drafts a team message and changes the time from 3 PM to 4 PM. It never sends a message.

## Prepare a local ARM64 build

These steps are for a separate Linux build machine with Docker configured for ARM64, GnuPG, the [upstream build prerequisites](../CONTRIBUTING.md) and a matching cheetah kernel output tree including its module archive. Follow [release engineering, section 10](RELEASES.md) for local package trust. Keep the generated signing directory private and outside artifacts. Run key creation only for a new build identity.

```bash
tools/local-key-init cheetah
tools/fetch-published --channel development out/cheetah/published
tools/thoxos packages
KERNEL_OUT=/absolute/path/to/cheetah/kernel-output tools/thoxos rootfs
```

The development snapshot can change. Record the downloaded index, source revision, tool versions and output manifest per build. Verify signatures and the module release. Stop on any mismatch or missing package. Run `tests/thoxos-image /absolute/path/to/uncompressed.img` on the uncompressed ext4 filesystem. This read-only check needs debugfs and verifies the installed application, model digest, service and system identity. The local build commands have no flash action. Retain the last verified output separately and discard a failed staging tree.

## Engineering image

The [Pixel 7 Pro validation record](CHEETAH-IMAGE.md) covers the 0.1.1 ARM64 image, its boot files, original inputs and the limits of virtual hardware. Its stable base and application-local Qt bindings differ from the normal local-channel build above. Do not apply package updates to this test image.

## Earlier verification record (0.1.0)

The following results cover the initial engineering build. The public package uses the [THOX website mark](../packages/thoxos-mobile/BRAND.md). See GitHub Actions for the status of the current branch.

| Check | Result and limit |
| --- | --- |
| Targeted integration | Four package suites passed, including 13 client tests and 3 Qt tests spanning six viewport sizes. Staging, provisioning, launcher paths, configuration errors and refusing flash commands were exercised. The package runner skipped a Cargo subcheck for an incomplete offline cache. Rust tests ran separately. |
| Native inference | The pinned model ran through the Rust service and CPU llama.cpp on x86-64 Linux. An early draft invented details. After tightening the instructions, two consecutive runs preserved the prototype, bench test and revised time. This is a functional check only. Review generated text. |
| ARM64 | The Rust supervisor cross-compiled for aarch64-unknown-linux-gnu. All seven tests passed under QEMU user-mode and seven passed on the Linux host. The ARM inference engine and full operating system still need device tests. |
| Shell and Settings | Home 15/15, drawer 20/20, launch 22/22. The theme applied through headless Omarchy. Settings built separately on Qt 6.8.2 and passed 22 core and 3 lifecycle tests. |
| Image contents | A disposable ext4 fixture with the staged files, host Settings executable and real model passed the read-only check. Removing the weights made it fail. This fixture cannot boot. |
| Wider suite | 41 of 47 package suites passed. The development environment refused local socket or bus operations in mmd, install-link, sensors, modem-sit and shell. Settings lacked qmake6 in the main runner. The full top-level run stopped at installer signing fixtures. GnuPG and D-Bus socket failures also occurred on the upstream base. Rerun on a normal Linux machine before device work. |

## Release gates

1. **Build engineering** must rerun `tests/packages`, `tests/all` and the image checks on a host with Unix sockets, D-Bus, GnuPG, Qt and the Android boot tools. Verify a complete signed ARM64 build and its recovery material.
2. **Device owner** must authorize any write and have verified backups, stock recovery and a separate emergency phone. Read [device safety](../AGENTS.md) and [upstream limitations](../UPSTREAM.md). Installation destroys user data. Preserve stock slot A. Stop before any write if the device, backup, recovery image or slot state is uncertain.
3. **Hardware QA** must verify boot and recovery on a spare Pixel 7 Pro. Test touch, rotation, virtual keyboard, sleep, charging, audio, Wi-Fi, camera, modem and ordinary calls with a consenting test partner. Never place test calls to emergency services. Record offline inference latency, peak memory, sustained temperature and battery drain. Confirm service behavior with networking disabled.
4. **Product and security** must review process isolation, privacy, dependencies, brand rights and handset results before any release. Upstream support tables do not establish THOX support.
