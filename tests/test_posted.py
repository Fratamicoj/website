"""Exercise the local picker with Chrome-style requests, without a listening port."""
import base64
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import family_library as lib
from processing import posted
from tests.test_library import gpx


class Request:
    def __init__(self, raw):
        self.raw = raw
        self.output = bytearray()

    def makefile(self, *args):
        return io.BytesIO(self.raw)

    def sendall(self, data):
        self.output.extend(data)

    def settimeout(self, seconds):
        pass


class TestPicker(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"Library"
        lib.init(self.root)
        for i in (1, 2):
            (self.root/"Tracks"/f"walk-{i}.gpx").write_bytes(gpx(f"2024-06-0{i}"))
        reader = patch.object(lib, "native", side_effect=lambda root, jobs: [{} for _ in jobs])
        reader.start()
        self.addCleanup(reader.stop)
        self.quiet = contextlib.redirect_stdout(io.StringIO())
        self.quiet.__enter__()
        self.addCleanup(self.quiet.__exit__, None, None, None)
        lib.refresh(self.root)
        self.route = next(key for key, row in posted.outings(self.root).items()
                          if row["file"] == "walk-2.gpx")
        self.photos = [{"data": base64.b64encode((lib.HERE/f"src/media/c{i}.webp").read_bytes()).decode(),
                        "caption": "Summit" if i else ""} for i in range(2)]
        self.handler = posted.handler(self.root, "/private/", lib.refresh, lib.write_rows)

    def call(self, path, data=None, origin="http://127.0.0.1:8888"):
        body = json.dumps(data).encode() if data else b""
        method = "POST" if data else "GET"
        req = Request((f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:8888\r\n"
                       f"Origin: {origin}\r\nContent-Type: application/json\r\n"
                       f"Content-Length: {len(body)}\r\n\r\n").encode() + body)
        self.handler(req, ("127.0.0.1", 9999), SimpleNamespace(server_port=8888))
        head, result = bytes(req.output).split(b"\r\n\r\n", 1)
        return int(head.split()[1]), json.loads(result) if data else result

    def test_album_without_exif(self):
        code, page = self.call("/private/")
        self.assertEqual(code, 200)
        self.assertIn(self.route.encode(), page)
        self.assertNotIn(b"walk-2.gpx", page)
        data = {"outing": self.route, "photos": self.photos + [self.photos[0]]}
        self.assertEqual(self.call("/private/save", data), (200, {"added": 2, "skipped": 1}))
        self.assertEqual(self.call("/private/save", data), (200, {"added": 0, "skipped": 3}))
        with (self.root/"Catalog/PhotoMatches.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["track"] == "walk-2.gpx" and r["at"] == "" for r in rows))
        self.assertIn("Summit", [r["caption"] for r in rows])
        self.assertTrue("Summit" in (self.root/"Preview.html").read_text())

    def test_only_local_images_and_catalog_routes(self):
        data = {"outing": self.route, "photos": self.photos}
        self.assertEqual(self.call("/private/save", data, "https://example.org")[0], 403)
        self.assertEqual(self.call("/save", data)[0], 404)
        self.assertEqual(self.call("/private/save", dict(data, outing="../x"))[0], 400)
        data["photos"].append({"data": base64.b64encode(b"<svg/>").decode()})
        self.assertEqual(self.call("/private/save", data)[0], 400)
        self.assertFalse(lib.files(self.root/"Media"))
