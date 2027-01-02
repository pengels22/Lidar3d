import math
import unittest
from unittest.mock import Mock
from lidar3d.lidar import Point, PacketReader, Revolutions, parse_packet, START_SCAN, STOP_SCAN
from lidar3d.encoder import Quadrature
from lidar3d.geometry import point_xyz, counts_to_degrees
from lidar3d.hardware import bounded_jog
from lidar3d.cli import main


def packet(first, last, distances):
    return (b"\xaa\x55" + bytes([0, len(distances)]) +
        (int(first*64)<<1).to_bytes(2,"little") +
        (int(last*64)<<1).to_bytes(2,"little") + b"\x00\x00" +
        b"".join(d.to_bytes(2,"little") for d in distances))


class CoreTests(unittest.TestCase):
    def test_recovered_commands(self):
        self.assertEqual(START_SCAN.hex(), "a560")
        self.assertEqual(STOP_SCAN.hex(), "a565")

    def test_tof_millimeters_and_wrap(self):
        points = parse_packet(packet(359, 1, [50, 100, 200]), 12)
        self.assertEqual([p.angle_deg for p in points], [359, 0, 1])
        self.assertEqual([p.distance_mm for p in points], [50, 100, 200])
        self.assertEqual(points[0].received_monotonic, 12)

    def test_filters_and_bad_packets(self):
        self.assertEqual(len(parse_packet(packet(0, 1, [10, 31000]))), 0)
        with self.assertRaises(ValueError):
            parse_packet(packet(0, 1, [100])[:-1])

    def test_fragmented_packets(self):
        p = packet(0, 1, [100, 200])
        r = PacketReader()
        self.assertEqual(list(r.feed(b"noise" + p[:1])), [])
        self.assertEqual(list(r.feed(p[1:8])), [])
        self.assertEqual(list(r.feed(p[8:] + p)), [p,p])

    def test_isolated_revolutions(self):
        r = Revolutions()
        points = [Point(a, 100, 0) for a in (200, 359, 0, 90, 180, 359, 0)]
        scans = list(r.feed(points))
        self.assertEqual([[p.angle_deg for p in s] for s in scans], [[0,90,180,359]])

    def test_quadrature(self):
        q = Quadrature()
        for pair in [(0,0),(1,0),(1,1),(0,1),(0,0)]:
            q.update(*pair)
        self.assertEqual(q.count, 4)
        for pair in [(0,1),(1,1),(1,0),(0,0)]:
            q.update(*pair)
        self.assertEqual(q.count, 0)
        q.update(1,1)
        self.assertEqual(q.invalid, 1)

    def test_geometry(self):
        x,y,z = point_xyz(Point(0,100,0),90)
        self.assertAlmostEqual(x, 0)
        self.assertAlmostEqual(y, 0)
        self.assertAlmostEqual(z,-100)
        self.assertEqual(counts_to_degrees(100,400),90)
        with self.assertRaises(ValueError):
            counts_to_degrees(100,0)

    def test_jog_bounds(self):
        m,e=Mock(),Mock()
        with self.assertRaises(ValueError):
            bounded_jog(m,e,"forward",101,1)
        m.start.assert_not_called()

    def test_jog_shutdown_on_exception(self):
        m,e=Mock(),Mock()
        e.decoder.count=0
        e.decoder.invalid=0
        e.poll.side_effect=RuntimeError("simulated input failure")
        with self.assertRaises(RuntimeError):
            bounded_jog(m,e,"forward",15,0.25)
        m.stop.assert_called_once()

    def test_motor_test_invalid_duty(self):
        with self.assertRaises(SystemExit):
            main(["motor-test","--chip","/dev/unused","--pwm-dir","/unused","--direction","forward","--duty","101"])


if __name__ == "__main__":
    unittest.main()
