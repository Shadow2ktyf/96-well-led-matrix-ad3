import ctypes
import unittest

import ad3_power_only_diagnostic as diagnostic


def number(value):
    return value.value if hasattr(value, "value") else value


class FakeDwf:
    def __init__(self):
        self.calls = []
        self.status = {
            (0, 1): 5.0,
            (1, 1): -5.0,
            (2, 0): 25.0,
            (2, 1): 35.0,
            (2, 2): 5.0,
            (2, 3): 0.66,
            (2, 4): 0.0,
            (2, 5): 0.0,
            (2, 6): 0.9,
            (2, 7): 0.0,
            (3, 0): 5.5,
            (15, 0): 1.0,
        }

    def FDwfDeviceOpen(self, index, handle_pointer):
        self.calls.append(("open", number(index)))
        ctypes.cast(handle_pointer, ctypes.POINTER(ctypes.c_int))[0] = 1
        return 1

    def FDwfDeviceAutoConfigureSet(self, handle, enabled):
        self.calls.append(("auto_config", number(enabled)))
        return 1

    def FDwfAnalogIOEnableSet(self, handle, enabled):
        self.calls.append(("master", number(enabled)))
        return 1

    def FDwfAnalogIOConfigure(self, handle):
        self.calls.append(("configure",))
        return 1

    def FDwfAnalogIOChannelNodeSet(self, handle, channel, node, value):
        self.calls.append(("node_set", number(channel), number(node), number(value)))
        return 1

    def FDwfAnalogIOChannelNodeGet(self, handle, channel, node, value_pointer):
        key = (number(channel), number(node))
        configured = 0.0 if key == (3, 0) else self.status[key]
        ctypes.cast(value_pointer, ctypes.POINTER(ctypes.c_double))[0] = configured
        self.calls.append(("node_get", *key))
        return 1

    def FDwfAnalogIOStatus(self, handle):
        self.calls.append(("status",))
        return 1

    def FDwfAnalogIOChannelNodeStatus(self, handle, channel, node, value_pointer):
        key = (number(channel), number(node))
        ctypes.cast(value_pointer, ctypes.POINTER(ctypes.c_double))[0] = self.status[key]
        self.calls.append(("node_status", *key))
        return 1

    def FDwfDeviceClose(self, handle):
        self.calls.append(("close",))

    def FDwfGetLastErrorMsg(self, message):
        message.value = b"fake error"


class PowerOnlyDiagnosticTests(unittest.TestCase):
    def test_supply_configuration_uses_correct_nodes_and_auto_limit(self):
        fake = FakeDwf()
        handle = ctypes.c_int(1)
        diagnostic.configure_no_load_supplies(fake, handle)
        node_sets = [call for call in fake.calls if call[0] == "node_set"]
        self.assertEqual(
            node_sets,
            [
                ("node_set", 3, 0, 0.0),
                ("node_set", 0, 0, 1.0),
                ("node_set", 0, 1, 5.0),
                ("node_set", 1, 0, 1.0),
                ("node_set", 1, 1, -5.0),
            ],
        )
        self.assertEqual(fake.calls[-2:], [("master", 1), ("configure",)])

    def test_monitor_mode_never_enables_user_supplies(self):
        fake = FakeDwf()
        args = diagnostic.parse_args([])
        self.assertEqual(diagnostic.run(args, fake), 0)
        self.assertNotIn(("master", 1), fake.calls)
        self.assertNotIn("FDwfDigitalIO", repr(fake.calls))
        self.assertNotIn("FDwfAnalogOut", repr(fake.calls))
        self.assertEqual(fake.calls[-3:], [("master", 0), ("configure",), ("close",)])

    def test_supply_test_requires_explicit_disconnection_confirmation(self):
        with self.assertRaises(SystemExit):
            diagnostic.parse_args(["--supply-test"])

    def test_board_power_test_requires_power_only_confirmation(self):
        with self.assertRaises(SystemExit):
            diagnostic.parse_args(
                ["--board-power-only-test", "--duration", "1", "--interval", "0.1"]
            )

    def test_board_power_test_accepts_short_guarded_duration(self):
        args = diagnostic.parse_args(
            [
                "--board-power-only-test",
                "--confirm-power-only-wiring",
                "--duration",
                "1",
                "--interval",
                "0.1",
            ]
        )
        self.assertTrue(args.board_power_only_test)
        self.assertEqual(args.duration, 1.0)

    def test_positive_ramp_requires_positive_only_confirmation(self):
        with self.assertRaises(SystemExit):
            diagnostic.parse_args(["--board-positive-ramp"])

    def test_positive_only_configuration_disables_negative_supply(self):
        fake = FakeDwf()
        handle = ctypes.c_int(1)
        diagnostic.configure_positive_supply_only(fake, handle, 2.5)
        node_sets = [call for call in fake.calls if call[0] == "node_set"]
        self.assertEqual(
            node_sets,
            [
                ("node_set", 3, 0, 0.0),
                ("node_set", 0, 0, 1.0),
                ("node_set", 0, 1, 2.5),
                ("node_set", 1, 0, 0.0),
            ],
        )
        self.assertEqual(fake.calls[-2:], [("master", 1), ("configure",)])

    def test_auto_limit_check_keeps_supplies_off_and_reads_auto_request(self):
        fake = FakeDwf()
        args = diagnostic.parse_args(["--auto-limit-check"])
        self.assertEqual(diagnostic.run(args, fake), 0)
        self.assertIn(("node_set", 3, 0, 0.0), fake.calls)
        self.assertIn(("node_get", 3, 0), fake.calls)
        self.assertNotIn(("master", 1), fake.calls)

    def test_voltage_guard_rejects_droop(self):
        snapshot = diagnostic.Snapshot(
            vplus=3.45,
            vminus=-5.0,
            pcb_temp=25.0,
            die_temp=35.0,
            usb_v=5.0,
            usb_i=0.7,
            aux_v=0.0,
            aux_i=0.0,
            cc1_v=0.9,
            cc2_v=0.0,
            supply_limit_w=5.5,
            device_on=1.0,
        )
        with self.assertRaises(diagnostic.DwfError):
            diagnostic.validate_no_load_snapshot(snapshot, 5.0, -5.0)


if __name__ == "__main__":
    unittest.main()
