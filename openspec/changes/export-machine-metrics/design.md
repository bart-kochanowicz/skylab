# Design

## Context

- The homelab runs Prometheus, Loki and Grafana in its cluster. Prometheus already asks a machine outside the cluster
  for its metrics.
- Agents run code that nobody has read, and cannot reach private networks (`agent-host`). What Skylab may reach in the
  homelab should stay as little as possible.
- The machine froze twice in December, cause unknown. The minutes before a freeze are worth having elsewhere.

## Decisions

### 1. The homelab asks, Skylab answers

A scrape needs one firewall rule towards Skylab, no login and no secret. A silent machine is noticed by itself, because
the question fails. Sending instead (`remote_write`) would need an endpoint in the homelab that is open to the machine
with the agents.

The price: numbers from a time without the server are lost. They are not worth a buffer.

### 2. Metrics now, logs later

Metrics answer whether the machine is healthy. Logs would help with the reason, but:

- They have to be sent, so the homelab needs a way in that only accepts and cannot be read from. It has none today.
- Journal lines hold names of PCs, projects and addresses. An allow-list of units is not enough for them.
- The journal stays on the machine for weeks and survives a freeze, except for its last seconds.

They become a change of their own when a real problem could not be explained without them.

### 3. Debian's exporter, with everything off that is not named

It gets its security updates with the system. `--collector.disable-defaults` and a list, so a new version does not tell
more by itself. Left out on purpose: the names of network neighbours, the serial numbers of the hardware and the disk,
and every systemd unit that is not on the list.

Debian starts the package's service while it installs it, open to everybody. The role writes its restrictions first.

Rejected: Grafana Alloy. One program for metrics and logs, but it is not in Debian, and is much larger. Worth another look
when logs come.

### 4. The kernel decides who gets an answer

`IPAddressDeny=any` and one `IPAddressAllow=` for each address, in the exporter's unit. It holds on the home network of
today and does not depend on the firewall of the homelab. Single addresses only, no networks. The numbers travel without
encryption, inside the house; none of them is a secret.

Processes on the machine, agents included, can ask too. They could read the same numbers in `/proc` and `/sys`.

### 5. A small program for the rest

The exporter knows no slices, and not the systemd of a user, where T3 Code runs. `skylab-metrics` reads both from the
kernel's cgroup files every 30 seconds and writes a file for the exporter. It runs without rights, as the exporter's user.
Measured on the machine: 4 ms for one round.

- *Waiting time* for each slice (`skylab_slice_waiting_seconds_total`) shows whether a stream has to wait for agents.
  S5 needs exactly that for its runs.
- It names slices by user ID and only the services in the inventory.
- A service and not a timer: a timer would write three lines to the journal every 30 seconds.

### 6. One role for both kinds of host

As with `backup`: the role knows neither T3 Code nor Moonlight. Each group's `group_vars` name the units to report.

## Risks / Trade-offs

- [Someone on the network takes over an allowed address] → They see load, temperatures and unit states.
- [The exporter has a bug] → No capabilities, no writable files, no home directories, only listed addresses.
- [The owner switches the machine off, and an alert comes] → The homelab decides how such an alert looks.
- [After a freeze the last seconds are missing] → At a question every 30 seconds, at most that long.

## Migration Plan

1. Merge. Nothing changes on the machine while `metrics_scrapers` is empty.
2. The homelab adds the firewall rule and the scrape job, and names the addresses that ask.
3. They go into the private inventory; dry run, then `--tags metrics`.

Rollback: empty `metrics_scrapers`. The role removes the package, the services and the open port.
