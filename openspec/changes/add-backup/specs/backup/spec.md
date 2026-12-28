# backup Delta

## ADDED Requirements

### Requirement: Daily encrypted backup
When `backup_repository` is set, the machine SHALL send a snapshot of the selected data to that restic repository once a
day, encrypted before it leaves the machine, and SHALL make up for a run it missed while it was off. While the setting is
empty, no job, timer or credential SHALL be on the machine. [LOCAL], [HW] with the real server (AC-SKY-BACKUP)

#### Scenario: A normal day
- **WHEN** the time of the job comes
- **THEN** a new snapshot is in the repository, and the time of the success is recorded

#### Scenario: Not configured
- **WHEN** `backup_repository` is empty and the playbook runs
- **THEN** nothing of the backup is installed, and what an earlier run installed no longer runs and holds no credentials

#### Scenario: Incomplete settings
- **WHEN** `backup_repository` is set without a password, or is not an `https` address of a REST server
- **THEN** the playbook stops before it changes anything of the backup, names the setting, and does not print a password

### Requirement: Agents' work can be restored
A snapshot of an agent host SHALL contain the clones with unpushed branches, the worktrees with uncommitted files, the
threads and settings of T3 Code, and the agents' sessions. Databases SHALL be copied through SQLite while their program
runs, and the copy SHALL be checked. [LOCAL] in a container, [HW] (AC-SKY-RESTORE)

#### Scenario: Restore on a clean machine
- **WHEN** a snapshot is restored on a machine that only has the operating system and a playbook run
- **THEN** an unpushed branch, an uncommitted file and a thread of T3 Code are there, with their owner and modes

#### Scenario: Database in use
- **WHEN** a program writes to its database during the backup
- **THEN** the copy in the snapshot passes SQLite's check and has everything committed before the copy started

#### Scenario: Copy fails
- **WHEN** a database cannot be copied
- **THEN** the other data is saved, and the run is reported as failed

### Requirement: Pairing can be restored
A snapshot of a gaming client SHALL contain Moonlight's configuration with its pairing. [LOCAL] for the selection, [HW]
(AC-SKY-REBUILD)

#### Scenario: New disk
- **WHEN** the configuration is restored after a new installation
- **THEN** Moonlight streams from a paired PC without a PIN

### Requirement: No sign-ins in the backup
A snapshot SHALL NOT contain the agents' logins, T3 Code's keys, GitHub credentials or SSH keys. Paths SHALL be selected
by an allow-list. [LOCAL]

#### Scenario: Marked credentials
- **WHEN** each known credential file holds a marker text and a backup runs
- **THEN** no file in the snapshot contains a marker

### Requirement: Least privilege
The job SHALL run as an account of its own that can read the selected data and cannot change files of the system or of
other users. The agent user SHALL NOT be able to read the backup's credentials. [LOCAL] in a container, [HW]

#### Scenario: Agent looks for the credentials
- **WHEN** the agent user reads the directory of the settings or the environment of the job
- **THEN** it gets neither password

### Requirement: Snapshots are only added
The machine SHALL NOT delete or shorten the history in the repository. [LOCAL]

#### Scenario: Server in append-only mode
- **WHEN** the server refuses to delete
- **THEN** the job works the same

### Requirement: Failure is visible and has no effect on the rest
When the server is unreachable or refuses, the run SHALL fail, be logged and be tried again; gaming, SSH and agents SHALL
NOT be affected. The login over SSH SHALL say when the last success is older than `backup_warn_days` or has never
happened. The job SHALL NOT create a repository. [LOCAL], [HW]

#### Scenario: Server away for days
- **WHEN** no run has succeeded for longer than `backup_warn_days`
- **THEN** the next login names the time of the last success and the document to read

#### Scenario: Repository missing
- **WHEN** the server answers but has no repository
- **THEN** the run fails, creates nothing, and its log names the command that does
