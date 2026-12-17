#!/usr/bin/env python3
"""Generate the Pink Cat theme's art into Media/Textures/Themes/PinkCat.
Standard library only; the drawing helpers are make_textures.py's (the dress:
tools/raid_art.py's renderer).

    python3 -I tools/pinkcat_art.py              every file
    python3 -I tools/pinkcat_art.py bag gear     only these
    python3 -I tools/pinkcat_art.py --preview out.png
                                                 a sheet of every cat glyph
                                                 beside SuuUI's, at 64, 24
                                                 and 16 px, on the theme's
                                                 surface in its colours
    python3 -I tools/pinkcat_art.py --palette    the theme's bar colours
                                                 (class, reaction, power)
                                                 as the theme sets them

Glyphs/<name>.tga (64x64, white, tinted in game): cat versions of SuuUI's
most seen line glyphs, drawn as SuuUI's own are (a 24-unit box, stroke 1.9,
round caps and joins: make_textures.stroke_alpha), so they sit where SuuUI's
did. Each keeps what it stands for (a bag, a magnifier, a gear) and gains
cat ears, a cat's face, whiskers, a slit pupil, a yarn ball or a sprig of
catnip.

StarBar.tga (256x32, white): the health bars' fill, repeated along the bar
at its height (seamless left to right) and tinted by its colour: the
windows' night sky in the bar (asked 2026-12-15, design "Starlit" with the
soft glaze), the fill at 79% under a glaze (a little lighter at the top,
a little darker at the foot), a few four-point sparkles at full colour in
a soft glow and tiny stars (79%, asked 2026-12-15 with the brighter
colours: 70% made them dull). StarPlate.tga (256x20): the nameplates' health (about
140x10), three bigger sparkles that stay sparkles at 10 px. StarPower.tga
(256x16): the power bars (mana, rage, energy: the player's bar and the
frames' power lines), a row of twinkles, big and small. StarLine.tga
(256x16): the other thin bars (XP and reputation, the meters, the swing
timer, the class bars and drains; asked 2026-12-15, "a quieter star
line"): small sparkles spaced wide and a few tiny stars, calm under the
meters' names and numbers.

CastBar.tga (256x16) and PlateBar.tga (256x20, the nameplates' cast bars,
about 140x10): satin, no pattern (asked 2026-12-15, no more stars and no
paws in them): the star bars' soft glaze alone, the spell name clearest. Every
paw is a cat's (asked 2026-12-14): a pad domed on top with three lobes
along its bottom, four oval toes in an arc tilted outward (PAW_PAD_PATH,
PAW_TOES).

SurfacePattern.tga (128x128, white, alpha up to PATTERN_ALPHA): paws and
hearts tiled over every window's ground, in gilt, far apart (asked
2026-11-13: fainter, repeating less often). TrackPattern.tga (32x32):
a tiny paw a tile behind the bars. CornerPaw.tga (32x32): the corners'
paw print (and the pins the windows' lights hang from).

PawTapped.tga (32x32, white): a tagged mob's stripes as tiny paw prints,
tiled at their own size over the fill (in unit-fill-tapped-stripe).

Heart.tga (64x64, white): the checkbox's tick as a little heart (tinted
on-signal in game), the jewels and the small marks (toggles, sliders).

BeanBar.tga (256x16, white): the aura drains (the bar along an aura
icon's foot), a row of toe beans at 70%, repeated along the bar at its
height like the star bars.

Hearts.tga (16x16, white): small hearts, tiled: the absorb shield and a
swing's delay, where SuuUI draws its hatch.

The dress (asked 2026-12-13, in place of 2026-11-14's ribbons, bows and
pearls: a cozy night lit by fairy lights), in its own colours: Shell.tga
(64x64, a 3x3 slice round the chat in place of its ground and edge; the
windows' ShellGlass.tga, its ground at GLASS, the world a little through
it): the ground with round corners, a pink line round it and a soft pink
glow outside. PanelShell.tga (40x40) the same for the small frames
(PanelShellGlass.tga the notifications' and the meters', at GLASS),
FieldShell.tga the chat's typing box. Glow.tga (128x128, stretched over a window's ground):
the lights' pink washed down from the top. Stars.tga (512x80, repeated
along a window's top): still stars thinning out downwards. Wire.tga
(256x24, one swag of the string; WireSnug.tga, 256x14, a tighter one for
the world map) and BulbPink, BulbCream, BulbLilac.tga
(64x64, drawn 16x16): the fairy lights hung corner to corner. Cat.tga
(256x256, drawn 80x80 on the main windows' top, the cat in its top left
76x50): a twilight ginger cat
asleep, its tail hanging between two lights; Cat<coat>.tga the same cat in
other coats (COATS: a fluffy ginger, a tuxedo, a silver tabby, a calico, a
Siamese, a pale grey Persian, a blue longhair, a Siberian, a fluffy
tortie), one for each
main window. Zz.tga (32x32): its z's.
Ring.tga (256, drawn RING_PAST px past the minimap's disc): its rim a
strip of the windows' night sky (stars, sparkles, a crescent moon) in their
pink line (the player's and the target's frames are SuuUI's own since
2026-12-15: a glow round them is a debuff to dispel). Sparkle.tga (32x32): the motes, a white
sparkle with a little pink one, in a pink glow. `--dress out.png` draws
them side by side.

RoleTank/RoleHealer/RoleDamage.tga (32x32, white, filled): a shield with
cat's ears, a heart, three claw marks. Claws.tga (64x64, line): the combat
sign. CircleDots.tga (104x104): a ring of round dots where SuuUI's ring is
dashed (waypoints, unknown flight points). Glyphs/lock.tga and reset.tga
also stand for the cast lock and the settings' lock and reset.
"""

import functools
import math
import os
import random
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_textures as mt  # noqa: E402
import raid_art as ra  # noqa: E402
from stv_art import write_rgba_tga  # noqa: E402

ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "Media", "Textures", "Themes", "PinkCat")
GLYPH_DIR = os.path.join(ROOT, "Media", "Textures", "Glyphs")


# --- path helpers (24-unit box, y down) -------------------------------------

def f(v):
    return ("%.2f" % v).rstrip("0").rstrip(".")


def pt(cx, cy, r, deg, sq=1.0):
    """A point on a circle (an ellipse `sq` times as tall); 0 degrees is
    right, 90 is up."""
    a = math.radians(deg)
    return cx + r * math.cos(a), cy - r * sq * math.sin(a)


def poly(*pts, close=False):
    d = "M" + " L".join(f(x) + " " + f(y) for x, y in pts)
    return d + ("z" if close else "")


def circle(cx, cy, r):
    return "M%s %sa%s %s 0 1 0 0 %s %s %s 0 0 0 0-%s" % (f(cx), f(cy - r), f(r), f(r), f(2 * r), f(r), f(r), f(2 * r))


def dot(x, y):
    return "M%s %sh.01" % (f(x), f(y))


def arc_pts(cx, cy, r, a1, a2, step=6, sq=1.0):
    """Points along a circle from angle a1 to a2 (degrees, either way)."""
    n = max(1, int(abs(a2 - a1) / step))
    return [pt(cx, cy, r, a1 + (a2 - a1) * k / n, sq) for k in range(n + 1)]


# A cat's ears on a head of radius r: each stands on the outline from
# `outer` to `inner` degrees (the left one; the right mirrors it), its tip
# at `tip` = (degrees, distance in r) from the head's centre.
EARS = dict(outer=160, inner=112, tip=(122, 1.5))


def ear_pts(cx, cy, r, sq, outer, inner, tip, side):
    """One ear's three points, from the outer foot (side -1: the left)."""
    ta, tr = tip
    if side > 0:
        outer, inner, ta = 180 - outer, 180 - inner, 180 - ta
        return [pt(cx, cy, r, inner, sq), pt(cx, cy, r * tr, ta), pt(cx, cy, r, outer, sq)]
    return [pt(cx, cy, r, outer, sq), pt(cx, cy, r * tr, ta), pt(cx, cy, r, inner, sq)]


def head(cx, cy, r, sq=0.88, **ears):
    """A cat's head: a round face (`sq` times as tall as wide) whose top
    grows two ears, as one outline (no line under the ears)."""
    e = dict(EARS, **ears)
    pts = ear_pts(cx, cy, r, sq, e["outer"], e["inner"], e["tip"], -1)
    pts += arc_pts(cx, cy, r, e["inner"], 180 - e["inner"], sq=sq)[1:-1]
    pts += ear_pts(cx, cy, r, sq, e["outer"], e["inner"], e["tip"], 1)
    pts += arc_pts(cx, cy, r, 180 - e["outer"], e["outer"] - 360, sq=sq)[1:]
    return poly(*pts, close=True)


def dome(cx, cy, r, **ears):
    """The top half of a cat's head (a half circle whose top grows two
    ears), as points from its left end to its right end."""
    e = dict(EARS, **ears)
    pts = arc_pts(cx, cy, r, 180, e["outer"])[:-1]
    pts += ear_pts(cx, cy, r, 1.0, e["outer"], e["inner"], e["tip"], -1)
    pts += arc_pts(cx, cy, r, e["inner"], 180 - e["inner"])[1:-1]
    pts += ear_pts(cx, cy, r, 1.0, e["outer"], e["inner"], e["tip"], 1)
    pts += arc_pts(cx, cy, r, 180 - e["outer"], 0)[1:]
    return pts


