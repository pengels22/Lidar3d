"""Quadrature decoding independent of hardware."""
from dataclasses import dataclass

# 00 -> 10 -> 11 -> 01 -> 00 counts positive. Swap sign after calibration.
_TRANSITIONS = {
    (0, 2): 1, (2, 3): 1, (3, 1): 1, (1, 0): 1,
    (2, 0): -1, (3, 2): -1, (1, 3): -1, (0, 1): -1,
}


@dataclass
class Quadrature:
    state: int | None = None
    count: int = 0
    invalid: int = 0

    def update(self, a: int, b: int) -> int:
        if a not in (0, 1) or b not in (0, 1):
            raise ValueError("encoder channels must be 0 or 1")
        new = (a << 1) | b
        if self.state is not None and self.state != new:
            delta = _TRANSITIONS.get((self.state, new))
            if delta is None:
                self.invalid += 1
            else:
                self.count += delta
        self.state = new
        return self.count
