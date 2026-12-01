#!/usr/bin/env python3
"""Draws a stand-in preview picture for a theme or a scene pack, when you can't take a screenshot.

  python3 scripts/make-preview.py plugins/my-theme/skins/my-theme.json -o plugins/my-theme/screenshots/preview.png
  python3 scripts/make-preview.py plugins/my-scenes/views/board.frpview -o plugins/my-scenes/screenshots/board.png

A skin becomes a mock race screen in its colours (header, leaderboard with lane colours, clock, live and PB
badges); a screen (.frpview) becomes a wireframe of its widgets on its grid. No text is drawn. A real screenshot
from the app is better: Settings → Skins → Try it (or the screen designer's Preview), then save the picture.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import struct
import sys
import zlib

W, H = 1280, 720


def hex_rgb(h: str, fallback=(40, 44, 52)):
    try:
        h = h.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return fallback


class Canvas:
    def __init__(self, w: int, h: int, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def rect(self, x: int, y: int, w: int, h: int, c, r: int = 0) -> None:
        x0, y0, x1, y1 = max(0, x), max(0, y), min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        r = min(r, w // 2, h // 2)
        col = bytes(c)
        for yy in range(y0, y1):
            inset = 0
            if r:
                dy = max(r - (yy - y), r - (y + h - 1 - yy), 0)
                if dy:
                    inset = r - int(math.sqrt(max(0, r * r - dy * dy)))
            a, b = max(x0, x + inset), min(x1, x + w - inset)
            if b > a:
                o = (yy * self.w + a) * 3
                self.px[o:o + (b - a) * 3] = col * (b - a)

    def frame(self, x: int, y: int, w: int, h: int, c, t: int = 2) -> None:
        self.rect(x, y, w, t, c)
        self.rect(x, y + h - t, w, t, c)
        self.rect(x, y, t, h, c)
        self.rect(x + w - t, y, t, h, c)

    def png(self) -> bytes:
        raw = b"".join(b"\x00" + bytes(self.px[y * self.w * 3:(y + 1) * self.w * 3]) for y in range(self.h))

        def chunk(t: bytes, d: bytes) -> bytes:
            return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def skin_preview(skin: dict) -> bytes:
    look = skin.get("look") or {}
    mode = look.get("mode", "dark")
    colors = (look.get("colors") or {})
    pal = colors.get("light" if mode == "light" else "dark") or colors.get("dark") or colors.get("light") or {}
    g = lambda k, d: hex_rgb(pal.get(k, d))  # noqa: E731
    bg, surface, raised, border = g("bg", "#0e1116"), g("surface", "#161b22"), g("raised", "#1c222b"), g("border", "#2a313c")
    text, muted, brand, accent = g("text", "#e8edf2"), g("muted", "#a9b4bf"), g("brand", "#ff2e88"), g("accent", "#ffb020")
    live, pb, success = g("live", "#ff2e88"), g("pb", "#b07cff"), g("success", "#3df5a7")
    lanes = [hex_rgb(x) for x in (pal.get("lanes") or ["#E0302B", "#D06A00", "#A08200", "#1E9447", "#0B8BB8", "#1667E8"])]
    rad = int(look.get("radius", 10))
    c = Canvas(W, H, bg)
    c.rect(0, 0, W, 84, surface)
    c.rect(0, 0, 14, 84, brand)
    c.rect(40, 26, 260, 32, text, 6)
    c.rect(320, 34, 160, 16, muted, 6)
    c.rect(W - 200, 24, 160, 36, live, 18)
    # leaderboard
    c.rect(40, 120, 720, 560, surface, rad)
    c.frame(40, 120, 720, 560, border, 1)
    c.rect(72, 148, 220, 26, muted, 6)
    for i in range(6):
        y = 200 + i * 76
        c.rect(64, y, 672, 62, raised, rad)
        c.rect(64, y, 10, 62, lanes[i % len(lanes)])
        c.rect(96, y + 18, 40, 26, muted, 6)
        c.rect(160, y + 18, 260 - i * 18, 26, text, 6)
        c.rect(590, y + 16, 120, 30, pb if i == 1 else text, 6)
    # clock and badges
    c.rect(800, 120, 440, 260, raised, rad)
    c.rect(840, 170, 360, 110, accent, rad)
    c.rect(840, 310, 170, 40, success, 20)
    c.rect(1030, 310, 170, 40, pb, 20)
    c.rect(800, 410, 440, 270, surface, rad)
    for i in range(4):
        c.rect(830, 440 + i * 56, 380, 36, raised, rad)
        c.rect(830, 440 + i * 56, 8, 36, lanes[(i + 2) % len(lanes)])
    c.rect(1010, 620, 200, 44, brand, rad)
    return c.png()


CATEGORY_COLOURS = {"Live race": (255, 46, 136), "Results": (255, 176, 32), "Schedule": (56, 225, 255),
                    "Video": (61, 245, 167), "Branding": (199, 125, 255), "Basics": (170, 180, 200), "Broadcast": (255, 120, 60)}
WIDGET_CATEGORY = {"race-clock": "Live race", "header": "Live race", "pilot-cameras": "Video", "pilot-camera": "Video",
                   "leaderboard": "Live race", "lap-table": "Live race", "lap-ticker": "Live race", "standings": "Results",
                   "qualifying-board": "Results", "results": "Results", "bracket": "Results", "up-next": "Schedule",
                   "schedule": "Schedule", "flight-paths": "Live race", "scene": "Broadcast", "sponsors": "Branding",
                   "logo": "Branding", "text": "Basics", "image": "Basics", "qr-code": "Basics", "countdown": "Schedule",
                   "time-of-day": "Basics", "shape": "Basics", "fastest-lap": "Live race", "lap-callout": "Live race",
                   "position-change": "Live race", "pilot-card": "Live race", "video": "Basics", "social": "Branding"}


def view_preview(pkg: dict) -> bytes:
    v = pkg.get("view") or {}
    accent = hex_rgb((v.get("theme") or {}).get("accent") or "#ffb020")
    bgv = v.get("background") or "theme"
    bg = hex_rgb(bgv) if bgv.startswith("#") else (14, 17, 22)
    c = Canvas(W, H, bg)
    if bgv == "transparent":
        for y in range(0, H, 40):
            for x in range(0, W, 40):
                if (x // 40 + y // 40) % 2:
                    c.rect(x, y, 40, 40, (34, 38, 46))
    try:
        vw, vh = (int(x) for x in str(v.get("size", "1920x1080")).split("x"))
    except ValueError:
        vw, vh = 1920, 1080
    sx, sy = W / vw, H / vh
    g = v.get("grid") or {"columns": 12, "rows": 12, "gap": 16, "padding": 24}
    cols, rows = int(g.get("columns") or 12), int(g.get("rows") or 12)
    gap, pad = int(g.get("gap", 16)), int(g.get("padding", 24))
    cw = (vw - 2 * pad - (cols - 1) * gap) / cols
    ch = (vh - 2 * pad - (rows - 1) * gap) / rows
    for w in v.get("widgets") or []:
        if w.get("hidden"):
            continue
        rct = w.get("rect")
        if rct:
            unit = rct.get("unit", "px")
            fx, fy = (vw / 100, vh / 100) if unit == "%" else (1, 1)
            x, y, ww, hh = rct["x"] * fx, rct["y"] * fy, rct["w"] * fx, rct["h"] * fy
        else:
            col, row = int(w.get("col") or 1), int(w.get("row") or 1)
            cs, rs = int(w.get("colSpan") or 1), int(w.get("rowSpan") or 1)
            x, y = pad + (col - 1) * (cw + gap), pad + (row - 1) * (ch + gap)
            ww, hh = cs * cw + (cs - 1) * gap, rs * ch + (rs - 1) * gap
        colour = CATEGORY_COLOURS.get(WIDGET_CATEGORY.get(w.get("type"), "Basics"), accent)
        X, Y, WW, HH = int(x * sx), int(y * sy), int(ww * sx), int(hh * sy)
        c.rect(X, Y, WW, HH, tuple(int(a * 0.25 + b * 0.75) for a, b in zip(colour, bg)), 8)
        c.frame(X, Y, WW, HH, colour, 2)
        c.rect(X + 10, Y + 10, max(10, min(WW - 20, 140)), 12, colour, 4)
        lines = max(0, min(8, (HH - 40) // 22))
        for i in range(lines):
            c.rect(X + 10, Y + 34 + i * 22, max(10, int((WW - 20) * (0.9 - 0.07 * (i % 4)))), 10, (200, 205, 215), 4)
    return c.png()


def open_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("source", help="a skin (.json or .frpskin) or a screen (.frpview)")
    ap.add_argument("-o", "--out", help="where to write the png (default: next to the source, as .png)")
    args = ap.parse_args(argv)
    src = args.source
    if src.endswith(".frpskin"):
        import zipfile
        with zipfile.ZipFile(src) as z:
            name = next(n for n in z.namelist() if n == "skin.json" or n.endswith("/skin.json"))
            data = skin_preview(json.loads(z.read(name)))
        out = args.out or os.path.splitext(src)[0] + ".png"
    elif src.endswith(".json"):
        data = skin_preview(json.loads(open_text(src)))
        out = args.out or os.path.splitext(src)[0] + ".png"
    elif src.endswith(".frpview"):
        data = view_preview(json.loads(open_text(src)))
        out = args.out or os.path.splitext(src)[0] + ".png"
    else:
        print("give a skin (.json or .frpskin) or a screen (.frpview)", file=sys.stderr)
        return 2
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    print(f"wrote {out} ({len(data) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
