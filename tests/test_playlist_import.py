import base64
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from cogs.playlist_import import (
    MAX_IMPORT_BYTES, RAW_MARKER, InvalidPlaylist, TooManyTracks, StreamTrack, parse_playlist_import,
)

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("offline_transformer", ROOT / "voicelink" / "transformer.py")
transformer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transformer)


def track(label="Fixture", stream=False):
    return transformer.encode({"title": label, "author": "Synthetic", "length": 1000,
                               "identifier": "fixture", "isStream": stream, "uri": None,
                               "sourceName": "fixture", "position": 0, "artworkUrl": None, "isrc": None})


class PlaylistImportTests(unittest.TestCase):
    def test_existing_export_trailing_newline_crlf_bom_and_duplicates(self):
        a, b = track("A"), track("B")
        body = ("Synthetic header\r\n" + RAW_MARKER + "\r\n" + ",".join([a, b, a]) + "\r\n\r\n").encode("utf-8-sig")
        # Exact old implementation incorrectly persisted a blank ID.
        self.assertEqual(body.split(b"\n")[-1].decode().split(","), [""])
        self.assertEqual(parse_playlist_import(body, 3, transformer.decode), [a, b, a])
        self.assertEqual(parse_playlist_import((" " + a + " , " + b + " ").encode(), 2, transformer.decode), [a, b])

    def test_count_and_size_before_decoder(self):
        a = track()
        def never(_): self.fail("Decoder should not be called")
        with self.assertRaises(TooManyTracks):
            parse_playlist_import(",".join([a] * 3).encode(), 2, never)
        with self.assertRaises(InvalidPlaylist):
            parse_playlist_import(b"x" * (MAX_IMPORT_BYTES + 1), 1, never)

    def test_invalid_files_and_header(self):
        a = track()
        bad = bytearray(base64.b64decode(a))
        bad[3] ^= 1
        for raw in (b"", b"\xff", b"plain invalid", b"VGV4dA==", b",",
                    ("unrelated heading\n" + a).encode(), (a + ",").encode(),
                    base64.b64encode(bad), b"\n\n", b"x" * 16385):
            with self.subTest(raw=raw[:40]), self.assertRaises(InvalidPlaylist):
                parse_playlist_import(raw, 10, transformer.decode)

    def test_decoder_failure_and_stream(self):
        def bad(_): raise RuntimeError("attachment private detail")
        with self.assertRaisesRegex(InvalidPlaylist, "Invalid encoded track") as error:
            parse_playlist_import(track().encode(), 1, bad)
        self.assertNotIn("private detail", str(error.exception))
        with self.assertRaises(StreamTrack):
            parse_playlist_import(track(stream=True).encode(), 1, transformer.decode)

    def test_actual_hybrid_command_callback_offline(self):
        settings = json.loads((ROOT / "settings Example.json").read_text(encoding="utf-8"))
        settings.update(token="TEST_ONLY", client_id=1, mongodb_url="mongodb://127.0.0.1:27017",
                        mongodb_name="test_only", nodes={})
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            for name in ("cogs", "langs", "local_langs", "voicelink"):
                shutil.copytree(ROOT / name, target / name, ignore=shutil.ignore_patterns("__pycache__"))
            for name in ("function.py", "community_version.py"):
                shutil.copyfile(ROOT / name, target / name)
            (target / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
            subprocess.run([sys.executable, str(ROOT / "tests" / "playlist_import_callback.py")],
                           cwd=target, check=True, timeout=30)
