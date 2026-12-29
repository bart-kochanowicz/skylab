#!/usr/bin/env python3
"""Local test of the copies of databases in use (AC-SKY-RESTORE). Run by scripts/validate.sh.

    python3 ansible/tests/test-backup-databases.py
"""

import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "roles", "backup", "files", "backup-databases")


class Databases(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = os.path.join(directory.name, "home [1]")  # brackets are special in a pattern
        self.target = os.path.join(directory.name, "copies")
        os.makedirs(os.path.join(self.home, "app"))
        os.mkdir(self.target)

    def path(self, name):
        return os.path.join(self.home, "app", name)

    def database(self, name, rows=10):
        """Like T3 Code's: everything is still in the write-ahead log, and the program keeps it open."""
        live = sqlite3.connect(self.path(name), isolation_level=None, check_same_thread=False)
        self.addCleanup(live.close)
        live.execute("PRAGMA journal_mode=WAL")
        live.execute("PRAGMA wal_autocheckpoint=0")
        live.execute("CREATE TABLE threads (title TEXT)")
        live.executemany("INSERT INTO threads VALUES (?)", [(f"thread {number}",) for number in range(rows)])
        return live

    def run_copy(self, *patterns):
        command = [sys.executable, SCRIPT, self.target, self.home, *(patterns or ["app/*.sqlite"])]
        result = subprocess.run(command, capture_output=True, text=True, check=False, timeout=60)
        self.assertEqual(os.path.exists(os.path.join(self.target, "complete")), result.returncode == 0, result.stderr)
        return result

    def titles(self, name):
        copied = sqlite3.connect(os.path.join(self.target, "app", name))
        try:
            self.assertEqual(copied.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            return [title for (title,) in copied.execute("SELECT title FROM threads ORDER BY rowid")]
        finally:
            copied.close()

    def test_database_in_use(self):
        self.database("state.sqlite")
        self.assertLess(os.path.getsize(self.path("state.sqlite")), os.path.getsize(self.path("state.sqlite-wal")))
        self.assertEqual(self.run_copy().returncode, 0)
        self.assertEqual(self.titles("state.sqlite"), [f"thread {number}" for number in range(10)])

    def test_rows_keep_their_numbers(self):
        live = self.database("state.sqlite")
        live.execute("DELETE FROM threads WHERE rowid < 5")
        self.run_copy()
        copied = sqlite3.connect(os.path.join(self.target, "app", "state.sqlite"))
        self.addCleanup(copied.close)
        self.assertEqual(copied.execute("SELECT min(rowid) FROM threads").fetchone(), (5,))

    def test_writer_does_not_stop(self):
        live = self.database("state.sqlite", rows=20000)
        stop = threading.Event()

        def write():
            while not stop.is_set():
                live.execute("INSERT INTO threads VALUES ('later')")

        writer = threading.Thread(target=write)
        writer.start()
        try:
            self.assertEqual(self.run_copy().returncode, 0)
        finally:
            stop.set()
            writer.join()
        self.assertEqual(self.titles("state.sqlite")[:20000], [f"thread {number}" for number in range(20000)])

    def test_closed_database(self):
        self.database("state.sqlite").close()
        self.assertEqual(self.run_copy().returncode, 0)
        self.assertEqual(len(self.titles("state.sqlite")), 10)

    def test_damaged_database_fails_but_the_others_are_copied(self):
        with open(self.path("a.sqlite"), "wb") as handle:
            handle.write(b"not a database" * 1000)
        self.database("b.sqlite")
        result = self.run_copy()
        self.assertEqual(result.returncode, 1)
        self.assertIn("app/a.sqlite: not copied", result.stderr)
        self.assertEqual(len(self.titles("b.sqlite")), 10)
        self.assertFalse(os.path.exists(os.path.join(self.target, "app", "a.sqlite")))

    def test_empty_file_and_link_are_left_out(self):
        self.database("state.sqlite")
        with open(self.path("lock.sqlite"), "w", encoding="utf-8"):
            pass
        os.symlink(self.path("state.sqlite"), self.path("link.sqlite"))
        self.assertEqual(self.run_copy().returncode, 0)
        self.assertEqual(os.listdir(os.path.join(self.target, "app")), ["state.sqlite"])

    def test_no_database(self):
        self.assertEqual(self.run_copy().returncode, 0)
        self.assertEqual(os.listdir(self.target), ["complete"])

    def test_copies_of_an_earlier_run_are_removed(self):
        self.database("old.sqlite")
        self.run_copy()
        for suffix in ("", "-wal", "-shm"):
            os.unlink(self.path("old.sqlite" + suffix))
        self.database("new.sqlite")
        self.assertEqual(self.run_copy().returncode, 0)
        self.assertEqual(os.listdir(os.path.join(self.target, "app")), ["new.sqlite"])


if __name__ == "__main__":
    unittest.main()
