# Rev A physical hardware test checklist

No code in this repository has been tested on the physical Rev A scanner.
This is a troubleshooting and calibration checklist, not permission gates. No commissioning or arming flags are required. Remote scanning and automatic homing are not yet implemented.

1. Confirm battery pack model, full charge voltage, independent undervoltage
   protection, appropriate fuses and DC switches. Validate regulated 5 V
   and startup current independently, then Pi 3.3 V. Test power cutoff.
2. Verify continuity and orientation of header and motor connector. STBY
   is tied to 3.3 V, not pin 15. SW2 motor power disconnected; confirm
   PWMA/AIN1/AIN2 idle with pull-downs throughout boot and shutdown.
3. Install official Debian Bookworm ROCK 3C image; run setup and doctor.
   Identify actual GPIO bank-3 chip and PWM14_M0 pinmux/overlay and exported
   channel. Never assume gpiochip/pwmchip numbering. Enable I2C3 on pins 3/5
   and confirm actual Linux bus number with i2cdetect -l.
4. Confirm ADC isolation through all supply sequences before connecting A0/A1.
   Run power-test on verified bus; compare both voltages
   against a DMM. Record calibration, permissible battery range and warning
   thresholds for actual pack. Hardware protection independent of software.
5. Test home contact with motor disconnected, using home-test. Verify
   active-low contact and repeatability; home-test is raw, not auto-homing.
   Test scan LED with led-test; power LED uses switched 5 V independent of OS.
6. Connect LiDAR USB plus dedicated motor supply; run lidar-test with verified
   serial path. Compare against known distances and scan direction.
7. Test encoder with power to encoder only. Verify direction/phase, counts
   and invalid transitions; manually determine counts per output revolution.
8. Secure mechanics and confirm clear travel.
   Confirm mechanical continuous-rotation support and actual motor current.
   Use motor-test to isolate motor wiring without encoder dependency, then jog for
   feedback testing. Both use requested duty/duration; encoder faults are explicit.
9. Test slip ring continuity/current ratings, combined USB hub/camera/LiDAR
   for 10–15 minutes with both motors; measure head voltage and USB errors.
10. Calibrate physical home index, gear ratio, backlash, sensor origin,
    camera lens/extrinsics, mounting axis and timestamp errors. Align to
    known targets. Verify reliable 1 RPM regulation before full scans.
11. Validate normal stop behavior, battery warning and graceful shutdown,
    Wi-Fi loss/recovery, bounded disk buffering and Mac data integrity.

Linux is not hard real-time. With hardwired STBY, a process or kernel failure
can leave physical outputs active. Normal stop sets direction low, PWM duty
zero and disables PWM. This is a normal control function, not an E-stop.
The master power switch remains ordinary power control. No E-stop subsystem
or simulated hardware is in scope. See [AGENTS.md](../AGENTS.md).

Geometry code is provisional: native XY scan plane rotates about +Y through
LiDAR origin. Actual mounting offsets/sign and timing remain uncalibrated.
