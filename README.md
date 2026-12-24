# <img src="packages/thoxos-mobile/app/thoxos.svg" alt="" width="34"> ThoxOS Mobile

**Developer preview 0.1.1** · Pixel 7 Pro (`cheetah`) · Linux ARM64

ThoxOS Mobile puts ThoxMind on the home screen alongside Phone, Messages and Camera. Ask it to draft a reply, refine the wording or build a checklist. ThoxAssist runs locally through the existing Omamobile AI service. The app keeps the conversation in memory and leaves sending the message to you.

**Engineering image 2026.12.24-thox1.** We signed in through the serial console in [ARM64 emulation](docs/CHEETAH-IMAGE.md). ThoxMind rendered its start screen offscreen after a second model check. The archive contains AI supervisor 0.1.2. The source adds a 0.1.3 fix for slow health checks. The modified image is unsigned. Physical boot and recovery remain unverified. The upstream installer erases user data and upstream reports that emergency calls do not work. Keep a separate emergency phone. Do not use the upstream web installer to try this fork.

## Start here

On a Linux workstation, run `tools/thoxos plan` to see the target and package versions. The [developer guide](docs/THOXOS-MOBILE.md) covers running the native chat, rebuilding packages, testing the root filesystem and reviewing the hardware gates.

```bash
git clone https://github.com/ttracx/thoxos-mobile-linux.git
cd thoxos-mobile-linux
tools/thoxos plan
```

The [Linux quick start](docs/THOXOS-MOBILE.md#run-the-chat-on-linux) runs ThoxMind on a workstation. The first build downloads the pinned 529 MB model and compiles the local inference service. No phone is required.

## Foundation

Forked from [Omamobile](https://github.com/omamobile/omamobile/tree/0abae365dc980cf8b0531dbd43cb5b54ff49a92e) by Derek Ross and contributors. Arch Linux ARM, Hyprland, Omarchy, upstream hardware services and storage safeguards remain in place. The [upstream README](UPSTREAM.md) describes the original project and its releases.

See [LICENSE](LICENSE), component licenses, the [ThoxAssist notice](packages/thoxassist/NOTICE) and the [THOX asset policy](packages/thoxos-mobile/BRAND.md).
