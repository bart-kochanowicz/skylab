#!/usr/bin/env python3
"""Local test of ansible/roles/power/files/pad-guide. Run by scripts/validate.sh.

    python3 ansible/tests/test-pad-guide.py

The "input device" is a named pipe that the test writes struct input_event records to; systemctl is a stub
that logs its calls. Closing the pipe ends the helper, as an unplugged receiver does.
"""

import os
import struct
import subprocess
import sys
import tempfile
import time
import unittest

HELPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "roles", "power", "files", "pad-guide")
EVENT = struct.Struct("@llHHi")
HOME, OTHER = 0x13C, 0x130
HOLD = 0.6
SESSION = "moonlightos-session.target"
START = f"--no-block start {SESSION}"


class PadGuideTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.device = self.path("event3")
        os.mkfifo(self.device)
        with open(self.path("systemctl"), "w", encoding="ascii") as out:
            out.write(f"#!/bin/sh\necho \"$*\" >> '{self.path('calls')}'\n")
        os.chmod(self.path("systemctl"), 0o755)

    def path(self, name):
        return os.path.join(self.tmp.name, name)

    def play(self, *steps, extra=()):
        """Run the helper; steps are (seconds to wait, button, value). Returns (calls, request written)."""
        proc = subprocess.Popen([sys.executable, HELPER, self.device, "--hold", str(HOLD),
                                 "--request", self.path("request"), "--systemctl", self.path("systemctl"), *extra],
                                stdout=subprocess.PIPE, text=True)
        with open(self.device, "wb", buffering=0) as pipe:
            for delay, code, value in steps:
                time.sleep(delay)
                pipe.write(EVENT.pack(0, 0, 1, code, value))
            time.sleep(0.2)
        self.output = proc.communicate(timeout=10)[0]
        self.assertEqual(proc.returncode, 0, self.output)
        try:
            with open(self.path("calls"), encoding="ascii") as calls:
                called = calls.read().splitlines()
        except FileNotFoundError:
            called = []
        return called, os.path.exists(self.path("request"))

    def test_short_press_starts_a_session(self):
        calls, request = self.play((0, HOME, 1), (0.1, HOME, 0), extra=("--session", SESSION))
        self.assertEqual(calls, [START])
        self.assertFalse(request)

    def test_hold_asks_for_the_end_and_never_for_a_start(self):
        calls, request = self.play((0, HOME, 1), (HOLD + 0.4, HOME, 0), extra=("--session", SESSION))
        self.assertEqual(calls, [])
        self.assertTrue(request)

    def test_hold_until_the_pad_is_gone(self):
        calls, request = self.play((0, HOME, 1), (HOLD + 0.4, OTHER, 1), extra=("--session", SESSION))
        self.assertEqual(calls, [])
        self.assertTrue(request)

    def test_hold_switched_off(self):
        calls, request = self.play((0, HOME, 1), (HOLD + 0.4, HOME, 0), (0.1, HOME, 1), (0.1, HOME, 0),
                                   extra=("--session", SESSION, "--no-request"))
        self.assertEqual(calls, [START])
        self.assertFalse(request)

    def test_other_buttons_and_a_release_without_a_press(self):
        calls, request = self.play((0, OTHER, 1), (0.1, OTHER, 0), (0.1, HOME, 0), extra=("--session", SESSION))
        self.assertEqual(calls, [])
        self.assertFalse(request)

    def test_console_mode_starts_nothing(self):
        calls, request = self.play((0, HOME, 1), (0.1, HOME, 0))
        self.assertEqual(calls, [])
        self.assertFalse(request)
        calls, request = self.play((0, HOME, 1), (HOLD + 0.4, HOME, 0))
        self.assertEqual(calls, [])
        self.assertTrue(request)


if __name__ == "__main__":
    unittest.main(verbosity=2)
