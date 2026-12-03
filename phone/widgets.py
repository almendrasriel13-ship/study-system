"""Shared UI helpers: Page, themed prompts, toast."""
from kivy.app import App
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.modalview import ModalView
from kivy.uix.screenmanager import Screen
from kivy.uix.textinput import TextInput

import sfx, theme
from theme import Txt, Panel, GlowButton, TEXT, AMBER, SUB, RED, NAVY


def _ti(text, multiline=False, h=44):
    return TextInput(text=text, multiline=multiline, size_hint_y=None, height=dp(h),
                     font_name=theme.CONTENT_FONT, font_size=sp(15), foreground_color=TEXT,
                     background_color=NAVY, cursor_color=AMBER, padding=[dp(10)] * 4)


def ask_fields(title, fields, on_ok, ok_text="SAVE"):
    """fields: [(label, initial, multiline)] -> on_ok(list_of_strings)."""
    hs = [dp(110) if f[2] else dp(44) for f in fields]
    total = dp(30) + sum(h + dp(22) for h in hs) + dp(52) + dp(60)
    mv = ModalView(size_hint=(.92, None), height=total, background="",
                   background_color=(0, 0, 0, .65), auto_dismiss=False)
    p = Panel(orientation="vertical", solid=True)
    p.add_widget(Txt(bold=True, color=AMBER, size=16, text=title, size_hint_y=None, height=dp(30)))
    tis = []
    for (lab, init, ml), h in zip(fields, hs):
        p.add_widget(Txt(color=SUB, size=11, text=lab, size_hint_y=None, height=dp(18)))
        t = _ti(init, ml, h / dp(1)); tis.append(t); p.add_widget(t)
    row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(52))
    ok, no = GlowButton(ok_text), GlowButton("CANCEL")
    row.add_widget(no); row.add_widget(ok); p.add_widget(row)
    mv.add_widget(p)
    no.bind(on_release=lambda *_: mv.dismiss())
    ok.bind(on_release=lambda *_: (mv.dismiss(), on_ok([t.text for t in tis])))
    mv.open()
    tis[0].focus = True


class Page(Screen):
    """Screen with a title bar (optional back button) and a body box."""
    def __init__(self, title, back=None, **kw):
        super().__init__(**kw)
        root = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        head = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        if back:
            b = GlowButton("<", size=18, size_hint_x=None, width=dp(52))
            b.bind(on_release=lambda *_: App.get_running_app().go(back, "back"))
            head.add_widget(b)
        self.title = Txt(bold=True, color=AMBER, size=20, text=title)
        head.add_widget(self.title)
        root.add_widget(head)
        self.body = BoxLayout(orientation="vertical", spacing=dp(10))
        root.add_widget(self.body)
        self.add_widget(root)


def ask_text(title, initial, on_ok):
    """Themed text prompt (add / rename)."""
    mv = ModalView(size_hint=(.9, None), height=dp(210), background="",
                   background_color=(0, 0, 0, .65), auto_dismiss=False)
    p = Panel(orientation="vertical", solid=True)
    p.add_widget(Txt(bold=True, color=AMBER, size=16, text=title,
                     size_hint_y=None, height=dp(30)))
    ti = TextInput(text=initial, multiline=False, size_hint_y=None, height=dp(44),
                   font_name=theme.FONT, font_size=sp(15), foreground_color=TEXT,
                   background_color=NAVY, cursor_color=AMBER, padding=[dp(10)] * 4)
    p.add_widget(ti)
    row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(52))
    ok, no = GlowButton("SAVE"), GlowButton("CANCEL")
    row.add_widget(no); row.add_widget(ok)
    p.add_widget(row)
    mv.add_widget(p)
    no.bind(on_release=lambda *_: mv.dismiss())
    def go(*_):
        mv.dismiss(); on_ok(ti.text)
    ok.bind(on_release=go)
    ti.bind(on_text_validate=go)
    mv.open()
    ti.focus = True


def confirm(title, msg, on_yes):
    mv = ModalView(size_hint=(.9, None), height=dp(190), background="",
                   background_color=(0, 0, 0, .65), auto_dismiss=False)
    p = Panel(orientation="vertical", solid=True)
    p.add_widget(Txt(bold=True, color=RED, size=16, text=title, size_hint_y=None, height=dp(30)))
    p.add_widget(Txt(color=TEXT, size=13, text=msg))
    row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(52))
    y, n = GlowButton("DELETE"), GlowButton("CANCEL")
    row.add_widget(n); row.add_widget(y)
    p.add_widget(row)
    mv.add_widget(p)
    n.bind(on_release=lambda *_: mv.dismiss())
    y.bind(on_release=lambda *_: (mv.dismiss(), on_yes()))
    mv.open()


def toast(title, lines, color=AMBER, sound=None):
    """XP / level-up / decay popup."""
    if sound:
        sound()
    mv = ModalView(size_hint=(.88, None), height=dp(150 + 30 * len(lines)),
                   background="", background_color=(0, 0, 0, .65))
    p = Panel(orientation="vertical", solid=True)
    p.add_widget(Txt(bold=True, color=color, size=18, text=title, halign="center",
                     size_hint_y=None, height=dp(34)))
    for t in lines:
        p.add_widget(Txt(color=TEXT, size=14, text=t, halign="center",
                         size_hint_y=None, height=dp(28)))
    b = GlowButton("GOT IT")
    b.bind(on_release=lambda *_: mv.dismiss())
    p.add_widget(b)
    mv.add_widget(p)
    mv.open()


