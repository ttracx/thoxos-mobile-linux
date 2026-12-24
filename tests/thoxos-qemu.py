#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Boot the Omamobile 2026.11.24 Pixel 7 Pro kernel in a generic ARM64 VM.

Use the five-image directory and optionally a local, trusted raw ext4 file.
The latter uses a disposable snapshot, Linux's existing UFS guard, and a
temporary GPT, then requests the basic systemd target or a serial login
with --login. No phone, ABL,
Android firmware, graphics, or Pixel peripherals are simulated.

Requires Python >= 3.11 with qemu-system-aarch64, unpack_bootimg and lz4
in PATH. Run as an unprivileged user with no devices connected.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import uuid
import zlib


KERNEL = "7.3.0-rc6-omamobile-g00860bdedea4"
PINNED = {
    "boot": "06b4929cd46192c76d507761ce1d6c42c74a7ad2bba4f378600c053df95377cf",
    "init_boot": "b63d038b19b6df7c5683b0b76d1341b73c2c5e34740f52c2bb50d4c2e00eee7c",
    "vendor_boot": "0dc407719e1c15205209c720232f04b9ce0c0408f81d247c4f7bf888041912e9",
    "vendor_kernel_boot": "33edd8d1d4ccb7639bccf0cbfef70e9c14e52d85664de5648491a57feaebb706",
    "dtbo": "c9a0f1ec969b2e840176647ef641df2f5bcefbbcf8a87b75bef587a953bb88b3",
}


def check(condition, msg):
    if not condition:
        raise SystemExit("error: " + msg)


def local_file(path):
    resolved = path.resolve(strict=True)
    check(resolved.is_file() and not str(resolved).startswith(("/dev/", "/proc/", "/sys/")),
          "expected a regular local file")
    return resolved


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def stage_boot(images):
    for name, expected in PINNED.items():
        image = local_file(images / (name + ".img"))
        check(digest(image) == expected, name + ".img differs from the verified release")
        if name in ("boot", "vendor_kernel_boot"):
            subprocess.run(["unpack_bootimg", "--boot_img", image, "--out", name],
                           stdout=subprocess.DEVNULL, check=True)
    with open("Image", "wb") as out:
        subprocess.run(["lz4", "-dc", "boot/kernel"], check=True, stdout=out)
    check(digest(Path("Image")) ==
          "5c41790361ad8cfbca2bd84eed6318bc839d95ea39531a89279b939d20004ebc",
          "unexpected kernel content")
    check(digest(Path("vendor_kernel_boot/vendor_ramdisk00")) ==
          "59a50477f91ccdfc44e307878a05360fcb20d1539890023dffa7ba2a8e188f2d",
          "unexpected ramdisk")


def stage_disk(image):
    # The stock initramfs looks for /sys/block/sda/... with GPT name userdata.
    # Also include a non-allowlisted sentinel partition to exercise the guard.
    with image.open("rb") as source:
        source.seek(1024)
        sb = source.read(1024)
    check(sb[56:58] == b"\x53\xef" and sb[120:136].rstrip(b"\0") == b"omamobile-root",
          "expected an omamobile-root ext4 image")
    sectors, rem = divmod(image.stat().st_size, 512)
    check(not rem and sectors >= 4096, "invalid ext4 image size")
    Path("backing.img").symlink_to(image)
    total = 4096 + sectors
    ptype = uuid.UUID("0fc63daf-8483-4772-8e79-3d69d8477de4").bytes_le

    def entry(first, last, name):
        return struct.pack("<16s16sQQQ72s", ptype, uuid.uuid4().bytes_le, first,
                           last, 0, name.encode("utf-16le"))

    table = (entry(2048, 2047 + sectors, "userdata") +
             entry(64, 1023, "guard_test")).ljust(16384, b"\0")
    disk = uuid.uuid4().bytes_le

    def header(pos, other, pt):
        data = bytearray(struct.pack("<8sIIIIQQQQ16sQIII", b"EFI PART", 65536,
                                     92, 0, 0, pos, other, 34, total - 34, disk,
                                     pt, 128, 128, zlib.crc32(table)))
        struct.pack_into("<I", data, 16, zlib.crc32(data))
        return data.ljust(512, b"\0")

    mbr = bytearray(512)
    struct.pack_into("<B3sB3sII", mbr, 446, 0, b"\0\x02\0", 238,
                     b"\xff\xff\xff", 1, min(total - 1, 0xffffffff))
    mbr[-2:] = b"\x55\xaa"
    Path("prefix.img").write_bytes((mbr + header(1, total - 1, 2) +
                                    table).ljust(2048 * 512, b"\0"))
    Path("suffix.img").write_bytes((table + header(total - 1, 1, total - 33)
                                    ).rjust(2048 * 512, b"\0"))
    # Only QEMU sees this descriptor. A disposable QEMU snapshot covers all
    # three extents. The middle one is the exact, unmodified ext4 file.
    Path("snapshot.vmdk").write_text(f"""# Disk DescriptorFile
version=1
CID=346eafab
parentCID=ffffffff
createType="twoGbMaxExtentFlat"

# Extent description
RW 2048 FLAT "prefix.img" 0
RW {sectors} FLAT "backing.img" 0
RW 2048 FLAT "suffix.img" 0

# The Disk Data Base
ddb.adapterType = "lsilogic"
""")


