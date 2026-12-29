# Design

## Context

- The [roadmap](../../../docs/roadmap.md) sorts the agent account's data into classes: clones, worktrees, application
  state (saved), and caches and credentials (not saved). [`architecture.md`](../../../docs/architecture.md) gives the
  client to Skylab, and the server, storage and pruning to the homelab.
- The homelab runs restic's REST server with TLS, one login and one repository for each application, and a limit on the
  size of all of them together. It accepts the cluster's nodes only.
- The agents' network rules refuse private networks, so agents cannot reach the server. Only the agent user is bound by
  these rules.
- On the machine (2026-12-29, two days of use): `~/src` 380 MB, worktrees 700 MB, most of it one `.venv`; T3 Code's data
  48 MB, Codex 157 MB, Claude Code 15 MB. Debian 13 has restic 0.18.0.
- *(tried)* marks what was tested on 2026-12-29 with T3 Code 0.1.17 in a container.

## Goals / Non-Goals

**Goals:** a dead disk costs an evening, not work; a backup that stops working is noticed; no sign-in leaves the machine.

**Non-Goals:** protection from someone with root on this machine, beyond what the server offers; restoring a whole
system image; history for longer than the server keeps it.

## Decisions

### 1. Restic, to the homelab's REST server

Encryption happens on the machine, only changes are sent, and the homelab already runs the server and knows how to
restore from it. The client is Debian's package and gets security updates with the rest.

Rejected: *Borg* needs SSH access to the server and a second kind of storage there. *ZFS or Btrfs snapshots* are on the
same disk. *Pushing everything to GitHub* does not cover threads, uncommitted files, or branches nobody wants public.

### 2. SQLite databases are copied by SQLite

T3 Code and Codex keep their databases open. T3 Code's main file had 4 KiB while everything else was in its write-ahead
log of 5.3 MB *(tried)*. Files read one after another also need not fit together.

So a first unit copies each database with SQLite's backup function, all pages in one step. That gives one consistent state
of a running database without stopping it. It then checks the copy. The live files are excluded from the snapshot.

- It runs **as the agent user**. The databases belong to agents, and root should not parse files they control.
- It takes every non-empty database that matches a pattern, not a fixed name: T3 Code's file is called `statev2.sqlite`
  today and will not stay that way.
- If a copy fails, the rest is still saved, and the job is reported as failed.

Rejected: *stopping T3 Code* interrupts agents. *`VACUUM INTO`* also gives a consistent copy, and T3 Code started from one
*(tried)*, but it may renumber rows of tables without a key of their own, and a search index can depend on those numbers.
*`.backup` of the command line* copies in small steps and starts again whenever somebody writes.

### 3. A user that can read everything and write nothing

`skylab-backup` is a system user. Its unit has one capability, `CAP_DAC_READ_SEARCH`, a read-only view of the system,
and a cache directory. Restic talks to the network and parses its answers; it does not need to be root for that. The
restic documentation recommends the same.

The passwords are files only root can read, handed over by systemd (`LoadCredential=`), as for the power events.

### 4. An allow-list, and no sign-ins

The paths are listed one by one. A new tool that puts a token into the home directory is then not saved by accident.

| Saved | Left out |
| --- | --- |
| `~/src`, `~/.t3/worktrees` | `node_modules`, `.venv`, `.terraform`, `__pycache__`, directories marked as caches |
| `~/.t3/userdata`, `~/.t3/service.env` | its `secrets`, logs, live databases (their copies are saved) |
| Claude Code: sessions, settings, skills | `.credentials.json`, `~/.claude.json` |
| Codex: sessions, settings, skills, copies of its databases | `auth.json` |
| OpenCode: settings, copies of its database | `auth.json` |
| `~/.gitconfig` | `~/.config/gh`, SSH keys |
| gaming client: Moonlight's configuration | |

- T3 Code starts from the copy of its database without its `secrets`, creates new keys and knows its projects *(tried)*.
  The laptop has to be paired again, and every sign-in is done again. That is the point: a stolen backup signs nobody in.
- Moonlight's configuration **does** hold the private key of the pairing. Without it every PC has to be paired again at
  the TV, and the key opens nothing but a stream inside the house.
