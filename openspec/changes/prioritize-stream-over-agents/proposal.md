# Proposal

## Why

Moonlight and the agents have the same share of the CPU today. While agents build, a stream gets half of the four cores
at most and waits for its turn. This is phase S5 of the [roadmap](../../../docs/roadmap.md): a stream stays smooth while
agents work.

The roadmap planned a gaming profile that is switched on and off with the session. Measurements on the machine show that
one fixed setting does the job.

## What Changes

- **The agent account gets only the CPU time that no other user wants** (`CPUWeight=idle` on its slice). While nobody
  plays, that is all of it, so builds are as fast as before.
- A setting for it, `agent_host_cpu_weight`, `idle` or a number, for a machine where agents come first.
- **No gaming profile**, no unit at the start or end of a session, and nothing that could stay on after a crash.
- The memory limits stay as they are. They have a check of their own [HW], with a stream.
- The acceptance criteria of S5 move to `docs/implementation-plan.md`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `agent-host`: new requirement "The stream comes first".

## Impact

- **Code:** one line in the slice's drop-in, one setting with its check in the role `agent_host`, tests, docs.
- **The machine:** applied to the running slice. T3 Code, agents and the kiosk are not restarted.
- **Agents** slow down while somebody plays, by what the stream uses. If another user kept the whole CPU busy they
  would nearly stop; nothing on this machine does that.
- **Order:** archived after `add-agent-host`, which creates the capability.
- **Out of scope:** the disk (nothing in a stream reads from it, and the kernel's scheduler for this SSD knows no
  priorities); a CPU quota while somebody plays, unless the stream test shows that priority is not enough; killing or
  freezing agents.
- **[HW] checks:** a stream of 10 minutes under load (AC-SKY-LOAD-STREAM), the same load with and without it
  (AC-SKY-LOAD-AGENT), and a process that takes all memory during a stream (AC-SKY-LOAD-OOM).
