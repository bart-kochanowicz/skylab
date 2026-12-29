# agent-host Delta

## ADDED Requirements

### Requirement: The stream comes first
Everything the agent user runs SHALL get CPU time after the other users' processes, with a priority set in the inventory
(`agent_host_cpu_weight`, default `idle`). While nobody else needs the CPU, agents SHALL be able to use all of it. The
setting SHALL NOT depend on whether a gaming session is active, and applying it SHALL NOT restart anything. [LOCAL] for
the configuration, [HW] for the stream (AC-SKY-LOAD-STREAM, AC-SKY-LOAD-AGENT)

#### Scenario: Builds during a stream
- **WHEN** agents keep all cores busy during a 4K60 stream
- **THEN** the stream still meets AC-STREAM-FPS, -DECODE, -JITTER and -SMOOTH, and the agents' work goes on

#### Scenario: Nobody plays
- **WHEN** agents work and no session is active
- **THEN** they can use all cores

#### Scenario: Wrong value
- **WHEN** the setting is neither `idle` nor a whole number from 1 to 10000
- **THEN** the playbook stops and names it
