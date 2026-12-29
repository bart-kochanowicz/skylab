# Debian 13 with systemd as PID 1, for run.sh in this directory.
FROM debian:13
RUN apt-get update -q \
    && apt-get install -yq --no-install-recommends ansible-core curl dbus iproute2 libpam-systemd procps \
       prometheus python3 python3-apt systemd systemd-sysv >/dev/null \
    && systemctl disable prometheus.service && mkdir -p /var/log/journal \
    # Debian's packages start and stop their services, as on a real machine.
    && rm /usr/sbin/policy-rc.d
CMD ["/lib/systemd/systemd"]
