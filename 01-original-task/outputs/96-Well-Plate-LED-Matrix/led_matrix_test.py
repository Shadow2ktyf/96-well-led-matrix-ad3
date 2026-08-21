"""MUX506-based 12 x 8 LED matrix tester for Digilent Analog Discovery 3.

Schematic mapping:
  U1 row MUX506: A0-A3 <- DIO0-DIO3, D <- W1, S1-S12 <- rows 1-12
  U4 col MUX506: A0-A2 <- DIO4-DIO6, A3 <- GND, D <- W2, S1-S8 <- cols 1-8
  Both EN pins are tied high. Both muxes use AD3 V+=+5 V and V-=-5 V.

The program defaults to detection only. --single or --run is required before
the supplies, digital outputs, or waveform-generator outputs are enabled.
"""

from __future__ import annotations

import argparse
import ctypes
import os
import sys
import time
from pathlib import Path


NUM_ROWS = 12
NUM_COLS = 8
ROW_BITS = 4
COL_BITS = 3
ROW_MASK = (1 << ROW_BITS) - 1
COL_MASK = (1 << COL_BITS) - 1
DIO_MASK = 0x7F  # DIO0-DIO6
BLANK_ROW = 15   # U1/S16 is unconnected in the supplied schematic.

W1_CHANNEL = 0
W2_CHANNEL = 1
ANALOG_OUT_NODE_CARRIER = 0
FUNC_DC = 0
ANALOG_OUT_IDLE_OFFSET = 1
DWF_PARAM_ON_CLOSE = 4


class DwfError(RuntimeError):
    pass


def load_dwf():
    if not sys.platform.startswith("win"):
        if sys.platform.startswith("darwin"):
            return ctypes.cdll.LoadLibrary("/Library/Frameworks/dwf.framework/dwf")
        return ctypes.cdll.LoadLibrary("libdwf.so")

    roots = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")),
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")),
    ]
    candidates = [root / "Digilent" / "WaveForms3" / "dwf.dll" for root in roots]
    candidates.append(Path("dwf.dll"))

    errors = []
    for candidate in candidates:
        try:
            return ctypes.cdll.LoadLibrary(str(candidate))
        except OSError as exc:
            errors.append(f"{candidate}: {exc}")
    raise DwfError("Could not load the WaveForms SDK library:\n" + "\n".join(errors))


def last_error(dwf) -> str:
    message = ctypes.create_string_buffer(512)
    dwf.FDwfGetLastErrorMsg(message)
    return message.value.decode(errors="replace")


def require(dwf, result, action: str) -> None:
    if not result:
        raise DwfError(f"{action}: {last_error(dwf)}")


def enumerate_devices(dwf) -> int:
    count = ctypes.c_int()
    require(dwf, dwf.FDwfEnum(ctypes.c_int(0), ctypes.byref(count)), "Enumerating devices")
    print(f"WaveForms SDK detected {count.value} device(s).")
    for index in range(count.value):
        name = ctypes.create_string_buffer(64)
        require(
            dwf,
            dwf.FDwfEnumDeviceName(ctypes.c_int(index), name),
            f"Reading device {index} name",
        )
        print(f"  [{index}] {name.value.decode(errors='replace')}")
    return count.value


def open_first_device(dwf):
    if enumerate_devices(dwf) == 0:
        raise DwfError(
            "No AD3 is available. Check USB/power and close the WaveForms desktop app, "
            "which may have exclusive access to the device."
        )

    # Stop instruments when this process closes, including unexpected termination.
    require(
        dwf,
        dwf.FDwfParamSet(ctypes.c_int(DWF_PARAM_ON_CLOSE), ctypes.c_int(1)),
        "Setting safe close behavior",
    )
    handle = ctypes.c_int()
    require(
        dwf,
        dwf.FDwfDeviceOpen(ctypes.c_int(-1), ctypes.byref(handle)),
        "Opening the first WaveForms device",
    )
    if handle.value == 0:
        raise DwfError("WaveForms returned an invalid device handle.")
    print("Opened the first available WaveForms device.")
    return handle


def address_value(row: int, col: int) -> int:
    """Map U1 A0-A3 to DIO0-3 and U4 A0-A2 to DIO4-6."""
    return (row & ROW_MASK) | ((col & COL_MASK) << ROW_BITS)


def write_dio(dwf, handle, value: int) -> None:
    require(dwf, dwf.FDwfDigitalIOOutputSet(handle, ctypes.c_int(value)), "Setting DIO value")
    require(dwf, dwf.FDwfDigitalIOConfigure(handle), "Applying DIO value")


