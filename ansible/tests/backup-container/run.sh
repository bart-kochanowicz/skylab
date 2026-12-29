#!/usr/bin/env bash
# The role backup with a real systemd, restic and REST server (TLS, logins, append-only) in a Debian 13 container, and a
# restore (inside.py). Not part of scripts/validate.sh: it needs Docker, a privileged container and a few minutes.
#
#   ansible/tests/backup-container/run.sh
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
name=skylab-backup-test

cleanup() { docker rm -f "$name" >/dev/null 2>&1 || true; }
trap cleanup EXIT
cleanup
docker build -q -t "$name" "$here" >/dev/null
docker run -d --name "$name" --privileged --cgroupns=host -v /sys/fs/cgroup:/sys/fs/cgroup:rw \
    --tmpfs /run --tmpfs /tmp "$name" >/dev/null
docker exec "$name" mkdir -p /test
tar -C "$repo" --no-xattrs --exclude=inventory/hosts.yml --exclude=inventory/host_vars -c ansible | docker exec -i "$name" tar -x -C /test

for _ in $(seq 60); do
    case "$(docker exec "$name" systemctl is-system-running 2>/dev/null || true)" in
        running | degraded)
            docker exec "$name" python3 /test/ansible/tests/backup-container/inside.py
            exit
            ;;
    esac
    sleep 1
done
echo "the container did not boot" >&2
exit 1
