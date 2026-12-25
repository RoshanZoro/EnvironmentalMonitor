# Copy this file to config.py and fill in your own values. Git ignores config.py.

# In order of preference: the first network with a usable signal is used. Open network: "" as password.
WIFI_NETWORKS = (
    ("your-wifi", "your-password"),
    ("", ""),
)

LAT, LON = 52.37, 4.90          # location for the weather
TZ = "Europe%2FAmsterdam"

FINNHUB_KEY = ""                # optional, free key from finnhub.io/register