def blank_address(dwf, handle) -> None:
    # Row address 15 selects U1/S16, marked unconnected in the schematic.
    write_dio(dwf, handle, address_value(BLANK_ROW, 0))


def select_led(dwf, handle, row: int, col: int) -> None:
    write_dio(dwf, handle, address_value(row, col))


def configure_dio_low_before_power(dwf, handle) -> None:
    """Enable DIO0-DIO6 while keeping every pin low until MUX power is valid."""
    require(dwf, dwf.FDwfDigitalIOReset(handle), "Resetting digital I/O")
    require(
        dwf,
        dwf.FDwfDigitalIOOutputEnableSet(handle, ctypes.c_int(DIO_MASK)),
        "Configuring DIO0-DIO6 as outputs",
    )
    # Do not drive the unpowered MUX506 address inputs high. Address 0 is safe
    # here because VDD/VSS are still disabled and W1/W2 are both 0 V.
    write_dio(dwf, handle, 0)
    print("DIO configured low while MUX506 supplies are off.")


def configure_wavegens_zero(dwf, handle) -> None:
    for channel, label in ((W1_CHANNEL, "W1"), (W2_CHANNEL, "W2")):
        require(dwf, dwf.FDwfAnalogOutReset(handle, ctypes.c_int(channel)), f"Resetting {label}")
        require(
            dwf,
            dwf.FDwfAnalogOutIdleSet(
                handle, ctypes.c_int(channel), ctypes.c_int(ANALOG_OUT_IDLE_OFFSET)
            ),
            f"Setting {label} idle mode",
        )
        require(
            dwf,
            dwf.FDwfAnalogOutNodeEnableSet(
                handle,
                ctypes.c_int(channel),
                ctypes.c_int(ANALOG_OUT_NODE_CARRIER),
                ctypes.c_int(1),
            ),
            f"Enabling {label} DC node",
        )
        require(
            dwf,
            dwf.FDwfAnalogOutNodeFunctionSet(
                handle,
                ctypes.c_int(channel),
                ctypes.c_int(ANALOG_OUT_NODE_CARRIER),
                ctypes.c_int(FUNC_DC),
            ),
            f"Selecting {label} DC function",
        )
        require(
            dwf,
            dwf.FDwfAnalogOutNodeOffsetSet(
                handle,
                ctypes.c_int(channel),
                ctypes.c_int(ANALOG_OUT_NODE_CARRIER),
                ctypes.c_double(0.0),
            ),
            f"Setting {label} to 0 V",
        )
    for channel, label in ((W1_CHANNEL, "W1"), (W2_CHANNEL, "W2")):
        require(
            dwf,
            dwf.FDwfAnalogOutConfigure(
                handle, ctypes.c_int(channel), ctypes.c_int(1)
            ),
            f"Starting {label} at 0 V",
        )
    print("W1 and W2 configured as 0 V DC outputs.")


def disable_wavegens(dwf, handle) -> None:
    """Keep W1/W2 hardware disabled; used when their PCB wires are disconnected."""
    for channel, label in ((W1_CHANNEL, "W1"), (W2_CHANNEL, "W2")):
        require(dwf, dwf.FDwfAnalogOutReset(handle, ctypes.c_int(channel)), f"Resetting {label}")
        require(
            dwf,
            dwf.FDwfAnalogOutConfigure(handle, ctypes.c_int(channel), ctypes.c_int(0)),
            f"Keeping {label} disabled",
        )
    print("W1 and W2 remain disabled.")


def set_wavegen_pair(dwf, handle, w1_voltage: float, w2_voltage: float) -> None:
    for channel, voltage, label in (
        (W1_CHANNEL, w1_voltage, "W1"),
        (W2_CHANNEL, w2_voltage, "W2"),
    ):
        require(
            dwf,
            dwf.FDwfAnalogOutNodeOffsetSet(
                handle,
                ctypes.c_int(channel),
                ctypes.c_int(ANALOG_OUT_NODE_CARRIER),
                ctypes.c_double(voltage),
            ),
            f"Setting {label} to {voltage:.3f} V",
        )
    # Configure only W1/W2. On AD3, AnalogOut channels 2/3 expose the user
    # supplies; using channel -1 here would also reconfigure V+/V-.
    for channel, label in ((W1_CHANNEL, "W1"), (W2_CHANNEL, "W2")):
        require(
            dwf,
            dwf.FDwfAnalogOutConfigure(
                handle, ctypes.c_int(channel), ctypes.c_int(1)
            ),
            f"Applying {label} value",
        )


