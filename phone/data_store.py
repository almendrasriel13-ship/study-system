"""Subjects -> topics, stored in study_topics.json (same shape as desktop)."""
import json, os, re

SUBJECTS = ["MATH", "ESAS", "EE MAJOR"]
_dir = "."


def init(folder):
    global _dir
    _dir = folder
    os.makedirs(folder, exist_ok=True)


def _file():
    return os.path.join(_dir, "study_topics.json")


def _load():
    try:
        with open(_file(), encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    for s in SUBJECTS:
        d.setdefault(s, [])
    return d


def _save(d):
    with open(_file(), "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2)


def topics(subject):
    return list(_load()[subject])


def add_topic(subject, name):
    name = name.strip()
    d = _load()
    if name and name not in d[subject]:
        d[subject].append(name)
        _save(d)
        os.makedirs(topic_dir(subject, name), exist_ok=True)
        return True
    return False


def rename_topic(subject, old, new):
    new = new.strip()
    d = _load()
    if not new or new in d[subject] or old not in d[subject]:
        return False
    d[subject][d[subject].index(old)] = new
    _save(d)
    o, n = topic_dir(subject, old), topic_dir(subject, new)
    if os.path.isdir(o):
        os.rename(o, n)
    return True


def delete_topic(subject, name):
    import shutil
    d = _load()
    if name in d[subject]:
        d[subject].remove(name)
        _save(d)
        shutil.rmtree(topic_dir(subject, name), ignore_errors=True)


def topic_dir(subject, name):
    slug = re.sub(r"[^\w\-]+", "_", name).strip("_") or "topic"
    return os.path.join(_dir, "topics", re.sub(r"\W+", "_", subject), slug)
