"""Recall stage: flashcard set list -> edit cards -> study (flip, reverse)."""
import os
from kivy.animation import Animation
from kivy.app import App
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

import recall_store as rs, sfx, theme, xp_logic
from kivy.clock import Clock
from theme import Txt, Panel, GlowButton, TEXT, AMBER, AMBER_BRIGHT, SUB, GREEN, RED
from widgets import Page, ask_text, confirm, toast, ask_fields


def _scroll_list():
    sv = ScrollView(do_scroll_x=False)
    g = GridLayout(cols=1, spacing=dp(8), size_hint_y=None)
    g.bind(minimum_height=g.setter("height"))
    sv.add_widget(g)
    return sv, g


IMG_PATTERNS = ["*.png", "*.jpg", "*.jpeg", "*.bmp", "*.webp"]


def pick_image(on_pick):
    pick_file(on_pick, IMG_PATTERNS, "Images")


def pick_file(on_pick, patterns, label="Files"):
    """Android: system picker via plyer if present. Otherwise Kivy file browser."""
    import time
    App.get_running_app().picker_at = time.time()  # so on_resume doesn't jump home
    try:
        from plyer import filechooser
        filechooser.open_file(filters=[[label] + list(patterns)],
                              on_selection=lambda sel: sel and Clock.schedule_once(
                                  lambda dt: on_pick(sel[0]), 0))  # back on the UI thread
        return
    except Exception:
        pass
    mv = ModalView(size_hint=(.96, .85), background="", background_color=(0, 0, 0, .7))
    p = Panel(orientation="vertical", solid=True)
    fc = FileChooserListView(path=os.path.expanduser("~"),
                             filters=list(patterns))
    p.add_widget(fc)
    row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
    no, ok = GlowButton("CANCEL"), GlowButton("USE FILE")
    row.add_widget(no); row.add_widget(ok); p.add_widget(row)
    mv.add_widget(p)
    no.bind(on_release=lambda *_: mv.dismiss())
    def go(*_):
        if fc.selection:
            mv.dismiss(); on_pick(fc.selection[0])
    ok.bind(on_release=go)
    mv.open()


class RecallListPage(Page):
    def __init__(self, **kw):
        super().__init__("RECALL", back="topic", name="recall_list", **kw)
        row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        w = GlowButton("+ WORDED SET", size=13)
        pic = GlowButton("+ PICTURE SET", size=13)
        w.bind(on_release=lambda *_: ask_text("New worded set", "", lambda n: self._new(n, "worded")))
        pic.bind(on_release=lambda *_: ask_text("New picture set", "", lambda n: self._new(n, "picture")))
        row.add_widget(w); row.add_widget(pic)
        self.body.add_widget(row)
        imp = GlowButton("+ IMPORT SET (.json)", size=13)
        imp.bind(on_release=lambda *_: pick_file(self._imported, ["*.json"], "JSON"))
        self.body.add_widget(imp)
        sv, self.list = _scroll_list()
        self.body.add_widget(sv)

    @property
    def subject(self): return App.get_running_app().cur_subject

    @property
    def topic_name(self): return App.get_running_app().cur_topic

    def set_topic(self, s, t):
        self.title.text = "RECALL / " + t
        self.rebuild()

    def rebuild(self):
        self.list.clear_widgets()
        sets = rs.list_sets(self.subject, self.topic_name)
        if not sets:
            self.list.add_widget(Txt(color=SUB, size=13, halign="center", size_hint_y=None, height=dp(70),
                                     text="No flashcard sets yet.\nCreate a worded or picture set."))
        app = App.get_running_app()
        for s in sets:
            card = Panel(orientation="vertical", size_hint_y=None, height=dp(176),
                         padding=[dp(18), dp(14)], spacing=dp(6))
            tag = "PICTURE" if s["type"] == "picture" else "WORDED"
            card.add_widget(Txt(bold=True, color=AMBER_BRIGHT, size=15, text=s["name"],
                                size_hint_y=None, height=dp(22)))
            stars = ("  " + "\u2605" * s["best_stars"] + "\u2606" * (3 - s["best_stars"])) if s.get("best_stars") else ""
            card.add_widget(Txt(color=SUB, size=11, size_hint_y=None, height=dp(16), font_name=theme.CONTENT_FONT,
                                text="%s | %d cards | studied %dx%s%s" % (
                                    tag, s["count"], s["studied"],
                                    (" | best %d" % s["best_game"]) if s.get("best_game") else "", stars)))
            row = BoxLayout(spacing=dp(6))
            row2 = BoxLayout(spacing=dp(6))
            n = s["name"]
            for label, fn, col in (("STUDY", lambda n=n: app.open_study(self.subject, self.topic_name, n), AMBER_BRIGHT),
                                   ("PLAY", lambda n=n: self._play(n), GREEN),
                                   ("EDIT", lambda n=n: app.open_recall_edit(self.subject, self.topic_name, n), AMBER_BRIGHT),
                                   ("EXPORT", lambda n=n: self._export(n), AMBER_BRIGHT),
                                   ("NAME", lambda n=n: ask_text("Rename set", n, lambda x, n=n: self._rename(n, x)), AMBER_BRIGHT),
                                   ("DEL", lambda n=n: confirm("Delete set?", "'%s' and its cards will be removed." % n, lambda n=n: self._del(n)), RED)):
                b = GlowButton(label, size=11, color=col, height=dp(40))
                b.bind(on_release=lambda _b, fn=fn: fn())
                (row if label in ("STUDY", "PLAY") else row2).add_widget(b)
            card.add_widget(row)
            card.add_widget(row2)
            self.list.add_widget(card)

    def _play(self, name):
        if len(rs.load(self.subject, self.topic_name, name)["cards"]) < 2:
            toast("NEED MORE CARDS", ["Add at least 2 cards to play."], color=RED, sound=sfx.wrong); return
        App.get_running_app().open_game(self.subject, self.topic_name, name)

    def _imported(self, path):
        name, err = rs.import_file(self.subject, self.topic_name, path)
        if err:
            toast("IMPORT FAILED", [err], color=RED, sound=sfx.wrong)
        else:
            sfx.correct(); self.rebuild()

    def _export(self, name):
        try:
            toast("EXPORTED", ["Saved to:", rs.export_set(self.subject, self.topic_name, name)],
                  color=SUB, sound=sfx.correct)
        except Exception as e:
            toast("EXPORT FAILED", [str(e)], color=RED, sound=sfx.wrong)

    def _new(self, name, typ):
        if rs.create(self.subject, self.topic_name, name, typ) is None:
            toast("NAME TAKEN", ["Pick a different name."], color=RED); return
        self.rebuild()

    def _rename(self, o, n):
        rs.rename(self.subject, self.topic_name, o, n); self.rebuild()

    def _del(self, n):
        rs.delete(self.subject, self.topic_name, n); self.rebuild()


