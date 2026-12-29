# Debian 13 with systemd as PID 1 and restic's REST server, for run.sh in this directory.
FROM debian:13
RUN apt-get update -q \
    && apt-get install -yq --no-install-recommends ansible-core apache2-utils ca-certificates dbus git libpam-systemd \
       openssl procps python3 python3-apt restic restic-rest-server systemd systemd-sysv >/dev/null \
    && mkdir -p /var/log/journal
# A shared root mount, as on a real machine: in a container systemd leaves it alone, and services get no credentials.
CMD ["/bin/sh", "-c", "mount --make-rshared / && exec /lib/systemd/systemd"]
