# Builds firmware.uf2: MicroPython for the Pico W with the program inside. For Linux on x86-64 or WSL, called by install.py.
set -e
SRC="$1"
WORK="$HOME/micropython-pico"
MPY=micropython-1.26.1
CMAKE=cmake-3.31.6-linux-x86_64
ARM=arm-gnu-toolchain-14.2.rel1-x86_64-arm-none-eabi
mkdir -p "$WORK/app"
cd "$WORK"
[ -d $MPY ] || curl -fL https://micropython.org/resources/source/$MPY.tar.xz | tar xJ
[ -d $CMAKE ] || curl -fL https://github.com/Kitware/CMake/releases/download/v3.31.6/$CMAKE.tar.gz | tar xz
[ -d $ARM ] || curl -fL https://developer.arm.com/-/media/Files/downloads/gnu/14.2.rel1/binrel/$ARM.tar.xz | tar xJ
export PATH="$WORK/$ARM/bin:$WORK/$CMAKE/bin:/usr/bin:/bin"

cp "$SRC"/co2.py "$SRC"/sky.py "$SRC"/guard.py "$SRC"/nlalert.py "$SRC"/drivers/*.py app/
cat > app/manifest.py <<M
include("\$(PORT_DIR)/boards/RPI_PICO_W/manifest.py")
for name in ("co2", "sky", "guard", "nlalert", "bme280", "scd4x", "ssd1306"):
    module(name + ".py", base_path="$WORK/app", opt=0)
M
make -C $MPY/mpy-cross -j"$(nproc)" > build.log 2>&1
make -C $MPY/ports/rp2 BOARD=RPI_PICO_W FROZEN_MANIFEST="$WORK/app/manifest.py" -j"$(nproc)" >> build.log 2>&1 || {
    grep -n "rror" build.log | head -20
    echo "the build failed, see $WORK/build.log"
    exit 1
}
cp $MPY/ports/rp2/build-RPI_PICO_W/firmware.uf2 "$SRC/firmware.uf2"
