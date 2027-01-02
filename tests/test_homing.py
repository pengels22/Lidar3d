import unittest
from unittest.mock import Mock, patch
from lidar3d.homing import home_head, measure_revolution, RevolutionMeasurement


class HomingTests(unittest.TestCase):
    def test_seek_backoff_slow_approach(self):
        motor = Mock()
        encoder = Mock()
        encoder.decoder.invalid = 0
        encoder.poll.side_effect = [1, 2, 3]
        home = Mock()
        home.active.side_effect = [False, True, False, True]
        result = home_head(motor, encoder, home, backoff_seconds=0, report=lambda _: None)
        self.assertEqual(result.count, 3)
        self.assertEqual([c.args for c in motor.start.call_args_list],
                         [("forward", 20), ("reverse", 20), ("forward", 10)])
        motor.stop.assert_called()

    def test_already_home_and_fault_cleanup(self):
        motor, encoder, home = Mock(), Mock(), Mock()
        encoder.decoder.invalid = 0
        encoder.poll.side_effect = RuntimeError("GPIO failure")
        home.active.return_value = True
        with self.assertRaises(RuntimeError):
            home_head(motor, encoder, home, report=lambda _: None)
        motor.start.assert_called_once_with("reverse", 20)
        motor.stop.assert_called_once()

    def test_measure_requires_release_and_return(self):
        motor, encoder, home = Mock(), Mock(), Mock()
        encoder.decoder.invalid = 0
        encoder.decoder.count = 12
        encoder.poll.side_effect = [30, 112]
        home.active.side_effect = [True, False, True]
        with patch("lidar3d.homing.time.monotonic", side_effect=[0, 1, 2, 60]):
            r = measure_revolution(motor, encoder, home, report=lambda _: None)
        self.assertEqual(r.counts, 100)
        self.assertEqual(r.rpm, 1)
        motor.stop.assert_called_once()

    def test_bad_duty_does_not_start(self):
        motor = Mock()
        with self.assertRaises(ValueError):
            home_head(motor, Mock(), Mock(), seek_duty=101)
        motor.start.assert_not_called()

    def test_measurement_rpm(self):
        self.assertEqual(RevolutionMeasurement(30, -400).rpm, 2)
