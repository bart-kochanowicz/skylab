#!/usr/bin/env python3
"""Runs in the container of run.sh: installs the role, asks for metrics from allowed and other addresses, removes it."""

import json
import os
import re
import subprocess
import sys
import time

ANSIBLE = "/test/ansible"
MACHINE = "198.51.100.1"
ALLOWED = "198.51.100.2"
OTHER = "198.51.100.3"
MARKER = "private-marker"
checks = 0


def run(*command, check=True, **kwargs):
    result = subprocess.run(command, capture_output=True, text=True, check=False, **kwargs)
    if check and result.returncode != 0:
        sys.exit(f"{' '.join(command)}: status {result.returncode}\n{result.stdout}{result.stderr}")
    return result


def ok(condition, text, detail=""):
    global checks
    if not condition:
        sys.exit(f"{detail}\nFAILED: {text}")
    checks += 1
    print(f"ok   {text}", flush=True)


def write(path, text):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def playbook(settings, *options):
    write("/test/inventory.json", json.dumps({"agent_hosts": {"hosts": {"box": {
        "ansible_connection": "local", "ansible_python_interpreter": "/usr/bin/python3", **settings}}},
        "moonlight_clients": {"hosts": {"box": {}}}}))
    # The inventory's own group_vars, as in a real run.
    if not os.path.islink("/test/group_vars"):
        os.symlink(f"{ANSIBLE}/inventory/group_vars", "/test/group_vars")
    write("/test/metrics.yml", "- hosts: box\n  roles: [metrics]\n")
    return run("ansible-playbook", "-i", "/test/inventory.json", "/test/metrics.yml", "--diff", *options, cwd=ANSIBLE,
               env={**os.environ, "ANSIBLE_ROLES_PATH": f"{ANSIBLE}/roles", "ANSIBLE_NOCOLOR": "1"}).stdout


def changed(output):
    return int(re.search(r"changed=(\d+)", output)[1])


def ask(source):
    """The answer to another machine with this address, or None."""
    result = run("ip", "netns", "exec", "lan", "curl", "-s", "-m", "3", "--interface", source, f"http://{MACHINE}:9100/metrics", check=False)
    return result.stdout if result.returncode == 0 else None


def main():
    run("ip", "netns", "add", "lan")
    run("ip", "link", "add", "eth9", "type", "veth", "peer", "name", "peer", "netns", "lan")
    run("ip", "addr", "add", f"{MACHINE}/24", "dev", "eth9")
    run("ip", "link", "set", "eth9", "up")
    for address in (ALLOWED, OTHER):
        run("ip", "-n", "lan", "addr", "add", f"{address}/24", "dev", "peer")
    run("ip", "-n", "lan", "link", "set", "peer", "up")

    run("useradd", "--create-home", "--uid", "1100", "agent")
    run("loginctl", "enable-linger", "agent")
    time.sleep(2)
    user = ("runuser", "-u", "agent", "--", "env", "XDG_RUNTIME_DIR=/run/user/1100")
    run(*user, "systemd-run", "--user", "--unit=t3code", "sleep", "3600")
    run(*user, "systemd-run", "--user", f"--unit={MARKER}", "sleep", "3600")
    run("systemd-run", f"--unit=system-{MARKER}", "sleep", "3600")
    run("systemd-run", "--unit=skylab-agent-egress", "sleep", "3600")

    ok(changed(playbook({})) == 0, "without an address nothing changes")
    settings = {"metrics_scrapers": [ALLOWED]}
    playbook(settings, "--check")
    ok(not os.path.exists("/usr/bin/prometheus-node-exporter"), "a dry run installs nothing")
    playbook(settings)
    ok(changed(playbook(settings)) == 0, "the second run changes nothing")
    ok(run("systemd-analyze", "verify", "/etc/systemd/system/skylab-metrics.service", "prometheus-node-exporter.service").stderr == "",
       "systemd accepts the units")
    time.sleep(2)

    text = ask(ALLOWED)
    ok(text is not None, "the allowed address gets an answer", run("systemctl", "status", "prometheus-node-exporter", check=False).stdout)
    ok(ask(OTHER) is None, "another address gets none")
    for wanted in ("node_memory_MemAvailable_bytes", 'node_filesystem_avail_bytes{',
                   'node_systemd_unit_state{name="skylab-agent-egress.service",state="active"', 'node_systemd_units{state="failed"}',
                   "node_boot_time_seconds", 'skylab_slice_cpu_seconds_total{slice="user-1100.slice"}',
                   'skylab_user_service_active{service="t3code.service"} 1', 'node_textfile_mtime_seconds{file="/run/skylab-metrics/skylab.prom"}'):
        ok(wanted in text, f"the answer has {wanted}", text)
    ok(re.search(r"^node_textfile_scrape_error 0$", text, flags=re.MULTILINE), "the added metrics are read without an error")
    failed = re.findall(r'node_scrape_collector_success\{collector="(\w+)"\} 0', text)
    # What the kernel under the container may not have: sensors, frequencies, /proc/pressure.
    ok(set(failed) <= {"hwmon", "cpufreq", "pressure"}, "every collector works under the restrictions", str(failed))
    ok(MARKER not in text, "no name of another unit or process is in the answer")
    lint = run("promtool", "check", "metrics", input=text, check=False)
    ok("skylab_" not in lint.stdout + lint.stderr, "promtool accepts the added metrics", lint.stdout + lint.stderr)

    run(*user, "systemctl", "--user", "stop", "t3code")
    run("systemctl", "restart", "skylab-metrics")
    time.sleep(2)
    ok('skylab_user_service_active{service="t3code.service"} 0' in ask(ALLOWED), "a stopped service of a user shows")

    playbook({"metrics_scrapers": [OTHER]})
    time.sleep(2)
    ok(ask(ALLOWED) is None and ask(OTHER) is not None, "a changed address is used at once")

    playbook({})
    left = [path for path in ("/usr/bin/prometheus-node-exporter", "/etc/systemd/system/skylab-metrics.service",
                              "/etc/systemd/system/prometheus-node-exporter.service.d", "/usr/local/lib/skylab/skylab-metrics")
            if os.path.exists(path)]
    ok(not left, "turning it off removes it", str(left))
    ok(ask(OTHER) is None, "nothing answers any more")
    ok(changed(playbook({})) == 0, "a second run without an address changes nothing")
    print(f"All metrics checks passed ({checks}).")


if __name__ == "__main__":
    main()