class RecallEditPage(Page):
    def __init__(self, **kw):
        super().__init__("", back="recall_list", name="recall_edit", **kw)
        self.add_btn = GlowButton("+ ADD CARD")
        self.add_btn.bind(on_release=lambda *_: self.add_card())
        self.body.add_widget(self.add_btn)
        sv, self.list = _scroll_list()
        self.body.add_widget(sv)

    def set_set(self, s, t, name):
        self.subject, self.t, self.name_ = s, t, name
        self.title.text = name
        self.rebuild()

    def rebuild(self):
        self.data = rs.load(self.subject, self.t, self.name_)
        self.list.clear_widgets()
        pic = self.data["type"] == "picture"
        if not self.data["cards"]:
            self.list.add_widget(Txt(color=SUB, size=13, halign="center", size_hint_y=None,
                                     height=dp(60), text="No cards yet."))
        for i, c in enumerate(self.data["cards"]):
            h = dp(150) if pic else dp(110)
            p = Panel(orientation="vertical", size_hint_y=None, height=h,
                      padding=[dp(18), dp(14)], spacing=dp(4))
            p.add_widget(Txt(color=AMBER_BRIGHT, size=14, text=c["title"], font_name=theme.CONTENT_FONT,
                             size_hint_y=None, height=dp(22), shorten=True))
            if pic:
                ip = rs.image_path(self.subject, self.t, c.get("image", ""))
                if os.path.exists(ip):
                    p.add_widget(Image(source=ip, fit_mode="contain"))
                else:
                    p.add_widget(Txt(color=RED, size=11, text="(image missing)"))
            else:
                p.add_widget(Txt(color=TEXT, size=12, text=c.get("text", "")[:80], max_lines=2, font_name=theme.CONTENT_FONT))
            row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(6))
            e, d = GlowButton("EDIT", size=11, height=dp(34)), GlowButton("DEL", size=11, height=dp(34), color=RED)
            e.bind(on_release=lambda _b, i=i: self.edit_card(i))
            d.bind(on_release=lambda _b, i=i: self.del_card(i))
            row.add_widget(e); row.add_widget(d); p.add_widget(row)
            self.list.add_widget(p)

    def _save(self):
        rs.save(self.subject, self.t, self.name_, self.data); self.rebuild()

    def add_card(self):
        if self.data["type"] == "worded":
            ask_fields("New card", [("Title (front)", "", False), ("Definition (back)", "", True)],
                       lambda v: self._put(None, {"title": v[0].strip(), "text": v[1].strip()}))
        else:
            ask_fields("New picture card", [("Title (front)", "", False)],
                       lambda v: pick_image(lambda src: self._put(None, {
                           "title": v[0].strip(),
                           "image": rs.import_image(self.subject, self.t, src)})),
                       ok_text="PICK IMAGE")

    def edit_card(self, i):
        c = self.data["cards"][i]
        if self.data["type"] == "worded":
            ask_fields("Edit card", [("Title (front)", c["title"], False), ("Definition (back)", c.get("text", ""), True)],
                       lambda v: self._put(i, {"title": v[0].strip(), "text": v[1].strip()}))
        else:
            def after(v):
                self._put(i, {"title": v[0].strip(), "image": c.get("image", "")})
            ask_fields("Edit picture card", [("Title (front)", c["title"], False)], after)

    def _put(self, i, card):
        if not card["title"]:
            return
        if i is None:
            self.data["cards"].append(card)
        else:
            self.data["cards"][i] = card
        self._save()

    def del_card(self, i):
        confirm("Delete card?", "This can't be undone.", lambda: (self.data["cards"].pop(i), self._save()))


