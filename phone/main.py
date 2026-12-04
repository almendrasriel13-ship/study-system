"""Study System (phone): Dashboard -> Subject -> Topic -> Practice / Recall."""
import os
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.screenmanager import ScreenManager, Screen, FadeTransition
from kivy.uix.textinput import TextInput

import data_store, sfx, theme, xp_logic
from widgets import Page, ask_text, confirm, toast
from theme import (Txt, Panel, GlowButton, XPBar, LevelBadge, TEXT, AMBER,
                   AMBER_BRIGHT, SUB, GREEN, RED, BG, NAVY, DIM_VIOLET)

Window.clearcolor = BG
Window.softinput_mode = "below_target"  # keep text boxes above the phone keyboard


class Dashboard(Page):
    def __init__(self, **kw):
        super().__init__("STUDY SYSTEM", name="dash", **kw)
        banner = Panel(orientation="horizontal", size_hint_y=None, height=dp(112))
        self.badge = LevelBadge()
        banner.add_widget(self.badge)
        col = BoxLayout(orientation="vertical", spacing=dp(4))
        self.rank = Txt(bold=True, color=AMBER_BRIGHT, size=15)
        self.bar = XPBar()
        self.cap = Txt(color=SUB, size=11)
        self.streak = Txt(color=AMBER, size=12)
        for w in (self.rank, self.bar, self.cap, self.streak):
            col.add_widget(w)
        banner.add_widget(col)
        self.body.add_widget(banner)
        self.body.add_widget(Txt(color=SUB, size=13, text="CHOOSE A SUBJECT",
                                 size_hint_y=None, height=dp(30)))
        for s in data_store.SUBJECTS:
            b = GlowButton(s, size=18, height=dp(72))
            b.bind(on_release=lambda _b, s=s: App.get_running_app().open_subject(s))
            self.body.add_widget(b)
        self.body.add_widget(BoxLayout())  # spacer

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        d = xp_logic.load()
        xp = d["total_xp"]
        lv = xp_logic.level_for_xp(xp)
        pr = xp_logic.progress_in_level(xp)
        self.badge.level = lv
        self.rank.text = xp_logic.rank_for_level(lv)
        self.bar.maximum = xp_logic.LEVEL_XP_STEP
        self.bar.value = pr
        self.cap.text = "%d/%d XP  |  %d total" % (pr, xp_logic.LEVEL_XP_STEP, xp)
        self.streak.text = "%d-day streak" % d["streak_days"] if d["streak_days"] > 1 else ""


class SubjectPage(Page):
    def __init__(self, **kw):
        super().__init__("", back="dash", name="subject", **kw)
        self.subject = None
        add = GlowButton("+ ADD TOPIC")
        add.bind(on_release=lambda *_: ask_text("New topic", "", self._add))
        self.body.add_widget(add)
        sv = ScrollView(do_scroll_x=False)
        self.list = GridLayout(cols=1, spacing=dp(8), size_hint_y=None)
        self.list.bind(minimum_height=self.list.setter("height"))
        sv.add_widget(self.list)
        self.body.add_widget(sv)

    def set_subject(self, s):
        self.subject = s
        self.title.text = s
        self.rebuild()

    def rebuild(self):
        self.list.clear_widgets()
        ts = data_store.topics(self.subject)
        if not ts:
            self.list.add_widget(Txt(color=SUB, size=13, halign="center",
                                     text="No topics yet. Tap + ADD TOPIC.",
                                     size_hint_y=None, height=dp(60)))
        for t in ts:
            row = Panel(orientation="horizontal", size_hint_y=None, height=dp(84),
                        padding=[dp(18), dp(14)], spacing=dp(6))
            open_b = GlowButton(t, size=15, halign="left", padding=[dp(10), 0])
            open_b.bind(size=lambda w, _: setattr(w, "text_size", (w.width, None)))
            open_b.bind(on_release=lambda _b, t=t: App.get_running_app().open_topic(self.subject, t))
            ed = GlowButton("EDIT", size=11, size_hint_x=None, width=dp(58))
            ed.bind(on_release=lambda _b, t=t: ask_text("Rename topic", t, lambda n, t=t: self._rename(t, n)))
            de = GlowButton("DEL", size=11, size_hint_x=None, width=dp(54), color=RED)
            de.bind(on_release=lambda _b, t=t: confirm("Delete topic?", "'%s' and everything in it will be removed." % t, lambda t=t: self._del(t)))
            for w in (open_b, ed, de):
                row.add_widget(w)
            self.list.add_widget(row)

    def _add(self, n):
        data_store.add_topic(self.subject, n); self.rebuild()

    def _rename(self, o, n):
        data_store.rename_topic(self.subject, o, n); self.rebuild()

    def _del(self, t):
        data_store.delete_topic(self.subject, t); self.rebuild()


