"""Flashcard sets per topic. Layout: <topic>/recall/<set>.json (+ .stats.json).
Set file: {"type": "worded"|"picture", "cards": [...]}
  worded card : {"title": str, "text": str}
  picture card: {"title": str, "image": "<file in recall/images>"}"""
import json, os, shutil, time
import data_store


def _dir(subject, topic):
    d = os.path.join(data_store.topic_dir(subject, topic), "recall")
    os.makedirs(os.path.join(d, "images"), exist_ok=True)
    return d


def _rw(path, default=None, write=None):
    if write is not None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(write, f, indent=2)
        return write
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def list_sets(subject, topic):
    d = _dir(subject, topic)
    out = []
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".json") and not fn.endswith(".stats.json"):
            name = fn[:-5]
            s = load(subject, topic, name)
            st = stats(subject, topic, name)
            out.append({"name": name, "type": s["type"], "count": len(s["cards"]),
                        "studied": st.get("times_studied", 0)})
    return out


def load(subject, topic, name):
    return _rw(os.path.join(_dir(subject, topic), name + ".json"),
               {"type": "worded", "cards": []})


def save(subject, topic, name, data):
    _rw(os.path.join(_dir(subject, topic), name + ".json"), write=data)


def stats(subject, topic, name):
    return _rw(os.path.join(_dir(subject, topic), name + ".stats.json"), {"times_studied": 0})


def mark_studied(subject, topic, name):
    st = stats(subject, topic, name)
    st["times_studied"] = st.get("times_studied", 0) + 1
    _rw(os.path.join(_dir(subject, topic), name + ".stats.json"), write=st)


def create(subject, topic, name, typ):
    name = name.strip().replace("/", "_").replace("\\", "_")
    p = os.path.join(_dir(subject, topic), name + ".json")
    if not name or os.path.exists(p):
        return None
    save(subject, topic, name, {"type": typ, "cards": []})
    return name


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


def import_image(subject, topic, src):
    """Copy a picked image into the topic's images folder; returns filename."""
    ext = os.path.splitext(src)[1].lower() or ".png"
    fn = "img_%d%s" % (int(time.time() * 1000), ext)
    shutil.copyfile(src, os.path.join(_dir(subject, topic), "images", fn))
    return fn


def image_path(subject, topic, fn):
    return os.path.join(_dir(subject, topic), "images", fn)
