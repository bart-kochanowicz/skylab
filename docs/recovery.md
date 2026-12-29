# Backup and recovery

Once a day Skylab sends an encrypted snapshot to the homelab's backup server, with
[restic](https://restic.readthedocs.io/). This page is for the person who sets it up, and for the day something is lost.

| What happened | Go to |
| --- | --- |
| A file, a branch or a thread is gone | [Getting data back](#getting-data-back) |
| T3 Code does not start after an update | [`t3code.md`](t3code.md#updating) first; without its copy, [getting data back](#getting-data-back) |
| A change to this repository broke the machine | [A bad change](#a-bad-change) |
| The machine does not boot, the disk is dead, or there is a new machine | [Rebuilding the machine](#rebuilding-the-machine) |
| The login says that the last backup is old | [A backup fails](#a-backup-fails) |

## What is saved

| Saved | Not saved |
| --- | --- |
| The agents' clones in `~/src` and T3 Code's worktrees, with unpushed branches and uncommitted files | `node_modules`, `.venv`, `.terraform`, `__pycache__`, directories marked as caches |
| T3 Code's threads and settings, the sessions and settings of Claude Code, Codex and OpenCode | **Every sign-in:** GitHub, Claude, Codex, OpenCode, SSH keys, T3 Code's own keys |
| Moonlight's configuration with the pairing | The system itself: this repository and the private inventory make it again |

- The lists are `backup_*` in `ansible/inventory/group_vars/`. A new tool's data is not saved until it is listed there.
- A secret that somebody puts into a clone (`.env`) or into a tool's settings **is** saved, encrypted.
- Three things are only on the laptop and have to be kept elsewhere too: `ansible/inventory/hosts.yml`,
  `ansible/inventory/host_vars/`, and in it `backup_password`. **Without that password nobody can read the backup.**

## Setting it up

The homelab provides a repository, a login and access through its firewall.

1. Create two passwords, for example with `openssl rand -hex 24`. Put both into a password manager.
2. Give the login's password to the homelab, and put everything into `ansible/inventory/host_vars/<host>.yml`, which Git
   ignores:

   ```yaml
   backup_repository: rest:https://backup.example.com:8000/skylab/
   backup_http_user: skylab
   backup_http_password: "..."      # the login at the server
   backup_password: "..."           # encrypts the snapshots
   backup_ca_certificate: |         # only if the server has its own CA
     -----BEGIN CERTIFICATE-----
     ...
     -----END CERTIFICATE-----
   ```

3. Run the playbook with `--check --diff`, then with `--tags backup`.
4. On the machine, create the repository and make the first backup:

   ```sh
   sudo skylab-restic init
   sudo systemctl start skylab-backup     # waits until it is done
   sudo journalctl -u skylab-backup -n 20
   ```

5. [Test a restore](#testing-a-restore). A backup that nobody has restored is a hope.

An empty `backup_repository` turns it off and removes the passwords from the machine. The snapshots stay on the server.

## Everyday commands

| You want to… | Command |
| --- | --- |
| See the snapshots | `sudo skylab-restic snapshots` |
| See when the next one is due | `systemctl list-timers skylab-backup` |
| Make one now | `sudo systemctl start skylab-backup` |
| Find a file in all snapshots | `sudo skylab-restic find <name>` |

`skylab-restic` is restic with the settings of this machine. The machine itself never deletes snapshots, and the
server would refuse. The homelab prunes there: every snapshot of the last 30 days stays, then one a month.

## Getting data back

Always restore into a new directory, then move files as their owner. Never restore over the running system as root:
agents can place links that lead elsewhere.

```sh
sudo skylab-restic snapshots                                     # note the ID of the right day
sudo skylab-restic restore <ID> --target /var/tmp/restore        # everything, or a part of it:
sudo skylab-restic restore <ID> --target /var/tmp/restore --include /home/agent/src/<repository>
sudo chmod 755 /var/tmp/restore      # lets the owners reach their files; the homes inside stay private
```

**A file or a branch:** as the agent user, copy it from `/var/tmp/restore/home/agent/...`. For a branch, fetch it into the
clone: `git -C ~/src/<repository> fetch /var/tmp/restore/home/agent/src/<repository> <branch>:<branch>`.

**T3 Code's threads.** The databases are in a directory of their own, because they are saved as checked copies. This
replaces all threads by those of the snapshot. As the agent user:

```sh
r=/var/tmp/restore
systemctl --user stop t3code
mv ~/.t3/userdata ~/.t3/userdata-replaced
cp -a "$r/home/agent/.t3/userdata" ~/.t3/
cp -a "$r/var/lib/skylab-backup-databases/.t3/userdata/." ~/.t3/userdata/
cp -a ~/.t3/userdata-replaced/secrets ~/.t3/userdata/     # keeps the laptop paired
systemctl --user start t3code
```

**Moonlight's pairing:**

```sh
sudo moonlightos-maintenance on
sudo cp -a "/var/tmp/restore/home/moonlight/.config/Moonlight Game Streaming Project/." \
           "/home/moonlight/.config/Moonlight Game Streaming Project/"
sudo chown -R moonlight: "/home/moonlight/.config/Moonlight Game Streaming Project"
sudo moonlightos-maintenance off
```

Remove `/var/tmp/restore` afterwards: `sudo rm -r /var/tmp/restore`.

## A bad change

The playbook makes the machine what the repository says, so go back there:

```sh
git switch --detach <the last good commit>
cd ansible && ansible-playbook site.yml --ask-become-pass
```

Then revert the change in a pull request and run the playbook from `main` again. A role does not remove what a newer
version of it has added; its document says how to remove it. If SSH is lost, wait five minutes:
[SSH changes undo themselves](agent-host.md#ssh-changes-and-lock-outs).

If the machine boots but shows no picture or no login, use the rescue entry:
[`troubleshooting.md`](troubleshooting.md#9-boot-screen-grub-menu-and-rescue).

## Rebuilding the machine

For a dead disk, a system beyond repair, or other hardware. You need the private inventory, the password of the
repository, and a USB stick with Debian 13.

1. Install Debian and prepare the login as in the [README](../README.md#setting-it-up), with the same administrator's
   name. On other hardware the network card is a new one: the homelab has to change the address reservation.
2. The laptop refuses the machine's new SSH key: `ssh-keygen -R <address>`.
3. Run the playbook, twice. On other hardware check the settings of picture and sound first.
4. **Restore before the next backup is due**, or choose the snapshot by its date: a backup of the empty machine
   would be the latest one.
   `sudo skylab-restic restore <ID> --target /var/tmp/restore && sudo chmod 755 /var/tmp/restore`
5. As the agent user, put everything back:

   ```sh
   r=/var/tmp/restore
   systemctl --user stop t3code
   rm -rf ~/.t3/userdata ~/.codex/*.sqlite*      # the empty ones of the new installation
   cp -a "$r/home/agent/." ~/
   cp -a "$r/var/lib/skylab-backup-databases/." ~/ && rm ~/complete
   systemctl --user start t3code
   ```

6. Restore [Moonlight's pairing](#getting-data-back).
7. Sign the agents in again and connect the laptop: [`t3code.md`](t3code.md#2-sign-ins). The clones are already there.
8. Install what a build makes again (`node_modules`, `.venv`) in the clones you need.

## Testing a restore

Twice a year, and after a change to the lists of paths. On a clean Debian 13 virtual machine that may reach the server:
steps 3 to 5 above with a copy of the private inventory, the host only in the group `agent_hosts`, and **the timer
stopped** (`sudo systemctl disable --now skylab-backup.timer`), so that the copy does not add snapshots. Then look for:

- a thread in T3 Code, and whether it can be continued,
- an unpushed branch: `git -C ~/src/<repository> log --branches --not --remotes --oneline`,
- an uncommitted file in a worktree.

Delete the virtual machine afterwards: it holds the passwords.

## A backup fails

```sh
sudo journalctl -u skylab-backup -u skylab-backup-databases --since -2days
```

| The log says | What to do |
| --- | --- |
| `There is no repository` | At the first setup: `sudo skylab-restic init`. Later: **stop and ask why it is gone** before creating a new one |
| `another password` | Compare `backup_password` with the password manager |
| `Some files could not be read` | Usually an agent removed files during the run. If it repeats, the log names the files |
| `The databases were not copied` | The line above names the database. The rest was saved |
| Connection refused, timeout | The server, the firewall or the network of the homelab |
| `unable to create lock` or an error 4xx/5xx | The server refuses: its log says why. It may be full |

A failed run is tried twice more, a quarter of an hour apart, and again the next night. On Sundays from 07:00 the server
is closed for a while: it checks and prunes, and must not find a backup at work. After three tries by hand systemd refuses
another one: `sudo systemctl reset-failed skylab-backup`.
