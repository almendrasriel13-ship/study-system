"""Notes stage: import PDFs/images per topic, view with zoom, rotate, page turn."""
import os
from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.scatter import Scatter
from kivy.uix.stencilview import StencilView

import notes_store as ns, sfx
from pdf_render import render, IMAGE_EXTS
from recall import pick_file, _scroll_list
from theme import Txt, Panel, GlowButton, AMBER_BRIGHT, SUB, RED, BG
from widgets import Page, ask_text, confirm, toast

PATTERNS = ["*.pdf", "*.png", "*.jpg", "*.jpeg", "*.bmp", "*.webp"]


class NotesListPage(Page):
    def __init__(self, **kw):
        super().__init__("NOTES", back="topic", name="notes_list", **kw)
        imp = GlowButton("+ IMPORT PDF / IMAGE")
        imp.bind(on_release=lambda *_: pick_file(self._imported, PATTERNS, "PDF or image"))
        self.body.add_widget(imp)
        sv, self.list = _scroll_list()
        self.body.add_widget(sv)

    @property
    def subject(self): return App.get_running_app().cur_subject

    @property
    def t(self): return App.get_running_app().cur_topic

    def set_topic(self, s, t):
        self.title.text = "NOTES / " + t
        self.rebuild()

    def _imported(self, path):
        fn, err = ns.import_file(self.subject, self.t, path)
        if err:
            toast("IMPORT FAILED", [err], color=RED, sound=sfx.wrong)
        else:
            sfx.correct(); self.rebuild()

    def rebuild(self):
        self.list.clear_widgets()
        files = ns.list_notes(self.subject, self.t)
        if not files:
            self.list.add_widget(Txt(color=SUB, size=13, halign="center", size_hint_y=None, height=dp(70),
                                     text="No notes yet.\nImport a PDF or an image."))
        app = App.get_running_app()
        for fn in files:
            kind = "IMAGE" if os.path.splitext(fn)[1].lower() in IMAGE_EXTS else "PDF"
            v = ns.get_view(self.subject, self.t, fn)
            card = Panel(orientation="vertical", size_hint_y=None, height=dp(130),
                         padding=[dp(18), dp(14)], spacing=dp(6))
            card.add_widget(Txt(bold=True, color=AMBER_BRIGHT, size=14, text=fn, shorten=True,
                                size_hint_y=None, height=dp(22)))
            sub = kind + ("  |  last page %d" % (v["page"] + 1) if kind == "PDF" and v["page"] else "")
            card.add_widget(Txt(color=SUB, size=11, size_hint_y=None, height=dp(16), text=sub))
            row = BoxLayout(spacing=dp(6))
            for label, f, col in (("OPEN", lambda fn=fn: app.open_note(fn), AMBER_BRIGHT),
                                  ("NAME", lambda fn=fn: ask_text("Rename note", os.path.splitext(fn)[0],
                                                                  lambda x, fn=fn: self._rename(fn, x)), AMBER_BRIGHT),
                                  ("DEL", lambda fn=fn: confirm("Delete note?", "'%s' will be removed." % fn,
                                                               lambda fn=fn: self._del(fn)), RED)):
                b = GlowButton(label, size=11, color=col, height=dp(40))
                b.bind(on_release=lambda _b, f=f: f())
                row.add_widget(b)
            card.add_widget(row)
            self.list.add_widget(card)

    def _rename(self, o, n):
        ns.rename(self.subject, self.t, o, n); self.rebuild()

    def _del(self, fn):
        ns.delete(self.subject, self.t, fn); self.rebuild()


class ClipBox(StencilView):
    """Viewport that clips the zoomed page so it never draws over the buttons."""


