# 96-Well LED Matrix — Session Handoff (2026-08-14)

## Current wiring model

- Analog Discovery 3 DIO0–DIO3 -> row MUX506 A0–A3.
- Row MUX506 S1–S12 select the 12 row channels through two TBD62783A high-side drivers.
- Analog Discovery 3 DIO4–DIO6 -> column MUX506 A0–A2; column A3 is tied low.
- Column MUX506 S1–S8 select the 8 column channels through two TPL7407L low-side drivers.
- W1 is the row/step control signal; W2 is the column/pulse control signal.
- Intended sweep: select one row and one column, assert W1, pulse W2 for 0.5 s, blank for 0.5 s, then advance to the next LED. Only one LED should be active at a time.

## Software state

- Main program: `led_matrix_test.py`.
- Launcher: `run_led_matrix_test.cmd`.
- The program includes safe startup/shutdown, supply readback checks, a full 12 x 8 sweep, `--supply-test`, and `--diagnose-startup`.
- Seven software tests passed at the end of this session.

## Hardware observations

- The AD3 is detected by the WaveForms SDK after reconnecting USB.
- With the AD3 unloaded, an earlier supply test measured about +5.004 V and -5.001 V.
- With the board and all wiring connected, the MUX supplies collapsed before the first LED pulse. Readings changed from about +1.65 V / +0.15 V to about +0.10 V / +0.02 V.
- Startup diagnostic stages A (supplies only), B (W1/W2 at 0 V plus supplies), and C (DIO low plus supplies) all failed at the low-voltage state.
- No LED sweep actually started, so no LED received the intended test pulse.
- Last observed AD3 monitor values: USB about 4.975 V / 0.646 A, auxiliary power absent, PCB about 42.7 C, die about 55.5 C.

## Safe starting point for the next session

1. Keep all PCB connections disconnected and let the AD3 cool for 5–10 minutes.
2. Connect only the AD3 USB cable and run `python led_matrix_test.py --supply-test`.
3. If the unloaded +5 V and -5 V rails pass, power down and connect only the two MUX supply rails and ground; repeat the supply test.
4. Add the DIO and W1/W2 signal wiring next and retest.
5. Connect the external LED power last.
6. Run the 96-LED sweep only after every preceding stage passes the supply guard checks.

Do not bypass the supply guard while the rails are collapsed; investigate wiring, rail loading, ground reference, and possible shorts first.
