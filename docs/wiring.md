# LiDAR3D electrical design - Rev A

[Four-sheet electrical schematic (PDF)](LiDAR3D_Electrical_Schematic_RevA.pdf).
This is the active design-build wiring baseline, not a commissioned instrument.
Official header: https://docs.radxa.com/en/rock3/rock3c/hardware-design/hardware-interface

Physical header numbers (component-side view; confirm marked pin 1):
[Updated visual header reference](ROCK_3C_LiDAR3D_40pin.png).

| Header pin | Signal | Destination |
|---|---|---|
| 1 | 3.3 V | TB6612 VCC and STBY; encoder pin 2; ADS1115 VDD |
| 3 | I2C3 SDA | ADS1115 SDA |
| 4 | 5 V | Power LED anode via 1 kΩ |
| 5 | I2C3 SCL | ADS1115 SCL |
| 6 | GND | Power LED cathode; common logic ground |
| 7 | PWM14_M0 | TB6612 PWMA |
| 9 | GND | ADS1115 GND |
| 11 | GPIO3_A1 | TB6612 AIN1 |
| 12 | GPIO3_A3 | Scan LED anode via 1 kΩ |
| 13 | GPIO3_A2 | TB6612 AIN2 |
| 14 | GND | Scan LED cathode |
| 15 | GPIO3_B0 | HOME input, active low; 10 kΩ pull-up to 3.3 V and normally-open contact to GND |
| 16 | GPIO3_B1 | Encoder A (motor connector 3) |
| 18 | GPIO3_B2 | Encoder B (motor connector 4) |

**STBY is hardwired to 3.3 V. Never drive pin 15 as an output.** Physical
pin 5 is SCL, not ground. Use pin 6 for the power LED negative.

Motor driver: VM = regulated 5 V via SW2 if fitted as drawn; AO1 and AO2 =
connector pins 1 and 6. All grounds common. Tie BIN1/BIN2/PWMB low; BO1/BO2
unconnected. Add 10 kΩ pull-downs to PWMA/AIN1/AIN2 and verify idle on boot.
Local VM and VCC decoupling each 10 µF + 100 nF as appropriate to module.
With STBY always high, software stop sets both directions low, PWM duty zero
and disables PWM. This is ordinary motor control; no E-stop subsystem is in scope.

Encoder pin 2 supply, pin 5 ground, pins 3/4 signal; solder-side view top row
6/5/4, bottom row 1/2/3. At 3.2 V tested: R1 = 130 Ω, R2 = 1.680 kΩ,
R3 = 1.687 kΩ; LED drop 1.18 V, current 15.54 mA; outputs approximately
0.2 V / 2.79–2.8 V. A/B phase, counts/rev, motor current unverified.

## Power and voltage monitoring

Drill pack -> fuse -> master switch -> battery-specific hardware UVLO ->
5 V buck. Battery divider connected after switch and UVLO, before buck.
Pi powered at USB-C with regulated 5 V; don't feed it simultaneously through
header pins. Buck 5 V / 6 A with 30 V+ input rating is a sizing candidate,
not a confirmed load rating. Size fuse, switch, adapters, conductors, cutoff
and converter for selected battery and measured concurrent/startup load.

ADS1115 at 3.3 V, ADDR grounded (0x48), ALRT/RDY NC; A2/A3 spare.
Both dividers use 1% resistors, optional 100 nF filtering.
- A0: 47 kΩ upper / 6.8 kΩ lower, factor 7.911765, 21 V -> 2.654 V.
- A1: 10 kΩ upper / 10 kΩ lower, factor 2, 5 V -> 2.5 V.
- PGA ±4.096 V does not override physical ADC 0–VDD input limit.
- Fit and validate ADC powered-off/input isolation (schematic U5/U6 candidates
  TMUX1511 and TPS3808G33), including brownout/ramp/shutdown. Do not bypass
  until valid sequencing is proven. No hardware cutoff values assumed.
- Calibrate with DMM. Battery voltage is not a direct state-of-charge reading.

## Rotating head

SR1 circuits 1–6: VBUS, D−, D+, USB GND, dedicated HEAD_5V, HEAD_GND.
These are logical circuit assignments; identify actual wire colors by
continuity. USB previously worked with webcam alone; combined load untested.
Powered USB hub on head, webcam and LiDAR USB-C data/logic ports on hub.
Separate LiDAR micro-USB 5 V motor supply branches from head power.
Do not tie USB VBUS to external 5 V; verify hub isolation/no backfeed.
Check head rail voltage and slip-ring current/inrush. 470 µF + 100 nF near
head power split proposed; verify regulator startup/inrush behavior.

Refer to the schematic and [physical hardware test checklist](commissioning.md).
