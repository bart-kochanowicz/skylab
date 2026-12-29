# machine-metrics Delta

## Purpose

Defines which numbers about itself the machine reports to a monitoring server, who may ask for them, and what stays
private.

## ADDED Requirements

### Requirement: Metrics on request
A host with at least one address in `metrics_scrapers` SHALL answer metrics requests in the Prometheus format. The answer
SHALL cover CPU, memory, disk space, temperatures, network traffic, the uptime, the state of the listed systemd units, CPU
time, memory and waiting time for each slice, whether the listed services of a user's own systemd run, and the time of the
last successful backup. [LOCAL] in a container, [HW] for the machine's own values

#### Scenario: T3 Code stopped
- **WHEN** T3 Code has no process
- **THEN** the next answer after at most 30 seconds says so

#### Scenario: The added numbers get old
- **WHEN** the program that writes the slices' numbers does not run
- **THEN** the answer shows the time of the last update

### Requirement: Only listed addresses get an answer
Requests SHALL be answered only from the machine itself and from the single addresses in the inventory, from the first start
of the exporter on. Networks and names SHALL be refused as a setting. [LOCAL]

#### Scenario: Another device asks
- **WHEN** a device whose address is not listed asks for the metrics
- **THEN** it gets no answer

#### Scenario: Address changed
- **WHEN** the list changes and the playbook runs
- **THEN** the old address gets no answer and the new one does

### Requirement: Nothing private in the metrics
Collectors, units and services SHALL be on an allow-list. The answer SHALL NOT hold names of processes, projects, files or
unlisted units, or serial numbers. [LOCAL] in a container, [HW] with a marker (AC-SKY-MON-PRIVATE)

#### Scenario: An agent starts a unit
- **WHEN** a unit that is not listed runs, with a private word in its name
- **THEN** the word is not in the answer

### Requirement: Off by default
Without an address in `metrics_scrapers` the role SHALL install nothing, and SHALL remove what an earlier run installed.
[LOCAL]

#### Scenario: Turned off again
- **WHEN** the list is emptied and the playbook runs
- **THEN** the package, the services and the open port are gone, and a second run changes nothing

### Requirement: Nothing depends on monitoring
Gaming, agents and backups SHALL work the same while nobody asks for metrics, and no data SHALL be stored for later.
[HW] (AC-SKY-MON-DOWN)

#### Scenario: The server is down for a day
- **WHEN** no request arrives for a day
- **THEN** nothing on the machine fails or fills up
