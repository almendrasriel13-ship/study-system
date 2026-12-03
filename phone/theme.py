"""Gold/navy ornate look: colors + reusable widgets."""
import os
from kivy.animation import Animation
from kivy.graphics import (BorderImage, Color, Line, Mesh, Rectangle,
                           RoundedRectangle, Quad)
from kivy.metrics import dp, sp
from kivy.properties import NumericProperty, ListProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.uix.floatlayout import FloatLayout

import sfx

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
def A(n): return os.path.join(ASSETS, n)

def rgb(r, g, b, a=1): return (r / 255, g / 255, b / 255, a)

BG = rgb(11, 11, 30)
NAVY = rgb(16, 16, 51, .9)
TEXT = rgb(184, 198, 255)
AMBER = rgb(245, 185, 66)
AMBER_BRIGHT = rgb(255, 210, 120)
VIOLET = rgb(106, 61, 245)
DIM_VIOLET = rgb(61, 47, 122)
SUB = rgb(143, 184, 255)
GREEN = rgb(127, 224, 160)
RED = rgb(255, 106, 106)

FONT = "RobotoMono-Regular"
# Content font: has superscripts/subscripts, Greek letters and math symbols
CONTENT_FONT = A("DejaVuSans.ttf")
FONT_BOLD = "Roboto-Bold"


class Txt(Label):
    """Label with theme font/color; wraps to its own width."""
    def __init__(self, bold=False, color=TEXT, size=14, **kw):
        kw.setdefault("font_name", FONT_BOLD if bold else FONT)
        kw.setdefault("font_size", sp(size))
        kw.setdefault("color", color)
        kw.setdefault("halign", "left")
        kw.setdefault("valign", "middle")
        super().__init__(**kw)
        self.bind(size=lambda *_: setattr(self, "text_size", (self.width, None)))


class Panel(BoxLayout):
    """Ornate 9-slice frame panel (frame_panel.png)."""
    def __init__(self, **kw):
        kw.setdefault("padding", dp(18))
        kw.setdefault("spacing", dp(8))
        solid = kw.pop("solid", False)
        super().__init__(**kw)
        with self.canvas.before:
            if solid:
                Color(*rgb(14, 14, 42, 1))
                self._fill = Rectangle(pos=self.pos, size=self.size)
            Color(1, 1, 1, 1)
            self._frame = BorderImage(source=A("frame_panel.png"),
                                      border=(18, 18, 18, 18),
                                      pos=self.pos, size=self.size)
        self.bind(pos=self._u, size=self._u)

    def _u(self, *_):
        self._frame.pos, self._frame.size = self.pos, self.size
        if hasattr(self, "_fill"):
            self._fill.pos = (self.x + 6, self.y + 6)
            self._fill.size = (self.width - 12, self.height - 12)


class GlowButton(ButtonBehavior, Label):
    """Navy button, violet edge; amber glow animates in on press. Click sound."""
    glow = NumericProperty(0)

    def __init__(self, text="", size=15, **kw):
        kw.setdefault("font_name", FONT_BOLD)
        kw.setdefault("font_size", sp(size))
        kw.setdefault("color", AMBER_BRIGHT)
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(52))
        super().__init__(text=text, **kw)
        with self.canvas.before:
            self._bg = Color(*NAVY)
            self._r = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(6)])
            self._ec = Color(*DIM_VIOLET)
            self._ln = Line(rounded_rectangle=(0, 0, 1, 1, dp(6)), width=dp(1.4))
        self.bind(pos=self._u, size=self._u, glow=self._g)

    def _u(self, *_):
        self._r.pos, self._r.size = self.pos, self.size
        self._ln.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(6))

    def _g(self, *_):
        g = self.glow
        a, b = DIM_VIOLET, AMBER
        self._ec.rgba = [a[i] + (b[i] - a[i]) * g for i in range(4)]
        self._ln.width = dp(1.4) + dp(1.2) * g

    def on_press(self):
        sfx.click()
        Animation.cancel_all(self, "glow")
        Animation(glow=1, duration=.08).start(self)

    def on_release(self):
        Animation(glow=0, duration=.35, t="out_quad").start(self)


def _clip(poly, axis, keep_less, v):
    """Sutherland-Hodgman clip of polygon against axis<=v (or >=v)."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        pin = (p[axis] <= v) if keep_less else (p[axis] >= v)
        qin = (q[axis] <= v) if keep_less else (q[axis] >= v)
        if pin:
            out.append(p)
        if pin != qin:
            t = (v - p[axis]) / (q[axis] - p[axis])
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


class XPBar(Widget):
    """Cut-corner track + two-tone gold fill + white diamond marker."""
    value = NumericProperty(0)
    maximum = NumericProperty(100)

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(18))
        super().__init__(**kw)
        self.bind(pos=self.redraw, size=self.redraw, value=self.redraw,
                  maximum=self.redraw)

    @staticmethod
    def _mesh(poly):
        if len(poly) < 3:
            return None
        cx = sum(p[0] for p in poly) / len(poly)
        cy = sum(p[1] for p in poly) / len(poly)
        v = [cx, cy, 0, 0]
        for p in poly:
            v += [p[0], p[1], 0, 0]
        v += [poly[0][0], poly[0][1], 0, 0]
        return Mesh(vertices=v, indices=list(range(len(v) // 4)), mode="triangle_fan")

    def redraw(self, *_):
        self.canvas.clear()
        x0, y0, w, h = self.x + 1, self.y + 1, self.width - 2, self.height - 2
        if w <= 0:
            return
        x1, y1, c = x0 + w, y0 + h, h / 2
        cy = y0 + c
        hexa = [(x0, cy), (x0 + c, y1), (x1 - c, y1), (x1, cy), (x1 - c, y0), (x0 + c, y0)]
        pct = max(0, min(1, self.value / max(self.maximum, 1)))
        fx = x0 + w * pct
        with self.canvas:
            Color(*NAVY)
            self._mesh(hexa)
            if pct > 0.001:
                fill = _clip(hexa, 0, True, fx)
                Color(*rgb(200, 140, 30))
                self._mesh(fill)
                top = _clip(fill, 1, False, cy)
                Color(*rgb(255, 205, 90))
                self._mesh(top)
            Color(*AMBER)
            Line(points=[p for pt in hexa for p in pt], close=True, width=dp(1))
            if pct > 0.001:
                r = h * .4
                Color(1, 1, 1)
                Quad(points=[fx, cy - r, fx + r, cy, fx, cy + r, fx - r, cy])
                Color(*AMBER)
                Line(points=[fx, cy - r, fx + r, cy, fx, cy + r, fx - r, cy],
                     close=True, width=dp(1))


class LevelBadge(FloatLayout):
    level = NumericProperty(1)

    def __init__(self, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(110), dp(45)))
        super().__init__(**kw)
        self.img = Image(source=A("badge_level.png"), fit_mode="contain",
                         pos_hint={"x": 0, "y": 0})
        self.lbl = Txt(bold=True, color=AMBER_BRIGHT, size=15,
                       halign="center", valign="middle", text="LVL 1",
                       pos_hint={"x": 0, "y": 0})
        self.lbl.bind(size=lambda *_: setattr(self.lbl, "text_size", self.lbl.size))
        self.add_widget(self.img)
        self.add_widget(self.lbl)
        self.bind(level=lambda *_: setattr(self.lbl, "text", "LVL %d" % self.level))
