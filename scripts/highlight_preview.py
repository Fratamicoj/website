"""Serve the adventure itself over HTTP on this Mac so inline videos get a web referrer."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import re
import secrets
import sys
import time
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))

from hashlib import sha256

BASE = "data/development/"
ALBUM = re.compile(r"data/development/albums/([0-9a-f]{64})\.js")
ABOUT = ("sydney", "cliffs", "lakeside")

MEDIA = re.compile(r"data/development/media/[0-9a-f]{64}\.(jpg|webp|png|gif|avif|mp4|mov|webm)")
MIME = {"jpg":"image/jpeg", "webp":"image/webp", "png":"image/png", "gif":"image/gif",
        "avif":"image/avif", "mp4":"video/mp4", "mov":"video/quicktime", "webm":"video/webm"}
MARKER = "/* MAC_PREVIEW */false"


def read_script(path, kind, sha=None):
    """Parse the generated data wrapper strictly as JSON. Never execute local scripts."""
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("Unexpected link in the local album set")
    raw = path.read_bytes()
    if sha and sha256(raw).hexdigest() != sha:
        raise ValueError("Album checksum mismatch")
    marker = ("document.currentScript." + kind + "=").encode()
    data = raw.strip()
    if not data.startswith(marker) or not data.endswith(b";"):
        raise ValueError("Unrecognized local album format")
    return json.loads(data[len(marker):-1]), sha256(raw).hexdigest()


def clip_range(value, size):
    """Return a half-open byte interval for a browser's single media range."""
    if value is None:
        return 0, size
    match = re.fullmatch(r"bytes=(\d{0,16})-(\d{0,16})",value)
    if not match:
        return None
    first,last = match.groups()
    if not first:
        return (max(0,size-int(last)),size) if last and int(last) else None
    start = int(first)
    stop = min(size,int(last)+1) if last else size
    return (start,stop) if start < stop else None


def feed(page, name):
    start = '<script id="' + name + 'Feed" type="application/json">'
    return json.loads(page.split(start, 1)[1].split('</script>', 1)[0])


def first_highlight(page):
    albums = [*feed(page, "map"), *feed(page, "trip")]
    for item in feed(page, "highlight"):
        for album in albums:
            month = album.get("month") or album.get("date", "")[:7]
            if (album["title"], month) == (item["trip"], item["month"]):
                # The local loader resolves this durable pin to the private album.
                return "#trip/" + album["id"]
    return "#trips"


def script(kind, data):
    return "text/javascript; charset=utf-8", (
        "document.currentScript." + kind + "=" +
        json.dumps(data, separators=(",", ":"), allow_nan=False) + ";\n"
    ).encode()


class AlbumPreview:
    """Allow only the current manifest, its albums and media, and the three About images."""
    def __init__(self, root):
        self.root = root.resolve()
        self.prefix = "/" + secrets.token_urlsafe(24) + "/"
        page = (self.root / "index.html").read_text(encoding="utf-8")
        if MARKER not in page:
            # A source branch can precede the next reviewed public homepage.
            # Render the new template in memory and preserve the existing public trips.
            from processing.destinations import family_page
            from strava_sync import feed_html
            page = family_page(feed_html(feed(page, "trip")), "", public=True)
        if page.count(MARKER) != 1:
            raise ValueError("Rebuild index.html before opening the preview.")
        self.target = first_highlight(page)
        self.page = page.replace(MARKER, "true", 1).encode()
        self.media = set()
        self.library = self.root / BASE / "library.js"
        self.manifest = None
        if self.library.is_file():
            manifest, _ = read_script(self.library, "library")
            if manifest["expires"] > time.time() * 1000:
                self.manifest = manifest
                self.version = self.library.stat().st_mtime_ns
                self.albums = set(manifest["albums"].values())
                if self.target == "#trips":
                    for item in feed(page, "highlight"):
                        match = next((card for card in manifest["feed"] if card["title"] == item["trip"]
                                      and card.get("date", "")[:7] == item["month"]), None)
                        if match:
                            self.target = "#album/" + match["id"]
                            break
                for card in manifest["feed"]:
                    info = card["summary"]
                    for entry in [card, *info["parts"], *info["stories"], info.get("ride")]:
                        if entry and entry.get("cover"):
                            self.media.add(entry["cover"])

    def resource(self, name):
        if name in ("", "index.html"):
            return "text/html; charset=utf-8", self.page
        if name in {f"data/about/{key}.jpg" for key in ABOUT}:
            return self.asset(name, "jpg")
        if (not self.manifest or time.time() * 1000 >= self.manifest["expires"]
                or self.library.stat().st_mtime_ns != self.version):
            return None
        if name == BASE + "library.js":
            return script("library", self.manifest)
        if name == BASE + "photo-links.js":
            links, _ = read_script(self.root / name, "photos")
            return script("photos", links)
        album = ALBUM.fullmatch(name)
        if album and name in self.albums:
            entry, _ = read_script(self.root / name, "album", album[1])
            self.media.update(m["src"] for m in entry["media"])
            return script("album", entry)
        media = MEDIA.fullmatch(name)
        if media and name in self.media:
            return self.asset(name, media[1])
        return None

    def asset(self, name, ext):
        path = self.root / name
        if path.resolve() == path and path.is_file():
            return MIME[ext], path
        return None


class Preview(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Keep the session URL and media names out of logs.

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        site = self.server.site
        if (self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"
                or not self.path.startswith(site.prefix)
                or self.headers.get("Sec-Fetch-Site") == "cross-site"):
            return self.send_error(404)
        try:
            resource = site.resource(self.path[len(site.prefix):])
        except (OSError, ValueError, KeyError, TypeError):
            resource = None
        if not resource:
            return self.send_error(404)
        try:
            self.deliver(*resource)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def deliver(self, mime, content):
        disk = isinstance(content, Path)
        size = content.stat().st_size if disk else len(content)
        requested = self.headers.get("Range") if disk else None
        interval = clip_range(requested, size) if requested else (0, size)
        if not interval:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return
        lo, hi = interval
        self.send_response(206 if requested else 200)
        if requested:
            self.send_header("Content-Range", f"bytes {lo}-{hi-1}/{size}")
        if disk:
            self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(hi-lo))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        if self.command == "HEAD":
            return
        if not disk:
            self.wfile.write(content)
            return
        with content.open("rb") as stream:
            stream.seek(lo)
            while lo < hi:
                block = stream.read(min(hi-lo, 256*1024))
                if not block:
                    break
                self.wfile.write(block)
                lo += len(block)


def open_album(*, highlights=False, browser=True):
    site = AlbumPreview(ROOT)
    with ThreadingHTTPServer(("127.0.0.1", 0), Preview) as server:
        server.site = site
        url = f"http://127.0.0.1:{server.server_port}{site.prefix}"
        if highlights:
            url += site.target
        print("Keep this window open while browsing. Press Control-C to stop.", flush=True)
        print(url, flush=True)
        if browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    try:
        open_album(highlights=True, browser="--no-open" not in sys.argv)
    except (OSError, ValueError) as error:
        raise SystemExit(f"Could not start the local website. {error}")
