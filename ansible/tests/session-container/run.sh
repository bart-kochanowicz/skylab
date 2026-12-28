#!/usr/bin/env bash
# The gaming session (power_mode always_on) with a real systemd: the roles kiosk and power run in a Debian 13
# container, with stand-ins for Moonlight, the PC, the sound and Home Assistant (inside.py). Not part of
# scripts/validate.sh: it needs Docker, a privileged container and a few minutes.
#
#   ansible/tests/session-container/run.sh [commit]
#
# commit (default origin/main): the version that the client runs before the switch.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
before="${1:-origin/main}"
name=moonlightos-session-test

cleanup() { docker rm -f "$name" >/dev/null 2>&1 || true; }
trap cleanup EXIT
cleanup
docker build -q -t "$name" "$here" >/dev/null
docker run -d --name "$name" --privileged --cgroupns=host -v /sys/fs/cgroup:/sys/fs/cgroup:rw \
    --tmpfs /run --tmpfs /tmp "$name" >/dev/null

docker exec "$name" mkdir -p /test/before /test/after
git -C "$repo" archive "$before" ansible | docker exec -i "$name" tar -x -C /test/before
tar -C "$repo" --no-xattrs --exclude=inventory/hosts.yml --exclude=inventory/host_vars -c ansible | docker exec -i "$name" tar -x -C /test/after

wait_for_boot() {
    for _ in $(seq 60); do
        case "$(docker exec "$name" systemctl is-system-running 2>/dev/null || true)" in
            running | degraded)
                return
                ;;
        esac
        sleep 1
    done
    echo "the container did not boot" >&2
    exit 1
}

inside() { docker exec "$name" python3 /test/after/ansible/tests/session-container/inside.py "$@"; }

# "systemctl reboot" ends the container; starting it again is the boot.
reboot() {
    docker exec "$name" systemctl "${1:-reboot}" || true
    docker wait "$name" >/dev/null
    docker start "$name" >/dev/null
    wait_for_boot
}

wait_for_boot
inside switch
reboot
inside quiet-boot
reboot
inside after-reboot
reboot poweroff
inside after-poweroff
inside back
reboot
inside console-reboot
reboot poweroff
inside console-poweroff
echo "All session checks passed."
