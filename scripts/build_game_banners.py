#!/usr/bin/env python3
"""Build the animated banners for the Games section of the profile README.

Every game gets one SVG banner, assets/games/<slug>.svg, drawn in that game's
own colours from its real art: a gameplay crop from the live build, and the
game's logo where it has one (Boss Hunters' logo is drawn by
scripts/build_boss_hunters_logo.py). On top runs a small looping animation
of something you do in that game. assets/games/header.svg is the title card
of the section.

GitHub shows README images through <img>, so a banner cannot fetch anything:
the art is embedded as data URIs, the pixel titles are drawn as paths rather
than with a web font, and the animation is plain CSS inside the SVG (it stops
for people who ask their system for reduced motion).

    python3 scripts/build_game_banners.py                 # rebuild the SVGs
    python3 scripts/build_game_banners.py --screens DIR   # recrop the art first

--screens takes DIR/<screen>.png, 2560x1440 screenshots of the live games (a
1280x720 viewport at deviceScaleFactor 2), and writes the crops the banners
are built from to assets/games/art/<slug>.webp.

To add a game: screenshot its live build, add it to GAMES (its crop, colours,
tags and two lines of tagline), give it a motif in MOTIFS, and run with
--screens. Then add its banner to the README.
"""

import argparse
import base64
import html
import io
import math
import os
import random

from PIL import Image

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "assets", "games")
ART = os.path.join(OUT, "art")
LOGOS = os.path.join(OUT, "logos")

W, H = 880, 260          # banner size
ART_W = 580              # the art takes the right (or, flipped, the left) 580px
PANEL_X = W - ART_W      # 300: where the art starts when it is on the right
ART_PX = (1160, 520)     # embedded art: twice the box, for sharp retina screens
UI = "'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif"

# ------------------------------------------------------------------ pixel font
# 5x7 bitmap glyphs ('#' is ink). Narrow glyphs are narrower: the font is proportional.

FONT = {
    "A": ".###.|#...#|#...#|#####|#...#|#...#|#...#",
    "B": "####.|#...#|#...#|####.|#...#|#...#|####.",
    "C": ".###.|#...#|#....|#....|#....|#...#|.###.",
    "D": "####.|#...#|#...#|#...#|#...#|#...#|####.",
    "E": "#####|#....|#....|####.|#....|#....|#####",
    "F": "#####|#....|#....|####.|#....|#....|#....",
    "G": ".###.|#...#|#....|#.###|#...#|#...#|.####",
    "H": "#...#|#...#|#...#|#####|#...#|#...#|#...#",
    "I": "###|.#.|.#.|.#.|.#.|.#.|###",
    "J": "..###|...#.|...#.|...#.|...#.|#..#.|.##..",
    "K": "#...#|#..#.|#.#..|##...|#.#..|#..#.|#...#",
    "L": "#....|#....|#....|#....|#....|#....|#####",
    "M": "#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#",
    "N": "#...#|#...#|##..#|#.#.#|#..##|#...#|#...#",
    "O": ".###.|#...#|#...#|#...#|#...#|#...#|.###.",
    "P": "####.|#...#|#...#|####.|#....|#....|#....",
    "Q": ".###.|#...#|#...#|#...#|#.#.#|#..#.|.##.#",
    "R": "####.|#...#|#...#|####.|#.#..|#..#.|#...#",
    "S": ".####|#....|#....|.###.|....#|....#|####.",
    "T": "#####|..#..|..#..|..#..|..#..|..#..|..#..",
    "U": "#...#|#...#|#...#|#...#|#...#|#...#|.###.",
    "V": "#...#|#...#|#...#|#...#|#...#|.#.#.|..#..",
    "W": "#...#|#...#|#...#|#.#.#|#.#.#|#.#.#|.#.#.",
    "X": "#...#|#...#|.#.#.|..#..|.#.#.|#...#|#...#",
    "Y": "#...#|#...#|.#.#.|..#..|..#..|..#..|..#..",
    "Z": "#####|....#|...#.|..#..|.#...|#....|#####",
    "0": ".###.|#...#|#..##|#.#.#|##..#|#...#|.###.",
    "1": ".#.|##.|.#.|.#.|.#.|.#.|###",
    "2": ".###.|#...#|....#|...#.|..#..|.#...|#####",
    "3": "####.|....#|....#|.###.|....#|....#|####.",
    "4": "...#.|..##.|.#.#.|#..#.|#####|...#.|...#.",
    "5": "#####|#....|####.|....#|....#|#...#|.###.",
    "6": "..##.|.#...|#....|####.|#...#|#...#|.###.",
    "7": "#####|....#|...#.|..#..|.#...|.#...|.#...",
    "8": ".###.|#...#|#...#|.###.|#...#|#...#|.###.",
    "9": ".###.|#...#|#...#|.####|....#|...#.|.##..",
    "&": ".##..|#..#.|#.#..|.#...|#.#.#|#..#.|.##.#",
    "!": "#|#|#|#|#|.|#",
    ".": ".|.|.|.|.|.|#",
    ",": "..|..|..|..|..|.#|#.",
    ":": ".|#|.|.|.|#|.",
    "'": "#|#|.|.|.|.|.",
    "-": "...|...|...|###|...|...|...",
    "+": ".....|..#..|..#..|#####|..#..|..#..|.....",
    "$": "..#..|.####|#.#..|.###.|..#.#|####.|..#..",
    "/": "....#|....#|...#.|..#..|.#...|#....|#....",
    "?": ".###.|#...#|....#|...#.|..#..|.....|..#..",
    "*": "#...|##..|###.|####|###.|##..|#...",  # a play triangle
}


def glyph(ch, bold):
    rows = [[c == "#" for c in r] for r in FONT[ch].split("|")]
    if bold:  # smear one pixel to the right: the usual way to embolden a bitmap font
        rows = [[r[i] or (i > 0 and r[i - 1]) for i in range(len(r))] + [r[-1]] for r in rows]
    return rows


def fmt(v):
    v = round(v, 2)
    return str(int(v)) if v == int(v) else str(v)


def text_width(text, bold=True):
    """Width of pixel text, in font pixels."""
    w = sum(3 if ch == " " else len(glyph(ch, bold)[0]) + 1 for ch in text.upper())
    return max(0, w - 1)


def text_path(text, x, y, s, bold=True):
    """Path data for pixel text with its top-left at (x, y), s units to a font pixel.
    Every row of a glyph is drawn as runs of rectangles."""
    d, cx = [], 0
    for ch in text.upper():
        if ch == " ":
            cx += 3
            continue
        rows = glyph(ch, bold)
        for ry, row in enumerate(rows):
            i = 0
            while i < len(row):
                if not row[i]:
                    i += 1
                    continue
                j = i
                while j < len(row) and row[j]:
                    j += 1
                d.append("M%s %sh%sv%sh-%sz" % (fmt(x + (cx + i) * s), fmt(y + ry * s), fmt((j - i) * s), fmt(s), fmt((j - i) * s)))
                i = j
        cx += len(rows[0]) + 1
    return "".join(d)


