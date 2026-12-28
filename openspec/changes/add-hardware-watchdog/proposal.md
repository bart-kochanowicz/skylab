# Proposal

## Why

On 2026-12-26 the machine froze while it was idle and stayed unreachable until someone reset it by hand more than
a day later. It was the second hard freeze. The cause is not known, and the temporary diagnostics that reboot after
a kernel lockup did not react. The machine has a hardware watchdog that can reset it in this case, but nothing uses
it.

This does not prevent a freeze. It turns an outage that needs a person into one of a few minutes.

## What Changes

- **Hardware watchdog on.** The system manager reports to the watchdog chip. When the reports stop, the chip resets
  the machine. New setting `base_watchdog_sec` in the role `base`: 120 seconds by default, `0` turns it off.
- **Resets stay visible.** A machine that recovers by itself hides its freezes. A login over SSH therefore says when
  the previous run ended without a shutdown.
- **Documentation**: how to tell a freeze from a normal reboot, what to read afterwards, how to turn it off.
- Two texts that say "nothing reboots by itself" are corrected: they are about updates only.

Phase: taken out of S2 of `docs/roadmap.md`, where it was planned as one of several items. The rest of S2 stays there.

### Out of scope

- **Finding or fixing the cause of the freezes.** Next steps if they continue: limit the processor's deep power
  saving states, test the memory. The temporary diagnostics stay on the machine until then.
- **A quiet reboot.** Every boot switches on the TV and wakes the gaming PC today, so a reset at night does too. S2
  changes that (AC-SKY-BOOT-QUIET).
- Switching on after a power cut (S2, AC-SKY-POWER-LOSS).
- Restarting single services, and alerts outside the machine (S7).
- The watchdog of another machine (S9).

### [HW] checks

AC-SKY-WATCHDOG: a forced kernel hang ends in a reset, and SSH answers again without anyone touching the machine.
Also: applying the change does not restart the kiosk, the second run reports `changed=0`, a normal reboot still
works, and two weeks pass without a reset of a healthy machine. The forced hang needs someone at home, in case
the reset does not come.

## Capabilities

### New Capabilities

- `hang-recovery`: the machine resets itself when the system hangs, and says afterwards that it happened.

### Modified Capabilities

None.

## Impact

- Role `base`: one setting with a check, one systemd drop-in, one login message, the package `wtmpdb`. It applies to
  every Skylab host.
- `ansible/roles/base/tasks/updates.yml` and `docs/agent-host.md`: the corrected texts.
- `docs/troubleshooting.md`, `docs/implementation-plan.md` (AC-SKY-WATCHDOG), `docs/roadmap.md` (S2 without the
  watchdog), `README.md`.
- A reset is like a power cut: a stream, an agent's running task and unsaved data are lost. The same is true of the
  manual reset today.
- Homelab: no change.
