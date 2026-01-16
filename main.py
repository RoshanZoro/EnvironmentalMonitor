from machine import Pin, I2C, SoftI2C
from time import sleep
from scd4x import SCD4X
from ssd1306 import SSD1306_I2C
import bme280

# -----------------------------
# I2C SETUP
# -----------------------------
i2c_sensor = I2C(0, scl=Pin(1), sda=Pin(0), freq=100000)
i2c_oled = SoftI2C(scl=Pin(9), sda=Pin(8))

# Sensors
scd4x = SCD4X(i2c_sensor)
bme = bme280.BME280(i2c=i2c_sensor, address=0x76)

# OLED
WIDTH = 128
HEIGHT = 64
oled = SSD1306_I2C(WIDTH, HEIGHT, i2c_oled)

# -----------------------------
# OLED UPDATE FUNCTION
# -----------------------------
def update_oled(temp, ppm, hum, pres):
    oled.fill(0)
    oled.text("Temp: {:.1f}C".format(temp), 0, 16)
    oled.text("Humid: {}%".format(hum), 0, 32)
    oled.text("CO2: {} ppm".format(ppm), 0, 48)
    oled.text("Pres: {}".format(pres), 0, 56)
    oled.show()

# -----------------------------
# SENSOR STARTUP
# -----------------------------
print("Starting SCD4x...")
scd4x.stop_periodic_measurement()
sleep(1)
scd4x.start_periodic_measurement()

# Warm‑up countdown
for t in range(30, 0, -1):
    oled.fill(0)
    oled.text("Warm up...", 24, 24)
    oled.text("Wait {}s".format(t), 24, 40)
    oled.show()
    sleep(1)

# -----------------------------
# MAIN LOOP
# -----------------------------
while True:
    if scd4x.data_ready:
        co2, temp_scd, hum_scd = scd4x.measurement

        # Read BME280 only once per loop
        temp_bme_str, pres_bme_str, hum_bme_str = bme.values

        # Convert BME280 strings → floats
        temp_bme = float(temp_bme_str[:-1])
        hum_bme = float(hum_bme_str[:-1])

        # Averages
        avg_temp = round((temp_scd + temp_bme) / 2, 2)
        avg_hum = round((hum_scd + hum_bme) / 2, 2)

        update_oled(avg_temp, co2, avg_hum, pres_bme_str)

    else:
        oled.fill(0)
        oled.text("Not Ready", 24, 32)
        oled.show()

    sleep(5)
