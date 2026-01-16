
# 🌿 Environmental Monitoring with SCD4x, BME280 & OLED Display

![Python](https://img.shields.io/badge/Python-MicroPython-blue?logo=python) ![Platform](https://img.shields.io/badge/Platform-Raspberry%20Pi%20Pico-green?logo=raspberry-pi) ![License](https://img.shields.io/badge/License-MIT-yellow)

A MicroPython project for real-time monitoring of **CO₂, temperature, humidity, and pressure**. Data is collected from the **SCD4x CO₂ sensor** and **BME280 environmental sensor**, averaged for accuracy, and displayed on a **128x64 SSD1306 OLED** screen. Ideal for home, lab, or indoor air-quality monitoring.

---

## 🔹 Features

- ✅ Measures CO₂ concentration, temperature, humidity, and atmospheric pressure.
- ✅ Averages temperature and humidity readings from multiple sensors for improved accuracy.
- ✅ OLED display for real-time visualization.
- ✅ Warm-up countdown for sensor stabilization.
- ✅ Easy to extend or integrate with logging or IoT platforms.

---

## 📦 Hardware Requirements

| Component | Description |
|-----------|-------------|
| Raspberry Pi Pico | Microcontroller running MicroPython |
| SCD4x CO₂ Sensor | Measures CO₂, temperature, and humidity |
| BME280 Sensor | Measures temperature, humidity, and pressure |
| SSD1306 OLED (128x64) | Displays live readings |
| Jumper wires & breadboard | For prototyping |

---

### 🔌 Wiring Diagram


| Component          | Pin                                      |
| ------------------ | ---------------------------------------- |
| SCD4x (I2C0)       | SDA → GP0, SCL → GP1                     |
| BME280 (I2C0)      | SDA → GP0, SCL → GP1                     |
| OLED (SoftI2C)     | SDA → GP8, SCL → GP9                     |



> ⚠️ Note: The OLED uses **SoftI2C** to avoid conflicts with the primary I2C bus used by the sensors.


---

## 🛠️ Software Requirements

- **MicroPython** firmware installed on the board ([Download here](https://micropython.org/download/rp2-pico/))
- MicroPython libraries:
  - `scd4x.py` – SCD4x CO₂ sensor driver
  - `bme280.py` – BME280 sensor driver
  - `ssd1306.py` – OLED driver

---

## 💾 Installation

1. Install MicroPython on your Raspberry Pi Pico.
2. Upload the project files and dependencies to your Pico (via **Thonny** or **mpremote**):
```

main.py
scd4x.py
bme280.py
ssd1306.py

```
3. Connect the sensors and OLED as described in the wiring section.
4. Run the `main.py` script.

---

## 🔄 Usage

1. **Power On:** The OLED shows a warm-up countdown for the SCD4x sensor (~30 seconds).  
2. **Measurement Display:** Once the sensors are ready, the OLED displays:

```

Temp: 22.5°C
Humid: 45%
CO2: 420 ppm
Pres: 1013 hPa

````

3. The data refreshes every **5 seconds** automatically.

---

## ⚙️ Code Overview

### I2C Setup
Initializes the sensor bus and OLED:

```python
i2c_sensor = I2C(0, scl=Pin(1), sda=Pin(0), freq=100000)
i2c_oled = SoftI2C(scl=Pin(9), sda=Pin(8))
````

### Sensors Initialization

```python
scd4x = SCD4X(i2c_sensor)
bme = bme280.BME280(i2c=i2c_sensor, address=0x76)
```

### OLED Display Function

```python
def update_oled(temp, ppm, hum, pres):
    oled.fill(0)
    oled.text(f"Temp: {temp:.1f}C", 0, 16)
    oled.text(f"Humid: {hum}%", 0, 32)
    oled.text(f"CO2: {ppm} ppm", 0, 48)
    oled.text(f"Pres: {pres}", 0, 56)
    oled.show()
```

### Main Loop Logic

1. Check if SCD4x has new data.
2. Read measurements from SCD4x and BME280.
3. Convert BME280 values from strings to floats.
4. Compute average temperature and humidity.
5. Update OLED display.
6. Wait 5 seconds before repeating.

---

## 📊 Flowchart

```mermaid
flowchart TD
    A[Start] --> B[Initialize I2C & Sensors]
    B --> C[Warm-up countdown on OLED]
    C --> D{Data ready?}
    D -- Yes --> E[Read SCD4x & BME280]
    E --> F[Compute avg Temp & Humidity]
    F --> G[Update OLED display]
    D -- No --> H[Display Not Ready]
    G --> I[Wait 5s]
    H --> I
    I --> D
```

---

## 📈 Example OLED Output

```
Temp: 23.4°C
Humid: 47%
CO2: 415 ppm
Pres: 1012 hPa
```

---

## 🔧 Customization

* Change **update interval** by modifying `sleep(5)` in the main loop.
* Adjust OLED dimensions in the initialization if using a different screen.
* Add **data logging** to SD card or online database for long-term monitoring.

---

## 📜 License

This project is licensed under the **MIT License** – see the [LICENSE](LICENSE) file.

