"""Exercise the Mac album preview's HTTP requests without starting a browser or server."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from scripts import highlight_preview as preview


class Request:
    def __init__(self, path, host, headers):
        self.input = BytesIO(f"GET {path} HTTP/1.0\r\nHost: {host}\r\n{headers}\r\n".encode())
        self.output = bytearray()

    def makefile(self, *args, **kwargs):
        return self.input

    def sendall(self, data):
        self.output.extend(data)


class PlayerTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.data = self.root / preview.BASE
        (self.data / "albums").mkdir(parents=True)
        (self.data / "media").mkdir()
        self.image = preview.BASE + "media/" + "b"*64 + ".jpg"
        (self.root / self.image).write_bytes(b"example photo")
        (self.root / "index.html").write_bytes((preview.ROOT / "index.html").read_bytes())
        album = preview.script("album", {"media": [{"src": self.image}]})[1]
        self.album = preview.BASE + "albums/" + sha256(album).hexdigest() + ".js"
        (self.root / self.album).write_bytes(album)
        manifest = {"expires": int(time.time()*1000)+60000, "albums":{"c36":self.album}, "feed":[
            {"id":"c36", "title":"East Africa", "summary":{"parts":[], "stories":[]}}]}
        (self.data / "library.js").write_bytes(preview.script("library", manifest)[1])
        self.site = preview.AlbumPreview(self.root)

    def respond(self, path, host="127.0.0.1:53100", headers=""):
        request = Request(path, host, headers)
        server = SimpleNamespace(server_port=53100, site=self.site)
        preview.Preview(request, ("127.0.0.1", 1030), server)
        return bytes(request.output).split(b"\r\n\r\n", 1)

    def test_album_is_http_parent(self):
        prefix = self.site.prefix
        headers, page = self.respond(prefix)
        self.assertIn(b"200 OK", headers)
        self.assertIn(b"Referrer-Policy: strict-origin-when-cross-origin", headers)
        self.assertIn(b"const preview=true;", page)
        self.assertNotIn(b"playerPort", page)
        self.assertNotIn(prefix.encode(), page)
        self.assertIn(preview.MARKER, (self.root / "index.html").read_text())
        manifest = self.respond(prefix + preview.BASE + "library.js")[1]
        self.assertIn(self.album, json.loads(manifest.split(b"=",1)[1][:-2])["albums"].values())
        self.assertIn(b"404", self.respond(prefix + self.image)[0])
        self.assertIn(self.image.encode(), self.respond(prefix + self.album)[1])
        self.assertEqual(self.respond(prefix + self.image)[1], b"example photo")
        if hasattr(preview.journal, "clip_range"):
            headers, body = self.respond(prefix + self.image, headers="Range: bytes=0-2\r\n")
            self.assertIn(b"206", headers)
            self.assertEqual(body, b"exa")

    def test_reload_reads_current_template_without_reopening_the_library(self):
        index = self.root / "index.html"
        page = index.read_text()
        index.write_text(page.replace("<title>", "<title>Updated ", 1))
        self.assertIn(b"<title>Updated ", self.respond(self.site.prefix)[1])
        self.assertNotIn(b" on the map'", self.respond(self.site.prefix+"index.html")[1])
        index.write_text("invalid")
        self.assertIn(b"404", self.respond(self.site.prefix)[0])
        index.unlink()
        index.symlink_to(self.data / "library.js")
        self.assertIn(b"404", self.respond(self.site.prefix)[0])

    def test_private_paths_and_expired_files_are_denied(self):
        prefix = self.site.prefix
        self.assertIn(b"404", self.respond(prefix, "example.org")[0])
        self.assertIn(b"404", self.respond(prefix, headers="Sec-Fetch-Site: cross-site\r\n")[0])
        for path in ["/", "/index.html", "/data/development/library.js", prefix+"private/",
                     prefix+"../index.html", prefix+preview.BASE+"records/a", prefix+"PROJECT.md"]:
            self.assertIn(b"404", self.respond(path)[0])
        self.respond(prefix+self.album)
        (self.root / self.image).unlink()
        (self.root / self.image).symlink_to(self.root / "index.html")
        self.assertIn(b"404", self.respond(prefix+self.image)[0])
        self.site.manifest["expires"] = 0
        self.assertIn(b"404", self.respond(prefix+self.album)[0])
        self.assertIn(b"404", self.respond(prefix+preview.BASE+"library.js")[0])

    def test_launcher_opens_a_web_address_for_the_selected_trip(self):
        with patch.object(preview, "ROOT", self.root), patch.object(preview, "ThreadingHTTPServer") as server, \
                patch.object(preview.webbrowser, "open") as launch, redirect_stdout(StringIO()):
            active = server.return_value.__enter__.return_value
            active.server_port = 53100
            preview.open_album(highlights=True)
            server.assert_called_once_with(("127.0.0.1", 0), preview.Preview)
            url = urlsplit(launch.call_args.args[0])
            self.assertEqual((url.scheme, url.netloc), ("http", "127.0.0.1:53100"))
            self.assertEqual(url.path, active.site.prefix)
            self.assertFalse(url.query)
            self.assertEqual(url.fragment, self.site.target[1:])
            self.assertTrue(url.fragment.startswith("trip/"))
            preview.open_album()
            self.assertFalse(urlsplit(launch.call_args.args[0]).fragment)

    def test_server_failure_never_opens_the_broken_file_player(self):
        with patch.object(preview, "ROOT", self.root), patch.object(preview.webbrowser, "open") as launch, \
                patch.object(preview, "ThreadingHTTPServer", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                preview.open_album(highlights=True)
            launch.assert_not_called()
