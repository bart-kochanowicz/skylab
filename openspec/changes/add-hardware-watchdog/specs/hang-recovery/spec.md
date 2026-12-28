# Spec Delta

## Purpose
Defines how a Skylab host gets out of a hang without a person at the machine, and how the operator learns
afterwards that it happened.

## ADDED Requirements

### Requirement: Reset after a hang
When the operating system stops responding as a whole, the machine SHALL reset itself through a hardware watchdog
and boot again, without anyone at the machine. The reset SHALL NOT come before the system has been unresponsive for
at least half of the configured time. [LOCAL] for the configuration, [HW] for the behaviour (AC-SKY-WATCHDOG)

#### Scenario: Kernel hang
- **WHEN** the kernel hangs and nobody touches the machine
- **THEN** the machine resets itself, and SSH answers again within ten minutes

#### Scenario: Busy, not hung
- **WHEN** builds, containers or a stream load the machine, but the system manager still runs
- **THEN** the machine is not reset

#### Scenario: Planned reboot
- **WHEN** an administrator reboots the machine or switches it off
- **THEN** it reboots or stays off as before

### Requirement: Watchdog setting
The time without a sign of life before a reset SHALL be an inventory setting, and `0` SHALL turn the watchdog off.
A run SHALL refuse any other value below 30 or above 600 seconds before it changes the host. Applying the setting
SHALL NOT reboot the machine or restart the kiosk. [LOCAL] for the check, [HW] for applying it

#### Scenario: Time too short
- **WHEN** the setting is 5
- **THEN** the run stops at the role's checks and names the allowed values

#### Scenario: Turned off
- **WHEN** the setting is changed to 0 and the playbook runs
- **THEN** the watchdog is no longer active, without a reboot

### Requirement: Host without a watchdog
On a host without a hardware watchdog the run SHALL succeed and SHALL say that the host will not recover from a hang
by itself. On a host with one the run SHALL fail if, after the setting was applied, the watchdog is not active
although a time is set, or still active although it is turned off. [HW]

#### Scenario: Virtual machine
- **WHEN** the playbook runs on a host that has no watchdog device
- **THEN** the run finishes with a note that hangs are not recovered

### Requirement: Unplanned ends are visible
When the previous run of the machine ended without a shutdown, a login over SSH SHALL say so and give the time of the
boot that followed. It SHALL say nothing after a planned reboot. [LOCAL] for the message, [HW] for the behaviour

#### Scenario: After a reset by the watchdog
- **WHEN** the watchdog has reset the machine and an administrator logs in over SSH
- **THEN** the greeting says that the previous run ended without a shutdown and where to read more

#### Scenario: After a planned reboot
- **WHEN** the machine was rebooted by an administrator
- **THEN** the greeting says nothing about it
