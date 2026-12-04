"""Sound effects. Same filenames as desktop: replace the files to re-skin."""
import os
from kivy.core.audio import SoundLoader

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
FILES = {"click": ("sfx_click.wav", .5), "correct": ("sfx_correct.wav", .6),
         "wrong": ("sfx_wrong.wav", .6), "levelup": ("sfx_levelup.wav", .6),
         "alarm": ("radioactive_alarm.mp3", 1.0)}
_cache = {}


def _get(name):
    if name not in _cache:
        fn, vol = FILES[name]
        s = SoundLoader.load(os.path.join(ASSETS, fn))
        if s:
            s.volume = vol
        _cache[name] = s
    return _cache[name]


def play(name, pitch=1.0):
    s = _get(name)
    if s:
        s.stop()
        try:
            s.pitch = pitch   # SDL2 audio only; ignored elsewhere
        except Exception:
            pass
        s.play()


def click(): play("click")
def correct(): play("correct")
def wrong(): play("wrong")
def levelup(): play("levelup")


def alarm_start():
    s = _get("alarm")
    if s:
        s.loop = True
        s.play()


def alarm_stop():
    s = _get("alarm")
    if s:
        s.loop = False
        s.stop()
