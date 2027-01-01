"""Put the monitor on a Raspberry Pi Pico W:  python install.py [COM7]

firmware.uf2 is MicroPython with the program inside, so the program does not use up the memory. Your settings from
config.py are copied to the Pico as a separate file. After changing the program, build the firmware first:
python install.py --build [COM7]   (on Windows this needs WSL)
"""
import glob
import pathlib
import shutil
import string
import subprocess
import sys
import time

import radar_map

here = pathlib.Path(__file__).resolve().parent
args = [a for a in sys.argv[1:] if a != "--build"]
mp = [sys.executable, "-m", "mpremote", "connect", args[0] if args else "auto"]


def build():
    path = here.as_posix()
    if sys.platform == "win32":
        path = "/mnt/" + path[0].lower() + path[2:]
        subprocess.run(["wsl", "-e", "bash", path + "/build_firmware.sh", path], check=True)
    else:
        subprocess.run(["bash", path + "/build_firmware.sh", path], check=True)


def bootloader_drive():
    places = [d + ":/" for d in string.ascii_uppercase] if sys.platform == "win32" else [
        p + "/" for w in ("/Volumes/RPI-RP2", "/media/*/RPI-RP2", "/run/media/*/RPI-RP2") for p in glob.glob(w)]
    for p in places:
        if pathlib.Path(p + "INFO_UF2.TXT").exists():
            return p


if not (here / "config.py").exists():
    sys.exit("config.py is missing: copy config.example.py to config.py and fill it in")
try:
    radar_map.build()
except OSError as e:
    print("no coastline on the radar page, the map data could not be downloaded:", e)
if "--build" in sys.argv:
    build()

if not bootloader_drive():
    subprocess.run([*mp, "bootloader"])
drive = None
for _ in range(20):
    drive = bootloader_drive()
    if drive:
        break
    time.sleep(1)
else:
    sys.exit("Pico not found. Hold its BOOTSEL button while you plug it in, then run this again.")
print("copying the firmware")
shutil.copyfile(here / "firmware.uf2", drive + "firmware.uf2")

files = [here / "config.py", here / "main.py", here / "sky.bin", here / "sound.bin", here / "verse.bin", here / "fonts" / "font5x8.bin",
         *here.glob("radar_map.bin")]
clean = "import os\nfor f in ('co2.py', 'co2.mpy', 'sky.mpy', 'nlalert.py', 'bme280.py', 'scd4x.py', 'ssd1306.py'):\n if f in os.listdir(): os.remove(f)"
for _ in range(8):
    time.sleep(3)
    if subprocess.run([*mp, "fs", "cp", *files, ":", "+", "exec", clean, "+", "reset"]).returncode == 0:
        print("installed")
        break
else:
    sys.exit("The firmware is installed, but the settings could not be copied. Unplug the Pico and run this again.")
