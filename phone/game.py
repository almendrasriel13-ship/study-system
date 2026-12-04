"""Recall game: aim and shoot the lettered ball that holds the right definition.
Moving obstacle bounces your shot, combos, bank shots, power-ups, boss waves."""
import math, random, time
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import (BorderImage, Color, Ellipse, Line, PopMatrix, PushMatrix, Rectangle,
                           RoundedRectangle, Translate)
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

import recall_store as rs, sfx, theme, xp_logic
from theme import (Txt, Panel, GlowButton, A, AMBER, AMBER_BRIGHT, TEXT, SUB, GREEN, RED,
                   VIOLET, rgb)
from widgets import Page, toast

SHOTS = 3
MAX_SHOTS = 5
POINTS = 100
WIN_BONUS_PER_SHOT = 50
BANK_BONUS = 50
FAST_WINDOW = 20.0          # seconds for the speed bonus
MAX_COMBO = 5
BOSS_EVERY = 5
MIN_ANGLE_DY = dp(20)
MAX_FLIGHT = 9.0            # seconds before a stuck ball returns for free
GOLD_T = (*AMBER[:3], 1)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def wrapped(text, **kw):
    t = Txt(text=text, size_hint_y=None, **kw)
    t.bind(texture_size=lambda w, ts: setattr(w, "height", ts[1] + dp(6)))
    return t


def show_card_popup(title, text=None, image=None, on_close=None, color=AMBER):
    mv = ModalView(size_hint=(.92, .7), background="", background_color=(0, 0, 0, .7), auto_dismiss=False)
    p = Panel(orientation="vertical", solid=True)
    p.add_widget(Txt(bold=True, color=color, size=15, text=title, size_hint_y=None, height=dp(28)))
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
    if on_close:
        mv.bind(on_dismiss=lambda *_: on_close())
    mv.open()
    return mv