class NotesViewerPage(Page):
    def __init__(self, **kw):
        super().__init__("", back="notes_list", name="notes_view", **kw)
        self.view = ClipBox(size_hint=(1, 1))
        self.scatter = Scatter(do_rotation=False, do_scale=True, do_translation=True,
                               scale_min=.2, scale_max=8, auto_bring_to_front=False,
                               size_hint=(None, None))
        self.img = Image(allow_stretch=True, keep_ratio=False, size_hint=(None, None))
        self.scatter.add_widget(self.img)
        self.view.add_widget(self.scatter)
        self.body.add_widget(self.view)
        self.msg = Txt(color=RED, size=12, halign="center", size_hint_y=None, height=0)
        self.body.add_widget(self.msg)
        r1 = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        for label, f in (("ROTATE", self.rotate), ("-", lambda: self.zoom(1 / 1.3)),
                         ("+", lambda: self.zoom(1.3)), ("FIT", self.fit)):
            b = GlowButton(label, size=13, height=dp(46))
            b.bind(on_release=lambda _b, f=f: f())
            r1.add_widget(b)
        self.body.add_widget(r1)
        r2 = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        self.prev = GlowButton("< PAGE", size=12, height=dp(46))
        self.nxt = GlowButton("PAGE >", size=12, height=dp(46))
        self.prev.bind(on_release=lambda *_: self.turn(-1))
        self.nxt.bind(on_release=lambda *_: self.turn(1))
        self.pg = Txt(color=SUB, size=13, halign="center")
        r2.add_widget(self.prev); r2.add_widget(self.pg); r2.add_widget(self.nxt)
        self.body.add_widget(r2)
        self.view.bind(size=lambda *_: self.fit())

    # --- loading ---
    def open_file(self, s, t, fn):
        self.s, self.t_, self.fn = s, t, fn
        self.is_img = os.path.splitext(fn)[1].lower() in IMAGE_EXTS
        v = ns.get_view(s, t, fn)
        self.rot, self.page, self.count = v["rot"], v["page"], v["count"]
        self.title.text = os.path.splitext(fn)[0]
        self.show_page()

    def show_page(self):
        src = ns.path(self.s, self.t_, self.fn)
        self.msg.text, self.msg.height = "", 0
        if not self.is_img:
            out = ns.cache_png(self.s, self.t_, self.fn, self.page)
            if not os.path.exists(out) or self.count <= 1:
                n, err = render(src, self.page, out)
                if err:
                    self.msg.text, self.msg.height = err, dp(40)
                    self.img.source = ""
                    return
                self.count = n
            src = out
        self.img.source = src
        self.img.reload()
        Clock.schedule_once(lambda dt: self._sized(), 0)

    def _sized(self):
        tw, th = self.img.texture_size
        if not tw:
            Clock.schedule_once(lambda dt: self._sized(), .05); return
        self._ratio = th / float(tw)
        self.fit()
        self._label()

    def _label(self):
        if self.count == 0:
            self.pg.text = ""
        else:
            self.pg.text = "%d / %d" % (self.page + 1, max(self.count, self.page + 1))
        self.prev.disabled = self.page <= 0
        self.nxt.disabled = self.page >= self.count - 1
        self.prev.opacity = .35 if self.prev.disabled else 1
        self.nxt.opacity = .35 if self.nxt.disabled else 1

    # --- viewing controls ---
    def fit(self, *a):
        if not getattr(self, "_ratio", None) or self.view.width < 2:
            return
        vw, vh = self.view.size
        w = vw
        h = w * self._ratio
        self.scatter.scale = 1
        self.scatter.rotation = 0
        self.scatter.size = (w, h)
        self.img.size = (w, h)
        self.scatter.rotation = self.rot
        bw, bh = (h, w) if self.rot % 180 else (w, h)
        self.scatter.scale = min(vw / bw, vh / bh)
        self.scatter.center = self.view.center

    def rotate(self):
        self.rot = (self.rot + 90) % 360
        self.fit()
        self._save()

    def zoom(self, f):
        from kivy.graphics.transformation import Matrix
        new = self.scatter.scale * f
        if self.scatter.scale_min <= new <= self.scatter.scale_max:
            self.scatter.apply_transform(Matrix().scale(f, f, f), anchor=self.view.center)

    def turn(self, d):
        p = self.page + d
        if 0 <= p < self.count:
            self.page = p
            self.show_page()
            self._save()

    def _save(self):
        if getattr(self, "fn", None):
            ns.set_view(self.s, self.t_, self.fn, self.rot, self.page, self.count)

    def on_leave(self, *_):
        self._save()