def clipped_arc(cx, cy, r, ball, steps=90):
    """The parts of a circle (cx, cy, r) inside a disc ball = (bx, by, br)
    (a little inside its edge), as polyline paths."""
    bx, by, br = ball
    out, cur = [], []
    for i in range(steps + 1):
        a = 2 * math.pi * i / steps
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        if math.hypot(x - bx, y - by) <= br - 1.1:
            cur.append((x, y))
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return "".join(poly(*c) for c in out if len(c) > 1)


def heart_points(cx, cy, w, n=120):
    """The classic heart curve, `w` units wide, centred on (cx, cy)."""
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((x, y))
    # the curve spans x -16..16, y -17..12 (up): fit and centre it
    s = w / 32
    return [(cx + x * s, cy - (y + 2.5) * s) for x, y in pts]


def bezier(p0, p1, p2, p3, n=10):
    """A cubic curve's points after p0."""
    out = []
    for k in range(1, n + 1):
        t = k / n
        m = 1 - t
        out.append((m ** 3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t ** 3 * p3[0],
                    m ** 3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def corner_ears(x1, x2, y, w=4, h=4.4, drop=1.2):
    """A top edge from x1 to x2 at y whose two corners rise into ears: the
    sides come up `drop` below the edge, go up to a tip and down to the
    edge `w` in from the corner."""
    return [(x1, y + drop), (x1 + 0.25, y - h + drop), (x1 + w, y), (x2 - w, y), (x2 - 0.25, y - h + drop), (x2, y + drop)]


def gear_with_ears():
    """A gear (teeth and a hole) whose top is a cat's head: two ears where
    the upper teeth were."""
    cx, cy, R, Rt = 12, 13.2, 6.6, 9.0
    ears = {120: (138, 104, (125, 1.62)), 60: (76, 42, (55, 1.62))}
    teeth = [0, -45, -90, -135, -180]
    pts = []
    # from the left ear clockwise: ear, ear, then the teeth round the bottom
    lo, li, (lt, lr) = ears[120]
    pts += [pt(cx, cy, R, lo), pt(cx, cy, R * lr, lt), pt(cx, cy, R, li)]
    pts += arc_pts(cx, cy, R, li, 76)[1:]
    ro, ri, (rt, rr) = ears[60]
    pts += [pt(cx, cy, R * rr, rt), pt(cx, cy, R, ri)]
    last = ri
    for a in teeth:
        pts += arc_pts(cx, cy, R, last, a + 12)[1:]
        pts += [pt(cx, cy, Rt, a + 8), pt(cx, cy, Rt, a - 8), pt(cx, cy, R, a - 12)]
        last = a - 12
    pts += arc_pts(cx, cy, R, last, lo - 360)[1:]
    return poly(*pts, close=True) + circle(cx, cy, 2.5)


def yarn():
    """A ball of yarn with two knitting needles: professions."""
    bx, by, br = 10, 14, 6.6
    d = circle(bx, by, br)
    d += clipped_arc(bx + 9, by - 8, 9.5, (bx, by, br))
    d += clipped_arc(bx + 9, by - 8, 13, (bx, by, br))
    d += clipped_arc(bx - 8, by + 1, 9.5, (bx, by, br))
    d += poly((13.4, 8.4), (20.2, 2.6)) + dot(21, 1.9)
    d += poly((15.3, 10.6), (21.4, 6.8)) + dot(22.2, 6.3)
    return d


def catnip():
    """A sprig of catnip: talents."""
    d = "M12 21.5V7.5"
    d += "M12 16.5Q7.5 17.5 5.5 13Q10 12 12 16.5"
    d += "M12 16.5Q16.5 17.5 18.5 13Q14 12 12 16.5"
    d += "M12 11.5Q8.5 12 7 8.5Q10.5 7.8 12 11.5"
    d += "M12 11.5Q15.5 12 17 8.5Q13.5 7.8 12 11.5"
    d += "M12 7.5Q10.2 5.2 12 2.5Q13.8 5.2 12 7.5"
    return d


def cat_face():
    """A cat's face, whiskers out: collections (mounts and pets)."""
    cx, cy, r = 12, 13.6, 7
    d = head(cx, cy, r, sq=0.9)
    d += dot(9.3, 12.9) + dot(14.7, 12.9)
    d += "M10.8 15.7L12 16.7L13.2 15.7"
    d += "M1.4 13.4L4.6 14.3M1.7 17.6L4.8 16.5M22.6 13.4L19.4 14.3M22.3 17.6L19.2 16.5"
    return d


def paw_mark(cx, cy, s=1.0):
    """A small paw print in dots: a pad and three toes. (Kept at three when
    the textures' paws became a cat's, 2026-12-14: four dots ran together
    at 16 and 24 px and read as a face.)"""
    d = "M%s %sh%s" % (f(cx - 0.7 * s), f(cy + 1.3 * s), f(1.4 * s))
    for dx, dy in ((-2.3, -1.0), (0, -2.4), (2.3, -1.0)):
        d += dot(cx + dx * s, cy + dy * s)
    return d


def pin():
    cx, cy, r = 12, 11, 6
    pts = [(12, 22)] + bezier((12, 22), (8.5, 18.5), (6, 14.5), (6, 11), 8)
    pts += dome(cx, cy, r)[1:]
    pts += bezier((18, 11), (18, 14.5), (15.5, 18.5), (12, 22), 8)
    return poly(*pts) + circle(cx, cy, 2)


def bell():
    pts = [(6, 17)] + dome(12, 12, 6) + [(18, 17)]
    return poly(*pts) + "M6 17l-2 2h16l-2-2M10 21a2 2 0 0 0 4 0"


def peeking(x1, x2, y, cx, r):
    """A line from x1 to x2 at y with a cat's head peeking over it at cx."""
    return poly((x1, y), *dome(cx, y, r, inner=110, tip=(121, 1.7)), (x2, y)) + dot(cx - r * 0.42, y - r * 0.4) + \
        dot(cx + r * 0.42, y - r * 0.4)


# The cat glyphs, by the SuuUI glyph each stands in for.
CAT = {
    # the micro menu
    "person": head(12, 9.2, 4.2) + "M4.5 21.5c1-4 4-6 7.5-6s6.5 2 7.5 6",
    "hammer": yarn(),
    "book": "M4 19V7.2L4.3 2.8L7.8 6H10a2 2 0 0 1 2 2v13a2 2 0 0 0-2-2H4z" +
    "M20 19V7.2L19.7 2.8L16.2 6H14a2 2 0 0 0-2 2v13a2 2 0 0 1 2-2h6z",
    "tree": catnip(),
    # (simplified 2026-11-12: busy at 16 px) SuuUI's cup, its rim's corners
    # rising into two small ears
    "trophy": poly(*corner_ears(8, 16, 5, w=2.8, h=4, drop=0)) + "M16 5V9a4 4 0 0 1-8 0V5" +
    "M8 6.5H5a3 3 0 0 0 3 4M16 6.5h3a3 3 0 0 1-3 4M12 13v4M8 20h8",
    "scroll": poly((7, 15), *corner_ears(7, 18, 6, w=3.6, h=4.2, drop=1.2), (18, 18)) +
    "M18 18a3 3 0 0 1-3 3H6a3 3 0 0 1 0-6h1M10 10.5h5M10 13.5h5",
    "people": head(8.6, 10.6, 3.6) + "M2.5 21.5c.7-3.5 3-5 6.1-5s5.4 1.5 6.1 5" +
    head(16.8, 8.4, 2.9) + "M17.6 14c2 .4 3.6 2.6 4 6",
    "search": head(10.5, 11.5, 6.2) + "M15 16L20.5 21.5",
    "mount": cat_face(),
    "coin": head(12, 13.4, 8, tip=(122, 1.42)) + paw_mark(12, 14, 1.3),
    "map": "M3 8.5L3.3 3.6L6.6 5.9L9 5L15 7L17.5 6.1L20.7 3.6L21 7V19L15 21L9 19L3 21ZM9 5V19M15 7V21",
    "bag": "M5.5 8.5h13l-1.2 12.5H6.7z" + "M9 8.5V6.5a3 3 0 0 1 6 0v2" + paw_mark(12, 15.6, 1.25),
    "menu": peeking(4, 20, 11, 12, 5) + "M4 16h16M4 21h16",
    # windows, settings, lists
    "close": "M6.5 6.5Q12.5 11 17.5 17.5M17.5 6.5Q11.5 11 6.5 17.5",
    "gear": gear_with_ears(),
    "filter": poly(*corner_ears(4, 20, 7, w=4, h=4.4, drop=1.2), (13.5, 14), (13.5, 19.5), (10.5, 21), (10.5, 14),
                   close=True),
    "sort": "M7 20V7.5C7 5.5 5.5 4 3.8 4.6M4 17l3 3 3-3" + "M17 4v12.5c0 2 1.5 3.5 3.2 2.9M14 7l3-3 3 3",
    "chat": poly((4, 21.5), *corner_ears(4, 20, 8, w=4.2, h=4.6, drop=1.2), (20, 18), (9, 18), close=True) +
    dot(9.5, 12.8) + dot(14.5, 12.8),
    "mail": poly(*corner_ears(4, 20, 8.5, w=4.2, h=4.6, drop=1.2), (20, 19.5), (4, 19.5), close=True) +
    "M4 10l8 5.5 8-5.5",
    "check": poly(*heart_points(12, 12.5, 17), close=True),
    # the map and the minimap
    "pin": pin(),
    "inn": poly((3, 12), (7, 8.6), (7.9, 4.2), (10.8, 6.6), (13.2, 6.6), (16.1, 4.2), (17, 8.6), (21, 12)) +
    "M5.5 10.4V21h13V10.4M10 21v-5h4v5",
    # notifications, bags, everywhere
    "bell": bell(),
    # (simplified 2026-11-12) SuuUI's bin, two ears on its lid for the handle
    "trash": "M5 7h14M7 7l1 13h8l1-13" + poly((7, 7), (7.4, 2.8), (10.4, 7)) + poly((13.6, 7), (16.6, 2.8), (17, 7)),
    "eye": "M2.5 12c3-5.5 16-5.5 19 0-3 5.5-16 5.5-19 0z" + "M12 7.8c-1.7 2.4-1.7 6 0 8.4 1.7-2.4 1.7-6 0-8.4z",
    # locks, resets, roles and the rest (also the cast lock, the settings'
    # lock and reset, and the welcome's Tank)
    "lock": poly((5, 21), *corner_ears(5, 19, 11, w=3.4, h=3.8, drop=1.2), (19, 21), close=True) +
    "M9.2 11V7.4a2.8 2.8 0 0 1 5.6 0V11" + dot(9.6, 15.2) + dot(14.4, 15.2) + "M11 17.2L12 18.1L13 17.2",
    "reset": "M4 12a8 8 0 1 0 2.3-5.7M4 4v4h4" + dot(9.4, 11.4) + dot(14.6, 11.4) + "M10.9 14.2L12 15.2L13.1 14.2",
    "shield": None,  # (filled in below: the shield's outline is shared with the tank's icon)
    "userPlus": head(9.6, 9, 3.8) + "M2.5 21.5c0-4 3-6 7.1-6s7.1 2 7.1 6M19.5 8v6M16.5 11h6",
    "spirit": poly((6, 21.5), *dome(12, 11, 6), (18, 21.5), (16, 20), (14, 21.5), (12, 20), (10, 21.5), (8, 20),
                   close=True) + dot(10, 11.5) + dot(14, 11.5),
}


def shield_points():
    """A shield whose top corners rise into cat's ears (24 units)."""
    pts = [(5, 8), (5.3, 2.6), (9, 5.1), (12, 4.3), (15, 5.1), (18.7, 2.6), (19, 8)]
    pts += bezier((19, 8), (19, 15), (15.5, 19.5), (12, 21.2), 10)
    pts += bezier((12, 21.2), (8.5, 19.5), (5, 15), (5, 8), 10)[:-1]
    return pts


CAT["shield"] = poly(*shield_points(), close=True)

# three claw marks: the combat sign and the damage role
CLAWS = "M14.5 3Q11.5 10.5 4.5 15.5M18.5 5Q15.5 12.5 8.5 17.5M21.5 9Q18.5 15.5 12.5 20.5"


# --- textures ---------------------------------------------------------------

def supersample(size_w, size_h, inside, ss=4):
    """Coverage (0..1) per pixel of `inside(x, y)` (pixel units)."""
    out = {}
    for py in range(size_h):
        for px in range(size_w):
            hits = 0
            for sy in range(ss):
                for sx in range(ss):
                    if inside(px + (sx + 0.5) / ss, py + (sy + 0.5) / ss):
                        hits += 1
            out[(px, py)] = hits / (ss * ss)
    return out


def in_ellipse(x, y, cx, cy, rx, ry, rot=0.0):
    c, s = math.cos(rot), math.sin(rot)
    dx, dy = x - cx, y - cy
    u, v = dx * c + dy * s, -dx * s + dy * c
    return (u / rx) ** 2 + (v / ry) ** 2 <= 1


# A cat's paw print (asked 2026-12-14, design A: the oval pad read as a
# dog's): drawn in a 24-unit box, y down, then centred on the paw's middle
# in units of a 12-unit-tall paw. The pad domed on top with three lobes
# along its bottom; four oval toes in an arc, the outer ones lower, each
# tilted outward.
PAW_PAD_PATH = [
    ((12, 11.6), (15.4, 11.6), (18.7, 14.8), (18.9, 17.8)),
    ((18.9, 17.8), (19.1, 20.3), (17.4, 21.5), (15.9, 20.7)),
    ((15.9, 20.7), (14.9, 20.2), (14.1, 20.8), (13.3, 21.4)),
    ((13.3, 21.4), (12.5, 22), (11.5, 22), (10.7, 21.4)),
    ((10.7, 21.4), (9.9, 20.8), (9.1, 20.2), (8.1, 20.7)),
    ((8.1, 20.7), (6.6, 21.5), (4.9, 20.3), (5.1, 17.8)),
    ((5.1, 17.8), (5.3, 14.8), (8.6, 11.6), (12, 11.6)),
]
# (x, y, rx, ry, tilt in degrees) in the 24-unit box
PAW_TOES = [(4.3, 10.6, 2.0, 2.6, -28), (9.0, 5.6, 2.1, 2.8, -9), (15.0, 5.6, 2.1, 2.8, 9), (19.7, 10.6, 2.0, 2.6, 28)]


def _paw_unit(x, y):
    """From the 24-unit box to the paw's own units (its middle at 0, 0;
    as big as the oval-padded paw it replaced, 10.7 units tall)."""
    return (x - 12) / 1.8, (y - 12.4) / 1.8


PAW_PAD = [_paw_unit(*p) for seg in PAW_PAD_PATH for p in [seg[0]] + bezier(*seg, n=8)][:-1]


def paw_shapes(cx, cy, size, rot):
    """A paw print `size` px tall, turned by `rot`: the pad as a polygon
    ("poly", points, box) and the toes as ellipses ("ellipse", cx, cy, rx,
    ry, rot)."""
    s = size / 12.0
    c, sn = math.cos(rot), math.sin(rot)

    def place(x, y):
        x, y = x * s, y * s
        return cx + x * c - y * sn, cy + x * sn + y * c
    pad = [place(x, y) for x, y in PAW_PAD]
    xs, ys = [p[0] for p in pad], [p[1] for p in pad]
    out = [("poly", pad, (min(xs), min(ys), max(xs), max(ys)))]
    for x, y, rx, ry, tilt in PAW_TOES:
        px, py = place(*_paw_unit(x, y))
        out.append(("ellipse", px, py, rx / 1.8 * s, ry / 1.8 * s, rot + math.radians(tilt)))
    return out


def _moved(shape, ox, oy):
    if shape[0] == "poly":
        x1, y1, x2, y2 = shape[2]
        return ("poly", [(x + ox, y + oy) for x, y in shape[1]], (x1 + ox, y1 + oy, x2 + ox, y2 + oy))
    _, x, y, rx, ry, r = shape
    return ("ellipse", x + ox, y + oy, rx, ry, r)


def paw_field(width, height, paws, wrap=True):
    shapes = []
    for cx, cy, size, rot in paws:
        for ox in ((-width, 0, width) if wrap else (0,)):
            for oy in ((-height, 0, height) if wrap else (0,)):
                shapes += [_moved(sh, ox, oy) for sh in paw_shapes(cx, cy, size, rot)]

    def inside(x, y):
        for sh in shapes:
            if sh[0] == "poly":
                x1, y1, x2, y2 = sh[2]
                if x1 <= x <= x2 and y1 <= y <= y2 and mt.inside_polygon(x, y, sh[1]):
                    return True
            else:
                _, sx, sy, rx, ry, r = sh
                near = max(rx, ry) + 0.1
                if abs(x - sx) <= near and abs(y - sy) <= near and in_ellipse(x, y, sx, sy, rx, ry, r):
                    return True
        return False
    return supersample(width, height, inside)


def paw_tapped():
    """32x32: four small paws, tiled over a tagged mob's fill."""
    paws = [(8, 8, 10, math.radians(-15)), (24, 24, 10, math.radians(-15)),
            (24, 8, 10, math.radians(15)), (8, 24, 10, math.radians(15))]
    cov = paw_field(32, 32, paws)
    return 32, 32, lambda x, y: (255, 255, 255, round(255 * cov[(x, y)]))


def heart_texture():
    """64x64: a filled heart, the checkbox's tick."""
    pts = [(x / 24 * 64, y / 24 * 64) for x, y in heart_points(12, 12.3, 17.5)]
    cov = supersample(64, 64, lambda x, y: mt.inside_polygon(x, y, pts))
    return 64, 64, lambda x, y: (255, 255, 255, round(255 * cov[(x, y)]))


def hearts():
    """16x16: two small hearts, tiled (the absorb shield, a swing's delay)."""
    shapes = []
    for cx, cy in ((4, 4.4), (12, 12.4), (12, -3.6), (-4, 12.4), (20, 4.4), (4, 20.4)):
        shapes.append(heart_points(cx, cy, 6.6, 60))

    def inside(x, y):
        return any(mt.inside_polygon(x, y, p) for p in shapes)
    cov = supersample(16, 16, inside)
    return 16, 16, lambda x, y: (255, 255, 255, round(255 * cov[(x, y)]))


def role(kind):
    """32x32 role icons, filled: a cat-eared shield (tank), a heart (healer),
    claw marks (damage)."""
    def make():
        if kind == "damage":
            fn = mt.stroke_alpha(mt.path_polylines(CLAWS), 3.2, 24.0, 32)
            return 32, 32, fn
        pts = shield_points() if kind == "tank" else heart_points(12, 12.6, 20)
        pts = [(x / 24 * 32, y / 24 * 32) for x, y in pts]
        cov = supersample(32, 32, lambda x, y: mt.inside_polygon(x, y, pts))
        return 32, 32, lambda x, y: (255, 255, 255, round(255 * cov[(x, y)]))
    return make


def claws():
    """64x64: the combat sign, three claw marks in line."""
    return 64, 64, mt.stroke_alpha(mt.path_polylines(CLAWS), 2.1)


def circle_dots():
    """104x104: a ring of round dots (toe beans) where SuuUI's is dashed:
    waypoints and unknown flight points (2 px at the pin's 26 px)."""
    r, n, dr = 52 - 2, 18, 2.4

    def inside(x, y):
        a = math.atan2(y - 52, x - 52)
        k = round(a / (2 * math.pi / n))
        ca = k * 2 * math.pi / n
        return math.hypot(x - 52 - r * math.cos(ca), y - 52 - r * math.sin(ca)) <= dr
    cov = supersample(104, 104, inside)
    return 104, 104, lambda x, y: (255, 255, 255, round(255 * cov[(x, y)]))


def shade_pixel(cov, shade):
    """A white fill whose motif (coverage `cov`) is `shade` white."""
    def pixel(x, y):
        v = round(255 * (1 - (1 - shade) * cov[(x, y)]))
        return (v, v, v, 255)
    return pixel


def alpha_pixel(cov, strength=1.0):
    """White art: the motif's coverage as alpha, at most `strength`."""
    return lambda x, y: (255, 255, 255, round(255 * strength * cov[(x, y)]))


# How dark the bars' motifs are: the paws and beans darker than the fill so
# names on the bars keep their contrast, still one fill with a pattern in
# it. 87% was "too faint" (2026-11-12), 64% then a bit strong (2026-11-13,
# "a bit fainter"): 76%.
BAR_SHADE = 0.76


def bar_glaze(h, base):
    """The star bars' soft glaze, a value per row: `base` lit a little
    towards the top with a faint shine just under the top edge, a little
    darker at the foot."""
    rows = []
    for y in range(h):
        t = (y + 0.5) / h
        v = base + 0.14 * (1 - t) ** 1.4 - 0.10 * t ** 2 + 0.04 * math.exp(-((t - 0.16) / 0.07) ** 2)
        rows.append(min(1.0, v))
    return rows


def star_bar(w, h, sparks, dots, base, glow):
    """A star bar's fill (white, tinted in game): the glaze at `base`, four-
    point sparkles ((x, y, r): r from the middle to a point) at full colour,
    each in a soft glow of strength `glow`, and tiny round stars ((x, y, r),
    at 80%); seamless left to right."""
    polys = [ra.star(x, y, r, r * 0.24, 4, 0) for x, y, r in sparks]

    def wrapped(test):
        return lambda x, y: test(x, y) or test(x - w, y) or test(x + w, y)
    spark = supersample(w, h, wrapped(lambda x, y: any(mt.inside_polygon(x, y, p) for p in polys)))
    dot = supersample(w, h, wrapped(lambda x, y: any(math.hypot(x - dx, y - dy) <= r for dx, dy, r in dots)))
    glaze = bar_glaze(h, base)

    def pixel(x, y):
        halo = max(math.exp(-(math.hypot(x + 0.5 - sx - ox, y + 0.5 - sy) / (r * 0.9)) ** 2)
                   for sx, sy, r in sparks for ox in (-w, 0, w))
        v = glaze[y]
        v += (1 - v) * glow * halo
        v += (1 - v) * max(spark[(x, y)], 0.8 * dot[(x, y)])
        g = round(255 * v)
        return (g, g, g, 255)
    return w, h, pixel


def star_health():
    """256x32: the health bars (a unit frame's is about 300x30): five
    sparkles high and low, tiny stars between."""
    rng = random.Random(4)
    sparks = [(22, 11, 8.5), (80, 21, 5.5), (130, 10, 7), (186, 20, 8.5), (236, 10, 5.5)]
    dots = [(rng.uniform(0, 256), rng.uniform(4, 28), rng.uniform(0.8, 1.3)) for _ in range(18)]
    return star_bar(256, 32, sparks, dots, 0.79, 0.45)


def star_plate():
    """256x20: the nameplates' health (about 140x10, drawn at twice that):
    three bold sparkles and a tiny star between each two."""
    sparks = [(32, 10, 9), (117, 10, 9), (202, 10, 9)]
    dots = [(75, 6, 1.8), (160, 14, 1.8), (245, 6, 1.8)]
    return star_bar(256, 20, sparks, dots, 0.77, 0.45)


def star_power():
    """256x16: the power bars, a row of twinkles, big and small in turn."""
    sparks = [(16 + 32 * i, 8, 7 if i % 2 == 0 else 4.6) for i in range(8)]
    return star_bar(256, 16, sparks, [], 0.79, 0.5)


def star_line():
    """256x16: the other thin bars (XP, the meters, the drains), quieter
    than the power bars' under the meters' names: four small sparkles
    spaced wide, big and small in turn, a few tiny stars between."""
    rng = random.Random(7)
    sparks = [(20, 8, 4.4), (84, 6, 2.8), (148, 9, 4.4), (212, 6, 2.8)]
    dots = [(rng.uniform(0, 256), rng.uniform(3, 13), rng.uniform(0.6, 0.9)) for _ in range(9)]
    return star_bar(256, 16, sparks, dots, 0.79, 0.35)


# --- the bars' colours (asked 2026-12-15) ---------------------------------
#
# The class, reaction and power colours leaning a fifth of the way (LEAN)
# to "Twilight pastels" (each colour's hue at OKLCH lightness 0.80, its
# chroma 55% of the game's within 0.05 to 0.11; yellows lifted toward 0.89
# so they don't go khaki; the priest's white a pearl with a blush of lilac),
# mixed in OKLab: brighter and a little softer, every class as far from the
# others as the game's colours are (the user's ask: the colours tell first).
# The theme sets the printout (--palette) as its tokens. On the bars they
# sit a fifth into the theme's plum (DEPTH, asked 2026-12-15: a little too
# bright against the world): the health bars by the theme's tone (mix), the
# power colours (only ever bars) printed already so.

LEAN = 0.20
DEPTH = 0.80
PLUM = "#140F15"  # surface-sunk
POWERS = ("mana", "rage", "energy", "focus")
BAR_COLOURS = [
    ("class-warrior", "#C79C6E"), ("class-paladin", "#F58CBA"), ("class-hunter", "#ABD473"),
    ("class-rogue", "#FFF569"), ("class-priest", "#FFFFFF"), ("class-shaman", "#0070DE"),
    ("class-mage", "#69CCF0"), ("class-warlock", "#9482C9"), ("class-druid", "#FF7D0A"),
    ("reaction-hostile", "#FF0000"), ("reaction-neutral", "#FFFF00"), ("reaction-friendly", "#00FF00"),
    # (Pink Cat's own power colours before)
    ("mana", "#8C8CFF"), ("rage", "#E0506A"), ("energy", "#F4DE8E"), ("focus", "#E58A5E"),
]


def _lin(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _gam(v):
    v = max(0.0, min(1.0, v))
    return v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def oklab(rgb):
    r, g, b = (_lin(v) for v in rgb)
    lms = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b,
           0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b,
           0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    l_, m_, s_ = (math.copysign(abs(v) ** (1 / 3), v) for v in lms)
    return (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_)


def from_oklch(L, C, H):
    """sRGB (0..1) of an OKLCH colour, its chroma lowered into the gamut."""
    def rgb(C):
        a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
        l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
        m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
        s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
        return (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
                -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
                -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)
    out = rgb(C)
    while any(v < -1e-4 or v > 1 + 1e-4 for v in out) and C > 0:
        C -= 0.002
        out = rgb(C)
    return tuple(_gam(v) for v in out)


def from_oklab(L, a, b):
    return from_oklch(L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360)


def twilight(rgb):
    """A colour's "Twilight pastel"."""
    L, a, b = oklab(rgb)
    c0, h = math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360
    if c0 < 0.02:
        return from_oklch(0.83, 0.03, 325)
    c = max(0.05, min(0.11, c0 * 0.55))
    L = min(0.93, 0.80 + 0.09 * max(0.0, math.cos(math.radians(h - 105))) ** 2)
    if abs(((h - 105 + 180) % 360) - 180) < 25:
        c = max(c, 0.09)
    return from_oklch(L, c, h)


def bar_colour(hexc, lean=LEAN):
    """A bar colour leaning `lean` of the way to its pastel, "#RRGGBB"."""
    rgb = ra.c(hexc)[:3]
    rgb = tuple(v / 255 for v in rgb)
    a, b = oklab(rgb), oklab(twilight(rgb))
    out = from_oklab(*(x + (y - x) * lean for x, y in zip(a, b)))
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in out)


# The cast bars' satin: the star bars' glaze without the stars, a little
# lighter than theirs (asked 2026-12-15: "Satin", the calmest of four).
CAST_SATIN = 0.84


def satin(w, h):
    """A satin fill (white, tinted in game): bar_glaze alone, no pattern."""
    glaze = bar_glaze(h, CAST_SATIN)

    def pixel(x, y):
        g = round(255 * glaze[y])
        return (g, g, g, 255)
    return w, h, pixel


def cast_bar():
    """256x16: the cast bars' fill (about 300x20), satin."""
    return satin(256, 16)


def plate_bar():
    """256x20: the nameplates' cast bars (about 140x10, drawn at twice
    that), the same satin."""
    return satin(256, 20)


def bean_bar():
    """256x16: the aura drains' fill: a row of toe beans, repeated along
    the bar."""
    def inside(x, y):
        i = int(x // 16)
        return in_ellipse(x, y, 8 + 16 * i, 8, 4.2, 5.4)
    return 256, 16, shade_pixel(supersample(256, 16, inside), BAR_SHADE + 0.06)


# The windows' pattern at most this strong (white art in gilt over the
# surfaces): ink-faint keeps 3:1 on its brightest pixels, ink-muted 4.5:1
# (tests/unit/Core/ThemesBuiltin.test.wowlua, PATTERN_ALPHA).
# (0.16 until 2026-11-13: the user asked for it fainter.)
PATTERN_ALPHA = 0.10


def surface_pattern():
    """128x128, tiled over windows and panels: two paw prints and two small
    hearts on a wide staggered grid (each motif 64 px from the next), faint
    pink on the plum."""
    paws = [(30, 34, 13, math.radians(-18)), (94, 98, 13, math.radians(14))]
    hearts = [heart_points(96, 30, 9, 60), heart_points(32, 96, 9, 60)]
    paw = paw_field(128, 128, paws)
    heart = supersample(128, 128, lambda x, y: any(mt.inside_polygon(x, y, p) for p in hearts))
    cov = {k: max(paw[k], heart[k]) for k in paw}
    return 128, 128, alpha_pixel(cov, PATTERN_ALPHA)


def track_pattern():
    """32x32, tiled behind the bars (the missing health): one tiny paw a
    tile, fainter than the windows'."""
    cov = paw_field(32, 32, [(16, 16, 11, math.radians(-15))])
    return 32, 32, alpha_pixel(cov, 0.09)


def corner_paw():
    """32x32: a paw print for the panels' corners."""
    cov = paw_field(32, 32, [(16, 16.5, 27, 0)], wrap=False)
    return 32, 32, alpha_pixel(cov)


# --- the dress: the minimap, the sparkles (2026-11-14) ----------------------
#
# Coloured art in its own colours (RGBA, drawn with tools/raid_art.py's
# renderer: later shapes over earlier ones). The minimap's rim a strip of
# the windows' night sky (2026-12-14, in place of a pink ribbon with pearls
# and a cat's ears), pink-and-white sparkles drifting up. (The windows' art,
# 2026-12-13, is further down.)

PINK, PINK_HI = ra.c("#E48DBA"), ra.c("#F8BCD8")
SNOW = ra.c("#FFFFFF")


def sparkle_shapes(cx, cy, r, col, thin=0.2):
    """A four-point sparkle `r` from its middle to a point (a star twinkle)."""
    return [ra.polygon(ra.star(cx, cy, r, r * thin, 4, 0), col)]


# The minimap's ring: drawn this many px past the disc (room for the ears).
RING_PAST = 28


def ring():
    """The minimap (256, drawn RING_PAST px past its disc, behind its
    buttons): its rim a strip of the windows' night sky (asked 2026-12-14,
    in place of the pink ribbon with pearls and a cat's ears): the windows'
    plum ground, tiny stars on it, a few four-point sparkles and a cream
    crescent moon (clear of the N and the buttons), the windows' pink line
    round it in a soft pink glow."""
    cx = cy = 128
    r = ra.rim(RING_PAST)
    k = 128 / (88 + RING_PAST)  # file px a screen px
    band = 8 * k
    rng = random.Random(11)
    outer = r + band
    shapes = [
        # the glow outside the line, fading over 5 px
        ra.ring_band(cx, cy, outer, outer + 6 * k,
                     lambda t: ra.fade(LIGHT, 0.3 * (1 - t) ** 1.6)),
        ra.ring_band(cx, cy, r - 0.5, outer, lambda t: SHELL_GROUND),
        # a faint line along the map's edge, the windows' pink line outside
        ra.annulus(cx, cy, r + 0.4, r + 0.4, 0.8, ra.fade(SHELL_LINE, 0.35)),
        ra.annulus(cx, cy, outer + 0.2, outer + 0.2, 1.5 * k, SHELL_LINE),
    ]
    pink, white = ra.c("#FFC8E2"), ra.c("#FFFFFF")
    for _ in range(70):
        a = rng.random() * 2 * math.pi
        x, y = ra.polar(cx, cy, r + 1.2 + rng.random() * (band - 2.4), a)
        s = 0.35 + rng.random() * rng.random() * 0.6
        col = pink if rng.random() < 0.3 else white
        shapes.append(ra.ellipse(x, y, s, s, ra.fade(col, 0.35 + rng.random() * 0.5)))
    # (the sparkles and the moon where the buttons aren't: ra.clear)
    for deg, size in ((200, 4.2), (245, 3.4), (300, 4.0), (335, 3.2), (115, 3.6), (65, 3.0)):
        x, y = ra.polar(cx, cy, r + band / 2, math.radians(deg))
        shapes.append(ra.ellipse(x, y, size * 1.5, size * 1.5, ra.fade(LIGHT, 0.12)))
        shapes.append(ra.polygon(ra.star(x, y, size, size * 0.18, 4, 0), ra.fade(white, 0.85)))
    mx, my = ra.polar(cx, cy, r + band / 2, math.radians(222))
    moon = 3.3 * k
    shapes.append(ra.ellipse(mx, my, moon * 1.9, moon * 1.9, ra.fade(ra.c("#FFF1C9"), 0.12)))
    shapes.append(ra.ellipse(mx, my, moon, moon, ra.c("#FFF1C9")))
    shapes.append(ra.ellipse(mx + moon * 0.45, my - moon * 0.32, moon * 0.86, moon * 0.86, SHELL_GROUND))
    return ra.render(256, 256, shapes)


def sparkle():
    """32x32 (the motes, drawn in their own colours, added to what's under
    them): a white sparkle with a little pink one beside it, in a soft pink
    glow."""
    shapes = [ra.glow(16, 16, 15.5, PINK, 0.55, power=1.8)]
    shapes += sparkle_shapes(16, 16.5, 12.5, SNOW, 0.17)
    shapes += [ra.polygon(ra.star(16, 16.5, 5.5, 1.3, 4, math.pi / 4), SNOW)]
    shapes += [ra.glow(25, 7, 5, PINK_HI, 0.8)] + sparkle_shapes(25, 7, 4.6, PINK_HI, 0.25)
    return ra.render(32, 32, shapes)


# --- the window (asked 2026-12-13: a cozy night lit by fairy lights) --------
#
# A window as a night sky lit by a string of fairy lights: a rounded frame
# with a soft pink glow round its edge (Shell), a few still stars along its
# top and a faint pink light washed down from them (Stars, Glow), the lights
# hung corner to corner in swags (Wire, Bulb*), a ginger cat asleep on the
# main windows' top with its tail hanging between two lights (Cat), its z's
# drifting up (Zz). The numbers below are mirrored by the theme
# (src/Core/ThemesBuiltin.wowlua, Pink Cat's dress).

# Shell.tga: SHELL px square; the frame's edge SHELL_EDGE px in from the
# file's (the glow outside it), each corner SHELL_CORNER px of the 3x3
# slice, the ground's corners rounded RADIUS px, the outline 1.5 px outside
# the frame.
SHELL, SHELL_EDGE, SHELL_CORNER, RADIUS = 64, 16, 30, 12
SHELL_GROUND, SHELL_LINE, LIGHT = ra.c("#1B0D1F", 252), ra.c("#E99AC0"), ra.c("#F3A9CB")

# (asked 2026-12-13, the rest of the UI in the windows' look) the small
# frame (PanelShell: menus, tooltips, the meters, the action bars' dock,
# the NPC dialogue, notifications) and the chat's typing box (FieldShell,
# a darker ground): the same line, rounder for their size, a softer glow.
# Each SMALL px square, its edge SMALL_EDGE px in, its corners SMALL_CORNER
# px of the slice, rounded SMALL_RADIUS px.
SMALL, SMALL_EDGE, SMALL_CORNER, SMALL_RADIUS = 40, 8, 18, 8
FIELD_GROUND = ra.c("#140818", 252)

# (asked 2026-12-14: the world a little through the windows) the windows',
# the notifications' and (2026-12-15) the meters' grounds at GLASS of the
# others' (ShellGlass, PanelShellGlass); their line and glow as solid. The theme's banners (the
# alerts, the level-up card) take the same (ThemesBuiltin: PINKCAT_GLASS).
GLASS = 0.85
GLASS_GROUND = ra.c("#1B0D1F", round(252 * GLASS))

# The action buttons' round corners (ButtonMask: the button's art and its
# cooldown's sweep cut to it; ButtonEdge: its edge, white, tinted by the
# button's state): BUTTON px square, stretched over the button, the corners
# rounded BUTTON_RADIUS px (6 px on a 38 px slot), the edge BUTTON_LINE px.
BUTTON, BUTTON_RADIUS, BUTTON_LINE = 64, 10, 2.5

# A swag's dip below its ends, px; the lights hang at these shares of it.
# SNUG_SAG: the tighter string over a window whose title sits right under
# its top (the world map's long one).
SAG, SNUG_SAG = 8, 3
LIGHTS = (0.2, 0.4, 0.6, 0.8)
WIRE = ra.c("#7A4A6E")
BULBS = {"BulbPink": "#FFB3D6", "BulbCream": "#FFF1C9", "BulbLilac": "#D9B8FF"}


def _over(top, under):
    """`top` (r, g, b, a in 0..1) over `under`."""
    a = top[3] + under[3] * (1 - top[3])
    if a <= 0:
        return (0.0, 0.0, 0.0, 0.0)
    return tuple((top[i] * top[3] + under[i] * under[3] * (1 - top[3])) / a for i in range(3)) + (a,)


def _rgba(px):
    return (round(px[0]), round(px[1]), round(px[2]), round(255 * px[3]))


def _rounded(lo, hi, radius):
    """The signed distance to a square from `lo` to `hi` (px, both ways)
    with `radius` px round corners: below 0 inside."""
    c, half = (lo + hi) / 2, (hi - lo) / 2

    def sdf(x, y):
        qx, qy = abs(x - c) - (half - radius), abs(y - c) - (half - radius)
        out = math.hypot(max(qx, 0), max(qy, 0))
        return out + min(max(qx, qy), 0) - radius

    return sdf


def _shade(size, colour):
    """`size` square rows, each pixel the mean of `colour(x, y)` → (rgb,
    alpha) over 4x4 samples."""
    ss = 4
    rows = []
    for py in range(size):
        row = []
        for px in range(size):
            acc = [0.0, 0.0, 0.0, 0.0]
            for sy in range(ss):
                for sx in range(ss):
                    col, a = colour(px + (sx + 0.5) / ss, py + (sy + 0.5) / ss)
                    for i in range(3):
                        acc[i] += col[i] * a
                    acc[3] += a
            a = acc[3] / (ss * ss)
            row.append((0, 0, 0, 0) if a <= 0 else
                       (round(acc[0] / acc[3]), round(acc[1] / acc[3]), round(acc[2] / acc[3]), round(255 * a)))
        rows.append(row)
    return rows


def _shell(size, edge, radius, ground, glow, sigma):
    """A frame's own frame (a 3x3 slice, `edge` px past the frame's edges):
    the ground with `radius` px round corners, a 1.5 px pink line round it,
    a soft pink glow outside (`glow` its alpha at the line, fading over
    `sigma` px)."""
    sdf = _rounded(edge, size - edge, radius)

    def colour(x, y):
        d = sdf(x, y)
        if d < 0:
            return ground, ground[3] / 255
        if d < 1.5:
            return SHELL_LINE, 1.0
        return LIGHT, glow * math.exp(-0.5 * ((d - 1.5) / sigma) ** 2)

    return _shade(size, colour)


def shell():
    """64x64 (round a window, SHELL_EDGE px past its edges, in place of its
    ground and edge): RADIUS px round corners, the glow over 5 px."""
    return _shell(SHELL, SHELL_EDGE, RADIUS, SHELL_GROUND, 0.25, 5)


def panel_shell():
    """40x40 (round a small frame, SMALL_EDGE px past its edges): rounder
    for its size, a softer glow over 3 px."""
    return _shell(SMALL, SMALL_EDGE, SMALL_RADIUS, SHELL_GROUND, 0.2, 3)


def shell_glass():
    """64x64: Shell's frame round the windows, its ground at GLASS."""
    return _shell(SHELL, SHELL_EDGE, RADIUS, GLASS_GROUND, 0.25, 5)


def panel_shell_glass():
    """40x40: PanelShell's frame round the notifications, its ground at
    GLASS."""
    return _shell(SMALL, SMALL_EDGE, SMALL_RADIUS, GLASS_GROUND, 0.2, 3)


def field_shell():
    """40x40 (round the chat's typing box): as PanelShell on a darker
    ground, the glow fainter."""
    return _shell(SMALL, SMALL_EDGE, SMALL_RADIUS, FIELD_GROUND, 0.14, 3)


WHITE = (255, 255, 255)


def button_mask():
    """64x64 (stretched over an action button, its art cut to it): white
    inside a square with BUTTON_RADIUS px round corners."""
    sdf = _rounded(0, BUTTON, BUTTON_RADIUS)
    return _shade(BUTTON, lambda x, y: (WHITE, 1.0 if sdf(x, y) < 0 else 0.0))


def button_edge():
    """64x64 (stretched over an action button, tinted by its state): a
    BUTTON_LINE px white line just inside the mask's edge."""
    sdf = _rounded(0, BUTTON, BUTTON_RADIUS)
    return _shade(BUTTON, lambda x, y: (WHITE, 1.0 if -BUTTON_LINE <= sdf(x, y) < 0 else 0.0))


def glow():
    """128x128 (stretched over the window's ground): the lights' pink
    washed down from the top's middle, fading out by three quarters down,
    nothing at the sides (the rounded corners stay clear)."""
    rows = []
    for y in range(128):
        row = []
        for x in range(128):
            u, v = (x + 0.5) / 128, (y + 0.5) / 128
            d = math.hypot(u - 0.5, v / 0.75)
            a = 0.2 + (0.06 - 0.2) * d / 0.5 if d < 0.5 else max(0.0, 0.06 * (1 - (d - 0.5) / 0.5))
            edge = ra.clamp(min(u, 1 - u, 1 - v) / 0.05)
            a *= edge * edge * (3 - 2 * edge)
            row.append((LIGHT[0], LIGHT[1], LIGHT[2], round(255 * a)))
        rows.append(row)
    return rows


BRIGHT_APART = 64


def stars():
    """512x80 (repeated along a window's top, in front of its ground): a
    still night sky, small stars thinning out downwards, a few bright
    four-point ones, at least BRIGHT_APART px from each other (also across
    the strip's repeat: three fell together, asked 2026-12-14); none in the
    top 5 px (the rounded corners)."""
    rng = random.Random(7)
    pink, white = ra.c("#FFC8E2"), ra.c("#FFFFFF")
    shapes = []
    for _ in range(64):
        y = 5 + rng.random() ** 1.7 * 65
        x = rng.random() * 512
        a = (0.8 - y / 95) * (0.45 + rng.random() * 0.55)
        r = 0.45 + rng.random() * rng.random() * 0.9
        col = pink if rng.random() < 0.25 else white
        shapes.append(ra.ellipse(x, y, r, r, ra.fade(col, max(0.08, a))))
    bright = []
    while len(bright) < 6:
        x, y, r = 20 + rng.random() * 472, 9 + rng.random() * 25, 2.2 + rng.random() * 1.2
        if any(min(abs(x - bx), 512 - abs(x - bx)) < BRIGHT_APART for bx in bright):
            continue
        bright.append(x)
        shapes.append(ra.ellipse(x, y, r * 1.6, r * 1.6, ra.fade(LIGHT, 0.09)))
        shapes.append(ra.polygon(ra.star(x, y, r, r * 0.16, 4, 0), ra.fade(white, 0.55)))
    return ra.band(512, 80, shapes)


def wire(sag=SAG):
    """256x(2 (sag + 4)) (one swag, drawn its width x (sag + 4) px: 1 px
    above the window's top at its ends, `sag` px lower in its middle)."""
    pts = [(256 * t, 2 * (1 + 4 * sag * t * (1 - t))) for t in (k / 48 for k in range(49))]
    return ra.render(256, 2 * (sag + 4), [ra.stroke(pts, 2.3, WIRE)])


def bulb(hex_):
    """64x64 (drawn 16x16, hung by its cap at (8, 3)): a little light in
    its soft glow, under a plum cap."""
    col = ra.c(hex_)
    k = 4
    return ra.render(64, 64, [
        ra.glow(8 * k, 7 * k, 7.5 * k, col, 0.5, power=1.5),
        ra.ellipse(8 * k, 7.5 * k, 2.6 * k, 3.4 * k, ra.lit(ra.light(col, 0.35), col, 4.5 * k, 10 * k)),
        ra.ellipse(7.2 * k, 6.2 * k, 0.7 * k, 0.9 * k, ra.fade(ra.c("#FFFFFF"), 0.6)),
        ra.polygon(ra.rect(6.4 * k, 2.5 * k, 9.6 * k, 4.7 * k), WIRE),
    ])


# The cat (drawn CAT_W x CAT_H from (6, -27) of a window's top left, in
# the window's px, the first swag's middle at 68; the cat itself in its top
# left 76 x 50, the rest clear): its body and head in its own px, scaled
# 1.1 from (8, -28.7); its tail from inside its rump over the window's
# edge, down between the second and third lights. A square file of
# CAT_FILE px (a power of two: the game's smaller copies of it, smooth
# when it's drawn small; asked 2026-12-14, the cat looked jagged).
CAT_FILE = 256
CAT_W = CAT_H = 80
CAT_K = CAT_FILE / CAT_W
COAT_TOP, COAT_FOOT = ra.c("#E39A78"), ra.c("#A9614F")
STRIPE, TAIL, CREAM = ra.c("#94503F"), ra.c("#BA6E55"), ra.c("#F8DECF")
TAIL_PATH = [((62, -4), (66, -3.6), (69.6, -1.6), (70.2, 1.6)),
             ((70.2, 1.6), (70.8, 6), (70.6, 10), (69.2, 13.4)),
             ((69.2, 13.4), (68.4, 15.2), (67, 15.9), (65.8, 15.6))]


def _win(x, y):
    """A window px (from its top left) in the cat's file px."""
    return ((x - 6) * CAT_K, (y + 27) * CAT_K)


def _own(x, y):
    """The cat's own px in its file px."""
    return _win(8 + 1.1 * x, -28.7 + 1.1 * y)


def _quad(p0, c, p1, n=10):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1]) for t in (k / n for k in range(n + 1))]


