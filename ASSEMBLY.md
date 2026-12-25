# 🔩 Assembly

JLCPCB solders R1, R2, C1, C2, C3 and the snooze button. You solder the rest by hand, in this order, because parts cover each other's joints.

1. Buzzer, on the front. The + pin goes in the hole marked +. Solder it on the back and cut the pins as short as possible.
2. Put Kapton tape over the buzzer joints, because the Pico sits above them.
3. BME280, on the back, with the sensor facing away from the board. Solder it on the front and cut the pins flush.
4. Pico WH, on the back, with USB at the board's left edge and the chips facing away from the board. Solder it on the front, then cut the pins to 1.5 mm or less. They stick out about 4.8 mm and would touch the screen.
5. LED, on the front, with the long leg in +. Lay the board in the front of the housing and push the LED into its hole before you solder it.
6. Printed spacer, on the front, with its notches over the Pico pins. Put the OLED on top with its pins at the top, and solder it on the back.
7. SCD4x, on the front, with the sensor facing away from the board. Solder it last, and don't wash the board afterwards.
8. Before the first power-up, measure between the 3V3 and GND test pads with a multimeter. It must not beep.

## 🏠 Housing

1. Print `front.stl`, `back.stl`, `button.stl` and `spacer.stl` as they lie. PLA or PETG, 0.2 mm layers, 3 walls.
2. Drop the button into the front, lay the board in and close the back.
3. Fasten it with four M2.5 x 12 mm pan head screws, straight into the plastic. Tighten them gently.

The 3 mm hole in the back reaches the BOOTSEL button.
