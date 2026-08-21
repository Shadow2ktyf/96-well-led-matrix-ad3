"""Power-only diagnostic for the Digilent Analog Discovery 3.

This program intentionally does not configure or touch Digital I/O, W1, W2,
or any LED-selection signal.  Its default mode keeps the user supplies off and
only prints AD3 system-monitor values.  The optional no-load supply test must
be explicitly acknowledged on the command line.
"""

from __future__ import annotations

import argparse
import ctypes
import os
import sys
import time
from dataclasses import dataclass


HDWF_NONE = 0
AUTO_POWER_LIMIT_W = 0.0


class DwfError(RuntimeError):
    """Raised when a WaveForms SDK call fails."""


def load_dwf():
    if sys.platform.startswith("win"):
        candidates = (
            os.path.join(
                os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                "Digilent",
                "WaveForms3",
                "dwf.dll",
            ),
            "dwf.dll",
        )
        errors = []
        for candidate in candidates:
            try:
                return ctypes.cdll.LoadLibrary(candidate)
            except OSError as exc:
                errors.append(f"{candidate}: {exc}")
        raise DwfError("Could not load dwf.dll:\n" + "\n".join(errors))
    if sys.platform.startswith("darwin"):
        return ctypes.cdll.LoadLibrary("/Library/Frameworks/dwf.framework/dwf")
    return ctypes.cdll.LoadLibrary("libdwf.so")


def require(dwf, result, action: str) -> None:
    if result:
        return
    message = ctypes.create_string_buffer(512)
    dwf.FDwfGetLastErrorMsg(message)
    detail = message.value.decode(errors="replace") or "unknown SDK error"
    raise DwfError(f"{action} failed: {detail}")


def open_first_device(dwf) -> ctypes.c_int:
    handle = ctypes.c_int(HDWF_NONE)
    require(
        dwf,
        dwf.FDwfDeviceOpen(ctypes.c_int(-1), ctypes.byref(handle)),
        "Opening the first Digilent device",
    )
    if handle.value == HDWF_NONE:
        raise DwfError("No Digilent device is available")
    return handle


def commit_analog_io(dwf, handle) -> None:
    require(dwf, dwf.FDwfAnalogIOConfigure(handle), "Applying AnalogIO configuration")


def stage_user_supplies_off(dwf, handle) -> None:
    """Disable V+/V- before reading or changing their configuration."""
    require(
        dwf,
        dwf.FDwfDeviceAutoConfigureSet(handle, ctypes.c_int(0)),
        "Disabling SDK auto-configuration",
    )
    require(
        dwf,
        dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0)),
        "Disabling the V+/V- master switch",
    )
    commit_analog_io(dwf, handle)


def set_node(dwf, handle, channel: int, node: int, value: float, action: str) -> None:
    require(
        dwf,
        dwf.FDwfAnalogIOChannelNodeSet(
            handle,
            ctypes.c_int(channel),
            ctypes.c_int(node),
            ctypes.c_double(value),
        ),
        action,
    )


def configure_no_load_supplies(
    dwf,
    handle,
    vplus: float = 5.0,
    vminus: float = -5.0,
    power_limit_w: float = AUTO_POWER_LIMIT_W,
) -> None:
    """Select the requested power limit and correctly configure both rails."""
    set_node(
        dwf,
        handle,
        3,
        0,
        power_limit_w,
        "Selecting the user-supply power limit",
    )
    set_node(dwf, handle, 0, 0, 1.0, "Enabling V+")
    set_node(dwf, handle, 0, 1, vplus, "Setting the V+ voltage")
    set_node(dwf, handle, 1, 0, 1.0, "Enabling V-")
    set_node(dwf, handle, 1, 1, vminus, "Setting the V- voltage")
    require(
        dwf,
        dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(1)),
        "Enabling the V+/V- master switch",
    )
    commit_analog_io(dwf, handle)


def configure_positive_supply_only(
    dwf,
    handle,
    vplus: float,
    power_limit_w: float = AUTO_POWER_LIMIT_W,
) -> None:
    """Enable only V+ while keeping V- disabled at the requested power limit."""
    set_node(
        dwf,
        handle,
        3,
        0,
        power_limit_w,
        "Selecting the user-supply power limit",
    )
    set_node(dwf, handle, 0, 0, 1.0, "Enabling V+")
    set_node(dwf, handle, 0, 1, vplus, "Setting the V+ voltage")
    set_node(dwf, handle, 1, 0, 0.0, "Disabling V-")
    require(
        dwf,
        dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(1)),
        "Enabling the user-supply master switch",
    )
    commit_analog_io(dwf, handle)


def read_status_node(dwf, handle, channel: int, node: int, label: str) -> float:
    value = ctypes.c_double()
    require(
        dwf,
        dwf.FDwfAnalogIOChannelNodeStatus(
            handle,
            ctypes.c_int(channel),
            ctypes.c_int(node),
            ctypes.byref(value),
        ),
        f"Reading {label}",
    )
    return value.value


