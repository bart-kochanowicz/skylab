# Design

See [`proposal.md`](proposal.md) for the motivation.

## Context

What the logs show, read on 2026-12-27:

| | Freeze of 2026-12-26 |
| --- | --- |
| Last entry | 09:11:02, one of the diagnostics' samples, written every 10 s |
| State | load 0, 41 °C, 6.4 GB of memory free, GPU at its lowest clock |
| Kernel | no message, nothing in `pstore` |
| Updates | the last ones 26 hours before |
| Lockup detectors | on, with a reboot 10 s after a panic. They did not react |

The first freeze, on 2026-12-08, came during a stream. Load, heat and the renderer therefore do not explain both.
`last -x` lists five runs since 2026-12-08 that ended without a shutdown. Some were resets or power cuts during
tests; how many were freezes is not known.

What the machine has:

- The Intel chipset's watchdog. The driver `iTCO_wdt` is loaded, `/dev/watchdog0` exists, its state is `inactive`.
- systemd 257 with `RuntimeWatchdogSec=0`. During the last phase of a reboot systemd already uses a watchdog of
  ten minutes, its default.

## Goals / Non-Goals

**Goals:**

- Recovery that works when no code of the operating system runs any more.
- No new service to maintain.

**Non-Goals:**

- Noticing that one service, the network or the picture is dead while the system runs. systemd restarts services
  already.

## Decisions

### 1. systemd reports to the watchdog, not a separate daemon

A drop-in in `/etc/systemd/system.conf.d/` sets `RuntimeWatchdogSec=`. PID 1 then reports at least once in half that
time. If PID 1 itself crashes or blocks, the reports stop as well, which is wanted. The setting is read again at
`systemctl daemon-reload` (checked in the source of v257), so neither a reboot nor a restart of the kiosk is needed.

- Rejected: Debian's `watchdog` daemon. It can also test load, memory and the network, but each test is another
  way to reset a healthy machine, for instance during an outage of the router.
- Rejected: more kernel detectors (`hung_task_panic` and similar). They need a kernel that still runs, and the
  existing ones did not react.
- Rejected: a switched socket controlled by Home Assistant. It needs hardware and a check from outside, and it can
  cut the power of a healthy machine. It remains the next option if the chip does not catch these freezes.

### 2. 120 seconds

A false reset costs a stream or an agent's task. A slower real one costs a minute or two after an outage that
otherwise lasts until someone comes. So the time is long: PID 1 may be stuck for at least 60 seconds before
anything happens. systemd's documentation gives no recommendation.

The chip may count down twice before it resets, depending on the firmware (comments in the driver, Linux 6.12). The
reset is therefore expected 1 to 4 minutes after the hang, and the check on the machine measures it.

The role accepts 30 to 600 seconds. This chip's limit is 613.

### 3. Verify the device, not only the file

`These settings have no effect if a hardware watchdog is not available`, says systemd's manual: a drop-in alone can
look right and do nothing. After applying it the role reads `/sys/class/watchdog/watchdog0/state` and fails if it is
not `active`, or, with the setting at `0`, not `inactive`. A host without the device gets a note instead, because an agents-only virtual machine is a supported
host (AC-SKY-PROFILE).

### 4. Show unplanned ends with `last -x`

Debian's `wtmpdb` already records every boot and shutdown, and `last -x reboot` marks a run without a shutdown as
`crash`. The login message reads that. It cannot tell a reset by the watchdog from a power cut or the power button:
the driver does not report the reason. The message says so.

- Rejected: an own marker file with a service that writes and removes it. It repeats what `wtmpdb` does.
- Rejected: journald's note "uncleanly shut down". It disappears when the journal is rotated.

### 5. Force the hang with a panic that does not reboot

`echo c > /proc/sysrq-trigger` stops the kernel. The temporary diagnostics set `kernel.panic=10`, so the kernel would
reboot by itself and the test would prove nothing. The test therefore sets `kernel.panic=0` first, until the next boot
only. A reset after that can only come from the chip.

## Risks / Trade-offs

- [The real freeze also stops the chip, so no reset comes] → Not testable: the forced hang is not the same as the
  real one. If a freeze outlasts ten minutes with the watchdog active, that points to hardware or power supply, and it
  is recorded.
- [A healthy machine is reset] → 120 seconds, and only PID 1 is watched. The agents already have limits for memory
  and processor. Observed for two weeks, as the roadmap asks.
- [A reset at night switches on the TV and the PC] → Accepted until S2. There were two known freezes in three weeks.
- [The machine freezes during every boot and resets without end] → `systemd.watchdog_sec=off` on the kernel's
  command line, added in GRUB, turns it off for one boot. This is checked on the machine.
- [Files are damaged by a reset] → The same risk as today's manual reset. ext4 replays its journal.
- [Suspend] → Not tested: the machine never sleeps (`power_always_on`). It has to be tested before a machine with this
  setting sleeps again. The documentation says so.

## Migration Plan

1. Merge, then a dry run and `--tags base`, with the owner's approval. It can be done over the VPN.
2. The forced hang, with someone at home.
3. Going back: `base_watchdog_sec: 0` and one run, or without Ansible: remove the drop-in and run
   `systemctl daemon-reload`.