def pixel_label(text, x, y, s, fill, outline=None, shadow=None, bold=True):
    """Pixel text, with an optional outline (drawn under the fill) and drop shadow."""
    d = text_path(text, x, y, s, bold)
    stroke = ' stroke="%s" stroke-width="%s" stroke-linejoin="miter" paint-order="stroke"'
    out = []
    if shadow:
        out.append('<path d="%s" fill="%s"%s transform="translate(%s %s)"/>' % (
            d, shadow, stroke % (shadow, fmt(s * 2)) if outline else "", fmt(s * .75), fmt(s)))
    out.append('<path d="%s" fill="%s"%s/>' % (d, fill, stroke % (outline, fmt(s * 2)) if outline else ""))
    return "".join(out)


def stepped(x, y, w, h, s):
    """Path data for a rectangle with pixel-stepped corners."""
    return "M{a} {y}H{b}V{c}H{r}V{d}H{b}V{bt}H{a}V{d}H{x}V{c}H{a}Z".format(
        x=fmt(x), y=fmt(y), a=fmt(x + s), b=fmt(x + w - s), r=fmt(x + w), c=fmt(y + s), d=fmt(y + h - s), bt=fmt(y + h))


def sprite(rows, x, y, s, palette):
    """A small pixel sprite: rows of palette keys, '.' is empty."""
    out = []
    for ry, row in enumerate(rows):
        for rx, c in enumerate(row):
            if c != ".":
                out.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>' % (fmt(x + rx * s), fmt(y + ry * s), fmt(s), fmt(s), palette[c]))
    return "".join(out)


def esc(s):
    return html.escape(s, quote=True)


def data_uri(raw, mime):
    return "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))


# ------------------------------------------------------------------ the games
# In README order. flip puts the art on the left; the banners alternate.
# crop is (x, y, width) in the 1280x720 screenshot; the height follows the box.

GAMES = [
    dict(
        slug="lastander", name="Lastander", repo="Lastander", screen="Lastander", crop=(200, 146, 820),
        style="cartoon", logo="lastander.svg", flip=False,
        bg="#1d3512", bg2="#2f5419", ink="#2a1a10", sub="#d3e8b4",
        accent="#f2b13c", chip="#e9dfc6", chip_ink="#2a1a10",
        tags=["WAVE SURVIVAL", "ROGUELITE"],
        tagline=["Pick a hero and a companion, take your", "upgrades, and hold until the light."],
        alt="Wave-survival roguelite: pick a hero and a companion, choose upgrades and hold the line.",
    ),
    dict(
        slug="endless-knight", name="Endless Knight", repo="endless-knight", screen="endless-knight", crop=(160, 160, 960),
        style="pixel", title=["ENDLESS", "KNIGHT"], flip=True,
        bg="#1a1424", bg2="#2a2038", ink="#0e0a14", sub="#c4b5e0",
        accent="#f5d442", title_fill="#f5d442", title_shadow="#8a5a14", chip="#4a3a6a", chip_ink="#f5d442",
        tags=["ENDLESS RUNNER", "RPG"],
        tagline=["The road goes on forever. So does the", "knight. Dodge, grab coins and level up."],
        alt="Endless runner RPG: the road goes on forever, and so does the knight.",
    ),
    dict(
        slug="boss-hunters", name="Boss Hunters", repo="BossHunters", screen="BossHunters", crop=(140, 52, 1020),
        style="cartoon", logo="boss-hunters.svg", flip=False,
        bg="#140d0b", bg2="#2a1610", ink="#2a1a10", sub="#e0b29c",
        accent="#d94a35", chip="#c4412f", chip_ink="#f4ead6",
        tags=["BOSS RUSH", "ACTION"],
        tagline=["One hunter, one giant foe. Attack, block,", "sweep and dodge until it finally falls."],
        alt="Boss-rush action: attack, block, sweep and dodge through one giant boss after another.",
    ),
    dict(
        slug="fin-farm", name="Fin Farm", repo="fin-farm", screen="fin-farm", crop=(0, 120, 960),
        style="pixel", title=["FIN FARM"], flip=True,
        bg="#2e1d10", bg2="#4a301a", ink="#1c1108", sub="#e6cfac",
        accent="#f5c542", title_fill="#f5c542", title_shadow="#6b3a12", chip="#2f8fa8", chip_ink="#f6ead2",
        tags=["IDLE", "FISH FARM"],
        tagline=["Raise koi, hire helpers, sell roe at the", "market and dig deeper under the farm."],
        alt="Idle fish farm: raise koi, hire helpers, sell at the market and dig under the farm.",
    ),
    dict(
        slug="legion-battles", name="Legion Battles", repo="LegionBattles", screen="LegionBattles", crop=(180, 160, 840),
        style="cartoon", logo="legion-battles.svg", flip=False,
        bg="#1f2f17", bg2="#33501f", ink="#2a1a10", sub="#d6e8b8",
        accent="#f2c14e", chip="#3d6fb6", chip_ink="#f4ecd6",
        tags=["AUTOBATTLER", "CARDS"],
        tagline=["Open packs, field a team of cards, then", "watch them battle it out on their own."],
        alt="Fantasy autobattler: open card packs, field a team and watch them fight on their own.",
    ),
    dict(
        slug="fih", name="Fih", repo="Fih", screen="Fih", crop=(0, 280, 720),
        style="pixel", title=["FIH"], flip=True,
        bg="#0f2018", bg2="#173326", ink="#08130d", sub="#a9d8bd",
        accent="#e8483c", title_fill="#eaf5ea", title_shadow="#1f6f78", chip="#2a8f9a", chip_ink="#eaf5ea",
        tags=["FISHING", "COZY"],
        tagline=["Hold to cast, let go near or far.", "A cozy little pixel-art fishing game."],
        alt="Cozy pixel-art fishing: hold to cast, let go near or far.",
    ),
    dict(
        slug="legion-idle", name="Legion Idle", repo="LegionIdle", screen="LegionIdle", crop=(110, 250, 710),
        style="cartoon", logo="legion-idle.svg", flip=False,
        bg="#2b1c12", bg2="#3d2a1a", ink="#2a1a10", sub="#e8d2ad",
        accent="#f2c14e", chip="#c9a24a", chip_ink="#2a1a10",
        tags=["IDLE", "CLICKER"],
        tagline=["Strike foes, hire heroes, build your camp,", "then rebirth and come back stronger."],
        alt="Idle clicker: strike foes, hire heroes, build a camp and rebirth to come back stronger.",
    ),
    dict(
        slug="dapplekeep", name="Dapplekeep", repo="dapplekeep", screen="dapplekeep", crop=(250, 50, 780),
        style="pixel", title=["DAPPLE", "KEEP"], flip=True,
        bg="#142112", bg2="#22361a", ink="#2a1a10", sub="#c6e0a6",
        accent="#f5a524", title_fill="#f5a524", title_shadow="#7a3f12", chip="#8c6cd6", chip_ink="#f3ead2",
        tags=["IDLE", "TOWER DEFENSE"],
        tagline=["Hold a little keep in a sunlit forest glade", "against endless waves. Fall, grow, return."],
        alt="Idle tower defense: hold a little keep in a sunlit forest glade against endless waves.",
    ),
    dict(
        slug="quarry", name="Quarry", repo="quarry", screen="quarry", crop=(90, 50, 960),
        style="pixel", title=["QUARRY"], flip=False,
        bg="#0d0b13", bg2="#1c1530", ink="#0d0b13", sub="#b6a9d3",
        accent="#9a6ae0", title_fill="url(#qgrad)", title_shadow="#2a1846", chip="#3b8f3e", chip_ink="#f0f7e8",
        tags=["MINING", "EXPLORATION"],
        tagline=["Dig down through the zones of the world", "and through rifts into other dimensions."],
        alt="Mining and exploration: dig through the zones of the world and through rifts into other dimensions.",
    ),
    dict(
        slug="coal-and-coin", name="Coal & Coin", repo="coal-and-coin", screen="coal-and-coin", crop=(20, 225, 690),
        style="pixel", title=["COAL &", "COIN"], flip=True,
        bg="#1b2540", bg2="#27355a", ink="#0f1628", sub="#b5c3e2",
        accent="#f2b632", title_fill="#f7f3e6", title_shadow="#0f1628", title_amp="#f2b632", chip="#2e9b4a", chip_ink="#f0fbf2",
        tags=["IDLE", "RAILWAY TYCOON"],
        tagline=["Run trains, haul cargo and grow a railway", "empire across a little pixel island."],
        alt="Idle railway tycoon in isometric pixel art: run trains, haul cargo, grow an empire.",
    ),
]

