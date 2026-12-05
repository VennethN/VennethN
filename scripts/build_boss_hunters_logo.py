#!/usr/bin/env python3
"""Draw the Boss Hunters logo: assets/games/logos/boss-hunters.svg.

The wordmark is set in Grenze, the game's own display face, and converted to
paths so the logo needs no font to show. Behind it: a blood moon, a hunter's
trophy (an antlered beast skull) and two crossed hunting weapons, a boar spear
and a poleaxe. Same 360x190 frame as the other game logos.

    npm install @fontsource/grenze          # the font files (SIL Open Font License)
    python3 scripts/build_boss_hunters_logo.py node_modules/@fontsource/grenze/files
"""

import math
import os
import sys

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "assets", "games", "logos", "boss-hunters.svg")

INK = "#1a0f0c"       # outlines
BONE = "#efe3c8"
BONE_DARK = "#c9b28c"
BLOOD = "#b8301f"
HALO = "#e9dfc6"      # the light rim every logo in the family has


def f(v):
    v = round(v, 2)
    return str(int(v)) if v == int(v) else str(v)


def setline(font, text, size, cx, baseline, tracking=0.0):
    """Text as path data, centred on cx by its ink, sitting on baseline."""
    gs, cmap = font.getGlyphSet(), font.getBestCmap()
    s = size / font["head"].unitsPerEm
    names = [cmap[ord(c)] for c in text]
    # ink extent, to centre on what you see rather than on the advances
    x, lo, hi = 0.0, None, None
    for i, n in enumerate(names):
        bp = BoundsPen(gs)
        gs[n].draw(bp)
        if bp.bounds:
            a, b = x + bp.bounds[0] * s, x + bp.bounds[2] * s
            lo = a if lo is None else min(lo, a)
            hi = b if hi is None else max(hi, b)
        x += font["hmtx"][n][0] * s + (tracking if i < len(names) - 1 else 0)
    x = cx - (lo + hi) / 2
    pen = SVGPathPen(gs, ntos=f)
    for n in names:
        gs[n].draw(TransformPen(pen, (s, 0, 0, -s, x, baseline)))
        x += font["hmtx"][n][0] * s + tracking
    return pen.getCommands(), (cx - (hi - lo) / 2, cx + (hi - lo) / 2)


def stroked(d, width, colour, extra=""):
    return '<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"%s/>' % (d, colour, f(width), extra)


def weapon(base, tip_dir_deg, length, head):
    """A pole weapon: haft from base, pointing tip_dir_deg (0 = straight up, clockwise)."""
    a = math.radians(tip_dir_deg)
    ux, uy = math.sin(a), -math.cos(a)
    top = (base[0] + ux * length, base[1] + uy * length)
    haft = "M%s %sL%s %s" % (f(base[0]), f(base[1]), f(top[0]), f(top[1]))
    band = lambda t: (base[0] + ux * length * t, base[1] + uy * length * t)
    b1, b2 = band(.93), band(.62)
    bands = "".join('<path d="M%s %sl%s %s" stroke="%s" stroke-width="7.5" stroke-linecap="butt"/>' % (
        f(p[0] - ux * 3), f(p[1] - uy * 3), f(ux * 6), f(uy * 6), "#4a4f5a") for p in (b1, b2))
    shaft = stroked(haft, 10, INK) + stroked(haft, 5.5, "#6b4422") + stroked(haft, 1.6, "#9a6a3a", ' transform="translate(%s %s)"' % (f(-uy * 1.2), f(ux * 1.2)))
    return shaft + bands, '<g transform="translate(%s %s) rotate(%s)">%s</g>' % (f(top[0]), f(top[1]), f(tip_dir_deg), head)


SPEAR = (  # a boar spear, drawn pointing up from the haft's end at (0, 0)
    '<path d="M0 -40C7 -29 9 -15 5.5 -4L0 1L-5.5 -4C-9 -15 -7 -29 0 -40Z" fill="#d3d8df" stroke="%s" stroke-width="3" stroke-linejoin="round"/>'
    '<path d="M0 -38C6 -28 7.5 -15 4.5 -5L0 0Z" fill="#9aa3ae"/>'
    '<path d="M0 -36V-2" stroke="#eef1f4" stroke-width="1.2" opacity=".8"/>'
    '<rect x="-12" y="1" width="24" height="5.5" rx="2.5" fill="#6f7682" stroke="%s" stroke-width="2.5"/>'
    '<rect x="-3.5" y="5" width="7" height="9" fill="#5a606b" stroke="%s" stroke-width="2.5"/>'
) % (INK, INK, INK)

