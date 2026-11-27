#!/usr/bin/env python3
"""The web build's icon: Neverball's (js/icon_256.png), its ball scaled to 80% of the icon's width and centered, as
the icons of the other games on the page that lists it are. The ball is found by its solid pixels, apart from the faint
shadow under it, which stays below it.

    web/icon.py SOURCE OUTPUT
"""

import sys

from PIL import Image

source, output = sys.argv[1:3]
icon = Image.open(source).convert("RGBA")
alpha = icon.getchannel("A")
left, top, right, bottom = alpha.point(lambda a: 255 if a > 200 else 0).getbbox()   # the ball, without its shadow
scale = 0.8 * icon.width / (right - left)
scaled = icon.resize((round(icon.width * scale), round(icon.height * scale)), Image.LANCZOS)
center_x, center_y = (left + right) / 2 * scale, (top + bottom) / 2 * scale
out = Image.new("RGBA", icon.size)
out.alpha_composite(scaled, (round(icon.width / 2 - center_x), round(icon.height / 2 - center_y)))
out.save(output, optimize=True)