def cat_outlines():
    """The body and the head, in the cat's own px."""
    body = [(6, 27)] + ra.bez((6, 27), (6, 17), (15, 12), (27, 12), 14)[1:] + \
        ra.bez((39, 12), (48, 12), (53, 18), (53, 27), 14)
    head = [(8.5, 18), (7.5, 7.5), (12.5, 11.5), (20.5, 11.5), (25.5, 7.5), (24.5, 18)]
    head += [(16.5 + 8.5 * math.cos(a), 18 + 7.5 * math.sin(a)) for a in (math.pi * k / 24 for k in range(1, 24))]
    return body, head


def _clip(shape, polys):
    def fn(x, y, f=shape.fn):
        return f(x, y) if any(mt.inside_polygon(x, y, p) for p in polys) else None
    return ra.Shape(shape.bbox, fn)


def tail_shape(col=TAIL, band=STRIPE, w0=4.8, w1=2.6, ragged=0.0):
    """The tail: tapered `w0` to `w1` px from the rump to its round tip,
    banded with `band` (None: plain); `ragged`, a fluffy tail's tufts (its
    width that much more at their tips)."""
    pts = []
    for seg in TAIL_PATH:
        line = ra.bez(*seg, 16)
        pts += line if not pts else line[1:]
    pts = [_win(x, y) for x, y in pts]
    lens = [0.0]
    for a, b in zip(pts, pts[1:]):
        lens.append(lens[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = lens[-1]
    w0, w1 = w0 * CAT_K, w1 * CAT_K
    k = CAT_K
    banded = ra.mix(col, band, 0.75) if band is not None else col

    def fn(x, y):
        best, at = None, 0.0
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            dx, dy = b[0] - a[0], b[1] - a[1]
            ll = dx * dx + dy * dy or 1
            t = ra.clamp(((x - a[0]) * dx + (y - a[1]) * dy) / ll)
            d = math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)
            if best is None or d < best:
                best, at = d, lens[i] + t * math.sqrt(ll)
        w = (w0 + (w1 - w0) * (at / total) ** 0.8) / 2
        if ragged:
            w *= 1 + ragged * abs(math.sin(at / k * 1.3))
        if best > w:
            return None
        return banded if ((at - total) / k + 3.4) % 4.7 < 1.5 else col
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    m = w0 * (1 + ragged)
    return ra.Shape((min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m), fn)


def _densify(poly, step=0.4):
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return out


def _fluff(poly, centre, amp, period, keep):
    """A fluffy outline: scalloped tufts `amp` px out from `centre`, one
    every `period` px, where keep(x, y) is false (the ears, the bottom)."""
    pts = _densify(poly)
    out, s = [], 0.0
    for i, (x, y) in enumerate(pts):
        if i:
            s += math.hypot(x - pts[i - 1][0], y - pts[i - 1][1])
        if keep(x, y):
            out.append((x, y))
            continue
        dx, dy = x - centre[0], y - centre[1]
        d = math.hypot(dx, dy) or 1
        o = amp * abs(math.sin(math.pi * s / period))
        out.append((x + dx / d * o, y + dy / d * o))
    return out


def _blur(grid, sigma):
    """A Gaussian blur of a grid of numbers (two passes)."""
    r = int(sigma * 3)
    kern = [math.exp(-0.5 * (i / sigma) ** 2) for i in range(-r, r + 1)]
    s = sum(kern)
    kern = [v / s for v in kern]
    h, w = len(grid), len(grid[0])
    tmp = [[sum(kern[j] * row[min(w - 1, max(0, x + j - r))] for j in range(len(kern))) for x in range(w)]
           for row in grid]
    return [[sum(kern[j] * tmp[min(h - 1, max(0, y + j - r))][x] for j in range(len(kern))) for x in range(w)]
            for y in range(h)]


# (asked 2026-12-14: a different cat on each main window, some fluffy) the
# coats: top and foot, the coat's light from its back to its feet; stripe,
# a tabby's stripes (and its tail's bands; tail_band, bands of their own);
# tail, its colour; cream, the muzzle and paws (paw: the paws' own); bib, a
# patch on its chest (bib_col: its colour); mask, a Siamese's dark face;
# patches, (colour, x, y, rx, ry) in the cat's own px, clear of the head
# where they're on the body; ear, the inner ears; eye, the closed eyes;
# fluffy, a tufted outline and a plumed tail.
FLUFFY = {"fluffy": True, "tail_w": (7.2, 5.2), "ragged": 0.18}
COATS = {
    # the twilight ginger (the first cat)
    "Cat": {"top": "#E39A78", "foot": "#A9614F", "stripe": "#94503F", "tail": "#BA6E55", "cream": "#F8DECF"},
    "CatGingerFluffy": dict(FLUFFY, top="#E39A78", foot="#A9614F", tail="#C47A5C", cream="#F8DECF"),
    "CatTuxedo": {"top": "#4E4560", "foot": "#2A2433", "tail": "#3B3349", "cream": "#F6F0F4", "bib": True,
                  "bib_col": "#9C95A8", "eye": "#1A1520", "ear": "#E58DB4"},
    "CatSilver": {"top": "#CFCBDA", "foot": "#8D88A0", "stripe": "#625D78", "tail": "#ABA6BD", "cream": "#F6F4FA"},
    "CatCalico": {"top": "#F7EFEA", "foot": "#CDBDB8", "tail": "#E39A78", "tail_band": "#3E3542", "cream": "#FFFFFF",
                  "patches": [("#E39A78", 30, 14, 7, 4.5), ("#3E3542", 44, 17, 5.5, 4),
                              ("#E39A78", 22.5, 12.5, 4, 3.2), ("#3E3542", 10.5, 12, 3.8, 3.4)]},
    "CatSiamese": {"top": "#F5E6D0", "foot": "#CDB596", "tail": "#6A4B3C", "cream": "#FBF3E8", "mask": "#6A4B3C",
                   "paw": "#6A4B3C", "ear": "#C98DA6", "eye": "#3A2520"},
    # (a soft pale grey, not white: less bright on the dark windows, asked
    # 2026-12-14)
    "CatPersian": dict(FLUFFY, top="#E3DEE5", foot="#A99FAC", tail="#CEC6D0", cream="#F1EDF2", eye="#6A4E58"),
    "CatBlue": dict(FLUFFY, top="#7D81A2", foot="#474A66", tail="#666A8C", cream="#E2E0EE", eye="#28263A"),
    # a Siberian: a brown tabby longhair with a pale ruff (the game menu's)
    "CatSiberian": dict(FLUFFY, top="#B99272", foot="#6F5240", stripe="#5A4134", tail="#9C7A5E", cream="#F4E9DC",
                        bib=True, bib_col="#EADCCB", eye="#3A2820"),
    "CatTortie": dict(FLUFFY, top="#5A3F3C", foot="#2F2224", tail="#6E4A3E", tail_band="#C7794E", cream="#E9C9A8",
                      patches=[("#C7794E", 31.5, 15, 4.5, 3.4), ("#D99A68", 43, 17.5, 4.5, 3.2),
                               ("#C7794E", 13, 12, 3.6, 3)], eye="#1E1416"),
}


def cat(coat=None):
    """256x256 (drawn 80x80 over a main window's top left, the cat in its
    top left 76x50): a cat asleep as
    a loaf in `coat` (COATS; default the twilight ginger: stripes on its
    back and brow, cream muzzle and paws), pink inner ears, blush and nose,
    eyes shut; its tail hanging down; a soft pink glow round it."""
    v = coat or COATS["Cat"]
    c = ra.c
    body, head = cat_outlines()
    if v.get("fluffy"):
        body = _fluff(body, (29.5, 30), 1.1, 2.6, lambda x, y: y > 26.5)
        head = _fluff(head, (16.5, 18), 0.9, 2.2, lambda x, y: y < 12.5)
    bodyf, headf = [_own(*p) for p in body], [_own(*p) for p in head]
    k = CAT_K * 1.1
    top, foot = c(v["top"]), c(v["foot"])
    band = c(v["tail_band"]) if v.get("tail_band") else c(v["stripe"]) if v.get("stripe") else None
    shapes = [tail_shape(c(v["tail"]), band, *v.get("tail_w", (4.8, 2.6)), v.get("ragged", 0.0)),
              ra.polygon(bodyf, ra.lit(top, foot, _own(0, 12)[1], _own(0, 27)[1])),
              ra.polygon(headf, ra.lit(top, foot, _own(0, 7.5)[1], _own(0, 25.5)[1]))]
    marks = [ra.ellipse(*_own(x, y), rx * k, ry * k, c(col)) for col, x, y, rx, ry in v.get("patches", [])]
    if v.get("stripe"):
        stripe = ra.fade(c(v["stripe"]), 0.85)
        marks += [ra.stroke([_own(*p) for p in _quad(a, m, b)], 1.5 * k, stripe) for a, m, b in (
            ((29, 12.3), (27.8, 15.3), (28.8, 18.5)), ((34.5, 12.2), (33.3, 15.6), (34.3, 19.2)),
            ((40, 12.4), (39, 15.6), (40, 19)), ((45.5, 14), (44.7, 16.6), (45.7, 19.4)))]
        marks += [ra.stroke([_own(*a), _own(*b)], 1.0 * k, stripe) for a, b in (
            ((14.6, 11.6), (15.1, 13.8)), ((16.6, 11.3), (16.6, 13.8)), ((18.6, 11.6), (18.1, 13.8)))]
    if v.get("mask"):
        marks.append(ra.ellipse(*_own(16.6, 20.6), 5.2 * k, 3.6 * k, ra.fade(c(v["mask"]), 0.5)))
    cream = c(v["cream"])
    if v.get("bib"):
        marks.append(ra.ellipse(*_own(16.6, 26.5), 6 * k, 3.4 * k, c(v.get("bib_col", v["cream"]))))
    marks.append(ra.ellipse(*_own(16.6, 21.4), 4.2 * k, 2.6 * k, cream))
    paw = c(v.get("paw", v["cream"]))
    marks.append(ra.ellipse(*_own(11.5, 27), 3 * k, 1.8 * k, paw))
    marks.append(ra.ellipse(*_own(18, 27.2), 3 * k, 1.8 * k, paw))
    shapes += [_clip(s, [bodyf, headf]) for s in marks]
    ear = ra.fade(c(v.get("ear", "#F7A9C9")), 0.85)
    shapes.append(ra.polygon([_own(9, 8.8), _own(9.5, 13), _own(12.1, 11.4)], ear))
    shapes.append(ra.polygon([_own(24.6, 8.8), _own(24, 13), _own(21.4, 11.4)], ear))
    eye = c(v.get("eye", "#5E2E2A"))
    for a, m, b in (((11, 18), (12.7, 19.3), (14.4, 18)), ((18.8, 18), (20.5, 19.3), (22.2, 18))):
        shapes.append(ra.stroke([_own(*p) for p in _quad(a, m, b)], 1.0 * k, eye))
    shapes.append(ra.polygon([_own(15.8, 20.4), _own(17.4, 20.4), _own(16.6, 21.3)], c("#E77FA9")))
    blush = ra.fade(c("#F39BC0"), 0.45)
    shapes.append(ra.ellipse(*_own(11, 20.6), 1.4 * k, 0.8 * k, blush))
    shapes.append(ra.ellipse(*_own(22.2, 20.6), 1.4 * k, 0.8 * k, blush))
    art = ra.render(CAT_FILE, CAT_FILE, shapes)
    halo = _blur([[px[3] / 255 for px in row] for row in art], 2.5 * CAT_K)
    out = []
    for row, hrow in zip(art, halo):
        line = []
        for px, g in zip(row, hrow):
            under = (LIGHT[0], LIGHT[1], LIGHT[2], min(1.0, g * 0.8))
            line.append(_rgba(_over((px[0], px[1], px[2], px[3] / 255), under)))
        out.append(line)
    return out


def zz():
    """32x32 (drawn small over the cat, drifting up): a 'z' in the
    lights' pink."""
    return ra.render(32, 32, [ra.stroke([(9, 9), (23, 9), (9, 23), (23, 23)], 4.2, LIGHT)])


DRESS = {
    "Shell": shell,
    "PanelShell": panel_shell,
    "ShellGlass": shell_glass,
    "PanelShellGlass": panel_shell_glass,
    "FieldShell": field_shell,
    "ButtonMask": button_mask,
    "ButtonEdge": button_edge,
    "Glow": glow,
    "Stars": stars,
    "Wire": wire,
    "WireSnug": lambda: wire(SNUG_SAG),
    "BulbPink": lambda: bulb(BULBS["BulbPink"]),
    "BulbCream": lambda: bulb(BULBS["BulbCream"]),
    "BulbLilac": lambda: bulb(BULBS["BulbLilac"]),
    **{name: (lambda coat=coat: cat(coat)) for name, coat in COATS.items()},
    "Zz": zz,
    "Ring": ring,
    "Sparkle": sparkle,
}


TEXTURES = {
    "StarBar": star_health,
    "StarPlate": star_plate,
    "StarPower": star_power,
    "StarLine": star_line,
    "CastBar": cast_bar,
    "PlateBar": plate_bar,
    "BeanBar": bean_bar,
    "SurfacePattern": surface_pattern,
    "TrackPattern": track_pattern,
    "CornerPaw": corner_paw,
    "PawTapped": paw_tapped,
    "Hearts": hearts,
    "Heart": heart_texture,
    "RoleTank": role("tank"),
    "RoleHealer": role("healer"),
    "RoleDamage": role("damage"),
    "Claws": claws,
    "CircleDots": circle_dots,
}


# --- files ------------------------------------------------------------------

def glyph_pixels(name):
    return mt.stroke_alpha(mt.path_polylines(CAT[name]), 1.9)


def read_tga(path):
    with open(path, "rb") as fh:
        data = fh.read()
    idlen, _, kind = data[0], data[1], data[2]
    w, h = struct.unpack("<HH", data[12:16])
    bpp, desc = data[16], data[17]
    assert kind == 2 and bpp == 32, path
    px = data[18 + idlen:]
    rows = [px[y * w * 4:(y + 1) * w * 4] for y in range(h)]
    if not desc & 0x20:
        rows.reverse()
    return w, h, [[(r[x * 4 + 2], r[x * 4 + 1], r[x * 4], r[x * 4 + 3]) for x in range(w)] for r in rows]


def write_png(path, w, h, rows):
    raw = b"".join(b"\x00" + bytes(c for px in row for c in px) for row in rows)

    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def resample(alpha, n):
    """An n x n area average of a square alpha grid."""
    size = len(alpha)
    k = size / n
    out = []
    for oy in range(n):
        row = []
        for ox in range(n):
            x0, x1, y0, y1 = ox * k, (ox + 1) * k, oy * k, (oy + 1) * k
            acc = 0.0
            for y in range(int(y0), min(size, math.ceil(y1))):
                wy = min(y + 1, y1) - max(y, y0)
                for x in range(int(x0), min(size, math.ceil(x1))):
                    wx = min(x + 1, x1) - max(x, x0)
                    acc += alpha[y][x] * wx * wy
            row.append(acc / (k * k))
        out.append(row)
    return out


def preview(path, names=None):
    """Each glyph's row: SuuUI's and the cat's at 64, then 24 and 16 px
    (each pixel drawn 3x3), on the theme's surface in ink and gilt."""
    bg, ink, pink = (0x19, 0x0D, 0x1B), (0xFF, 0xF4, 0xE8), (0xE4, 0x8D, 0xBA)
    names = names or sorted(CAT)
    cell = 64 + 8
    cols = [64, 64, 72, 72, 48, 48]
    width = 8 + sum(c + 8 for c in cols) + 8
    height = 8 + len(names) * (cell + 8)
    canvas = [[bg] * width for _ in range(height)]

    def blit(alpha, ox, oy, zoom, color):
        for y, row in enumerate(alpha):
            for x, a in enumerate(row):
                a = a / 255
                c = tuple(round(color[i] * a + bg[i] * (1 - a)) for i in range(3))
                for zy in range(zoom):
                    for zx in range(zoom):
                        canvas[oy + y * zoom + zy][ox + x * zoom + zx] = c

    for i, name in enumerate(names):
        oy = 8 + i * (cell + 8)
        w, h, own = read_tga(os.path.join(GLYPH_DIR, name + ".tga"))
        own_a = [[p[3] for p in row] for row in own]
        fn = glyph_pixels(name)
        cat_a = [[fn(x, y)[3] for x in range(64)] for y in range(64)]
        x = 8
        blit(own_a, x, oy, 1, ink); x += 72
        blit(cat_a, x, oy, 1, pink); x += 72
        blit(resample(own_a, 24), x, oy, 3, ink); x += 80
        blit(resample(cat_a, 24), x, oy, 3, pink); x += 80
        blit(resample(own_a, 16), x, oy, 3, ink); x += 56
        blit(resample(cat_a, 16), x, oy, 3, pink)
    write_png(path, width, height, canvas)
    print("wrote", path)


def dress_sheet(path):
    """The dress's art side by side on the theme's surface, at 2x (the ring
    at 1x)."""
    ground = (0x19, 0x0D, 0x1B)
    items = [make() for make in DRESS.values()]
    pad = 12
    placed, x, height = [], pad, 0
    for rows in items:
        h, w = len(rows), len(rows[0])
        zoom = 1 if w > 128 else 2
        placed.append((x, zoom, rows))
        x += w * zoom + pad
        height = max(height, h * zoom)
    width, height = x, height + 2 * pad
    canvas = [[ground] * width for _ in range(height)]
    for ox, zoom, rows in placed:
        for yy, row in enumerate(rows):
            for xx, px in enumerate(row):
                t = px[3] / 255
                col = tuple(round(px[i] * t + ground[i] * (1 - t)) for i in range(3))
                for zy in range(zoom):
                    for zx in range(zoom):
                        canvas[pad + yy * zoom + zy][ox + xx * zoom + zx] = col
    write_png(path, width, height, canvas)
    print("wrote", path)


def main():
    args = sys.argv[1:]
    if args[:1] == ["--preview"]:
        preview(args[1], args[2:])
        return
    if args[:1] == ["--palette"]:
        plum = [v / 255 for v in ra.c(PLUM)[:3]]
        for token, hexc in BAR_COLOURS:
            out = bar_colour(hexc)
            if token in POWERS:
                rgb = [v / 255 for v in ra.c(out)[:3]]
                out = "#" + "".join(f"{round(255 * (p + (v - p) * DEPTH)):02X}" for v, p in zip(rgb, plum))
            print(f'        ["{token}"] = "{out}",')
        return
    if args[:1] == ["--dress"]:
        dress_sheet(args[1])
        return
    only = set(args)
    os.makedirs(os.path.join(OUT, "Glyphs"), exist_ok=True)
    for name in CAT:
        if only and name not in only:
            continue
        path = os.path.join(OUT, "Glyphs", name + ".tga")
        mt.write_tga(path, 64, 64, glyph_pixels(name))
        print("wrote", os.path.relpath(path, ROOT))
    for name, make in TEXTURES.items():
        if only and name not in only:
            continue
        w, h, pixel = make()
        path = os.path.join(OUT, name + ".tga")
        mt.write_tga(path, w, h, pixel)
        print("wrote", os.path.relpath(path, ROOT))
    for name, make in DRESS.items():
        if only and name not in only:
            continue
        rows = make()
        path = os.path.join(OUT, name + ".tga")
        write_rgba_tga(path, rows)
        print("wrote", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
