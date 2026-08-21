# Current project state

This is the continuation checkpoint for the migrated 96-well LED matrix and Analog Discovery 3 project.

## Latest verified facts

- The controller is for a 96-well LED matrix using AD3, MUX506 devices, positive and negative supply rails, W1/W2, and DIO0-DIO6.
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

## Files to read first

1. `MIGRATION_README.md`
2. `01-original-task/outputs/96-Well-Plate-LED-Matrix/SESSION_HANDOFF_2026-08-17.md`
3. `02-continuation-task/LED_BRINGUP_TEST_PLAN.md`
4. `02-continuation-task/ad3_led_bringup_gate.py`