def zero_wavegens(dwf, handle) -> None:
    set_wavegen_pair(dwf, handle, 0.0, 0.0)


def configure_mux_supplies(dwf, handle, vplus: float, vminus: float) -> None:
    """Apply the requested AD3 V+/V- settings without performing a guard check."""
    # AD3 AnalogIO: channel 0=V+, channel 1=V-; node 0=enable, node 1=voltage.
    calls = (
        (0, 0, 1.0, "Enabling V+ channel"),
        (0, 1, vplus, "Setting V+ voltage"),
        (1, 0, 1.0, "Enabling V- channel"),
        (1, 1, vminus, "Setting V- voltage"),
    )
    for channel, node, value, action in calls:
        require(
            dwf,
            dwf.FDwfAnalogIOChannelNodeSet(
                handle, ctypes.c_int(channel), ctypes.c_int(node), ctypes.c_double(value)
            ),
            action,
        )
    require(
        dwf,
        dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(1)),
        "Master-enabling V+/V-",
    )
    # Auto-configuration is disabled during coordinated startup so DIO and
    # Wavegen settings can be staged safely. Explicitly commit AnalogIO after
    # setting the supply nodes; otherwise the requested rails remain cached.
    require(dwf, dwf.FDwfAnalogIOConfigure(handle), "Applying V+/V- configuration")


def configure_positive_supply_only(dwf, handle, vplus: float) -> None:
    """Apply V+ while explicitly keeping the AD3 V- channel disabled."""
    calls = (
        (0, 0, 1.0, "Enabling V+ channel"),
        (0, 1, vplus, "Setting V+ voltage"),
        (1, 0, 0.0, "Keeping V- channel disabled"),
        (1, 1, -5.0, "Staging unused V- voltage"),
    )
    for channel, node, value, action in calls:
        require(
            dwf,
            dwf.FDwfAnalogIOChannelNodeSet(
                handle, ctypes.c_int(channel), ctypes.c_int(node), ctypes.c_double(value)
            ),
            action,
        )
    require(
        dwf,
        dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(1)),
        "Master-enabling V+",
    )
    require(dwf, dwf.FDwfAnalogIOConfigure(handle), "Applying V+ configuration")


def enable_mux_supplies(dwf, handle, vplus: float, vminus: float) -> None:
    configure_mux_supplies(dwf, handle, vplus, vminus)
    time.sleep(0.5)

    require(dwf, dwf.FDwfAnalogIOStatus(handle), "Reading supply status")
    measured = []
    for channel, target, label in ((0, vplus, "V+"), (1, vminus, "V-")):
        actual = ctypes.c_double()
        require(
            dwf,
            dwf.FDwfAnalogIOChannelNodeStatus(
                handle, ctypes.c_int(channel), ctypes.c_int(1), ctypes.byref(actual)
            ),
            f"Reading {label}",
        )
        measured.append((label, target, actual.value))

    print(", ".join(f"{label}={actual:.3f} V" for label, _, actual in measured))

    # AD3 system-monitor nodes: channel 2 exposes USB/AUX input telemetry and
    # channel 3 node 0 exposes the active user-supply power limit.
    monitor = {}
    for key, channel, node in (
        ("usb_v", 2, 2),
        ("usb_i", 2, 3),
        ("aux_v", 2, 4),
        ("aux_i", 2, 5),
        ("supply_limit", 3, 0),
    ):
        value = ctypes.c_double()
        require(
            dwf,
            dwf.FDwfAnalogIOChannelNodeStatus(
                handle, ctypes.c_int(channel), ctypes.c_int(node), ctypes.byref(value)
            ),
            f"Reading AD3 monitor node {key}",
        )
        monitor[key] = value.value
    print(
        "AD3 monitor: "
        f"limit={monitor['supply_limit']:.3f} W, "
        f"USB={monitor['usb_v']:.3f} V/{monitor['usb_i']:.3f} A, "
        f"AUX={monitor['aux_v']:.3f} V/{monitor['aux_i']:.3f} A"
    )

    bad = [(label, target, actual) for label, target, actual in measured if abs(actual - target) > 0.5]
    if bad:
        details = ", ".join(
            f"{label} expected {target:.2f} V but read {actual:.2f} V"
            for label, target, actual in bad
        )
        raise DwfError(f"MUX supply readback is outside the 0.5 V guard band: {details}")


