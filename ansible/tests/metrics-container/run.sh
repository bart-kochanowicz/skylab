#!/usr/bin/env bash
# The role metrics with a real systemd in a Debian 13 container: who gets an answer, and what is in it (inside.py).
# Not part of scripts/validate.sh: it needs Docker, a privileged container and about a minute.
#
#   ansible/tests/metrics-container/run.sh
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
name=skylab-metrics-test

cleanup() { docker rm -f "$name" >/dev/null 2>&1 || true; }
trap cleanup EXIT
cleanup
docker build -q -t "$name" "$here" >/dev/null
# A cgroup namespace of its own: the slices are where they are on a real machine. /boot: the exporter leaves out the kind
# of file system that a container has as its root.
docker run -d --name "$name" --privileged --cgroupns=private --tmpfs /run --tmpfs /tmp --tmpfs /boot "$name" >/dev/null
docker exec "$name" mkdir -p /test
tar -C "$repo" --no-xattrs --exclude=inventory/hosts.yml --exclude=inventory/host_vars -c ansible | docker exec -i "$name" tar -x -C /test

for _ in $(seq 60); do
    case "$(docker exec "$name" systemctl is-system-running 2>/dev/null || true)" in
        running | degraded)
            docker exec "$name" python3 /test/ansible/tests/metrics-container/inside.py
            exit
            ;;
    esac
    sleep 1
done
echo "the container did not boot" >&2
exit 1
