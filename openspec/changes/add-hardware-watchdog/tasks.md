# Tasks

One pull request for groups 1 and 2. Every step on the client starts with a dry run and needs the owner's approval.

## 1. Role `base` [LOCAL]

- [x] 1.1 Add `base_watchdog_sec: 120` to the role defaults, with a check in `tasks/validate.yml` for `0` or 30 to 600 (decision 2). Verify in `ansible/tests/render-platform.yml` that 5, 601 and text are refused, and that 0 and the default pass
- [x] 1.2 Add the systemd drop-in and a handler that reloads systemd (decision 1). Verify in the render test that it holds the configured time, and `off` for 0
- [x] 1.3 Read the state of the watchdog after the handler ran: fail if a device exists and its state does not match the setting (`active` for a time, `inactive` for 0), print the note if there is none (decision 3). Verify both mismatches in the render test, and that these tasks report no change and are skipped in a dry run
- [x] 1.4 Add `wtmpdb` to the base packages and the login message (decision 4). Verify with an offline test, called by `scripts/validate.sh`, that a stand-in for `last` with a crash produces the message, and that a planned reboot, a first boot and a missing `last` do not
- [x] 1.5 Correct "nothing reboots by itself" in the message about updates and in `docs/agent-host.md`. Verify that `git grep` finds no other place

## 2. Documentation and checks [LOCAL]

- [x] 2.1 Add a section to `docs/troubleshooting.md`: how to recognise a freeze, what to read after it (`last -x`, the end of the previous boot's journal), how to turn the watchdog off with and without Ansible, and the open question about suspend. Verify every read-only command on the client
- [x] 2.2 Add AC-SKY-WATCHDOG to `docs/implementation-plan.md`, move it out of S2 in `docs/roadmap.md`, and mention the setting in `README.md`. Verify that nothing else of S2 reads as available
- [x] 2.3 Run `openspec validate add-hardware-watchdog --strict` and `scripts/validate.sh`; verify that the script ends with `All local checks passed.` and list skipped checks in the pull request

## 3. On the client [HW]

- [x] 3.1 Dry run with `--diff`, then `--tags base`, then a full run. Verify that the watchdog is active with 120 seconds, that the kiosk, the console and T3 Code did not restart, and `changed=0 failed=0` on the last run (AC-ANSIBLE-IDEMPOTENT). Done 2026-12-28: dry run `changed=4`, `--tags base` `ok=28 changed=4 failed=0`, full run `ok=175 changed=0 failed=0`; state `active`, 120 seconds; the processes of the kiosk, the console and T3 Code kept their start times
- [ ] 3.2 Set `base_watchdog_sec: 0` for one run with `--tags base`, then remove it again. Verify that both runs succeed, and that the watchdog is inactive after the first and active after the second, without a reboot
- [x] 3.3 Reboot normally. Verify that SSH, the console, T3 Code and the agents' network rules are back, that the watchdog is active, and that the login says nothing about an unplanned end. Done 2027-01-02: all of them back within a minute, state `active`, 120 seconds, no message

## 4. With someone at home [HW]

- [ ] 4.1 With no stream and no agent task running, set `kernel.panic=0` until the next boot, write everything to disk, and force the hang (decision 5). Verify that the machine comes back without being touched, that SSH answers within ten minutes, and that the login names the unplanned end (AC-SKY-WATCHDOG). Record the time
- [ ] 4.2 Boot once with `systemd.watchdog_sec=off` added in GRUB. Verify that the watchdog is inactive, and active again after the next normal boot
- [ ] 4.3 Switch the machine off with `systemctl poweroff`. Verify that it stays off for ten minutes

## 5. Afterwards [HW]

- [ ] 5.1 Two weeks after 4.1, read `last -x`. Verify that no healthy machine was reset. For every unplanned end, record the end of that journal and how long the machine was away
      - Before 4.1, two freezes with the watchdog active, and it reset the machine in neither: 2026-12-29 02:34 (found 07:24) and 2026-12-30 12:59 (found 2027-01-02 13:57, power LED on). Both journals end in the middle of normal entries on an idle machine. A trial by hand with the kernel parameter `i915.enable_dc=0` began 2027-01-02 14:07 and ended in a third freeze at 15:08, during a stream, again without a reset. From 15:41 `intel_idle.max_cstate=1` was set as well, and a fourth freeze came the same evening, between 21:50:43 and 21:51:13, again during a stream. The last values before it show 46 to 56 °C and 6 GiB of free memory. Limiting the idle states this way does not prevent the freeze. That does not rule them out, because C1 stays allowed. A memory test is next, and 4.1 to 4.3 wait until the cause is known
      - 2027-01-02, after that freeze: `timeleft` of the watchdog stayed at 120 for 78 seconds, 26 reads, while its state was `active`. systemd resets it every 60 seconds, so it should fall to about 60 in between. Either the chip's timer does not count, which would explain the missing resets, or the driver reads it wrongly. Only the forced hang of 4.1 can tell
