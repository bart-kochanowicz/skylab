#!/usr/bin/env python3
"""Local test of the metrics that Skylab adds to the exporter's (AC-SKY-MON-PRIVATE). Run by scripts/validate.sh.

    python3 ansible/tests/test-metrics.py
"""

import importlib.machinery
import importlib.util
import os
import re
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "roles", "metrics", "files", "skylab-metrics")
loader = importlib.machinery.SourceFileLoader("skylab_metrics", SCRIPT)
metrics = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(metrics)

AGENT = "user.slice/user-1100.slice"
T3CODE = f"{AGENT}/user@1100.service/app.slice/app-t3code.slice/t3code.service"
FILES = {
    "cpu.stat": "usage_usec 1500000\nuser_usec 1000000\n",
    "memory.current": "3000\n",
    "memory.stat": "anon 1000\ninactive_file 2000\n",
    "memory.events": "low 0\nmax 4\noom 2\noom_kill 1\n",
    "cpu.pressure": "some avg10=0.00 avg60=0.00 avg300=0.00 total=2500000\nfull avg10=0.00 avg60=0.00 avg300=0.00 total=9\n",
}


class Metrics(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = directory.name

    def write(self, path, text):
        path = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def text(self, services=()):
        return metrics.render(metrics.collect(services, root=self.root, last_backup=f"{self.root}/last-success"))

    def test_a_slice(self):
        for name, text in FILES.items():
            self.write(f"{AGENT}/{name}", text)
        lines = self.text().splitlines()
        self.assertIn('skylab_slice_cpu_seconds_total{slice="user-1100.slice"} 1.5', lines)
        self.assertIn('skylab_slice_memory_working_set_bytes{slice="user-1100.slice"} 1000', lines)
        self.assertIn('skylab_slice_oom_kills_total{slice="user-1100.slice"} 1', lines)
        self.assertIn('skylab_slice_waiting_seconds_total{slice="user-1100.slice",resource="cpu"} 2.5', lines)

    def test_a_slice_that_goes_away_while_it_is_read(self):
        os.makedirs(f"{self.root}/{AGENT}")
        self.assertEqual(self.text().strip(), "")

    def test_a_service_of_a_user(self):
        name = 'skylab_user_service_active{service="t3code.service"}'
        self.assertIn(f"{name} 0", self.text(["t3code.service"]))
        self.write(f"{T3CODE}/cgroup.events", "populated 0\nfrozen 0\n")
        self.assertIn(f"{name} 0", self.text(["t3code.service"]))
        self.write(f"{T3CODE}/cgroup.events", "populated 1\nfrozen 0\n")
        self.assertIn(f"{name} 1", self.text(["t3code.service"]))

    def test_the_backup(self):
        self.assertNotIn("backup", self.text())
        self.write("last-success", "")
        os.utime(f"{self.root}/last-success", (1000, 1000))
        self.assertIn("skylab_backup_last_success_timestamp_seconds 1000", self.text())

    def test_no_other_name_is_told(self):
        self.write(f"{AGENT}/user@1100.service/app.slice/secret-project.service/cgroup.events", "populated 1\n")
        self.write("system.slice/secret.service/memory.current", "1\n")
        self.write("system.slice/memory.current", "1\n")
        text = self.text(["t3code.service"])
        self.assertNotIn("secret", text)
        labels = set(re.findall(r'(\w+)="', text))
        self.assertEqual(labels, {"slice", "service"})

    def test_the_file_is_replaced_in_one_step(self):
        metrics.write(self.root, "a 1\n")
        metrics.write(self.root, "a 2\n")
        self.assertEqual(os.listdir(self.root), ["skylab.prom"])


if __name__ == "__main__":
    unittest.main()
