
# 🌿 Environmental Monitoring with SCD4x, BME280 & OLED Display

![Python](https://img.shields.io/badge/Python-MicroPython-blue?logo=python) ![Platform](https://img.shields.io/badge/Platform-Raspberry%20Pi%20Pico%20W-green?logo=raspberry-pi) ![License](https://img.shields.io/badge/License-MIT-yellow)

A MicroPython project that monitors **CO₂, temperature, humidity, and pressure** in a room. A Raspberry Pi Pico W reads an **SCD4x CO₂ sensor** and a **BME280**, and shows the values on a **128x64 SSD1306 OLED**. Over Wi-Fi it also shows the time, weather, a rain radar, news headlines, market prices and a daily Bible verse. For your location it shows the moon, the stars, and when you can see planets, meteors or the aurora. The repo includes a PCB and a 3D-printable housing.

![Housing](case/housing-front.png)

---

## 🔹 Features

- ✅ Measures CO₂ concentration, temperature, humidity, and atmospheric pressure.
- ✅ Averages temperature and humidity from both sensors, and corrects CO₂ for air pressure.
- ✅ Shows a CO₂ bar, a trend arrow and a 3-hour graph.
- ✅ Sounds the alarm only at 5000 ppm. Below that, a stuffy room only shows on the screen and the LED.
- ✅ Snooze button that mutes the alarm for 10 minutes (BOOTSEL works too).
- ✅ Night mode from 22:00 to 07:00 that shows only the time and CO₂. The screen dims at 22:00 and gets darker until 23:00.
- ✅ Siren for an NL-Alert at your location (Netherlands only).
- ✅ Clock, weather, rain warning, news and market prices over Wi-Fi.
- ✅ Rain radar around your location, with a one-hour forecast and the rain at your spot in mm/h.
- ✅ Bible verse of the day between Roman pillars.
- ✅ Moon phase with the tilt you see from your location, plus rise and set times.
- ✅ Star map with constellations, planets, nebulae and galaxies above your horizon.
- ✅ Cards for planets, meteor showers and the aurora that only appear when it is dark and clear enough to see them.
- ✅ List of coming sky events until 2036, such as eclipses.
- ✅ Holiday screens, snow, and a countdown with fireworks and sound at New Year.
- ✅ Restarts the CO₂ sensor when it stops responding, and keeps the clock and online pages running meanwhile. Impossible CO₂ values are ignored.
- ✅ Keeps measuring and sounding the alarm when the screen or the internet fails, and reconnects by itself.
- ✅ Restarts itself when the program hangs or crashes, and saves a note about what it was doing.
- ✅ Custom PCB and 3D-printable housing.

---

## 📦 Hardware Requirements

| Component | Description |
|-----------|-------------|
| Raspberry Pi Pico W / WH | Microcontroller running MicroPython |
| SCD4x CO₂ Sensor | Measures CO₂, temperature, and humidity |
| BME280 Sensor | Measures temperature, humidity, and pressure |
| SSD1306 OLED (128x64) | Displays live readings |
| 5 mm LED + 330 Ω resistor | Shows the air quality at a glance |
| Passive buzzer + 100 Ω resistor | Alarm |
| Push button (optional) | Snoozes the alarm, opens the rain radar |
| Jumper wires & breadboard, or the PCB | For connecting the parts |

> ⚠️ Note: An SCD40 is only specified up to 2000 ppm. Use an **SCD41** (up to 5000 ppm) if you want the alarm.

---

### 🔌 Wiring Diagram


| Component          | Pin                                      |
| ------------------ | ---------------------------------------- |
| SCD4x (I2C0)       | SDA → GP0, SCL → GP1                     |
| BME280 (I2C0)      | SDA → GP0, SCL → GP1                     |
| OLED (SoftI2C)     | SDA → GP8, SCL → GP9                     |
| LED                | GP19 → 330 Ω → LED → GND                 |
| Buzzer             | GP20 → 100 Ω → buzzer → GND              |
| Snooze button      | GP22 → button → GND                      |



> ⚠️ Note: The OLED uses **SoftI2C** to avoid conflicts with the primary I2C bus used by the sensors.


---

## 🧩 PCB

![PCB](pcb/board-top.png)

The board is 80 x 40 mm with two layers. The screen, LED, buzzer, button and CO₂ sensor go on the front, the Pico and BME280 on the back. A slot in the board keeps the Pico's heat away from the sensors.

To order it at JLCPCB with the small parts already soldered:

1. Upload `pcb/co2-monitor-gerbers.zip`.
2. Turn on assembly for the top side.
3. Add `pcb/jlc-bom.csv` and `pcb/jlc-cpl.csv`.

The steps for soldering the rest are in [ASSEMBLY.md](ASSEMBLY.md). Follow their order, because some parts cover the solder joints of others.

> ⚠️ Note: This board has not been built yet. Sensor modules come in different sizes, so measure yours before ordering:

| Part | Maximum size | Pin order, sensor or screen facing you |
|------|--------------|-----------|
| SCD4x module | 24 mm wide, 25 mm tall | GND, VCC, SCL, SDA |
| BME280 module | 15 mm wide, 15.5 mm tall | VIN, GND, SCL, SDA |
| OLED module | 27.3 x 27.3 mm | GND, VCC, SCL, SDA |
| Buzzer | 12 mm across, 10.5 mm tall | |

---

## 🏠 Housing

![Exploded view](case/housing-exploded.png)

The housing is 85 x 45 x 25 mm and has four printed parts: `front.stl`, `back.stl`, `button.stl` and `spacer.stl` in the `case` folder. The spacer holds the screen at the right height. Four M2.5 x 12 mm screws close it. An inner wall passes through the slot in the PCB, so the sensors have their own ventilated chamber.

Like the PCB, it has not been printed yet. The STEP files are included, and `case/case.py` builds everything from the sizes in `dims.py`.

---

## 🛠️ Software Requirements

- Python on your computer with `mpremote`
- `firmware.uf2` from this repo. It is **MicroPython 1.26.1** for the Pico W with the program already inside.
- MicroPython libraries, included in `drivers` and in the firmware:
  - `scd4x.py`: SCD4x CO₂ sensor driver
  - `bme280.py`: BME280 sensor driver
  - `ssd1306.py`: OLED driver

---

## 💾 Installation

1. Connect the sensors and OLED as described in the wiring section.
2. Copy `config.example.py` to `config.py` and fill in your Wi-Fi, your location and, if you want, a free [Finnhub](https://finnhub.io/register) key. Git ignores `config.py`, so your passwords stay on your computer.
3. Hold the BOOTSEL button on the Pico while you plug it in.
4. Install the tool and upload everything:
```

pip install mpremote
python install.py

```
5. The monitor starts by itself, now and every time it gets power.

`install.py` draws the radar map for your location, copies the firmware and then your settings. For an update you don't need the BOOTSEL button.

The program is part of the firmware because it is too big to load into the Pico's memory. From flash it leaves about 115 KB free. To put your own changes on the Pico, run `python install.py --build`. That builds the firmware on Linux or in WSL on Windows, and downloads about 300 MB of tools the first time.

---

## 🔄 Usage

1. **Power On:** The OLED shows a warm-up screen until the SCD4x gives its first reading.
2. **Measurement Display:** Once the sensors are ready, the OLED shows the CO₂ value with temperature, humidity and pressure. In between it shows one other page, picked at random. A page that was just shown has to wait. When the air gets worse than 1200 ppm, only the CO₂ page and its graph stay.

| CO₂ | Screen | LED | Sound |
|-----|--------|-----|-------|
| below 800 ppm | Fresh air | Short flash at every reading | None |
| 800 to 1200 ppm | OK | Slow fade | None |
| 1200 to 2000 ppm | Stuffy | Blinks | None |
| 2000 to 5000 ppm | Very stuffy | Blinks | None |
| 5000 ppm and up | UNSAFE! AIR OUT | Blinks fast | Loud alarm every 8 seconds |

3. The CO₂ reading refreshes every **5 seconds** automatically.
4. The alarm needs three high readings in a row, so breathing on the sensor does not set it off. It stops below 4500 ppm. Press the button to mute it for 10 minutes.
5. Without an alarm, the button opens the rain radar. Press it again to go back.
6. If the program hangs, the Pico restarts after about a minute. After a crash it takes 10 seconds. The time and the step it was on are saved in `errors.txt` on the Pico. To read it:
```

python -m mpremote exec "print(open('errors.txt').read())"

```
If the file does not exist, nothing went wrong.

---

## ⚙️ Code Overview

### I2C Setup
Initializes the sensor bus and OLED:

```python
i2c = I2C(0, scl=Pin(1), sda=Pin(0), freq=100000)
i2c_oled = SoftI2C(scl=Pin(9), sda=Pin(8))
```

### Sensors Initialization

```python
scd = SCD4X(i2c)
bme = bme280.BME280(i2c=i2c, address=0x76)
```

### CO₂ Levels

```python
CO2_OK, CO2_HIGH, CO2_BAD = 800, 1200, 2000     # screen and LED only, never any sound
CO2_UNSAFE = 5000            # 8-hour workplace limit; the only level that sounds the alarm
CO2_CLEAR = 4500             # alarm ends below this
```

### Main Loop Logic

1. Check if the SCD4x has new data, and read the BME280 along with it.
2. Average temperature and humidity, and correct CO₂ for the air pressure.
3. Restart the sensor if no reading arrives for 8 seconds.
4. Update the alarm, LED and snooze button.
5. Keep Wi-Fi connected, and download weather, radar, news, prices, the verse or the aurora forecast when they are due. Downloads run in small steps, so the screen keeps moving.
6. Pick the page to show and draw it. The sky pages are in `sky.py`, the automatic restart is in `guard.py` and the NL-Alert check is in `nlalert.py`.

---

## 📊 Flowchart

```mermaid
flowchart TD
    A[Start] --> B[Initialize I2C, Sensors & Wi-Fi]
    B --> C[Warm-up screen on OLED]
    C --> D{New CO2 data?}
    D -- Yes --> E[Read SCD4x & BME280]
    E --> F[Average values, correct CO2 for pressure]
    F --> G{5000 ppm or more, 3 times in a row?}
    G -- Yes --> H[Sound alarm]
    G -- No --> I[Update LED]
    H --> I
    D -- No --> J{No data for 8 s?}
    J -- Yes --> K[Restart sensor]
    J -- No --> I
    K --> I
    I --> L[Fetch online data if due]
    L --> M[Draw page on OLED]
    M --> D
```

---

## 📈 Example OLED Output

![Screens](screens.png)

### 🌧️ Rain Radar

![Rain radar](radar.gif)

The radar plays the last 20 minutes and then the coming hour. It works out how fast the rain moves from the last three radar pictures and moves it along, so the forecast is an estimate. Checkered areas are light rain, solid areas are heavier rain. Next to the time is the rain at your location.

### 📖 Verse of the Day

![Verse of the day](verse.gif)

Long verses continue on a second page.

### 🌙 Moon, Stars and Planets

![Moon, stars, planets, meteors and aurora](sky.gif)

The Pico calculates all positions itself. Compared with the PyEphem library, planets and the moon are within 0.2 degrees, and rise and set times within a minute.

- **Moon:** tilted the way you see it. In the southern hemisphere it is upside down.
- **Stars:** the view turns along the horizon and draws the constellations it passes. During the day it shows the coming night.
- **Planets:** a card appears when Mercury, Venus, Mars, Jupiter or Saturn is visible now or within the hour. It has to be dark enough, the planet at least 7 degrees up, and the forecast at most 60% clouds.
- **Meteors:** a card appears around the peak of eight yearly showers. The number per hour is an estimate for a sky with town lights.
- **Aurora:** a card appears when the magnetic storm is strong enough for your latitude. The limit is a rule of thumb.

In night mode the clock gets an extra line when meteors or the aurora are visible.

> ⚠️ Note: The eclipses and close meetings in the events list were calculated for the Netherlands. For another place, change `OBSERVER` in `sky_art.py` and run it.

### 🚨 NL-Alert

In the Netherlands the monitor looks for NL-Alerts every 5 minutes, and every minute at night. If one covers your location or comes within 1 km of it, the siren sounds for up to 10 minutes and the screen shows the text. This works in night mode too. Press the button to stop the siren, and again to remove the text.

Test messages, all-clears and alerts for other places stay silent. Your location is not sent anywhere, because the Pico downloads the list and compares the areas itself. When it could not check for 15 minutes, the screen says "NL off", or "NL-Alert offline" at night.

> ⚠️ Note: Use this as a backup and keep NL-Alert on your phone. The monitor needs power, Wi-Fi and internet, and I found no official documentation for the feed it uses, so the feed could change or stop.

### 🎆 New Year

![New Year](new-year.gif)

The countdown starts at 23:59 and the fireworks last 10 minutes, in night mode too. The screen goes to full brightness for it. The buzzer beeps the last three seconds and then plays about 14 seconds of whistles, bangs and crackle that match the rockets on the screen. Press the button to stop the sound.

---

## 🔧 Customization

The settings are at the top of `co2.py`. Run `python install.py --build` after a change. For `config.py` alone, `python install.py` is enough.

* Change the **CO₂ levels** with `CO2_OK`, `CO2_HIGH`, `CO2_BAD` and `CO2_UNSAFE`.
* Change the **night hours** with `NIGHT_START` and `NIGHT_END`, and the **brightness** with `EVENING_OLED` and `NIGHT_OLED`.
* Turn off the **NL-Alert siren** with `NL_ALERT = False`, or change its volume with `SIREN_VOL`.
* Pick your own **news feed** with `NEWS_URL` and your own **stocks** with `TICKER_PAGES`.
* Change the **width of the radar map** with `RADAR_KM` in `config.py`.
* Change how often each **page** appears with `CHANCE`. 0 turns a page off.
* Change how many **clouds** still count as clear with `CLOUDS_MAX` in `sky.py`.
* Change the pillars and grapes in `verse_art.py`. Run it afterwards to rebuild `verse.bin` (needs `numpy`).
* Turn off the New Year sound with `NEW_YEAR_SOUND = False`. To change it, edit `sound_art.py` and run it to rebuild `sound.bin`.
* Turn off the holiday screens with `FESTIVE = False`, or the online pages with `USE_WIFI = False`.
* Change the board or housing by editing `dims.py`. Then run `pcb/make_board.py` with KiCad's own Python, and `case/case.py` with a Python that has CadQuery.

---

## 🙏 Credits

- Weather: [Open-Meteo](https://open-meteo.com)
- Radar pictures: [RainViewer](https://www.rainviewer.com)
- Map data: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors
- Bible verse: [OurManna](https://ourmanna.com)
- NL-Alerts: [public-warning.app](https://api.public-warning.app/api/v1/providers/nl-alert/alerts)
- Aurora forecast: [NOAA Space Weather Prediction Center](https://www.swpc.noaa.gov)
- Moon and planet surfaces: [Solar System Scope](https://www.solarsystemscope.com/textures/) (CC BY 4.0), scaled down and converted to 1-bit
- Stars and constellation lines: [d3-celestial](https://github.com/ofrohn/d3-celestial) by Olaf Frohn (BSD 3-Clause)
- Firmware: [MicroPython](https://micropython.org) (MIT) and the libraries in it. Their licenses are in the `licenses` folder.
- Fonts: [Spleen](https://github.com/fcambus/spleen) by Frederic Cambus (BSD 2-Clause) and Adobe Times from the X11 fonts. Their licenses are in the `fonts` folder.

---

## 📜 License

This project is licensed under the **MIT License**, see the [LICENSE](LICENSE) file.
