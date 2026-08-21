import ctypes
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import led_matrix_test as matrix


class FakeSupplyDwf:
    def __init__(self):
        self.node_sets = []
        self.configure_calls = 0

    def FDwfAnalogIOChannelNodeSet(self, _handle, channel, node, value):
        self.node_sets.append((channel.value, node.value, value.value))
        return 1

    def FDwfAnalogIOEnableSet(self, _handle, enabled):
        self.master_enabled = enabled.value
        return 1

    def FDwfAnalogIOConfigure(self, _handle):
        self.configure_calls += 1
        return 1

    def FDwfAnalogIOStatus(self, _handle):
        return 1

    def FDwfAnalogIOChannelNodeStatus(self, _handle, channel, _node, output):
        target = 5.0 if channel.value == 0 else -5.0
        ctypes.cast(output, ctypes.POINTER(ctypes.c_double)).contents.value = target
        return 1


class FakeWavegenDwf:
    def __init__(self):
        self.offsets = []
        self.configures = []

    def FDwfAnalogOutNodeOffsetSet(self, _handle, channel, node, value):
        self.offsets.append((channel.value, node.value, value.value))
        return 1

    def FDwfAnalogOutConfigure(self, _handle, channel, start):
        self.configures.append((channel.value, start.value))
        return 1


class FakeDigitalDwf:
    def __init__(self):
        self.events = []

    def FDwfDigitalIOReset(self, _handle):
        self.events.append("reset")
        return 1

    def FDwfDigitalIOOutputEnableSet(self, _handle, mask):
        self.events.append(("enable", mask.value))
        return 1

    def FDwfDigitalIOOutputSet(self, _handle, value):
        self.events.append(("value", value.value))
        return 1

    def FDwfDigitalIOConfigure(self, _handle):
        self.events.append("configure")
        return 1

class AddressTests(unittest.TestCase):
    def test_s1_is_zero_address(self):
        self.assertEqual(matrix.address_value(0, 0), 0x00)

    def test_row_12_column_8_address(self):
        self.assertEqual(matrix.address_value(11, 7), 0x7B)

    def test_blank_is_u1_s16_not_led_one(self):
        self.assertEqual(matrix.address_value(matrix.BLANK_ROW, 0), 0x0F)
        self.assertNotEqual(matrix.address_value(matrix.BLANK_ROW, 0), 0)


class DriveTests(unittest.TestCase):
    def test_unpowered_mux_address_inputs_are_all_low(self):
        fake = FakeDigitalDwf()
        matrix.configure_dio_low_before_power(fake, ctypes.c_int(1))
        self.assertEqual(
            fake.events,
            ["reset", ("enable", matrix.DIO_MASK), ("value", 0), "configure"],
        )

    def test_pair_applies_active_high_to_w1_and_w2_together(self):
        fake = FakeWavegenDwf()
        matrix.set_wavegen_pair(fake, ctypes.c_int(1), 3.3, 3.3)
        self.assertEqual(fake.offsets, [(0, 0, 3.3), (1, 0, 3.3)])
        self.assertEqual(fake.configures, [(0, 1), (1, 1)])

    @patch("led_matrix_test.time.sleep", return_value=None)
    def test_mux_supply_enable_and_voltage_nodes(self, _sleep):
        fake = FakeSupplyDwf()
        matrix.enable_mux_supplies(fake, ctypes.c_int(1), 5.0, -5.0)
        self.assertEqual(
            fake.node_sets,
            [(0, 0, 1.0), (0, 1, 5.0), (1, 0, 1.0), (1, 1, -5.0)],
        )
        self.assertEqual(fake.master_enabled, 1)
        self.assertEqual(fake.configure_calls, 1)

    def test_positive_only_supply_keeps_negative_channel_disabled(self):
        fake = FakeSupplyDwf()
        matrix.configure_positive_supply_only(fake, ctypes.c_int(1), 2.5)
        self.assertEqual(
            fake.node_sets,
            [(0, 0, 1.0), (0, 1, 2.5), (1, 0, 0.0), (1, 1, -5.0)],
        )
        self.assertEqual(fake.master_enabled, 1)
        self.assertEqual(fake.configure_calls, 1)

    def test_row_step_precedes_column_pulse_and_column_turns_off_first(self):
        events = []
        args = SimpleNamespace(
            row_lead_time=0.010,
            pulse_width=0.150,
            row_hold_time=0.005,
            off_time=0.050,
        )

        with (
            patch.object(matrix, "zero_wavegens", side_effect=lambda *_: events.append("zero")),
            patch.object(matrix, "blank_address", side_effect=lambda *_: events.append("blank")),
            patch.object(
                matrix,
                "select_led",
                side_effect=lambda _d, _h, row, col: events.append(("select", row, col)),
            ),
            patch.object(
                matrix,
                "set_wavegen_pair",
                side_effect=lambda _d, _h, w1, w2: events.append(("drive", w1, w2)),
            ),
            patch.object(
                matrix.time,
                "sleep",
                side_effect=lambda seconds: events.append(("sleep", seconds)),
            ),
        ):
            matrix.pulse_led(object(), object(), 2, 4, 3.3, args)

        self.assertEqual(
            events,
            [
                "zero",
                "blank",
                ("select", 2, 4),
                ("drive", 3.3, 0.0),
                ("sleep", 0.010),
                ("drive", 3.3, 3.3),
                ("sleep", 0.150),
                ("drive", 3.3, 0.0),
                ("sleep", 0.005),
                "zero",
                "blank",
                ("sleep", 0.050),
            ],
        )


if __name__ == "__main__":
    unittest.main()