def read_supply_hold_snapshot(dwf, handle) -> dict[str, float]:
    """Read configured supply values and live AD3 telemetry for comparison."""
    require(dwf, dwf.FDwfAnalogIOStatus(handle), "Refreshing supply telemetry")

    snapshot = {}
    master_set = ctypes.c_int()
    master_actual = ctypes.c_int()
    require(
        dwf,
        dwf.FDwfAnalogIOEnableGet(handle, ctypes.byref(master_set)),
        "Reading configured supply master-enable",
    )
    require(
        dwf,
        dwf.FDwfAnalogIOEnableStatus(handle, ctypes.byref(master_actual)),
        "Reading actual supply master-enable",
    )
    snapshot["master_set"] = float(master_set.value)
    snapshot["master_actual"] = float(master_actual.value)

    for key, channel, node, status in (
        ("vplus_set", 0, 1, False),
        ("vminus_set", 1, 1, False),
        ("vplus_actual", 0, 1, True),
        ("vminus_actual", 1, 1, True),
        ("pcb_temp", 2, 0, True),
        ("die_temp", 2, 1, True),
        ("usb_v", 2, 2, True),
        ("usb_i", 2, 3, True),
        ("aux_v", 2, 4, True),
        ("aux_i", 2, 5, True),
        ("supply_limit", 3, 0, True),
        ("device_on", 15, 0, True),
    ):
        value = ctypes.c_double()
        if status:
            result = dwf.FDwfAnalogIOChannelNodeStatus(
                handle, ctypes.c_int(channel), ctypes.c_int(node), ctypes.byref(value)
            )
        else:
            result = dwf.FDwfAnalogIOChannelNodeGet(
                handle, ctypes.c_int(channel), ctypes.c_int(node), ctypes.byref(value)
            )
        require(dwf, result, f"Reading supply diagnostic node {key}")
        snapshot[key] = value.value

    return snapshot


def safe_shutdown(dwf, handle) -> None:
    warnings = []
    try:
        zero_wavegens(dwf, handle)
    except Exception as exc:
        warnings.append(f"could not zero W1/W2: {exc}")
    try:
        blank_address(dwf, handle)
    except Exception as exc:
        warnings.append(f"could not select blank row: {exc}")
    for channel, label in ((W1_CHANNEL, "W1"), (W2_CHANNEL, "W2")):
        try:
            dwf.FDwfAnalogOutConfigure(
                handle, ctypes.c_int(channel), ctypes.c_int(0)
            )
        except Exception as exc:
            warnings.append(f"could not stop {label}: {exc}")
    try:
        # Release address pins while MUX VDD/VSS are still valid. W1/W2 are
        # already zero, so address changes cannot light an LED.
        dwf.FDwfDigitalIOOutputEnableSet(handle, ctypes.c_int(0))
        dwf.FDwfDigitalIOConfigure(handle)
    except Exception as exc:
        warnings.append(f"could not release DIO: {exc}")
    try:
        dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0))
        dwf.FDwfAnalogIOConfigure(handle)
    except Exception as exc:
        warnings.append(f"could not disable V+/V-: {exc}")
    finally:
        dwf.FDwfDeviceClose(handle)

    print("W1/W2 stopped, mux supplies disabled, DIO released, device closed.")
    for warning in warnings:
        print(f"Warning: {warning}", file=sys.stderr)


def pulse_led(dwf, handle, row: int, col: int, logic_high: float, args) -> None:
    # Break-before-make in software: zero -> blank -> select. Then arm the
    # high-side row first and pulse the low-side column only after it settles.
    zero_wavegens(dwf, handle)
    blank_address(dwf, handle)
    select_led(dwf, handle, row, col)
    try:
        # W1 step: enable only the selected TBD62783A high-side row. W2 stays
        # low, so no TPL7407L column sink is active and the LED remains off.
        set_wavegen_pair(dwf, handle, logic_high, 0.0)
        time.sleep(args.row_lead_time)

        # W2 pulse: enable the selected TPL7407L low-side column. The target LED
        # conducts only while both W1 and W2 are high.
        set_wavegen_pair(dwf, handle, logic_high, logic_high)
        number = row * NUM_COLS + col + 1
        print(
            f"Row {row + 1:2d}, Col {col + 1} -> LED #{number:3d}: "
            f"W1 step={logic_high:.2f} V, W2 pulse={logic_high:.2f} V, "
            f"width={args.pulse_width:.4f} s"
        )
        time.sleep(args.pulse_width)

        # End the column pulse first. Keep the row high briefly so shutdown
        # order is always low-side OFF before high-side OFF.
        set_wavegen_pair(dwf, handle, logic_high, 0.0)
        time.sleep(args.row_hold_time)
    finally:
        zero_wavegens(dwf, handle)
        blank_address(dwf, handle)
    time.sleep(args.off_time)


