# Commissioning gates

1. Install official ROCK 3C Debian Bookworm image, then run setup script.
2. Check wiring and continuity with all supplies off; confirm standby pull-down.
   Power SBC only, verify 3.3 V and ground. Motor supply remains disconnected.
3. Run doctor: find LiDAR USB path (/dev/serial/by-id), inspect bank 3 chip line
   mapping and PWM controllers. Pin 7 requires board-specific PWM14_M0 pinmux /
   device-tree overlay; confirm it via rsetup and kernel diagnostics. Do not
   assume pwmchip index from PWM14. Export the verified channel explicitly.
   Official Linux PWM interface: https://docs.kernel.org/driver-api/pwm.html
4. Connect LiDAR USB and separate motor power. Run lidar-test. Confirm distance
   on a known target, scan direction, noise and repeatability.
5. Power encoder only (disconnect motor supply) and run encoder-test; rotate
   manually to verify phase, direction, count and invalid transitions.
6. Before powered jog, secure mechanical assembly, keep travel clear, verify
   driver standby low at boot and have physical stop/power disconnect at hand.
   Confirm actual motor currents within driver/supply ratings.
7. Run short explicitly armed jog at low duty, stop if no motion, wrong
   direction, invalid transitions or unusual heating. Never use continuous
   motion before homing and mechanical end-stop protection exist.
8. Measure counts/output revolution, direction and worm-drive backlash; add
   home sensor and travel limits. Measure actual angular positions, axis
   geometry, emitter offset and repeatability. Calibrate before 3D scan.

Linux is not hard real-time; verify edge capture at expected speed, especially
when USB scanning. Process crash / kernel hang can leave GPIO/PWM states
uncontrolled; pull-down is not a hard emergency stop. Add physical stop or
hardware watchdog before unattended use. No GPIO direction or PWM is changed by
setup or doctor. Jog code cannot guarantee safety if hardware fails.

The scanner's geometry module assumes the native XY scan plane rotates about
+Y through the LiDAR origin; actual mounting offset/sign are TBD. No automated
multi-axis sequence is enabled yet.
