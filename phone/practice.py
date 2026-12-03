"""Practice stage (no OCR): import/export JSON quiz sets, take quizzes with timer + XP."""
from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView

import practice_store as ps, sfx, xp_logic, theme
from recall import pick_file, _scroll_list
from theme import (Txt, Panel, GlowButton, TEXT, AMBER, AMBER_BRIGHT, SUB,
                   GREEN, RED, NAVY, DIM_VIOLET, rgb)
from widgets import Page, ask_text, confirm, toast, ask_fields


def wrapped(text, **kw):
    """Txt that grows to fit its text."""
    kw.setdefault("size_hint_y", None)
    t = Txt(text=text, **kw)
    t.bind(texture_size=lambda w, ts: setattr(w, "height", ts[1] + dp(6)))
    return t


class PracticeListPage(Page):
    def __init__(self, **kw):
        super().__init__("PRACTICE", back="topic", name="practice_list", **kw)
        imp = GlowButton("+ IMPORT QUIZ (.json)")
        imp.bind(on_release=lambda *_: pick_file(self._imported, ["*.json"], "JSON"))
        self.body.add_widget(imp)
        self.body.add_widget(Txt(color=SUB, size=11, size_hint_y=None, height=dp(18),
                                 text="Quiz sets are added only by importing a .json file."))
        sv, self.list = _scroll_list()
        self.body.add_widget(sv)

    # always read the current subject/topic from the app (single source of truth)
    @property
    def subject(self): return App.get_running_app().cur_subject

    @property
    def t(self): return App.get_running_app().cur_topic

    def set_topic(self, s, t):
        self.title.text = "PRACTICE / " + t
        self.rebuild()

    def _imported(self, path):
        if not self.subject or not self.t:
            toast("IMPORT FAILED", ["No topic is open. Go back to the topic and open PRACTICE again."],
                  color=RED, sound=sfx.wrong)
            return
        name, err = ps.import_file(self.subject, self.t, path)
        if err:
            toast("IMPORT FAILED", [err], color=RED, sound=sfx.wrong)
        else:
            sfx.correct()
            self.rebuild()

    def rebuild(self):
        self.list.clear_widgets()
        sets = ps.list_sets(self.subject, self.t)
        if not sets:
            self.list.add_widget(Txt(color=SUB, size=13, halign="center", size_hint_y=None,
                                     height=dp(70), text="No quiz sets yet.\nImport a .json quiz file."))
        app = App.get_running_app()
        for s in sets:
            n = s["name"]
            card = Panel(orientation="vertical", size_hint_y=None, height=dp(138),
                         padding=[dp(18), dp(14)], spacing=dp(6))
            card.add_widget(Txt(bold=True, color=AMBER_BRIGHT, size=15, text=n,
                                size_hint_y=None, height=dp(22), shorten=True))
            if s["attempts"]:
                prog = "best %d/%d  |  last %d/%d  |  %dx" % (
                    s["best_score"], s["best_total"], s["last_score"], s["last_total"], s["attempts"])
            else:
                prog = "not attempted yet"
            card.add_widget(Txt(color=SUB, size=11, size_hint_y=None, height=dp(16),
                                text="%d questions  |  %s" % (s["count"], prog)))
            row = BoxLayout(spacing=dp(6))
            for label, fn, col in (
                    ("STUDY", lambda n=n: self.start(n), AMBER_BRIGHT),
                    ("EXPORT", lambda n=n: self.export(n), AMBER_BRIGHT),
                    ("NAME", lambda n=n: ask_text("Rename set", n, lambda x, n=n: self._rename(n, x)), AMBER_BRIGHT),
                    ("DEL", lambda n=n: confirm("Delete set?", "'%s' and its scores will be removed." % n,
                                                lambda n=n: self._del(n)), RED)):
                b = GlowButton(label, size=11, color=col, height=dp(40))
                b.bind(on_release=lambda _b, fn=fn: fn())
                row.add_widget(b)
            card.add_widget(row)
            self.list.add_widget(card)

    def start(self, name):
        if not ps.load(self.subject, self.t, name):
            toast("EMPTY SET", ["This quiz has no questions."], color=RED); return
        def go(v):
            def num(x):
                try: return max(0, int(x.strip() or 0))
                except ValueError: return 0
            secs = num(v[0]) * 3600 + num(v[1]) * 60
            App.get_running_app().open_quiz(self.subject, self.t, name, secs)
        ask_fields("Timer (0 / blank = no limit)", [("Hours", "0", False), ("Minutes", "0", False)],
                   go, ok_text="START")

    def export(self, name):
        try:
            dst = ps.export_set(self.subject, self.t, name)
            toast("EXPORTED", ["Saved to:", dst], color=SUB, sound=sfx.correct)
        except Exception as e:
            toast("EXPORT FAILED", [str(e)], color=RED, sound=sfx.wrong)

    def _rename(self, o, n):
        ps.rename(self.subject, self.t, o, n); self.rebuild()

    def _del(self, n):
        ps.delete(self.subject, self.t, n); self.rebuild()


