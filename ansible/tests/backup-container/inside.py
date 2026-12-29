#!/usr/bin/env python3
"""Runs in the container of run.sh: installs the role, makes backups against a real REST server, restores one."""

import glob
import json
import os
import pwd
import re
import shutil
import sqlite3
import subprocess
import sys
import time

ANSIBLE = "/test/ansible"
HOME = "/home/agent"
GAMING = "/home/moonlight/.config/Moonlight Game Streaming Project"
MARKER = "sign-in-must-not-be-saved"
HTTP_PASSWORD = "http-password-must-not-be-shown"
PASSWORD = "password-must-not-be-shown"
SETTINGS = {
    "backup_repository": "rest:https://localhost:8000/skylab/",
    "backup_http_user": "skylab",
    "backup_http_password": HTTP_PASSWORD,
    "backup_password": PASSWORD,
}
# What each program keeps its sign-in in.
SIGN_INS = [".claude.json", ".claude/.credentials.json", ".codex/auth.json", ".config/gh/hosts.yml", ".ssh/id_ed25519",
            ".t3/userdata/secrets/server-signing-key.bin", ".local/share/opencode/auth.json"]
checks = 0


def run(*command, check=True, **kwargs):
    result = subprocess.run(command, capture_output=True, text=True, check=False, **kwargs)
    if check and result.returncode != 0:
        sys.exit(f"{' '.join(command)}: status {result.returncode}\n{result.stdout}{result.stderr}")
    return result


def ok(condition, text, detail=""):
    global checks
    if not condition:
        sys.exit(f"FAILED: {text}\n{detail}")
    checks += 1
    print(f"ok   {text}", flush=True)