def read_configured_node(dwf, handle, channel: int, node: int, label: str) -> float:
    value = ctypes.c_double()
    require(
        dwf,
        dwf.FDwfAnalogIOChannelNodeGet(
            handle,
            ctypes.c_int(channel),
            ctypes.c_int(node),
            ctypes.byref(value),
        ),
        f"Reading configured {label}",
    )
    return value.value


@dataclass(frozen=True)
class Snapshot:
    vplus: float
    vminus: float
    pcb_temp: float
    die_temp: float
    usb_v: float
    usb_i: float
    aux_v: float
    aux_i: float
    cc1_v: float
    cc2_v: float
    supply_limit_w: float
    device_on: float


def read_snapshot(dwf, handle) -> Snapshot:
    require(dwf, dwf.FDwfAnalogIOStatus(handle), "Refreshing AD3 status")
    values = {
        "vplus": read_status_node(dwf, handle, 0, 1, "V+"),
        "vminus": read_status_node(dwf, handle, 1, 1, "V-"),
        "pcb_temp": read_status_node(dwf, handle, 2, 0, "PCB temperature"),
        "die_temp": read_status_node(dwf, handle, 2, 1, "FPGA temperature"),
        "usb_v": read_status_node(dwf, handle, 2, 2, "VUSB"),
        "usb_i": read_status_node(dwf, handle, 2, 3, "IUSB"),
        "aux_v": read_status_node(dwf, handle, 2, 4, "VAUX"),
        "aux_i": read_status_node(dwf, handle, 2, 5, "IAUX"),
        "cc1_v": read_status_node(dwf, handle, 2, 6, "USB CC1"),
        "cc2_v": read_status_node(dwf, handle, 2, 7, "USB CC2"),
        "supply_limit_w": read_status_node(dwf, handle, 3, 0, "user-supply limit"),
        "device_on": read_status_node(dwf, handle, 15, 0, "device power state"),
    }
    return Snapshot(**values)


def print_snapshot(elapsed: float, snapshot: Snapshot) -> None:
    print(
        f"t={elapsed:4.1f}s | limit={snapshot.supply_limit_w:.3f} W | "
        f"V+={snapshot.vplus:+.3f} V V-={snapshot.vminus:+.3f} V | "
        f"USB={snapshot.usb_v:.3f} V/{snapshot.usb_i:.3f} A | "
        f"CC1/CC2={snapshot.cc1_v:.3f}/{snapshot.cc2_v:.3f} V | "
        f"AUX={snapshot.aux_v:.3f} V/{snapshot.aux_i:.3f} A | "
        f"temp={snapshot.pcb_temp:.1f}/{snapshot.die_temp:.1f} C | "
        f"device={'ON' if snapshot.device_on else 'OFF'}"
    )


def validate_no_load_snapshot(snapshot: Snapshot, vplus: float, vminus: float) -> None:
    if snapshot.pcb_temp >= 70.0 or snapshot.die_temp >= 85.0:
        raise DwfError("Temperature guard stopped the diagnostic")
    errors = []
    if abs(snapshot.vplus - vplus) > 0.25:
        errors.append(f"V+ expected {vplus:+.3f} V, read {snapshot.vplus:+.3f} V")
    if abs(snapshot.vminus - vminus) > 0.25:
        errors.append(f"V- expected {vminus:+.3f} V, read {snapshot.vminus:+.3f} V")
    if errors:
        raise DwfError("No-load voltage guard failed: " + "; ".join(errors))


