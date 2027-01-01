"""Read-only diagnostics and explicit low-duty jog commissioning."""
import argparse
import csv
from pathlib import Path
import subprocess
import time
from . import __version__
from .lidar import PORT, capture
from .hardware import EncoderInput, MotorOutput, bounded_jog


def doctor():
    print("LiDAR3D", __version__, "(read-only diagnostics)")
    for cmd in (["uname", "-a"], ["lsusb"], ["gpiodetect"], ["gpioinfo"]):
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
    jog = sub.add_parser("jog", help="operator-supervised bounded motor jog")
    jog.add_argument("--chip", required=True)
    jog.add_argument("--pwm-dir", type=Path, required=True)
    jog.add_argument("--direction", choices=("forward", "reverse"), required=True)
    jog.add_argument("--duty", type=float, default=15)
    jog.add_argument("--seconds", type=float, default=0.25)
    jog.add_argument("--arm", action="store_true", help="explicitly enable physical movement")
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
        if not 0 < args.seconds <= 60:
            p.error("encoder-test seconds must be 0–60")
        with EncoderInput(args.chip) as encoder:
            end = time.monotonic() + args.seconds
            while time.monotonic() < end:
                old = encoder.decoder.count
                encoder.poll()
                if encoder.decoder.count != old:
                    print("count", encoder.decoder.count, "invalid", encoder.decoder.invalid)
            print(encoder.decoder)
    elif args.action == "jog":
        if not args.arm:
            p.error("no physical movement without --arm")
        if not 0 < args.seconds <= 1 or not 0 < args.duty <= 25:
            p.error("bring-up limit: 1 second, 25% duty")
        with EncoderInput(args.chip) as encoder, MotorOutput(args.chip, args.pwm_dir) as motor:
            print("jog delta counts:", bounded_jog(motor, encoder, args.direction, args.duty, args.seconds))


if __name__ == "__main__":
    main()
