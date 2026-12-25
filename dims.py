"""Shared dimensions in mm. x right, y down, seen from the front; z up from the board's front face."""
W, H, T = 80.0, 40.0, 1.6
CORNER = 4.0
HOLES = ((3.2, 3.2), (W - 3.2, 3.2), (3.2, H - 3.2), (W - 3.2, H - 3.2))
SLOT_X, SLOT_Y0, SLOT_Y1, SLOT_W = 53.4, 6.0, 34.0, 1.6

OLED_X, OLED_Y, OLED_S = 2.0, 6.35, 27.3        # module corner and size
OLED_PIN_Y = OLED_Y + 1.65
OLED_LIFT = 5.4                                 # module's back above the board: 7.5 mm pins just reach through
OLED_THICK = 2.37
OLED_VIEW = (OLED_X + 13.65, OLED_Y + 11.89, 22.9, 12.0)     # centre and size of the visible area

COL_X = 36.6                                    # LED, buzzer and button share this centre line
LED_Y, BUZZER_Y, BUTTON_Y = 6.5, 20.0, 34.0
BUZZER_D, BUZZER_H = 12.0, 9.5
BUTTON_H = 1.5

SENS_X = 66.0
SCD_PIN_Y, SCD_MAX, SCD_MAX_W = 31.3, 25.0, 24.0      # CO2 module: pins at its bottom edge, largest height and width
SCD_TOP = 2.54 + 1.6 + 6.5
BME_PIN_Y, BME_MAX = 4.5, 15.5                  # on the back, pins at its top edge

PICO_X, PICO_Y, PICO_L, PICO_W = 1.13, 9.5, 51.0, 21.0
PICO_LIFT = 2.54
PICO_BOOTSEL = (13.13, 16.5)
