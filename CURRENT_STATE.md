# Current project state

This is the continuation checkpoint for the migrated 96-well LED matrix and Analog Discovery 3 project.

## Latest verified facts

- The controller is for a 96-well LED matrix using AD3, MUX506 devices, positive and negative supply rails, W1/W2, and DIO0-DIO6.
- On 2026-08-21, all 17 software-only tests passed and the WaveForms SDK detected one Analog Discovery 3. These checks did not energize the PCB.
- The user confirmed from the actual part listing that R21 is `CRGCQ0402J4R7`: 4.7 ohm, 5%, 0402, 1/16 W (approximately 0.063 W). The 4.7-ohm design intent is approximately 300 mA in the idealized 5 V/3.6 V LED calculation, but the real current also depends on both driver voltage drops. R21 would dissipate approximately 0.423/0.576/0.752 W instantaneously at 300/350/400 mA, so pulse capability, duty cycle, and temperature derating must be resolved before the intended current is tested.
- The current 0.600 W AD3 power limit cannot validate a 300-400 mA, 5 V LED path: the corresponding instantaneous +5 V input power alone is approximately 1.5-2.0 W. The AD3 power limit is not a constant-current LED driver.
- A temporary 100-ohm series resistor was discussed only as a low-current first-light safeguard, not as a final design change. The user does not currently have that resistor and prefers to retain the 4.7-ohm design. No direct 4.7-ohm LED pulse was issued.
- On 2026-08-21, a repeat control-lines-low preflight passed with all pin headers connected after the user confirmed the V+/V-/GND/W1/W2/DIO wiring, no external PCB power, WaveForms closed, and hands clear. At a 0.600 W limit, V+ reached 5.002 V and V- reached -5.003 V. The monitor reported USB 4.976 V/-0.010 A and AUX 4.998 V/0.650 A, indicating that the AD3 was primarily AUX-powered during this run. The program then stopped W1/W2, disabled the supplies, released DIO, and closed the device. No LED pulse was issued.
- A `+5 V` and `GND`-only PCB test passed at a 0.600 W limit. V+ reached approximately 5.002 V without reproducing the former 3.45 V collapse.
- A subsequent Auto-limit test also reached approximately 5.000 V. Auto reported a 10.000 W available user-supply limit; that value was not the PCB's actual consumption.
- A control-lines-low preflight passed after V-, W1/W2, and DIO0-DIO6 were connected: approximately +5.003 V and -4.999 V, with no rail collapse. Outputs were shut down afterward.
- No LED pulse was issued in that latest preflight.
- The earlier inference that a roughly 3.45 V clamp implied observable LED conduction was explicitly withdrawn. It is not an accepted conclusion.

## Exact continuation gate

Before requesting a single D1 pulse, confirm both of the following in the physical setup:

1. U1-U6 supply pins are all soldered back in their intended state and the PCB repair/rework is complete.
2. The 385 nm UV LED array is covered or observed with a UV card/camera and suitable eye protection; do not look directly at the LEDs.

Until those confirmations are current, do not issue an LED pulse. Migration verification itself is software-only and must not energize the board.

T5A/T5B have not yet been completed. Before T6, measure the row-only and column-only nodes, then arm Scope CH1 differentially across R21 and Scope CH2 across PCB +5 V/GND. With the installed 4.7-ohm resistor, do not issue an unmeasured pulse or treat the 0.600 W AD3 limit as LED current control. See `02-continuation-task/SESSION_HANDOFF_2026-08-21.md` for the current and power calculations.

## Files to read first

1. `MIGRATION_README.md`
2. `01-original-task/outputs/96-Well-Plate-LED-Matrix/SESSION_HANDOFF_2026-08-17.md`
3. `02-continuation-task/LED_BRINGUP_TEST_PLAN.md`
4. `02-continuation-task/ad3_led_bringup_gate.py`
5. `02-continuation-task/SESSION_HANDOFF_2026-08-21.md`
