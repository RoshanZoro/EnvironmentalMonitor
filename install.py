"""Compile co2.py and install everything on the Pico:  python install.py [COM7]

co2.py is compiled here because compiling it on the Pico fragments its memory and HTTPS then fails.
"""
import pathlib
import subprocess
import sys

here = pathlib.Path(__file__).parent
port = sys.argv[1] if len(sys.argv) > 1 else "auto"
if not (here / "config.py").exists():
    sys.exit("config.py is missing: copy config.example.py to config.py and fill it in")
subprocess.run([sys.executable, "-m", "mpy_cross", "-o", here / "co2.mpy", here / "co2.py"], check=True)
files = [here / "co2.mpy", here / "config.py", here / "main.py", *sorted((here / "drivers").glob("*.py"))]
subprocess.run([sys.executable, "-m", "mpremote", "connect", port, "fs", "cp", *files, ":", "+",
                "exec", "import os\nif 'co2.py' in os.listdir(): os.remove('co2.py')", "+", "reset"], check=True)
print("installed")