def safe_shutdown(dwf, handle) -> list[str]:
    warnings = []
    if handle is None:
        return warnings
    try:
        result = dwf.FDwfAnalogIOEnableSet(handle, ctypes.c_int(0))
        if not result:
            warnings.append("could not disable the V+/V- master switch")
        result = dwf.FDwfAnalogIOConfigure(handle)
        if not result:
            warnings.append("could not commit V+/V- shutdown")
    except Exception as exc:  # best-effort shutdown must continue to close
        warnings.append(f"shutdown exception: {exc}")
    finally:
        dwf.FDwfDeviceClose(handle)
    return warnings


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="AD3 power-only diagnostic; never touches DIO, W1, or W2."
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--auto-limit-check",
        action="store_true",
        help="keep V+/V- off, request Auto limit, and compare setting with status",
    )
    modes.add_argument(
        "--supply-test",
        action="store_true",
        help="briefly enable unloaded V+=+5 V and V-=-5 V",
    )
    modes.add_argument(
        "--board-power-only-test",
        action="store_true",
        help="briefly enable V+/V- with only the PCB power pins connected",
    )
    modes.add_argument(
        "--board-positive-ramp",
        action="store_true",
        help="ramp V+ with only PCB V+ and GND connected; keep V- disabled",
    )
    parser.add_argument(
        "--confirm-ad3-only",
        action="store_true",
        help="confirm that nothing is connected to any AD3 pin",
    )
    parser.add_argument(
        "--confirm-power-only-wiring",
        action="store_true",
        help="confirm that the PCB has only V+, V-, and GND connected",
    )
    parser.add_argument(
        "--confirm-positive-only-wiring",
        action="store_true",
        help="confirm that the PCB has only V+ and GND connected",
    )
    parser.add_argument("--duration", type=float, default=3.0)
    parser.add_argument("--interval", type=float, default=0.5)
    parser.add_argument(
        "--power-limit-w",
        type=float,
        default=AUTO_POWER_LIMIT_W,
        help="user-supply power limit in watts; 0 selects Auto",
    )
    args = parser.parse_args(argv)
    if args.supply_test and not args.confirm_ad3_only:
        parser.error("--supply-test requires --confirm-ad3-only")
    if args.board_power_only_test and not args.confirm_power_only_wiring:
        parser.error(
            "--board-power-only-test requires --confirm-power-only-wiring"
        )
    if args.board_positive_ramp and not args.confirm_positive_only_wiring:
        parser.error(
            "--board-positive-ramp requires --confirm-positive-only-wiring"
        )
    if args.board_power_only_test:
        if not 0.2 <= args.duration <= 2.0:
            parser.error("loaded --duration must be between 0.2 and 2 seconds")
    elif not 1.0 <= args.duration <= 10.0:
        parser.error("--duration must be between 1 and 10 seconds")
    if not 0.1 <= args.interval <= min(2.0, args.duration):
        parser.error("--interval must be between 0.1 and 2 seconds")
    if args.power_limit_w != AUTO_POWER_LIMIT_W and not 0.6 <= args.power_limit_w <= 10.0:
        parser.error("--power-limit-w must be 0 (Auto) or between 0.6 and 10.0 W")
    return args


def run(args: argparse.Namespace, dwf=None) -> int:
    dwf = load_dwf() if dwf is None else dwf
    handle = None
    try:
        handle = open_first_device(dwf)
        stage_user_supplies_off(dwf, handle)
        if args.auto_limit_check:
            set_node(
                dwf,
                handle,
                3,
                0,
                AUTO_POWER_LIMIT_W,
                "Selecting the automatic user-supply power limit",
            )
            commit_analog_io(dwf, handle)
            configured = read_configured_node(
                dwf, handle, 3, 0, "user-supply limit request"
            )
            snapshot = read_snapshot(dwf, handle)
            print("Auto-limit check: V+/V- are disabled; DIO/W1/W2 are untouched.")
            print(f"Configured limit request={configured:.3f} (0 means Auto).")
            print_snapshot(0.0, snapshot)
            return 0
        if not (
            args.supply_test
            or args.board_power_only_test
            or args.board_positive_ramp
        ):
            snapshot = read_snapshot(dwf, handle)
            print("Monitor-only mode: V+/V- are disabled; DIO/W1/W2 are untouched.")
            print_snapshot(0.0, snapshot)
            return 0

        if args.board_positive_ramp:
            print(
                "Guarded positive-only ramp: only PCB V+ and GND may be connected; "
                "V- is disabled and DIO/W1/W2 remain untouched."
            )
            for step in range(1, 11):
                requested = step * 0.5
                configure_positive_supply_only(
                    dwf,
                    handle,
                    requested,
                    power_limit_w=args.power_limit_w,
                )
                time.sleep(0.5)
                snapshot = read_snapshot(dwf, handle)
                print_snapshot(requested, snapshot)
                if snapshot.pcb_temp >= 70.0 or snapshot.die_temp >= 85.0:
                    raise DwfError("Temperature guard stopped the positive-only ramp")
                droop = requested - snapshot.vplus
                if droop > 0.25:
                    print(
                        f"STOP: requested V+={requested:.3f} V, "
                        f"actual={snapshot.vplus:.3f} V, droop={droop:.3f} V."
                    )
                    return 2
            print("PASS: V+ reached 5.000 V without exceeding the droop guard.")
            return 0

        if args.board_power_only_test:
            print(
                "Guarded PCB power-only test: only V+, V-, and GND may be connected; "
                "DIO/W1/W2 remain untouched."
            )
        else:
            print("No-load supply test: no AD3 pin may be connected to the PCB or another load.")
        configure_no_load_supplies(
            dwf,
            handle,
            power_limit_w=args.power_limit_w,
        )
        started = time.monotonic()
        next_sample = args.interval
        while next_sample <= args.duration + 1e-9:
            delay = started + next_sample - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            snapshot = read_snapshot(dwf, handle)
            print_snapshot(next_sample, snapshot)
            validate_no_load_snapshot(snapshot, 5.0, -5.0)
            next_sample += args.interval
        load_label = "PCB-loaded" if args.board_power_only_test else "unloaded"
        print(f"PASS: {load_label} V+/V- remained within the 0.25 V guard band.")
        return 0
    except DwfError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        for warning in safe_shutdown(dwf, handle):
            print(f"WARNING: {warning}", file=sys.stderr)


def main() -> int:
    return run(parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
