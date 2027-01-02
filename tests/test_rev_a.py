import unittest
from unittest.mock import Mock, patch
from pathlib import Path

from lidar3d import hardware
from lidar3d.cli import main
from lidar3d.power import ADS1115, BATTERY_SCALE, adc_volts


class RevATests(unittest.TestCase):
    def test_motor_never_requests_home_as_output(self):
        chip, pwm = Mock(), Mock()
        chip.get_line.side_effect = lambda n: Mock(name=f"line{n}")
        g = Mock()
        g.Chip.return_value = chip
        with patch.object(hardware, "_gpiod", return_value=g), patch.object(hardware, "SysfsPWM", return_value=pwm):
            with hardware.MotorOutput("chip", Path("/unused")) as motor:
                motor.start("forward", 80)
                pwm.duty.assert_called_with(80)
                motor.stop()
                motor.ain1.set_value.assert_called_with(0)
                motor.ain2.set_value.assert_called_with(0)
            self.assertEqual([c.args[0] for c in chip.get_line.call_args_list], [1, 2])
            pwm.duty.assert_called_with(0)
            pwm.enable.assert_called_with(False)

    def test_stop_attempts_all_actions_after_failure(self):
        pwm = Mock()
        with patch.object(hardware, "SysfsPWM", return_value=pwm):
            motor = hardware.MotorOutput("chip", Path("/unused"))
            motor.pwm_prepared = True
            motor.ain1, motor.ain2 = Mock(), Mock()
            motor.ain1.set_value.side_effect = OSError("fault")
            with self.assertRaises(RuntimeError):
                motor.stop()
            motor.ain2.set_value.assert_called_once_with(0)
            pwm.duty.assert_called_once_with(0)
            pwm.enable.assert_called_once_with(False)

    def test_home_is_input_and_active_low(self):
        g = Mock()
        chip = g.Chip.return_value
        line = chip.get_line.return_value
        with patch.object(hardware, "_gpiod", return_value=g):
            with hardware.HomeInput("chip") as home:
                chip.get_line.assert_called_once_with(8)
                self.assertEqual(line.request.call_args.kwargs["type"], g.LINE_REQ_DIR_IN)
                line.get_value.return_value = 0
                self.assertTrue(home.active())
                line.get_value.return_value = 1
                self.assertFalse(home.active())

    def test_indicator_cleared_on_exception(self):
        g = Mock()
        chip = g.Chip.return_value
        line = chip.get_line.return_value
        with patch.object(hardware, "_gpiod", return_value=g):
            with self.assertRaises(RuntimeError):
                with hardware.ScanIndicator("chip") as led:
                    chip.get_line.assert_called_once_with(3)
                    led.set(True)
                    raise RuntimeError("capture failed")
            line.set_value.assert_called_with(0)
            line.release.assert_called_once()

    def test_ads1115_two_channels_and_nominal_scaling(self):
        bus = Mock()
        bus.read_i2c_block_data.side_effect = [[0xC3,0x83],[0x52,0xF0],
                                                [0xD3,0x83],[0x4E,0x20]]
        reading = ADS1115(bus).read()
        self.assertAlmostEqual(reading.battery_v, 0x52F0 * .000125 * BATTERY_SCALE)
        self.assertAlmostEqual(reading.rail_v, 5.0)
        self.assertEqual([c.args for c in bus.write_i2c_block_data.call_args_list],
                         [(0x48,1,[0xC3,0x83]),(0x48,1,[0xD3,0x83])])
        self.assertAlmostEqual(adc_volts(0xffff), -0.000125)

    def test_adc_config_mismatch_and_overrange(self):
        bus = Mock()
        bus.read_i2c_block_data.return_value = [0, 0]
        with self.assertRaises(IOError):
            ADS1115(bus).channel_volts(0)
        bus.read_i2c_block_data.side_effect = [[0xC3,0x83],[0x7F,0xFF]]
        with self.assertRaises(ValueError):
            ADS1115(bus).channel_volts(0)

    def test_power_test_invalid_bus(self):
        with self.assertRaises(SystemExit):
            main(["power-test","--bus","-1"])

    def test_direct_motor_test_does_not_open_encoder(self):
        with patch("lidar3d.cli.EncoderInput") as encoder, patch("lidar3d.cli.MotorOutput") as real_output, patch("lidar3d.cli.time.sleep") as sleep:
            main(["motor-test","--chip","/dev/gpiochip3","--pwm-dir","/sys/class/pwm/example","--direction","forward","--duty","70","--seconds","2"])
            encoder.assert_not_called()
            real_output.return_value.__enter__.return_value.start.assert_called_once_with("forward", 70)
            sleep.assert_called_once_with(2)
            real_output.return_value.__exit__.assert_called_once()

    def test_led_test_bounds(self):
        with self.assertRaises(SystemExit):
            main(["led-test","--chip","unused","--seconds","nan"])


if __name__ == "__main__":
    unittest.main()
