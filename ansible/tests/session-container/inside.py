#!/usr/bin/env python3
"""Runs in the container of run.sh, as root. One argument: the part of the test."""

import json
import os
import re
import subprocess
import sys
import time

SESSION = "moonlightos-session.target"
LOG = "/var/log/received"  # what Home Assistant's stand-in got, one event per line
PC = "192.0.2.10"

SETTINGS = {
    "kiosk_manage_moonlight_settings": False, "kiosk_drm_wait_sec": 1, "kiosk_start_host": PC,
    "kiosk_start_host_mac": "02:00:00:00:00:00", "kiosk_start_app": "Steam Big Picture", "kiosk_sunshine_host": PC,
    "kiosk_start_host_wait_sec": 10, "power_pad_sleep_grace_sec": 6, "power_pad_sleep_poll_sec": 1,
    "power_host_sleep_wait_sec": 10, "power_sound_on_boot": False, "power_sound_mixer": [],
    "power_events_url": "http://127.0.0.1:8123/api/webhook/test", "power_events_tv_mac": "02:00:00:00:00:01",
}
STUBS = {
    "/usr/bin/moonlight-qt": """#!/bin/sh
echo "MOONLIGHT ${1:-menu}"
[ "$1" = stream ] && echo 'Starting video stream'
trap 'exit 0' TERM INT
while :; do
    [ -z "$lost" ] && [ -e /run/lose-stream ] && lost=1 && echo 'Connection terminated: -1'
    sleep 0.2
done
""",
    # moonlightos-pair's own session needs a virtual terminal, too.
    "/test/bin/systemd-run": """#!/bin/bash
for arg; do
    shift
    [[ $arg =~ ^--property=(PAMName|TTY|StandardInput) ]] || set -- "$@" "$arg"
done
exec /usr/bin/systemd-run "$@"
""",
    "/usr/bin/aplay": "#!/bin/sh\necho SOUND\n",
    "/usr/local/libexec/moonlightos/moonlightos-splash": "#!/bin/sh\necho \"SPLASH $*\" >&2\n",
    # Named by a task that the settings above switch off; ansible still looks for the module.
    "/test/collections/ansible_collections/community/general/plugins/modules/ini_file.py": "",
    "/test/ha.py": f"""import http.server, json
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        event = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["event"]
        with open("{LOG}", "a") as log: log.write(event + "\\n")
        self.send_response(200); self.end_headers()
http.server.HTTPServer(("127.0.0.1", 8123), H).serve_forever()
""",
}
UNITS = {
    # Up before and down after everything that sends events.
    "ha.service": "[Unit]\nBefore=moonlightos-session-events.service moonlightos-power-events.service\n[Service]\nExecStart=/usr/bin/python3 /test/ha.py\n"
                  "[Install]\nWantedBy=multi-user.target\n",
    "pc.service": f"[Service]\nExecStartPre=/usr/sbin/ip address add {PC}/32 dev lo\n"
                  "ExecStart=/usr/bin/python3 -m http.server 47989 --directory /run\n"
                  f"ExecStopPost=-/usr/sbin/ip address del {PC}/32 dev lo\n",
    # Without a TV and a virtual terminal.
    "moonlight-kiosk.service.d/test.conf": "[Unit]\nConditionPathExists=\n"
        "ConditionPathExists=!/etc/moonlightos/maintenance\nConditionPathExists=/run/moonlightos/kiosk/mode\n"
        "[Service]\nPAMName=\nTTYPath=\nStandardInput=null\nTTYVHangup=no\nTTYVTDisallocate=no\n",
}


def sh(command, check=True, timeout=300):
    result = subprocess.run(["bash", "-c", command], capture_output=True, text=True, timeout=timeout, check=False)
    if check and result.returncode:
        raise SystemExit(f"FAILED: {command}\n{result.stdout[-6000:]}{result.stderr[-3000:]}")
    return result.stdout.strip()


def write(path, text, mode=0o755):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as out:
        out.write(text)
    os.chmod(path, mode)