POLEAXE = (  # a poleaxe: top spike, crescent blade on one side, a hook on the other
    '<path d="M-3 -2L0 -30L3 -2Z" fill="#d3d8df" stroke="%s" stroke-width="2.6" stroke-linejoin="round"/>'
    '<path d="M-3 -6C-14 -14 -27 -11 -31 3C-27 15 -14 18 -3 10Z" fill="#d3d8df" stroke="%s" stroke-width="3" stroke-linejoin="round"/>'
    '<path d="M-29 3C-26 -7 -16 -10 -8 -5L-8 6C-16 12 -25 12 -29 3Z" fill="#9aa3ae"/>'
    '<path d="M-29.5 3C-26 -8 -15 -11 -6 -6" fill="none" stroke="#eef1f4" stroke-width="1.3" opacity=".8"/>'
    '<path d="M3 -3L15 -9L13 -5L4 6Z" fill="#9aa3ae" stroke="%s" stroke-width="2.4" stroke-linejoin="round"/>'
    '<rect x="-4" y="-4" width="8" height="16" rx="1.5" fill="#5a606b" stroke="%s" stroke-width="2.5"/>'
) % (INK, INK, INK, INK)


def antlers():
    """Both antlers as stroke paths (mirrored), drawn as ink then bone."""
    right = ("M192 43C200 33 210 27 222 24C234 21 244 23 254 18"   # main beam, curling outward
             "M203 32C200 27 200 22 203 17"                            # brow tine
             "M220 25C220 20 223 16 228 14"                            # second tine
             "M240 22C244 19 246 16 247 14"                            # third tine
             "M211 28C216 29 219 33 220 37")                           # a low snag
    left = right
    mirrored = '<g transform="translate(360 0) scale(-1 1)">%s</g>'
    ink = stroked(right, 10.5, INK)
    bone = stroked(right, 5.5, BONE) + stroked(right, 1.6, "#fffaf0", ' transform="translate(-.8 -.8)" opacity=".7"')
    return ink + mirrored % ink, bone + mirrored % bone


SKULL = ("M180 37C188 37 194 39 197 43C205 45 212 49 215 56C217 62 212 68 205 70C199 72 196 75 194 81"
         "C192 91 191 101 189 107C187 112 183 113 180 113C177 113 173 112 171 107C169 101 168 91 166 81"
         "C164 75 161 72 155 70C148 68 143 62 145 56C148 49 155 45 163 43C166 39 172 37 180 37Z")