def validate_args(args) -> float:
    if args.single:
        row_1, col_1 = args.single
        if not (1 <= row_1 <= NUM_ROWS and 1 <= col_1 <= NUM_COLS):
            raise DwfError("--single ROW COL uses 1-based rows 1-12 and columns 1-8.")
    if not 0.5 <= args.vplus <= 5.0:
        raise DwfError("--vplus must be between 0.5 and 5.0 V for the AD3.")
    if not -5.0 <= args.vminus <= -0.5:
        raise DwfError("--vminus must be between -5.0 and -0.5 V for the AD3.")
    if args.vplus < 5.0 or args.vminus > -5.0:
        raise DwfError("MUX506 requires the schematic's full +5 V/-5 V supply settings.")
    if not 2.0 <= args.logic_high <= 3.3:
        raise DwfError(
            "--logic-high must be 2.0-3.3 V: TBD62783A requires at least 2.0 V "
            "for ON, and this build limits driver logic to the AD3's 3.3 V level."
        )
    if args.pulse_width <= 0:
        raise DwfError("--pulse-width must be greater than zero.")
    if args.row_lead_time < 0 or args.row_hold_time < 0 or args.off_time < 0:
        raise DwfError("Row lead/hold and off times cannot be negative.")

    return args.logic_high


def run_energized_test(dwf, args) -> None:
    logic_high = validate_args(args)
    if args.run and not args.yes:
        answer = input("Type RUN96 to start the full 96-LED sweep: ").strip()
        if answer != "RUN96":
            print("Full sweep cancelled before opening the device or enabling any output.")
            return

    handle = None
    try:
        handle = open_first_device(dwf)
        # Turn off any state left by another application before configuring.
        require(dwf, dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0)), "Disabling V+/V-")
        require(
            dwf,
            dwf.FDwfDeviceAutoConfigureSet(handle, ctypes.c_int(0)),
            "Disabling automatic reconfiguration",
        )
        configure_wavegens_zero(dwf, handle)
        configure_dio_low_before_power(dwf, handle)
        enable_mux_supplies(dwf, handle, args.vplus, args.vminus)
        # Only after VDD/VSS are valid may DIO0-DIO3 safely drive row address
        # 15 high to select the unconnected S16 blank channel.
        blank_address(dwf, handle)
        print("MUX506 supplies valid; DIO moved to U1/S16 blank address.")

        print(
            f"Driver sequence: W1 steps to {logic_high:.2f} V, then W2 pulses to "
            f"{logic_high:.2f} V for {args.pulse_width:.4f} s."
        )
        if args.single:
            row_1, col_1 = args.single
            pulse_led(dwf, handle, row_1 - 1, col_1 - 1, logic_high, args)
        else:
            print(f"Sweeping {NUM_ROWS} x {NUM_COLS} = {NUM_ROWS * NUM_COLS} addresses.")
            for row in range(NUM_ROWS):
                for col in range(NUM_COLS):
                    pulse_led(dwf, handle, row, col, logic_high, args)
    finally:
        if handle is not None:
            safe_shutdown(dwf, handle)


def run_supply_self_test(dwf, args) -> None:
    """Test the disconnected AD3 V+/V- outputs without touching W1/W2 or DIO."""
    if args.vplus != 5.0 or args.vminus != -5.0:
        raise DwfError("The MUX supply self-test must use V+=+5.0 V and V-=-5.0 V.")

    handle = None
    try:
        handle = open_first_device(dwf)
        require(
            dwf,
            dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0)),
            "Starting the supply self-test with V+/V- disabled",
        )
        print("Supply self-test: W1/W2 and DIO remain untouched.")
        enable_mux_supplies(dwf, handle, args.vplus, args.vminus)
        print("PASS: disconnected AD3 V+/V- reached the requested +5.0 V/-5.0 V.")
    finally:
        if handle is not None:
            try:
                dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0))
                dwf.FDwfAnalogIOConfigure(handle)
            finally:
                dwf.FDwfDeviceClose(handle)
            print("Supply self-test complete: V+/V- disabled and device closed.")


