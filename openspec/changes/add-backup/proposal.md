# Proposal

## Why

Agents work on Skylab every day, and their work exists once: unpushed branches, uncommitted files in worktrees, and the
threads of T3 Code are on one SSD. If it dies, they are gone. This is phase S6 of the
[roadmap](../../../docs/roadmap.md), taken before S5: S5 needs measurements with a stream, while this needs only S4, and
the risk grows with every day of work.

## What Changes

- **New role `backup`**, after the roles of both groups. Once a day it sends an encrypted restic snapshot to the
  homelab's backup server. It is off while no repository is set, so nothing changes for anybody who does not want it.
- **What is saved:** the clones in `~/src`, T3 Code's worktrees, threads and settings, the agents' own sessions and
  settings, and on a gaming client the Moonlight configuration with its pairing.
- **What is not:** sign-ins and keys, caches, and everything a build or a playbook run makes again.
- **Databases** are copied through SQLite first. Copying the file of a running T3 Code loses nearly everything.
- **Its own account.** The job runs as a user that may read every file and write none, not as root.
- **`skylab-restic`**, a command for the administrator to look at snapshots and restore.
- **A line at login** when the last good backup is too old, until S7 brings alerts.
- **`docs/recovery.md`:** a broken system, a dead disk, other hardware, a bad change, a failed update, and how to test a
  restore.
- **`ansible/tests/backup-container/run.sh`:** the role against a real server in a container, with a restore.

## Capabilities

### New Capabilities

- `backup`: what is saved and what never is, how, and what a restore brings back.

### Modified Capabilities

None. `infrastructure-boundary` already says that the machine keeps working without the homelab's backups.

## Impact

- **Code:** role `backup`, `site.yml`, inventory defaults and their tests, `docs/`. Package: `restic`
  from Debian.
- **The machine:** one job at night at the lowest priority. No service is restarted, no other role changes.
- **Homelab**, as an issue there: a repository and a login for this machine, access to the server from its network, and
  pruning (homelab#318, #319). The server accepts only the cluster's nodes today. Until this is done the role stays off.
- **The owner:** creates two passwords, and keeps the repository password somewhere else than on this machine. Without
  it nobody can read the backup, the homelab included.
- **Out of scope:** the server, pruning and its schedule (homelab); alerts and metrics (S7); images of the disk; backups
  of sign-ins; a second copy outside the house.
- **[HW] checks:** a run on the machine with the real server and its size and time (AC-SKY-BACKUP); a restore on a clean
  machine (AC-SKY-RESTORE); a rebuild with its time (AC-SKY-REBUILD).