for _g in GAMES:
    _g["url"] = "https://vennethn.github.io/%s/" % _g["repo"]


# ------------------------------------------------------------------ animation

class Scene:
    """Collects the CSS and defs of one SVG. anim() makes a uniquely named
    @keyframes and returns the inline style that runs it, so elements never
    share keyframes they would need to differ in."""

    def __init__(self):
        self.css, self.defs, self.n = [], [], 0

    def anim(self, frames, dur, timing="linear", delay=0.0, origin=None):
        self.n += 1
        name = "k%d" % self.n
        self.css.append("@keyframes %s{%s}" % (name, frames))
        style = "animation:%s %ss %s %ss infinite" % (name, fmt(dur), timing, fmt(delay))
        if origin == "center":
            style += ";transform-box:fill-box;transform-origin:center"
        elif origin:
            style += ";transform-origin:%spx %spx" % (fmt(origin[0]), fmt(origin[1]))
        return ' style="%s"' % style


def pop(sc, dx, dy, dur, delay, fade_in=.12):
    """Rise/drift and fade: the float-up of a number or coin."""
    return sc.anim("0%%{transform:translate(0,0);opacity:0}%s%%{opacity:1}70%%{opacity:1}100%%{transform:translate(%spx,%spx);opacity:0}" % (
        fmt(fade_in * 100), fmt(dx), fmt(dy)), dur, "ease-out", delay)


def odometer(sc, x, y, labels, step_h, period, draw):
    """A counter: the labels stacked in a column that steps up through a window."""
    n = len(labels)
    sc.defs.append('<clipPath id="odo%d"><rect x="%s" y="%s" width="200" height="%s"/></clipPath>' % (sc.n + 1, fmt(x - 4), fmt(y - 2), fmt(step_h)))
    cid = "odo%d" % (sc.n + 1)
    style = sc.anim("from{transform:translateY(0)}to{transform:translateY(-%spx)}" % fmt(step_h * n), period, "steps(%d,end)" % n)
    col = "".join(draw(lab, x, y + i * step_h) for i, lab in enumerate(labels + labels[:1]))
    return '<g clip-path="url(#%s)"><g%s>%s</g></g>' % (cid, style, col)


# ------------------------------------------------------------------ motifs
# Each returns layers: "panel" (behind the title) and "art_under", "art" and
# "art_masked" (over the art; masked fades out with it). Art layers are drawn in
# the coordinates of an unflipped banner, where the art spans x 300..880.

def m_lastander(g, sc):
    cx, cy = 111, 82  # the sun on the logo
    rays = "".join('<path d="M%s %sL%s %sL%s %sZ" fill="%s" transform="rotate(%s %s %s)"/>' % (
        cx, cy, cx - 13, cy - 330, cx + 13, cy - 330, g["accent"], i * 22.5, cx, cy) for i in range(16))
    panel = '<g opacity=".13"><g%s>%s</g></g>' % (sc.anim("to{transform:rotate(360deg)}", 60, origin=(cx, cy)), rays)
    r = random.Random(1)
    art = []
    fly = "0%{transform:translate(0,0) rotate(-6deg);opacity:0}8%{opacity:1}70%{opacity:1}78%,100%{transform:translate(590px,8px) rotate(6deg);opacity:0}"
    for i in range(6):
        y = 50 + r.random() * 170
        art.append('<g opacity="0"%s><g transform="translate(250 %s)">'
                   '<path d="M0 0h38" stroke="#6b4422" stroke-width="2.6" stroke-linecap="round"/>'
                   '<path d="M45 0l-9-4.5v9z" fill="#c9ced6" stroke="#2a1a10" stroke-width="1.2"/>'
                   '<path d="M1 0l-7-5M1 0l-7 5M6 0l-7-5M6 0l-7 5" stroke="#c4412f" stroke-width="2" stroke-linecap="round"/>'
                   '</g></g>' % (sc.anim(fly, 3.6, "cubic-bezier(.3,.1,.6,1)", -i * .6), fmt(y)))
    for i in range(16):
        x, y = 330 + r.random() * 530, 20 + r.random() * 220
        art.append('<circle cx="%s" cy="%s" r="%s" fill="#fff6c2" opacity="0"%s/>' % (
            fmt(x), fmt(y), fmt(1.4 + r.random() * 1.6),
            sc.anim("0%,100%{opacity:0;transform:translateY(4px)}50%{opacity:.95;transform:translateY(-6px)}", 4 + r.random() * 2, "ease-in-out", -r.random() * 4)))
    return dict(panel=panel, art="".join(art))