def run_logic_low_supply_test(dwf, args) -> None:
    """Drive every connected control low, then test V+/V- without pulsing an LED."""
    if args.vplus != 5.0 or args.vminus != -5.0:
        raise DwfError("The logic-low supply test must use V+=+5.0 V and V-=-5.0 V.")

    handle = None
    try:
        handle = open_first_device(dwf)
        require(
            dwf,
            dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0)),
            "Starting the logic-low supply test with V+/V- disabled",
        )
        require(
            dwf,
            dwf.FDwfDeviceAutoConfigureSet(handle, ctypes.c_int(0)),
            "Disabling automatic reconfiguration",
        )
        configure_wavegens_zero(dwf, handle)
        configure_dio_low_before_power(dwf, handle)
        print("Logic-low supply test: W1/W2=0 V and DIO0-DIO6=0 before power-up.")
        enable_mux_supplies(dwf, handle, args.vplus, args.vminus)
        print("PASS: connected controls remained low and V+/V- reached +5.0 V/-5.0 V.")
    finally:
        if handle is not None:
            safe_shutdown(dwf, handle)


def run_dio_low_supply_test(dwf, args) -> None:
    """Keep W1/W2 disabled, drive DIO0-DIO6 low, then test V+/V-."""
    if args.vplus != 5.0 or args.vminus != -5.0:
        raise DwfError("The DIO-low supply test must use V+=+5.0 V and V-=-5.0 V.")

    handle = None
    try:
        handle = open_first_device(dwf)
        require(
            dwf,
            dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0)),
            "Starting the DIO-low supply test with V+/V- disabled",
        )
        require(
            dwf,
            dwf.FDwfDeviceAutoConfigureSet(handle, ctypes.c_int(0)),
            "Disabling automatic reconfiguration",
        )
        disable_wavegens(dwf, handle)
        configure_dio_low_before_power(dwf, handle)
        print("DIO-low supply test: DIO0-DIO6=0; W1/W2 hardware remains disabled.")
        enable_mux_supplies(dwf, handle, args.vplus, args.vminus)
        print("PASS: DIO-only connection remained low and V+/V- reached +5.0 V/-5.0 V.")
    finally:
        if handle is not None:
            try:
                dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0))
                dwf.FDwfAnalogIOConfigure(handle)
            finally:
                try:
                    dwf.FDwfDigitalIOOutputEnableSet(handle, ctypes.c_int(0))
                    dwf.FDwfDigitalIOConfigure(handle)
                finally:
                    dwf.FDwfDeviceClose(handle)
            print("V+/V- disabled, DIO released, W1/W2 remained disabled, device closed.")


def run_supply_hold_test(dwf, args) -> None:
    """Hold the rails on briefly and compare configured values with live readback."""
    seconds = args.hold_supply_test
    if not 1.0 <= seconds <= 15.0:
        raise DwfError("--hold-supply-test must be between 1 and 15 seconds.")
    if args.vplus != 5.0 or args.vminus != -5.0:
        raise DwfError("The supply hold test must use V+=+5.0 V and V-=-5.0 V.")

    handle = None
    snapshots = []
    try:
        handle = open_first_device(dwf)
        require(
            dwf,
            dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0)),
            "Starting the supply hold test with V+/V- disabled",
        )
        require(
            dwf,
            dwf.FDwfDeviceAutoConfigureSet(handle, ctypes.c_int(0)),
            "Disabling automatic reconfiguration",
        )
        disable_wavegens(dwf, handle)
        configure_dio_low_before_power(dwf, handle)
        print(
            f"Supply hold test: requesting +5.000 V/-5.000 V for {seconds:.1f} s; "
            "W1/W2 remain disabled and DIO0-DIO6 remain low."
        )
        configure_mux_supplies(dwf, handle, args.vplus, args.vminus)

        start = time.monotonic()
        next_sample = 0.5
        while next_sample <= seconds + 1e-9:
            remaining = start + next_sample - time.monotonic()
            if remaining > 0:
                time.sleep(remaining)
            snapshot = read_supply_hold_snapshot(dwf, handle)
            snapshots.append(snapshot)
            print(
                f"t={next_sample:4.1f} s | "
                f"set={snapshot['vplus_set']:+.3f}/{snapshot['vminus_set']:+.3f} V | "
                f"actual={snapshot['vplus_actual']:+.3f}/{snapshot['vminus_actual']:+.3f} V | "
                f"master={int(snapshot['master_set'])}/{int(snapshot['master_actual'])} | "
                f"limit={snapshot['supply_limit']:.3f} W | "
                f"USB={snapshot['usb_v']:.3f} V/{snapshot['usb_i']:.3f} A | "
                f"AD3 temp={snapshot['pcb_temp']:.1f}/{snapshot['die_temp']:.1f} C"
            )
            if snapshot["pcb_temp"] >= 70.0 or snapshot["die_temp"] >= 85.0:
                raise DwfError("AD3 temperature guard stopped the supply hold test.")
            next_sample += 0.5
    finally:
        if handle is not None:
            try:
                dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0))
                dwf.FDwfAnalogIOConfigure(handle)
            finally:
                try:
                    dwf.FDwfDigitalIOOutputEnableSet(handle, ctypes.c_int(0))
                    dwf.FDwfDigitalIOConfigure(handle)
                finally:
                    dwf.FDwfDeviceClose(handle)
            print("Supply hold test complete: V+/V- disabled, DIO released, device closed.")

    bad = [
        snapshot
        for snapshot in snapshots
        if abs(snapshot["vplus_actual"] - args.vplus) > 0.5
        or abs(snapshot["vminus_actual"] - args.vminus) > 0.5
    ]
    if bad:
        raise DwfError(
            "Supply hold test kept the +5.000 V/-5.000 V setpoints, but live readback "
            "remained outside the 0.5 V guard band."
        )
    print("PASS: live V+/V- stayed within 0.5 V of the requested rails.")


