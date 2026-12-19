#!/usr/bin/env python3
"""Draw the site icons from the logo geometry (same shapes as static/favicon.svg, 32x32 viewBox).
Writes static/icon-192.png, icon-512.png, icon-maskable-512.png, apple-touch-icon.png (180), favicon.ico (16/32/48).
Run once after changing the logo: python3 make_icons.py"""
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(HERE, 'static')
BLUE, DARK, WHITE = '#1f4fd6', '#163ba6', '#ffffff'


def logo(size, scale=1.0, bg=None):
    """Render the 32-unit logo centred in a size x size image; scale<1 shrinks it (maskable safe zone)."""
    k = 8  # supersample
    W = size * k
    im = Image.new('RGBA', (W, W), bg or (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    u = W * scale / 32.0
    off = (W - 32 * u) / 2

    def R(x, y, w, h, r, fill):
        d.rounded_rectangle((off + x * u, off + y * u, off + (x + w) * u, off + (y + h) * u), radius=r * u, fill=fill)
    R(3, 6, 26, 23, 5, BLUE)
    R(3, 6, 26, 7, 3, DARK)
    R(9, 2, 3, 7, 1.5, DARK)
    R(20, 2, 3, 7, 1.5, DARK)
    pts = [(11, 20.5), (14.5, 24), (22, 16.5)]
    d.line([(off + x * u, off + y * u) for x, y in pts], fill=WHITE, width=int(3 * u), joint='curve')
    for x, y in (pts[0], pts[2]):   # round caps
        r = 1.5 * u
        d.ellipse((off + x * u - r, off + y * u - r, off + x * u + r, off + y * u + r), fill=WHITE)
    return im.resize((size, size), Image.LANCZOS)


if __name__ == '__main__':
    logo(192, 0.92).save(os.path.join(S, 'icon-192.png'), optimize=True)
    logo(512, 0.92).save(os.path.join(S, 'icon-512.png'), optimize=True)
    logo(512, 0.62, bg=(255, 255, 255, 255)).convert('RGB').save(os.path.join(S, 'icon-maskable-512.png'), optimize=True)
    logo(180, 0.78, bg=(255, 255, 255, 255)).convert('RGB').save(os.path.join(S, 'apple-touch-icon.png'), optimize=True)
    base = logo(256, 0.98)
    base.save(os.path.join(S, 'favicon.ico'), sizes=[(16, 16), (32, 32), (48, 48)])
    print('icons written')
