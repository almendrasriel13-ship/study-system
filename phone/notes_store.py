"""Notes (PDF / image files) per topic: <topic>/notes/<file>. View settings in .meta.json."""
import json, os, shutil
import data_store
from pdf_render import IMAGE_EXTS

OK_EXTS = (".pdf",) + IMAGE_EXTS


def _dir(subject, topic):
    d = os.path.join(data_store.topic_dir(subject, topic), "notes")
    os.makedirs(os.path.join(d, ".cache"), exist_ok=True)
    return d


def path(subject, topic, fn):
    return os.path.join(_dir(subject, topic), fn)


def list_notes(subject, topic):
    d = _dir(subject, topic)
    return sorted(f for f in os.listdir(d)
                  if not f.startswith(".") and os.path.splitext(f)[1].lower() in OK_EXTS)


def import_file(subject, topic, src):
    """-> (filename, error)"""
    ext = os.path.splitext(src)[1].lower()
    if ext not in OK_EXTS:
        return None, "Pick a PDF or an image (png, jpg)."
    if not os.path.isfile(src):
        return None, "That file can't be read. Try picking it from Downloads."
    d = _dir(subject, topic)
    base = os.path.splitext(os.path.basename(src))[0]
    fn, k = base + ext, 2
    while os.path.exists(os.path.join(d, fn)):
        fn = "%s (%d)%s" % (base, k, ext); k += 1
    shutil.copyfile(src, os.path.join(d, fn))
    return fn, None


def _meta_file(subject, topic):
    return os.path.join(_dir(subject, topic), ".meta.json")


def _meta(subject, topic):
    try:
        with open(_meta_file(subject, topic), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def get_view(subject, topic, fn):
    m = _meta(subject, topic).get(fn, {})
    return {"rot": m.get("rot", 0), "page": m.get("page", 0), "count": m.get("count", 1)}


def set_view(subject, topic, fn, rot, page, count=1):
    m = _meta(subject, topic)
    m[fn] = {"rot": rot % 360, "page": page, "count": count}
    with open(_meta_file(subject, topic), "w", encoding="utf-8") as f:
        json.dump(m, f)


def cache_png(subject, topic, fn, page):
    return os.path.join(_dir(subject, topic), ".cache", "%s_p%d.png" % (fn, page))


def rename(subject, topic, old, new):
    new = new.strip().replace("/", "_").replace("\\", "_")
    if not new:
        return False
    ext = os.path.splitext(old)[1]
    if not new.lower().endswith(ext.lower()):
        new += ext
    d = _dir(subject, topic)
    if os.path.exists(os.path.join(d, new)):
        return False
    os.rename(os.path.join(d, old), os.path.join(d, new))
    m = _meta(subject, topic)
    if old in m:
        m[new] = m.pop(old)
        with open(_meta_file(subject, topic), "w", encoding="utf-8") as f:
            json.dump(m, f)
    clear_cache(subject, topic, old)
    return True


def clear_cache(subject, topic, fn):
    cd = os.path.join(_dir(subject, topic), ".cache")
    for f in os.listdir(cd):
        if f.startswith(fn + "_p"):
            try: os.remove(os.path.join(cd, f))
            except OSError: pass


def delete(subject, topic, fn):
    try:
        os.remove(path(subject, topic, fn))
    except OSError:
        pass
    clear_cache(subject, topic, fn)
    m = _meta(subject, topic)
    if m.pop(fn, None) is not None:
        with open(_meta_file(subject, topic), "w", encoding="utf-8") as f:
            json.dump(m, f)
