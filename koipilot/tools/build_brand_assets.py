#!/usr/bin/env python3
"""Build every KoiPilot brand asset from one geometric definition.

The mark: a koi seen from above, swimming up through a red sun.

  * The red disc is the rising sun of the original sun-and-bar badge that Nissan inherited
    from Datsun. That badge illustrated the founder's motto, "Shisei tenjitsu o tsuranuku":
    a strong belief pierces even the sun. Here the koi does the piercing.
  * A koi from above has the outline of a navigation arrow, which is the "pilot" half of the name.
  * White, red and black are the colours of a Tancho koi and of the Japanese flag.

Nothing here copies Nissan artwork: no ring-and-bar, no Nissan lettering, no Nissan typeface.

Everything is drawn with maths (tapered strokes fitted with cubic beziers), so the same
segments are written to the SVG masters and rasterised for the PNG/ICO files. Needs Pillow.

  python3 koipilot/tools/build_brand_assets.py                 # rewrite the assets in the repo
  python3 koipilot/tools/build_brand_assets.py --dest /tmp/x   # write the same tree somewhere else
  python3 koipilot/tools/build_brand_assets.py --list          # show what would be written
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------------------------
# Palette (named after the koi-keeping terms for each colour)
# ---------------------------------------------------------------------------------------------
HI = (218, 18, 48)         # #DA1230  red markings: the sun
SHIROJI = (255, 255, 255)  # #FFFFFF  white ground: the koi on dark
SUMI = (13, 14, 17)        # #0D0E11  ink black: backgrounds, the koi on light
WASHI = (246, 244, 239)    # #F6F4EF  paper: light backgrounds
GIN = (174, 180, 190)      # #AEB4BE  silver: secondary lettering on dark
NEZU = (90, 96, 106)       # #5A606A  graphite: secondary lettering on light
BLACK = (0, 0, 0)

BRAND_DIR = "koipilot/assets/brand"
WEB_DIR = "koipilot/system/the_koi_stream/assets/images"


# ---------------------------------------------------------------------------------------------
# Small vector toolkit: dense outlines -> fitted cubic beziers -> SVG path data / raster masks
# ---------------------------------------------------------------------------------------------
def _unit(dx, dy):
  ln = math.hypot(dx, dy) or 1.0
  return dx / ln, dy / ln


def _turn(a, b, c):
  ux, uy = _unit(b[0] - a[0], b[1] - a[1])
  vx, vy = _unit(c[0] - b[0], c[1] - b[1])
  return math.degrees(math.acos(max(-1.0, min(1.0, ux * vx + uy * vy))))


def stroke_outline(center, width, ts):
  """Dense closed outline of a variable-width stroke. center(t) -> (x, y), width(t) -> half width."""
  left, right = [], []
  eps = (ts[-1] - ts[0]) * 1e-4
  for t in ts:
    ax, ay = center(max(ts[0], t - eps))
    bx, by = center(min(ts[-1], t + eps))
    tx, ty = _unit(bx - ax, by - ay)
    x, y = center(t)
    w = width(t)
    left.append((x - ty * w, y + tx * w))
    right.append((x + ty * w, y - tx * w))
  out = []
  for p in left + right[::-1]:
    if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-6:
      out.append(p)
  if math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 1e-6:
    out.pop()
  return out


def fit_closed(pts, corner_deg=28.0, knot_turn=16.0):
  """Fit a dense closed polyline with cubic beziers: [('M', p), ('C', c1, c2, p) | ('L', p), ..., ('Z',)].

  Sharp turns stay corners. Smooth runs get knots wherever the outline has turned `knot_turn`
  degrees, with handle lengths that reproduce circular arcs exactly.
  """
  n = len(pts)
  perimeter = sum(math.hypot(pts[(i + 1) % n][0] - pts[i][0], pts[(i + 1) % n][1] - pts[i][1]) for i in range(n))
  knot_len = perimeter / 14.0
  corner = [_turn(pts[i - 1], pts[i], pts[(i + 1) % n]) > corner_deg for i in range(n)]
  start = next((i for i in range(n) if corner[i]), 0)
  order = [(start + k) % n for k in range(n)]

  knots = [order[0]]
  acc_turn = acc_len = 0.0
  for k in range(1, n):
    prev, cur = order[k - 1], order[k]
    acc_len += math.hypot(pts[cur][0] - pts[prev][0], pts[cur][1] - pts[prev][1])
    if k >= 2:
      acc_turn += _turn(pts[order[k - 2]], pts[prev], pts[cur])
    if corner[cur] or acc_turn >= knot_turn or acc_len >= knot_len:
      knots.append(cur)
      acc_turn = acc_len = 0.0

  def tangent(i, side):
    if corner[i]:
      j = (i + side) % n
      return _unit(pts[j][0] - pts[i][0], pts[j][1] - pts[i][1]) if side > 0 else _unit(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1])
    a, b = pts[(i - 1) % n], pts[(i + 1) % n]
    return _unit(b[0] - a[0], b[1] - a[1])

  segs = [('M', pts[knots[0]])]
  for k in range(len(knots)):
    ia, ib = knots[k], knots[(k + 1) % len(knots)]
    a, b = pts[ia], pts[ib]
    if (ib - ia) % n <= 1:
      segs.append(('L', b))
      continue
    ta, tb = tangent(ia, +1), tangent(ib, -1)
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    phi = math.acos(max(-1.0, min(1.0, ta[0] * tb[0] + ta[1] * tb[1])))
    h = d / 3.0 if phi < 1e-4 else (4.0 / 3.0) * math.tan(phi / 4.0) * d / (2.0 * math.sin(phi / 2.0))
    segs.append(('C', (a[0] + ta[0] * h, a[1] + ta[1] * h), (b[0] - tb[0] * h, b[1] - tb[1] * h), b))
  segs.append(('Z',))
  return segs


def poly_path(pts):
  return [('M', pts[0])] + [('L', p) for p in pts[1:]] + [('Z',)]


def circle_path(cx, cy, r):
  k = 0.5522847498 * r
  return [('M', (cx + r, cy)),
          ('C', (cx + r, cy + k), (cx + k, cy + r), (cx, cy + r)),
          ('C', (cx - k, cy + r), (cx - r, cy + k), (cx - r, cy)),
          ('C', (cx - r, cy - k), (cx - k, cy - r), (cx, cy - r)),
          ('C', (cx + k, cy - r), (cx + r, cy - k), (cx + r, cy)),
          ('Z',)]


def flatten(segs, scale=1.0):
  """Polyline through the path. `scale` is pixels per unit, so curves get more points when drawn large."""
  pts, cur = [], None
  for s in segs:
    if s[0] in ('M', 'L'):
      cur = s[1]
      pts.append(cur)
    elif s[0] == 'C':
      p0, p1, p2, p3 = cur, s[1], s[2], s[3]
      span = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) + math.hypot(p2[0] - p1[0], p2[1] - p1[1]) + math.hypot(p3[0] - p2[0], p3[1] - p2[1])
      steps = max(4, min(400, int(span * scale / 2.0) + 1))
      for i in range(1, steps + 1):
        t = i / steps
        mt = 1 - t
        pts.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                    mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]))
      cur = p3
  return pts


def _area(segs):
  pts = flatten(segs)
  return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2.0


def _reverse(segs):
  start = cur = segs[0][1]
  items = []
  for s in segs[1:]:
    if s[0] == 'L':
      items.append(('L', cur, s[1]))
      cur = s[1]
    elif s[0] == 'C':
      items.append(('C', cur, s[1], s[2], s[3]))
      cur = s[3]
  if math.hypot(cur[0] - start[0], cur[1] - start[1]) > 1e-9:
    items.append(('L', cur, start))
  out = [('M', start)]
  for it in reversed(items):
    out.append(('L', it[1]) if it[0] == 'L' else ('C', it[3], it[2], it[1]))
  out.append(('Z',))
  return out


def _wind(segs, positive):
  return segs if (_area(segs) > 0) == positive else _reverse(segs)


class Shape:
  """One flat colour: the union of `outers` minus `holes`.

  Outers are wound one way and holes the other, so a plain SVG path with the default
  non-zero fill rule draws exactly what the rasteriser draws.
  """

  def __init__(self, fill, outers, holes=()):
    self.fill = fill
    self.outers = [_wind(o, True) for o in outers]
    self.holes = [_wind(h, False) for h in holes]

  def moved(self, scale=1.0, dx=0.0, dy=0.0):
    def mv(segs):
      return [s if s[0] == 'Z' else (s[0],) + tuple((p[0] * scale + dx, p[1] * scale + dy) for p in s[1:]) for s in segs]
    return Shape(self.fill, [mv(o) for o in self.outers], [mv(h) for h in self.holes])

  def bounds(self):
    pts = [p for o in self.outers for p in flatten(o)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def moved(shapes, scale=1.0, dx=0.0, dy=0.0):
  return [s.moved(scale, dx, dy) for s in shapes]


def bounds(shapes):
  b = [s.bounds() for s in shapes]
  return min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b)


class Art:
  """Shapes laid out in a w x h box with the origin at its top-left corner."""

  def __init__(self, shapes, w, h):
    self.shapes, self.w, self.h = shapes, w, h

  def fitted(self, width=None, height=None):
    scale = width / self.w if width is not None else height / self.h
    return Art(moved(self.shapes, scale), self.w * scale, self.h * scale)


def _num(v):
  s = f"{v:.2f}".rstrip('0').rstrip('.')
  return '0' if s in ('-0', '') else s


def _hex(c):
  return "#%02X%02X%02X" % tuple(c)


def _path_d(segs):
  out = []
  for s in segs:
    if s[0] == 'M':
      out.append(f"M{_num(s[1][0])} {_num(s[1][1])}")
    elif s[0] == 'L':
      out.append(f"L{_num(s[1][0])} {_num(s[1][1])}")
    elif s[0] == 'C':
      out.append("C" + " ".join(f"{_num(p[0])} {_num(p[1])}" for p in s[1:]))
    else:
      out.append("Z")
  return "".join(out)


def svg(art, title, bg=None, radius=0.0):
  w, h = _num(art.w), _num(art.h)
  lines = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">',
           f'<title>{title}</title>']
  if bg is not None:
    rx = f' rx="{_num(radius)}"' if radius else ''
    lines.append(f'<rect width="{w}" height="{h}"{rx} fill="{_hex(bg)}"/>')
  for s in art.shapes:
    d = "".join(_path_d(p) for p in s.outers + s.holes)
    lines.append(f'<path fill="{_hex(s.fill)}" d="{d}"/>')
  lines.append('</svg>')
  return "\n".join(lines) + "\n"


def raster(art, bg=None, radius=0.0, ss=4):
  """RGBA image of `art` at one pixel per unit, antialiased by supersampling the coverage masks."""
  w, h = int(round(art.w)), int(round(art.h))
  big = (w * ss, h * ss)
  img = Image.new('RGBA', (w, h), (0, 0, 0, 0))

  def lay(mask, colour):
    nonlocal img
    layer = Image.new('RGBA', (w, h), tuple(colour) + (255,))
    layer.putalpha(mask.resize((w, h), Image.BOX))
    img = Image.alpha_composite(img, layer)

  if bg is not None:
    mask = Image.new('L', big, 0)
    if radius:
      ImageDraw.Draw(mask).rounded_rectangle([0, 0, big[0] - 1, big[1] - 1], radius=radius * ss, fill=255)
    else:
      mask.paste(255, (0, 0, big[0], big[1]))
    lay(mask, bg)
  for s in art.shapes:
    mask = Image.new('L', big, 0)
    draw = ImageDraw.Draw(mask)
    for o in s.outers:
      draw.polygon([(x * ss, y * ss) for x, y in flatten(o, ss)], fill=255)
    for hole in s.holes:
      draw.polygon([(x * ss, y * ss) for x, y in flatten(hole, ss)], fill=0)
    lay(mask, s.fill)
  return img


# ---------------------------------------------------------------------------------------------
# The koi: every part is a tapered stroke
# ---------------------------------------------------------------------------------------------
SUN_R = 96.0

KOI = dict(
  length=175.0,                      # nose to the base of the tail
  head=37.0, nose=2.05,              # head length, and how blunt the nose is (2 = ellipse)
  w_head=18.5, w_body=23.0, widest=64.0, w_tail=5.5, taper=1.25,
  eyes=True, eye_at=15.0, eye_out=12.6, eye_r=2.6,
  fin_at=52.0, fin_len=50.0, fin_w=10.0, fin_a0=50.0, fin_a1=30.0, fin_inset=6.0, fin_q=0.95, fin_b0=0.06,
  pelvic=True, pelvic_at=118.0, pelvic_len=19.0, pelvic_w=5.0, pelvic_a0=60.0, pelvic_a1=32.0,
  tail_len=74.0, tail_w=16.0, tail_a0=8.0, tail_a1=33.0, tail_q=0.75, tail_b0=0.05, tail_overlap=12.0,
)

# Under about 40 px the koi is redrawn heavier, with the fins swept right back. Fins that stand
# out sideways turn into a plus sign at favicon size; swept fins keep it a koi (or an arrow).
KOI_SMALL = dict(
  KOI, w_head=24.0, w_body=29.0, widest=60.0, w_tail=9.0, taper=1.1, head=40.0, eyes=False, pelvic=False,
  fin_at=40.0, fin_len=64.0, fin_w=16.5, fin_a0=30.0, fin_a1=8.0, fin_inset=12.0, fin_q=0.75, fin_b0=0.12,
  tail_len=64.0, tail_w=20.5, tail_a1=40.0, tail_b0=0.08,
)


def _eased(n):
  """Samples in 0..1 that bunch up toward 1, where the rounded tips are."""
  return [math.sin(math.pi / 2 * i / n) for i in range(n + 1)]


def koi(fill, p=KOI, spot=None):
  """The koi, nose up, centred on the origin. `spot` adds a Tancho crown mark in that colour."""
  length, head = p['length'], p['head']

  def half_width(s):
    if s <= head:
      return p['w_head'] * max(0.0, 1 - abs((head - s) / head) ** p['nose']) ** (1 / p['nose'])
    if s <= p['widest']:
      x = (s - head) / (p['widest'] - head)
      return p['w_head'] + (p['w_body'] - p['w_head']) * (3 * x * x - 2 * x ** 3)
    x = (s - p['widest']) / (length - p['widest'])
    return p['w_tail'] + (p['w_body'] - p['w_tail']) * (1 - x ** p['taper'])

  def fin(s, out, side, size, a0, a1, w, q, b0):
    """A leaf that leaves the body at angle a0 and settles to a1 (degrees off the spine), with a rounded tip.

    b0 sets how narrow the base is: lower values start thinner and put the widest point nearer the tip.
    """
    a0, a1 = math.radians(a0), math.radians(a1)
    p1 = (side * 0.5 * size * math.sin(a0), 0.5 * size * math.cos(a0))
    p2 = (p1[0] + side * 0.5 * size * math.sin(a1), p1[1] + 0.5 * size * math.cos(a1))
    return stroke_outline(lambda t: (side * out + 2 * (1 - t) * t * p1[0] + t * t * p2[0], s + 2 * (1 - t) * t * p1[1] + t * t * p2[1]),
                          lambda t: w * math.sin(math.pi * (b0 + 0.68 * t)) ** q * math.sqrt(max(0.0, 1 - t ** 5)),
                          _eased(70))

  spine = [head * (1 - math.cos(math.pi / 2 * i / 40) ** (2 / p['nose'])) for i in range(41)]
  while spine[-1] < length:
    spine.append(min(spine[-1] + 2.5, length))
  outers = [fit_closed(stroke_outline(lambda s: (0.0, s), half_width, spine))]
  for side in (1, -1):
    outers.append(fit_closed(fin(p['fin_at'], half_width(p['fin_at']) - p['fin_inset'], side, p['fin_len'], p['fin_a0'], p['fin_a1'], p['fin_w'], p['fin_q'], p['fin_b0'])))
    if p['pelvic']:
      outers.append(fit_closed(fin(p['pelvic_at'], half_width(p['pelvic_at']) - 3.5, side, p['pelvic_len'], p['pelvic_a0'], p['pelvic_a1'], p['pelvic_w'], 0.7, 0.12)))
    outers.append(fit_closed(fin(length - p['tail_overlap'], 0.0, side, p['tail_len'], p['tail_a0'], p['tail_a1'], p['tail_w'], p['tail_q'], p['tail_b0'])))
  holes = [circle_path(side * p['eye_out'], p['eye_at'], p['eye_r']) for side in (1, -1)] if p['eyes'] else []
  crown = (0.0, 31.0, 10.5)
  if spot is not None and spot is False:   # False: cut the crown mark out instead of painting it
    holes.append(circle_path(*crown))

  shapes = [Shape(fill, outers, holes)]
  if spot:
    shapes.append(Shape(spot, [circle_path(*crown)]))
  _, top, _, bottom = bounds(shapes[:1])
  return moved(shapes, 1.0, 0.0, -(top + bottom) / 2.0)


def emblem_shapes(koi_fill, small=False):
  """Sun and koi around the origin: the sun is SUN_R, the koi runs past it top and bottom."""
  return [Shape(HI, [circle_path(0.0, 0.0, SUN_R)])] + koi(koi_fill, KOI_SMALL if small else KOI)


def _koi_half_height(small=False):
  _, top, _, bottom = bounds(koi(SUMI, KOI_SMALL if small else KOI))
  return (bottom - top) / 2.0


def emblem(koi_fill, size=256.0, small=False, fill_ratio=0.92):
  """The emblem centred in a square. `fill_ratio` is the share of the height the koi takes."""
  scale = size * fill_ratio / (2 * _koi_half_height(small))
  return Art(moved(emblem_shapes(koi_fill, small), scale, size / 2, size / 2), size, size)


def glyph(fill=BLACK, size=256.0):
  """One-colour koi with the crown mark cut out, for places that allow a single flat colour."""
  scale = size * 0.92 / (2 * _koi_half_height())
  return Art(moved(koi(fill, KOI, spot=False), scale, size / 2, size / 2), size, size)


# ---------------------------------------------------------------------------------------------
# Lettering: custom geometric capitals, cap height 100
# ---------------------------------------------------------------------------------------------
CAP = 100.0
STEM = 15.0
PAIR_GAPS = {('K', 'O'): 15, ('O', 'I'): 21, ('I', 'P'): 27, ('P', 'I'): 20, ('I', 'L'): 27, ('L', 'O'): 12, ('O', 'T'): 13}


def _letter(ch):
  """(outers, holes, advance) for one capital."""
  s, bar, diag = STEM, STEM * 0.92, STEM * 0.96
  if ch == 'I':
    return [poly_path([(0, 0), (s, 0), (s, CAP), (0, CAP)])], [], s
  if ch == 'L':
    w = 52.25
    return [poly_path([(0, 0), (s, 0), (s, CAP - bar), (w, CAP - bar), (w, CAP), (0, CAP)])], [], w
  if ch == 'T':
    w = 64.25
    x0 = (w - s) / 2
    return [poly_path([(0, 0), (w, 0), (w, bar), (x0 + s, bar), (x0 + s, CAP), (x0, CAP), (x0, bar), (0, bar)])], [], w
  if ch == 'O':
    r = CAP / 2 + 1.2                    # round letters overshoot the cap height slightly
    return [circle_path(r, CAP / 2, r)], [circle_path(r, CAP / 2, r - s * 0.985)], 2 * r
  if ch == 'P':
    bowl, k = 57.0, 0.5522847498
    ro, xs = bowl / 2, s + 13.0
    ri, rix = ro - bar, ro - s * 0.98
    outer = [('M', (0, 0)), ('L', (xs, 0)),
             ('C', (xs + ro * k, 0), (xs + ro, ro - ro * k), (xs + ro, ro)),
             ('C', (xs + ro, ro + ro * k), (xs + ro * k, bowl), (xs, bowl)),
             ('L', (s, bowl)), ('L', (s, CAP)), ('L', (0, CAP)), ('Z',)]
    inner = [('M', (s, bar)), ('L', (xs, bar)),
             ('C', (xs + rix * k, bar), (xs + rix, ro - ri * k), (xs + rix, ro)),
             ('C', (xs + rix, ro + ri * k), (xs + rix * k, bowl - bar), (xs, bowl - bar)),
             ('L', (s, bowl - bar)), ('Z',)]
    return [outer], [inner], xs + ro
  if ch == 'K':
    w, join, leg_from = 71.0, 47.0, 50.0
    top_r = w - 4.0
    top_l = top_r - 18.0
    for _ in range(8):                   # width of the flat terminal that gives the wanted stroke weight
      top_l = top_r - diag / (join / math.hypot(s - top_l, join))
    dx, dy = s - top_l, join
    arm = poly_path([(top_l, 0), (top_r, 0), (s, dy * (s - top_r) / dx), (s, join)])
    xs = top_r + dx * leg_from / dy      # where the leg leaves the underside of the arm
    bot_l = w - 18.0
    for _ in range(8):
      bot_l = w - diag / ((CAP - leg_from) / math.hypot(bot_l - xs, CAP - leg_from))
    ldx, ldy = bot_l - xs, CAP - leg_from
    leg = poly_path([(xs - ldx * 0.22, leg_from - ldy * 0.22), (w - ldx * 1.22, CAP - ldy * 1.22), (w, CAP), (bot_l, CAP)])
    return [poly_path([(0, 0), (s, 0), (s, CAP), (0, CAP)]), arm, leg], [], w
  raise ValueError(ch)


def wordmark(main, second=None, sun=False):
  """KOIPILOT. `second` colours PILOT; `sun` swaps the first O for a solid red disc."""
  text = "KOIPILOT"
  shapes, x = [], 0.0
  top = 1.2                              # room for the overshoot of the round letters
  for i, ch in enumerate(text):
    outers, holes, adv = _letter(ch)
    if sun and i == 1:
      shape = Shape(HI, outers)          # the O without its counter: the sun
    else:
      shape = Shape(second if (second and i >= 3) else main, outers, holes)
    shapes.append(shape.moved(1.0, x, top))
    x += adv + (PAIR_GAPS[(ch, text[i + 1])] if i < len(text) - 1 else 0)
  return Art(shapes, x, CAP + 2 * top)


# ---------------------------------------------------------------------------------------------
# Compositions
# ---------------------------------------------------------------------------------------------
def _emblem_box(koi_fill, height):
  """Emblem cropped to its own extent (sun width, koi height), scaled to `height`."""
  half_h = _koi_half_height()
  scale = height / (2 * half_h)
  return Art(moved(emblem_shapes(koi_fill), scale, SUN_R * scale, half_h * scale), 2 * SUN_R * scale, height)


def lockup(on_dark=True):
  """Emblem left, wordmark right, centred on the sun."""
  ink, second = (SHIROJI, GIN) if on_dark else (SUMI, NEZU)
  em = _emblem_box(ink, 2.05 * CAP)
  wm = wordmark(ink, second)
  gap = 0.46 * CAP
  return Art(em.shapes + moved(wm.shapes, 1.0, em.w + gap, (em.h - wm.h) / 2), em.w + gap + wm.w, em.h)


def stacked(on_dark=True):
  """Emblem above, wordmark below."""
  ink, second = (SHIROJI, GIN) if on_dark else (SUMI, NEZU)
  wm = wordmark(ink, second)
  em = _emblem_box(ink, 3.2 * CAP)
  gap = 0.62 * CAP
  return Art(moved(em.shapes, 1.0, (wm.w - em.w) / 2, 0.0) + moved(wm.shapes, 1.0, 0.0, em.h + gap), wm.w, em.h + gap + wm.h)


def icon(size, small=False):
  """Emblem on an ink tile. The koi stays inside the middle 80% so launchers can mask the corners."""
  return emblem(SHIROJI, size, small=small, fill_ratio=0.86 if small else 0.76)


ICON_RADIUS = 0.223   # corner radius of the tile as a share of its side


def boot_splash():
  """What the device shows while it boots: 2160x1080 upright, stored turned a quarter clockwise."""
  art = stacked(on_dark=True).fitted(width=760)
  canvas = Image.new('RGBA', (2160, 1080), BLACK + (255,))
  logo = raster(art)
  canvas.alpha_composite(logo, ((2160 - logo.width) // 2, (1080 - logo.height) // 2))
  return canvas.transpose(Image.ROTATE_270)


SPINNER = 848          # canvas of both spinner layers, as the UI expects


def spinner_emblem():
  em = emblem(SHIROJI, 600.0)
  return Art(moved(em.shapes, 1.0, (SPINNER - 600) / 2, (SPINNER - 600) / 2), SPINNER, SPINNER)


def spinner_track():
  """The arc that turns around the emblem: a thin tail swelling to a round head, clockwise."""
  c, r, full = SPINNER / 2, 410.0, 15.0
  a0, a_full, a1 = math.radians(232), math.radians(400), math.radians(488)

  def centre(a):
    return (c + r * math.sin(a), c - r * math.cos(a))

  def half_width(a):
    return 1.5 + (full - 1.5) * min(1.0, (a - a0) / (a_full - a0))

  angles = [a0 + (a1 - a0) * i / 300 for i in range(301)]
  head = centre(a1)
  return Art([Shape(SHIROJI, [fit_closed(stroke_outline(centre, half_width, angles)), circle_path(head[0], head[1], full)])], SPINNER, SPINNER)


def brand_sheet():
  """One picture of the whole kit, for the brand README: dark half left, light half right."""
  w, h = 1600, 900
  sheet = Image.new('RGBA', (w, h), SUMI + (255,))
  sheet.alpha_composite(Image.new('RGBA', (w // 2, h), WASHI + (255,)), (w // 2, 0))

  def put(art, cx, cy, **kw):
    im = raster(art, **kw)
    sheet.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

  put(lockup(True).fitted(width=580), 400, 215)
  put(stacked(True).fitted(width=300), 220, 610)
  put(wordmark(SHIROJI, sun=True).fitted(width=340), 590, 610)
  put(lockup(False).fitted(width=580), 1200, 215)
  put(icon(200.0), 1000, 610, bg=SUMI, radius=200 * ICON_RADIUS)
  put(emblem(SUMI, 230.0), 1230, 610)
  put(emblem(SHIROJI, 96.0, small=True, fill_ratio=0.86), 1450, 560, bg=SUMI, radius=96 * ICON_RADIUS)
  put(emblem(SHIROJI, 32.0, small=True, fill_ratio=0.86), 1418, 668, bg=SUMI, radius=32 * ICON_RADIUS, ss=8)
  put(emblem(SHIROJI, 16.0, small=True, fill_ratio=0.86), 1466, 668, bg=SUMI, radius=16 * ICON_RADIUS, ss=8)
  return sheet


# ---------------------------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------------------------
def build():
  """{repo-relative path: bytes | PIL image} for every generated file."""
  out = {}

  def text(path, body):
    out[path] = body.encode()

  # Masters
  text(f"{BRAND_DIR}/koipilot_emblem_on_dark.svg", svg(emblem(SHIROJI), "KoiPilot"))
  text(f"{BRAND_DIR}/koipilot_emblem_on_light.svg", svg(emblem(SUMI), "KoiPilot"))
  text(f"{BRAND_DIR}/koipilot_glyph.svg", svg(glyph(), "KoiPilot"))
  text(f"{BRAND_DIR}/koipilot_icon.svg", svg(icon(512.0), "KoiPilot", bg=SUMI, radius=512 * ICON_RADIUS))
  text(f"{BRAND_DIR}/koipilot_lockup_on_dark.svg", svg(lockup(True), "KoiPilot"))
  text(f"{BRAND_DIR}/koipilot_lockup_on_light.svg", svg(lockup(False), "KoiPilot"))
  text(f"{BRAND_DIR}/koipilot_lockup_stacked_on_dark.svg", svg(stacked(True), "KoiPilot"))
  text(f"{BRAND_DIR}/koipilot_lockup_stacked_on_light.svg", svg(stacked(False), "KoiPilot"))
  text(f"{BRAND_DIR}/koipilot_wordmark_on_dark.svg", svg(wordmark(SHIROJI, sun=True), "KoiPilot"))
  text(f"{BRAND_DIR}/koipilot_wordmark_on_light.svg", svg(wordmark(SUMI, sun=True), "KoiPilot"))
  out[f"{BRAND_DIR}/koipilot_brand_sheet.png"] = brand_sheet().convert('RGB')

  # Device: boot screen, loading spinner, settings icon
  out["koipilot/assets/other_images/koipilot_boot_logo.png"] = boot_splash()
  out["selfdrive/assets/img_spinner_comma.png"] = raster(spinner_emblem())
  out["selfdrive/assets/img_spinner_track.png"] = raster(spinner_track())
  out["koipilot/assets/toggle_icons/icon_koi.png"] = raster(emblem(SHIROJI, 200.0))

  # The Koi Stream: sidebar logo, favicons, home-screen icons
  def tile(size, rounded, small=False):
    return raster(icon(float(size), small), bg=SUMI, radius=size * ICON_RADIUS if rounded else 0.0, ss=8 if size <= 64 else 4)

  out[f"{WEB_DIR}/main_logo.png"] = tile(1024, True)
  out[f"{WEB_DIR}/apple-touch-icon.png"] = tile(180, False).convert('RGB')
  out[f"{WEB_DIR}/android-chrome-192x192.png"] = tile(192, False).convert('RGB')
  out[f"{WEB_DIR}/android-chrome-512x512.png"] = tile(512, False).convert('RGB')
  out[f"{WEB_DIR}/favicon-16x16.png"] = tile(16, True, small=True)
  out[f"{WEB_DIR}/favicon-32x32.png"] = tile(32, True, small=True)
  out[f"{WEB_DIR}/favicon.ico"] = [tile(48, True), tile(32, True, small=True), tile(16, True, small=True)]
  text(f"{WEB_DIR}/favicon.svg", svg(icon(512.0), "KoiPilot", bg=SUMI, radius=512 * ICON_RADIUS))
  text(f"{WEB_DIR}/safari-pinned-tab.svg", svg(glyph(), "KoiPilot"))
  return out


def write(out, dest):
  for rel, item in out.items():
    path = dest / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(item, bytes):
      path.write_bytes(item)
    elif isinstance(item, list):
      item[0].save(path, format='ICO', sizes=[im.size for im in item], append_images=item[1:])
    else:
      item.save(path, format='PNG', optimize=True)
    print(f"  {rel}")


def main():
  parser = argparse.ArgumentParser(description="Build the KoiPilot brand assets.")
  parser.add_argument("--dest", type=Path, default=REPO, help="write the asset tree under this folder instead of the repo")
  parser.add_argument("--list", action="store_true", help="list the files without writing them")
  args = parser.parse_args()

  out = build()
  if args.list:
    print("\n".join(out))
    return
  print(f"Writing {len(out)} files under {args.dest}")
  write(out, args.dest)


if __name__ == "__main__":
  main()
