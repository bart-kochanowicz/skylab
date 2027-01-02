# Tasks

Groups 1 to 3 are one pull request. Every step on the machine starts with a dry run and needs the owner's approval.

## 1. Role `backup` [LOCAL]

- [x] 1.1 Add the role with its settings and checks, off by default, and put it into `site.yml` for both groups (decision 8). Verify in the render tests that it installs nothing without a repository, removes timer and credentials when it is turned off, and refuses an incomplete or unencrypted setting without printing a password
- [x] 1.2 Add the paths and exclusions for both groups to the inventory (decision 4). Verify that `test-profiles.py` still shows each group only its own roles, and that an agents-only host saves nothing of the kiosk
- [x] 1.3 Add the copy of the databases as the agent user (decision 2). Verify with an offline test: a database in use with a full write-ahead log, an empty one, a damaged one, and none
- [x] 1.4 Add the job, its user, its timer and `skylab-restic` (decisions 3, 6, 7 and 9). Verify in the render tests that the units hold no secret
- [x] 1.5 Add the login message. Verify with an offline test: never, old, recent, and switched off

## 2. The whole [LOCAL]

- [x] 2.1 Run the role in a Debian 13 container against a real REST server with TLS and append-only mode (`ansible/tests/backup-container/run.sh`). Verify every scenario of the spec marked [LOCAL], a restore into a clean home, and `changed=0` on the second run
- [x] 2.2 Start T3 Code from a restored home in a container without its keys. Verify that it knows its project. Done by hand 2026-12-29 with T3 Code 0.1.17 on arm64 and the role's own copy of the database: it starts, creates new keys, and the project is there

## 3. Documentation and checks [LOCAL]

- [x] 3.1 Write `docs/recovery.md`, and link it from `README.md`, `docs/t3code.md` and `docs/troubleshooting.md`. Update `docs/architecture.md`, and S6 in `docs/roadmap.md`; move its criteria to `docs/implementation-plan.md` with AC-SKY-BACKUP
- [x] 3.2 Run `scripts/validate.sh`; verify that it ends with `All local checks passed.` and list skipped checks in the pull request

## 4. Homelab

- [x] 4.1 (homelab#318, opened 2026-12-29) Open an issue there: repository, login, access from the machine's network, pruning, append-only mode, a copy of the server's CA certificate. No address in it. Verify that the work is done before group 5. Done 2027-01-02: server, login, firewall rule and weekly maintenance are live; the machine gets 401 without a login

## 5. On the machine [HW]

- [x] 5.1 Put the settings into the private inventory. Dry run with `--diff`, `--tags backup`, then a full run. Verify that no other service restarted, that no password is in the output, and `changed=0 failed=0` on the last run (AC-ANSIBLE-IDEMPOTENT). Done 2027-01-02: dry run `changed=9`, `--tags backup` `ok=24 changed=11 failed=0`, full run `ok=218 changed=0 failed=0`; no password in any output, the other services kept their start time
- [ ] 5.2 Create the repository, run the job by hand with T3 Code running, and again on the next day by the timer. Record time and size (AC-SKY-BACKUP). Verify that the agent user reaches neither the server nor the credentials. 2027-01-02: the run by hand took 3 seconds: 6145 files, 156 MiB, 20 MiB in the repository. The agent user gets no connection to the server and cannot read the passwords. `forget` on a test snapshot is refused with 403. Still to do: the run of the timer
- [ ] 5.3 Run the job during a stream. Verify that the stream does not get worse
- [ ] 5.4 Restore a thread, an unpushed branch and an uncommitted worktree on a clean Debian 13 virtual machine (AC-SKY-RESTORE). Record whether the thread can be continued. 2027-01-02, first part, on the machine itself in an empty directory: no differences but caches, all six databases pass their integrity check, both Git repositories are sound. Still to do: a clean virtual machine, and continuing a thread
- [ ] 5.5 Block the server for one night. Verify the message in the log and that the next run succeeds
- [ ] 5.6 Rebuild the machine, or a virtual one, from Debian's installer, the playbook and a restore, and record the time (AC-SKY-REBUILD)
