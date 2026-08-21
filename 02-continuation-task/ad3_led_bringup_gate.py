"""Guarded entry point for the existing AD3 LED-matrix controller.

The preflight mode never requests an LED pulse.  Single-LED mode is limited
to one 0.1-5 ms pulse and requires explicit UV-safety and repair confirmations.
"""

from __future__ import annotations

import argparse
import ctypes
import importlib.util
from pathlib import Path
from types import SimpleNamespace


CONTROLLER_PATH = (
    Path(__file__).resolve().parent.parent
    / "01-original-task"
    / "outputs"
    / "96-Well-Plate-LED-Matrix"
    / "led_matrix_test.py"
)


def load_controller():
    spec = importlib.util.spec_from_file_location("verified_led_matrix_test", CONTROLLER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load controller from {CONTROLLER_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def install_power_limit(controller, power_limit_w: float) -> None:
    original = controller.configure_mux_supplies

    def limited_configure_mux_supplies(dwf, handle, vplus: float, vminus: float) -> None:
        controller.require(
            dwf,
            dwf.FDwfAnalogIOChannelNodeSet(
                handle,
                ctypes.c_int(3),
                ctypes.c_int(0),
                ctypes.c_double(power_limit_w),
            ),
            f"Setting user-supply power limit to {power_limit_w:.3f} W",
        )
        original(dwf, handle, vplus, vminus)

    controller.configure_mux_supplies = limited_configure_mux_supplies


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--preflight",
        action="store_true",
        help="W1/W2=0 V and DIO0-DIO6=0 before a guarded +/-5 V rail check",
    )
    mode.add_argument(
        "--single",
        nargs=2,
        type=int,
        metavar=("ROW", "COL"),
        help="request exactly one short pulse at a 1-based matrix address",
    )
    parser.add_argument(
        "--power-limit-w",
        type=float,
        default=0.6,
        help="0 selects Auto; otherwise use 0.6-10.0 W",
    )
    parser.add_argument("--pulse-width-ms", type=float, default=1.0)
    parser.add_argument("--confirm-uv-protection", action="store_true")
    parser.add_argument("--confirm-board-repaired", action="store_true")
    args = parser.parse_args(argv)

    if args.power_limit_w != 0.0 and not 0.6 <= args.power_limit_w <= 10.0:
        parser.error("--power-limit-w must be 0 (Auto) or between 0.6 and 10.0 W")
    if not 0.1 <= args.pulse_width_ms <= 5.0:
        parser.error("--pulse-width-ms must be between 0.1 and 5.0 ms")
    if args.single:
        row, col = args.single
        if not 1 <= row <= 12 or not 1 <= col <= 8:
            parser.error("--single uses rows 1-12 and columns 1-8")
        if not args.confirm_uv_protection:
            parser.error("--single requires --confirm-uv-protection")
        if not args.confirm_board_repaired:
            parser.error("--single requires --confirm-board-repaired")
    return args


def run(args) -> int:
    controller = load_controller()
    install_power_limit(controller, args.power_limit_w)
    dwf = controller.load_dwf()

    if args.preflight:
        controller.run_logic_low_supply_test(
            dwf,
            SimpleNamespace(vplus=5.0, vminus=-5.0),
        )
        return 0

    row, col = args.single
    controller.run_energized_test(
        dwf,
        SimpleNamespace(
            single=[row, col],
            run=False,
            yes=False,
            logic_high=3.3,
            vplus=5.0,
            vminus=-5.0,
            row_lead_time=0.010,
            pulse_width=args.pulse_width_ms / 1000.0,
            row_hold_time=0.001,
            off_time=0.050,
        ),
    )
    return 0


def main() -> int:
    try:
        return run(parse_args())
    except Exception as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
