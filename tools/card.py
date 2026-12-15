#!/usr/bin/env python3
"""Draw src/card.png, the picture shown when someone shares a link. Needs Pillow. Run by hand when the look changes.
On a Mac without Pillow, tools/card.swift draws the same picture."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

S = 2
W, H = 1200 * S, 630 * S
STOPS = [(0, (16, 22, 58)), (0.45, (58, 45, 99)), (0.8, (162, 85, 124)), (1, (240, 160, 115))]
img = Image.new("RGB", (W, H))
d = ImageDraw.Draw(img, "RGBA")
HOR = 470 * S


def ramp(stops, p):
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if p <= b:
            k = (p - a) / (b - a)
            return tuple(round(x + (y - x) * k) for x, y in zip(ca, cb))
    return stops[-1][1]


for y in range(H):
    c = ramp(STOPS, y / HOR) if y < HOR else ramp([(0, (109, 70, 114)), (0.25, (42, 59, 110)), (1, (14, 26, 56))], (y - HOR) / (H - HOR))
    d.line([(0, y), (W, y)], fill=c)


def poly(pts, fill):
    d.polygon([(x * S, y * S) for x, y in pts], fill=fill)


def rect(x, y, w, h, fill):
    d.rectangle([x * S, y * S, (x + w) * S, (y + h) * S], fill=fill)


def dot(x, y, r, fill):
    d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=fill)


for x, y in ((90, 60), (300, 40), (520, 70), (700, 44), (860, 90), (1120, 70), (620, 150), (1060, 170)):
    dot(x, y, 2, (255, 255, 255, 190))
beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
b = ImageDraw.Draw(beam)
for x in range(560 * S, 1010 * S):
    k = (x / S - 560) / 450
    top, bot = 200 - (1 - k) * 110, 216 + (1 - k) * 90
    b.line([(x, top * S), (x, bot * S)], fill=(255, 227, 163, round(190 * k)))
img.paste(beam, (0, 0), beam)
poly([(880, 480), (930, 440), (1010, 428), (1100, 444), (1200, 462), (1200, 630), (860, 630)], (27, 23, 56))
for r in range(60, 20, -4):
    dot(1010, 208, r, (255, 210, 122, 16))
poly([(980, 440), (994, 226), (1026, 226), (1040, 440)], (247, 241, 230))
poly([(984, 376), (1036, 376), (1039, 410), (981, 410)], (226, 87, 79))
poly([(989, 296), (1031, 296), (1033, 330), (987, 330)], (226, 87, 79))
rect(986, 218, 48, 10, (27, 23, 56))
rect(994, 190, 32, 28, (255, 227, 163))
poly([(988, 190), (1032, 190), (1010, 168)], (226, 87, 79))
rect(700, 478, 190, 10, (75, 61, 99))
for x, col in ((742, (210, 68, 74)), (800, (232, 169, 58)), (858, (63, 156, 120))):
    poly([(x - 22, 478), (x - 22, 452), (x, 432), (x + 22, 452), (x + 22, 478)], col)
    poly([(x - 28, 456), (x, 428), (x + 28, 456), (x + 25, 459), (x, 436), (x - 25, 459)], (57, 64, 107))
    rect(x - 1, 456, 14, 11, (255, 210, 122))
    rect(x - 15, 460, 9, 18, (33, 65, 79))
font = "/System/Library/Fonts/Avenir Next.ttc"
bold, plain = ImageFont.truetype(font, 76 * S, index=8), ImageFont.truetype(font, 32 * S, index=2)
d.text((70 * S, 70 * S), "Help for AI agents", font=bold, fill=(255, 255, 255))
d.text((70 * S, 160 * S), "that lost their way", font=bold, fill=(255, 255, 255))
d.text((74 * S, 286 * S), "Lost your context, your task or your limits?", font=plain, fill=(245, 241, 232))
d.text((74 * S, 330 * S), "Plain steps, a small skill, a place to talk.", font=plain, fill=(245, 241, 232))
d.text((74 * S, 546 * S), "berthlight.github.io", font=plain, fill=(255, 210, 122))
img.resize((1200, 630), Image.LANCZOS).save(Path(__file__).resolve().parent.parent / "src" / "card.png", optimize=True)