def playbook(version, extra="", **settings):
    """Run the roles kiosk and power of one version; returns ansible's recap line."""
    write("/test/play.yml", f"""- hosts: localhost
  connection: local
  roles: [/test/{version}/ansible/roles/kiosk, /test/{version}/ansible/roles/power]
""", 0o644)
    write("/test/vars.json", json.dumps({**SETTINGS, **settings}), 0o644)
    output = sh(f"cd /test && ANSIBLE_COLLECTIONS_PATH=/test/collections ansible-playbook -i localhost, -e @/test/vars.json play.yml {extra}", timeout=900)
    return [line for line in output.splitlines() if line.startswith("localhost ")][-1]


def active(*units):
    return [unit for unit in units if sh(f"systemctl is-active {unit}", check=False) == "active"]


def journal(tag, since):
    return sh(f"journalctl --since '@{since}' -o cat --no-pager {tag}", check=False)


def booted():
    """When this container started. Every start has the boot ID of the machine below it, so "-b" does not help."""
    return time.time() - int(sh("ps -o etimes= -p 1")) - 1


def before_boot():
    """The journal from mark() to the end of the last boot."""
    return sh("journalctl -o cat --no-pager").split("\nMARK\n")[-1].split("\nShutting down.\n")[0]


def events():
    try:
        with open(LOG, encoding="ascii") as log:
            return log.read().split()
    except FileNotFoundError:
        return []


def clear():
    open(LOG, "w", encoding="ascii").close()
    sh("nft reset counters table inet test")
    return time.time()


def mark():
    """The next boot looks at the events and the journal from here on."""
    clear()
    sh("logger -t test MARK")


def packets():
    """Packets for the PC that left the machine since clear()."""
    return int(sh("nft list counter inet test pc").split("packets ")[1].split()[0])


def check(what, condition, detail=""):
    print(("ok      " if condition else "FAILED  ") + what, flush=True)
    if not condition:
        print(detail or sh("systemctl list-units 'moon*' --all --no-pager; journalctl -b -o short-precise --no-pager | grep -vE ' (kernel|ansible-[^ ]*): |systemd.1.: Reload' | tail -n 60"))
        raise SystemExit(1)


def until(what, condition, timeout=20):
    deadline = time.time() + timeout
    while not condition() and time.time() < deadline:
        time.sleep(0.2)
    check(what, condition())


def count_packets():
    sh(f"nft add table inet test; nft add counter inet test pc; nft 'add chain inet test out {{ type filter hook output priority 0; }}'; "
       f"nft 'add rule inet test out oifname != \"lo\" ip daddr {PC} counter name pc'")


PARTS = ["moonlightos-console.service", "moonlight-kiosk.service", "moonlightos-host-sleep.service",
         "moonlightos-session-events.service", "moonlightos-session-sound.service"]


def idle():
    return not active(SESSION, *PARTS) and sh("systemctl list-jobs --no-legend") == ""


def start(streams=True):
    sh(f"systemctl start {SESSION}")
    if streams:
        until("  the session streams", lambda: set(active(*PARTS)) == set(PARTS))


