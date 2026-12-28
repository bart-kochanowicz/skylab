# Design

See [`proposal.md`](proposal.md) for the motivation. This change builds decisions D3 and D4 of
`evolve-moonlightos-into-skylab` (archived 2026-12-23), which left the form of the session open.

## Context

How the console works today, from the code:

- `kiosk-console` decides what the TV shows: `loading`, `stream` or `menu`. It has no state in which nothing runs. In
  `loading` it wakes the PC every 5 s without a limit.
- `pad-sleep` and `host-sleep` are the only two places that call `systemctl suspend`. Events, sounds and the console
  attach to systemd's sleep targets.
- `power_always_on` masks those targets and removes the triggers. Nothing replaces them.
- The receiver reports one USB ID while the controller is on and another while it is off. udev already uses the
  first one: "gone" starts `pad-sleep`, "input device added" starts `pad-guide`.

Checked for this design on 2026-12-28 with systemd 257 (Debian 13) in a container:

| Question | Result |
| --- | --- |
| Starting a session that is already active | nothing happens, no second event |
| Ending it while `wake` is still retried | the retries stop, then `sleep` is sent |
| Starting it again while `sleep` is being sent | `wake` waits until `sleep` is done, so the order holds |
| Starting it again after its console died | the console starts, no second `wake` |
| `ConditionPathExists=` on the target alone | **not enough:** the target is skipped, its services start anyway |
| `systemctl start` from the sandbox of `pad-guide` | works |

## Goals / Non-Goals

**Goals:**

- One place that means "somebody plays", which the console, events, sounds and later S5 attach to.
- `console` mode keeps its code paths. Only what comes after an end differs.
- Between sessions nothing of the gaming side runs, so there is nothing that could wake the PC by mistake.

**Non-Goals:**

- A daemon of our own that tracks states. systemd does that.
- Support for `always_on` without a start app. No machine needs it, and it would double the cases to test.

## Decisions

### 1. The session is a systemd target

`moonlightos-session.target` is active while somebody plays. Its services have `PartOf=` and
`WantedBy=` that target:

| Service | At the start | At the end |
| --- | --- | --- |
| `moonlightos-console` | loading screen, then the start app | stops the kiosk and Plymouth, switches the picture off |
| `moonlightos-power-events` | TV packet, `wake` | `sleep` |
| `moonlightos-session-sound` | sound | sound |
| `moonlightos-host-sleep` | watches the stream | stops |

Idle is the absence of all that: the target is inactive. "One event per session", "a newer event cancels an older
one" and "a late `sleep` never follows a newer `wake`" follow from systemd's rules (table above) instead of code.

Every one of these services carries `ConditionPathExists=!/etc/moonlightos/maintenance` itself, because the
condition on the target does not hold them back. A render test checks that no service of the target lacks it.

- Rejected: an `idle` state inside `kiosk-console`, as the roadmap sketched. The supervisor would have to watch
  for the controller, and tell events and sounds about every transition. A bug there could wake the PC at night; a
  process that does not run cannot.
- Rejected: reusing the sleep targets without a real suspend. Other software attaches to them and would act as if
  the machine slept.

### 2. Start: the controller is on

udev starts the target when the USB ID of a switched-on controller appears. A short press of Home does the same
through `pad-guide`, which already watches that button: it covers the case that the PC was put to sleep and the
controller stayed on. During a session a short press changes nothing, because the target is already active. It also brings the console back
after it gave up with a login prompt.

At a boot with the controller already on, the ID appears as well and a session starts. That is wanted: somebody is
holding a controller, for instance after a reset during a game. A boot with the controller off stays quiet. This
needs the receiver to report the "off" ID at boot, which task 6.2 checks before anything else.

- Rejected: always staying idle after a boot. It would need a special case to tell an "add" at boot from a later one,
  only to ignore someone who wants to play.
- Rejected: any button starts a session. Moonlight, the menu and other tools use the buttons too.

### 3. End: the same triggers, one seam

`pad-sleep` and `host-sleep` get one function "nobody plays any more". It reads the mode from
`/etc/moonlightos/power.conf` and either suspends or stops the target.

| | `console` | `always_on` |
| --- | --- | --- |
| Home held, controller goes off | suspend | end the session |
| Controller off for `power_pad_sleep_grace_sec`, no stream | suspend | end the session |
| PC silent for `power_host_sleep_wait_sec` after a lost stream | suspend | end the session |
| An SSH login | blocks all three | does not matter |
| Maintenance mode | blocks all three | there is no session |
| Afterwards | the countdown runs again after a resume | the helper ends |

`power_pad_sleep_enabled`, `power_guide_sleep_enabled` and `power_host_sleep_enabled` apply again in both modes. They
keep their names: renaming them would touch the inventory for no new behaviour.

