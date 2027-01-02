# Tasks

Groups 2 to 5 are one pull request. Group 1 comes first, because this change edits the same requirements. Every step on
the client starts with a dry run and needs the owner's approval.

## 1. Before the work

- [x] 1.1 [HW] Close `keep-client-awake` (its tasks 2.3 to 2.5) and archive it. Verify that `power-control` in `openspec/specs/` has the requirement "Always on"
- [ ] 1.2 [HW] Close `start-kiosk-without-network` (its tasks 3.2 and 3.3; with a start app the menu opens on the combo) and archive it
- [x] 1.3 Record the owner's decision on the renderer in `trial-drm-renderer` (its task 2.4) and archive it. Both known freezes are part of the evidence: one with each renderer
- [ ] 1.4 Run `openspec validate add-always-on-mode --strict`. Verify that it reports no requirement as missing

## 2. Role `power` [LOCAL]

- [x] 2.1 Replace `power_always_on` with `power_mode` (default `console`) in the defaults, the site settings and `tasks/validate.yml` (decision 8). Verify in the render tests that a wrong value, the former setting, and `always_on` without a start app are refused with a message
- [x] 2.2 Install `moonlightos-session.target` and the udev rule that starts it, only in `always_on` mode; remove both in `console` mode (decisions 1 and 2). Verify both in the render tests, and that every service of the target has `PartOf=` and the maintenance condition
- [x] 2.3 Give `pad-sleep` and `host-sleep` one function for "nobody plays any more" that suspends or ends the session (decision 3). Verify with stand-ins, in both modes: each trigger, the SSH guard, a controller that returns, that a stream of the start app counts as one, and that no helper calls `systemctl suspend` in `always_on` mode
- [x] 2.4 Let a short press of Home start the session in `pad-guide`. Verify that a short press asks for a session, a hold asks for an end and never for a start, and that nothing is asked in `console` mode
- [x] 2.5 Attach the events to the session, add the retries for `sleep`, and let the helper send it from the main process in both modes (decision 5). Verify with a stand-in receiver: one `wake` and one `sleep` per session, retries of at most 10 s, one attempt while the system shuts down, nothing after maintenance mode, and no unit for boot, resume or suspend in `always_on` mode
- [x] 2.6 Attach the sound to the session and set the boot sound off in the site settings. Verify the rendered units, and that a power-off during a session plays it once
- [x] 2.7 Add the power button to the logind drop-in (decision 7). Verify the rendered file, and that `console` mode has none

## 3. Role `kiosk` [LOCAL]

- [x] 3.1 Clear the screen after a session and let `kiosk-console` give up after `kiosk_start_host_limit_sec` (decision 4). Verify with stand-ins: the screen is cleared but not in maintenance mode or before a waiting session, the limit ends the session, the open menu does not, `0` waits on, and `console` mode ignores the limit
- [x] 3.2 Attach the console's unit to the session in `always_on` mode, and add the one-shot service that clears the screen. Verify the units of both modes in the render tests
- [x] 3.3 Make the handlers restart the console only during a session, and stop a console that runs without one (decision 6). Verify in the render tests that no task or handler starts the session or the console in `always_on` mode
- [x] 3.4 Adapt `moonlightos-maintenance` and `moonlightos-pair`: both end the session first and lead to idle. Let `moonlightos-diag` print the mode and whether a session is active. Verify with stand-ins

## 4. The whole [LOCAL]

- [x] 4.1 Run the units in a Debian 13 container with systemd and stand-ins for Moonlight and the receiver. Verify the table in the design's context, a boot without a session, a reboot and a power-off during one, no packet to the PC between sessions, and the switch from the stopgap to `always_on` and to `console` (`ansible/tests/session-container/run.sh`)

## 5. Documentation and checks [LOCAL]

- [x] 5.1 Update `docs/home-assistant.md` (when the events come), `docs/troubleshooting.md` (no session starts, a session does not end, login without a picture), `docs/architecture.md`, `docs/agent-host.md`, `README.md` and `openspec/config.yaml`. Verify with `git grep power_always_on` that only the archive, the check and its message name it
- [x] 5.2 Move the AC-SKY-* criteria of S2 to `docs/implementation-plan.md` with their checks, and update S2 in `docs/roadmap.md`
- [x] 5.3 Run `scripts/validate.sh`; verify that it ends with `All local checks passed.` and list skipped checks in the pull request

## 6. On the client [HW]

- [x] 6.1 Dry run with `--diff`, `--tags kiosk,power`, then a full run. Verify that the machine is in idle afterwards, that T3 Code did not restart, and `changed=0 failed=0` on the last run (AC-ANSIBLE-IDEMPOTENT). Done 2027-01-02: dry run of everything `changed=33`, only in `kiosk`, `power` and `agent_host`; full run `ok=221 changed=41 failed=0`, second run `ok=203 changed=0 failed=0`. The journal says "No gaming session: the screen is off", the output is off, and T3 Code kept its process. Once, while the old event unit was stopped, it logged an unknown option `--unless-reboot` and sent no event; the unit is gone now
- [ ] 6.2 Reboot with the controller off. Verify that the receiver reports its "off" ID from the start, that no session starts, and that the TV and the PC stay off (AC-SKY-BOOT-QUIET). Repeat with the controller on: a session starts
- [ ] 6.3 End and start a session five times. Verify that the TV shows the picture at 4K60 with sound each time after the output was off. If not, use a black picture in idle and record why. 2027-01-02: three starts so far, each with 4K60, picture and sound. Open bug: after the second session the output was on again although idle had switched it off. Any program that closes the graphics card makes the kernel do that; which one it was is not known yet
- [ ] 6.4 Start a session with the TV in standby and the PC asleep for at least 30 minutes. Verify the chain, and that the time is no longer than after a wake from suspend: 19 s until the PC answers (HW-26) (AC-SKY-SESSION-START)
- [ ] 6.5 End a session in each of the three ways, with an SSH login open. Verify one `sleep` event each, that the TV and the PC follow, and that the login stays (AC-SKY-SESSION-END, AC-SKY-SSH-GUARD). After "Sleep" on the PC, start again with a short press of Home. 2027-01-02: a Home hold ended the session in the second the controller went off, and "Sleep" on the PC 11 s after the stream was lost, one `sleep` event each; a short press of Home started a session. Open: the controller off without a hold, and the SSH login
- [ ] 6.6 Leave the machine in idle for an hour. Verify in the journal and with a packet capture that nothing went to the PC or the TV, and that both stayed off (AC-SKY-IDLE)
- [ ] 6.7 Start a session with the PC unplugged. Verify that it ends after the limit
- [ ] 6.8 Set the firmware to switch on after a power failure, then cut the power in idle and restore it. Verify that the machine boots by itself and stays quiet (AC-SKY-POWER-LOSS)
- [ ] 6.9 Switch the TV off with its remote during a session. Record whether the machine can see it (connector state, EDID, CEC), as a basis for a later change
- [ ] 6.10 Set `power_mode: console` for one evening. Verify the wake with the controller, a Home hold, "Sleep" on the PC and the events, then set it back (AC-SKY-CONSOLE-MODE)

## 7. Afterwards [HW]

- [ ] 7.1 After seven days of normal use, verify that the machine never suspended and that `last -x` shows no unplanned end (AC-SKY-UPTIME)
