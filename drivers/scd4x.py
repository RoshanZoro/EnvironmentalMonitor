# MicroPython driver for Sensirion SCD4x CO2 sensor
# Works on Raspberry Pi Pico / Pico W

import time
import struct

class SCD4X:
    def __init__(self, i2c, addr=0x62):
        self.i2c = i2c
        self.addr = addr

    def _crc8(self, data):
        crc = 0xFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 0x80:
                    crc = (crc << 1) ^ 0x31
                else:
                    crc <<= 1
                crc &= 0xFF
        return crc

    def _read_words(self, cmd, words):
        self.i2c.writeto(self.addr, struct.pack(">H", cmd))
        time.sleep_ms(5)
        raw = self.i2c.readfrom(self.addr, words * 3)

        result = []
        for i in range(words):
            d = raw[i*3:i*3+2]
            c = raw[i*3+2]
            if self._crc8(d) != c:
                raise ValueError("CRC mismatch")
            result.append(struct.unpack(">H", d)[0])
        return result

    def _write_cmd(self, cmd):
        self.i2c.writeto(self.addr, struct.pack(">H", cmd))

    def start_periodic_measurement(self):
        self._write_cmd(0x21B1)

    def stop_periodic_measurement(self):
        self._write_cmd(0x3F86)

    def get_data_ready(self):
        val = self._read_words(0xE4B8, 1)[0]
        return bool(val & 0x07FF)

    @property
    def data_ready(self):
        return self.get_data_ready()

    @property
    def measurement(self):
        co2, temp_raw, hum_raw = self._read_words(0xEC05, 3)
        temp = -45 + 175 * (temp_raw / 65535)
        humidity = 100 * (hum_raw / 65535)
        return co2, round(temp, 2), round(humidity, 2)

