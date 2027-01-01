"""Provisional geometry: native XY scan tilted about mechanical +Y.

Zero, sign, axis offset, actual gear ratio & emitter origin must be calibrated.
"""
import math
from .lidar import Point


def point_xyz(point: Point, tilt_deg: float) -> tuple[float, float, float]:
    theta, tilt = map(math.radians, (point.angle_deg, tilt_deg))
    x = point.distance_mm * math.cos(theta)
    y = point.distance_mm * math.sin(theta)
    return x * math.cos(tilt), y, -x * math.sin(tilt)


def counts_to_degrees(count: int, counts_per_output_revolution: float) -> float:
    if not math.isfinite(counts_per_output_revolution) or counts_per_output_revolution <= 0:
        raise ValueError("positive measured counts per output revolution required")
    return count * 360.0 / counts_per_output_revolution