def write(path, text, owner=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    if owner:
        run("chown", owner, path)


def as_agent(command, check=True):
    return run("runuser", "-u", "agent", "--", "/bin/sh", "-c", command, check=check, cwd=HOME)


def playbook(settings, *options, check=True):
    write("/test/inventory.json", json.dumps({"agent_hosts": {"hosts": {"box": {
        "ansible_connection": "local", "ansible_python_interpreter": "/usr/bin/python3", **settings}}},
        "moonlight_clients": {"hosts": {"box": {}}}}))
    # The inventory's own group_vars, as in a real run.
    if not os.path.islink("/test/group_vars"):
        os.symlink(f"{ANSIBLE}/inventory/group_vars", "/test/group_vars")
    write("/test/backup.yml", "- hosts: box\n  roles: [backup]\n")
    result = run("ansible-playbook", "-i", "/test/inventory.json", "/test/backup.yml", "--diff", *options, check=check, cwd=ANSIBLE,
                 env={**os.environ, "ANSIBLE_ROLES_PATH": f"{ANSIBLE}/roles", "ANSIBLE_NOCOLOR": "1"})
    ok(PASSWORD not in result.stdout + result.stderr and HTTP_PASSWORD not in result.stdout + result.stderr,
       "the playbook shows no password")
    return result


def changed(result):
    return int(re.search(r"changed=(\d+)", result.stdout)[1])


def journal(unit, since):
    run("journalctl", "--sync")
    return run("journalctl", "-u", unit, "--since", f"@{since}", "-o", "cat", "--no-pager").stdout


def backup():
    """Runs the job once. Returns (succeeded, its log)."""
    run("systemctl", "stop", "skylab-backup.service")  # also ends a wait for the next try
    run("systemctl", "reset-failed", "skylab-backup.service", check=False)
    since = time.time()
    result = run("systemctl", "start", "skylab-backup.service", check=False)
    return result.returncode == 0, journal("skylab-backup.service", since) + journal("skylab-backup-databases.service", since)


def snapshots():
    return json.loads(run("skylab-restic", "snapshots", "--json").stdout)


def server(options="--append-only"):
    write("/etc/systemd/system/test-server.service", f"""[Service]
ExecStart=/usr/bin/restic-rest-server --listen localhost:8000 --path /srv/restic --private-repos \
  --htpasswd-file /srv/htpasswd --tls --tls-cert /srv/server.crt --tls-key /srv/server.key {options}
""")
    run("systemctl", "daemon-reload")
    run("systemctl", "restart", "test-server.service")
    time.sleep(1)


def prepare():
    for user, uid in (("agent", "1100"), ("moonlight", "1001")):
        run("useradd", "--create-home", "--uid", uid, "--shell", "/bin/bash", user)
        os.chmod(f"/home/{user}", 0o700)
    os.makedirs("/srv/restic")
    run("openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "2",
        "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost", "-keyout", "/srv/server.key",
        "-out", "/srv/server.crt")
    run("htpasswd", "-B", "-b", "-c", "/srv/htpasswd", "skylab", HTTP_PASSWORD)
    with open("/srv/server.crt", encoding="utf-8") as handle:
        SETTINGS["backup_ca_certificate"] = handle.read()

    as_agent(r"""set -e
export GIT_AUTHOR_NAME=a GIT_AUTHOR_EMAIL=a@example.org GIT_COMMITTER_NAME=a GIT_COMMITTER_EMAIL=a@example.org
git init -q -b main src/demo && cd src/demo && git commit -q --allow-empty -m first
git worktree add -q -b unpushed ~/.t3/worktrees/demo/task && cd ~/.t3/worktrees/demo/task
echo committed > committed.txt && git add . && git commit -q -m "not pushed"
echo uncommitted > uncommitted.txt && printf '#!/bin/sh\n' > run.sh && chmod 750 run.sh
mkdir -p node_modules/x .venv && echo big > node_modules/x/index.js && echo big > .venv/python
mkdir cache && printf 'Signature: 8a477f597d28d172789f06886806bc55\n' > cache/CACHEDIR.TAG && echo big > cache/data
echo fixture > fixture.sqlite
ln -s /etc/shadow link
mkdir -p ~/.claude/projects ~/.t3/userdata/logs ~/.codex/sessions
echo session > ~/.claude/projects/session.jsonl && echo noise > ~/.t3/userdata/logs/server.log
echo '{}' > ~/.t3/userdata/settings.json""")
    for name in SIGN_INS:
        write(f"{HOME}/{name}", MARKER)
        run("chown", "-R", "agent:", f"{HOME}/{name.split('/')[0]}")
    write(f"{GAMING}/Moonlight.conf", "[General]\ncertificate=pairing\n")
    run("chown", "-R", "moonlight:", "/home/moonlight")


def open_database():
    """T3 Code at work: the data is only in the write-ahead log."""
    live = sqlite3.connect(f"{HOME}/.t3/userdata/statev2.sqlite", isolation_level=None)
    live.execute("PRAGMA journal_mode=WAL")
    live.execute("PRAGMA wal_autocheckpoint=0")
    live.execute("CREATE TABLE IF NOT EXISTS threads (title TEXT)")
    live.execute("INSERT INTO threads VALUES ('a thread')")
    for path in glob.glob(f"{HOME}/.t3/userdata/statev2.sqlite*"):
        run("chown", "agent:", path)
    return live


def main():
    prepare()

    # Off, and never on.
    result = playbook({})
    ok(changed(result) == 0, "without a repository nothing changes", result.stdout)
    ok(not os.path.exists("/usr/local/sbin/skylab-restic"), "without a repository nothing is installed")
    result = playbook({**SETTINGS, "backup_password": ""}, check=False)
    ok(result.returncode != 0 and "backup_password" in result.stdout + result.stderr, "a missing password is refused by name", result.stdout)

    # Installation.
    result = playbook(SETTINGS, "--check")
    ok(not os.path.exists("/etc/skylab/backup"), "a dry run installs nothing")
    playbook(SETTINGS)
    result = playbook(SETTINGS)
    ok(changed(result) == 0, "the second run changes nothing", result.stdout)
    ok(run("systemctl", "is-active", "skylab-backup.timer", check=False).stdout == "active\n", "the timer runs")
    ok("last-success" not in os.listdir("/var/lib/skylab-backup") if os.path.isdir("/var/lib/skylab-backup") else True,
       "the installation starts no backup")
    ok("no successful backup yet" in run("/etc/update-motd.d/96-skylab-backup").stdout, "the login says that there is no backup")
    verify = run("systemd-analyze", "verify", "/etc/systemd/system/skylab-backup.service", "/etc/systemd/system/skylab-backup.timer", check=False)
    ok(verify.returncode == 0 and "skylab-backup" not in verify.stderr, "systemd accepts the units", verify.stderr)

    # Before the repository exists.
    server()
    live = open_database()
    good, log = backup()
    ok(not good and "sudo skylab-restic init" in log, "without a repository the job fails and names the command", log)
    ok(os.listdir("/srv/restic") == [], "the job creates no repository")
    state = run("systemctl", "show", "-P", "ActiveState", "skylab-backup.service").stdout
    ok(state == "failed\n", "a missing repository is not tried again", state)
    run("skylab-restic", "init")

    # A normal day, on a server that only takes new data.
    good, log = backup()
    ok(good, "a backup succeeds on an append-only server", log)
    ok(len(snapshots()) == 1, "there is one snapshot")
    ok(run("/etc/update-motd.d/96-skylab-backup").stdout == "", "the login says nothing after a success")
    ok(".t3/userdata/statev2.sqlite" in log, "the log names the copied database", log)
    run("systemctl", "start", "skylab.slice")
    group = run("systemctl", "show", "-P", "ControlGroup", "skylab.slice").stdout.strip()
    with open(f"/sys/fs/cgroup{group}/cpu.idle", encoding="utf-8") as handle:
        idle = handle.read().strip()
    ok(os.path.dirname(group) == os.path.dirname(run("systemctl", "show", "-P", "ControlGroup", "user.slice").stdout.strip()) and idle == "1",
       "the jobs' slice is idle and stands beside the users'", f"{group} {idle}")

    # The restore.
    shutil.rmtree("/var/tmp/restore", ignore_errors=True)
    run("skylab-restic", "restore", "latest", "--target", "/var/tmp/restore")
    home = f"/var/tmp/restore{HOME}"
    task = f"{home}/.t3/worktrees/demo/task"
    files = [os.path.join(where, name) for where, _, names in os.walk("/var/tmp/restore") for name in names]
    contents = {}
    for path in files:
        if not os.path.islink(path):
            with open(path, "rb") as handle:
                contents[path] = handle.read()
    ok(not [path for path, data in contents.items() if MARKER.encode() in data], "no sign-in is in the snapshot")
    unwanted = [path for path in files if re.search(r"/(node_modules|\.venv|userdata/logs)/|cache/data", path)]
    ok(not unwanted, "nothing that a build makes again is in the snapshot", str(unwanted))
    ok(contents.get(f"{task}/uncommitted.txt") == b"uncommitted\n", "an uncommitted file is back")
    ok(f"{task}/fixture.sqlite" in contents, "a database of a repository is an ordinary file")
    info = os.stat(f"{task}/run.sh")
    ok((info.st_uid, oct(info.st_mode)[-3:]) == (1100, "750"), "owner and mode are back")
    ok(os.readlink(f"{task}/link") == "/etc/shadow", "a link is saved as a link")
    ok(contents.get(f"/var/tmp/restore{GAMING}/Moonlight.conf", b"").endswith(b"pairing\n"), "the pairing is back")
    ok(not glob.glob(f"{home}/.t3/userdata/*.sqlite*"), "the live database is not in the snapshot")

    # On a clean machine: move the restored files to an empty home, as docs/recovery.md says.
    live.close()
    copies = "/var/tmp/restore/var/lib/skylab-backup-databases"
    run("mv", HOME, "/home/before")
    run("install", "-d", "-o", "agent", "-g", "agent", "-m", "0700", HOME)
    os.chmod("/var/tmp/restore", 0o755)
    as_agent(f"cp -a {home}/. ~/ && cp -a {copies}/. ~/ && rm ~/complete")
    log = as_agent("git -C ~/.t3/worktrees/demo/task log --format=%s unpushed").stdout
    ok(log == "not pushed\nfirst\n", "an unpushed branch works in its worktree", log)
    status = as_agent("git -C ~/.t3/worktrees/demo/task status --short").stdout
    ok("?? uncommitted.txt" in status, "Git sees the uncommitted file", status)
    restored = sqlite3.connect(f"{HOME}/.t3/userdata/statev2.sqlite")
    ok(restored.execute("SELECT title FROM threads").fetchall() == [("a thread",)], "a thread is back")
    restored.close()

    # Rights.
    for path in ("password", "http-password", "environment"):
        ok(as_agent(f"cat /etc/skylab/backup/{path}", check=False).returncode != 0, f"the agent user cannot read {path}")
    ok(as_agent("sudo -n true || skylab-restic snapshots || /usr/local/sbin/skylab-restic snapshots", check=False).returncode != 0,
       "the agent user cannot use skylab-restic")
    properties = [f"--property={line}" for line in open("/etc/systemd/system/skylab-backup.service", encoding="utf-8").read().splitlines()
                  if re.match(r"(User|AmbientCapabilities|CapabilityBoundingSet|Protect\w+|Private\w+|NoNewPrivileges|StateDirectory|CacheDirectory\w*)=", line)]
    probe = run("systemd-run", "--wait", "--pipe", "--quiet", *properties, "/bin/sh", "-c",
                f"cat {HOME}/.gitconfig /etc/shadow >/dev/null 2>&1; test -r /etc/shadow && echo reads; "
                f"for f in /etc/x /usr/x {HOME}/x {HOME}/src/x /var/lib/x /var/lib/skylab-backup-databases/x; do touch $f 2>/dev/null && echo writes $f; done; "
                "id -un; true", check=False)
    ok("reads" in probe.stdout and "writes" not in probe.stdout and "skylab-backup" in probe.stdout, "the job reads every file and writes none", probe.stdout + probe.stderr)
    ok(pwd.getpwnam("skylab-backup").pw_shell == "/usr/sbin/nologin", "nobody can log in as the backup user")

    # The second day: only what changed, and the same rules.
    live = open_database()
    good, log = backup()
    ok(good and len(snapshots()) == 2, "a second backup adds a snapshot", log)
    ok("using parent snapshot" in log, "it compares with the first one", log)

    # A database that cannot be copied.
    write(f"{HOME}/.codex/broken.sqlite", "not a database" * 1000, "agent:")
    before = os.stat("/var/lib/skylab-backup/last-success").st_mtime
    good, log = backup()
    ok(not good and ".codex/broken.sqlite: not copied" in log and "The databases were not copied" in log, "a database that cannot be copied fails the run", log)
    ok(len(snapshots()) == 3, "the rest is saved all the same")
    ok(os.stat("/var/lib/skylab-backup/last-success").st_mtime == before, "a failed run is no success")
    os.unlink(f"{HOME}/.codex/broken.sqlite")

    # The server is away, then back.
    run("systemctl", "stop", "test-server.service")
    write("/run/systemd/system/skylab-backup.service.d/test.conf", "[Service]\nRestartSec=5\nTimeoutStartSec=8\n")
    run("systemctl", "daemon-reload")
    good, log = backup()
    ok(not good, "a run without the server fails", log)
    state = run("systemctl", "show", "-P", "SubState", "skylab-backup.service").stdout.strip()
    ok(state in ("auto-restart", "start", "auto-restart-queued"), "and is tried again", state)
    server()
    deadline = time.time() + 60
    while time.time() < deadline and len(snapshots()) < 4:
        time.sleep(1)
    ok(len(snapshots()) == 4, "the next try succeeds")
    shutil.rmtree("/run/systemd/system/skylab-backup.service.d")
    run("systemctl", "daemon-reload")

    # Wrong password.
    write("/etc/skylab/backup/password", "another-password-than-before\n")
    good, log = backup()
    ok(not good and "another password" in log, "a wrong password is named", log)
    playbook(SETTINGS)

    # An old success.
    old = time.time() - 4 * 86400
    os.utime("/var/lib/skylab-backup/last-success", (old, old))
    ok("the last successful backup was on" in run("/etc/update-motd.d/96-skylab-backup").stdout, "the login names an old success")

    # Off again.
    result = playbook({})
    ok(changed(result) > 0, "turning it off removes it")
    left = [path for path in ("/etc/skylab/backup", "/usr/local/sbin/skylab-restic", "/etc/update-motd.d/96-skylab-backup",
                              "/etc/systemd/system/skylab-backup.timer", "/etc/systemd/system/skylab.slice",
                              "/var/lib/skylab-backup-databases") if os.path.exists(path)]
    ok(not left, "no credential, unit or copy is left", str(left))
    ok(run("systemctl", "is-active", "skylab-backup.timer", check=False).stdout != "active\n", "the timer is gone")
    ok(changed(playbook({})) == 0, "a second run without a repository changes nothing")
    live.close()
    print(f"All backup checks passed ({checks}).")


if __name__ == "__main__":
    main()
