# lidar3D

Two-axis stationary 3D scanner using salvaged Tank/ROV hardware:
Radxa ROCK 3C v1.4, USB TG30/4ROS LiDAR (native scan/X axis), 5 V encoder-equipped
worm drive (tilt/Y axis), TB6612FNG motor driver.

**Status: Rev A hardware-first development baseline (0.2.1). Physical scanner tests pending.**
See [AGENTS.md](AGENTS.md) for the required real-hardware development policy.
[Electrical schematic](docs/LiDAR3D_Electrical_Schematic_RevA.pdf) | [Design and roadmap](docs/design.md) | [Wiring](docs/wiring.md).
Battery-powered continuous rotating head with slip ring, USB hub and webcam;
Pi hosts acquisition and dedicated Wi-Fi, Mac handles mapping (planned).
No automatic homing, positioning or continuous scan motion yet.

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

To test the motor alone without requiring the encoder, use:
```bash
sudo .venv/bin/python -m lidar3d.cli motor-test --chip /dev/gpiochip3 \
  --pwm-dir /sys/class/pwm/pwmchipN/pwmM --direction forward \
  --duty 15 --seconds 0.25
```
Replace N and M with the verified, exported PWM14_M0 controller/channel. The
example is deliberately not directly runnable until the mapping is provided.
The command writes to the actual GPIO and PWM channel at the requested duty
(>0–100%) and positive finite duration, then stops normally. It does not claim
that the motor physically moved. Use `jog` with the same arguments when
encoder feedback is wired; encoder errors are reported explicitly. STBY is
hardwired to 3.3 V and pin 15 is HOME. No simulated output or arming flags.

## Rev A diagnostics (after verifying wiring)

```bash
sudo .venv/bin/python -m lidar3d.cli home-test --chip /dev/gpiochip3
sudo .venv/bin/python -m lidar3d.cli led-test --chip /dev/gpiochip3
# Substitute the actual enabled I2C bus, after validating ADC protection.
sudo .venv/bin/python -m lidar3d.cli power-test --bus N
```
Home-test reads active-low input; LED test runs for the requested duration. Power
readings use nominal divider ratios and need DMM calibration. No cutoff or
state-of-charge is inferred.

## Layout
- `lidar3d/lidar.py`: serial protocol and isolated revolution capture.
- `lidar3d/encoder.py`: pure quadrature decoder.
- `lidar3d/hardware.py`: Linux GPIO, hardware PWM, home and scan LED; timed motor test and feedback jog.
- `lidar3d/power.py`: ADS1115 voltage diagnostic adapter.
- `lidar3d/geometry.py`: provisional calibrated-coordinate math.
- `lidar3d/cli.py`: read-only diagnostics and supervised bring-up commands.
- `config/hardware.toml`: wiring reference (not auto-loaded).
- `docs/`: wiring and hardware test checklist.
- `tests/`: algorithm and isolated call-assertion regression tests (not physical tests).
- `scripts/`: dependency setup.

Next: hardware verification, udev alias, PWM/I2C overlays, home and encoder
calibration, then lightweight streaming service and Mac mapping application.
No production service or unattended operation is provided at this stage.

Run tests: `python3 -m unittest discover -s tests -v`.

## Home and calibrate the head

Use the verified GPIO chip and exported PWM channel on the Pi. Replace the
example paths with the actual paths from `doctor` and pinmux setup.

```bash
sudo .venv/bin/python -m lidar3d.cli home --chip /dev/gpiochip3 \
  --pwm-dir /sys/class/pwm/pwmchipN/pwmM --direction forward \
  --seek-duty 20 --approach-duty 10
sudo .venv/bin/python -m lidar3d.cli calibrate-rotation --chip /dev/gpiochip3 \
  --pwm-dir /sys/class/pwm/pwmchipN/pwmM --direction forward --duty 20
```

Home seeks the switch, reverses until it releases, backs off briefly, then
approaches slowly and reports the encoder count at zero. If already active,
it starts with backoff. Calibration homes, measures the next home activation
after release, prints elapsed time, RPM and counts per revolution, then
homes again. Adjust `--timeout` (seconds) and `--backoff-seconds` for the
mechanism. Switch polling and Linux scheduling limit reference precision.
The command reports measurements; it does not persist calibration or regulate
speed yet. Confirm direction and switch placement on the real assembly.
