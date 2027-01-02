"""ADS1115 Rev A diagnostics. No battery cutoff or charge estimate inferred.

Only use after the input isolation and supply sequencing are commissioned.
The bus is supplied explicitly; no I2C bus number is assumed.
"""
import time
from dataclasses import dataclass

ADDRESS = 0x48
BATTERY_SCALE = (47_000 + 6_800) / 6_800
RAIL_SCALE = 2.0
PGA_FULL_SCALE = 4.096
CONFIG = 0x01
CONVERSION = 0x00


def adc_volts(raw):
    """Signed 16-bit conversion at +/-4.096 V PGA."""
    if not 0 <= raw <= 0xFFFF:
        raise ValueError("invalid ADC word")
    return (raw - 0x10000 if raw & 0x8000 else raw) * PGA_FULL_SCALE / 32768


@dataclass(frozen=True)
class PowerReading:
    battery_v: float
    rail_v: float


class ADS1115:
    def __init__(self, bus, address=ADDRESS):
        self.bus, self.address = bus, address

    def _read_word(self, register):
        data = self.bus.read_i2c_block_data(self.address, register, 2)
        if len(data) != 2:
            raise IOError("short ADS1115 read")
        return (data[0] << 8) | data[1]

    def channel_volts(self, channel, timeout=0.1):
        if channel not in (0, 1):
            raise ValueError("only Rev A divider channels 0 and 1 assigned")
        # OS=start; MUX=AINx/GND; PGA=4.096; single-shot; 128 SPS; comparator off.
        config = 0xC383 | (channel << 12)
        self.bus.write_i2c_block_data(self.address, CONFIG,
                                      [config >> 8, config & 0xFF])
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self._read_word(CONFIG)
            if status & 0x7FFF != config & 0x7FFF:
                raise IOError("ADS1115 configuration mismatch")
            if status & 0x8000:
                value = adc_volts(self._read_word(CONVERSION))
                # Allow minor zero-offset noise, but flag reverse polarity/out-of-range.
                if not -0.005 <= value <= 3.3:
                    raise ValueError("ADS1115 input outside expected 3.3 V range")
                return max(0.0, value)
            time.sleep(0.002)
        raise TimeoutError("ADS1115 conversion timed out")

    def read(self):
        return PowerReading(self.channel_volts(0) * BATTERY_SCALE,
                            self.channel_volts(1) * RAIL_SCALE)
