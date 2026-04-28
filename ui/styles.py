from PySide6.QtGui import QColor

DARK_BG = "#1f1f1f"
PANEL_BG = "#2a2a2a"
DISPLAY_BG = "#101010"
BORDER = "#121212"
TEXT = "#e6e6e6"

LED_OFF = QColor(40, 40, 40)

WINDOW_MIN_W = 960
WINDOW_MIN_H = 540


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))