# power-sounds Delta

## MODIFIED Requirements

### Requirement: Power sound at boot and after resume
After every resume from suspend, hibernate or hybrid sleep, whatever woke the client, it SHALL play the power
sound on its internal speaker within 1 s of waking. In `always_on` mode it SHALL play it at the start of every
gaming session instead, under the same switch. When `power_sound_on_boot` is true (the default), it SHALL also
play it once during boot. [HW] (AC-POWER-SOUND-WAKE)

#### Scenario: Woken by the controller
- **WHEN** the client is suspended and the controller is switched on
- **THEN** the power sound plays from the internal speaker within 1 s, before the Moonlight menu is back

#### Scenario: Woken by the power button
- **WHEN** the client is suspended and the power button is pressed
- **THEN** the power sound plays from the internal speaker within 1 s

#### Scenario: Cold boot
- **WHEN** the client is switched on from power-off and `power_sound_on_boot` is true
- **THEN** the power sound plays once during boot

#### Scenario: Session start
- **WHEN** a gaming session starts in `always_on` mode and `power_sound_on_wake` is true
- **THEN** the power sound plays from the internal speaker within 1 s

### Requirement: Power sound before suspend and power-off
Before every suspend, hibernate or hybrid sleep, and before every power-off or halt, the client SHALL play the
power sound, and SHALL NOT delay the transition by more than 2 s. In `always_on` mode it SHALL also play it at
the end of every gaming session, under the switch for suspend. A power-off during a session SHALL play it once.
A reboot SHALL stay silent, unless it ends a session. [HW] (AC-POWER-SOUND-SLEEP)

#### Scenario: Pad sleep
- **WHEN** the sleep helper suspends the client after the controller has been off
- **THEN** the power sound plays, and then the client suspends

#### Scenario: Manual suspend
- **WHEN** the operator runs `systemctl suspend`
- **THEN** the power sound plays before the client suspends

#### Scenario: Power-off
- **WHEN** the operator runs `systemctl poweroff`
- **THEN** the power sound plays before the client switches off

#### Scenario: Reboot
- **WHEN** the operator runs `systemctl reboot` and no session is active in `always_on` mode
- **THEN** no power sound plays

#### Scenario: Session end
- **WHEN** a gaming session ends in `always_on` mode and `power_sound_on_sleep` is true
- **THEN** the power sound plays once
