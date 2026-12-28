# power-events Delta

## MODIFIED Requirements

### Requirement: Wake event after resume and at boot
When a power event URL is configured and wake events are on, the client SHALL send one wake event to that URL.
In `console` mode it SHALL do so after every resume from suspend, hibernate or hybrid sleep, whatever woke it,
and once per boot; in `always_on` mode once at the start of every gaming session, and not at boot. It SHALL keep
trying while the network comes back, up to the configured retry window, and SHALL stop after the first accepted
request. [HW] (AC-POWER-NOTIFY, AC-SKY-BOOT-QUIET)

#### Scenario: Woken by the controller
- **WHEN** the client is suspended, the URL is set and the controller is switched on
- **THEN** the receiver of the URL gets one wake event within 15 s of the wake

#### Scenario: Cold boot
- **WHEN** the client boots from power-off in `console` mode and the URL is set
- **THEN** the receiver gets one wake event once the network is up

#### Scenario: Network slow to come back
- **WHEN** the network link comes up a few seconds after the resume
- **THEN** the client retries until the request is accepted and sends no further wake event for this resume

#### Scenario: Receiver unreachable
- **WHEN** the receiver does not answer within the retry window
- **THEN** the client gives up, logs the failure, and the kiosk and the next suspend are unaffected

#### Scenario: Session start
- **WHEN** a gaming session starts in `always_on` mode
- **THEN** the receiver gets one wake event, and no other until the next session

#### Scenario: Boot in always-on mode
- **WHEN** the client boots in `always_on` mode with the controller off
- **THEN** no wake event is sent

### Requirement: Sleep event before suspend and power-off
When a power event URL is configured and sleep events are on, the client SHALL send one sleep event when nobody
plays any more. In `console` mode that is before every suspend, hibernate or hybrid sleep and before every
power-off or halt, and a reboot SHALL send no event. In `always_on` mode it is at the end of every gaming
session, also when a power-off or a reboot ends it, but not when maintenance mode does. Before a suspend, a
power-off or a reboot the client SHALL make a single attempt and SHALL NOT delay it by more than 3 s; at any
other end of a session it SHALL retry for no more than 10 s. A sleep event SHALL NOT be sent after the wake
event of a newer session. [HW] (AC-POWER-NOTIFY)

#### Scenario: Pad sleep or Home hold
- **WHEN** the client suspends after the controller went off, or after a Home-button hold
- **THEN** the receiver gets one sleep event before the client is asleep

#### Scenario: Power-off
- **WHEN** the operator runs `systemctl poweroff` in `console` mode, or in `always_on` mode during a session
- **THEN** the receiver gets one sleep event before the network goes down

#### Scenario: Reboot
- **WHEN** the operator runs `systemctl reboot` in `console` mode
- **THEN** no sleep event is sent, and the wake event after the boot is

#### Scenario: Receiver unreachable before suspend
- **WHEN** the receiver does not answer before a suspend
- **THEN** the client suspends no more than 3 s later than without the event, and the failure is logged

#### Scenario: Session end
- **WHEN** a gaming session ends in `always_on` mode
- **THEN** the receiver gets one sleep event

#### Scenario: Reboot during a session
- **WHEN** the operator runs `systemctl reboot` in `always_on` mode during a session
- **THEN** one sleep event is sent, and no wake event after the boot while the controller is off

#### Scenario: Power-off between sessions
- **WHEN** the operator runs `systemctl poweroff` in `always_on` mode while no session is active
- **THEN** no event is sent

#### Scenario: Quick return
- **WHEN** a session ends while the receiver does not answer, and a new session starts within a few seconds
- **THEN** the wake event is sent after the attempts for the sleep event have ended

### Requirement: Wake the TV with a magic packet
When a TV MAC address is configured, the client SHALL send a Wake-on-LAN magic packet for that address as a
broadcast on its own network, as soon as its network link is up and independently of the webhook: in `console`
mode after every resume and once per boot, in `always_on` mode at the start of every gaming session. It SHALL
NOT send one at any other time. [HW] (AC-POWER-TV-WAKE)

#### Scenario: TV in standby
- **WHEN** the TV is in standby with network wake on, and the client is woken by the controller
- **THEN** the TV switches on within 10 s of the wake

#### Scenario: No MAC configured
- **WHEN** the TV MAC setting is empty
- **THEN** the client sends no magic packet

#### Scenario: Session start with the TV in standby
- **WHEN** a gaming session starts in `always_on` mode and the TV is in standby with network wake on
- **THEN** the TV switches on within 10 s
