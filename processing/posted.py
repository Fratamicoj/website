"""Local photo picker for a family's saved activity photos. No Strava connection."""
import base64
import csv
import datetime as dt
import fcntl
import hashlib
import json
from pathlib import Path
import secrets
import shutil
import tempfile
import time
import webbrowser

from processing.cluster import places
from strava_sync import LocalHandler, LocalServer, write


LIMIT = 96 * 1024**2
TEMPLATE = Path(__file__).resolve().parents[1]/"src/posted.html"


def outings(root):
    zones = {p["name"]: p["zone"] for p in places(root)}
    options = {}
    with (root/"Catalog/Recordings.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["map_source"] != "yes":
                continue
            stop = row.get("stop", "")
            day = row.get("local_day", "")
            date = day or "Undated"
            if row["start_utc"]:
                start = dt.datetime.fromisoformat(row["start_utc"])
                zone = zones.get(stop, dt.timezone.utc)
                date = start.astimezone(zone).strftime("%Y-%m-%d · %H:%M %Z")
            trip = row["trip"]
            place = trip + (" / " + stop if stop and stop != trip else "")
            sport = row["discipline"] or row["sport"]
            miles = float(row["kilometers"]) / 1.609344
            options[row["outing"]] = {
                "file": row["file"], "caption": " · ".join(filter(None, [place, day])),
                "label": f"{date} · {place} · {sport} · {miles:.1f} mi"
            }
    return options


def render(root):
    choices = sorted([[key, data["label"]] for key, data in outings(root).items()],
                     key=lambda item: item[1], reverse=True)
    data = json.dumps(choices).replace("<", r"\u003c")
    return TEMPLATE.read_text(encoding="utf-8").replace("/*OUTINGS*/[]", data).encode()


def image_suffix(data):
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return ".webp"
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return ".avif"
    raise ValueError("Choose JPEG, PNG, WebP, or AVIF photos.")


def attach(root, request, refresh, write_rows):
    """Import the selected bytes and exact track reference as one atomic batch."""
    photos = request.get("photos")
    if not isinstance(photos, list) or not 1 <= len(photos) <= 200:
        raise ValueError("Select between 1 and 200 photos.")
    with (root/".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("A library refresh is running. Try again in a moment.")
        route = outings(root).get(request.get("outing"))
        if not route or not (root/"Tracks"/route["file"]).is_file():
            raise ValueError("Refresh the library and choose an existing outing.")
        posted = root/"Media/Posted"
        if (root/"Media").is_symlink() or posted.is_symlink():
            raise ValueError("Choose a physical media folder.")
        posted.mkdir(mode=0o700, exist_ok=True)
        seen = {p.name for p in posted.glob("*/posted-*")}
        stage = Path(tempfile.mkdtemp(prefix=".batch-", dir=posted))
        rows = []
        try:
            for photo in photos:
                if not isinstance(photo, dict) or not isinstance(photo.get("data"), str):
                    raise ValueError("Missing image data.")
                data = base64.b64decode(photo["data"], validate=True)
                name = "posted-" + hashlib.sha256(data).hexdigest() + image_suffix(data)
                if name in seen:
                    continue
                seen.add(name)
                caption = photo.get("caption", "")
                if not isinstance(caption, str) or len(caption) > 1000:
                    raise ValueError("Keep each caption under 1,000 characters.")
                write(stage/name, data)
                rows.append((name, caption.strip() or route["caption"], route["file"]))
            if rows:
                write_rows(stage/"media.csv", ["file", "caption", "track"], rows)
                stage.rename(posted/secrets.token_hex(10))
        finally:
            if stage.exists():
                shutil.rmtree(stage)
        refresh(root)
        return {"added": len(rows), "skipped": len(photos) - len(rows)}


def handler(root, path, refresh, write_rows):
    class Picker(LocalHandler):
        # Keep picker responses independent of the optional journal reader's
        # HTML-only response helper. The picker posts JSON back to itself.
        def send(self, status, body, content_type="text/html; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store, private")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; img-src data: blob:; connect-src 'self'; "
                             "style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                             "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not self.okay() or self.path != path:
                return self.send(404, b"Not found")
            self.send(200, render(root))

        def reply(self, status, result):
            self.send(status, json.dumps(result).encode(), "application/json")

        def do_POST(self):
            origin = "http://127.0.0.1:" + str(self.server.server_port)
            if not self.okay() or self.headers.get("Origin") != origin:
                return self.reply(403, {"error": "Open the picker again."})
            if self.path == path + "preview":
                webbrowser.open((root/"Preview.html").as_uri())
                return self.reply(200, {})
            if self.path != path + "save" or self.headers.get_content_type() != "application/json":
                return self.reply(404, {"error": "Unknown request."})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= LIMIT:
                    return self.reply(413, {"error": "Choose a smaller batch of photos."})
                request = json.loads(self.rfile.read(size))
                if not isinstance(request, dict) or not isinstance(request.get("outing"), str):
                    raise ValueError("Choose an outing.")
                result = attach(root, request, refresh, write_rows)
            except ValueError as err:
                return self.reply(400, {"error": str(err)})
            except (OSError, csv.Error) as err:
                print("Photo import:", err, flush=True)
                return self.reply(500, {"error": "Check the Terminal window, then run Refresh.command."})
            self.reply(200, result)

    return Picker


def serve(root, refresh, write_rows):
    path = "/" + secrets.token_urlsafe(24) + "/"
    with LocalServer(("127.0.0.1", 0), handler(root, path, refresh, write_rows)) as server:
        server.timeout = 1
        url = f"http://127.0.0.1:{server.server_port}{path}"
        print("Open this local link in Chrome. Leave Terminal open while adding photos.\n"
              "The picker closes in one hour or when you press Control+C.\n" + url, flush=True)
        webbrowser.open(url)
        deadline = time.monotonic() + 3600
        try:
            while time.monotonic() < deadline:
                server.handle_request()
        except KeyboardInterrupt:
            pass
