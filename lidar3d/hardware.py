"""ROCK 3C v1.4 hardware adapters for Debian Bookworm libgpiod Python v1.

No GPIO is touched at import. All chip and PWM runtime mappings are explicitly
selected by the operator after inspection. Not yet validated on the SBC.
"""
from contextlib import ExitStack
from pathlib import Path
import select
import math
import time
from .encoder import Quadrature

# All signals use GPIO bank 3. Header numbers in docs/wiring.md.
AIN1, AIN2, SCAN_LED, HOME, ENC_A, ENC_B = 1, 2, 3, 8, 9, 10
PWM_PERIOD_NS = 50_000  # 20 kHz


def _gpiod():
    import gpiod
    if not hasattr(gpiod, "LINE_REQ_DIR_OUT"):
        raise RuntimeError("libgpiod Python v1 API required (Debian Bookworm python3-libgpiod)")
    return gpiod


class EncoderInput:
    def __init__(self, chip_path: str):
        self.chip_path = chip_path
        self.decoder = Quadrature()
        self.resources = ExitStack()

    def __enter__(self):
        g = _gpiod()
        try:
            chip = g.Chip(self.chip_path)
            self.resources.callback(chip.close)
            self.lines = [chip.get_line(n) for n in (ENC_A, ENC_B)]
            self.poller = select.poll()
            self.fd_index = {}
            self.levels = []
            for i, line in enumerate(self.lines):
                line.request(consumer="lidar3d-encoder", type=g.LINE_REQ_EV_BOTH_EDGES)
                self.resources.callback(line.release)
                self.levels.append(line.get_value())
                fd = line.event_get_fd()
                self.poller.register(fd, select.POLLIN)
                self.fd_index[fd] = i
            self.rising = g.LineEvent.RISING_EDGE
            self.decoder.update(*self.levels)
            return self
        except BaseException:
            self.resources.close()
            raise

    def poll(self, timeout_ms=50):
        events = []
        ready = self.poller.poll(timeout_ms)
        # Drain bounded batches; sort cross-channel events by kernel timestamp.
        while ready and len(events) < 256:
            for fd, mask in ready:
                if not mask & select.POLLIN:
                    raise RuntimeError("encoder event descriptor failed")
                i = self.fd_index[fd]
                e = self.lines[i].event_read()
                events.append((e.sec, e.nsec, i, int(e.type == self.rising)))
            ready = self.poller.poll(0)
        for _, _, i, level in sorted(events):
            self.levels[i] = level
            self.decoder.update(*self.levels)
        return self.decoder.count

    def __exit__(self, *_):
        self.resources.close()


class SysfsPWM:
    def __init__(self, directory: Path):
        self.directory = directory.resolve()
        # May resolve through /sys/class/pwm symlinks into /sys/devices.
        if not str(self.directory).startswith("/sys/") or not all(
            (self.directory / f).is_file() for f in ("enable", "period", "duty_cycle", "polarity")
        ):
            raise ValueError("provide an existing exported sysfs PWM channel")
        if (self.directory / "polarity").read_text().strip() != "normal":
            raise ValueError("PWM polarity must be normal")

    def write(self, name, value):
        (self.directory / name).write_text(str(value))

    def prepare(self):
        self.write("enable", 0)
        self.write("duty_cycle", 0)
        self.write("period", PWM_PERIOD_NS)

    def duty(self, percent: float):
        if not 0 <= percent <= 100:
            raise ValueError("PWM duty must be 0–100%")
        self.write("duty_cycle", round(PWM_PERIOD_NS * percent / 100))

    def enable(self, active):
        self.write("enable", int(active))