class Field(Widget):
    """Playfield: balls, moving obstacle(s), aim guide, flying ammo, effects."""

    def __init__(self, game, **kw):
        super().__init__(**kw)
        self.game = game
        self.targets, self.obstacles = [], []
        self.parts, self.floats, self.trail = [], [], []
        self.ball = None
        self.state = "idle"        # idle | fly | busy
        self.aim_pt = None
        self.shake = 0.0
        self.t = 0.0
        self.boss = False
        self.wall_bounces = 0
        self.fly_t = 0.0
        self.rad = dp(24)
        self.ar = dp(13)
        self._tex = {}
        self.bind(pos=self._layout, size=self._layout)

    # ---- geometry ----
    def inner(self):
        m = dp(20)
        return self.x + m, self.y + m, self.right - m, self.top - m

    def shooter(self):
        l, b, r, t = self.inner()
        return (l + r) / 2, b + dp(30)

    def _layout(self, *_):
        l, b, r, t = self.inner()
        w = r - l
        n = max(len(self.targets), 2)
        k = .55 if self.boss else .62
        self.rad = min(w / (2 * n) * k * 1.4, dp(23 if not self.boss else 19))
        self.ar = self.rad * .55
        for i, tg in enumerate(self.targets):
            cnt = len(self.targets)
            tg["x"] = l + (i + .5) * w / cnt
            tg["y"] = t - self.rad * 1.9
        # obstacle lanes
        lanes = [.52] if not self.boss else [.60, .42]
        for ob, lane in zip(self.obstacles, lanes):
            ob["y"] = b + (t - b) * lane
            ob["x"] = clamp(ob["x"], l + ob["w"] / 2, r - ob["w"] / 2)

    def set_round(self, targets, round_no, boss):
        self.targets = targets
        self.boss = boss
        l, b, r, t = self.inner()
        speed = (r - l) * (.32 + .03 * min(round_no, 12)) * (1.35 if boss else 1)
        w = dp(70) if not boss else dp(58)
        n = 2 if boss else 1
        self.obstacles = [dict(x=l + (r - l) * (.25 + .5 * i), y=0, w=w, h=dp(13),
                               vx=speed * (1 if i == 0 else -1)) for i in range(n)]
        self.ball, self.state, self.trail, self.wall_bounces = None, "idle", [], 0
        self._layout()

    def tex(self, text, size=24, bold=True):
        key = (text, size)
        if key not in self._tex:
            lb = CoreLabel(text=text, font_size=sp(size), font_name=theme.FONT_BOLD if bold else theme.FONT)
            lb.refresh()
            self._tex[key] = lb.texture
        return self._tex[key]

    # ---- aiming ----
    def _dir_to(self, pt):
        sx, sy = self.shooter()
        dx, dy = pt[0] - sx, pt[1] - sy
        if dy < MIN_ANGLE_DY:
            return None
        d = math.hypot(dx, dy)
        return dx / d, dy / d

    def _trace(self, dirv, max_len):
        l, b, r, t = self.inner()
        x, y = self.shooter()
        vx, vy = dirv
        pts, step, run = [], dp(5), 0
        while run < max_len:
            x += vx * step; y += vy * step; run += step
            if x < l + self.ar: x = l + self.ar; vx = abs(vx)
            if x > r - self.ar: x = r - self.ar; vx = -abs(vx)
            if y > t - self.ar: y = t - self.ar; vy = -abs(vy)
            if y < b or self._hit(x, y):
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
        speed = (self.top - self.y) * 1.6
        self.ball = [sx, sy, dirv[0] * speed, dirv[1] * speed]
        self.state, self.wall_bounces, self.fly_t, self.trail = "fly", 0, 0.0, []
        sfx.click()

    # ---- touch ----
    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        if self.state != "idle":
            return True
        touch.grab(self)
        touch.ud["start"], touch.ud["aim"] = touch.pos, False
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
                       math.hypot(pt[0] - g["x"], pt[1] - g["y"]) < self.rad * 1.3), None)
            sx, sy = self.shooter()
            if tg:
                self.game.show_definition(tg)
            elif math.hypot(pt[0] - sx, pt[1] - sy) < self.ar * 3:
                self.game.show_term()
        return True

    # ---- effects ----
    def burst(self, x, y, color, n=30):
        for _ in range(n):
            a = random.uniform(0, 6.283)
            s = random.uniform(dp(60), dp(330))
            c = color if random.random() < .7 else AMBER_BRIGHT
            self.parts.append([x, y, math.cos(a) * s, math.sin(a) * s, random.uniform(.4, .9), c])
        self.shake = max(self.shake, dp(7))

    def spark(self, x, y):
        for _ in range(6):
            a = random.uniform(0, 6.283)
            self.parts.append([x, y, math.cos(a) * dp(140), math.sin(a) * dp(140), .25, rgb(190, 160, 255)])

    def pop(self, text, x, y, color=AMBER_BRIGHT, size=18, life=1.0):
        self.floats.append([text, color, x, y, life, life, size])

    # ---- frame update ----
    def tick(self, dt):
        dt = min(dt, 1 / 30)
        self.t += dt
        l, b, r, t = self.inner()
        for ob in self.obstacles:
            ob["x"] += ob["vx"] * dt
            if ob["x"] < l + ob["w"] / 2: ob["x"] = l + ob["w"] / 2; ob["vx"] = abs(ob["vx"])
            if ob["x"] > r - ob["w"] / 2: ob["x"] = r - ob["w"] / 2; ob["vx"] = -abs(ob["vx"])
        if self.state == "fly" and self.ball:
            self._fly(dt)
        for p in self.parts:
            p[0] += p[2] * dt; p[1] += p[3] * dt; p[4] -= dt
        self.parts = [p for p in self.parts if p[4] > 0]
        for f in self.floats:
            f[3] += dp(40) * dt; f[4] -= dt
        self.floats = [f for f in self.floats if f[4] > 0]
        self.shake *= .86
        self.draw()

    def _fly(self, dt):
        l, b, r, t = self.inner()
        bl = self.ball
        self.fly_t += dt
        if self.fly_t > MAX_FLIGHT:
            self.ball, self.state = None, "idle"; return
        dist = math.hypot(bl[2], bl[3]) * dt
        n = max(1, int(dist / (self.ar * .6)))
        for _ in range(n):
            bl[0] += bl[2] * dt / n
            bl[1] += bl[3] * dt / n
            if bl[0] < l + self.ar: bl[0] = l + self.ar; bl[2] = abs(bl[2]); self.wall_bounces += 1
            if bl[0] > r - self.ar: bl[0] = r - self.ar; bl[2] = -abs(bl[2]); self.wall_bounces += 1
            if bl[1] > t - self.ar: bl[1] = t - self.ar; bl[3] = -abs(bl[3]); self.wall_bounces += 1
            for ob in self.obstacles:
                self._bounce_off(ob, bl)
            tg = self._hit(bl[0], bl[1])
            if tg:
                self.ball, self.state = None, "busy"
                self.game.on_hit(tg, self.wall_bounces)
                return
            if bl[1] < b - self.ar * 2:
                self.ball, self.state = None, "idle"
                return
        self.trail.append((bl[0], bl[1]))
        self.trail = self.trail[-16:]

    def _bounce_off(self, ob, bl):
        cx = clamp(bl[0], ob["x"] - ob["w"] / 2, ob["x"] + ob["w"] / 2)
        cy = clamp(bl[1], ob["y"] - ob["h"] / 2, ob["y"] + ob["h"] / 2)
        dx, dy = bl[0] - cx, bl[1] - cy
        d = math.hypot(dx, dy)
        if d >= self.ar:
            return
        if d == 0:
            nx, ny = 0, (-1 if bl[3] > 0 else 1)
        else:
            nx, ny = dx / d, dy / d
        bl[0], bl[1] = cx + nx * self.ar, cy + ny * self.ar
        dot = bl[2] * nx + bl[3] * ny
        if dot < 0:
            bl[2] -= 2 * dot * nx
            bl[3] -= 2 * dot * ny
            bl[2] += ob["vx"] * .25
            self.spark(bl[0], bl[1])
            sfx.play("click", 1.5)

    # ---- drawing ----
    def draw(self):
        self.canvas.clear()
        with self.canvas:
            Color(*rgb(8, 10, 38, 1))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            PushMatrix()
            Translate(random.uniform(-self.shake, self.shake), random.uniform(-self.shake, self.shake))
            l, b, r, t = self.inner()
            # guide
            if self.aim_pt and self.state == "idle" and self.targets:
                d = self._dir_to(self.aim_pt)
                if d:
                    Color(*AMBER[:3], .75)
                    for i, (px, py) in enumerate(self._trace(d, (self.top - self.y) * 1.7)):
                        if i % 3 == 0:
                            Ellipse(pos=(px - dp(1.6), py - dp(1.6)), size=(dp(3.2), dp(3.2)))
            # obstacles
            for ob in self.obstacles:
                x, y, w, h = ob["x"], ob["y"], ob["w"], ob["h"]
                Color(*rgb(106, 61, 245, .35))
                RoundedRectangle(pos=(x - w / 2 - dp(3), y - h / 2 - dp(3)), size=(w + dp(6), h + dp(6)), radius=[h])
                Color(*rgb(60, 40, 150, 1))
                RoundedRectangle(pos=(x - w / 2, y - h / 2), size=(w, h), radius=[h / 2])
                Color(*AMBER)
                Line(rounded_rectangle=(x - w / 2, y - h / 2, w, h, h / 2), width=dp(1.2))
            # targets
            for i, tg in enumerate(self.targets):
                if not tg["alive"]:
                    continue
                bob = math.sin(self.t * 2.2 + i * 1.3) * dp(2.5)
                x, y, rad = tg["x"], tg["y"] + bob, self.rad
                pulse = .22 + .1 * math.sin(self.t * 3 + i)
                Color(*rgb(245, 185, 66, pulse))
                Ellipse(pos=(x - rad * 1.25, y - rad * 1.25), size=(rad * 2.5, rad * 2.5))
                Color(*rgb(20, 20, 70, 1))
                Ellipse(pos=(x - rad, y - rad), size=(rad * 2, rad * 2))
                Color(*AMBER)
                Line(circle=(x, y, rad), width=dp(1.4))
                Line(circle=(x, y, rad * .8), width=dp(.7))
                tx = self.tex(tg["letter"], 20)
                Color(*AMBER_BRIGHT)
                Rectangle(texture=tx, pos=(x - tx.width / 2, y - tx.height / 2), size=tx.size)
            # trail
            for i, (px, py) in enumerate(self.trail):
                a = (i + 1) / (len(self.trail) + 1)
                Color(*AMBER[:3], a * .5)
                rr = self.ar * (.4 + .6 * a)
                Ellipse(pos=(px - rr, py - rr), size=(rr * 2, rr * 2))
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
                Ellipse(pos=(px - dp(2.5), py - dp(2.5)), size=(dp(5), dp(5)))
            PopMatrix()
            # floating texts (not shaken)
            for text, col, x, y, life, total, size in self.floats:
                tx = self.tex(text, size)
                Color(col[0], col[1], col[2], clamp(life / total * 1.6, 0, 1))
                Rectangle(texture=tx, pos=(x - tx.width / 2, y), size=tx.size)
            Color(1, 1, 1, 1)
            BorderImage(source=A("frame_panel.png"), border=(18, 18, 18, 18), pos=self.pos, size=self.size)


