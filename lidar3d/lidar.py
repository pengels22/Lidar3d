"""TG30/4ROS USB serial protocol recovered from pengels22/rov/backend/lidar_view.py.

The original parser does not validate checksums; the checksum algorithm needs
confirmation against the device documentation/captures before enabling it.
"""
from dataclasses import dataclass
import time
from typing import BinaryIO, Iterator

PORT = "/dev/rov/lidar"
BAUD = 512000
START_SCAN = b"\xa5\x60"
STOP_SCAN = b"\xa5\x65"
SYNC = b"\xaa\x55"
MIN_RANGE_MM = 50
MAX_RANGE_MM = 30000


@dataclass(frozen=True)
class Point:
    angle_deg: float
    distance_mm: int
    received_monotonic: float


def parse_packet(pkt: bytes, timestamp: float | None = None) -> list[Point]:
    if len(pkt) < 10 or pkt[:2] != SYNC:
        raise ValueError("invalid TG30 packet header")
    count = pkt[3]
    if not count or len(pkt) != 10 + count * 2:
        raise ValueError("invalid TG30 packet length")
    first = (int.from_bytes(pkt[4:6], "little") >> 1) / 64
    last = (int.from_bytes(pkt[6:8], "little") >> 1) / 64
    if first >= 360 or last >= 360:
        raise ValueError("invalid TG30 angle")
    span = (last - first) % 360
    stamp = time.monotonic() if timestamp is None else timestamp
    result = []
    for i in range(count):
        distance = int.from_bytes(pkt[10 + 2*i:12 + 2*i], "little")
        angle = (first + span * i / max(1, count - 1)) % 360
        if MIN_RANGE_MM <= distance <= MAX_RANGE_MM:
            result.append(Point(angle, distance, stamp))
    return result


class PacketReader:
    def __init__(self):
        self.buffer = bytearray()

    def feed(self, data: bytes) -> Iterator[bytes]:
        self.buffer.extend(data)
        while True:
            start = self.buffer.find(SYNC)
            if start < 0:
                self.buffer[:] = self.buffer[-1:] if self.buffer[-1:] == b"\xaa" else b""
                return
            del self.buffer[:start]
            if len(self.buffer) < 10:
                return
            count = self.buffer[3]
            if count == 0:
                del self.buffer[0]
                continue
            length = 10 + 2 * count
            if len(self.buffer) < length:
                return
            packet = bytes(self.buffer[:length])
            del self.buffer[:length]
            yield packet


class Revolutions:
    """Discard initial partial sweep; return isolated revolutions at wrap."""
    def __init__(self):
        self.last = None
        self.synced = False
        self.points = []

    def feed(self, points: list[Point]) -> Iterator[list[Point]]:
        for point in points:
            if self.last is not None and point.angle_deg + 20 < self.last:
                if self.synced and self.points:
                    yield self.points
                self.points = []
                self.synced = True
            if self.synced:
                self.points.append(point)
            self.last = point.angle_deg


def capture(port: str, revolutions: int = 1, timeout_s: float = 12) -> list[list[Point]]:
    if not 1 <= revolutions <= 10 or not 1 <= timeout_s <= 60:
        raise ValueError("capture limits exceeded")
    import serial
    reader, scans = PacketReader(), Revolutions()
    result = []
    with serial.Serial(port, BAUD, timeout=0.2) as ser:
        try:
            ser.write(STOP_SCAN)
            time.sleep(0.3)
            ser.reset_input_buffer()
            ser.write(START_SCAN)
            time.sleep(0.5)
            deadline = time.monotonic() + timeout_s
            while time.monotonic() < deadline:
                for packet in reader.feed(ser.read(256)):
                    try:
                        points = parse_packet(packet)
                    except ValueError:
                        continue
                    for scan in scans.feed(points):
                        result.append(scan)
                        if len(result) == revolutions:
                            return result
            raise TimeoutError("not enough complete revolutions before deadline")
        finally:
            ser.write(STOP_SCAN)
            ser.flush()
