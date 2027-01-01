# lidar3D

Two-axis stationary 3D scanner using salvaged Tank/ROV hardware:
Radxa ROCK 3C v1.4, USB TG30/4ROS LiDAR (native scan/X axis), 5 V encoder-equipped
worm drive (tilt/Y axis), TB6612FNG motor driver.

**Status: initial bring-up scaffold. No hardware tests run against this code.**
No automatic homing, positioning, or continuous scan motion until calibration
and limit sensors are commissioned. Start with motor supply disconnected.

## Quick start
On the official Debian Bookworm ROCK 3C image:
```bash
bash scripts/setup-debian.sh
.venv/bin/python -m lidar3d.cli doctor
```

See [wiring](docs/wiring.md) and [commissioning](docs/commissioning.md) first.

After identifying the USB serial path and connecting the LiDAR's separate
5 V motor supply, capture one complete revolution:
```bash
.venv/bin/python -m lidar3d.cli lidar-test --port /dev/rov/lidar --output scan.csv
```
The old alias may not exist after reflash; use the confirmed USB serial device
or stable by-id symlink instead. Protocol from
[pengels22/rov](https://github.com/pengels22/rov/blob/main/backend/lidar_view.py):
512000 baud, start A5 60, stop A5 65, packets AA 55 with raw millimeter ranges.
No confirmed checksum algorithm yet: packets are structurally validated only.
Time is monotonic host receipt time, not an exact sensor timestamp.

Once GPIO bank 3 mapping is confirmed, test encoder by hand with motor power off:
```bash
sudo .venv/bin/python -m lidar3d.cli encoder-test --chip /dev/gpiochip3
```
The chip path is an example based on the previous ROV installation, not assumed
valid on the new image. Consult doctor output first.

A bounded jog is available only after explicit hardware confirmation:
```bash
sudo .venv/bin/python -m lidar3d.cli jog --chip /dev/gpiochip3 \
  --pwm-dir /sys/class/pwm/pwmchipN/pwmM --direction forward \
  --duty 15 --seconds 0.25 --arm
```
Replace N and M with the verified, exported PWM14_M0 controller/channel. The
example is deliberately not directly runnable until the mapping is provided.
Jog stops after at most 1 second (software bound); duty is capped at 25%.
No-motion and invalid-transition checks stop the driver, and normal exit
disables STBY and PWM. User must have a physical means to remove motor power.

## Layout
- `lidar3d/lidar.py`: serial protocol and isolated revolution capture.
- `lidar3d/encoder.py`: pure quadrature decoder.
- `lidar3d/hardware.py`: Linux GPIO and hardware-PWM adapters; bounded jog.
- `lidar3d/geometry.py`: provisional calibrated-coordinate math.
- `lidar3d/cli.py`: read-only diagnostics and supervised bring-up commands.
- `config/hardware.toml`: wiring reference (not auto-loaded).
- `docs/`: wiring and commissioning gates.
- `tests/`: hardware-free regression tests.
- `scripts/`: dependency setup.

Next: hardware verification, udev alias, PWM overlay, home/limit switches,
calibration, scan orchestration/point-cloud export, dashboard. No production
service or unattended operation is provided at this stage.

Run tests: `python3 -m unittest discover -s tests -v`.
