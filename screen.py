"""
screen.py – Capture the Polytopia game window and optionally overlay a labeled grid.
"""

import io
import time

import mss
import pygetwindow as gw
from PIL import Image, ImageDraw, ImageFont

import config


def find_game_window():
    """
    Locate the Polytopia game window by title substring.
    Returns a pygetwindow Window object, or None if not found.
    Excludes windows whose titles suggest a code editor or IDE.
    """
    EXCLUDE_KEYWORDS = ["Antigravity", "Visual Studio", "Code", "Cursor"]
    windows = gw.getWindowsWithTitle(config.GAME_WINDOW_TITLE)
    if not windows:
        return None
    for w in windows:
        if any(kw.lower() in w.title.lower() for kw in EXCLUDE_KEYWORDS):
            continue
        if w.width > 0 and w.height > 0:
            return w
    return None


def capture(window=None):
    """
    Capture the game window and return a PIL Image + bounding box.
    """
    if window is None:
        window = find_game_window()

    if window is not None:
        bbox = {
            "left": window.left,
            "top": window.top,
            "width": window.width,
            "height": window.height,
        }
    else:
        with mss.mss() as sct:
            mon = sct.monitors[1]
        bbox = {
            "left": mon["left"],
            "top": mon["top"],
            "width": mon["width"],
            "height": mon["height"],
        }

    with mss.mss() as sct:
        raw = sct.grab(bbox)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")

    return img, bbox


def _col_label(c):
    """Convert column index to spreadsheet-style label: 0→A, 25→Z, 26→AA."""
    label = ""
    n = c + 1  # 1-indexed
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        label = chr(65 + remainder) + label
    return label


def add_grid_overlay(img, cols=None, rows=None):
    """Draw a labeled grid on top of the image.

    Columns use spreadsheet-style labels (A–Z, AA–AF, etc.).
    Rows use numbers (1–N).

    Returns:
        - The annotated image
        - A dict mapping cell labels to (center_x, center_y) in image coords
    """
    w, h = img.size
    if cols is None:
        cols = config.GRID_COLS
    if rows is None:
        rows = config.GRID_ROWS

    cell_w = w / cols
    cell_h = h / rows

    overlay = img.copy()
    draw = ImageDraw.Draw(overlay)

    try:
        font = ImageFont.truetype("arial.ttf", 14)
    except Exception:
        font = ImageFont.load_default()

    grid_color = (255, 255, 0)
    cell_map = {}

    for r in range(rows):
        for c in range(cols):
            x0 = int(c * cell_w)
            y0 = int(r * cell_h)
            x1 = int((c + 1) * cell_w)
            y1 = int((r + 1) * cell_h)

            draw.rectangle([x0, y0, x1, y1], outline=grid_color, width=1)

            label = "{}{}".format(_col_label(c), r + 1)
            draw.text((x0 + 2, y0 + 1), label, fill=grid_color, font=font)

            cx = (x0 + x1) // 2
            cy = (y0 + y1) // 2
            cell_map[label] = (cx, cy)

    return overlay, cell_map


def capture_with_grid(window=None):
    """
    Capture the game window, overlay a labeled grid, and return:
      - PNG bytes of the gridded image (for Gemini)
      - PNG bytes of the raw image (for debug)
      - bounding box dict
      - cell_map: dict mapping "A1" → (center_x, center_y)
    """
    img, bbox = capture(window)
    gridded_img, cell_map = add_grid_overlay(img)

    buf_grid = io.BytesIO()
    gridded_img.save(buf_grid, format="PNG")

    buf_raw = io.BytesIO()
    img.save(buf_raw, format="PNG")

    return buf_grid.getvalue(), buf_raw.getvalue(), bbox, cell_map


def capture_png_bytes(window=None):
    """Capture without grid (backward compat)."""
    img, bbox = capture(window)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue(), bbox


def bring_to_front(window=None):
    """Try to bring the game window to the foreground."""
    if window is None:
        window = find_game_window()
    if window is not None:
        try:
            window.activate()
            time.sleep(0.3)
        except Exception:
            pass
    return window


def force_windowed(window=None, width_pct=0.6):
    """
    Force the game window out of fullscreen and position it on the left
    portion of the screen.
    """
    import ctypes
    import ctypes.wintypes

    if window is None:
        window = find_game_window()
    if window is None:
        print("⚠ Cannot force windowed: game window not found.")
        return None

    user32 = ctypes.windll.user32

    GWL_STYLE = -16
    WS_POPUP = 0x80000000
    WS_OVERLAPPEDWINDOW = 0x00CF0000
    WS_VISIBLE = 0x10000000
    SWP_FRAMECHANGED = 0x0020
    SWP_NOZORDER = 0x0004
    SW_SHOWNORMAL = 1

    hwnd = window._hWnd

    user32.GetWindowLongPtrW.restype = ctypes.c_long
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.SetWindowLongPtrW.restype = ctypes.c_long
    user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]

    style = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
    style = style & ~WS_POPUP
    style = style | WS_OVERLAPPEDWINDOW | WS_VISIBLE
    style = ctypes.c_long(style).value
    user32.SetWindowLongPtrW(hwnd, GWL_STYLE, style)

    screen_w = user32.GetSystemMetrics(0)
    screen_h = user32.GetSystemMetrics(1)

    new_w = int(screen_w * width_pct)
    new_h = screen_h
    new_x = 0
    new_y = 0

    user32.SetWindowPos(
        hwnd, 0,
        new_x, new_y, new_w, new_h,
        SWP_FRAMECHANGED | SWP_NOZORDER,
    )
    user32.ShowWindow(hwnd, SW_SHOWNORMAL)

    time.sleep(0.5)

    window = find_game_window()
    if window:
        print("✓ Game window set to windowed mode: {}x{} at ({}, {})".format(
            window.width, window.height, window.left, window.top
        ))
    return window
