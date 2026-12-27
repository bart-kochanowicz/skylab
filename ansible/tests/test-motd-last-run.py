#!/usr/bin/env python3
"""Local test of the login message about an unplanned end (AC-SKY-WATCHDOG). Run by scripts/validate.sh.

    python3 ansible/tests/test-motd-last-run.py

Runs the real script with a stand-in for `last`. The lines are the output of wtmpdb 0.73.0 on Debian 13.
"""

import os
import subprocess
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "roles", "base", "files", "motd-last-run")
RUNNING = "reboot   system boot  6.12.122+deb13-a 2026-01-05T16:11:19+0100  - still running             "
CRASH = "reboot   system boot  6.12.118+deb13-a 2026-01-02T20:47:53+0100  - crash                     "
CLEAN = "reboot   system boot  6.12.118+deb13-a 2026-01-01T23:28:07+0100  - 2026-01-02T16:17:27+0100   (16:49)"
END = "\nwtmpdb begins 2026-01-01T23:28:07+0100"


class LastRun(unittest.TestCase):
    def message(self, *lines, last=True, code=0):
        with tempfile.TemporaryDirectory() as stubs:
            os.symlink("/usr/bin/awk", os.path.join(stubs, "awk"))
            os.symlink("/bin/cat", os.path.join(stubs, "cat"))
            if last:
                with open(os.path.join(stubs, "output"), "w", encoding="utf-8") as handle:
                    handle.write("\n".join(lines) + "\n")
                path = os.path.join(stubs, "last")
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(f'#!/bin/sh\n[ "$*" = "-x --time-format iso reboot" ] || exit 9\ncat "{stubs}/output"\nexit {code}\n')
                os.chmod(path, 0o755)
            result = subprocess.run(["/bin/sh", SCRIPT], env={"PATH": stubs}, capture_output=True, text=True, check=False)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return result.stdout

    def test_unplanned_end(self):
        message = self.message(RUNNING, CRASH, CLEAN, END)
        self.assertIn("ended without a shutdown", message)
        self.assertIn("2026-01-05T16:11:19+0100", message)

    def test_planned_reboot(self):
        self.assertEqual(self.message(RUNNING, CLEAN, END), "")

    def test_older_unplanned_end(self):
        self.assertEqual(self.message(RUNNING, CLEAN, CRASH, END), "")

    def test_first_boot(self):
        self.assertEqual(self.message(RUNNING, END), "")

    def test_no_records(self):
        self.assertEqual(self.message("", code=1), "")

    def test_last_not_installed(self):
        self.assertEqual(self.message(last=False), "")


if __name__ == "__main__":
    unittest.main()
