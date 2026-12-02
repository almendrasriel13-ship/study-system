"""Qt-free port of gamification.py. Same rules, same JSON fields."""
import datetime, json, os

LEVEL_XP_STEP = 100
POINTS_PER_CORRECT_ANSWER = 10
QUIZ_PERFECT_BONUS = 30
POINTS_PER_CARD_REVIEWED = 5
INACTIVITY_GRACE_DAYS = 1
DECAY_PER_DAY = 10
RANKS = [(1, "Circuit Novice"), (5, "Signal Apprentice"), (10, "Systems Technician"),
         (15, "Power Engineer"), (20, "Control Systems Master"),
         (30, "Chief Electrical Engineer")]

XP_FILE = "xp_data.json"
_dir = "."


def init(folder):
    global _dir
    _dir = folder
    os.makedirs(folder, exist_ok=True)


def _path():
    return os.path.join(_dir, XP_FILE)


def _today():
    return datetime.date.today()


def load():
    base = {"total_xp": 0, "last_active": None, "last_decay_check": None,
            "streak_days": 0, "longest_streak": 0}
    try:
        with open(_path(), encoding="utf-8") as f:
            base.update(json.load(f))
    except Exception:
        pass
    return base


def save(d):
    try:
        with open(_path(), "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2)
    except Exception:
        pass


def level_for_xp(xp): return xp // LEVEL_XP_STEP + 1
def progress_in_level(xp): return xp % LEVEL_XP_STEP


def rank_for_level(level):
    t = RANKS[0][1]
    for th, name in RANKS:
        if level >= th:
            t = name
    return t


def _touch(d):
    today = _today()
    last = d.get("last_active")
    if last == today.isoformat():
        pass
    elif last is None:
        d["streak_days"] = 1
    else:
        try:
            gap = (today - datetime.date.fromisoformat(last)).days
        except Exception:
            gap = None
        d["streak_days"] = d.get("streak_days", 0) + 1 if gap == 1 else 1
    d["longest_streak"] = max(d.get("longest_streak", 0), d["streak_days"])
    d["last_active"] = today.isoformat()
    return d


def add_xp(amount):
    """-> (total, new_level, leveled_up)"""
    d = load()
    old = level_for_xp(d["total_xp"])
    d["total_xp"] += amount
    _touch(d)
    save(d)
    new = level_for_xp(d["total_xp"])
    return d["total_xp"], new, new > old


def xp_for_quiz(score, total):
    a = score * POINTS_PER_CORRECT_ANSWER
    return a + QUIZ_PERFECT_BONUS if total > 0 and score == total else a


def xp_for_flashcards(n): return n * POINTS_PER_CARD_REVIEWED


def check_and_apply_decay():
    """-> (total_xp, xp_lost, streak, days_inactive)"""
    d = load()
    last = d.get("last_active")
    if not last or d.get("last_decay_check") == _today().isoformat():
        return d["total_xp"], 0, d["streak_days"], 0
    try:
        gap = (_today() - datetime.date.fromisoformat(last)).days
    except Exception:
        return d["total_xp"], 0, d["streak_days"], 0
    d["last_decay_check"] = _today().isoformat()
    if gap <= INACTIVITY_GRACE_DAYS:
        save(d)
        return d["total_xp"], 0, d["streak_days"], 0
    lost = min(d["total_xp"], (gap - INACTIVITY_GRACE_DAYS) * DECAY_PER_DAY)
    if lost > 0:
        d["total_xp"] -= lost
        d["streak_days"] = 0
    save(d)
    return d["total_xp"], lost, d["streak_days"], gap
