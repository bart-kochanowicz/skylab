# Proposal

## Why

The machine must stay up around the clock, but the console was built around suspend and resume. Since 2026-12-23
`power_always_on` keeps it awake by switching every way of going to sleep off, and with them the only ways a
gaming session ends. So every boot switches on the TV and the gaming PC, also a reset by the watchdog at night; a
PC that is put to sleep is woken again; and neither Home nor switching the controller off ends anything.

The gaming session needs a start and an end of its own, apart from the operating system's.

## What Changes

- **Power mode.** `power_mode: console | always_on` in the role `power`. `console`, the default, is the behaviour
  from before the stopgap. The site setting becomes `always_on`.
- **BREAKING (inventory):** `power_always_on` is gone. The playbook stops with a message if it is still set.
- **A gaming session that comes and goes** in `always_on`:
  - *Start:* the controller is switched on, or Home is pressed briefly while the controller is on.
  - *End:* Home is held until the controller goes off, the controller stays off for the grace period with no
    stream running, or the PC goes silent during a stream. The same triggers as in `console` mode, where they
    suspend the machine.
  - *In between:* nothing runs for the gaming side. No picture, no packet to the PC or the TV, no event.
- **The home follows the session.** `wake`, the TV's packet and the "on" sound come at the start of a session,
  `sleep` and the "off" sound at its end. A boot in `always_on` mode sends nothing. Same webhook, same values.
- **An SSH login no longer blocks Home** in `always_on` mode: ending a session does not disconnect anyone.
- **The loading screen gives up** after `kiosk_start_host_limit_sec` (10 minutes) without an answer from the PC and
  ends the session. Today it wakes the PC every 5 s without end. `always_on` mode only.
- **The power button does nothing** in `always_on` mode, so one press cannot end every agent's work. Holding it
  still cuts the power in firmware.
- Suspend stays refused, as with the stopgap.

Phase: S2 of `docs/roadmap.md`. Its watchdog has its own change already (`add-hardware-watchdog`).

### Out of scope

- Ending a session because the TV was switched off. The change only measures whether the machine can notice it.
- Ending a stream that keeps running with the controller off. It goes on in both modes, as today.
- CPU and memory priorities while playing (S5). They can attach to the session later.
- A configurable destination for the TV's packet (S8), new event names, any change in the homelab.
- The cause of the hard freezes.

### [HW] checks

From the roadmap: AC-SKY-UPTIME, AC-SKY-SESSION-START, AC-SKY-SESSION-END, AC-SKY-IDLE, AC-SKY-BOOT-QUIET,
AC-SKY-SSH-GUARD, AC-SKY-POWER-LOSS and AC-SKY-CONSOLE-MODE. They need someone at home with the TV, the controller
and the PC. AC-SKY-UPTIME takes a week of normal use.

## Capabilities

### New Capabilities

- `gaming-session`: when a gaming session starts and ends on a machine that never sleeps, and what the machine does
  between sessions.

### Modified Capabilities

- `power-control`: "Always on" becomes the power mode; the three sleep triggers suspend in `console` mode.
- `power-events`: in `always_on` mode the events and the TV's packet belong to the session, not to boot and suspend.
- `power-sounds`: the same for the sounds.
- `kiosk-session`: what the TV shows after a boot depends on the mode; the start app starts with the session.

## Impact

- Role `power`: the setting, the session's systemd target, its triggers, events and sounds; the helpers `pad-sleep`,
  `pad-guide`, `host-sleep` and `power-notify`.
- Role `kiosk`: `kiosk-console` (an end, a limit), its unit, the handlers, `moonlightos-maintenance`,
  `moonlightos-pair` and `moonlightos-diag`.
- `ansible/inventory/group_vars/moonlight_clients.yml`, the render and helper tests, `docs/`, `README.md`.
- **Order:** `keep-client-awake` and `start-kiosk-without-network` change requirements that this change changes
  again, so they are archived first. `trial-drm-renderer` gets its decision first, as the roadmap asks.
- Going back is `power_mode: console` and one playbook run. The machine then sleeps again when nobody plays, and
  agents stop.
- Homelab: nothing to do. Its automation receives the same two events, now also while the machine stays reachable.
