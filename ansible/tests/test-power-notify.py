#!/usr/bin/env python3
"""Local test of ansible/roles/power/files/power-notify. Run by scripts/validate.sh.

    python3 ansible/tests/test-power-notify.py

The helper runs as a subprocess against an HTTP server and a UDP listener on 127.0.0.1, with a
fake /proc/net/route and /sys/class/net so that its link wait passes (or not) on any workstation.
"""

import http.server
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HELPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "roles", "power", "files",
                      "power-notify")
SECRET = "test-secret-webhook-id"
ROUTE_HEADER = "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\tMTU\tWindow\tIRTT\n"
ROUTE_DEFAULT = "eth0\t00000000\t0102000A\t0003\t0\t0\t0\t00000000\t0\t0\t0\n"


class Receiver(http.server.ThreadingHTTPServer):
    """Records each request; answers with the next status from `statuses` (then the last one)."""

    def __init__(self, statuses):
        super().__init__(("127.0.0.1", 0), ReceiverHandler)
        self.statuses = list(statuses)
        self.requests = []


class ReceiverHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802 (http.server naming)
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.server.requests.append({
            "path": self.path,
            "content_type": self.headers.get("Content-Type"),
            "body": body,
            "time": time.monotonic(),
        })
        status = self.server.statuses.pop(0) if len(self.server.statuses) > 1 else self.server.statuses[0]
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


class PowerNotifyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.route_file = os.path.join(self.tmp.name, "route")
        self.net_dir = os.path.join(self.tmp.name, "net")
        os.makedirs(os.path.join(self.net_dir, "eth0"))
        self.set_link(route=True, carrier=True)
        self.url_file = os.path.join(self.tmp.name, "url")

    # --- fixtures ---------------------------------------------------------------------------
    def set_link(self, route, carrier):
        with open(self.route_file, "w", encoding="ascii") as routes:
            routes.write(ROUTE_HEADER + (ROUTE_DEFAULT if route else ""))
        with open(os.path.join(self.net_dir, "eth0", "carrier"), "w", encoding="ascii") as out:
            out.write("1\n" if carrier else "0\n")

    def start_receiver(self, statuses):
        server = Receiver(statuses)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.write_url(f"http://127.0.0.1:{server.server_address[1]}/api/webhook/{SECRET}")
        return server

    def write_url(self, url):
        with open(self.url_file, "w", encoding="utf-8") as out:
            out.write(url + "\n")

    def udp_listener(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("127.0.0.1", 0))
        sock.settimeout(5)
        self.addCleanup(sock.close)
        return sock

    def run_helper(self, *args, url=True, timeout=30):
        argv = [sys.executable, HELPER, "--route-file", self.route_file, "--net-dir", self.net_dir]
        if url:
            argv += ["--url-file", self.url_file]
        env = {k: v for k, v in os.environ.items() if k != "CREDENTIALS_DIRECTORY"}
        started = time.monotonic()
        result = subprocess.run(argv + list(args), capture_output=True, text=True, timeout=timeout,
                                env=env, check=False)
        result.elapsed = time.monotonic() - started
        return result

    # --- webhook ----------------------------------------------------------------------------
    def check_request(self, request, event):
        self.assertEqual(request["path"], f"/api/webhook/{SECRET}")
        self.assertEqual(request["content_type"], "application/json")
        self.assertEqual(json.loads(request["body"]), {"event": event})

    def test_wake_request(self):
        server = self.start_receiver([200])
        result = self.run_helper("wake")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(server.requests), 1)
        self.check_request(server.requests[0], "wake")
        self.assertIn("wake: event accepted by 127.0.0.1:", result.stderr)

    def test_sleep_request(self):
        server = self.start_receiver([204])
        result = self.run_helper("sleep")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(server.requests), 1)
        self.check_request(server.requests[0], "sleep")

    def test_wake_retries_once_after_500_then_stops(self):
        server = self.start_receiver([500, 200])
        result = self.run_helper("wake", "--retry-sec", "20")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(server.requests), 2)
        gap = server.requests[1]["time"] - server.requests[0]["time"]
        self.assertGreaterEqual(gap, 1.5)
        self.assertIn("HTTP 500", result.stderr)
        self.assertIn("attempt 2", result.stderr)

    def test_wake_gives_up_after_the_window(self):
        server = self.start_receiver([500])
        result = self.run_helper("wake", "--retry-sec", "5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(result.elapsed, 8)
        self.assertGreaterEqual(len(server.requests), 2)
        self.assertIn("giving up", result.stderr)

    def test_sleep_single_attempt_after_error(self):
        server = self.start_receiver([500])
        result = self.run_helper("sleep")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(server.requests), 1)
        self.assertIn("sleep: event to 127.0.0.1:", result.stderr)

    def test_redirect_is_not_accepted(self):
        server = self.start_receiver([302])
        result = self.run_helper("sleep")
        self.assertEqual(len(server.requests), 1)
        self.assertIn("failed: HTTP 302", result.stderr)

    def test_sleep_returns_within_3_s_when_the_server_never_answers(self):
        silent = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        silent.bind(("127.0.0.1", 0))
        silent.listen(5)  # the kernel completes the handshake; nothing ever reads or answers
        self.addCleanup(silent.close)
        self.write_url(f"http://127.0.0.1:{silent.getsockname()[1]}/api/webhook/{SECRET}")
        result = self.run_helper("sleep")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(result.elapsed, 3)
        self.assertIn("failed", result.stderr)

    def test_unreachable_receiver(self):
        unused = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        unused.bind(("127.0.0.1", 0))
        port = unused.getsockname()[1]
        unused.close()  # nothing listens: connection refused
        self.write_url(f"http://127.0.0.1:{port}/api/webhook/{SECRET}")
        result = self.run_helper("sleep", "wake", "--retry-sec", "3")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("sleep: event to 127.0.0.1", result.stderr)
        self.assertIn("wake: giving up", result.stderr)

    def test_logs_never_show_the_path(self):
        self.start_receiver([500])
        result = self.run_helper("sleep", "wake", "--retry-sec", "3")
        self.assertNotIn(SECRET, result.stderr + result.stdout)
        self.assertNotIn("/api/webhook", result.stderr + result.stdout)

    def test_nothing_configured(self):
        result = self.run_helper("wake", "sleep", "tv", url=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("wake: no power event URL configured", result.stderr)
        self.assertIn("tv: no TV MAC configured", result.stderr)
        self.assertLess(result.elapsed, 3)

    def test_wake_waits_for_the_link(self):
        server = self.start_receiver([200])
        self.set_link(route=True, carrier=False)
        threading.Timer(1.5, self.set_link, kwargs={"route": True, "carrier": True}).start()
        started = time.monotonic()
        result = self.run_helper("wake")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(server.requests), 1)
        self.assertGreaterEqual(server.requests[0]["time"] - started, 1.4)

    def test_wake_without_link_gives_up(self):
        server = self.start_receiver([200])
        self.set_link(route=False, carrier=True)
        result = self.run_helper("wake", "--retry-sec", "2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(server.requests, [])
        self.assertIn("no network link", result.stderr)

    # --- --on-stop: the helper stays and sends the sleep event on SIGTERM -----------------------
    def stop(self, on_stop, *events, state="running", jobs="", maintenance=False, until=None, url=True, after=0.7):
        """Start the helper, wait for `until` (or `after` seconds), stop it as systemd would; returns the result."""
        stub = os.path.join(self.tmp.name, "systemctl")
        with open(stub, "w", encoding="ascii") as out:
            out.write(f"#!/bin/sh\n[ \"$1\" = is-system-running ] && echo '{state}'\n"
                      f"[ \"$1\" = list-jobs ] && echo '{jobs}'\nexit 1\n")
        os.chmod(stub, 0o755)
        flag = os.path.join(self.tmp.name, "maintenance")
        if maintenance:
            open(flag, "w", encoding="ascii").close()
        argv = [sys.executable, HELPER, "--route-file", self.route_file, "--net-dir", self.net_dir,
                "--systemctl", stub, "--maintenance-file", flag, "--on-stop", on_stop]
        env = {k: v for k, v in os.environ.items() if k != "CREDENTIALS_DIRECTORY"}
        if url:  # as from LoadCredential=
            env["CREDENTIALS_DIRECTORY"] = self.tmp.name
        proc = subprocess.Popen(argv + list(events), stderr=subprocess.PIPE, text=True, env=env)
        deadline = time.monotonic() + 10
        while until and not until() and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(after)
        self.assertIsNone(proc.poll(), "the helper did not stay")
        started = time.monotonic()
        proc.terminate()
        _, stderr = proc.communicate(timeout=30)
        self.assertEqual(proc.returncode, 0, stderr)
        return subprocess.CompletedProcess(argv, 0, "", stderr), time.monotonic() - started

    def received(self, server):
        return [json.loads(request["body"])["event"] for request in server.requests]

    def test_session_sends_wake_then_sleep(self):
        server = self.start_receiver([200])
        self.stop("session", "wake", until=lambda: server.requests)
        self.assertEqual(self.received(server), ["wake", "sleep"])
        self.check_request(server.requests[1], "sleep")

    def test_session_end_stops_the_wake_retries(self):
        server = self.start_receiver([500, 200])
        self.stop("session", "wake", until=lambda: server.requests)
        self.assertEqual(self.received(server), ["wake", "sleep"])

    def test_session_end_while_waiting_for_the_link(self):
        server = self.start_receiver([200])
        self.set_link(route=False, carrier=False)
        self.stop("session", "wake")
        self.assertEqual(self.received(server), ["sleep"])

    def test_session_end_without_start_events(self):
        server = self.start_receiver([200])
        self.stop("session")
        self.assertEqual(self.received(server), ["sleep"])

    def test_session_end_is_retried(self):
        server = self.start_receiver([500, 500, 200])
        result, _ = self.stop("session", state="degraded")
        self.assertEqual(self.received(server), ["sleep"] * 3)
        self.assertIn("attempt 3", result.stderr)

    def test_session_end_gives_up_after_10_s(self):
        server = self.start_receiver([500])
        result, elapsed = self.stop("session")
        self.assertGreaterEqual(len(server.requests), 5)
        self.assertGreater(elapsed, 7)
        self.assertLess(elapsed, 11)
        self.assertIn("giving up", result.stderr)

    def test_session_end_gets_one_attempt_during_a_shutdown(self):
        server = self.start_receiver([500])
        _, elapsed = self.stop("session", state="stopping")
        self.assertEqual(len(server.requests), 1)
        self.assertLess(elapsed, 3)

    def test_session_end_gets_one_attempt_when_systemd_does_not_answer(self):
        server = self.start_receiver([500])
        self.stop("session", state="unknown")
        self.assertEqual(len(server.requests), 1)

    def test_session_end_by_maintenance_mode_sends_nothing(self):
        server = self.start_receiver([200])
        result, _ = self.stop("session", maintenance=True)
        self.assertEqual(server.requests, [])
        self.assertIn("maintenance mode is on", result.stderr)

    def test_session_end_without_a_url(self):
        result, _ = self.stop("session", url=False)
        self.assertIn("sleep: no power event URL configured", result.stderr)

    def test_power_off_sends_sleep_once(self):
        server = self.start_receiver([500])
        self.stop("power-off", state="stopping", jobs="1203 poweroff.target start waiting")
        self.assertEqual(self.received(server), ["sleep"])

    def test_reboot_sends_nothing(self):
        server = self.start_receiver([200])
        result, _ = self.stop("power-off", state="stopping", jobs="1203 reboot.target start waiting")
        self.assertEqual(server.requests, [])
        self.assertIn("a reboot is queued", result.stderr)

    def test_restart_of_the_boot_unit_sends_nothing(self):
        server = self.start_receiver([200])
        result, _ = self.stop("power-off")
        self.assertEqual(server.requests, [])
        self.assertIn("not shutting down", result.stderr)

    def test_without_events_and_on_stop_it_refuses(self):
        self.assertEqual(self.run_helper().returncode, 2)
        self.assertEqual(self.run_helper("nap").returncode, 2)

    # --- magic packet -----------------------------------------------------------------------
    def check_tv(self, mac):
        listener = self.udp_listener()
        result = self.run_helper("tv", "--tv-mac", mac, "--wol-address", "127.0.0.1",
                                 "--wol-port", str(listener.getsockname()[1]), url=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        packets = [listener.recv(1024) for _ in range(3)]
        expected = b"\xff" * 6 + bytes.fromhex("02ab0300cd04") * 16
        for packet in packets:
            self.assertEqual(len(packet), 102)
            self.assertEqual(packet, expected)
        self.assertGreaterEqual(result.elapsed, 1.8)  # three packets, 1 s apart

    def test_tv_packet_colon(self):
        self.check_tv("02:AB:03:00:cd:04")

    def test_tv_packet_dash(self):
        self.check_tv("02-ab-03-00-CD-04")

    def test_bad_mac_is_refused(self):
        result = self.run_helper("tv", "--tv-mac", "02:ab:03:00:cd", url=False)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
