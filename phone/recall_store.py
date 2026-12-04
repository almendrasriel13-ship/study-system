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
                        "studied": st.get("times_studied", 0),
                        "best_game": st.get("best_game"),
                        "best_stars": st.get("best_stars", 0)})
    return out


def load(subject, topic, name):
    return _rw(os.path.join(_dir(subject, topic), name + ".json"),
               {"type": "worded", "cards": []})


def save(subject, topic, name, data):
    _rw(os.path.join(_dir(subject, topic), name + ".json"), write=data)


def stats(subject, topic, name):
    return _rw(os.path.join(_dir(subject, topic), name + ".stats.json"), {"times_studied": 0})


def record_game(subject, topic, name, score, stars=0):
    st = stats(subject, topic, name)
    st["games_played"] = st.get("games_played", 0) + 1
    st["best_game"] = max(st.get("best_game", 0), score)
    st["best_stars"] = max(st.get("best_stars", 0), stars)
    _rw(os.path.join(_dir(subject, topic), name + ".stats.json"), write=st)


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


# ---------------- JSON import / export ----------------
import base64


def validate(raw):
    """-> (type, cards, error). Accepts {"type":..,"cards":[..]} or a bare list.
    worded card : {"title","text"}
    picture card: {"title","image_b64","ext"}  (image embedded so one file carries everything)"""
    typ = None
    if isinstance(raw, dict):
        typ = raw.get("type")
        raw = raw.get("cards")
    if not isinstance(raw, list) or not raw:
        return None, None, "File must contain a list of cards."
    if typ not in ("worded", "picture"):
        typ = "picture" if any(isinstance(c, dict) and (c.get("image_b64") or c.get("image")) for c in raw) else "worded"
    cards = []
    for i, c in enumerate(raw, 1):
        if not isinstance(c, dict) or not str(c.get("title", "")).strip():
            return None, None, "Card %d has no 'title'." % i
        title = str(c["title"]).strip()
        if typ == "worded":
            text = str(c.get("text", c.get("definition", ""))).strip()
            if not text:
                return None, None, "Card %d has no 'text'." % i
            cards.append({"title": title, "text": text})
        else:
            if not c.get("image_b64"):
                return None, None, ("Card %d has no embedded 'image_b64'. Picture sets must be "
                                    "exported from this app (images are stored inside the file)." % i)
            cards.append({"title": title, "image_b64": c["image_b64"], "ext": str(c.get("ext", ".png"))})
    return typ, cards, None


def import_file(subject, topic, src):
    """-> (name, error)"""
    try:
        with open(src, encoding="utf-8-sig") as f:
            raw = json.load(f)
    except Exception as e:
        return None, "Not a valid JSON file (%s)." % type(e).__name__
    typ, cards, err = validate(raw)
    if err:
        return None, err
    d = _dir(subject, topic)
    out = []
    for c in cards:
        if typ == "worded":
            out.append(c)
        else:
            try:
                data = base64.b64decode(c["image_b64"])
            except Exception:
                return None, "A picture could not be decoded."
            ext = c["ext"] if c["ext"].startswith(".") else "." + c["ext"]
            fn = "img_%d_%d%s" % (int(time.time() * 1000), len(out), ext)
            with open(os.path.join(d, "images", fn), "wb") as f:
                f.write(data)
            out.append({"title": c["title"], "image": fn})
    base = os.path.splitext(os.path.basename(src))[0].strip() or "Set"
    name, k = base, 2
    while os.path.exists(os.path.join(d, name + ".json")):
        name = "%s (%d)" % (base, k); k += 1
    save(subject, topic, name, {"type": typ, "cards": out})
    return name, None


def _export_dir():
    for p in ("/storage/emulated/0/Download", os.path.expanduser("~/Downloads")):
        if os.path.isdir(p):
            return p
    p = os.path.expanduser("~/StudySystem_exports")
    os.makedirs(p, exist_ok=True)
    return p


def export_set(subject, topic, name):
    """Writes <name>.json (pictures embedded as base64). Returns path."""
    s = load(subject, topic, name)
    cards = []
    for c in s["cards"]:
        if s["type"] == "picture":
            p = image_path(subject, topic, c.get("image", ""))
            try:
                with open(p, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("ascii")
            except OSError:
                continue
            cards.append({"title": c["title"], "image_b64": b64,
                          "ext": os.path.splitext(p)[1] or ".png"})
        else:
            cards.append({"title": c["title"], "text": c.get("text", "")})
    data = {"type": s["type"], "cards": cards}
    try:
        dst = os.path.join(_export_dir(), name + ".json")
        _rw(dst, write=data)
    except Exception:
        out = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(_dir(subject, topic)))), "exports")
        os.makedirs(out, exist_ok=True)
        dst = os.path.join(out, name + ".json")
        _rw(dst, write=data)
    return dst