class GamePage(Page):
    def __init__(self, **kw):
        super().__init__("", back="recall_list", name="recall_game", **kw)
        hud = Panel(orientation="horizontal", size_hint_y=None, height=dp(62),
                    padding=[dp(16), dp(8)], spacing=dp(4))
        self.wave, self.score, self.shots, self.combo = (Txt(color=AMBER_BRIGHT, size=11) for _ in range(4))
        self.score.color = GREEN
        for w in (self.wave, self.score, self.shots, self.combo):
            hud.add_widget(w)
        self.body.add_widget(hud)
        self.field = Field(self)
        self.body.add_widget(self.field)
        pw = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        self.b50 = GlowButton("50/50 x0", size=12, height=dp(46))
        self.bx = GlowButton("+SHOT x0", size=12, height=dp(46))
        self.b50.bind(on_release=lambda *_: self.use_fifty())
        self.bx.bind(on_release=lambda *_: self.use_extra())
        pw.add_widget(self.b50); pw.add_widget(self.bx)
        self.body.add_widget(pw)
        self.hint = Txt(color=SUB, size=10, halign="center", size_hint_y=None, height=dp(28),
                        text="Drag to aim, release to shoot. Tap a letter = definition.\\nTap ball = term. Purple bar bounces shots.".replace("\\n", "\n"))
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
        self.retried = set()
        self.title.text = name
        self.round, self.points, self.shots_left = -1, 0, SHOTS
        self.correct = self.combo_n = 0
        self.power = {"fifty": 0, "extra": 0}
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
        others = [c for c in self.cards if c is not card and c.get("title") != card.get("title")]
        random.shuffle(others)
        picks = [card] + others[:3]
        random.shuffle(picks)
        self.cur = card
        self.boss = (self.round + 1) % BOSS_EVERY == 0
        self.field.set_round([
            dict(letter="ABCD"[i], card=c, alive=True, right=(c is card), **self._definition(c))
            for i, c in enumerate(picks)], self.round, self.boss)
        self.t0 = time.time()
        self._hud()
        if self.boss:
            l, b, r, t = self.field.inner()
            self.field.pop("BOSS WAVE  x2", (l + r) / 2, b + (t - b) * .72, RED, 24, 1.8)
        self.show_term()

    def _hud(self):
        self.wave.text = "Wave\n%d/%d" % (self.round + 1, len(self.cards))
        self.score.text = "Score\n%d" % self.points
        self.shots.text = "Shots\n%d" % self.shots_left
        self.combo.text = "Combo\nx%d" % max(self.combo_n, 1) if self.combo_n else "Combo\n-"
        alive_wrong = sum(1 for t in self.field.targets if t["alive"] and not t["right"])
        for b, key, label in ((self.b50, "fifty", "50/50"), (self.bx, "extra", "+SHOT")):
            b.text = "%s x%d" % (label, self.power[key])
            dis = self.power[key] <= 0 or (key == "fifty" and alive_wrong < 1) or \
                  (key == "extra" and self.shots_left >= MAX_SHOTS)
            b.disabled, b.opacity = dis, (.4 if dis else 1)

    def show_term(self):
        show_card_popup("TERM", text=self.cur["title"])

    def show_definition(self, tg):
        show_card_popup("CHOICE " + tg["letter"], text=tg.get("text"), image=tg.get("image"))

    # ---- power-ups ----
    def use_fifty(self):
        if self.field.state != "idle" or self.power["fifty"] <= 0 or self.over:
            return
        wrong = [t for t in self.field.targets if t["alive"] and not t["right"]]
        if not wrong:
            return
        self.power["fifty"] -= 1
        for tg in random.sample(wrong, min(2, len(wrong))):
            tg["alive"] = False
            self.field.burst(tg["x"], tg["y"], rgb(140, 140, 170), 14)
        sfx.play("levelup", 1.4)
        self._hud()

    def use_extra(self):
        if self.field.state != "idle" or self.power["extra"] <= 0 or self.shots_left >= MAX_SHOTS or self.over:
            return
        self.power["extra"] -= 1
        self.shots_left += 1
        sfx.play("levelup", 1.2)
        self._hud()

    # ---- results ----
    def on_hit(self, tg, bounces):
        tg["alive"] = False
        f = self.field
        if tg["right"]:
            self.combo_n += 1
            mult = min(self.combo_n, MAX_COMBO) * (2 if self.boss else 1)
            gain = POINTS * mult
            notes = ["x%d" % mult] if mult > 1 else []
            if bounces >= 1:
                gain += BANK_BONUS; notes.append("BANK SHOT +%d" % BANK_BONUS)
            fast = int(clamp((FAST_WINDOW - (time.time() - self.t0)) * 2.5, 0, 50))
            if fast >= 10:
                gain += fast; notes.append("FAST +%d" % fast)
            self.points += gain
            self.correct += 1
            f.burst(tg["x"], tg["y"], GREEN, 36)
            f.pop("+%d" % gain, tg["x"], tg["y"] + dp(26), GREEN, 22)
            for i, n in enumerate(notes):
                f.pop(n, tg["x"], tg["y"] - dp(2) - i * dp(20), AMBER_BRIGHT, 14, 1.3)
            sfx.play("correct", min(1 + .1 * (self.combo_n - 1), 1.6))
            if self.combo_n % 3 == 0:
                kind = random.choice(["fifty", "extra"])
                self.power[kind] += 1
                f.pop("POWER-UP: " + ("50/50" if kind == "fifty" else "+SHOT"),
                      (f.inner()[0] + f.inner()[2]) / 2, f.y + f.height * .45, AMBER_BRIGHT, 18, 1.6)
            self._hud()
            Clock.schedule_once(self.next_round, .8)
        else:
            self.combo_n = 0
            self.shots_left -= 1
            f.burst(tg["x"], tg["y"], RED, 24)
            sfx.wrong()
            card = self.cur
            if id(card) not in self.retried:      # missed cards come back at the end
                self.retried.add(id(card))
                self.cards.append(card)
            self._hud()
            Clock.schedule_once(self._reveal, .5)

    def _reveal(self, dt):
        d = self._definition(self.cur)
        out = (lambda: self.finish(False)) if self.shots_left <= 0 else \
              (lambda: setattr(self.field, "state", "idle"))
        show_card_popup("RIGHT ANSWER: " + self.cur["title"], text=d.get("text"), image=d.get("image"),
                        on_close=out, color=RED)

    def finish(self, won):
        if self.over:
            return
        self.over = True
        stars = min(self.shots_left, 3) if won else 0
        if won:
            self.points += self.shots_left * WIN_BONUS_PER_SHOT
        if self._ev:
            self._ev.cancel(); self._ev = None
        rs.record_game(self.s, self.t, self.name_, self.points, stars)
        app = App.get_running_app()
        app.go("recall_list")
        app.recall_list.rebuild()
        xp = self.correct * xp_logic.POINTS_PER_CORRECT_ANSWER
        if won and self.shots_left >= SHOTS:
            xp += xp_logic.QUIZ_PERFECT_BONUS
        reason = "%s - score %d%s" % ("All cards cleared" if won else "Out of shots", self.points,
                                       (" - %d star%s" % (stars, "s" if stars != 1 else "")) if won else "")
        if xp > 0:
            app.award(xp, reason)
        else:
            toast("GAME OVER", [reason], color=RED, sound=sfx.wrong)