def report(log, rootfs, login=False):
    log = re.sub(r"\x1b[\]P][^\x1b\n]*\x1b\\", "", log)
    log = re.sub(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|[78M])", "", log)
    log = re.sub(r"Reached target basic\.target\s*[-–]\s*Basic System",
                 "Reached target Basic System", log)
    markers = ["Machine model: linux,dummy-virt", "Run /init as init process",
               "omamobile: ufs-ro: guard running", "simplefb trigger skipped:",
               "bring-up probe skipped:", "omamobile: first light on " + KERNEL]
    if rootfs:
        markers += ["whole-disk node removed", "(userdata) left writable (allowlist)",
                    "(guard_test) set read-only", "EXT4-fs (sda1): mounted filesystem",
                    "arch: switching to Arch Linux on /dev/sda1", "running in system mode",
                    "Detected architecture arm64", "Welcome to ThoxOS Mobile",
                    "Reached target Basic System"]
    faults = ["Kernel panic", "Kernel BUG", "Oops:", "Out of memory: Killed process"]
    if login:
        markers += ["Started Omamobile AI supervisor", "Startup finished in",
                    "thoxos-mobile login:"]
        faults += ["omamobile-ai.service: Failed", "omamobile-ai.service: Main process exited"]
    for line in log.splitlines():
        if (any(m in line for m in markers + faults)
                or "failed" in line.lower() or "Startup finished in" in line):
            # Print selected milestones without terminal escapes or control strings.
            print("".join(c for c in line if c.isprintable())[:250])
    check(not any(m in log for m in faults), "guest fault")
    missing = [m for m in markers if m not in log]
    check(not missing, "missing serial markers: " + ", ".join(missing))
    milestone = "serial login" if login else ("basic.target" if rootfs else "initramfs")
    print("ok - generic ARM TCG boot through", milestone)
    print("No handset, bootloader, radio, or desktop validation.")


def run(qemu, image, timeout, login):
    bootargs = "earlycon=pl011,0x09000000 console=ttyAMA0 rdinit=/init loglevel=8 cma=16M"
    cmd = [qemu, "-machine", "virt,gic-version=3", "-accel", "tcg,thread=single",
           "-cpu", "cortex-a76", "-smp", "1", "-m", "384M", "-no-user-config",
           "-nodefaults", "-display", "none", "-monitor", "none", "-serial",
           "stdio", "-nic", "none", "-no-reboot", "-kernel", "Image",
           "-initrd", "vendor_kernel_boot/vendor_ramdisk00"]
    if image:
        stage_disk(image)
        before = digest(image)
        target = "multi-user.target" if login else "basic.target"
        bootargs += (f" omamobile.noresize systemd.unit={target}"
                     " systemd.log_target=console systemd.log_level=info systemd.show_status=1")
        cmd += ["-drive", "if=none,format=vmdk,id=sys,file=snapshot.vmdk,snapshot=on",
                "-device", "ich9-ahci,id=ahci", "-device", "ide-hd,bus=ahci.0,drive=sys"]
    else:
        bootargs += " omamobile.initramfs"
    cmd += ["-append", bootargs]
    with open("serial.log", "wb") as serial:
        with subprocess.Popen(cmd, env=dict(os.environ, TMPDIR=os.getcwd()),
                              stdin=subprocess.DEVNULL, stdout=serial,
                              stderr=subprocess.STDOUT) as guest:
            try:
                rc = guest.wait(timeout)
            except subprocess.TimeoutExpired:
                rc = None
            finally:
                if guest.poll() is None:
                    guest.terminate()
                    try:
                        guest.wait(4)
                    except subprocess.TimeoutExpired:
                        guest.kill()
                        guest.wait()
    if image:
        check(before == digest(image), "the original ext4 bytes changed")
        print("ok - original root bytes unchanged", before)
    log = Path("serial.log").read_text(encoding="utf-8", errors="replace")
    if rc not in (None, 0):
        print(ascii(log[-1000:]))
    check(rc in (None, 0), "QEMU exited with status %s" % rc)
    report(log, bool(image), login)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path, help="verified boot images directory")
    parser.add_argument("--rootfs", type=Path, help="optional trusted raw ext4 file")
    parser.add_argument("--login", action="store_true",
                        help="require the AI service and console login prompt, without logging in")
    parser.add_argument("--timeout", type=int, help="seconds before terminating the VM")
    opts = parser.parse_args()
    if opts.login and not opts.rootfs:
        parser.error("--login requires --rootfs")
    if opts.timeout is not None and opts.timeout < 1:
        parser.error("--timeout must be positive")
    for tool in ("qemu-system-aarch64", "unpack_bootimg", "lz4"):
        check(shutil.which(tool), tool + " required")
    qemu = str(Path(shutil.which("qemu-system-aarch64")).resolve())
    images = opts.images.resolve(strict=True)
    image = local_file(opts.rootfs) if opts.rootfs else None
    old = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            stage_boot(images)
            run(qemu, image, opts.timeout or (300 if opts.login else 180 if image else 15),
                opts.login)
        finally:
            os.chdir(old)


if __name__ == "__main__":
    main()
