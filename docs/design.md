# LiDAR3D design-build baseline (Rev A)

## Instrument architecture

- Stationary tripod base: "Pi" (ROCK 3C), TB6612FNG, 5 V encoder-equipped
  worm drive, home switch, power/scan LEDs, ADS1115 monitor, drill battery.
- Continuous 360° external head rotation around calibrated axis (nominal
  1 RPM). Native TG30 scan runs independently. Lazy Susan bearing and
  six-wire slip ring; rotating USB hub, camera and LiDAR.
- Pi is a lightweight headless acquisition and control appliance. No desktop,
  Docker, geometry, panorama stitching, rendering or full-scan RAM buffer.
- Direct WPA-protected AP, proposed SSID LiDAR3D-001 and 192.168.73.1.
  Mac connects directly; no internet/client network required.
- Separate control/telemetry, binary LiDAR, timestamped encoder and camera
  channels. Common monotonic timebase on Pi with documented sensor latency.
  Bounded disk spool; Mac acknowledges complete verified data before deletion.
  Loss of Wi-Fi should not lose captured data. Preview may be lower-rate
  than acquisition. Ordinary stop, cancel, fault reporting and retry semantics must be explicit. No E-stop subsystem or simulated runtime backend.
- Mac owns project files, calibration, point cloud generation, camera
  registration/panoramas, room registration, floor plans, export.
- No protocol, access point deployment, remote scan service or Mac app
  implemented yet. Camera 5° frame spacing and 1 RPM are design defaults,
  not measured hardware capability.

## Mac project and capture workflow

- Project info pane: address, client, project number/name, operator, notes.
  Floors grouped by numeric level; room name and persistent auto number;
  multiple scan station IDs per room.
- Draw simple room footprint, select two perpendicular reference walls,
  rotate axes/reference to match real heading before initial scan.
  Lock room reference for subsequent stations. Text inputs for DISTO X/Y/Z,
  rotation slider and visible scanner heading arrow; calibrate scanner
  origin and tripod level. No cones or additional ToF sensors required.
- Add scan (+) within same room with same reference walls; retain individual
  measured poses and original scans. Multiple positions capture geometry
  behind obstructions (e.g. an island).
- Show scan, camera preview, progress, supply voltages and faults on Mac.
  Raw data retained; geometry may be refined without stretching measurements.
- Auto-load rooms by floor into common 2D workspace. Select a doorway,
  archway or hallway opening in one room and link to corresponding opening
  in another. Generate layout only after links are entered.
- Doorway records include width, height, jamb positions, orientation,
  threshold and wall/opening depth with measurement confidence. Support
  manual DISTO correction if depth or geometry occluded. Fit room rigid
  transforms accounting for wall thickness; flag overlaps, mismatched
  openings, gaps, unconnected rooms and inconsistent connection cycles.
  A doorway alone may be ambiguous; request additional constraints.
- Planned outputs: original point clouds, colorized views, panoramas,
  dimensioned floor plans, 3D model and CAD/point-cloud export. Exact export
  formats and acceptance tolerances still to be selected.

## Implementation order

1. Revision A hardware and direct real-device diagnostics (current).
2. Motor commissioning, home, absolute angle and timing calibration.
3. Headless scanner service, AP networking, data streams and recovery.
4. Mac acquisition, projects and station placement workflow.
5. Room geometry, camera registration and scan quality checks.
6. Doorway-linked floor plan generation and dimensional export.

Hardware schematic and wiring guide govern electrical details. [AGENTS.md](../AGENTS.md) governs the hardware-first implementation. Rev A does not imply physical validation.

## System status indicator

The Mac UI shows a single System OK / Fault indicator. Fault is triggered
when the measured 5 V rail is below 4.5 V or the LiDAR reports any error.
Show the reason and measured voltage in the detail view. Missing or invalid
telemetry is displayed as Fault with an unavailable-data reason so stale
values cannot imply OK. Clear the indicator once valid readings are healthy.
This indicator reports status and does not itself command motor shutdown.
The status evaluator is in `lidar3d/status.py`. LiDAR error decoding and live
UI/telemetry integration remain to be implemented against the actual device.

## Homing and rotation calibration

`lidar3d/homing.py` implements real HOME input and encoder-based homing.
Seek, release and back off, approach slowly, then record the activation count
as the zero reference. Calibration measures elapsed time and encoder delta
between home and the next activation after release. CLI commands are
`home` and `calibrate-rotation`. Results are printed for now. Continuous
speed regulation and persistent calibration are still to be integrated.