def run_positive_ramp_test(dwf, _args) -> None:
    """Ramp V+ with V- disabled and stop at the first significant droop."""
    handle = None
    droop = None
    try:
        handle = open_first_device(dwf)
        require(
            dwf,
            dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0)),
            "Starting the V+ ramp with supplies disabled",
        )
        require(
            dwf,
            dwf.FDwfDeviceAutoConfigureSet(handle, ctypes.c_int(0)),
            "Disabling automatic reconfiguration",
        )
        disable_wavegens(dwf, handle)
        configure_dio_low_before_power(dwf, handle)
        print(
            "Positive-only ramp: V- remains disabled; V+ steps by 0.5 V and "
            "stops when live readback is more than 0.25 V below its setpoint."
        )

        for step in range(1, 11):
            target = step * 0.5
            configure_positive_supply_only(dwf, handle, target)
            time.sleep(0.5)
            snapshot = read_supply_hold_snapshot(dwf, handle)
            print(
                f"target={target:4.1f} V | actual={snapshot['vplus_actual']:+.3f} V | "
                f"V- actual={snapshot['vminus_actual']:+.3f} V (disabled) | "
                f"USB={snapshot['usb_v']:.3f} V/{snapshot['usb_i']:.3f} A | "
                f"AD3 temp={snapshot['pcb_temp']:.1f}/{snapshot['die_temp']:.1f} C"
            )
            if target - snapshot["vplus_actual"] > 0.25:
                droop = (target, snapshot["vplus_actual"])
                print("Early stop: significant V+ droop detected.")
                break
            if snapshot["pcb_temp"] >= 70.0 or snapshot["die_temp"] >= 85.0:
                raise DwfError("AD3 temperature guard stopped the V+ ramp.")
    finally:
        if handle is not None:
            try:
                dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0))
                dwf.FDwfAnalogIOConfigure(handle)
            finally:
                try:
                    dwf.FDwfDigitalIOOutputEnableSet(handle, ctypes.c_int(0))
                    dwf.FDwfDigitalIOConfigure(handle)
                finally:
                    dwf.FDwfDeviceClose(handle)
            print("Positive-only ramp complete: supplies disabled, DIO released, device closed.")

    if droop is not None:
        target, actual = droop
        raise DwfError(
            f"V+ drooped at the {target:.1f} V step: live readback was {actual:.3f} V."
        )
    print("PASS: V+ followed every step through 5.0 V with V- disabled.")


