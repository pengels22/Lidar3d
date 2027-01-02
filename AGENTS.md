# LiDAR3D developer instructions

## Hardware-first policy (required)

- Use the actual connected ROCK 3C hardware: Linux GPIO, sysfs PWM, USB serial
  LiDAR, USB camera and I2C. There is one operational implementation.
- **Do not add simulated hardware, virtual devices, fake sensor data, mock
  runtime backends, automatic fallback to simulated outputs, or a dry-run
  output mode.** If a real interface is unavailable, report the missing device,
  path, permission or original error explicitly. Never silently report success.
- **Do not add an E-stop/emergency-stop subsystem**, E-stop wiring/GPIO, an
  E-stop UI control or state machine, or a requirement for one. The project is
  a small scanner, not an industrial machinery control system. Ordinary
  start/stop, cancel, shutdown, and truthful fault handling remain normal
  operating functions. Do not repurpose HOME or hardwired STBY as an output.
- Do not add commissioning, arming, approval, simulation, or acceptance flags
  that prevent otherwise valid hardware commands. Do not suppress, clamp or
  substitute outputs because a device is uncommissioned. Respect documented
  electrical/interface ranges and explicit user settings; reject invalid
  values with actionable errors, not silent changes. A requested motor duty
  within 0–100% and a positive finite duration are not prototype-gated.
- Keep direct device diagnostics independent where practical. A motor-only
  output test must work without an encoder attached; feedback-dependent
  regulation or scan positioning must report encoder faults explicitly.
- Report actual GPIO/PWM/device paths, requested values, and observed feedback
  separately. A successful write does not prove physical motion. No invented
  calibration or fabricated sensor readings.
- No simulation projects or alternate development/production execution paths.
  Pure algorithm tests and test-only call assertions may exercise code without
  hardware; they must never be imported or selectable by the runtime, nor
  represented as successful hardware verification.
- Work iteratively against physical hardware. Document unresolved pin mappings,
  calibration, and actual test results, not commissioning permission gates.
  Do not add new electrical hardware or mandatory control features without
  the owner's direction. Preserve ordinary power switching, electrical ratings,
  and normal cleanup behavior.
