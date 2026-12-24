#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Session harness tests with synthetic serial input and no device access."""
from contextlib import chdir, redirect_stdout
import io
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

vm = runpy.run_path(str(Path(__file__).with_name("thoxos-qemu.py").resolve()))
BOOT = ("""Machine model: linux,dummy-virt
Run /init as init process
omamobile: ufs-ro: guard running
simplefb trigger skipped:
bring-up probe skipped:
omamobile: first light on """ + vm["KERNEL"] + """
whole-disk node removed
(userdata) left writable (allowlist)
(guard_test) set read-only
EXT4-fs (sda1): mounted filesystem
arch: switching to Arch Linux on /dev/sda1
running in system mode
Detected architecture arm64
Welcome to ThoxOS Mobile
Reached target Basic System
Started Omamobile AI supervisor
thoxos-mobile login:
Startup finished in 1s
""").encode()
CHALLENGE = b"Password:"
SHELL = b"thoxqa@thoxos-mobile $ "
PASS = b"THOX_SESSION_OK"


class SessionTest(unittest.TestCase):
    def drive(self, *chunks, timeout=10):
        output = io.StringIO()
        guest = Mock(stdin=io.BytesIO())
        with redirect_stdout(output), patch("select.select", return_value=([1], [], [])), \
                patch("os.read", side_effect=[*chunks, b""]):
            vm["check_session"](guest, b"disposable", timeout)
        self.assertNotIn("disposable", output.getvalue())
        self.assertNotIn("private-data", output.getvalue())
        return guest.stdin.getvalue().splitlines()

    def test_login_and_probe(self):
        lines = self.drive(BOOT + b"failed: private-data", CHALLENGE[:3],
                           CHALLENGE[3:], SHELL, PASS[:5], PASS[5:])
        self.assertEqual(lines, [b"thoxqa", b"disposable", vm["probe_command"]()])
        self.assertNotIn(PASS, lines[-1])
        self.assertNotIn(b"THOX_SESSION_FAIL", lines[-1])

    def test_only_clean_exit_passes(self):
        for script, expected in [(b"pass", PASS), (b"raise SystemExit(1)", b"THOX_SESSION_FAIL")]:
            with patch.object(Path, "read_bytes", return_value=script):
                cmd = vm["probe_command"]()
            self.assertEqual(subprocess.check_output(["sh", "-c", cmd]).strip(), expected)

    def test_no_unverified_root(self):
        with tempfile.TemporaryDirectory() as tmp, patch("subprocess.Popen") as start:
            root = Path(tmp) / "root.img"
            root.write_bytes(b"wrong image")
            with self.assertRaisesRegex(SystemExit, "exact thox1"):
                vm["run"]("qemu", root, 10, True, True)
            with self.assertRaisesRegex(SystemExit, "placeholder"):
                vm["firstboot_extents"](root, 100000, b"disposable")
            start.assert_not_called()

    def test_overlay_only_replaces_the_answer_block(self):
        marker = subprocess.check_output(["bash", vm["PROBE"].parents[1] / "rootfs/placeholders",
                                          "marker", "/etc/omamobile/firstboot.conf"])
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            image = Path(tmp) / "test.img"
            with image.open("wb") as fp:
                fp.seek(vm["ANSWER_OFFSET"])
                fp.write(marker)
                fp.truncate(vm["ANSWER_OFFSET"] + 8192)
            sectors = image.stat().st_size // 512
            before = vm["digest"](image)
            with patch("subprocess.check_output", return_value=b"$6$salt$" + b"A" * 86) as hash_pw:
                extents = vm["firstboot_extents"](image, sectors, b"fixture-only")
            hash_pw.assert_called_once_with(["openssl", "passwd", "-6", "-stdin"],
                                            input=b"fixture-only\n")
            self.assertEqual(vm["digest"](image), before)
            lines = extents.splitlines()
            self.assertEqual(sum(int(s.split()[1]) for s in lines), sectors)
            self.assertEqual(lines[1], 'RW 8 FLAT "answers.img" 0')
            self.assertEqual(int(lines[2].split()[-1]), sectors - 8)
            answers = Path("answers.img")
            self.assertEqual(answers.stat().st_mode & 0o777, 0o600)
            self.assertEqual(answers.stat().st_size, 4096)
            self.assertNotIn(b"fixture-only", answers.read_bytes())

    def test_guard_and_startup(self):
        with self.assertRaisesRegex(SystemExit, "missing serial markers"):
            self.drive(BOOT.replace(b"set read-only", b"absent"))
        with self.assertRaisesRegex(SystemExit, "timeout"):
            self.drive(timeout=0)
        with self.assertRaisesRegex(SystemExit, "guest exited"):
            self.drive(BOOT.replace(b"Startup finished in", b"starting"))

    def test_out_of_order_and_echo_cannot_pass(self):
        with self.assertRaisesRegex(SystemExit, "guest exited"):
            self.drive(BOOT + PASS, CHALLENGE, SHELL + PASS, vm["probe_command"]())

    def test_guest_faults(self):
        for fault in (*vm["FAULTS"], *vm["LOGIN_FAULTS"], "omamobile-firstboot.service: Failed",
                      "Login incorrect", "THOX_SESSION_FAIL"):
            with self.subTest(fault), self.assertRaisesRegex(SystemExit, "guest fault"):
                self.drive(BOOT, CHALLENGE, SHELL, fault.encode() + PASS)


if __name__ == "__main__":
    unittest.main()
