import unittest
from lidar3d.status import system_status


class StatusTests(unittest.TestCase):
    def test_threshold(self):
        self.assertEqual(system_status(4.5, ()).state, "OK")
        self.assertEqual(system_status(4.49, ()).state, "FAULT")

    def test_lidar_error(self):
        result = system_status(5.0, ("reported error",))
        self.assertEqual(result.state, "FAULT")
        self.assertIn("LiDAR: reported error", result.reasons)

    def test_missing_telemetry(self):
        for voltage, errors in [(None, ()), (float("nan"), ()), (5.0, None)]:
            self.assertEqual(system_status(voltage, errors).state, "FAULT")
