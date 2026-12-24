#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise inspect-phone with no USB or real fastboot binary."""
from contextlib import redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
import runpy
import subprocess
import unittest
from unittest.mock import patch

main = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                          "tools/cheetah/inspect-phone"))["main"]
VALUES = {
    "is-userspace": "no", "product": "cheetah", "current-slot": "a",
    "unlocked": "yes", "slot-count": "2", "slot-successful:a": "yes",
    "slot-unbootable:a": "no", "slot-successful:b": "no", "slot-unbootable:b": "yes"
}
TOKEN = "FixtureOnly"
ROW = TOKEN + "\tfastboot\n"


class Inspect(unittest.TestCase):
    def invoke(self, args=(), override=None, ok=False):
        calls = []

        def fake(cmd, **opts):
            self.assertEqual(opts, dict(stdin=subprocess.DEVNULL, capture_output=True,
                                        timeout=5, check=True))
            calls.append(cmd)
            if cmd == ["fastboot", "devices"]:
                key, out, err = "devices", ROW, ""
            else:
                self.assertEqual(cmd[:-1], ["fastboot", "-s", TOKEN, "getvar"])
                key = cmd[-1]
                self.assertIn(key, VALUES)
                out = ""
                err = f"(bootloader) {key}: {VALUES[key]}\r\nFinished. Total time: 0.002s\n"
            if override:
                out, err = override(key, len(calls), out, err)
            return subprocess.CompletedProcess(cmd, 0, out.encode(), err.encode())

        output = io.StringIO()
        with patch("subprocess.run", side_effect=fake), redirect_stdout(output), redirect_stderr(output):
            status = main(list(args))
        text = output.getvalue()
        self.assertNotIn(TOKEN, text)
        self.assertNotIn("Confidential", text)
        if args == ("--help",):
            self.assertEqual(status, 0)
            self.assertFalse(calls)
            return
        data = json.loads(text)
        self.assertEqual(status, 0 if ok else 1)
        self.assertEqual(data["installation"], "hold")
        self.assertIn("bootloader version parity", data["unverified"])
        if ok:
            self.assertEqual(data["snapshot"], VALUES)
            self.assertEqual(len(calls), 3 + 2 * len(VALUES))
        else:
            self.assertIn("stop", data)
            self.assertNotIn("snapshot", data)
        return calls

    def test_snapshot_both_streams(self):
        self.invoke(ok=True)
        self.invoke(override=lambda k,n,out,err: (out + err.replace("(bootloader) ", ""), ""), ok=True)

    def test_no_user_supplied_commands(self):
        self.invoke(("--help",))
        for arg in ["--set-active=b", "flash", "reboot", "--serial", "Confidential"]:
            self.assertFalse(self.invoke((arg,)))

    def test_transport(self):
        for bad in ["", ROW + ROW, ROW + "no permissions", "tcp:host fastboot", "-x fastboot"]:
            calls = self.invoke(override=lambda k,n,o,e: (bad, ""))
            self.assertEqual(len(calls), 1)

    def test_missing_duplicate_wrong_and_unknown(self):
        for key in VALUES:
            for bad in ["", f"{key}: Confidential", f"{key}: {VALUES[key]}\n{key}: {VALUES[key]}",
                        f"{key}: {VALUES[key]}\nFAILED Confidential"]:
                self.invoke(override=lambda k,n,o,e: ("", bad) if k == key else (o,e))

    def test_stop_immediately(self):
        for key, val in {"product":"panther", "unlocked":"no", "is-userspace":"yes",
                         "current-slot":"b", "slot-count":"1", "slot-unbootable:a":"yes",
                         "slot-successful:a":"no"}.items():
            calls = self.invoke(override=lambda k,n,o,e: (f"{key}:{val}", "") if k==key else (o,e))
            self.assertEqual(calls[-1][-1], key)

    def test_conflicting_b_flags(self):
        self.invoke(override=lambda key, n, out, err: ("", key + ": yes")
                    if key == "slot-successful:b" else (out, err))

    def test_disconnect_or_change(self):
        self.invoke(override=lambda k,n,o,e: ("Other fastboot", "") if k=="devices" and n>1 else (o,e))
        self.invoke(override=lambda k,n,o,e: (f"{k}:no", "") if k=="slot-unbootable:b" and n>10 else (o,e))
        self.invoke(override=lambda k,n,o,e: ("", "") if n==21 else (o,e))

    def test_redacted_errors(self):
        for exc in [FileNotFoundError("Confidential"), OSError("Confidential"),
                    subprocess.TimeoutExpired(["Confidential"], 5),
                    subprocess.CalledProcessError(1, ["Confidential"], stderr=b"Confidential")]:
            def broken(k,n,o,e):
                raise exc
            self.invoke(override=broken)


if __name__ == "__main__":
    unittest.main()