def build(font_dir):
    black = TTFont(os.path.join(font_dir, "grenze-latin-900-normal.woff2"))
    bold = TTFont(os.path.join(font_dir, "grenze-latin-800-normal.woff2"))

    boss, (bx0, bx1) = setline(black, "BOSS", 96, 180, 146, tracking=1)
    hunters, (hx0, hx1) = setline(bold, "HUNTERS", 27, 180, 173, tracking=3.2)
    px0, px1 = hx0 - 22, hx1 + 22

    defs = """
    <radialGradient id="moon" cx=".42" cy=".38" r=".7"><stop offset="0" stop-color="#e2643f"/><stop offset=".6" stop-color="#b8301f"/><stop offset="1" stop-color="#7d1d13"/></radialGradient>
    <linearGradient id="bone" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#fbf3e2"/><stop offset=".55" stop-color="#ecdcbc"/><stop offset="1" stop-color="#c8ad83"/></linearGradient>
    <linearGradient id="skull" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#f4ead4"/><stop offset="1" stop-color="#cdb48d"/></linearGradient>
    <linearGradient id="gold" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#ffe08f"/><stop offset=".5" stop-color="#f0b54a"/><stop offset="1" stop-color="#c6782a"/></linearGradient>
    <linearGradient id="iron" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#4a3830"/><stop offset="1" stop-color="#231815"/></linearGradient>
    <radialGradient id="ember"><stop offset="0" stop-color="#ffd08a"/><stop offset=".35" stop-color="#ff6a2c"/><stop offset="1" stop-color="#ff3b1f" stop-opacity="0"/></radialGradient>
    <clipPath id="letters"><path d="%s"/></clipPath>
    <filter id="halo" x="-5%%" y="-8%%" width="110%%" height="116%%">
      <feMorphology in="SourceAlpha" operator="dilate" radius="4.2" result="grow"/>
      <feFlood flood-color="%s"/><feComposite in2="grow" operator="in" result="rim"/>
      <feMerge><feMergeNode in="rim"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>""" % (boss, HALO)

    spear_shaft, spear_head = weapon((150, 150), 56, 158, SPEAR)
    axe_shaft, axe_head = weapon((210, 150), -56, 158, POLEAXE)
    antler_ink, antler_bone = antlers()

    moon = ('<circle cx="180" cy="60" r="47" fill="url(#moon)" stroke="%s" stroke-width="4"/>'
            '<circle cx="164" cy="44" r="7" fill="#7d1d13" opacity=".45"/><circle cx="203" cy="72" r="9" fill="#7d1d13" opacity=".4"/>'
            '<circle cx="196" cy="35" r="4" fill="#7d1d13" opacity=".4"/>'
            '<path d="M146 46A38 38 0 0 1 172 22" fill="none" stroke="#ff9a6b" stroke-width="3" stroke-linecap="round" opacity=".55"/>') % INK

    skull = "".join([
        '<path d="%s" fill="url(#skull)" stroke="%s" stroke-width="4" stroke-linejoin="round"/>' % (SKULL, INK),
        # shading down the sides of the muzzle, and the ridge of the brow
        '<path d="M194 81C192 91 191 101 189 107C186 100 186 88 188 78Z" fill="#b89c72" opacity=".55"/>',
        '<path d="M166 81C168 91 169 101 171 107C174 100 174 88 172 78Z" fill="#b89c72" opacity=".55"/>',
        '<path d="M180 41V64" stroke="#fffaf0" stroke-width="2.2" stroke-linecap="round" opacity=".6"/>',
        '<path d="M185 42L182 49L187 53" fill="none" stroke="%s" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" opacity=".5"/>' % INK,
        # eye sockets, slanted, with an ember in each
        '<path d="M193 53C199 48 209 50 211 57C209 64 200 66 195 62C193 59 192 56 193 53Z" fill="%s"/>' % INK,
        '<path d="M167 53C161 48 151 50 149 57C151 64 160 66 165 62C167 59 168 56 167 53Z" fill="%s"/>' % INK,
        '<circle cx="201" cy="57" r="7.5" fill="url(#ember)"/><circle cx="159" cy="57" r="7.5" fill="url(#ember)"/>',
        '<circle cx="201" cy="57" r="1.9" fill="#fff1c9"/><circle cx="159" cy="57" r="1.9" fill="#fff1c9"/>',
        # the long nasal opening
        '<path d="M180 69C184 76 185 88 182.5 99L180 104L177.5 99C175 88 176 76 180 69Z" fill="%s"/>' % INK,
    ])

    def claw(x1, y1, x2, y2, w, bend):
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        L = math.hypot(x2 - x1, y2 - y1)
        nx, ny = -(y2 - y1) / L, (x2 - x1) / L
        c1 = (mx + nx * (bend + w), my + ny * (bend + w))
        c2 = (mx + nx * (bend - w), my + ny * (bend - w))
        d = "M%s %sQ%s %s %s %sQ%s %s %s %sZ" % tuple(f(v) for v in (x1, y1, *c1, x2, y2, *c2, x1, y1))
        edge = "M%s %sQ%s %s %s %s" % tuple(f(v) for v in (x1, y1, *c2, x2, y2))
        return '<path d="%s" fill="#3d0c08"/><path d="%s" fill="none" stroke="#d9472f" stroke-width="1.3"/>' % (d, edge)

    gashes = "".join(claw(x + 17, 84, x - 15, 150, 3.6, 2.5) for x in (170, 187, 204))

    wordmark = "".join([
        '<path d="%s" fill="#6e1a12" stroke="%s" stroke-width="7" stroke-linejoin="round" paint-order="stroke" transform="translate(0 6)"/>' % (boss, INK),
        '<path d="%s" fill="url(#bone)" stroke="%s" stroke-width="7" stroke-linejoin="round" paint-order="stroke"/>' % (boss, INK),
        '<g clip-path="url(#letters)">%s</g>' % gashes,
        '<path d="%s" fill="none" stroke="#fffaf0" stroke-width="1.4" opacity=".55" clip-path="url(#letters)" transform="translate(0 2)"/>' % boss,
    ])

    plate = "".join([
        '<path d="M%s 160L%s 147H%sL%s 160L%s 173H%sZ" fill="url(#iron)" stroke="%s" stroke-width="4" stroke-linejoin="round" transform="translate(0 2)"/>' % (
            f(px0), f(px0 + 13), f(px1 - 13), f(px1), f(px1 - 13), f(px0 + 13), INK),
        '<path d="M%s 162L%s 153H%sL%s 162L%s 171H%sZ" fill="none" stroke="#c9a24a" stroke-width="1.3" opacity=".55"/>' % (
            f(px0 + 6), f(px0 + 15), f(px1 - 15), f(px1 - 6), f(px1 - 15), f(px0 + 15)),
        '<circle cx="%s" cy="162" r="2.6" fill="#c9a24a" stroke="%s" stroke-width="1.4"/><circle cx="%s" cy="162" r="2.6" fill="#c9a24a" stroke="%s" stroke-width="1.4"/>' % (
            f(px0 + 13), INK, f(px1 - 13), INK),
        '<path d="%s" fill="url(#gold)" stroke="%s" stroke-width="3.2" stroke-linejoin="round" paint-order="stroke"/>' % (hunters, INK),
    ])

    art = "".join([moon, spear_shaft, axe_shaft, spear_head, axe_head, antler_ink, antler_bone, skull, wordmark, plate])
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="570" viewBox="0 0 360 190">'
            "<title>Boss Hunters</title><defs>%s</defs>"
            '<g filter="url(#halo)">%s</g></svg>') % (" ".join(defs.split()), art)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    svg = build(sys.argv[1])
    with open(OUT, "w") as fh:
        fh.write(svg)
    print("wrote", os.path.relpath(OUT, ROOT), "%d KB" % (len(svg) // 1024))