class RecallStudyPage(Page):
    def __init__(self, **kw):
        super().__init__("", back="recall_list", name="recall_study", **kw)
        self.counter = Txt(color=SUB, size=12, halign="center", size_hint_y=None, height=dp(22))
        self.body.add_widget(self.counter)
        self.card = Panel(orientation="vertical", padding=[dp(26)] * 4)
        self.face = Txt(color=AMBER_BRIGHT, size=20, halign="center", valign="middle", font_name=theme.CONTENT_FONT)
        self.pic = Image(fit_mode="contain")
        self.hint = Txt(color=SUB, size=11, halign="center", size_hint_y=None, height=dp(20),
                        text="tap card to flip")
        self.card.add_widget(self.face)
        self.body.add_widget(self.card)
        self.body.add_widget(self.hint)
        self.card.bind(on_touch_up=self._touch)
        rev = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        self.rev_btn = GlowButton("REVERSE: OFF", size=12, height=dp(44))
        self.rev_btn.bind(on_release=self.toggle_rev)
        rev.add_widget(self.rev_btn)
        self.body.add_widget(rev)
        nav = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8))
        self.prev = GlowButton("< PREV"); self.next = GlowButton("NEXT >")
        self.prev.bind(on_release=lambda *_: self.step(-1))
        self.next.bind(on_release=lambda *_: self.step(1))
        nav.add_widget(self.prev); nav.add_widget(self.next)
        self.body.add_widget(nav)

    def set_set(self, s, t, name):
        self.subject, self.t, self.name_ = s, t, name
        self.data = rs.load(s, t, name)
        self.cards = self.data["cards"]
        self.pictype = self.data["type"] == "picture"
        self.i, self.flipped, self.reverse, self.done = 0, False, False, False
        self.title.text = name
        self.rev_btn.text = "REVERSE: OFF"
        if not self.cards:
            toast("EMPTY SET", ["Add some cards first (EDIT)."], color=SUB)
        self.show()

    def toggle_rev(self, *_):
        self.reverse = not self.reverse
        self.rev_btn.text = "REVERSE: " + ("ON" if self.reverse else "OFF")
        self.flipped = False
        self.show()

    def _touch(self, w, touch):
        if w.collide_point(*touch.pos) and touch.grab_current is None and not touch.is_mouse_scrolling:
            if abs(touch.dx) < 2 and abs(touch.dy) < 2 and self.cards:
                self.flip()

    def _front_is_title(self):
        return not (self.pictype and self.reverse) and not (not self.pictype and self.reverse)

    def flip(self):
        self.flipped = not self.flipped
        sfx.click()
        a = Animation(opacity=0, duration=.09)
        a.bind(on_complete=lambda *_: (self.show(), Animation(opacity=1, duration=.12).start(self.card)))
        a.start(self.card)

    def show(self):
        self.card.remove_widget(self.face)
        if self.pic.parent:
            self.card.remove_widget(self.pic)
        if not self.cards:
            self.counter.text = "0 / 0"
            self.face.text = "No cards"
            self.card.add_widget(self.face)
            return
        c = self.cards[self.i]
        self.counter.text = "%d / %d" % (self.i + 1, len(self.cards))
        # normal: title front, content back. reverse: content front, title back.
        showing_title = (not self.flipped) != self.reverse
        if showing_title:
            self.face.text = c["title"]
            self.card.add_widget(self.face)
        elif self.pictype:
            self.pic.source = rs.image_path(self.subject, self.t, c.get("image", ""))
            self.pic.reload()
            self.card.add_widget(self.pic)
        else:
            self.face.text = c.get("text", "")
            self.card.add_widget(self.face)
        self.face.color = AMBER_BRIGHT if showing_title else TEXT
        self.next.text = "FINISH" if self.i == len(self.cards) - 1 else "NEXT >"

    def step(self, d):
        if not self.cards:
            return
        if d > 0 and self.i == len(self.cards) - 1:
            self.finish(); return
        self.i = max(0, min(len(self.cards) - 1, self.i + d))
        self.flipped = False
        self.show()

    def finish(self):
        n = len(self.cards)
        rs.mark_studied(self.subject, self.t, self.name_)
        app = App.get_running_app()
        app.go("recall_list")
        app.recall_list.rebuild()
        app.award(xp_logic.xp_for_flashcards(n), "Flashcards: %d cards" % n)