- A clone can hold a secret that Git ignores, such as `.env`. Agents have no infrastructure credentials, and the
  snapshot is encrypted, so this is accepted and documented.

### 5. The machine only adds snapshots

It never runs `forget` or `prune`, and has no setting for it. The homelab prunes on the server, as the contract says. The
issue asks for the server's append-only mode, so that not even root here can delete old backups. That needs a second
server process there, because the option applies to a whole server; it is a wish, not a condition.

The homelab's plan (homelab#319) grants it: a second server for this machine alone, and pruning there. It keeps every
snapshot of the last 30 days, then one a month. The issue had proposed 7 daily, 4 weekly and 3 monthly; a test there
showed that snapshots with forged dates push out every good one under those rules.

For pruning, the homelab needs the repository password too.

### 6. The repository is created by hand

`sudo skylab-restic init`, once. The job does not do it: after the server lost its disk, it would quietly start a new
empty history and report success. It fails with a message that names the command.

### 7. When, and what happens on failure

- Every day at 04:30 *(setting)*, after a night with the machine off at the next boot. Not tied to
  the gaming session.
- Both jobs run in a slice of their own, `skylab.slice`, with `CPUWeight=idle`, so a stream and the agents come first. In
  `system.slice` that setting would not help: the kernel compares a job only with its neighbours there. In a container
  with one core that both wanted, such a job took half of it from a user's process, and 0.3 % from the slice of its own.
  No disk priority: the kernel's scheduler for this SSD knows none.
- Restic itself repeats failed requests for minutes. After a failed run systemd starts it again twice, a quarter of an
  hour apart. A wrong password or a missing repository is not tried again.
- One run may take 35 minutes, so the last one ends before 07:00. On Sundays the server then closes for its check, which
  fails if a backup is still at work. A run that is cut off keeps what it has uploaded, and the next one goes on from there.
- Restic reports files that vanished while it read them as an incomplete snapshot. With agents at work this happens. The
  snapshot stays, and the run counts as failed until a repetition gets everything.
- Nothing waits for the job, and it does not delay a shutdown for longer than restic needs to stop.
- After a success it writes the time to a file. The login says so when that is older than three days *(setting)*, or
  when there has never been a success. S7 replaces this by an alert.

### 8. One role for both kinds of host

`backup` runs after the roles of both groups, for every host. `group_vars` of a group name what its hosts save:
`backup_agent_*` and `backup_gaming_paths`. The role knows neither T3 Code nor Moonlight, as the architecture demands for
new subsystems. While `backup_repository` is empty, the role removes its timer and its credentials and installs nothing.

### 9. Restore into an empty directory

`skylab-restic` runs restic as root with the credentials, so that owners and modes can be restored. The guide always
restores into a new directory and then moves files as their owner. Restoring over the running system as root would follow
links that agents have placed.

## Risks / Trade-offs

- [The repository password is lost] → No restore. The guide and the setup say to keep it in a password manager; the
  homelab holds it for pruning.
- [The server is full: one limit for all applications] → The job fails and the login says so. The first snapshot is
  expected to be below 1 GB. The size is part of the [HW] check.
- [Agents keep every core busy for hours at night] → The backup hardly gets on, runs into its time limit, and counts as
  failed; the login says so after three days. Agents mostly wait for their model, so this is not expected.
- [An agent fills `~/src` with large files] → They are saved until pruned. There is no quota; the time and size are in
  the journal.
- [Agents could hide work in an excluded directory, or damage their own database] → Older snapshots have the state
  before.
- [Everything is in one house] → Fire or theft takes both. The homelab has no copy elsewhere either; that is a decision
  there.
- [A thread restored without the agents' sessions shows its history but may not continue] → The sessions are saved too;
  the [HW] restore records what works.

## Migration Plan

1. Merge the role. Nothing changes on the machine while `backup_repository` is empty.
2. The homelab provides the repository, the login and access.
3. Put the settings into `host_vars`, dry run, `--tags backup`, `sudo skylab-restic init`, first run by hand.
4. Restore on a clean machine. Only then does S6 count as done.

Rollback: empty `backup_repository` and run the playbook. The snapshots stay on the server.

## Open Questions

- None here. The server's size limit and the password for pruning are open in homelab#319.
