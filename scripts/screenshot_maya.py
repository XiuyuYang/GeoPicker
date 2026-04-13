# -*- coding: utf-8 -*-
"""
Capture the monitor that contains the Maya window and save as PNG.

Usage:
    python scripts/screenshot_maya.py output.png
    python scripts/screenshot_maya.py C:/tmp/shot.png

Requires: mss  (pip install mss)
"""
import sys
import subprocess


def find_maya_monitor():
    """Return the mss monitor dict for the screen containing Maya."""
    try:
        import mss
    except ImportError:
        sys.exit("mss not installed — run: pip install mss")

    # Try to find Maya window position via Windows API
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, None)
        # Walk all windows to find Maya
        result = [None]

        def enum_cb(hwnd, lParam):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value
                if "Maya" in title and "Autodesk" in title:
                    rect = ctypes.wintypes.RECT()
                    user32.GetWindowRect(hwnd, ctypes.byref(rect))
                    result[0] = (rect.left, rect.top, rect.right, rect.bottom)
            return True

        EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.c_int)
        user32.EnumWindows(EnumWindowsProc(enum_cb), 0)
        maya_rect = result[0]
    except Exception:
        maya_rect = None

    with mss.mss() as sct:
        monitors = sct.monitors[1:]  # skip the "all monitors" entry
        if maya_rect and monitors:
            mx, my = maya_rect[0], maya_rect[1]
            for mon in monitors:
                if (mon["left"] <= mx < mon["left"] + mon["width"] and
                        mon["top"] <= my < mon["top"] + mon["height"]):
                    return mon
        # Fallback: second monitor if available, else first
        return monitors[1] if len(monitors) > 1 else monitors[0]


def main():
    if len(sys.argv) < 2:
        sys.exit("Usage: python screenshot_maya.py <output.png>")
    out_path = sys.argv[1]

    try:
        import mss
        import mss.tools
    except ImportError:
        sys.exit("mss not installed — run: pip install mss")

    mon = find_maya_monitor()
    with mss.mss() as sct:
        shot = sct.grab(mon)
        mss.tools.to_png(shot.rgb, shot.size, output=out_path)
    print("Screenshot saved: " + out_path)


if __name__ == "__main__":
    main()