class ChoiceButton(GlowButton):
    """Answer button that wraps long text and can show right/wrong state."""
    def __init__(self, letter, text, **kw):
        super().__init__("%s.  %s" % (letter, text), size=14, halign="left",
                         padding=[dp(14), dp(10)], color=TEXT,
                         font_name=theme.CONTENT_FONT, **kw)
        self.locked = False
        self.bind(width=lambda w, v: setattr(w, "text_size", (v - dp(28), None)),
                  texture_size=lambda w, ts: setattr(w, "height", max(dp(52), ts[1] + dp(24))))

    def _g(self, *_):
        if not self.locked:
            super()._g()

    def mark(self, kind):  # "right" | "wrong"
        self.locked = True
        col = GREEN if kind == "right" else RED
        self._ec.rgba = col
        self._bg.rgba = (col[0] * .18, col[1] * .18, col[2] * .18, .95)
        self.color = col
        self._ln.width = dp(2.2)


class QuizPage(Page):
    def __init__(self, **kw):
        super().__init__("", back="practice_list", name="practice_quiz", **kw)
        top = BoxLayout(size_hint_y=None, height=dp(24))
        self.counter = Txt(color=SUB, size=12)
        self.timer = Txt(bold=True, color=AMBER, size=14, halign="right")
        top.add_widget(self.counter); top.add_widget(self.timer)
        self.body.add_widget(top)
        sv = ScrollView(do_scroll_x=False)
        self.col = GridLayout(cols=1, spacing=dp(10), size_hint_y=None, padding=[0, 0, 0, dp(10)])
        self.col.bind(minimum_height=self.col.setter("height"))
        sv.add_widget(self.col)
        self.body.add_widget(sv)
        self.next = GlowButton("NEXT >", height=dp(56))
        self.next.bind(on_release=lambda *_: self.advance())
        self.body.add_widget(self.next)
        self._tick_ev = None

    def on_leave(self, *_):
        self._stop_timer()

    def start(self, s, t, name, limit_secs):
        self.s, self.t, self.name_ = s, t, name
        self.qs = ps.load(s, t, name)
        self.i, self.score, self.answered = 0, 0, 0
        self.limit = limit_secs
        self.left = limit_secs
        self.title.text = name
        self.over = False
        self._stop_timer()
        if limit_secs:
            self._tick_ev = Clock.schedule_interval(self._tick, 1)
        self._fmt_timer()
        self.show()

    def _stop_timer(self):
        if self._tick_ev:
            self._tick_ev.cancel(); self._tick_ev = None

    def _fmt_timer(self):
        if not self.limit:
            self.timer.text = "no limit"; self.timer.color = SUB; return
        h, r = divmod(max(self.left, 0), 3600)
        m, sec = divmod(r, 60)
        self.timer.text = ("%d:%02d:%02d" % (h, m, sec)) if h else ("%02d:%02d" % (m, sec))
        self.timer.color = RED if self.left <= 30 else AMBER

    def _tick(self, dt):
        self.left -= 1
        self._fmt_timer()
        if self.left <= 0:
            self.finish(timed_out=True)

    def show(self):
        q = self.qs[self.i]
        self.col.clear_widgets()
        self.counter.text = "Question %d / %d" % (self.i + 1, len(self.qs))
        stem = Panel(orientation="vertical", size_hint_y=None, padding=[dp(20), dp(18)])
        lbl = wrapped(q["stem"], color=AMBER_BRIGHT, size=15, font_name=theme.CONTENT_FONT)
        stem.add_widget(lbl)
        lbl.bind(height=lambda w, h: setattr(stem, "height", h + dp(40)))
        stem.height = dp(80)
        self.col.add_widget(stem)
        self.btns = {}
        for k, v in q["choices"].items():
            b = ChoiceButton(k, v)
            b.bind(on_release=lambda _b, k=k: self.answer(k))
            self.btns[k] = b
            self.col.add_widget(b)
        self.picked = False
        self.next.disabled = True
        self.next.opacity = .35
        self.next.text = "FINISH" if self.i == len(self.qs) - 1 else "NEXT >"

    def answer(self, k):
        if self.picked or self.over:
            return
        self.picked = True
        q = self.qs[self.i]
        self.answered += 1
        if k == q["correct"]:
            self.score += 1
            self.btns[k].mark("right")
            sfx.correct()
        else:
            self.btns[k].mark("wrong")
            self.btns[q["correct"]].mark("right")
            sfx.wrong()
        self.next.disabled = False
        self.next.opacity = 1

    def advance(self):
        if not self.picked:
            return
        if self.i == len(self.qs) - 1:
            self.finish()
        else:
            self.i += 1
            self.show()

    def finish(self, timed_out=False):
        if self.over:
            return
        self.over = True
        self._stop_timer()
        app = App.get_running_app()
        ps.record(self.s, self.t, self.name_, self.score, self.answered)
        xp = xp_logic.xp_for_quiz(self.score, self.answered) if self.answered else 0
        app.go("practice_list")
        app.practice_list.rebuild()
        reason = "Score %d/%d" % (self.score, self.answered)
        if timed_out:
            reason = "Time's up - " + reason + " answered"
        if xp > 0:
            app.award(xp, reason)
        else:
            toast("QUIZ OVER", [reason], color=SUB, sound=sfx.wrong)
