# gaming-session Delta

## ADDED Requirements

### Requirement: The session is separate from the machine
In `always_on` mode the client SHALL run a gaming session only from its start to its end, while the operating
system, SSH logins and everything else on the machine keep running through both. A session SHALL be active or
not, with no state in between that a later start could miss. [LOCAL] for the configuration, [HW] for the
behaviour (AC-SKY-SSH-GUARD)

#### Scenario: SSH login across a session
- **WHEN** someone is logged in over SSH, a session starts, and Home is held until the controller goes off
- **THEN** the session ends and the SSH login stays connected

#### Scenario: Other work across a session
- **WHEN** an agent works while a session starts and ends
- **THEN** its processes keep running

### Requirement: A session starts with the controller
In `always_on` mode a session SHALL start when the configured controller is switched on, also when that happens
during a boot, and when Home is pressed for less than `power_guide_hold_sec` seconds while the controller is on.
A start during an active session SHALL change nothing. [HW] (AC-SKY-SESSION-START)

#### Scenario: Controller switched on
- **WHEN** no session is active and the controller is switched on
- **THEN** the loading screen appears, the TV and the PC are woken, and the start app streams once the PC answers

#### Scenario: Controller stayed on
- **WHEN** a session ended because the PC was put to sleep, the controller is still on, and Home is pressed briefly
- **THEN** a session starts

#### Scenario: Home during a stream
- **WHEN** Home is pressed briefly during a stream
- **THEN** the press reaches the PC as usual, the stream goes on, and no event is sent

#### Scenario: Console gave up
- **WHEN** the console left the TV to the login prompt after repeated failures, and Home is pressed briefly
- **THEN** the console starts again, without a second wake event

#### Scenario: Maintenance mode
- **WHEN** maintenance mode is on and the controller is switched on
- **THEN** the TV keeps the login prompt, no packet and no event is sent

### Requirement: A session ends when nobody plays
In `always_on` mode a session SHALL end on the triggers that suspend the client in `console` mode: a Home hold,
a controller that stays off while no stream runs, and a PC that goes silent during a stream, with the same
times. An SSH login SHALL NOT block them. [HW] (AC-SKY-SESSION-END, AC-SKY-SSH-GUARD)

#### Scenario: Home held during a stream
- **WHEN** Home is held during a stream until the controller goes off
- **THEN** the stream ends within 10 s of the controller going off, and the machine stays reachable

#### Scenario: Controller switched off in the menu
- **WHEN** the controller is switched off while no stream runs, and stays off for the grace period
- **THEN** the session ends

#### Scenario: Controller back in time
- **WHEN** the controller comes back before the grace period is over
- **THEN** the session goes on

#### Scenario: Controller off during a stream
- **WHEN** the controller goes off during a stream without a Home hold
- **THEN** the stream goes on

#### Scenario: PC put to sleep
- **WHEN** "Sleep" is chosen on the PC during a stream
- **THEN** the session ends about `power_host_sleep_wait_sec` seconds after the stream was lost, and the PC is not woken again

### Requirement: Each end of a session has its switch
`power_guide_sleep_enabled`, `power_pad_sleep_enabled` and `power_host_sleep_enabled` SHALL switch the three
triggers on or off in `always_on` mode as they do in `console` mode. [LOCAL]

#### Scenario: Controller trigger off
- **WHEN** the mode is `always_on`, `power_pad_sleep_enabled` is false and the playbook runs
- **THEN** a controller that stays off does not end a session, and a Home hold and a silent PC still do

### Requirement: Nothing runs between sessions
While no session is active in `always_on` mode, Moonlight and the loading screen SHALL NOT run, the client SHALL
NOT send a packet to the PC or the TV or try to reach the PC, and SHALL NOT send an event. Its display output
SHALL be off or black. A local login SHALL stay possible on another virtual terminal. [HW] (AC-SKY-IDLE)

#### Scenario: One hour in idle
- **WHEN** no session is active for one hour, with the TV and the PC off
- **THEN** both stay off, and neither Moonlight nor the loading screen runs

#### Scenario: Keyboard connected
- **WHEN** no session is active and Ctrl+Alt+F2 is pressed on a keyboard connected to the client
- **THEN** a login prompt appears

### Requirement: Boots and playbook runs start no session
In `always_on` mode a boot with the controller off, a playbook run, leaving maintenance mode and the end of
pairing SHALL NOT start a session, and none SHALL start while pairing runs. A playbook run that changes the console's settings during a session MAY
restart the console, but SHALL NOT send events. [LOCAL] for the role, [HW] for the behaviour (AC-SKY-BOOT-QUIET)

#### Scenario: Reboot at night
- **WHEN** the machine reboots with the TV, the PC and the controller off
- **THEN** all three stay off

#### Scenario: Playbook run in idle
- **WHEN** the playbook changes a setting of the console while no session is active
- **THEN** no session starts

#### Scenario: First run after the switch
- **WHEN** the playbook switches a running client from `console` or the former stopgap to `always_on`
- **THEN** a console that runs without a session is stopped

### Requirement: The wait for the PC is limited
In `always_on` mode the client SHALL end the session when the PC has not answered for
`kiosk_start_host_limit_sec` seconds (default 600) during one wait on the loading screen. `0` SHALL mean no
limit. The wait SHALL NOT end the session while the menu is open. [LOCAL] with stand-ins, [HW] for the behaviour

#### Scenario: PC never answers
- **WHEN** a session starts and the PC stays off for longer than the limit
- **THEN** the session ends, no further packet is sent to the PC, and the journal says why

#### Scenario: Menu opened during the wait
- **WHEN** the menu is opened with the combo during the wait
- **THEN** the limit no longer applies
