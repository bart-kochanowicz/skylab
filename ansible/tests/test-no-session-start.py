#!/usr/bin/env python3
"""Static check of the roles kiosk and power: a playbook run never starts a gaming session. Run by
scripts/validate.sh.

    python3 ansible/tests/test-no-session-start.py

In always_on mode only the controller starts moonlightos-session.target. A task that starts the target, or the
console or kiosk without the condition "not always_on", would switch the TV and the PC on during a run.
"""

import glob
import os
import re
import unittest

ROLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "roles")
STATE = re.compile(r"^\s+state: (.*(?:started|restarted).*)$", re.M)
UNIT = re.compile(r"^\s+name: (.*)$", re.M)
COMMAND = re.compile(r"systemctl [a-z -]*\b(?:start|restart) .*(?:session|console|idle)")


def blocks():
    """(file name, text) of every task and handler, comments left out."""
    for role in ("kiosk", "power"):
        for path in sorted(glob.glob(os.path.join(ROLES, role, "tasks", "*.yml"))
                           + glob.glob(os.path.join(ROLES, role, "handlers", "*.yml"))):
            with open(path, encoding="utf-8") as source:
                text = re.sub(r"^\s*#.*\n", "", source.read(), flags=re.M)
            for block in re.split(r"^\s*- name: ", text, flags=re.M)[1:]:
                yield os.path.relpath(path, ROLES), block


class NoSessionStartTest(unittest.TestCase):
    def test_services_that_are_started(self):
        started = []
        for path, block in blocks():
            if "systemd_service:" not in block or not STATE.search(block):
                continue
            title, unit = block.splitlines()[0], UNIT.search(block).group(1)
            started.append(title)
            with self.subTest(file=path, task=title):
                self.assertNotIn("session", unit)
                if "kiosk_service_name" in unit or "kiosk_console_service" in unit:
                    self.assertIn("not (kiosk_always_on | bool)", block)
        self.assertIn("Start the kiosk service", started)
        self.assertIn("Restart kiosk", started)

    def test_commands(self):
        restarts = 0
        for path, block in blocks():
            with self.subTest(file=path, task=block.splitlines()[0]):
                self.assertIsNone(COMMAND.search(block.replace("try-restart", "")), block)
            restarts += "try-restart {{ kiosk_console_service }}" in block
        self.assertEqual(restarts, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
