"""Recall game: aim and shoot the lettered ball that holds the right definition."""
import math, random
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import BorderImage, Color, Ellipse, Line, RoundedRectangle, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

import recall_store as rs, sfx, theme, xp_logic
from theme import (Txt, Panel, GlowButton, A, AMBER, AMBER_BRIGHT, TEXT, SUB, GREEN, RED,
                   NAVY, DIM_VIOLET, rgb)
from widgets import Page, toast

SHOTS = 3
POINTS = 100
WIN_BONUS_PER_SHOT = 50
MIN_ANGLE_DY = dp(20)


def wrapped(text, **kw):
    t = Txt(text=text, size_hint_y=None, **kw)
    t.bind(texture_size=lambda w, ts: setattr(w, "height", ts[1] + dp(6)))
    return t


def show_card_popup(title, text=None, image=None):
    """Panel with a term / definition (text or image) and a CLOSE button."""
    mv = ModalView(size_hint=(.92, .7), background="", background_color=(0, 0, 0, .7), auto_dismiss=False)
    p = Panel(orientation="vertical", solid=True)
    p.add_widget(Txt(bold=True, color=AMBER, size=15, text=title, size_hint_y=None, height=dp(28)))
    if image:
        p.add_widget(Image(source=image, fit_mode="contain"))
    else:
        sv = ScrollView(do_scroll_x=False)
        box = BoxLayout(orientation="vertical", size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        box.add_widget(wrapped(text or "", color=TEXT, size=17, font_name=theme.CONTENT_FONT))
        sv.add_widget(box)
        p.add_widget(sv)
    b = GlowButton("CLOSE")
    b.bind(on_release=lambda *_: mv.dismiss())
    p.add_widget(b)
    mv.add_widget(p)
    mv.open()
    return mv


class Field(Widget):
    """The playfield: draws balls, the aim guide, the flying ammo and the break effects."""

    def __init__(self, game, **kw):
        super().__init__(**kw)
        self.game = game
        self.targets = []
        self.parts = []
        self.ball = None
        self.state = "idle"      # idle | fly | busy
        self.aim_pt = None
        self._tex = {}
        self.bind(pos=self._layout, size=self._layout)

    # ---- geometry ----
    def inner(self):
        m = dp(22)
        return self.x + m, self.y + m, self.right - m, self.top - m

    def shooter(self):
        l, b, r, t = self.inner()
        return (l + r) / 2, b + dp(34)

    def _layout(self, *_):
        n = len(self.targets)
        if not n:
            return
        l, b, r, t = self.inner()
        w = r - l
        self.rad = min(w / (2 * max(n, 2)) * .85, dp(36))
        self.ar = self.rad * .5
        for i, tg in enumerate(self.targets):
            tg["x"] = l + (i + .5) * w / n
            tg["y"] = t - self.rad * 1.6

    def set_targets(self, targets):
        self.targets = targets
        self.ball = None
        self.state = "idle"
        self._layout()

    def tex(self, letter):
        if letter not in self._tex:
            lb = CoreLabel(text=letter, font_size=sp(24), font_name=theme.FONT_BOLD)
            lb.refresh()
            self._tex[letter] = lb.texture
        return self._tex[letter]

    # ---- aiming ----
    def _dir_to(self, pt):
        sx, sy = self.shooter()
        dx, dy = pt[0] - sx, pt[1] - sy
        if dy < MIN_ANGLE_DY:
            return None
        d = math.hypot(dx, dy)
        return dx / d, dy / d

    def _trace(self, dirv, max_len):
        """Path preview with wall bounces, stops at the first ball."""
        l, b, r, t = self.inner()
        x, y = self.shooter()
        vx, vy = dirv
        pts, step, run = [], dp(5), 0
        while run < max_len:
            x += vx * step; y += vy * step; run += step
            if x < l + self.ar: x = l + self.ar; vx = abs(vx)
            if x > r - self.ar: x = r - self.ar; vx = -abs(vx)
            if y > t - self.ar: y = t - self.ar; vy = -abs(vy)
            if y < b: break
            if self._hit(x, y):
                break
            pts.append((x, y))
        return pts

    def _hit(self, x, y):
        for tg in self.targets:
            if tg["alive"] and math.hypot(x - tg["x"], y - tg["y"]) < self.rad + self.ar:
                return tg
        return None

    def shoot(self, dirv):
        sx, sy = self.shooter()
        speed = (self.top - self.y) * 1.7
        self.ball = [sx, sy, dirv[0] * speed, dirv[1] * speed]
        self.state = "fly"
        sfx.click()

    # ---- touch ----
    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        if self.state != "idle":
            return True
        touch.grab(self)
        touch.ud["start"] = touch.pos
        touch.ud["aim"] = False
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            sx, sy = touch.ud["start"]
            if math.hypot(touch.x - sx, touch.y - sy) > dp(10):
                touch.ud["aim"] = True
            if touch.ud["aim"]:
                self.aim_pt = touch.pos
            return True
        return False

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return False
        touch.ungrab(self)
        pt, self.aim_pt = touch.pos, None
        if self.state != "idle":
            return True
        if touch.ud.get("aim"):
            d = self._dir_to(pt)
            if d:
                self.shoot(d)
        else:
            tg = next((g for g in self.targets if g["alive"] and
                       math.hypot(pt[0] - g["x"], pt[1] - g["y"]) < self.rad * 1.2), None)
            sx, sy = self.shooter()
            if tg:
                self.game.show_definition(tg)
            elif math.hypot(pt[0] - sx, pt[1] - sy) < self.ar * 2.5:
                self.game.show_term()
        return True

    # ---- frame update ----
    def burst(self, x, y, color):
        for _ in range(18):
            a = random.uniform(0, 6.283)
            s = random.uniform(dp(60), dp(260))
            self.parts.append([x, y, math.cos(a) * s, math.sin(a) * s, .6, color])

    def tick(self, dt):
        dt = min(dt, 1 / 30)
        if self.state == "fly" and self.ball:
            self._fly(dt)
        for p in self.parts:
            p[0] += p[2] * dt; p[1] += p[3] * dt; p[4] -= dt
        self.parts = [p for p in self.parts if p[4] > 0]
        self.draw()

    def _fly(self, dt):
        l, b, r, t = self.inner()
        bl = self.ball
        dist = math.hypot(bl[2], bl[3]) * dt
        n = max(1, int(dist / (self.ar * .6)))
        for _ in range(n):
            bl[0] += bl[2] * dt / n
            bl[1] += bl[3] * dt / n
            if bl[0] < l + self.ar: bl[0] = l + self.ar; bl[2] = abs(bl[2])
            if bl[0] > r - self.ar: bl[0] = r - self.ar; bl[2] = -abs(bl[2])
            if bl[1] > t - self.ar: bl[1] = t - self.ar; bl[3] = -abs(bl[3])
            tg = self._hit(bl[0], bl[1])
            if tg:
                self.ball = None
                self.state = "busy"
                self.game.on_hit(tg)
                return
            if bl[1] < b - self.ar * 2:   # left through the bottom: free retry
                self.ball = None
                self.state = "idle"
                return

    # ---- drawing ----
    def draw(self):
        self.canvas.clear()
        with self.canvas:
            Color(*rgb(8, 10, 38, 1))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            Color(1, 1, 1, 1)
            BorderImage(source=A("frame_panel.png"), border=(18, 18, 18, 18), pos=self.pos, size=self.size)
            if not self.targets:
                return
            l, b, r, t = self.inner()
            # guide
            if self.aim_pt and self.state == "idle":
                d = self._dir_to(self.aim_pt)
                if d:
                    Color(*AMBER[:3], .75)
                    for i, (px, py) in enumerate(self._trace(d, (self.top - self.y) * 2.2)):
                        if i % 3 == 0:
                            Ellipse(pos=(px - dp(2), py - dp(2)), size=(dp(4), dp(4)))
            # targets
            for tg in self.targets:
                if not tg["alive"]:
                    continue
                x, y, rad = tg["x"], tg["y"], self.rad
                Color(*rgb(245, 185, 66, .25))
                Ellipse(pos=(x - rad * 1.12, y - rad * 1.12), size=(rad * 2.24, rad * 2.24))
                Color(*rgb(20, 20, 70, 1))
                Ellipse(pos=(x - rad, y - rad), size=(rad * 2, rad * 2))
                Color(*AMBER)
                Line(circle=(x, y, rad), width=dp(1.6))
                Line(circle=(x, y, rad * .82), width=dp(.8))
                tx = self.tex(tg["letter"])
                Color(*AMBER_BRIGHT)
                Rectangle(texture=tx, pos=(x - tx.width / 2, y - tx.height / 2), size=tx.size)
            # ammo
            if self.state == "fly" and self.ball:
                ax, ay = self.ball[0], self.ball[1]
            else:
                ax, ay = self.shooter()
            if self.state != "busy" or self.ball:
                Color(*rgb(245, 185, 66, .3))
                Ellipse(pos=(ax - self.ar * 1.5, ay - self.ar * 1.5), size=(self.ar * 3, self.ar * 3))
                Color(*AMBER)
                Ellipse(pos=(ax - self.ar, ay - self.ar), size=(self.ar * 2, self.ar * 2))
                Color(1, 1, 1, .8)
                Ellipse(pos=(ax - self.ar * .5, ay + self.ar * .1), size=(self.ar * .5, self.ar * .5))
            # particles
            for px, py, _vx, _vy, life, col in self.parts:
                Color(col[0], col[1], col[2], min(1, life * 2))
                Ellipse(pos=(px - dp(3), py - dp(3)), size=(dp(6), dp(6)))


class GamePage(Page):
    def __init__(self, **kw):
        super().__init__("", back="recall_list", name="recall_game", **kw)
        hud = Panel(orientation="horizontal", size_hint_y=None, height=dp(64),
                    padding=[dp(18), dp(10)], spacing=dp(6))
        self.wave, self.score, self.shots = Txt(color=AMBER_BRIGHT, size=13), Txt(color=GREEN, size=13), Txt(color=AMBER_BRIGHT, size=13)
        for w in (self.wave, self.score, self.shots):
            hud.add_widget(w)
        self.body.add_widget(hud)
        self.field = Field(self)
        self.body.add_widget(self.field)
        self.hint = Txt(color=SUB, size=11, halign="center", size_hint_y=None, height=dp(34),
                        text="Drag from the bottom to aim, release to shoot.\nTap a letter for its definition, tap the ball for the term.")
        self.body.add_widget(self.hint)
        self._ev = None

    # ---- lifecycle ----
    def on_leave(self, *_):
        if self._ev:
            self._ev.cancel(); self._ev = None

    def start(self, s, t, name):
        data = rs.load(s, t, name)
        self.s, self.t, self.name_, self.pic = s, t, name, data["type"] == "picture"
        self.cards = [c for c in data["cards"] if c.get("title")]
        random.shuffle(self.cards)
        self.title.text = name
        self.round = -1
        self.points = 0
        self.shots_left = SHOTS
        self.correct = 0
        self.over = False
        if self._ev:
            self._ev.cancel()
        self._ev = Clock.schedule_interval(self.field.tick, 1 / 60)
        self.next_round()

    # ---- rounds ----
    def _definition(self, card):
        if self.pic:
            return {"image": rs.image_path(self.s, self.t, card.get("image", ""))}
        return {"text": card.get("text", "")}

    def next_round(self, *_):
        self.round += 1
        if self.round >= len(self.cards):
            self.finish(True); return
        card = self.cards[self.round]
        others = [c for c in self.cards if c is not card]
        random.shuffle(others)
        picks = [card] + others[:3]
        random.shuffle(picks)
        self.cur = card
        self.field.set_targets([
            dict(letter="ABCD"[i], card=c, alive=True, right=(c is card), **self._definition(c))
            for i, c in enumerate(picks)])
        self._hud()
        self.show_term()

    def _hud(self):
        self.wave.text = "Wave\n%d / %d" % (self.round + 1, len(self.cards))
        self.score.text = "Score\n%d" % self.points
        self.shots.text = "Shots left\n%d / %d" % (self.shots_left, SHOTS)

    def show_term(self):
        show_card_popup("TERM", text=self.cur["title"])

    def show_definition(self, tg):
        show_card_popup("CHOICE " + tg["letter"], text=tg.get("text"), image=tg.get("image"))

    # ---- results ----
    def on_hit(self, tg):
        tg["alive"] = False
        if tg["right"]:
            self.field.burst(tg["x"], tg["y"], GREEN)
            sfx.correct()
            self.points += POINTS
            self.correct += 1
            self._hud()
            Clock.schedule_once(self.next_round, .7)
        else:
            self.field.burst(tg["x"], tg["y"], RED)
            sfx.wrong()
            self.shots_left -= 1
            self._hud()
            if self.shots_left <= 0:
                Clock.schedule_once(lambda dt: self.finish(False), .7)
            else:
                Clock.schedule_once(lambda dt: setattr(self.field, "state", "idle"), .5)

    def finish(self, won):
        if self.over:
            return
        self.over = True
        if won:
            self.points += self.shots_left * WIN_BONUS_PER_SHOT
        if self._ev:
            self._ev.cancel(); self._ev = None
        rs.record_game(self.s, self.t, self.name_, self.points)
        app = App.get_running_app()
        app.go("recall_list")
        app.recall_list.rebuild()
        xp = self.correct * xp_logic.POINTS_PER_CORRECT_ANSWER
        if won and self.shots_left == SHOTS:
            xp += xp_logic.QUIZ_PERFECT_BONUS
        reason = "%s - score %d" % ("All cards cleared" if won else "Out of shots", self.points)
        if xp > 0:
            app.award(xp, reason)
        else:
            toast("GAME OVER", [reason], color=RED, sound=sfx.wrong)
