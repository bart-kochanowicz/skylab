# Tasks

Groups 1 and 2 are one pull request, together with this proposal: the change is one setting. The step on the machine starts
with a dry run and needs the owner's approval.

## 1. Role `agent_host` [LOCAL]

- [x] 1.1 Measure on the machine, without a stream, which setting lets a process with a deadline run in time (design, "Measurement")
- [x] 1.2 Add `agent_host_cpu_weight` with its check, and put it into the slice's drop-in. Verify in the render tests that `idle` and 100 are accepted, and that 0, 10001 and text are refused
- [x] 1.3 Verify in a container with systemd that the existing handler applies a changed value to a running slice, `idle` included, without stopping a process in it

## 2. Documentation and checks [LOCAL]

- [x] 2.1 Update "Limits" in `docs/agent-host.md`, S5 in `docs/roadmap.md`, and move the criteria to `docs/implementation-plan.md` with a load that can be repeated
- [x] 2.2 Run `scripts/validate.sh`; verify that it ends with `All local checks passed.` and list skipped checks in the pull request

## 3. On the machine [HW]

- [x] 3.1 Dry run with `--diff`, `--tags agent_host`, then a full run. Verify that `cpu.idle` of the agent slice is 1, that T3 Code and the kiosk did not restart, and `changed=0 failed=0` on the last run (AC-ANSIBLE-IDEMPOTENT). Done 2027-01-02 in the same run as `add-always-on-mode` 6.1: `cpu.idle` of the agent slice went from 0 to 1, T3 Code kept its process, second run `changed=0 failed=0`. The kiosk ended because of the new mode of S2, not because of this change
- [ ] 3.2 Stream 10 minutes at 4K60 without load, then 10 minutes with the load of AC-SKY-LOAD-STREAM. Record Moonlight's statistics of both. If the second fails, record what limits it (temperature, clock of the graphics chip) and propose a quota for the session
- [ ] 3.3 Record how long the load takes with and without a stream (AC-SKY-LOAD-AGENT)
- [ ] 3.4 During a stream, let a process of the agent user take all memory. Verify AC-SKY-LOAD-OOM
