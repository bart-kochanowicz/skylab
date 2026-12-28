# kiosk-session Delta

## MODIFIED Requirements

### Requirement: Boot into Moonlight
On power-on in `console` mode the client SHALL show the Moonlight menu on the TV without any input, within 60
seconds, whether or not the network is up. In `always_on` mode it SHALL show the boot logo and then no picture
until a gaming session starts. The kiosk SHALL NOT wait for the network to be online before starting. [LOCAL]
for the unit, [HW] for the timing (AC-KIOSK-BOOT, AC-KIOSK-BOOT-OFFLINE)

#### Scenario: Cold boot
- **WHEN** the client is powered on in `console` mode with the TV on and nothing else touched
- **THEN** the Moonlight menu is on the TV within 60 seconds of power-on

#### Scenario: Cold boot without network
- **WHEN** the client is powered on in `console` mode with its network cable unplugged
- **THEN** the Moonlight menu is on the TV within 60 seconds of power-on
- **AND** after the cable is plugged in, paired hosts become reachable from the menu without restarting Moonlight

#### Scenario: Rendered unit
- **WHEN** the kiosk unit is rendered for any session type
- **THEN** it neither wants nor is ordered after `network-online.target`

#### Scenario: Boot in always-on mode
- **WHEN** the client boots in `always_on` mode with the controller off
- **THEN** the boot logo goes away once the boot is done, and Moonlight does not start

### Requirement: Start app after boot and resume
When a start host and app are configured, the client SHALL start streaming that app as soon as the host answers,
with no further input: in `console` mode once per boot and once after every resume, in `always_on` mode once per
gaming session. In this and the other requirements for the start app, the start of a session counts as a resume.
Until then it SHALL show the loading screen (the boot logo with its loader) and SHALL NOT show the Moonlight
menu. [HW] (AC-KIOSK-START-APP, AC-KIOSK-CONSOLE-BOOT, AC-KIOSK-CONSOLE-WAKE)

#### Scenario: Cold boot, host awake
- **WHEN** the client boots in `console` mode, the host is awake and paired, and the app is `Steam Big Picture`
- **THEN** the logo with the loader stays on screen until Moonlight connects, Big Picture streams on the TV within 60 s of power-on, and the Moonlight menu never appears

#### Scenario: Pad wake, host asleep
- **WHEN** the client and the host sleep, a host MAC is configured, and the pad is switched on
- **THEN** the loading screen shows right after the wake, the host wakes, and the app streams once the host answers, with no menu in between (AC-KIOSK-START-APP-WAKE)

#### Scenario: Not configured
- **WHEN** no start host is set
- **THEN** the kiosk shows the menu after boot and resume exactly as before, no loading screen is shown after boot, and nothing waits for a host

#### Scenario: Session start, host asleep
- **WHEN** a gaming session starts in `always_on` mode while the host sleeps, and a host MAC is configured
- **THEN** the loading screen shows, the host wakes, and the app streams once the host answers, no later after the controller was switched on than after a wake from suspend (AC-SKY-SESSION-START)

### Requirement: Wait for the host and wake it
Before starting the app, the client SHALL wait for its network link and then for the host's Sunshine port. When
a host MAC is configured, it SHALL send Wake-on-LAN packets to the host's address while it waits. If the host
has not answered after the configured wait time, the loading screen SHALL say so and name the menu combo, and
the client SHALL keep waiting and start the app if the host answers later. In `always_on` mode the wait has a
limit (`gaming-session`). [HW]

#### Scenario: Host never answers
- **WHEN** the host stays off for longer than the wait time, but not longer than the limit
- **THEN** the loading screen shows "The PC is not answering. Press Start+Select+LB+RB for the menu.", the menu does not open by itself, and the journal says the host did not answer

#### Scenario: Host answers late
- **WHEN** the message is on screen and the host then answers
- **THEN** the app streams as if the host had answered in time

#### Scenario: No MAC configured
- **WHEN** the host MAC is empty and the host is asleep
- **THEN** the client sends no Wake-on-LAN packets and starts the app only if something else wakes the host
