"""Operator status from real rail readings and LiDAR-reported errors."""
from dataclasses import dataclass
import math

RAIL_FAULT_V = 4.5


@dataclass(frozen=True)
class SystemStatus:
    state: str
    reasons: tuple[str, ...]


def system_status(rail_v: float | None, lidar_errors: tuple[str, ...] | None) -> SystemStatus:
    """None means telemetry unavailable. An empty error tuple means a valid report."""
    reasons = []
    if rail_v is None or not math.isfinite(rail_v):
        reasons.append("5 V rail reading unavailable")
    elif rail_v < RAIL_FAULT_V:
        reasons.append(f"5 V rail low ({rail_v:.2f} V)")
    if lidar_errors is None:
        reasons.append("LiDAR status unavailable")
    else:
        reasons.extend(f"LiDAR: {error}" for error in lidar_errors)
    return SystemStatus("FAULT" if reasons else "OK", tuple(reasons))
