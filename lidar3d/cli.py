"""Real-hardware diagnostics and direct motor control."""
import argparse
import csv
import math
from pathlib import Path
import subprocess
import time
from . import __version__
from .lidar import PORT, capture
from .hardware import EncoderInput, MotorOutput, HomeInput, ScanIndicator, bounded_jog
from .power import ADS1115
from .homing import home_head, measure_revolution


def doctor():
    print("LiDAR3D", __version__, "(read-only diagnostics)")
    for cmd in (["uname", "-a"], ["lsusb"], ["gpiodetect"], ["gpioinfo"], ["i2cdetect", "-l"]):
        try:
            subprocess.run(cmd, check=False, timeout=5)
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            print(cmd[0], exc)
    for root in ("/dev/serial/by-id", "/dev/rov", "/sys/class/pwm"):
        p = Path(root)
        print(root, sorted(str(x) for x in p.glob("*")))


def main(argv=None):
    p = argparse.ArgumentParser(prog="lidar3d")
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("doctor", help="read-only system and interface inventory")
    scan = sub.add_parser("lidar-test", help="capture isolated complete rotations")
    scan.add_argument("--port", default=PORT)
    scan.add_argument("--revolutions", type=int, default=1)
    scan.add_argument("--output", type=Path)
    enc = sub.add_parser("encoder-test", help="hand-rotate unpowered motor")
    enc.add_argument("--chip", required=True)
    enc.add_argument("--seconds", type=float, default=10)
    home = sub.add_parser("home-test", help="read home contact with motor power disconnected")
    home.add_argument("--chip", required=True)
    home.add_argument("--seconds", type=float, default=10)
    led = sub.add_parser("led-test", help="illuminate scanning LED only")
    led.add_argument("--chip", required=True)
    led.add_argument("--seconds", type=float, default=1)
    adc = sub.add_parser("power-test", help="read the actual ADS1115 (no motor motion)")
    adc.add_argument("--bus", type=int, required=True, help="verified Linux I2C bus number")
    adc.add_argument("--samples", type=int, default=5)
    jog = sub.add_parser("jog", help="timed motor jog with real encoder feedback")
    jog.add_argument("--chip", required=True)
    jog.add_argument("--pwm-dir", type=Path, required=True)
    jog.add_argument("--direction", choices=("forward", "reverse"), required=True)
    jog.add_argument("--duty", type=float, default=15)
    jog.add_argument("--seconds", type=float, default=0.25)
    motor_test = sub.add_parser("motor-test", help="direct timed motor output without encoder dependency")
    motor_test.add_argument("--chip", required=True)
    motor_test.add_argument("--pwm-dir", type=Path, required=True)
    motor_test.add_argument("--direction", choices=("forward", "reverse"), required=True)
    motor_test.add_argument("--duty", type=float, default=15)
    motor_test.add_argument("--seconds", type=float, default=0.25)
    for name in ("home", "calibrate-rotation"):
        command = sub.add_parser(name, help="home head" if name == "home" else "measure home-to-home rotation")
        command.add_argument("--chip", required=True)
        command.add_argument("--pwm-dir", type=Path, required=True)
        command.add_argument("--direction", choices=("forward", "reverse"), default="forward")
        command.add_argument("--seek-duty", type=float, default=20)
        command.add_argument("--approach-duty", type=float, default=10)
        command.add_argument("--timeout", type=float, default=180)
        command.add_argument("--backoff-seconds", type=float, default=0.1)
        if name == "calibrate-rotation":
            command.add_argument("--duty", type=float, default=20)
    args = p.parse_args(argv)
    if args.action == "doctor":
        doctor()
    elif args.action == "lidar-test":
        scans = capture(args.port, args.revolutions)
        print(f"captured {len(scans)} rotations; {[len(s) for s in scans]} points")
        if args.output:
            with args.output.open("x", newline="") as out:
                writer = csv.writer(out)
                writer.writerow(["revolution", "angle_deg", "distance_mm", "received_monotonic"])
                for i, rotation in enumerate(scans):
                    writer.writerows((i, point.angle_deg, point.distance_mm, point.received_monotonic) for point in rotation)
    elif args.action == "encoder-test":
        if not math.isfinite(args.seconds) or args.seconds <= 0:
            p.error("encoder-test seconds must be positive and finite")
        with EncoderInput(args.chip) as encoder:
            end = time.monotonic() + args.seconds
            while time.monotonic() < end:
                old = encoder.decoder.count
                encoder.poll()
                if encoder.decoder.count != old:
                    print("count", encoder.decoder.count, "invalid", encoder.decoder.invalid)
            print(encoder.decoder)
    elif args.action == "home-test":
        if not math.isfinite(args.seconds) or args.seconds <= 0:
            p.error("home-test seconds must be positive and finite")
        with HomeInput(args.chip) as sensor:
            end = time.monotonic() + args.seconds
            prior = None
            while time.monotonic() < end:
                active = sensor.active()
                if active != prior:
                    print("home contact:", "ACTIVE" if active else "OPEN")
                    prior = active
                time.sleep(0.02)
    elif args.action == "led-test":
        if not math.isfinite(args.seconds) or args.seconds <= 0:
            p.error("LED test seconds must be positive and finite")
        with ScanIndicator(args.chip) as led:
            led.set(True)
            time.sleep(args.seconds)
    elif args.action == "power-test":
        if args.bus < 0 or args.samples < 1:
            p.error("provide a valid I2C bus and a positive sample count")
        from smbus import SMBus
        bus = SMBus(args.bus)
        try:
            adc = ADS1115(bus)
            for i in range(args.samples):
                reading = adc.read()
                print(f"battery={reading.battery_v:.3f} V rail={reading.rail_v:.3f} V (uncalibrated)")
                if i + 1 < args.samples:
                    time.sleep(1)
        finally:
            bus.close()
    elif args.action in ("home", "calibrate-rotation"):
        with EncoderInput(args.chip) as encoder, HomeInput(args.chip) as home, MotorOutput(args.chip, args.pwm_dir) as motor:
            home_head(motor, encoder, home, args.direction, args.seek_duty,
                      args.approach_duty, args.timeout, args.backoff_seconds)
            if args.action == "calibrate-rotation":
                # Re-home after the measuring turn to restore the precision reference.
                result = measure_revolution(motor, encoder, home, args.direction, args.duty, args.timeout)
                print(f"Counts per head revolution: {abs(result.counts)}")
                home_head(motor, encoder, home, args.direction, args.seek_duty,
                          args.approach_duty, args.timeout, args.backoff_seconds)
    elif args.action in ("jog", "motor-test"):
        if not math.isfinite(args.seconds) or args.seconds <= 0 or not 0 < args.duty <= 100:
            p.error("duration must be positive and finite; duty must be >0–100%")
        print(f"REAL motor output: GPIO={args.chip} PWM={args.pwm_dir} "
              f"direction={args.direction} duty={args.duty}% duration={args.seconds}s", flush=True)
        if args.action == "jog":
            with EncoderInput(args.chip) as encoder, MotorOutput(args.chip, args.pwm_dir) as motor:
                print("jog delta counts:", bounded_jog(motor, encoder, args.direction, args.duty, args.seconds))
        else:
            with MotorOutput(args.chip, args.pwm_dir) as motor:
                motor.start(args.direction, args.duty)
                print("GPIO and PWM writes succeeded; physical motion not verified (encoder not used).", flush=True)
                time.sleep(args.seconds)
            print("Motor output test ended; normal stop completed.")


if __name__ == "__main__":
    main()