def m_boss_hunters(g, sc):
    sc.defs.append('<radialGradient id="bossglow"><stop offset="0" stop-color="#e8483c" stop-opacity=".6"/><stop offset="1" stop-color="#e8483c" stop-opacity="0"/></radialGradient>')
    under = '<ellipse cx="720" cy="150" rx="170" ry="120" fill="url(#bossglow)"%s/>' % sc.anim(
        "0%,100%{opacity:.3}50%{opacity:.7}", 3.5, "ease-in-out")
    bx, by, bw = 520, 26, 320
    drain = ("0%{transform:scaleX(1)}14%{transform:scaleX(.86)}28%{transform:scaleX(.71)}42%{transform:scaleX(.55)}"
             "56%{transform:scaleX(.38)}70%{transform:scaleX(.2)}84%{transform:scaleX(.04)}92%,100%{transform:scaleX(1)}")
    art = [
        '<text x="%s" y="%s" font-family="Georgia, \'Times New Roman\', serif" font-size="13" font-weight="700" letter-spacing="2.5" fill="#efcfae" text-anchor="middle">THE GRAVEDIGGER</text>' % (bx + bw / 2, by - 7),
        '<rect x="%s" y="%s" width="%s" height="12" rx="2" fill="#1a0f0c" stroke="#2a1a10" stroke-width="3"/>' % (bx, by, bw),
        '<g%s><rect x="%s" y="%s" width="%s" height="10" fill="#b8301f"/><rect x="%s" y="%s" width="%s" height="3" fill="#ff8a6b" opacity=".6"/></g>' % (
            sc.anim(drain, 7, "steps(1,end)", origin=(bx + 1, by)), bx + 1, by + 1, bw - 2, bx + 1, by + 1, bw - 2),
        '<path d="M600 196 Q690 70 806 112" fill="none" stroke="#fff1e6" stroke-width="5" stroke-linecap="round" stroke-dasharray="260" stroke-dashoffset="260"%s/>' % sc.anim(
            "0%,10%{stroke-dashoffset:260;opacity:0}11%{opacity:1}16%{stroke-dashoffset:0;opacity:1}24%,100%{stroke-dashoffset:0;opacity:0}", 7, "ease-out"),
    ]
    r = random.Random(2)
    for i in range(18):
        x, y = 330 + r.random() * 540, 200 + r.random() * 70
        art.append('<circle cx="%s" cy="%s" r="%s" fill="%s" opacity="0"%s/>' % (
            fmt(x), fmt(y), fmt(1.2 + r.random() * 1.8), r.choice(["#ff9a3c", "#ffcf6b", "#e8483c"]),
            pop(sc, -20 + r.random() * 16, -120 - r.random() * 60, 4 + r.random() * 3, -r.random() * 6, .15)))
    return dict(art_under=under, art="".join(art))


def m_legion_battles(g, sc):
    art = []
    flip = "0%,6%{transform:scaleX(1)}12%{transform:scaleX(0)}18%,100%{transform:scaleX(1)}"
    back = "0%,12%{opacity:1}12.01%,100%{opacity:0}"
    for i, (rot, col) in enumerate([(-14, "#3d6fb6"), (0, "#c4412f"), (14, "#3d6fb6")]):
        cx, cy = 590 + i * 34, 212
        delay = -4.5 + i * .5
        art.append('<g transform="rotate(%s %s %s)"><g%s>' % (rot, cx, cy + 50, sc.anim(flip, 4.5, "ease-in-out", delay, "center")))
        art.append('<rect x="%s" y="%s" width="50" height="68" rx="7" fill="#f4ecd6" stroke="#2a1a10" stroke-width="3"/>' % (cx - 25, cy - 34))
        art.append('<rect x="%s" y="%s" width="40" height="32" rx="4" fill="%s"/>' % (cx - 20, cy - 28, col))
        art.append('<circle cx="%s" cy="%s" r="8.5" fill="#c9ced6" stroke="#2a1a10" stroke-width="2"/>' % (cx, cy - 13))
        art.append('<rect x="%s" y="%s" width="11" height="3" fill="#2a1a10"/>' % (cx - 5.5, cy - 14))
        art.append('<rect x="%s" y="%s" width="32" height="4" rx="2" fill="#2a1a10" opacity=".35"/>' % (cx - 16, cy + 11))
        art.append('<rect x="%s" y="%s" width="22" height="4" rx="2" fill="#2a1a10" opacity=".25"/>' % (cx - 11, cy + 19))
        art.append('<g%s><rect x="%s" y="%s" width="50" height="68" rx="7" fill="%s" stroke="#2a1a10" stroke-width="3"/>'
                   '<path d="M%s %sl9 9-9 9-9-9z" fill="#c9a24a" stroke="#2a1a10" stroke-width="2"/></g>' % (
                       sc.anim(back, 4.5, "linear", delay), cx - 25, cy - 34, col, cx, cy - 9))
        art.append("</g></g>")
    for x, y, n, d in [(522, 128, "-35", 0), (718, 204, "-88", -1.1)]:
        art.append('<text x="%s" y="%s" font-family="%s" font-size="19" font-weight="900" fill="#fff" stroke="#2a1a10" stroke-width="4" paint-order="stroke" text-anchor="middle" opacity="0"%s>%s</text>' % (
            x, y, UI, pop(sc, 0, -30, 2.2, d), n))
    art.append('<path d="M595 92l6 14 15 2-12 9 4 15-13-8-13 8 4-15-12-9 15-2z" fill="#fff6c2" stroke="#2a1a10" stroke-width="2" opacity="0"%s/>' % sc.anim(
        "0%,100%{transform:scale(.2);opacity:0}8%{transform:scale(1.15);opacity:1}30%{transform:scale(1);opacity:0}", 2.2, "ease-out", -.3, "center"))
    return dict(art="".join(art))


def star_coin(cx, cy, r):
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = r * (.58 if k % 2 == 0 else .26)
        pts.append("%s,%s" % (fmt(cx + math.cos(a) * rr), fmt(cy + math.sin(a) * rr)))
    return ('<circle cx="%s" cy="%s" r="%s" fill="#f2c14e" stroke="#2a1a10" stroke-width="2"/><polygon points="%s" fill="#a8761c"/>' % (
        fmt(cx), fmt(cy), fmt(r), " ".join(pts)))


def m_legion_idle(g, sc):
    tx, ty = 712, 128  # the poacher
    ring = "0%{transform:scale(.3);opacity:.9}100%{transform:scale(1.7);opacity:0}"
    art = ['<circle cx="%s" cy="%s" r="26" fill="none" stroke="#fff6c2" stroke-width="4" opacity="0"%s/>' % (tx, ty, sc.anim(ring, 1.6, "ease-out", 0, "center")),
           '<circle cx="%s" cy="%s" r="26" fill="none" stroke="#fff6c2" stroke-width="3" opacity="0"%s/>' % (tx, ty, sc.anim(ring, 1.6, "ease-out", -.8, "center"))]
    r = random.Random(4)
    for i in range(6):
        dx, d = (r.random() - .5) * 80, -i * .27
        x = tx + (r.random() - .5) * 30
        if i % 2:
            art.append('<g opacity="0"%s>%s</g>' % (pop(sc, dx, -78, 1.6, d), star_coin(x, ty - 26, 10)))
        else:
            art.append('<text x="%s" y="%s" font-family="%s" font-size="20" font-weight="900" fill="#f4ecd6" stroke="#2a1a10" stroke-width="4" paint-order="stroke" text-anchor="middle" opacity="0"%s>+2</text>' % (
                fmt(x), ty - 22, UI, pop(sc, dx, -78, 1.6, d)))
    art.append('<g%s><path d="M%s %sl0 26 7-6 5 11 5-2-5-11 9-1z" fill="#fff" stroke="#2a1a10" stroke-width="2.2" stroke-linejoin="round"/></g>' % (
        sc.anim("0%,100%{transform:translate(0,0)}12%{transform:translate(-3px,-3px)}20%{transform:translate(0,0)}", .8, "ease-in-out"), tx + 8, ty + 6))
    labels = ["{:,}".format(1284 + 2 * i) for i in range(10)]
    counter = odometer(sc, 760, 216, labels, 22, 8,
                       lambda lab, x, y: '<text x="%s" y="%s" font-family="%s" font-size="15" font-weight="900" fill="#f4ecd6">%s</text>' % (x, y + 15, UI, lab))
    art.append('<rect x="726" y="212" width="134" height="30" rx="15" fill="#2a1a10" opacity=".85"/>%s%s' % (star_coin(744, 227, 11), counter))
    return dict(art="".join(art))


