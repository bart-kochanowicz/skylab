# Tasks

Groups 1 to 3 are one pull request, together with this proposal. The role is off until the inventory names an address. Every
step on the machine starts with a dry run and needs the owner's approval.

## 1. Role `metrics` [LOCAL]

- [x] 1.1 Add the role with its settings and checks, off by default, and put it last into `site.yml` (decision 6). Verify in the render tests that networks, names and patterns are refused, and with `test-profiles.py` that every host gets it
- [x] 1.2 Restrict Debian's exporter before it is installed: collectors, addresses, rights (decisions 3 and 4)
- [x] 1.3 Add `skylab-metrics` (decision 5). Verify with an offline test: a slice, one that goes away, a user's service, the backup, and that no other name is told

## 2. The whole [LOCAL]

- [x] 2.1 Run the role in a Debian 13 container (`ansible/tests/metrics-container/run.sh`). Verify the scenarios of the spec marked [LOCAL], that every collector works under the restrictions, and `changed=0` on the second run

## 3. Documentation and checks [LOCAL]

- [x] 3.1 Write `docs/monitoring.md`, and link it. Update `docs/architecture.md`, and S7 in `docs/roadmap.md`; move its criteria to `docs/implementation-plan.md`
- [x] 3.2 Run `scripts/validate.sh`; verify that it ends with `All local checks passed.` and list skipped checks in the pull request

## 4. Homelab

- [x] 4.1 (homelab#320, opened 2026-12-29) Open an issue there: scrape job, one firewall rule, dashboard, alerts, and the addresses that will ask. No address of Skylab in it. Verify that the work is done before group 5. Done 2027-01-02: scrape job, firewall rule, dashboard and nine alerts are live

## 5. On the machine [HW]

- [x] 5.1 Put the addresses into the private inventory. Dry run with `--diff`, `--tags metrics`, then a full run. Verify that no other service restarted, and `changed=0 failed=0` on the last run (AC-ANSIBLE-IDEMPOTENT). Done 2027-01-02: dry run `changed=5`, `--tags metrics` `ok=20 changed=8 failed=0`, full run `ok=208 changed=0 failed=0`; the other services kept their start time. 289 samples
- [ ] 5.2 Ask from the homelab and from the laptop. Verify that only the homelab gets an answer, and compare temperatures, disk space, T3 Code and the session with the machine. Half done 2027-01-02: the machine itself gets an answer, the laptop and another server of the homelab get a timeout. Since 20:39 Prometheus gets an answer too, and keeps 52 samples of each. Still to do: compare the dashboard with the machine
- [ ] 5.3 Put a marker into a prompt, a terminal, a file name and a unit. Verify that it is not in the answer (AC-SKY-MON-PRIVATE). 2027-01-02: a marker in a file name, a process and a user's unit of the agent account is not in the answer. Still to do: a prompt
- [x] 5.4 Stop T3 Code until the alert arrives, and start it again (AC-SKY-MON-ALERT). Done 2027-01-02: stopped 21:21:53, alert on about 21:37:45, service started 21:44:00, alert off about 21:44:45; the mails of 21:38 and 21:48 arrived. The laptop's app had meanwhile started a server outside the service, so T3 Code was reachable while the alert was on, and the metric said 1 after 21:44 although the service only waited: it reports the service, not whether T3 Code answers
- [ ] 5.5 Leave the server without access for a day. Verify AC-SKY-MON-DOWN