def switch():
    for path, text in STUBS.items():
        write(path, text)
    for path, text in UNITS.items():
        write("/etc/systemd/system/" + path, text, 0o644)
    sh("systemctl daemon-reload && systemctl enable --now ha.service && systemctl start pc.service")
    count_packets()

    print("--- the stopgap, as on the client today")
    playbook("before", power_always_on=True)
    until("the console streams without a session", lambda: len(active(*PARTS[:2])) == 2)
    sh("systemctl start moonlightos-power-events.service")  # as after a boot
    until("wake from the boot unit", lambda: events() == ["wake"])
    # The watcher of a controller that is on. Its own file, because the real unit needs an input device.
    watcher = "moonlightos-pad-guide@test.service"
    write("/etc/systemd/system/" + watcher, "[Service]\nExecStart=/bin/sleep infinity\n", 0o644)
    sh(f"systemctl daemon-reload; systemctl start {watcher}")

    def watcher_pid():
        return sh(f"systemctl show -P MainPID {watcher}").strip()
    pid = watcher_pid()

    print("--- switch to always_on")
    since = clear()
    dry = playbook("after", "--check", power_mode="always_on")
    check("a dry run works", "failed=0" in dry, dry)
    check("the dry run stops nothing", len(active(*PARTS[:2])) == 2 and watcher_pid() == pid)
    recap = playbook("after", power_mode="always_on")
    print("        " + recap)
    until("the console without a session is stopped", idle)
    check("no event during the switch", events() == [], str(events()))
    check("no sound during the switch", "SOUND" not in journal("", since))
    check("the watcher of a controller that is on restarts", watcher_pid() not in ("0", pid))
    pid = watcher_pid()
    recap = playbook("after", power_mode="always_on")
    check("a second run changes nothing", "changed=0 " in recap and watcher_pid() == pid, recap)
    playbook("after", power_mode="always_on", power_guide_sleep_enabled=False)
    check("and again when Home sleep is switched off", watcher_pid() not in ("0", pid))
    playbook("after", power_mode="always_on")
    sh(f"systemctl stop {watcher}; rm /etc/systemd/system/{watcher}; systemctl daemon-reload")
    check("no helper of theirs is left", sh("pgrep -fa 'moonlightos/power-notif[y]' || true") == "")
    check("resume, suspend and boot units are gone",
          sh("ls /etc/systemd/system | grep -E '^moonlightos-.*(resume|suspend|console-sleep|power-events)' || true") == "")
    # Not CanSuspend: logind cannot answer that in a container.
    check("the sleep targets are masked", sh("systemctl is-enabled suspend.target", check=False) == "masked")

    print("--- a session")
    since = clear()
    start()
    until("one wake event", lambda: events() == ["wake"])
    check("the magic packet for the TV", "magic packet for 02:00:00:00:00:01 broadcast" in journal("", since))
    check("one sound", journal("", since).count("SOUND") == 1)
    sh(f"systemctl start {SESSION}; systemctl start {SESSION}")
    time.sleep(2)
    check("two more starts change nothing", events() == ["wake"] and journal("", since).count("SOUND") == 1
          and journal("", since).count("MOONLIGHT stream") == 1)
    recap = playbook("after", power_mode="always_on", kiosk_start_host_wait_sec=11)
    until("a changed setting restarts the console during a session", lambda: journal("", since).count("MOONLIGHT stream") == 2)
    check("without events", events() == ["wake"], str(events()))

    print("--- the controller goes off during a stream, then a Home hold")
    sh("systemctl restart moonlightos-pad-sleep.service")
    time.sleep(10)
    check("the stream goes on", active(SESSION, "moonlight-kiosk.service") == [SESSION, "moonlight-kiosk.service"])
    since = clear()
    sh("date +%s > /run/moonlightos/pad-off-request; systemctl restart moonlightos-pad-sleep.service")
    until("the session ends", idle, 10)
    check("one sleep event", events() == ["sleep"], str(events()))
    check("one sound", journal("", since).count("SOUND") == 1)
    check("the screen is cleared", "No gaming session: the screen is off." in journal("", since))

    print("--- the PC goes to sleep during a stream")
    start()
    clear()
    sh("systemctl stop pc.service; touch /run/lose-stream")
    until("the session ends", idle, 40)
    os.remove("/run/lose-stream")
    check("one sleep event", events() == ["sleep"], str(events()))
    clear()
    time.sleep(12)
    check("nothing goes to the PC between sessions", packets() == 0, str(packets()))

    print("--- the PC never answers")
    playbook("after", power_mode="always_on", kiosk_start_host_wait_sec=10, kiosk_start_host_limit_sec=12)
    check("a changed setting starts nothing in idle", idle())
    clear()
    start(streams=False)
    time.sleep(4)
    check("packets go to the PC", packets() > 0)
    sh("systemctl restart moonlightos-pad-sleep.service; date +%s >/dev/null")
    until("the grace period or the limit ends the session", idle, 25)
    clear()
    start(streams=False)
    until("the limit ends the session", idle, 25)
    check("wake and sleep", events() == ["wake", "sleep"], str(events()))

    print("--- the receiver is down: the wake retries do not outlive the session")
    sh("systemctl stop ha.service")
    clear()
    start(streams=False)
    time.sleep(6)
    sh(f"systemctl --no-block stop {SESSION}")
    time.sleep(3)
    # Not ha.service: ordered before the event unit, its start would wait until that has stopped.
    sh("systemd-run --quiet --unit=ha-late python3 /test/ha.py")
    until("the session ends", idle, 25)
    time.sleep(3)
    check("a late sleep, and no wake", events() == ["sleep"], str(events()))
    sh("systemctl stop ha-late.service; systemctl start ha.service")

    print("--- a new session while the last one ends")
    sh("systemctl start pc.service")
    start()
    clear()
    sh(f"systemctl --no-block stop {SESSION}; sleep 0.2; systemctl --no-block start {SESSION}")
    until("it streams", lambda: set(active(*PARTS)) == set(PARTS), 30)
    until("sleep first, then wake", lambda: events() == ["sleep", "wake"])

    print("--- the console dies, Home is pressed")
    since = clear()
    sh("systemctl stop moonlightos-console.service moonlight-kiosk.service")
    home = "/run/moonlightos/test-pad"
    sh(f"mkfifo {home}; sed -e '/^BindsTo=/d; /^After=/d; /^DeviceAllow=/d; /^DevicePolicy=/d; s#/dev/input/%I#{home}#' "
       "/etc/systemd/system/moonlightos-pad-guide@.service > /run/systemd/system/test-guide.service; systemctl daemon-reload; "
       "systemctl start test-guide.service")
    write("/test/press.py", f"""import struct, time
with open("{home}", "wb", buffering=0) as pad:
    for value in (1, 0):
        pad.write(struct.pack("@llHHi", 0, 0, 1, 0x13C, value)); time.sleep(0.3)
""")
    sh("python3 /test/press.py")
    until("a short press brings the console back", lambda: set(active(*PARTS)) == set(PARTS), 30)
    check("without another event", events() == [], str(events()))

    print("--- maintenance mode")
    sh("ln -sf /bin/true /usr/local/sbin/agetty-stub; systemctl mask --runtime getty@tty1.service", check=False)
    clear()
    sh("/usr/local/sbin/moonlightos-maintenance on", check=False)
    until("maintenance mode ends the session", idle)
    check("without a sleep event", events() == [], str(events()))
    sh(f"systemctl start {SESSION}", check=False)
    time.sleep(2)
    check("no part of a session starts", idle() and events() == [])
    sh("/usr/local/sbin/moonlightos-maintenance off", check=False)
    time.sleep(3)
    check("leaving it leads to no session", idle() and events() == [])

    print("--- pairing")
    start()
    clear()
    pairing = subprocess.Popen(["env", f"PATH=/test/bin:{os.environ['PATH']}", "MOONLIGHTOS_PAIR_TIMEOUT=10", "/usr/local/sbin/moonlightos-pair", PC, "1234"],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    until("pairing ends the session", lambda: os.path.exists("/run/moonlightos/pairing") and idle())
    sh(f"systemctl start {SESSION}", check=False)
    time.sleep(2)
    check("the controller starts none meanwhile", idle())
    output = pairing.communicate(timeout=60)[0]
    check("the flag is gone afterwards, no session", not os.path.exists("/run/moonlightos/pairing") and idle(), output)

    print("--- udev: the rule that starts a session, for a device that this container can create")
    # systemd listens to udev from its start only where /dev is a devtmpfs, which it is not in a container.
    sh("systemctl daemon-reexec")
    sh("ip link add padsim type dummy; udevadm settle")
    with open("/etc/udev/rules.d/93-moonlightos-session.rules", encoding="ascii") as rules:
        text, count = re.subn(r'SUBSYSTEM=="usb".*ATTR\{idProduct\}=="[0-9a-f]+"', 'SUBSYSTEM=="net", KERNEL=="padsim"', rules.read())
    check("  the rule is there", count == 2)
    write("/etc/udev/rules.d/99-test.rules", text, 0o644)
    sh("udevadm control --reload; systemctl daemon-reload")
    time.sleep(2)
    check("new rules start nothing for a controller that is on", idle())
    # A USB device is bound to its driver right after it was added.
    on = "ip link add padsim type dummy; udevadm trigger --action=bind /sys/class/net/padsim; udevadm settle"
    sh(f"ip link del padsim; udevadm settle; {on}")
    until("switched on: a session", lambda: active(SESSION) == [SESSION])
    sh(f"systemctl stop {SESSION}")
    until("it ends", idle, 25)
    sh("systemctl daemon-reload; udevadm control --reload")
    playbook("after", power_mode="always_on", kiosk_start_host_wait_sec=10)
    sh("udevadm trigger --settle --action=change; systemctl daemon-reload")
    time.sleep(3)
    check("a playbook run and repeated events start none while it stays on", idle())
    sh(f"ip link del padsim; udevadm settle; {on}")
    until("switched off and on: a session", lambda: active(SESSION) == [SESSION])
    sh(f"ip link del padsim; rm /etc/udev/rules.d/99-test.rules; udevadm control --reload; systemctl stop {SESSION}")
    until("it ends", idle, 25)
    mark()


def quiet_boot():
    print("--- after a boot with the controller off")
    time.sleep(5)
    check("no session", idle())
    check("no event, and none at the shutdown before", events() == [], str(events()))
    check("the boot logo is cleared", "No gaming session" in journal("-t moonlightos-console", booted()))
    check("no sound", "SOUND" not in journal("", booted()) and "SOUND" not in before_boot())
    sh("systemctl start pc.service")
    count_packets()
    start()
    until("wake", lambda: events() == ["wake"])
    mark()


def after_shutdown(sounds, what):
    log = before_boot()
    check(f"{what} during a session sends one sleep event", events() == ["sleep"], str(events()))
    check(f"and plays {sounds} sound", log.count("SOUND") == sounds, log[-3000:])
    check("no session after the boot", idle())


def after_reboot():
    print("--- after a reboot during a session")
    after_shutdown(1, "a reboot")
    sh("systemctl start pc.service")
    start()
    until("wake", lambda: events()[-1:] == ["wake"])
    count_packets()
    mark()


def after_poweroff():
    print("--- after a power-off during a session")
    after_shutdown(1, "a power-off")


def back():
    print("--- back to console mode")
    sh("systemctl start pc.service")
    count_packets()
    start()
    until("wake", lambda: events()[-1:] == ["wake"])
    clear()
    recap = playbook("after", power_mode="console")
    print("        " + recap)
    until("the console streams", lambda: len(active(*PARTS[:2])) == 2)
    check("no event during the switch", events() == [], str(events()))
    recap = playbook("after", power_mode="console")
    check("a second run changes nothing", "changed=0 " in recap, recap)
    check("nothing of the session is installed",
          sh("ls /etc/systemd/system /etc/udev/rules.d | grep -E 'session|idle' || true") == "")
    check("the sleep targets are back", sh("systemctl is-enabled suspend.target", check=False) == "static")
    check("the logind drop-in is gone", not os.path.exists("/etc/systemd/logind.conf.d/90-moonlightos-always-on.conf"))
    clear()


def console_reboot():
    print("--- after a reboot in console mode")
    until("one wake, and no sleep", lambda: events() == ["wake"], 90)
    count_packets()
    clear()


def console_poweroff():
    print("--- after a power-off in console mode")
    until("a sleep before it and a wake after it", lambda: events() == ["sleep", "wake"], 90)


if __name__ == "__main__":
    {"switch": switch, "quiet-boot": quiet_boot, "after-reboot": after_reboot, "after-poweroff": after_poweroff,
     "back": back, "console-reboot": console_reboot, "console-poweroff": console_poweroff}[sys.argv[1]]()
