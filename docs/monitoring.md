# Monitoring

The machine reports numbers about itself to a Prometheus server that asks for them. Storage, dashboards and alerts belong
to the homelab ([architecture](architecture.md#monitoring)). It is **off** until the private inventory names who may ask.

## Turn it on

1. In the homelab: a scrape job for `http://<this machine>:9100/metrics` every 30 seconds, and a firewall rule for it.
2. In `ansible/inventory/host_vars/<host>.yml`, the addresses that ask, one by one. For a server in a cluster those are the
   nodes' addresses:

   ```yaml
   metrics_scrapers: [192.0.2.40, 192.0.2.41]
   ```

3. `ansible-playbook site.yml --tags metrics --ask-become-pass`

Every other address gets no answer, whatever the network's firewall says. An empty list removes everything again.

## What is reported

| Question | Metric |
| --- | --- |
| Is it up, and since when | `up` (made by Prometheus), `node_boot_time_seconds` |
| Is a disk full | `node_filesystem_avail_bytes`, `node_filesystem_size_bytes` |
| Is it hot | `node_hwmon_temp_celsius` |
| Is memory short | `node_memory_MemAvailable_bytes`, `skylab_slice_oom_kills_total` |
| Who uses CPU and memory | `skylab_slice_cpu_seconds_total`, `skylab_slice_memory_working_set_bytes` |
| Does a stream wait for agents | `skylab_slice_waiting_seconds_total` of the kiosk user's slice, with `resource="cpu"` |
| Does the service of T3 Code run (not: does it answer) | `skylab_user_service_active` |
| Is a gaming session on | `node_systemd_unit_state{name="moonlightos-session.target",state="active"}` |
| Did something fail | `node_systemd_units{state="failed"}`, and by name for the listed units |
| Is the backup old | `skylab_backup_last_success_timestamp_seconds` |
| Are the `skylab_*` numbers fresh | `node_textfile_mtime_seconds` |

Slices have the user's ID in their name: `user-1100.slice` is the agent user's, `user-1001.slice` usually the kiosk's
(`id moonlight`).

Which units are reported: `metrics_units` in the role's defaults, `metrics_gaming_units`, `metrics_agent_units` and
`metrics_user_services` in `ansible/inventory/group_vars/`. Names of other units, processes, projects and files are not
reported, and no logs leave the machine.

## Look at it by hand

```sh
curl -s http://127.0.0.1:9100/metrics | grep -v '^#' | grep skylab_
systemctl status prometheus-node-exporter skylab-metrics
```

| Seen | Reason |
| --- | --- |
| The homelab gets a timeout, the machine itself an answer | The asking address is not in `metrics_scrapers`, or the firewall between the networks |
| `skylab_*` is missing or old | `journalctl -u skylab-metrics` |
| `node_scrape_collector_success 0` for `pressure` only | Normal: Debian's kernel does not measure waiting for interrupts. The values for CPU, disk and memory are there; leave `pressure` out of an alert |
| The same for another collector | `journalctl -u prometheus-node-exporter` |
