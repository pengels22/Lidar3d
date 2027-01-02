#!/usr/bin/env bash
set -euo pipefail
# Installs dependencies only; does not enable PWM, services, or movement.
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip python3-libgpiod gpiod usbutils python3-smbus i2c-tools
cd "$(dirname "$0")/.."
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m unittest discover -s tests -v
echo "Run .venv/bin/python -m lidar3d.cli doctor (read-only)."