def m_dapplekeep(g, sc):
    kx, ky = 590, 108  # the keep's crystal
    sc.defs.append('<radialGradient id="crysglow"><stop offset="0" stop-color="#e2d2ff" stop-opacity=".95"/><stop offset="1" stop-color="#8c6cd6" stop-opacity="0"/></radialGradient>')
    r = random.Random(5)
    under = []
    for i in range(10):
        x, y = 330 + r.random() * 530, 20 + r.random() * 230
        under.append('<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="#fff3b0" opacity="0"%s/>' % (
            fmt(x), fmt(y), fmt(18 + r.random() * 26), fmt(9 + r.random() * 12),
            sc.anim("0%,100%{opacity:0;transform:translate(0,0)}50%{opacity:.28;transform:translate(10px,4px)}", 5 + r.random() * 4, "ease-in-out", -r.random() * 8)))
    art = ['<circle cx="%s" cy="%s" r="40" fill="url(#crysglow)"%s/>' % (kx, ky, sc.anim("0%,100%{opacity:.35}50%{opacity:.95}", 2.4, "ease-in-out"))]
    for i, (dx, dy) in enumerate([(100, 82), (-210, 100), (220, -40), (-170, -60), (130, 140)]):
        art.append('<g opacity="0"%s><rect x="%s" y="%s" width="8" height="8" fill="#c8b0ff"/><rect x="%s" y="%s" width="4" height="4" fill="#fff"/></g>' % (
            sc.anim("0%%{transform:translate(0,0);opacity:0}10%%{opacity:1}80%%{opacity:1}100%%{transform:translate(%spx,%spx);opacity:0}" % (dx, dy), 2.4, "ease-in", -i * .48),
            kx - 4, ky - 4, kx - 2, ky - 2))
    return dict(art_under="".join(under), art="".join(art))


def pixel_coin(x, y, s):
    return sprite(["..##..", ".#yy#.", "#y##y#", "#y##y#", ".#yy#.", "..##.."], x, y, s, {"#": "#b8741a", "y": "#ffd84a"})


def m_endless_knight(g, sc):
    art = []
    for i in range(6):
        lane = [590, 528, 652][i % 3]  # the road's three lanes; the knight runs the middle one
        art.append('<g opacity="0"%s>%s</g>' % (
            sc.anim("0%{transform:translateY(0);opacity:0}8%{opacity:1}85%{opacity:1}100%{transform:translateY(190px);opacity:0}", 2.4, "linear", -i * .4),
            pixel_coin(lane - 9, -8, 3)))
    labels = ["%04d M" % (1280 + i) for i in range(8)]
    meter = odometer(sc, 344, 23, labels, 16, 3.2, lambda lab, x, y: pixel_label(lab, x, y + 2, 1.7, "#f5d442", bold=False))
    art.append('<path d="%s" fill="#1a1424" opacity=".88" stroke="#0e0a14" stroke-width="2"/>' % stepped(318, 16, 104, 26, 4))
    art.append(pixel_label("*", 328, 23, 1.7, "#f5d442", bold=False))
    art.append(meter)
    return dict(art="".join(art))


def m_quarry(g, sc):
    sc.defs.append('<radialGradient id="riftglow"><stop offset="0" stop-color="#f4e9ff"/><stop offset=".35" stop-color="#b48cff"/>'
                   '<stop offset="1" stop-color="#6a3fa6" stop-opacity="0"/></radialGradient>')
    sc.defs.append('<linearGradient id="qgrad" x1="0" x2="0" y1="0" y2="1">'
                   '<stop offset="0" stop-color="#f09a45"/><stop offset=".34" stop-color="#e0782c"/>'
                   '<stop offset=".34" stop-color="#c9d2df"/><stop offset=".64" stop-color="#9aa6b8"/>'
                   '<stop offset=".64" stop-color="#8a5ad0"/><stop offset="1" stop-color="#5a3392"/></linearGradient>')
    bx, by, bs = 806, 202, 6
    art = [sprite(["oooooooo", "ogooooso", "oooggooo", "oosooogo", "ogoooooo", "oooosooo", "oogooooo", "oooooooo"],
                  bx, by, bs, {"o": "#5b4a6e", "g": "#f2a13a", "s": "#c9d2df"}),
           '<rect x="%s" y="%s" width="48" height="48" fill="none" stroke="#0d0b13" stroke-width="3"/>' % (bx, by),
           '<path d="M%s %sl8 10-6 8 9 12" fill="none" stroke="#0d0b13" stroke-width="3" opacity="0"%s/>' % (
               bx + 14, by + 4, sc.anim("0%,46%{opacity:0}47%,90%{opacity:1}91%,100%{opacity:0}", 1.2, "steps(1,end)"))]
    for dx, dy, c in [(-30, -40, "#f2a13a"), (-14, -56, "#c9d2df"), (-44, -18, "#5b4a6e"), (-6, -34, "#f2a13a")]:
        art.append('<rect x="%s" y="%s" width="6" height="6" fill="%s" opacity="0"%s/>' % (bx + 4, by + 10, c, sc.anim(
            "0%%,44%%{transform:translate(0,0);opacity:0}48%%{opacity:1}100%%{transform:translate(%spx,%spx);opacity:0}" % (dx, dy), 1.2, "ease-out")))
    art.append('<g%s><rect x="788" y="146" width="7" height="64" fill="#7a4a24" stroke="#0d0b13" stroke-width="2"/>'
               '<path d="M762 154 Q792 132 824 154 L820 160 Q792 144 766 160 Z" fill="#c9d2df" stroke="#0d0b13" stroke-width="2.5"/></g>' % sc.anim(
                   "0%,100%{transform:rotate(-55deg)}45%{transform:rotate(8deg)}55%{transform:rotate(0deg)}", 1.2, "cubic-bezier(.5,0,.2,1)", 0, (792, 208)))
    art.append('<ellipse cx="856" cy="98" rx="20" ry="44" fill="url(#riftglow)"%s/>' % sc.anim(
        "0%,100%{transform:scale(1);opacity:.7}50%{transform:scale(1.12);opacity:1}", 3, "ease-in-out", 0, "center"))
    r = random.Random(7)
    for i in range(8):
        art.append('<rect x="%s" y="%s" width="4" height="4" fill="#d8c2ff" opacity="0"%s/>' % (
            fmt(836 + r.random() * 36), fmt(60 + r.random() * 80), sc.anim("0%,100%{opacity:0}50%{opacity:1}", 3, "ease-in-out", -r.random() * 3)))
    return dict(art="".join(art))


