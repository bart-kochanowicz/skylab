# Debian 13 with systemd as PID 1, for run.sh in this directory.
FROM debian:13
RUN apt-get update -q \
    && apt-get install -yq --no-install-recommends ansible-core dbus iproute2 libpam-systemd nftables procps \
       python3 systemd systemd-sysv udev >/dev/null \
    && mkdir -p /var/log/journal
# A shared root mount, as on a real machine: in a container systemd leaves it alone, and services get no credentials.
CMD ["/bin/sh", "-c", "mount --make-rshared / && exec /lib/systemd/systemd"]
