import os
import re
import hashlib
import shutil
import tempfile
import threading
import unicodedata

from functions.visual.visual_routing import semantic_slides_enabled

_HASH_SUFFIX = re.compile(r"--[0-9a-f]{12}$", re.IGNORECASE)
_PUBLICATION_LOCK = threading.Lock()

def get_cache_dirs():
    """Returns candidate directories where previously generated videos are stored."""
    base_dir = os.path.dirname(__file__)
    dirs = [
        # Primary location: frontend static assets folder
        os.path.abspath(os.path.join(base_dir, "../../../frontend/topic2explanation/public/prev_videos")),
        # Secondary/fallback location: backend local storage
        os.path.abspath(os.path.join(base_dir, "../../prev_videos")),
    ]
    return dirs

def normalize_topic_name(topic: str) -> str:
    """Normalize topic string for comparison (lowercase, trimmed, strip .mp4 extension)."""
    if not topic:
        return ""
    cleaned = unicodedata.normalize("NFC", topic).strip().casefold()
    if cleaned.endswith(".mp4"):
        cleaned = cleaned[:-4].strip()
    return " ".join(cleaned.split())

def alphanumeric_key(text: str) -> str:
    """Strip all non-alphanumeric characters for fuzzy matching across punctuation variations."""
    if not text:
        return ""
    return re.sub(r"[^a-z0-9]", "", text.lower())

def topic_cache_filename(topic: str) -> str:
    """Return a cross-platform filename, retaining existing names when already safe."""
    original = unicodedata.normalize("NFC", str(topic or "")).strip()
    value = original[:-4].rstrip() if original.lower().endswith(".mp4") else original
    value = " ".join(value.split())
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f-\x9f]', "_", value).strip(" .")
    reserved = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$",
                *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10)),
                *(f"COM{i}" for i in "¹²³"), *(f"LPT{i}" for i in "¹²³")}
    semantic = semantic_slides_enabled()
    if (semantic or safe != value or not safe or _HASH_SUFFIX.search(safe) or safe.split(".", 1)[0].upper() in reserved
            or len(safe.encode("utf-16-le")) // 2 > 100):
        slug = safe[:80].rstrip(" .") or "video"
        if len(slug.encode("utf-16-le")) // 2 > 80:
            slug = slug[:40]
        key = ("semantic-slides-v1\0" if semantic else "") + value.casefold()
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
        safe = f"{slug}--{digest}"
    return f"{safe}.mp4"

def _filename_key(filename: str) -> str:
    # Earlier publishers preserved title casing and truncated the display prefix.
    suffix = _HASH_SUFFIX.search(filename[:-4])
    return suffix.group().lower() if suffix else filename.casefold()

def publish_cached_video(source_path: str, topic: str, cache_dir: str) -> str:
    """Copy a completed video to cache and atomically expose its safe filename."""
    os.makedirs(cache_dir, exist_ok=True)
    filename = topic_cache_filename(topic)
    descriptor, temp_path = tempfile.mkstemp(prefix=".video-", suffix=".tmp", dir=cache_dir)
    os.close(descriptor)
    try:
        shutil.copyfile(source_path, temp_path)
        with _PUBLICATION_LOCK:
            key = _filename_key(filename)
            filename = next((name for name in sorted(os.listdir(cache_dir))
                             if name.lower().endswith(".mp4") and _filename_key(name) == key
                             and os.path.isfile(os.path.join(cache_dir, name))), filename)
            final_path = os.path.abspath(os.path.join(cache_dir, filename))
            os.replace(temp_path, final_path)
    except Exception:
        try:
            os.remove(temp_path)
        except OSError:
            pass
        raise
    return final_path

def _legacy_punctuation_key(topic: str) -> str:
    return re.sub(r"[\s(),]", "", topic.rstrip("."))


def find_cached_video(topic_name: str) -> dict:
    """Resolve a cache entry using its actual on-disk basename."""
    miss = {"exists": False, "filename": None, "path": None, "url": None}
    target = normalize_topic_name(topic_name)
    if not target:
        return miss

    safe_key = _filename_key(topic_cache_filename(topic_name))
    semantic = semantic_slides_enabled()
    fuzzy_key = _legacy_punctuation_key(target)
    exact = None
    fuzzy = {}
    for directory in get_cache_dirs():
        if not os.path.isdir(directory):
            continue
        try:
            filenames = sorted(os.listdir(directory))
        except OSError as error:
            print(f"Warning: error reading cache dir {directory}: {error}")
            continue
        for filename in filenames:
            if filename.startswith(".") or not filename.lower().endswith(".mp4"):
                continue
            stem = filename[:-4]
            path = os.path.join(directory, filename)
            if not os.path.isfile(path):
                continue
            hit = {"exists": True, "topic": _HASH_SUFFIX.sub("", stem), "filename": filename,
                   "path": path, "url": f"/prev_videos/{filename}"}
            if _filename_key(filename) == safe_key:
                return hit
            if semantic or _HASH_SUFFIX.search(stem):
                continue
            legacy = normalize_topic_name(stem)
            if legacy == target and exact is None:
                exact = hit
            if fuzzy_key and _legacy_punctuation_key(legacy) == fuzzy_key:
                fuzzy.setdefault(legacy, hit)
    if exact is not None:
        return exact
    return next(iter(fuzzy.values())) if len(fuzzy) == 1 else miss

def list_all_cached_videos() -> list:
    """Return a list of all existing videos in prev_videos cache."""
    cache_dirs = get_cache_dirs()
    videos = []
    seen_names = set()

    for cdir in cache_dirs:
        if not os.path.isdir(cdir):
            continue
        try:
            for fname in sorted(os.listdir(cdir)):
                if fname.startswith("."):
                    continue
                if fname.lower().endswith(".mp4"):
                    stem = fname[:-4].strip()
                    clean_key = normalize_topic_name(stem)
                    if clean_key not in seen_names:
                        seen_names.add(clean_key)
                        full_path = os.path.join(cdir, fname)
                        videos.append({
                            "topic": re.sub(r"--[0-9a-f]{12}$", "", stem),
                            "filename": fname,
                            "path": full_path,
                            "url": f"/prev_videos/{fname}",
                            "size_bytes": os.path.getsize(full_path) if os.path.exists(full_path) else 0
                        })
        except Exception as e:
            print(f"Warning: error reading cache dir {cdir}: {e}")

    return videos

