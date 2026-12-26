"""Cache matching regressions without importing the rendering/API dependencies."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from functions.pipeline import cache_utils as cache


class CacheLookupTests(unittest.TestCase):
    def test_lookup_priority_and_response(self):
        with TemporaryDirectory() as root:
            first, second = [Path(root) / name for name in ("first", "second")]
            first.mkdir()
            second.mkdir()
            for folder, names in (
                (first, ["OAuth-2.mp4", ".OAuth 2.mp4", "OAuth 2.txt", "BFS.MP4", " .mp4.mp4"]),
                (second, ["OAuth 2.mp4", "BFS.mp4"]),
            ):
                for name in names:
                    (folder / name).touch()
            with patch.object(cache, "get_cache_dirs", return_value=[str(first), str(second)]):
                for topic, folder, filename in (
                    ("  OAUTH 2.mp4  ", second, "OAuth 2.mp4"),
                    ("OAuth(2)", second, "OAuth 2.mp4"),
                    ("OAuth(2).mp4", second, "OAuth 2.mp4"),
                    ("OAuth2", second, "OAuth 2.mp4"),
                    ("OAuth-2", first, "OAuth-2.mp4"),
                    ("bfs", first, "BFS.MP4"),
                ):
                    with self.subTest(topic=topic):
                        self.assertEqual(cache.find_cached_video(topic), {
                            "exists": True, "topic": filename[:-4].strip(), "filename": filename,
                            "path": str(folder / filename), "url": f"/prev_videos/{filename}",
                        })
                for topic in (None, "", "  ", "???", "missing", ".mp4", "OAuth+2"):
                    self.assertEqual(cache.find_cached_video(topic), {
                        "exists": False, "filename": None, "path": None, "url": None,
                    })

    def test_publication_and_ambiguous_legacy_names(self):
        with TemporaryDirectory() as root, patch.object(cache, "get_cache_dirs", return_value=[root]):
            source = Path(root) / "source.bin"
            source.write_bytes(b"fixture")
            published = cache.publish_cached_video(str(source), "C++: basics", root)
            assert Path(published).name == cache.topic_cache_filename("C++: basics")
            assert Path(cache.find_cached_video("C++: BASICS")["path"]).read_bytes() == source.read_bytes()
            assert not cache.find_cached_video("C#: basics")["exists"]
            (Path(root) / "API (v2).mp4").touch()
            assert cache.find_cached_video("APIv2")["filename"] == "API (v2).mp4"
            (Path(root) / "API v2.mp4").touch()
            assert not cache.find_cached_video("APIv2")["exists"]

    def test_unreadable_directory_does_not_block_fallback(self):
        with TemporaryDirectory() as root:
            (Path(root) / "BFS.mp4").touch()
            original_listdir = cache.os.listdir
            def listdir(path):
                if path == "unreadable":
                    raise PermissionError("denied")
                return original_listdir(path)
            with patch.object(cache, "get_cache_dirs", return_value=["unreadable", root]), \
                 patch.object(cache.os.path, "isdir", return_value=True), \
                 patch.object(cache.os, "listdir", side_effect=listdir):
                self.assertEqual(cache.find_cached_video("bfs")["filename"], "BFS.mp4")


if __name__ == "__main__":
    unittest.main()