Stopping the target is requested with `--no-block`, since `host-sleep` and the console belong to it.

### 4. The console ends cleanly and gives up waiting

- On `SIGTERM`, `kiosk-console` stops the kiosk, quits Plymouth and switches the picture off. If the whole system is
  shutting down it only exits.
- `kiosk_start_host_limit_sec: 600` limits one wait on the loading screen. Then the console ends the session. `0` means
  no limit. In `console` mode the setting has no effect: the wait there ends with the controller's grace period.
- At boot in `always_on` mode, a small one-shot service quits the boot logo and switches the picture off.
- `kiosk_start_on_wake` decides between start app and menu at the start of a session. `kiosk_start_on_boot` only
  means something in `console` mode.

Switching the picture off means blanking the text console with the display's power saving on. **This is the least
certain part:** the TV is connected through an adapter with a corrected EDID, and it is not known how it reacts
when the signal comes back at 4K60. Task 6.3 tests it first. If it fails, idle shows a black picture instead, which
the requirement allows. On an OLED that is close to off, and Home Assistant switches the TV off anyway.

### 5. Events and sounds

- `always_on` installs `moonlightos-power-events.service` as part of the session and not the units for resume and
  suspend. Nothing is sent at boot or in idle.
- `sleep` no longer competes with a suspend, so it is retried for up to 10 s. A new session waits for that at most.
  While the system shuts down it gets a single attempt, as today.
- A reboot or power-off during a session ends the session and sends `sleep`, also on a reboot: after it nobody
  plays, and the TV would stay on without a picture.
- A session ended by maintenance mode sends no `sleep`: somebody may want to read the login prompt on the TV.
- `power_sound_on_wake` and `power_sound_on_sleep` mean start and end of a session. `power_sound_on_boot` and
  `power_sound_on_poweroff` keep their meaning; the site setting for boot becomes `false`, so that a reboot at night
  is silent. A power-off during a session plays the sound once.

### 6. The playbook never starts a session

Handlers restart the console only if a session is active. The first run after the switch stops a console that runs
without a session, so the machine ends in idle. `moonlightos-maintenance off` and the end of `moonlightos-pair` also
lead to idle, not to the loading screen.

### 7. Suspend stays masked, the power button is ignored

The stopgap's masked sleep targets worked on the machine (`CanSuspend` reports `no`), so they stay. D3 suggested
`AllowSuspend=no`; it does the same with one more file, and masking also stops anything that is wanted by those
targets.

`HandlePowerKey=ignore` joins the logind drop-in. A clean power-off is a command over SSH.

- Rejected: a long press as a clean power-off. Firmware usually cuts the power after about the same time, so the two
  would race.
- Rejected: the button starts a session. It is easy to press by accident, and the controller already does it.

### 8. One setting replaces the stopgap

`power_mode` replaces `power_always_on` rather than joining it: two settings could contradict each other. The role
refuses the old name, so an inventory that still has it cannot silently fall back to a sleeping machine.

`always_on` requires a start host and a start app, and the role says so.

## Risks / Trade-offs

- **The best-tested part of the console changes.** → `console` stays the role's default and keeps its units. Render
  and helper tests run for both modes. AC-SKY-CONSOLE-MODE repeats the main checks on the machine.
- **The controller is on but no session starts**, for instance because udev missed the event. → A short press of
  Home. Every start and refusal is in the journal.
- **A stream with the controller off runs without end** and keeps the PC awake. → As today in both modes. The change
  records whether the TV's state can be seen, as a basis for deciding.
- **The watchdog resets the machine during a session.** No `sleep` is sent, so the TV stays on without a picture until
  someone acts. → Rare, and the next session or the TV's own timer ends it.
- **Ten minutes are too short for a PC that needs longer.** → It answered 18 s to 19 s after a wake so far (HW-26,
  HW-27). The limit is a setting.
- **Home Assistant is down.** The TV's packet and the PC's wake come from the machine itself, so playing works. The
  TV's input and switching off do not.

## Migration Plan

1. Archive `keep-client-awake` and `start-kiosk-without-network`, decide `trial-drm-renderer`.
2. Merge the role with the site setting `power_mode: always_on`. Nothing changes until the playbook runs.
3. With the owner at home: dry run, `--tags kiosk,power`, full run, then the checks of group 6.
4. Rollback: `power_mode: console`, the same tags. No data is involved.

## Open Questions

None blocks the work. The proposal takes the first option; the owner can choose otherwise before it is built.

| Question | Proposed | Alternative |
| --- | --- | --- |
| A stream keeps running with the controller off | no limit, as today | end it after some hours |
| How long the loading screen waits for the PC | 10 minutes | shorter, or without a limit |
| A short press of the power button | nothing | clean power-off, as today |
