# Proposal

## Why

Skylab runs all day and nobody sits in front of it. A full disk, a T3 Code that stopped or a backup that fails for days is
seen at the next SSH login at the earliest. This is phase S7 of the [roadmap](../../../docs/roadmap.md): know that the
machine is healthy, and what it was doing before it was not.

## What Changes

- **The machine answers questions for metrics**: Debian's node exporter with a fixed list of collectors, plus a small
  program for what it does not know: CPU, memory and waiting time for each slice, whether T3 Code runs, and when the last
  backup succeeded.
- **Only the addresses in the inventory get an answer** (`metrics_scrapers`). While the list is empty nothing is installed.
- **An allow-list decides what is told.** No user, process, project or file names.
- **No logs yet.** The roadmap had planned them for S7; the design says why they wait.

## Capabilities

### New Capabilities

- `machine-metrics`: which numbers the machine reports, to whom, and what stays private.

### Modified Capabilities

None.

## Impact

- **Code:** new role `metrics`, last in `site.yml` for every host; `metrics_*` settings in `group_vars`; tests; docs.
- **The machine:** one Debian package and two services with memory limits. One port is open, to the addresses in the
  inventory. Nothing else restarts.
- **Homelab:** a scrape job, one firewall rule from the cluster to this machine, dashboards and alerts, all as a request
  there. Nothing in the homelab opens for Skylab.
- **Out of scope:** dashboards, alert rules and storage; logs; metrics from inside T3 Code or Moonlight.
- **[HW] checks:** the numbers from the real machine, a day without the server (AC-SKY-MON-DOWN), a marker that must not
  appear (AC-SKY-MON-PRIVATE), and one alert that arrives (AC-SKY-MON-ALERT).