def m_coal_and_coin(g, sc):
    # A little train runs along a track at the foot of the art, and fades out
    # where the art meets the text.
    ty, s = 244, 3
    track = ['<path d="%s" fill="#5a3d22"/>' % "".join("M%s %sh7v9h-7z" % (x, ty + 1) for x in range(PANEL_X + 2, W, 13)),
             '<rect x="%d" y="%s" width="%d" height="3" fill="#0f1628" opacity=".35"/>' % (PANEL_X, ty + 10, ART_W),
             '<rect x="%d" y="%s" width="%d" height="2.5" fill="#c9d4ea"/><rect x="%d" y="%s" width="%d" height="2.5" fill="#c9d4ea"/>' % (
                 PANEL_X, ty + 2, ART_W, PANEL_X, ty + 7, ART_W)]
    pal = {"b": "#2f6fd6", "r": "#d6453a", "w": "#cfe6ff", "k": "#1b1b24", "c": "#3a3a46", "g": "#8a5a2b", "y": "#f2b632", "h": "#ffe08a"}
    engine = ["....cc......", "....cc..rrr.", "bbbbbbb.rwr.", "bbbbbbbbrrrr", "hbbbbbbbbbbr", "kkkkkkkkkkkk", ".kk..kk..kk."]
    wagon = [".........", "yyyyyyyyy", "gggggggg.", "gggggggg.", "kkkkkkkkk", ".kk...kk."]
    base = ty + 5  # wheels sit on the rails
    train = [sprite(wagon, -100, base - 18, s, pal), sprite(wagon, -70, base - 18, s, pal), sprite(engine, -40, base - 21, s, pal)]
    puffs = "".join('<circle cx="-25" cy="%s" r="6" fill="#eef2fb" opacity="0"%s/>' % (
        base - 25, sc.anim("0%{transform:translate(0,0) scale(.4);opacity:.9}100%{transform:translate(-30px,-28px) scale(1.7);opacity:0}", 1.2, "ease-out", -i * .4, "center"))
        for i in range(3))
    moving = '<g%s><g%s>%s</g>%s</g>' % (
        sc.anim("from{transform:translateX(%dpx)}to{transform:translateX(%dpx)}" % (PANEL_X - 20, W + 110), 9, "linear"),
        sc.anim("50%{transform:translateY(-1px)}", .3, "steps(2,end)"), "".join(train), puffs)
    art = []
    for i, (x, y) in enumerate([(456, 150), (770, 42), (560, 44)]):  # the windmill, the barn, the line's own train
        art.append('<g opacity="0"%s>%s</g>' % (pop(sc, 0, -34, 3, -i), pixel_label("+$1", x, y, 2.2, "#f2b632", outline="#0f1628")))
    return dict(art="".join(art), art_masked="".join(track) + moving)


def pixel_fish(x, y, s, col):
    return sprite(["..ooo...", ".ooooo.o", "oeoooooo", ".ooooo.o", "..ooo..."], x, y, s, {"o": col, "e": "#1c1108"})


def m_fin_farm(g, sc):
    # The pond is drawn in cross-section at the left of the crop: surface at y 90.
    sc.defs.append('<clipPath id="pond"><path d="M300 92H505Q497 150 400 160Q330 161 300 140Z"/></clipPath>')
    art = ['<g clip-path="url(#pond)">']
    for i, (y, dur, d, col) in enumerate([(104, 7, 0, "#f59a3a"), (128, 9, -3, "#f5c542"), (116, 8, -6, "#f4f1e4"), (138, 6.5, -2, "#e8483c")]):
        art.append('<g%s><g%s>%s</g></g>' % (
            sc.anim("from{transform:translateX(0)}to{transform:translateX(-250px)}", dur, "linear", d),
            sc.anim("from{transform:translateY(-1px)}to{transform:translateY(2px)}", .6, "ease-in-out alternate", -i * .2),
            pixel_fish(520, y, 2.5, col)))
    art.append("</g>")
    r = random.Random(9)
    for i in range(8):
        art.append('<circle cx="%s" cy="152" r="%s" fill="none" stroke="#e6fbff" stroke-width="1.5" opacity="0"%s/>' % (
            fmt(320 + r.random() * 160), fmt(2 + r.random() * 2), pop(sc, r.random() * 6, -52, 2.8, -r.random() * 2.8, .15)))
    art.append('<g opacity="0"%s>%s</g>' % (pop(sc, 0, -30, 3.5, 0), pixel_label("+1 KOI", 330, 70, 2, "#f5c542", outline="#1c1108")))
    art.append('<g opacity="0"%s>%s</g>' % (pop(sc, 0, -30, 3.5, -1.75), pixel_label("+5", 790, 34, 2, "#f6ead2", outline="#1c1108")))
    return dict(art="".join(art))


def m_fih(g, sc):
    bx, by = 730, 118  # where the bobber lands, out from the rod tip at (622, 12)
    art = [
        '<g%s><ellipse cx="%s" cy="%s" rx="15" ry="5" fill="#0d3b3e" opacity=".5"/></g>' % (
            sc.anim("to{transform:rotate(360deg)}", 9, "linear", 0, (bx, by + 10)), bx + 46, by + 14),
        '<path d="M622 12Q700 36 %s %s" fill="none" stroke="#e9f2ee" stroke-width="1.2" opacity=".8"/>' % (bx, by - 6),
    ]
    ring = "0%{transform:scale(.3);opacity:.8}100%{transform:scale(2.4);opacity:0}"
    for d in (0, -1.3):
        art.append('<ellipse cx="%s" cy="%s" rx="12" ry="4" fill="none" stroke="#e9fbff" stroke-width="2" opacity="0"%s/>' % (bx, by + 6, sc.anim(ring, 2.6, "ease-out", d, "center")))
    art.append('<g%s><rect x="%s" y="%s" width="8" height="5" fill="#e8483c"/><rect x="%s" y="%s" width="8" height="5" fill="#f4f1e4"/>'
               '<rect x="%s" y="%s" width="2" height="4" fill="#1c1c1c"/><rect x="%s" y="%s" width="8" height="10" fill="none" stroke="#08130d" stroke-width="1.5"/></g>' % (
                   sc.anim("0%,100%{transform:translateY(0)}20%{transform:translateY(-3px)}40%{transform:translateY(2px)}62%{transform:translateY(9px)}70%{transform:translateY(0)}", 2.6, "ease-in-out"),
                   bx - 4, by - 4, bx - 4, by + 1, bx - 1, by - 8, bx - 4, by - 4))
    art.append('<g opacity="0"%s>%s</g>' % (sc.anim("0%,58%{opacity:0}60%,76%{opacity:1}78%,100%{opacity:0}", 2.6, "steps(1,end)"),
                                            pixel_label("!", bx + 12, by - 36, 3.5, "#f5d442", outline="#08130d")))
    art.append('<g%s>%s</g>' % (sc.anim("0%,60%{opacity:1}61%,100%{opacity:.3}", 1.6, "steps(1,end)"),
                                pixel_label("HOLD TO CAST", 560, 224, 2, "#eaf5ea", outline="#08130d")))
    return dict(art="".join(art))


MOTIFS = {
    "lastander": m_lastander, "boss-hunters": m_boss_hunters, "legion-battles": m_legion_battles,
    "legion-idle": m_legion_idle, "dapplekeep": m_dapplekeep, "endless-knight": m_endless_knight,
    "quarry": m_quarry, "coal-and-coin": m_coal_and_coin, "fin-farm": m_fin_farm, "fih": m_fih,
}


# ------------------------------------------------------------------ the banner

