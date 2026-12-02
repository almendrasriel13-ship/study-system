"""Quiz sets per topic: <topic>/practice/<set>.json (+ .stats.json).
Set file = [ {"stem": str, "choices": {"A":..,"B":..,"C":..,"D":..}, "correct": "A"} ]
Same format the desktop app saves, so files move between both."""
import json, os, shutil
import data_store


def _dir(subject, topic):
    d = os.path.join(data_store.topic_dir(subject, topic), "practice")
    os.makedirs(d, exist_ok=True)
    return d


def _read(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _write(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def validate(raw):
    """-> (questions, error). Accepts a list, or {"questions": [...]}."""
    if isinstance(raw, dict) and isinstance(raw.get("questions"), list):
        raw = raw["questions"]
    if not isinstance(raw, list) or not raw:
        return None, "File must contain a list of questions."
    out = []
    for i, q in enumerate(raw, 1):
        if not isinstance(q, dict):
            return None, "Question %d is not an object." % i
        stem, ch, ans = q.get("stem"), q.get("choices"), q.get("correct")
        if not isinstance(stem, str) or not stem.strip():
            return None, "Question %d has no 'stem'." % i
        if not isinstance(ch, dict) or len(ch) < 2:
            return None, "Question %d needs 'choices' (A, B, C, D)." % i
        ch = {str(k).strip().upper(): str(v) for k, v in ch.items()}
        ans = str(ans).strip().upper()
        if ans not in ch:
            return None, "Question %d: 'correct' must be one of %s." % (i, ", ".join(sorted(ch)))
        out.append({"stem": stem.strip(), "choices": dict(sorted(ch.items())), "correct": ans})
    return out, None


def list_sets(subject, topic):
    d = _dir(subject, topic)
    res = []
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".json") and not fn.endswith(".stats.json"):
            n = fn[:-5]
            st = stats(subject, topic, n)
            res.append({"name": n, "count": len(load(subject, topic, n)), **st})
    return res


def load(subject, topic, name):
    return _read(os.path.join(_dir(subject, topic), name + ".json"), [])


def stats(subject, topic, name):
    s = {"attempts": 0, "best_score": None, "best_total": 0, "last_score": None, "last_total": 0}
    s.update(_read(os.path.join(_dir(subject, topic), name + ".stats.json"), {}))
    return s


def record(subject, topic, name, score, answered):
    s = stats(subject, topic, name)
    s["attempts"] += 1
    s["last_score"], s["last_total"] = score, answered
    pct = score / answered if answered else 0
    bpct = (s["best_score"] / s["best_total"]) if s["best_score"] is not None and s["best_total"] else -1
    if pct > bpct:
        s["best_score"], s["best_total"] = score, answered
    _write(os.path.join(_dir(subject, topic), name + ".stats.json"), s)


def import_file(subject, topic, src):
    """-> (name, error)"""
    try:
        with open(src, encoding="utf-8-sig") as f:
            raw = json.load(f)
    except Exception as e:
        return None, "Not a valid JSON file (%s)." % type(e).__name__
    qs, err = validate(raw)
    if err:
        return None, err
    base = os.path.splitext(os.path.basename(src))[0].strip() or "Quiz"
    name, k = base, 2
    while os.path.exists(os.path.join(_dir(subject, topic), name + ".json")):
        name = "%s (%d)" % (base, k); k += 1
    _write(os.path.join(_dir(subject, topic), name + ".json"), qs)
    return name, None


def export_dir():
    for p in ("/storage/emulated/0/Download", os.path.expanduser("~/Downloads")):
        if os.path.isdir(p):
            return p
    p = os.path.expanduser("~/StudySystem_exports")
    os.makedirs(p, exist_ok=True)
    return p


def export_set(subject, topic, name):
    """Copy set json to Downloads; returns destination path."""
    src = os.path.join(_dir(subject, topic), name + ".json")
    try:
        dst = os.path.join(export_dir(), name + ".json")
        shutil.copyfile(src, dst)
    except Exception:  # Android scoped storage may refuse Download: use app folder
        out = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(src))), "exports")
        os.makedirs(out, exist_ok=True)
        dst = os.path.join(out, name + ".json")
        shutil.copyfile(src, dst)
    return dst


def rename(subject, topic, old, new):
    new = new.strip().replace("/", "_").replace("\\", "_")
    d = _dir(subject, topic)
    if not new or os.path.exists(os.path.join(d, new + ".json")):
        return False
    for ext in (".json", ".stats.json"):
        if os.path.exists(os.path.join(d, old + ext)):
            os.rename(os.path.join(d, old + ext), os.path.join(d, new + ext))
    return True


def delete(subject, topic, name):
    d = _dir(subject, topic)
    for ext in (".json", ".stats.json"):
        try:
            os.remove(os.path.join(d, name + ext))
        except OSError:
            pass
