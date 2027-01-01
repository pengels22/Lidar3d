# ROCK 3C v1.4 wiring, frozen for bring-up

Official header: https://docs.radxa.com/en/rock3/rock3c/hardware-design/hardware-interface

Physical pins (component-side view, pin 1 is at the marked corner):

| Header pin | Signal | Destination |
|---|---|---|
| 1 | 3.3 V rail | TB6612 VCC and motor connector 2 |
| 6 | GND | driver GND, motor connector 5, external 5 V supply negative |
| 7 | PWM14_M0 | TB6612 PWMA |
| 11 | GPIO3_A1 | TB6612 AIN1 |
| 13 | GPIO3_A2 | TB6612 AIN2 |
| 15 | GPIO3_B0 | TB6612 STBY (10 kΩ external pull-down to GND) |
| 16 | GPIO3_B1 | motor connector 3 / encoder A |
| 18 | GPIO3_B2 | motor connector 4 / encoder B |

TB6612 VM: separate regulated 5 V. AO1 and AO2: motor connector 1 and 6.
Tie unused BIN1/BIN2/PWMB low; leave BO1/BO2 disconnected. Do not connect the
motor to the SBC GPIO or feed the external 5 V into the SBC header. Motor supply
ground and logic ground must be common. Add suitable local VM decoupling and
a physical motor-power disconnect. Check solder bridges and continuity first.

The LiDAR uses USB-C for USB data and logic power; separate micro-USB 5 V motor
power; common ground. Use an appropriate current-rated supply and decoupling.

Motor encoder tested at 3.2 V: R1 = 130 Ω, R2 = 1.680 kΩ, R3 = 1.687 kΩ,
LED drop 1.18 V and current 15.54 mA. Outputs approx 0.2 V / 2.79–2.8 V.
Polarity verified: motor connector 2 positive, 5 negative. A/B phase and pulse
counts are not yet verified. Rated encoder voltage is inferred; 5 V motor
rating supplied by operator. Measure motor running/start current before use,
and do not deliberately stall it. Driver operating limit depends on module and
thermal conditions. Confirm logic threshold margins under load.

Do not power the driver until physical pin 1 and both-sided header orientation
are verified. On underside the left/right columns are mirrored when pin 1 is at
the same end. See [header reference image](ROCK_3C_LiDAR3D_40pin.png).