class MotorOutput:
    def __init__(self, chip_path: str, pwm_dir: Path):
        self.chip_path = chip_path
        self.pwm = SysfsPWM(pwm_dir)
        self.resources = ExitStack()
        self.pwm_prepared = False

    def __enter__(self):
        g = _gpiod()
        try:
            chip = g.Chip(self.chip_path)
            self.resources.callback(chip.close)
            # STBY is physically tied high. Pin 15 is HOME, never an output.
            # Request both direction inputs low before enabling PWM.
            for name, offset in (("ain1", AIN1), ("ain2", AIN2)):
                line = chip.get_line(offset)
                line.request(consumer="lidar3d-motor", type=g.LINE_REQ_DIR_OUT, default_vals=[0])
                self.resources.callback(line.release)
                setattr(self, name, line)
            # Allow stop() to attempt shutdown even on partial prepare failure.
            self.pwm_prepared = True
            self.pwm.prepare()
            return self
        except BaseException:
            try:
                self.stop()
            finally:
                self.resources.close()
            raise

    def start(self, direction: str, duty: float):
        if direction not in ("forward", "reverse") or not 0 < duty <= 100:
            raise ValueError("invalid direction or duty")
        self.stop()
        self.ain1.set_value(int(direction == "forward"))
        self.ain2.set_value(int(direction == "reverse"))
        self.pwm.duty(duty)
        self.pwm.enable(True)
        # PWM enabled last; no software control of STBY.

    def stop(self):
        errors = []
        actions = []
        for name in ("ain1", "ain2"):
            if hasattr(self, name):
                actions.append(lambda name=name: getattr(self, name).set_value(0))
        if self.pwm_prepared:
            actions.extend([lambda: self.pwm.duty(0), lambda: self.pwm.enable(False)])
        for action in actions:
            try:
                action()
            except Exception as exc:
                errors.append(str(exc))
        if errors:
            raise RuntimeError("motor shutdown error: " + "; ".join(errors))

    def __exit__(self, *_):
        try:
            self.stop()
        finally:
            self.resources.close()


def bounded_jog(motor, encoder, direction: str, duty: float, seconds: float):
    """Timed encoder-feedback jog; report absent/invalid feedback explicitly."""
    if not math.isfinite(seconds) or seconds <= 0 or not 0 < duty <= 100:
        raise ValueError("jog requires positive finite duration and duty >0–100%")
    start = time.monotonic()
    last_move = start
    prior = encoder.decoder.count
    initial = prior
    initial_invalid = encoder.decoder.invalid
    try:
        motor.start(direction, duty)
        while time.monotonic() - start < seconds:
            count = encoder.poll(20)
            if encoder.decoder.invalid != initial_invalid:
                raise RuntimeError("invalid quadrature transition")
            if count != prior:
                prior = count
                last_move = time.monotonic()
            if time.monotonic() - last_move > 0.30:
                raise RuntimeError("no encoder motion for 300 ms: stopped")
        return encoder.decoder.count - initial
    finally:
        motor.stop()


class HomeInput:
    """Active-low dry contact on J2.15; external 10k pull-up required."""
    def __init__(self, chip_path):
        self.chip_path = chip_path
        self.resources = ExitStack()

    def __enter__(self):
        g = _gpiod()
        try:
            chip = g.Chip(self.chip_path)
            self.resources.callback(chip.close)
            self.line = chip.get_line(HOME)
            self.line.request(consumer="lidar3d-home", type=g.LINE_REQ_DIR_IN)
            self.resources.callback(self.line.release)
            return self
        except BaseException:
            self.resources.close()
            raise

    def active(self):
        return self.line.get_value() == 0

    def __exit__(self, *_):
        self.resources.close()


class ScanIndicator:
    """Active-high scan LED on J2.12; defaults low and clears on exit."""
    def __init__(self, chip_path):
        self.chip_path = chip_path
        self.resources = ExitStack()

    def __enter__(self):
        g = _gpiod()
        try:
            chip = g.Chip(self.chip_path)
            self.resources.callback(chip.close)
            self.line = chip.get_line(SCAN_LED)
            self.line.request(consumer="lidar3d-scan-led", type=g.LINE_REQ_DIR_OUT,
                              default_vals=[0])
            self.resources.callback(self.line.release)
            return self
        except BaseException:
            self.resources.close()
            raise

    def set(self, active):
        self.line.set_value(int(bool(active)))

    def __exit__(self, *_):
        try:
            self.set(False)
        finally:
            self.resources.close()