class TopicPage(Page):
    def __init__(self, **kw):
        super().__init__("", back="subject", name="topic", **kw)
        self.body.add_widget(Txt(color=SUB, size=12, text="Pick a tool for this topic",
                                 size_hint_y=None, height=dp(28)))
        for label, key in (("NOTES", "notes"), ("PRACTICE", "practice"), ("RECALL", "recall")):
            b = GlowButton(label, size=18, height=dp(78))
            b.bind(on_release=lambda _b, k=key: App.get_running_app().open_tool(k))
            self.body.add_widget(b)
        self.body.add_widget(BoxLayout())

    def set_topic(self, subject, topic):
        self.subject, self.topic_name = subject, topic
        self.title.text = topic


class StudyApp(App):
    title = "Study System"
    use_kivy_settings = False

    def open_settings(self, *args):
        """Kivy's built-in settings panel popped over the UI (menu key / F1). Disabled."""
        return False

    def display_settings(self, settings):
        return False

    BUILD = "stage3-c"

    def build(self):
        base = self.user_data_dir
        data_store.init(base)
        xp_logic.init(base)
        self.cur_subject = self.cur_topic = None
        self.sm = ScreenManager(transition=FadeTransition(duration=.18))
        self.dash, self.subj, self.topic = Dashboard(), SubjectPage(), TopicPage()
        from recall import RecallListPage, RecallEditPage, RecallStudyPage
        from practice import PracticeListPage, QuizPage
        from notes import NotesListPage, NotesViewerPage
        from game import GamePage
        self.game = GamePage()
        self.sm.add_widget(self.game)
        self.notes_list, self.notes_view = NotesListPage(), NotesViewerPage()
        for s in (self.notes_list, self.notes_view):
            self.sm.add_widget(s)
        self.practice_list, self.quiz = PracticeListPage(), QuizPage()
        for s in (self.practice_list, self.quiz):
            self.sm.add_widget(s)
        self.recall_list, self.recall_edit, self.recall_study = RecallListPage(), RecallEditPage(), RecallStudyPage()
        for s in (self.dash, self.subj, self.topic, self.recall_list, self.recall_edit, self.recall_study):
            self.sm.add_widget(s)
        Window.bind(on_keyboard=self._key)
        return self.sm

    def on_start(self):
        _, lost, _, days = xp_logic.check_and_apply_decay()
        self.dash.refresh()
        if lost > 0:
            toast("WELCOME BACK", ["Inactive for %d day(s)" % days, "Lost %d XP" % lost],
                  color=RED, sound=sfx.wrong)

    def on_pause(self):
        return True  # keep the app alive in the background

    def on_resume(self):
        """Coming back to the app: land on the home page, unless we are just
        returning from the phone's file picker (import) - then stay put."""
        import time
        Clock.schedule_once(self._redraw, .15)  # avoid a black screen after returning
        Clock.schedule_once(self._redraw, .6)
        if time.time() - getattr(self, "picker_at", 0) < 180:
            return
        if self.sm.current != "dash":
            self.go("dash")

    def _redraw(self, dt):
        try:
            Window.canvas.ask_update()
            self.sm.canvas.ask_update()
        except Exception:
            pass

    def go(self, name, direction="forward"):
        self.sm.current = name

    def open_subject(self, s):
        self.subj.set_subject(s); self.go("subject")

    def open_topic(self, s, t):
        self.cur_subject, self.cur_topic = s, t
        self.topic.set_topic(s, t); self.go("topic")

    def open_tool(self, key):
        s, t = self.cur_subject, self.cur_topic
        if key == "recall":
            self.recall_list.set_topic(s, t); self.go("recall_list")
        elif key == "notes":
            self.notes_list.set_topic(s, t); self.go("notes_list")
        elif key == "practice":
            self.practice_list.set_topic(s, t); self.go("practice_list")

    def open_game(self, s, t, n):
        self.game.start(s, t, n); self.go("recall_game")

    def open_note(self, fn):
        self.notes_view.open_file(self.cur_subject, self.cur_topic, fn); self.go("notes_view")

    def open_quiz(self, s, t, n, secs):
        self.quiz.start(s, t, n, secs); self.go("practice_quiz")

    def open_recall_edit(self, s, t, n):
        self.recall_edit.set_set(s, t, n); self.go("recall_edit")

    def open_study(self, s, t, n):
        self.recall_study.set_set(s, t, n); self.go("recall_study")

    def award(self, amount, reason=""):
        """Hook for later stages (quiz / flashcards)."""
        _, lvl, up = xp_logic.add_xp(amount)
        self.dash.refresh()
        lines = ["+%d XP" % amount] + ([reason] if reason else [])
        if up:
            lines.append("LEVEL %d - %s" % (lvl, xp_logic.rank_for_level(lvl)))
        toast("LEVEL UP!" if up else "EXPERIENCE GAINED", lines,
              sound=sfx.levelup if up else sfx.correct)

    def _key(self, win, key, *a):
        if key in (282, 1000):  # menu key / F1: would open Kivy settings
            return True
        if key == 27:  # Android back button / Esc
            back = {"subject": "dash", "topic": "subject", "recall_list": "topic", "recall_edit": "recall_list", "recall_study": "recall_list", "practice_list": "topic", "practice_quiz": "practice_list", "notes_list": "topic", "recall_game": "recall_list", "notes_view": "notes_list"}.get(self.sm.current)
            if back:
                self.go(back); return True
        return False


if __name__ == "__main__":
    StudyApp().run()
