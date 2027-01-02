"""Home switch referencing and measured head rotation calibration."""
from dataclasses import dataclass
import math
import time


def opposite(direction):
    if direction not in ("forward", "reverse"):
        raise ValueError("invalid direction")
    return "reverse" if direction == "forward" else "forward"


@dataclass(frozen=True)
class HomeReference:
    count: int
    monotonic: float


@dataclass(frozen=True)
class RevolutionMeasurement:
    seconds: float
    counts: int

    @property
    def rpm(self):
        return 60 / self.seconds


def _positive(value, name):
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be positive and finite")


def _duty(value):
    if not math.isfinite(value) or not 0 < value <= 100:
        raise ValueError("duty must be >0 and <=100 percent")


def _sample(encoder, initial_invalid):
    count = encoder.poll(10)
    if encoder.decoder.invalid != initial_invalid:
        raise RuntimeError("invalid encoder transition during rotation")
    return count


def _edge(encoder, home, active, timeout, invalid):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        count = _sample(encoder, invalid)
        if home.active() == active:
            return HomeReference(count, time.monotonic())
    raise TimeoutError(f"home switch did not become {'active' if active else 'open'}")


def home_head(motor, encoder, home, direction="forward", seek_duty=20,
              approach_duty=10, timeout=180, backoff_seconds=0.1, report=print):
    """Seek, release and clear the switch, reapproach, then return the zero reference."""
    reverse = opposite(direction)
    _duty(seek_duty)
    _duty(approach_duty)
    _positive(timeout, "timeout")
    if not math.isfinite(backoff_seconds) or backoff_seconds < 0:
        raise ValueError("backoff seconds must be finite and nonnegative")
    invalid = encoder.decoder.invalid
    try:
        if not home.active():
            report("Seeking home")
            motor.start(direction, seek_duty)
            _edge(encoder, home, True, timeout, invalid)
            motor.stop()
        report("Backing off home")
        motor.start(reverse, seek_duty)
        _edge(encoder, home, False, timeout, invalid)
        deadline = time.monotonic() + backoff_seconds
        while time.monotonic() < deadline:
            _sample(encoder, invalid)
        motor.stop()
        report("Approaching home slowly")
        motor.start(direction, approach_duty)
        reference = _edge(encoder, home, True, timeout, invalid)
        report(f"Home = 0 degrees at encoder count {reference.count}")
        return reference
    finally:
        motor.stop()


def measure_revolution(motor, encoder, home, direction="forward", duty=20,
                       timeout=180, report=print):
    """Start from home, require release, and time the next activation edge."""
    opposite(direction)
    _duty(duty)
    _positive(timeout, "timeout")
    if not home.active():
        raise ValueError("head must be at home before revolution calibration")
    invalid = encoder.decoder.invalid
    start = HomeReference(encoder.decoder.count, time.monotonic())
    try:
        motor.start(direction, duty)
        deadline = start.monotonic + timeout
        released = False
        while time.monotonic() < deadline:
            count = _sample(encoder, invalid)
            active = home.active()
            if not active:
                released = True
            elif released:
                elapsed = time.monotonic() - start.monotonic
                delta = count - start.count
                if not delta:
                    raise RuntimeError("home returned with zero encoder counts")
                result = RevolutionMeasurement(elapsed, delta)
                report(f"Revolution: {elapsed:.3f}s, {delta} counts, {result.rpm:.3f} RPM")
                return result
        raise TimeoutError("no home return within calibration timeout")
    finally:
        motor.stop()
