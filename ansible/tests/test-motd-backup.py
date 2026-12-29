#!/usr/bin/env python3
"""Local test of the login message about old backups (AC-SKY-BACKUP). Run by scripts/validate.sh.

    python3 ansible/tests/test-motd-backup.py
"""

import os
import subprocess
import tempfile
import time
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "roles", "backup", "files", "motd-backup")


class LastBackup(unittest.TestCase):
    def message(self, days):
        """What a login shows with the last success this many days ago (None: never), for a limit of 3 days."""
        with tempfile.TemporaryDirectory() as directory:
            success = os.path.join(directory, "last-success")
            if days is not None:
                with open(success, "w", encoding="utf-8"):
                    pass
                then = time.time() - days * 86400
                os.utime(success, (then, then))
            limit = os.path.join(directory, "warn-days")
            with open(limit, "w", encoding="utf-8") as handle:
                handle.write("3\n")
            result = subprocess.run(["/bin/sh", SCRIPT, success, limit], capture_output=True, text=True, check=False)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return result.stdout

    def test_backup_removed(self):
        result = subprocess.run(["/bin/sh", SCRIPT, "/nonexistent/a", "/nonexistent/b"], capture_output=True, text=True, check=False)
        self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_never(self):
        self.assertIn("no successful backup yet", self.message(None))

    def test_recent(self):
        self.assertEqual(self.message(0), "")
        self.assertEqual(self.message(2.9), "")

    def test_old(self):
        day = time.strftime("%Y-%m-%d", time.localtime(time.time() - 3.1 * 86400))
        self.assertIn(f"the last successful backup was on {day}", self.message(3.1))


if __name__ == "__main__":
    unittest.main()