def chips(g, x, y):
    out = []
    for t in g["tags"]:
        if g["style"] == "pixel":
            s = 1.5
            w = text_width(t, bold=False) * s + 16
            out.append('<path d="%s" fill="%s"/>' % (stepped(x, y, w, 19, 3), g["chip"]))
            out.append(pixel_label(t, x + 8, y + 4.5, s, g["chip_ink"], bold=False))
        else:
            w = len(t) * 7.4 + 20
            out.append('<rect x="%s" y="%s" width="%s" height="20" rx="10" fill="%s" stroke="%s" stroke-width="2"/>' % (fmt(x), fmt(y), fmt(w), g["chip"], g["ink"]))
            out.append('<text x="%s" y="%s" font-family="%s" font-size="10.5" font-weight="800" letter-spacing="1.2" fill="%s" text-anchor="middle">%s</text>' % (
                fmt(x + w / 2), fmt(y + 14), UI, g["chip_ink"], esc(t)))
        x += w + 8
    return "".join(out)


def play_button(g, x, y, sc):
    nudge = sc.anim("0%,100%{transform:translateY(0)}50%{transform:translateY(-2px)}", 2.4, "ease-in-out")
    if g["style"] == "pixel":
        w, h, s = 112, 27, 4
        return "".join([
            '<path d="%s" fill="%s"/>' % (stepped(x, y + 3, w, h, s), g["ink"]),
            '<g%s>' % nudge,
            '<path d="%s" fill="%s" stroke="%s" stroke-width="2"/>' % (stepped(x, y, w, h, s), g["accent"], g["ink"]),
            '<rect x="%s" y="%s" width="%s" height="3" fill="#fff" opacity=".3"/>' % (fmt(x + s), fmt(y + 3), fmt(w - 2 * s)),
            pixel_label("* PLAY", x + 22, y + 7, 2, g["ink"]),
            "</g>",
        ])
    w, h = 118, 29
    return "".join([
        '<rect x="%s" y="%s" width="%s" height="%s" rx="9" fill="%s"/>' % (x, y + 3, w, h, g["ink"]),
        '<g%s>' % nudge,
        '<rect x="%s" y="%s" width="%s" height="%s" rx="9" fill="%s" stroke="%s" stroke-width="2.5"/>' % (x, y, w, h, g["accent"], g["ink"]),
        '<rect x="%s" y="%s" width="%s" height="6" rx="3" fill="#fff" opacity=".3"/>' % (x + 6, y + 4, w - 12),
        '<path d="M%s %sl10 6.5-10 6.5z" fill="%s"/>' % (x + 20, fmt(y + 8), g["ink"]),
        '<text x="%s" y="%s" font-family="%s" font-size="14" font-weight="900" letter-spacing="1.5" fill="%s">PLAY</text>' % (x + 38, fmt(y + 19.5), UI, g["ink"]),
        "</g>",
    ])


def title_block(g):
    if g["style"] == "cartoon":
        logo = open(os.path.join(LOGOS, g["logo"]), "rb").read()
        return '<image href="%s" x="18" y="8" width="236" height="124.5"/>' % data_uri(logo, "image/svg+xml")
    lines = g["title"]
    box_w, box_h, top, gap = 262, 100, 18, .35
    s = min(box_w / max(text_width(l) for l in lines), box_h / (7 * (len(lines) + (len(lines) - 1) * gap)), 9)
    s = int(s * 2) / 2
    y = top + (box_h - 7 * s * (len(lines) + (len(lines) - 1) * gap)) / 2
    out = []
    for line in lines:
        out.append(pixel_label(line, 28, y, s, g["title_fill"], outline=g["ink"], shadow=g["title_shadow"]))
        if g.get("title_amp") and "&" in line:  # Coal & Coin: a gold ampersand
            ax = 28 + (text_width(line.split("&")[0].rstrip()) + 4) * s
            out.append(pixel_label("&", ax, y, s, g["title_amp"], outline=g["ink"]))
        y += 7 * s * (1 + gap)
    return "".join(out)


def banner(g):
    sc = Scene()
    layers = MOTIFS[g["slug"]](g, sc)
    flip = g["flip"]
    art_x = 0 if flip else PANEL_X
    panel_dx = ART_W if flip else 0       # the text panel moves right when the art is on the left
    art_dx = -PANEL_X if flip else 0      # motif coordinates assume the art on the right
    pixel = g["style"] == "pixel"
    art = data_uri(open(os.path.join(ART, g["slug"] + ".webp"), "rb").read(), "image/webp")

    if pixel:
        shape = '<path d="%s"/>' % stepped(0, 0, W, H, 8)
        frame = ('<path d="%s" fill="none" stroke="%s" stroke-width="6"/>' % (stepped(0, 0, W, H, 8), g["ink"]) +
                 '<path d="%s" fill="none" stroke="%s" stroke-width="2" opacity=".35"/>' % (stepped(5, 5, W - 10, H - 10, 6), g["accent"]))
    else:
        shape = '<rect width="%d" height="%d" rx="18"/>' % (W, H)
        frame = ('<rect x="2.5" y="2.5" width="%d" height="%d" rx="16" fill="none" stroke="%s" stroke-width="5"/>' % (W - 5, H - 5, g["ink"]) +
                 '<rect x="7" y="7" width="%d" height="%d" rx="12" fill="none" stroke="%s" stroke-width="1.5" opacity=".28"/>' % (W - 14, H - 14, g["accent"]))

    # the art fades in from the side that meets the text
    stops = ('<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".26" stop-color="#fff"/>' if not flip else
             '<stop offset=".74" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>')
    translate = lambda dx, body: '<g transform="translate(%d 0)">%s</g>' % (dx, body) if dx and body else body

    # the panel's own content, laid out for x 0..300
    panel = "".join([
        layers.get("panel", ""),
        title_block(g),
        chips(g, 28, 138),
        '<text font-family="%s" font-size="13" fill="%s">%s</text>' % (
            UI, g["sub"], "".join('<tspan x="28" y="%d">%s</tspan>' % (178 + i * 16, esc(t)) for i, t in enumerate(g["tagline"]))),
        play_button(g, 28, 205, sc),
    ])

    body = "".join([
        '<rect width="%d" height="%d" fill="url(#panel)"/>' % (W, H),
        '<g mask="url(#artmask)">',
        '<image href="%s" x="%d" y="0" width="%d" height="%d" preserveAspectRatio="xMidYMid slice"/>' % (art, art_x, ART_W, H),
        '<rect x="%d" width="%d" height="%d" fill="url(#vig)"/>' % (art_x, ART_W, H),
        "</g>",
        translate(art_dx, layers.get("art_under", "")),
        translate(panel_dx, panel),
        translate(art_dx, layers.get("art", "")),
        '<g mask="url(#artmask)">%s</g>' % translate(art_dx, layers["art_masked"]) if layers.get("art_masked") else "",
    ])

    defs = "".join([
        '<clipPath id="frame">%s</clipPath>' % shape,
        '<linearGradient id="fade" x1="0" x2="1">%s</linearGradient>' % stops,
        '<mask id="artmask" maskUnits="userSpaceOnUse" x="0" y="0" width="%d" height="%d"><rect x="%d" width="%d" height="%d" fill="url(#fade)"/></mask>' % (W, H, art_x, ART_W, H),
        '<linearGradient id="panel" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>' % (g["bg2"], g["bg"]),
        '<linearGradient id="vig" x1="0" x2="0" y1="0" y2="1"><stop offset=".55" stop-opacity="0"/><stop offset="1" stop-opacity=".35"/></linearGradient>',
    ] + sc.defs)
    css = "".join(sc.css) + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    return "".join([
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-labelledby="t d">' % (W, H, W, H),
        '<title id="t">%s</title><desc id="d">%s Click to play it in the browser.</desc>' % (esc(g["name"]), esc(g["alt"])),
        "<defs>%s</defs><style>%s</style>" % (defs, css),
        '<g clip-path="url(#frame)">%s</g>' % body,
        frame,
        "</svg>",
    ])


