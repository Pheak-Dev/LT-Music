"""LT-Music theme: red + blue neon identity."""
from kivy.utils import get_color_from_hex

BG = "#080A12"
BG_DARK_BLUE = "#101A30"
NEON_RED = "#FF1744"
ELECTRIC_BLUE = "#168BFF"
WHITE = "#FFFFFF"
MUTED = "#8FA0C0"

# Translucent "glass" panel colours (RGBA tuples)
GLASS = (1, 1, 1, 0.06)
GLASS_BORDER_RED = (1, 0.09, 0.27, 0.55)
GLASS_BORDER_BLUE = (0.09, 0.545, 1, 0.55)


def rgba(hex_color, alpha=1.0):
    r, g, b, _ = get_color_from_hex(hex_color)
    return (r, g, b, alpha)
