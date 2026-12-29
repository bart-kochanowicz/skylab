# Design

## Context

- Four cores without hyper-threading (i3-8100T), 8 GB. Moonlight runs in the slice of the kiosk user, agents and T3 Code
  in the slice of the agent user (D8 of the archived change `evolve-moonlightos-into-skylab`). Both are children of
  `user.slice`, where the kernel compares them. Both have the default weight of 100.
- T3 Code sorts its own processes: its agents get a tenth of the weight of its server, and it slows them down above 3.8 GiB
  of memory. That works inside the agent slice and does not know the stream.
- Agents have no access to the graphics chip, which decodes and draws the stream.

## Measurement

On the machine, 2026-12-29, nobody playing. Three processes stand in for a stream: each wakes 60 times a second and needs
8 ms of CPU, half of a frame. Beside them, in another group, eight processes that use all the CPU they get. 20 s for each
row, 3,600 frames.

| Weight of the load | Frames not ready before the next one | Wait for the CPU, 99th percentile | Longest wait |
| --- | --- | --- | --- |
| no load | 0 | 0.3 ms | 0.3 ms |
| 100, as today | 71 | up to 9.1 ms | 15.9 ms |
| 20 | 11 | up to 0.5 ms | 9.6 ms |
| `idle` | 1 | 0.06 ms | 2.6 ms |

With 3 ms of work for each frame none was late in any row.

What this does not show: a real stream, the shared heat and memory bandwidth, and the graphics chip. Those need the [HW]
runs. It does show which setting to begin with.

## Decisions

### 1. `idle` instead of a small weight

A weight decides over shares in the long run. Which process runs *next* matters more for a frame, and with a weight an
agent's process still holds a core for some milliseconds when Moonlight wakes up. An idle group gives way at once.

Rejected:

- *A weight of 20 or less.* Late frames remain, see above. It stays possible as a setting.
- *`CPUQuota`.* Takes CPU from agents that nobody needs, unless it is switched on and off with the session.
- *Real-time priority for Moonlight.* A mistake in a real-time process can stop the machine, and upstream does not
  expect it.
- *Cores reserved for the stream* (`AllowedCPUs=`). Wastes them while nobody plays, or needs switching too.

### 2. Always on, not a gaming profile

Priority counts only when two want the same core. While nobody plays the kiosk needs nothing, so agents lose nothing.
There is nothing to switch, and nothing can stay in the wrong state. The seam for units of a session stays free for a
quota, should the [HW] runs ask for one.

### 3. On the whole agent slice

It covers everything of the account: T3 Code, agents, containers and SSH logins of the agent user. The administrator's
login is in another slice and is not affected. The setting works between the slices of users only. The system's services
are in `system.slice` and still share evenly with all users together, as before. The daily backup has an idle slice beside
both (`add-backup`), so it comes after the agents too.

### 4. Memory stays as it is

`MemoryMax=75%` leaves about 2 GB for everything else, and a stream has used less. A protected amount for the kiosk
(`MemoryLow=`) would be a number without a measurement. AC-SKY-LOAD-OOM tests the limit with a stream.

## Risks / Trade-offs

- [T3 Code reacts slowly while somebody plays] → It gives way to the stream only; a stream leaves most of the CPU free.
  Part of the [HW] run.
- [Another user keeps all cores busy, and agents stop] → They continue afterwards. Nothing here does that.
- [An agent holds a kernel lock that Moonlight needs, and does not get the CPU to release it] → Known for idle groups,
  rare, and short with four cores. The [HW] run would show stutter; then a small weight is the fallback.
- [The stream suffers from heat or memory bandwidth, not from the CPU's order] → Measured in the [HW] run, then a quota
  bound to the session, as a change of its own.

## Migration Plan

`--tags agent_host` after a dry run. Rollback: `agent_host_cpu_weight: 100`.