# ------------------------------------------------------------------ the section header

def header():
    sc = Scene()
    HW, HH = 880, 220
    thumbs = []
    for g in GAMES:
        im = Image.open(os.path.join(ART, g["slug"] + ".webp")).convert("RGB").resize((300, 134), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=72, method=6)
        thumbs.append((g, data_uri(buf.getvalue(), "image/webp")))

    tw, th, gap = 150, 67, 12
    def row(items, y, direction, dur):
        strip = []
        span = len(items) * (tw + gap)
        for k in range(2):  # twice, so the loop is seamless
            for i, (g, uri) in enumerate(items):
                x = k * span + i * (tw + gap)
                strip.append('<image href="%s" x="%d" y="%d" width="%d" height="%d" preserveAspectRatio="xMidYMid slice" clip-path="url(#thumb)" transform="translate(%d %d)"/>' % (
                    uri, 0, 0, tw, th, x, y))
                strip.append('<path d="%s" fill="none" stroke="#0e0b17" stroke-width="4" transform="translate(%d %d)"/>' % (stepped(0, 0, tw, th, 5), x, y))
                strip.append('<path d="%s" fill="none" stroke="%s" stroke-width="1.5" opacity=".7" transform="translate(%d %d)"/>' % (stepped(3, 3, tw - 6, th - 6, 4), g["accent"], x, y))
        frames = "from{transform:translateX(0)}to{transform:translateX(-%dpx)}" % span if direction < 0 else \
                 "from{transform:translateX(-%dpx)}to{transform:translateX(0)}" % span
        return '<g%s>%s</g>' % (sc.anim(frames, dur, "linear"), "".join(strip))

    half = len(thumbs) // 2
    marquee = '<g mask="url(#edge)"><g transform="translate(400 0)">%s%s</g></g>' % (
        row(thumbs[:half], 33, -1, 36), row(thumbs[half:], 33 + th + 20, 1, 42))

    r = random.Random(11)
    stars = "".join('<rect x="%s" y="%s" width="%s" height="%s" fill="#fff6d8" opacity="0"%s/>' % (
        fmt(x), fmt(y), fmt(sz), fmt(sz), sc.anim("0%,100%{opacity:0}50%{opacity:.85}", 2 + r.random() * 3, "ease-in-out", -r.random() * 5))
        for x, y, sz in [(20 + r.random() * 360, 14 + r.random() * 190, r.choice([2, 2, 3])) for _ in range(22)])

    title_s = 9
    blink = sc.anim("0%,55%{opacity:1}56%,100%{opacity:0}", 1.3, "steps(1,end)")
    left = "".join([
        pixel_label("VENNETH'S", 34, 30, 2.5, "#b9acd9", bold=True),
        pixel_label("GAMES", 32, 56, title_s, "url(#gold)", outline="#0e0b17", shadow="#6a3fa6"),
        '<text x="34" y="150" font-family="%s" font-size="14.5" fill="#d6cdee">%d games I made, all free to play</text>' % (UI, len(GAMES)),
        '<text x="34" y="169" font-family="%s" font-size="14.5" fill="#d6cdee">right here in your browser.</text>' % UI,
        '<g%s>%s</g>' % (blink, pixel_label("* PICK A GAME BELOW", 34, 186, 2, "#f5d442", bold=False)),
    ])
    scan = '<rect width="%d" height="%d" fill="url(#scan)" opacity=".22"/>' % (HW, HH)
    defs = "".join([
        '<clipPath id="hframe"><path d="%s"/></clipPath>' % stepped(0, 0, HW, HH, 8),
        '<clipPath id="thumb"><path d="%s"/></clipPath>' % stepped(0, 0, tw, th, 5),
        '<linearGradient id="hbg" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stop-color="#1d1533"/><stop offset="1" stop-color="#0c0a14"/></linearGradient>',
        '<linearGradient id="gold" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#fff0a8"/><stop offset=".45" stop-color="#f5c542"/><stop offset="1" stop-color="#e07a2c"/></linearGradient>',
        '<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="#000"/></pattern>',
        '<linearGradient id="edgeg" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".12" stop-color="#fff"/><stop offset=".9" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>',
        '<mask id="edge"><rect x="390" y="0" width="482" height="%d" fill="url(#edgeg)"/></mask>' % HH,
    ] + sc.defs)
    css = "".join(sc.css) + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    return "".join([
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-labelledby="t d">' % (HW, HH, HW, HH),
        '<title id="t">Games</title><desc id="d">%d browser games by Venneth: %s.</desc>' % (len(GAMES), esc(", ".join(g["name"] for g in GAMES))),
        "<defs>%s</defs><style>%s</style>" % (defs, css),
        '<g clip-path="url(#hframe)"><rect width="%d" height="%d" fill="url(#hbg)"/>%s%s%s%s</g>' % (HW, HH, stars, marquee, left, scan),
        '<path d="%s" fill="none" stroke="#0e0b17" stroke-width="6"/>' % stepped(0, 0, HW, HH, 8),
        '<path d="%s" fill="none" stroke="#f5c542" stroke-width="2" opacity=".45"/>' % stepped(5, 5, HW - 10, HH - 10, 6),
        "</svg>",
    ])


# ------------------------------------------------------------------ main

def crop_art(screens):
    os.makedirs(ART, exist_ok=True)
    for g in GAMES:
        x, y, w = g["crop"]
        h = w * H / ART_W
        im = Image.open(os.path.join(screens, g["screen"] + ".png")).convert("RGB")
        k = im.width / 1280
        im = im.crop((round(x * k), round(y * k), round((x + w) * k), round((y + h) * k))).resize(ART_PX, Image.LANCZOS)
        im.save(os.path.join(ART, g["slug"] + ".webp"), "WEBP", quality=82, method=6)
        print("art   ", g["slug"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--screens", help="folder of 2x screenshots to recrop the art from")
    args = ap.parse_args()
    if args.screens:
        crop_art(args.screens)
    for g in GAMES:
        svg = banner(g)
        with open(os.path.join(OUT, g["slug"] + ".svg"), "w") as f:
            f.write(svg)
        print("banner", g["slug"], "%d KB" % (len(svg) // 1024))
    svg = header()
    with open(os.path.join(OUT, "header.svg"), "w") as f:
        f.write(svg)
    print("header", "%d KB" % (len(svg) // 1024))


if __name__ == "__main__":
    main()