def run_startup_diagnostics(dwf, args) -> None:
    """Isolate supply-only, Wavegen-zero, and DIO-low startup loading."""

    phases = (
        ("A: V+/V- only", lambda _d, _h: None),
        ("B: W1/W2 at 0 V plus V+/V-", configure_wavegens_zero),
        ("C: DIO0-DIO6 low plus V+/V-", configure_dio_low_before_power),
    )
    results = []

    for name, setup in phases:
        print(f"\n--- Startup diagnostic {name} ---")
        handle = None
        passed = False
        try:
            handle = open_first_device(dwf)
            require(
                dwf,
                dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0)),
                "Starting diagnostic with V+/V- disabled",
            )
            require(
                dwf,
                dwf.FDwfDeviceAutoConfigureSet(handle, ctypes.c_int(0)),
                "Disabling automatic reconfiguration",
            )
            setup(dwf, handle)
            enable_mux_supplies(dwf, handle, args.vplus, args.vminus)
            passed = True
            print(f"PASS: {name}")
        except DwfError as exc:
            print(f"FAIL: {name}: {exc}")
        finally:
            if handle is not None:
                # Stop only W1/W2; never use AnalogOut channel -1 on AD3.
                for channel in (W1_CHANNEL, W2_CHANNEL):
                    try:
                        dwf.FDwfAnalogOutConfigure(
                            handle, ctypes.c_int(channel), ctypes.c_int(0)
                        )
                    except Exception:
                        pass
                try:
                    dwf.FDwfDigitalIOOutputEnableSet(handle, ctypes.c_int(0))
                    dwf.FDwfDigitalIOConfigure(handle)
                except Exception:
                    pass
                try:
                    dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0))
                    dwf.FDwfAnalogIOConfigure(handle)
                finally:
                    dwf.FDwfDeviceClose(handle)
                print("Diagnostic phase shut down.")
        results.append((name, passed))
        time.sleep(0.5)

    print("\nStartup diagnostic summary:")
    for name, passed in results:
        print(f"  {'PASS' if passed else 'FAIL'} - {name}")
    if not all(passed for _, passed in results):
        raise DwfError("Startup diagnostics found a failing subsystem; sweep remains blocked.")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--detect", action="store_true", help="detect devices only (default)")
    mode.add_argument(
        "--supply-test",
        action="store_true",
        help="test disconnected V+/V- only; does not enable W1/W2 or DIO",
    )
    mode.add_argument(
        "--diagnose-startup",
        action="store_true",
        help="isolate supply-only, W1/W2-zero, and DIO-low startup loading",
    )
    mode.add_argument(
        "--logic-low-supply-test",
        action="store_true",
        help="drive W1/W2 and DIO0-DIO6 low, then test connected V+/V- without an LED pulse",
    )
    mode.add_argument(
        "--dio-low-supply-test",
        action="store_true",
        help="keep W1/W2 disabled, drive DIO0-DIO6 low, then test connected V+/V-",
    )
    mode.add_argument(
        "--hold-supply-test",
        type=float,
        metavar="SECONDS",
        help="hold +5 V/-5 V for 1-15 seconds and log setpoints versus live readback",
    )
    mode.add_argument(
        "--positive-ramp-test",
        action="store_true",
        help="ramp V+ from 0.5 V to 5.0 V with V- disabled and stop on droop",
    )
    mode.add_argument(
        "--single",
        nargs=2,
        type=int,
        metavar=("ROW", "COL"),
        help="pulse one LED using 1-based ROW 1-12 and COL 1-8",
    )
    mode.add_argument("--run", action="store_true", help="sweep all 96 LED addresses")
    parser.add_argument(
        "--logic-high",
        type=float,
        default=3.3,
        help="active-high voltage sent through both muxes to the driver inputs (2.0-3.3 V)",
    )
    parser.add_argument("--vplus", type=float, default=5.0, help="MUX506 VDD supply")
    parser.add_argument("--vminus", type=float, default=-5.0, help="MUX506 VSS supply")
    parser.add_argument(
        "--row-lead-time",
        type=float,
        default=0.010,
        help="seconds from W1 row step to W2 pulse",
    )
    parser.add_argument(
        "--pulse-width",
        type=float,
        default=0.150,
        help="seconds W2 remains high while W1 is high",
    )
    parser.add_argument(
        "--row-hold-time",
        type=float,
        default=0.005,
        help="seconds W1 remains high after W2 returns low",
    )
    parser.add_argument("--off-time", type=float, default=0.05, help="blank interval seconds")
    parser.add_argument("--yes", action="store_true", help="skip RUN96 prompt for full sweep")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        dwf = load_dwf()
        if args.supply_test:
            run_supply_self_test(dwf, args)
            return 0
        if args.diagnose_startup:
            run_startup_diagnostics(dwf, args)
            return 0
        if args.logic_low_supply_test:
            run_logic_low_supply_test(dwf, args)
            return 0
        if args.dio_low_supply_test:
            run_dio_low_supply_test(dwf, args)
            return 0
        if args.hold_supply_test is not None:
            run_supply_hold_test(dwf, args)
            return 0
        if args.positive_ramp_test:
            run_positive_ramp_test(dwf, args)
            return 0
        if not args.single and not args.run:
            enumerate_devices(dwf)
            return 0
        run_energized_test(dwf, args)
        return 0
    except DwfError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted by user; shutdown sequence completed.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
