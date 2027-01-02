#!/usr/bin/env python3
"""Fratamico Adventures • private Strava activities, photos, and videos."""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import contextlib
from dataclasses import dataclass, field
import datetime as dt
import fcntl
import filecmp
import getpass
import gzip
import hashlib
import html
import http.client
import http.server
import io
import json
import math
import os
from pathlib import Path
import plistlib
import re
import secrets
import shutil
import socketserver
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse as url
import urllib.request as client_http
import webbrowser
import zlib

SOURCE = Path(__file__).resolve()
TEMPLATE = SOURCE.parent / "examples" / "demo.html"
HOMEPAGE = SOURCE.with_name("index.html")
PROFILES = ("default", "mom", "dad")


def select_profile(name, home=None):
    """Scope this process to one athlete, preserving existing unlabelled installations."""
    global PROFILE, ROOT, CACHE, ACCOUNT, SNAP, STAMP, LABEL, AGENT
    if name not in PROFILES:
        raise ValueError("Unknown profile")
    PROFILE = name
    library = (home or Path.home()) / "Library"
    subdir = Path("TheLongWaySync")
    LABEL = "local.thelongway.weekly"
    if name != "default":
        subdir /= name
        LABEL += "." + name
    ROOT = library / "Application Support" / subdir
    CACHE = library / "Caches" / subdir
    ACCOUNT = ROOT / "connection.json"
    SNAP = CACHE / "private.json.gz"
    STAMP = ROOT / "last-week"
    AGENT = library / "LaunchAgents" / (LABEL + ".plist")


select_profile("default")
API = "https://www.strava.com/api/v3"
OAUTH = "https://www.strava.com/oauth/"
TTL = 24 * 3600  # Rolling weekly preview only.
JOURNAL_WINDOW = 7 * 86400  # Stop access at the cache limit. Never erase the session.
DEFAULT_DAYS = 21
MIB = 1024 * 1024
VIDEO_LIMIT = 64 * MIB
EMBED_VIDEO_LIMIT = 96 * MIB
VIDEO_READER = 3
CLIP_TYPES = {"mp4":"video/mp4", "mov":"video/quicktime", "webm":"video/webm"}
CLIP_PATH = re.compile(r"clips/[0-9a-f]{64}\.(mp4|mov|webm)")
UTC = dt.timezone.utc
CONNECT = "https://www.strava.com/settings/api"
ACCESS = "https://www.strava.com/settings/apps"
INFO = """Private reader for one athlete. By approving, you allow this script to read
your activity list, activity details, GPS, times, elevations and available
photos and videos through Strava. The journal runs on your Mac. No uploads or posting.
A local account file stores the app credentials and rotating tokens with
owner-only permissions. Weekly mode caches the latest results for 24 hours.
Strava may collect usage information under its API Policy.
Run 'disconnect' to revoke and remove the connection and weekly preview, or revoke at
https://www.strava.com/settings/apps and run 'disconnect --local-only'.
Offline downloads require manual removal on revocation or within seven days.
This is a self-managed app. The app owner handles support and deletion."""


class Problem(Exception):
    pass


class Status(Problem):
    def __init__(self, code, *, invalid_upload=False):
        self.code = code
        self.invalid_upload = invalid_upload
        super().__init__(f"HTTP {code}" + (" (invalid upload ID)" if invalid_upload else ""))


def invalid_upload_error(response):
    """Recognize a specific upload error. Never log or persist a response body."""
    try:
        fault = json.loads(response.read(8192))
        return isinstance(fault, dict) and isinstance(fault.get("errors"), list) and any(
            isinstance(e, dict) and e.get("resource") == "Upload" and
            e.get("field") == "id" and e.get("code") == "invalid" for e in fault["errors"])
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        return False


class ReadLimit(Problem):
    """Keep the activities already loaded if the request budget runs out."""


class ProfileError(Problem):
    """Stop this journal without stopping the other athlete's download."""


class VideoError(Problem):
    """Only use fixed, non-sensitive diagnostic labels in this exception."""


def write(path, content):
    """Owner-only, atomic writes, including rotated credentials."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".updating-")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def credentials():
    if not ACCOUNT.exists():
        raise Problem("Run setup to connect your Strava account first.")
    if ACCOUNT.stat().st_mode & 0o077:
        raise Problem("Restrict connection.json to the owner (chmod 600) before continuing.")
    return json.loads(ACCOUNT.read_bytes())


class NoRedirect(client_http.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Never forward a bearer token or a credential-bearing POST.


def video_mime(mime, raw):
    """Only accept direct media bytes. Reject posters, playlists and HTML."""
    if mime in {"video/x-m4v", "application/mp4"}:
        mime = "video/mp4"
    if mime in {"binary/octet-stream", "application/binary", "text/plain"}:
        mime = "application/octet-stream"  # Still require a video track and a media container.
    if mime not in {"video/mp4", "video/quicktime", "video/webm", "application/octet-stream"}:
        return None
    if raw.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in raw[:1024] and b"\x1f\x43\xb6\x75" in raw:
        return "video/webm"
    if len(raw) < 24 or raw[4:8] not in {b"ftyp", b"moov", b"wide", b"mdat", b"free"}:
        return None
    if b"moov" not in raw or b"mdat" not in raw or b"vide" not in raw:
        return None
    return "video/quicktime" if raw[8:12] == b"qt  " or mime == "video/quicktime" else "video/mp4"


def video_payload(raw, limit):
    """Some CDNs compress playlists or prefix them with a UTF-8 byte order mark."""
    if raw.startswith(b"\x1f\x8b"):
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as src:
                raw = src.read(limit+1)
        except (OSError, EOFError, zlib.error):
            raise VideoError("invalid gzip response") from None
        if len(raw) > limit:
            raise VideoError("size limit")
    header = raw.removeprefix(b"\xef\xbb\xbf").lstrip()
    return header if header.startswith(b"#EXTM3U") else raw


def request(address, *, form=None, auth=None, image=False, video=False, revoke=False, meter=None, part_limit=None):
    accept = "*/*" if video or part_limit is not None else "image/*" if image else "application/json"
    headers = {"User-Agent": "FratamicoAdventures/1.0", "Accept": accept}
    if (video or image or part_limit is not None) and (
            auth or form or not trusted_image(address, stream_part=part_limit is not None)):
        raise Problem("Invalid media request.")
    if auth:
        headers["Authorization"] = auth
    req = client_http.Request(address, headers=headers, data=url.urlencode(form).encode() if form else None)
    for attempt in range(3):
        if meter is not None:
            meter.charge()
        try:
            with client_http.build_opener(NoRedirect).open(req, timeout=60 if video else 25) as res:
                if meter is not None:
                    meter.observe(res.headers)
                limit = part_limit if part_limit is not None else VIDEO_LIMIT if video else (10 if image else 32) * MIB
                raw = res.read(limit + 1)
                if len(raw) > limit:
                    if video or part_limit is not None:
                        raise VideoError("size limit")
                    raise Problem("Response exceeded the local size limit.")
                if video or part_limit is not None:
                    raw = video_payload(raw,limit)
                if part_limit is not None:
                    return raw
                if revoke:
                    return None
                if video:
                    if raw.lstrip().startswith(b"#EXTM3U"):
                        raw = hls_video(address, raw)
                        mime = video_mime("video/mp4", raw)
                    else:
                        content_type = res.headers.get_content_type()
                        mime = video_mime(content_type, raw)
                        if not mime:
                            if content_type.startswith("image/") or raw.startswith((b"\xff\xd8\xff",b"\x89PNG",b"GIF8")):
                                raise VideoError("still image returned")
                            if content_type in ("text/html", "application/json", "application/xml"):
                                raise VideoError("web or error response")
                            if not raw:
                                raise VideoError("empty response")
                    if not mime:
                        raise VideoError("unsupported video format")
                    return "data:" + mime + ";base64," + base64.b64encode(raw).decode()
                if image:
                    mime = res.headers.get_content_type()
                    if mime not in ("image/jpeg", "image/png", "image/webp", "image/avif", "image/gif") or not raw:
                        raise Problem("Photo unavailable in a supported format.")
                    return "data:" + mime + ";base64," + base64.b64encode(raw).decode()
                return json.loads(raw)
        except urllib.error.HTTPError as err:
            code = err.code
            if meter is not None:
                meter.observe(err.headers)
            invalid = (code == 404 and address.partition("?")[0] == API + "/athlete/activities"
                       and invalid_upload_error(err))
            err.close()
            if form or attempt == 2 or code not in (500, 502, 503, 504):
                raise Status(code, invalid_upload=invalid) from None
        except (OSError, ValueError) as err:
            if form or attempt == 2:
                raise Problem("Network or response error. Check the connection and try again.") from None
        time.sleep(2 ** attempt)


def token(config, **grant):
    try:
        result = request(OAUTH + "token", form={
            "client_id": config["client_id"], "client_secret": config["client_secret"], **grant
        })
    except Status as err:
        if err.code in (400, 401, 403):
            if grant.get("grant_type") == "refresh_token":
                SNAP.unlink(missing_ok=True)
            raise Problem("Strava declined authorization. Check the client ID and secret, then run setup again.") from None
        raise
    if not isinstance(result, dict) or not all(result.get(k) for k in ("access_token", "refresh_token", "expires_at")):
        raise Problem("Strava did not return a usable token. Run setup again.")
    athlete = (result.get("athlete") or {}).get("id")
    if grant.get("grant_type") == "authorization_code":
        if not athlete:
            raise Problem("Strava did not identify the account. Please reconnect.")
        journal = download_state()
        if journal is not None and journal["athlete"] != int(athlete):
            raise Problem("This profile has downloads from a different athlete. Choose the correct profile.")
        if ACCOUNT.exists():
            existing = credentials().get("athlete_id")
            if existing and int(athlete) != int(existing):
                raise Problem("A different athlete is already connected here. Choose the correct profile.")
        for name in PROFILES:
            if name == PROFILE:
                continue
            base = ROOT if PROFILE == "default" else ROOT.parent
            other = (base if name == "default" else base/name) / "connection.json"
            if other.is_file() and json.loads(other.read_bytes()).get("athlete_id") == int(athlete):
                raise Problem(f"This athlete is already connected under {name}. Switch Strava accounts in the browser.")
    if athlete:
        if config.get("athlete_id") and int(athlete) != config["athlete_id"]:
            raise Problem("Unexpected athlete on refresh. Please reconnect.")
        config["athlete_id"] = int(athlete)
    for key in ("access_token", "refresh_token", "expires_at"):
        config[key] = result[key]
    write(ACCOUNT, encode(config))


class LocalHandler(http.server.BaseHTTPRequestHandler):
    connect_src = "'none'"

    def log_message(self, *args):
        pass  # Do not put a callback code, private path or a media URL in logs.

    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def okay(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def send(self, status, body, content_type="text/html; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store, private")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; img-src data: blob:; media-src 'self' data: blob:; "
                         "style-src 'unsafe-inline'; font-src data:; script-src 'unsafe-inline'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'; "
                         f"connect-src {self.connect_src}")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class LocalServer(http.server.HTTPServer):
    def handle_error(self, *args):
        pass


def validate_callback(path, state, scope):
    parsed = url.urlsplit(path)
    params = url.parse_qs(parsed.query)
    if parsed.path != "/callback" or not secrets.compare_digest(params.get("state", [""])[0].encode(), state.encode()):
        return None
    if "error" in params or not params.get("code"):
        raise Problem("Authorization was cancelled.")
    granted = set(re.split(r"[,\s]+", params.get("scope", [""])[0]))
    if scope not in granted:
        raise Problem("Activity read permission was not granted. Run setup again.")
    return params["code"][0]


def authorize(client, scope, *, chrome=False, private_window=False, reuse_grant=False):
    state = secrets.token_urlsafe(32)
    answer = []

    class Callback(LocalHandler):
        def do_GET(self):
            if self.okay():
                try:
                    code = validate_callback(self.path, state, scope)
                    if code:
                        answer.append(code)
                        self.send(200, b"<title>Fratamico Adventures</title>Response received. Return to Terminal to finish.")
                        return
                except Problem as err:
                    answer.append(err)
                    self.send(400, b"Permission was not granted. Return to Terminal.")
                    return
            self.send(404, b"Not found")

    with LocalServer(("127.0.0.1", 0), Callback) as server:
        server.timeout = 1
        link = OAUTH + "authorize?" + url.urlencode(dict(
            client_id=client, response_type="code", approval_prompt="auto" if reuse_grant else "force", scope=scope,
            redirect_uri=f"http://127.0.0.1:{server.server_port}/callback", state=state))
        if reuse_grant:
            print(f"First verify that Chrome is signed into Strava as {PROFILE.title()}. "
                  "Use an Incognito window if necessary.\n"
                  "Open this URL in that window on this Mac within 5 minutes. "
                  f"Strava may reuse your previous approval automatically.\n{link}", flush=True)
        elif private_window:
            print(f"Close earlier Incognito windows. Open this URL in a new Chrome Incognito window on this Mac.\n"
                  f"Sign in as {PROFILE.title()} and check the athlete before approving within 5 minutes.\n{link}", flush=True)
        else:
            print("Approve read access in Strava. If no window opens, use this URL on this Mac:\n" + link)
            if chrome and sys.platform == "darwin":
                subprocess.run(["/usr/bin/open", "-a", "Google Chrome", link], check=False)
            else:
                webbrowser.open(link)
        until = time.monotonic() + 300
        while not answer and time.monotonic() < until:
            server.handle_request()
    if not answer:
        raise Problem("Sign-in timed out. Run setup again.")
    if isinstance(answer[0], Problem):
        raise answer[0]
    return answer[0]


def setup(include_private, preview_days=DEFAULT_DAYS, *, app=None, private_window=False,
          different_from=None, reuse_grant=False):
    if not sys.stdin.isatty():
        raise Problem("Run setup in a private Terminal window.")
    print(INFO)
    print(f"Selected profile is {PROFILE}. Check the athlete in the browser before approving.")
    if app is None:
        print("\nThe app owner enters the existing app credentials from", CONNECT)
    print("The selected athlete signs in to Strava and authorizes their own account.")
    if include_private is None:
        include_private = input("Also request Only You activities and hidden map areas? [y/N]  ").strip().lower() in ("y", "yes")
    scope = "activity:read_all" if include_private else "activity:read"
    if include_private:
        print("You requested Only You activities and privacy-zone locations as well.")
    else:
        print("Reads Everyone and Followers activities. No write permission.")
    if app is None:
        client = input("Client ID (digits): ").strip()
        if not re.fullmatch(r"[0-9]+", client) or not client.strip("0"):
            raise Problem("The Client ID must be a number.")
        client = client.lstrip("0")
        if different_from is not None and int(client) == int(different_from):
            raise Problem("That is the shared app. Enter the personal app's Client ID. No connection changed.")
        secret = getpass.getpass("Client secret (hidden, paste it here only): ").strip()
        if not secret:
            raise Problem("Missing client secret.")
    else:
        client, secret = app
        print("Using the same app. This athlete authorizes separately.")
    config = dict(client_id=client, client_secret=secret, scope=scope, days=preview_days)
    code = (authorize(client, scope, private_window=True, reuse_grant=reuse_grant)
            if private_window else authorize(client, scope))
    token(config, grant_type="authorization_code", code=code)
    if not reuse_grant:
        SNAP.unlink(missing_ok=True)
        STAMP.unlink(missing_ok=True)
        (ROOT / "weekly-limits").unlink(missing_ok=True)
    print("Connected. Future runs refresh authorization automatically.")


def ensure_separate_app(profile):
    """Under both profile locks, change only the selected athlete's app, once."""
    other = "mom" if profile == "dad" else "dad"
    select_profile(other)
    if not ACCOUNT.exists():
        raise Problem(f"Connect {other.title()} first, or use the single-profile download.")
    other_id = credentials()["client_id"]
    select_profile(profile)
    current = credentials() if ACCOUNT.exists() else None
    if current and int(current["client_id"]) != int(other_id):
        print(f"{profile.title()} already uses a separate app. Keeping the existing connection.")
        return
    if current and (not current.get("athlete_id") or current.get("scope") not in ("activity:read", "activity:read_all")):
        raise Problem("Cannot verify the current athlete and permissions. Connection left intact.")
    state = download_state()
    if state:
        check_journal_window(state)
    print(f"Connect {profile.title()}'s personal Strava app. Sign in as {profile.title()} only.")
    # Exchange a fresh authorization code. token() checks the saved athlete and
    # checkpoint before atomically replacing the old profile's connection.
    setup(current["scope"] == "activity:read_all" if current else None,
          current.get("days", DEFAULT_DAYS) if current else DEFAULT_DAYS,
          private_window=True, different_from=other_id)


def ensure_shared_app(source):
    """Under both locks, authorize the other athlete with the source app only."""
    target = "dad" if source == "mom" else "mom"
    select_profile(source)
    shared = credentials()
    select_profile(target)
    current = credentials()
    scope = current.get("scope")
    if (not shared.get("athlete_id") or not current.get("athlete_id")
            or shared["athlete_id"] == current["athlete_id"]
            or scope not in ("activity:read", "activity:read_all")):
        raise Problem("Cannot verify the two athletes and read permissions. Connections left intact.")
    state = download_state()
    if state:
        check_journal_window(state)
        if state["athlete"] != current["athlete_id"]:
            raise Problem("The saved athlete and journal disagree. Connections left intact.")
    if int(current["client_id"]) == int(shared["client_id"]):
        print(f"{target.title()} already uses {source.title()}'s app. Keeping both connections.")
        return
    print(f"Use {source.title()}'s app. Sign in as {target.title()} only.")
    # Share the app registration only. The athlete check in token() must succeed
    # before replacing the target connection with that athlete's own new tokens.
    setup(scope == "activity:read_all", current.get("days", DEFAULT_DAYS),
          app=(shared["client_id"], shared["client_secret"]), private_window=True, reuse_grant=True)


def disconnect(local_only):
    if ACCOUNT.exists() and not local_only:
        cfg = credentials()
        basic = base64.b64encode((cfg["client_id"] + ":" + cfg["client_secret"]).encode()).decode()
        try:
            request(OAUTH + "revoke", form={"token": cfg["refresh_token"], "token_type_hint": "refresh_token"},
                    auth="Basic " + basic, revoke=True)
        except Problem:
            raise Problem("Revocation failed. Revoke at " + ACCESS + " then run disconnect --local-only.") from None
    for path in (SNAP, ACCOUNT, STAMP, ROOT / "job.log", ROOT / "weekly-limits"):
        path.unlink(missing_ok=True)
    print("Connection and weekly preview removed. Close any open private journal tabs.")
    if (CACHE / "offline").exists():
        print("Offline downloads were left intact. Remove this profile's offline folder manually on revocation.")


class ReadMeter:
    """Count actual API attempts, including retries. Photo host traffic is separate."""
    def __init__(self):
        self.calls = 0
        self.resume_at = 0
        self.read_usage = None
        self.remaining = 90  # Conservative local fallback until Strava reports its read budget.
        self.daily_exhausted = False

    def charge(self):
        if self.remaining <= 0:
            raise ReadLimit("No more API reads available for this run.")
        self.remaining -= 1
        self.calls += 1

    def observe(self, headers):
        if not headers:
            return
        available = []
        for name in ("X-RateLimit", "X-ReadRateLimit"):
            try:
                limits = [int(n) for n in headers.get(name + "-Limit", "").split(",")]
                usage = [int(n) for n in headers.get(name + "-Usage", "").split(",")]
            except ValueError:
                continue
            if len(limits) == len(usage) == 2 and min(usage + limits) >= 0:
                available.extend(limit - used for limit, used in zip(limits, usage))
                if name == "X-ReadRateLimit":
                    self.read_usage = dict(used=usage[1], limit=limits[1], at=int(time.time()))
        # Only replace the conservative fallback when both sets are available.
        if len(available) == 4:
            self.remaining = min(available)
        elif available:
            self.remaining = min(self.remaining, *available)
        if available:
            self.daily_exhausted = min(available[1::2]) <= 0

    def pause(self):
        interval = 86400 if self.daily_exhausted else 900
        self.resume_at = (int(time.time()) // interval + 1) * interval + 3

    def resume(self):
        self.resume_at = 0
        self.read_usage = None
        self.remaining = 90
        self.daily_exhausted = False


class APIClient:
    def __init__(self):
        self.cfg = credentials()
        self.meter = ReadMeter()

    def get(self, endpoint, **params):
        for attempt in range(2):
            if self.meter.remaining <= 0:
                raise ReadLimit("No more API reads available for this run.")
            if attempt or time.time() + 300 >= self.cfg["expires_at"]:
                try:
                    token(self.cfg, grant_type="refresh_token", refresh_token=self.cfg["refresh_token"])
                except Problem as err:
                    # A refresh error must never look like an absent activity or photo.
                    raise ProfileError(f"Authorization refresh failed. {err}") from None
            try:
                return request(API + endpoint + ("?" + url.urlencode(params) if params else ""),
                               auth="Bearer " + self.cfg["access_token"], meter=self.meter)
            except Status as err:
                if err.code == 429:
                    raise ReadLimit("Strava rate limit reached. Try again later.") from None
                if err.code != 401:
                    raise
                SNAP.unlink(missing_ok=True)
                if attempt:
                    raise ProfileError("Access is no longer valid. Run setup to reconnect.") from None

    def optional(self, endpoint, **params):
        try:
            return self.get(endpoint, **params)
        except Status as err:
            if err.code in (400, 403, 404, 410, 422):
                return None
            raise


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        date = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return int(date.timestamp() * 1000) if date.tzinfo else None
    except (ValueError, OverflowError):
        return None


def number(v):
    return type(v) in (int, float) and math.isfinite(v)


def valid(p):
    return isinstance(p, (list, tuple)) and len(p) >= 2 and number(p[0]) and number(p[1]) and abs(p[0]) <= 90 and abs(p[1]) <= 180


def line_points(encoded):
    """Decode map geometry. A polyline has no per-point elevation or time."""
    if not isinstance(encoded, str):
        return []
    pos = 0
    xy = [0, 0]
    result = []
    while pos < len(encoded):
        for axis in range(2):
            value = shift = 0
            while True:
                if pos >= len(encoded) or shift > 30:
                    return []
                chunk = ord(encoded[pos]) - 63
                pos += 1
                if not 0 <= chunk <= 63:
                    return []
                value |= (chunk & 31) << shift
                if chunk < 32:
                    break
                shift += 5
            xy[axis] += (value >> 1) ^ -(value & 1)
        point = [xy[0] / 1e5, xy[1] / 1e5, None, None]
        if not valid(point):
            return []
        result.append(point)
    return result


def useful(points):
    return len(points) > 1 and any(p[:2] != points[0][:2] for p in points[1:])


def has_gps(a):
    """Look for exposed route evidence, independent of sport or device flags."""
    if any(valid(p) and (p[0] != 0 or p[1] != 0)
           for p in (a.get("start_latlng"), a.get("end_latlng"))):
        return True
    geometry = a.get("map") or {}
    return any(useful(line_points(geometry.get(field))) for field in ("polyline", "summary_polyline"))


def mapped_route(detail, summary):
    for field in ("polyline", "summary_polyline"):
        for row in (detail, summary):
            points = line_points((row.get("map") or {}).get(field))
            if useful(points):
                return points, "activity map" if field == "polyline" else "summary map"
    return [], ""


def stream_route(streams, a):
    streams = streams or {}
    if isinstance(streams, list):
        streams = {s["type"]: s for s in streams}
    coords, times, alts = ((streams.get(key) or {}).get("data") or [] for key in ("latlng", "time", "altitude"))
    start = timestamp(a.get("start_date"))
    points = []
    for i, p in enumerate(coords):
        if not valid(p):
            continue
        tm = start + round(1000 * times[i]) if start and len(times) == len(coords) and number(times[i]) else None
        alt = alts[i] if len(alts) == len(coords) and number(alts[i]) else None
        points.append([p[0], p[1], alt, tm])
    return points if useful(points) else []


def photo_location(location, track):
    # Legacy photo responses sometimes used longitude first. Only accept a
    # coordinate close to this activity. The journal resolves repeated passes.
    if not track or not isinstance(location, (list, tuple)) or len(location) != 2 or list(location) == [0, 0]:
        return {}
    score = float("inf")
    closest = {}
    for p in [location, location[::-1]]:
        if not valid(p):
            continue
        scale = math.cos(math.radians(p[0]))
        nearest = float("inf")
        x, y = None, None
        for lat, lon, *_ in track:
            u, v = ((lon - p[1] + 180) % 360 - 180) * scale, lat - p[0]
            if x is not None:
                dx, dy = u - x, v - y
                fraction = min(1, max(0, -(x * dx + y * dy) / (dx * dx + dy * dy or 1)))
                nearest = min(nearest, math.hypot(x + fraction * dx, y + fraction * dy))
            x, y = u, v
        if nearest < score and nearest * 111195 <= 180:
            score, closest = nearest, {"lat": p[0], "lon": p[1]}
    return closest


def trusted_image(link, *, stream_part=False):
    if not isinstance(link, str):
        return False
    try:
        loc = url.urlsplit(link)
        return (loc.scheme == "https" and loc.username is None and loc.port in (None, 443)
                and bool(loc.hostname) and (loc.hostname.endswith((".cloudfront.net", ".strava.com", ".stravausercontent.com"))
                                            or loc.hostname == "stream.mux.com"
                                            or (stream_part and loc.hostname.endswith(".mux.com")))
                and re.fullmatch(r"[a-z0-9\-.]+", loc.hostname) is not None)
    except ValueError:
        return False


def join_clip(parts):
    """Remux received video and optional audio. FFmpeg only sees local pipes."""
    executable = shutil.which("ffmpeg") or next((f for f in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg")
                                                if os.access(f,os.X_OK)), None)
    if not executable:
        raise VideoError("FFmpeg missing")
    with contextlib.ExitStack() as stack:
        files = []
        args = [executable,"-nostdin","-loglevel","error","-xerror"]
        for payload, fmt in parts:
            f = stack.enter_context(tempfile.TemporaryFile())
            f.write(payload)
            f.seek(0)
            files.append(f.fileno())
            args += ["-protocol_whitelist","pipe","-f",fmt,"-i",f"pipe:{f.fileno()}"]
        args += ["-map","0:v:0","-map","1:a:0" if len(parts)>1 else "0:a:0?",
                 "-map_metadata","-1","-c","copy"]
        if parts[-1][1] in ("mpegts","aac"):
            args += ["-bsf:a","aac_adtstoasc"]
        args += ["-movflags","frag_keyframe+empty_moov",
                 "-f","mp4","pipe:1"]
        try:
            result = subprocess.run(args, pass_fds=files, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=45)
        except (OSError,subprocess.TimeoutExpired):
            raise VideoError("FFmpeg unavailable or timed out") from None
        if result.returncode or not result.stdout:
            raise VideoError("video assembly failed")
        if len(result.stdout) > VIDEO_LIMIT:
            raise VideoError("size limit")
        return result.stdout


def hls_video(address, playlist):
    """Read a finite, unencrypted HLS clip. Never pass a network URL to FFmpeg."""
    remaining = VIDEO_LIMIT
    requests_left = 256

    def fetch(base, ref, limit):
        nonlocal remaining, requests_left
        try:
            target = url.urljoin(base,ref)
        except ValueError:
            raise VideoError("invalid playlist URL") from None
        if not trusted_image(target, stream_part=True):
            raise VideoError("unapproved stream host")
        if requests_left <= 0 or remaining <= 0:
            raise VideoError("size limit")
        requests_left -= 1
        raw = request(target, part_limit=min(remaining,limit))
        remaining -= len(raw)
        return target,raw

    def lines(raw):
        if len(raw)>MIB or not raw.lstrip().startswith(b"#EXTM3U"):
            raise VideoError("invalid playlist")
        text = raw.decode("utf8",errors="replace")
        if re.search(r"^\s*#EXT-X-(?:SESSION-)?KEY:(?!METHOD=NONE\s*$)",text,re.M):
            raise VideoError("protected stream skipped")
        if "#EXT-X-BYTERANGE" in text or "BYTERANGE=" in text:
            raise VideoError("byte-range playlist")
        return [s.strip() for s in text.splitlines() if s.strip()]

    def attrs(line):
        return {k:v.strip('"') for k,v in re.findall(r'([A-Z0-9-]+)=("[^"]*"|[^,]*)',line)}

    def track(base, rows):
        if "#EXT-X-ENDLIST" not in rows:
            raise VideoError("unfinished or live stream")
        payload = bytearray()
        for row in rows:
            if row.startswith("#EXT-X-MAP:"):
                row = attrs(row).get("URI")
                if not row:
                    raise VideoError("missing initialization segment")
            elif row.startswith("#"):
                continue
            _, chunk = fetch(base,row,remaining)
            if not chunk:
                raise VideoError("empty segment")
            payload.extend(chunk)
        if payload[4:8] in (b"ftyp",b"styp",b"moov"):
            fmt = "mov"
        elif payload[:1]==b"G" or payload.startswith(b"ID3") and b"G" in payload[:256]:
            fmt = "mpegts"
        elif payload.startswith((b"ID3",b"\xff\xf1",b"\xff\xf9")):
            fmt = "aac"
        else:
            raise VideoError("unsupported segment format")
        return payload,fmt

    master = lines(playlist)
    variants, audio = [], {}
    for idx,line in enumerate(master):
        if line.startswith("#EXT-X-MEDIA:"):
            info = attrs(line)
            if info.get("TYPE")=="AUDIO" and info.get("URI") and info.get("GROUP-ID"):
                group = info["GROUP-ID"]
                if group not in audio or info.get("DEFAULT")=="YES":
                    audio[group] = info["URI"]
        if line.startswith("#EXT-X-STREAM-INF:") and idx+1<len(master) and not master[idx+1].startswith("#"):
            info = attrs(line)
            rate = info.get("BANDWIDTH","0")
            variants.append((int(rate) if re.fullmatch(r"[0-9]{1,12}",rate) else 0,
                             master[idx+1],info.get("AUDIO")))
    if not variants:
        return join_clip([track(address,master)])
    # Try alternate renditions explicitly offered by this playlist. All attempts
    # share the same byte/request limits. Never retry a protected stream.
    tried = set()
    for _, variant, group in sorted(variants, key=lambda item:item[0], reverse=True):
        if (variant,group) in tried:
            continue
        tried.add((variant,group))
        try:
            base, raw = fetch(address, variant, MIB)
            tracks = [track(base,lines(raw))]
            if group in audio:
                base, raw = fetch(address, audio[group], MIB)
                tracks.append(track(base,lines(raw)))
            return join_clip(tracks)
        except VideoError as exc:
            if str(exc) not in {"unapproved stream host","unfinished or live stream","invalid playlist",
                                "unsupported segment format","empty segment","video assembly failed"}:
                raise
            failure = str(exc)
        except Status as exc:
            if exc.code not in (404,410):
                raise
            failure = f"HTTP {exc.code}"
        if len(tried) >= 3:
            break
    raise VideoError(failure)


@dataclass
class PhotoBudget:
    remaining: int = 96 * MIB
    capped: bool = False
    video_remaining: int = field(default_factory=lambda: EMBED_VIDEO_LIMIT)
    video_capped: bool = False
    video_records: int = 0
    video_diagnostics: Counter = field(default_factory=Counter)
    offline: Path | None = None


def post_text(value):
    return value.strip() if isinstance(value, str) else ""


def media_links(rec, issues=None):
    """Use the returned links only. An image rendition of a video is a poster."""
    urls = rec.get("urls") or {}
    direct = []
    def collect(value):
        if isinstance(value, str) and value.strip().startswith("https://"):
            direct.append(value.strip())
        elif isinstance(value, dict):
            if "url" in value:
                collect(value["url"])
            else:
                for key in sorted(value, key=lambda k:int(k) if str(k).isdigit() else 0, reverse=True):
                    collect(value[key])
        elif isinstance(value, list):
            for item in value:
                collect(item)
    for key in ("video_url", "video_urls", "playback_url", "playback_urls", "hls_url", "hls_urls", "hls"):
        collect(rec.get(key))
    video = rec.get("video")
    if isinstance(video, dict):
        for key in ("url", "urls", "playback_url", "playback_urls", "hls_url", "hls_urls", "hls"):
            collect(video.get(key))
    elif isinstance(video, str) and video.startswith("https://"):
        collect(video)
    if isinstance(urls, dict):
        for k, link in urls.items():
            if not trusted_image(link):
                continue
            if str(k).lower() in {"video","mp4","webm","mov","m4v","hls","m3u8"} or url.urlsplit(link).path.lower().endswith((".mp4",".mov",".m4v",".webm",".m3u8")):
                direct.append(link)
    kind = str(rec.get("media_type") or rec.get("type") or "").lower()
    if direct or kind == "video" or kind.startswith("video/") or video is True or rec.get("is_video") is True:
        collect(urls)
        links = []
        for u in dict.fromkeys(direct):
            if not trusted_image(u):
                if issues is not None:
                    issues.add("unapproved media host")
                continue
            path = url.urlsplit(u).path.lower()
            if path.endswith((".jpg",".jpeg",".webp",".png",".gif",".avif",".mpd")):
                if issues is not None:
                    issues.add("DASH playlist" if path.endswith(".mpd") else "poster only")
                continue
            links.append(u)
        # Prefer a single direct file if the response offers both formats.
        return True, sorted(links, key=lambda u: url.urlsplit(u).path.lower().endswith(".m3u8"))
    if not isinstance(urls, dict):
        return False, []
    return False, [urls[k] for k in sorted(urls,key=lambda k:int(k) if str(k).isdigit() else 0,reverse=True)]


def stage_clip(data, staging):
    """Store one already validated clip without adding its base64 to the route."""
    header, encoded = data.split(",",1)
    extension = next((ext for ext,mime in CLIP_TYPES.items() if header == f"data:{mime};base64"), None)
    if not extension:
        raise Problem("Unexpected clip format. Offline entry unchanged.")
    raw = base64.b64decode(encoded, validate=True)
    if not raw or len(raw) > VIDEO_LIMIT:
        raise Problem("Unexpected clip size. Offline entry unchanged.")
    name = hashlib.sha256(raw).hexdigest() + "." + extension
    write(staging / name,raw)
    return "clips/" + name


def download_photos(records, a, track, budget, seen, *, videos_only=False, saved_clips=()):
    # The weekly preview stays self-contained. Only the private offline journal
    # can use additional clip files. Finish those files before committing a route.
    if budget.offline is None:
        return collect_media(records,a,track,budget,seen,videos_only,saved_clips,None)
    with tempfile.TemporaryDirectory(dir=budget.offline,prefix=".staging-") as temp:
        staging = Path(temp)
        media = collect_media(records,a,track,budget,seen,videos_only,saved_clips,staging)
        clips = {m["src"] for m in media if m.get("video") and CLIP_PATH.fullmatch(m["src"])}
        for src in clips:
            dest = budget.offline / src
            if dest.parent.is_symlink() or dest.is_symlink():
                raise Problem("Unexpected clip path. Offline entry unchanged.")
            dest.parent.mkdir(mode=0o700,exist_ok=True)
            draft = staging / dest.name
            if dest.exists():
                # A prior interruption may have saved this exact clip already.
                if not dest.is_file() or not filecmp.cmp(draft,dest,shallow=False):
                    raise Problem("Existing clip differs. Both the clip and the offline entry were left intact.")
            else:
                os.replace(draft,dest)
        return media


def collect_media(records, a, track, budget, seen, videos_only, saved_clips, staging):
    media = []
    existing = {m["src"] for m in saved_clips}
    unmatched = {m["src"]:m.get("time") for m in saved_clips}
    saved_times = Counter(m.get("time") for m in saved_clips if m.get("time"))
    times = Counter(timestamp(r.get("created_at")) for r in records if isinstance(r,dict)) if saved_times else {}
    for rec in records:
        if not isinstance(rec, dict) or str(rec.get("activity_id", a["id"])) != str(a["id"]):
            continue
        if rec.get("source") == 2:
            continue
        item = rec.get("unique_id") or rec.get("id")
        if item and item in seen:
            continue
        issues = set()
        is_video, links = media_links(rec, issues)
        if is_video:
            budget.video_records += 1
            when = timestamp(rec.get("created_at"))
            if when and saved_times[when] == 1 and times[when] == 1:
                unmatched = {src:t for src,t in unmatched.items() if t != when}
                if item:
                    seen.add(item)
                continue
            if budget.video_capped and staging is None:
                budget.video_diagnostics["activity size limit"] += 1
                continue
        elif videos_only or rec.get("placeholder") or budget.capped:
            continue
        outcome = next((label for label in ("unapproved media host","DASH playlist","poster only")
                        if label in issues), "no video link")
        too_large = False
        for link in links:
            if not trusted_image(link) or link in seen or "placeholder" in url.urlsplit(link).path.lower():
                continue
            seen.add(link)  # Do not retry an expired URL listed under multiple sizes.
            kind = "HLS" if url.urlsplit(link).path.lower().endswith(".m3u8") else "file"
            try:
                data = request(link, video=True) if is_video else request(link, image=True)
            except (Status, VideoError) as exc:
                outcome = f"{kind} {exc}"
                continue
            except (Problem, http.client.HTTPException, ValueError):
                outcome = f"{kind} network or response error"
                continue
            separate = is_video and staging is not None and len(data) > budget.video_remaining
            if separate and data not in existing:
                data = stage_clip(data,staging)
            if is_video and data in existing:
                unmatched.pop(data,None)
                if item:
                    seen.add(item)
                outcome = None
                break
            if not separate and len(data) > (budget.video_remaining if is_video else budget.remaining):
                too_large = True
                outcome = "activity size limit"
                continue  # A smaller rendition may still fit.
            if is_video:
                if not separate:
                    budget.video_remaining -= len(data)
                outcome = f"{kind} saved"
            else:
                budget.remaining -= len(data)
            if item:
                seen.add(item)
            caption = post_text(rec.get("caption"))
            entry = dict(src=data, caption=caption, title=caption or a.get("name") or ("Activity video" if is_video else "Activity photo"))
            if is_video:
                entry["video"] = True
            entry.update(photo_location(rec.get("location"), track))
            when = timestamp(rec.get("created_at"))
            if when:
                entry["time"] = when  # Never infer from upload time.
            media.append(entry)
            break
        else:
            if too_large:
                if is_video:
                    budget.video_capped = True
                else:
                    budget.capped = True
        if is_video and outcome:
            budget.video_diagnostics[outcome] += 1
    if unmatched and videos_only:
        # Older clips have no stable media ID. A changed rendition of the same
        # clip could otherwise fill a gap while the missing clip is still absent.
        budget.video_diagnostics.clear()
        budget.video_diagnostics["existing clip could not be matched"] = max(0,budget.video_records-len(saved_clips))
        return []
    return media


def video_summary(counts):
    return "Video checks · " + " · ".join(f"{n} {label}" for label,n in sorted(counts.items()))


def photo_total(a, detail):
    for value in (detail.get("total_photo_count"), a.get("total_photo_count"),
                  (detail.get("photos") or {}).get("count")):
        if type(value) is int and value >= 0:
            return value
    return None


def images(api, a, track, budget, detail):
    total = photo_total(a, detail)
    if total == 0:
        return [], "none", 0
    if (budget.capped or budget.remaining <= 0) and (budget.video_capped or budget.video_remaining <= 0):
        budget.capped = True
        return [], "size limit", total
    path = f"/activities/{int(a['id'])}"
    # Try the older owner-only list. Even a successful response may contain
    # just placeholders or inaccessible URLs. Then try the documented cover.
    records = api.optional(path + "/photos", photo_sources="true", size=1600)
    seen = set()
    prior_videos = budget.video_records
    media = download_photos(records, a, track, budget, seen) if isinstance(records, list) else []
    if media:
        return media, "photo list", total
    if budget.capped and budget.video_capped:
        return [], "size limit", total
    summary = detail.get("photos") or {}
    # A failed video list followed by the same cover would count one clip twice.
    if budget.video_records > prior_videos:
        return [], "unavailable", total
    media = download_photos([summary.get("primary")], a, track, budget, seen)
    return media, "primary only" if media else "unavailable", total


def activity_type(sport):
    if sport.endswith("Ride") or sport in ("Handcycle", "Velomobile"):
        return "Cycling"
    if sport.endswith("Ski") or sport == "Snowboard":
        return "Skiing"
    if sport.endswith("Run"):
        return "Running"
    if sport in ("Hike", "Walk", "Snowshoe"):
        return "Hiking"
    return "Other"


def activity_rows(get, **params):
    """Strava can return short pages before the end. Stop on the empty page."""
    seen, previous, page = set(), None, 1
    while True:
        rows = get("/athlete/activities", page=page, per_page=200, **params)
        if not isinstance(rows, list):
            raise Problem("Strava did not return an activity list.")
        if not rows:
            return
        ids = tuple(int(row["id"]) for row in rows)
        if ids == previous:
            raise Problem("Strava repeated the same page. Stopped to avoid duplicate requests.")
        previous = ids
        page += 1
        for uid, row in zip(ids, rows):
            if uid not in seen:
                seen.add(uid)
                yield row


def photo_check(get, athlete_id):
    """Probe one owner's sample. Return only counts, never coordinates or image URLs."""
    activity = None
    for row in activity_rows(get):
        if (row.get("athlete") or {}).get("id") != athlete_id or not has_gps(row):
            continue
        count = row.get("total_photo_count") or 0
        if count and (activity is None or count > 1):
            activity = row
        if count > 1:
            break
    if activity is None:
        raise Problem("No activities with visible GPS and posted media found within the read permission and request budget.")
    uid = int(activity["id"])
    path = f"/activities/{uid}"
    def optional(endpoint, **params):
        try:
            return get(endpoint, **params), 200
        except Status as error:
            if error.code in (400,403,404,410,422):
                return None, error.code
            raise

    detail, detail_status = optional(path)
    detail = detail or {}
    track, route_source = mapped_route(detail, activity)
    if not track:
        streams, stream_status = optional(path + "/streams", keys="latlng,time,altitude", key_by_type="true")
        track = stream_route(streams, activity)
        route_source = f"stream (HTTP {stream_status})"
    if not track:
        raise Problem("The selected activity had no usable route. Skipped its photo request.")
    total = photo_total(activity, detail)
    if total == 0:
        raise Problem("The activity no longer lists any photos. Skipped its photo request.")
    activity = {**activity, **detail}
    records, status = optional(path + "/photos", photo_sources="true", size=1600)
    if not isinstance(records, list):
        records = []
    source = "photo list"
    if not records:
        primary = (detail.get("photos") or {}).get("primary")
        records = [primary] if primary else []
        source = f"activity detail (HTTP {detail_status}), primary only"
    records = [r for r in records if isinstance(r,dict) and r.get("source") != 2
               and str(r.get("activity_id",uid)) == str(uid)]
    photos = [r for r in records if not media_links(r)[0] and not r.get("placeholder")]
    clips = [r for r in records if media_links(r)[0]]
    located = [r for r in photos if valid(r.get("location")) and list(r["location"]) != [0,0]]
    near = sum(bool(photo_location(r["location"],track)) for r in located)
    timed = sum(timestamp(r.get("created_at")) is not None for r in photos)
    caption_fields = sum("caption" in r for r in photos)
    captions = sum(bool(post_text(r.get("caption"))) for r in photos)

    def field_status(key):
        if key not in activity:
            return "missing"
        return "present" if post_text(activity[key]) else "blank"

    budget = PhotoBudget()
    media = download_photos(records, activity, track, budget, set())
    videos = sum(bool(item.get("video")) for item in media)
    downloaded = len(media) - videos
    return [
        f"Activity details (HTTP {detail_status}) · title {field_status('name')} · description {field_status('description')}",
        f"Route from {route_source} · {len(track)} GPS points",
        f"Activity photo list · HTTP {status} · {total} media items listed by Strava",
        f"Source · {source} · {len(photos)} photo records · {downloaded} images retrieved",
        f"Videos · {len(clips)} indicated · {sum(bool(media_links(r)[1]) for r in clips)} with candidate links · {videos} files retrieved",
        *([video_summary(budget.video_diagnostics)] if budget.video_diagnostics else []),
        f"Photo coordinates · {len(located)} returned · {near} within 180 m of this route",
        f"Photo capture timestamps · {timed} returned",
        f"Photo captions · {captions} nonempty · field returned for {caption_fields} of {len(photos)} photos",
    ]


def check_photos():
    if not sys.stdin.isatty():
        raise Problem("Open CheckStrava.command in Terminal.")
    print("One-time check of your Strava route, photos, videos, and text. No family profiles or files are changed.")
    print("Use the app at", CONNECT, "with localhost as its callback domain.")
    print("Read access covers Everyone and Followers activities. Check the athlete shown before approving.")
    print("Credentials stay in memory. You can remove the app afterwards at", ACCESS)
    client = input("Client ID (digits)  ").strip()
    if not re.fullmatch(r"[0-9]+", client):
        raise Problem("The Client ID must be a number.")
    secret = getpass.getpass("Client secret (hidden, paste here only)  ").strip()
    if not secret:
        raise Problem("Missing client secret.")
    code = authorize(client, "activity:read", chrome=True)
    result = request(OAUTH+"token",form=dict(client_id=client,client_secret=secret,
                     grant_type="authorization_code",code=code))
    token_value = result["access_token"]
    athlete_id = int(result["athlete"]["id"])
    meter = ReadMeter()
    def get(endpoint, **params):
        target = API + endpoint + ("?" + url.urlencode(params) if params else "")
        return request(target, auth="Bearer "+token_value, meter=meter)
    print("Looking for an activity with several photos…",flush=True)
    print("\n".join(photo_check(get,athlete_id)))
    print(f"Strava API reads including activity listing · {meter.calls}")
    print("Finished. No credentials, post text, media, or GPS data were written to disk by this check.")


def visible_activities(api, **params):
    for a in activity_rows(api.get, **params):
        if visible(api, a):
            yield a


def visible(api, a):
    owner = (a.get("athlete") or {}).get("id")
    if owner and api.cfg.get("athlete_id") and int(owner) != api.cfg["athlete_id"]:
        return False
    return not a.get("private") or api.cfg["scope"] == "activity:read_all"


def estimate(api):
    """Count the authorized history using only list pages. Never save the rows."""
    gps = skipped = with_photos = unknown = 0
    for row in visible_activities(api):
        if not has_gps(row):
            skipped += 1
            continue
        gps += 1
        count = row.get("total_photo_count")
        if count is None:
            unknown += 1
        elif count > 0:
            with_photos += 1
    print(f"Visible history · {gps} with GPS evidence · {skipped} skipped without visible GPS")
    print(f"Posted media · {with_photos} GPS activities with media · {unknown} with unknown counts")
    print(f"List reads used now · {api.meter.calls}")
    print(f"Estimated detail and photo-list reads for that history · {gps + with_photos + unknown}")
    print("Estimate assumes one detail read per GPS activity and a photo list for positive or unknown counts.")
    print("Route recovery, repeated listing, and retries can add reads. No routes or photos were downloaded separately.")


def fetch(api, start, stop, title=None, photos_only=False, *, streams=False):
    rows = []
    skipped = 0
    for a in visible_activities(api, after=start - 1, before=stop):
        if not has_gps(a):
            skipped += 1
            continue
        if photos_only and a.get("total_photo_count") == 0:
            continue
        rows.append(a)
    rows.sort(key=lambda a: a.get("start_date", ""), reverse=True)
    return fetch_rows(api, rows, title, photos_only, streams, skipped)


def fetch_rows(api, rows, title=None, photos_only=False, streams=False, skipped=0, *, quiet=False, offline=None):
    unmapped = stream_reads = 0
    budget = PhotoBudget(offline=offline)
    stopped = ""
    listing, groups = [], {}
    for index, a in enumerate(rows, 1):
        if not quiet and sys.stdout.isatty() and (index == 1 or index % 5 == 0 or index == len(rows)):
            print(f"Fetching routes and media · activity {index} of {len(rows)}", flush=True)
        uid = str(int(a["id"]))
        name = post_text(a.get("name")) or "Activity"
        description = post_text(a.get("description"))
        day = (a.get("start_date_local") or a["start_date"])[:10]
        sport = a.get("sport_type") or a.get("type") or "Activity"
        kind = activity_type(sport)
        track, media, source, total = [], [], "request limit", a.get("total_photo_count")
        previous_records = budget.video_records
        previous_checks = budget.video_diagnostics.copy()
        try:
            # The same detail response supplies geometry, post text and the cover.
            path = f"/activities/{uid}"
            detail = api.optional(path) or {}
            description = post_text(detail.get("description", description))
            name = post_text(detail.get("name")) or name
            total = photo_total(a, detail)
            if photos_only and total == 0:
                continue
            track, route_source = mapped_route(detail, a)
            if streams or not track:
                stream_reads += 1
                raw = api.optional(path + "/streams", keys="latlng,time,altitude", key_by_type="true")
                points = stream_route(raw, a)
                if points:
                    track, route_source = points, "GPS stream"
            if not track:
                unmapped += 1
                continue
            media, source, total = images(api, dict(a, name=name), track, budget, detail)
        except ReadLimit as err:
            stopped = str(err)
            if not track:
                if not listing:
                    raise
                break
        key = "group-" + kind if title else "activity-" + uid
        listing.append(dict(id=uid, date=day, name=name, description=description, sport=sport,
                            device=a.get("device_name") or "", count=total, source=source,
                            loaded=len(media), group=key, route_source=route_source,
                            videos=sum(bool(m.get("video")) for m in media),
                            video_records=budget.video_records-previous_records,
                            video_reader=VIDEO_READER, video_diagnostics=dict(budget.video_diagnostics-previous_checks)))
        trip = groups.setdefault(key, dict(id=key, title=title or name, date=day, region=sport, kind=kind,
                                           tracks=[], routeNames=[], media=[], links=[]))
        trip["tracks"].insert(0, track)
        trip["routeNames"].insert(0, name)
        trip["links"].insert(0, uid)
        for image in media:
            image["activity"] = uid
        trip["media"].extend(media)
        if stopped:
            break
    trips = list(groups.values())
    if title and len(trips) > 1:
        for trip in trips:
            trip["title"] = f"{title} · {trip['kind']}"
    return dict(at=time.time(), entries=listing, trips=trips, capped=budget.capped or budget.video_capped,
                skipped=skipped, unmapped=unmapped, stream_reads=stream_reads,
                reads=api.meter.calls if hasattr(api, "meter") else None,
                stopped=stopped, requested=len(rows), profile=PROFILE)


def coverage(snapshot):
    rows = snapshot["entries"]
    count = sum(a["loaded"] for a in rows)
    videos = sum(a.get("videos",0) for a in rows)
    indicated = sum(a.get("video_records",0) for a in rows)
    known = [a for a in rows if a["count"] is not None]
    total = sum(a["count"] for a in known)
    covers = sum(a.get("source") == "primary only" for a in rows)
    result = f'{len(rows)} activities · {sum(bool(a["group"]) for a in rows)} GPS routes'
    if indicated or videos:
        result += f" · {count-videos} photos · {videos} videos downloaded of {indicated} indicated"
    elif len(known) == len(rows):
        result += f" · {count} photos loaded of {total} listed"
    else:
        result += f" · {count} photos loaded · {len(rows)-len(known)} activities with unknown totals"
    if covers:
        result += f" · Primary photo fallback on {covers}"
    if snapshot.get("skipped"):
        result += f' · {snapshot["skipped"]} skipped without visible GPS'
    if snapshot.get("unmapped"):
        result += f' · {snapshot["unmapped"]} without usable routes'
    if snapshot.get("reads") is not None:
        result += f' · {snapshot["reads"]} API reads including listing and {snapshot["stream_reads"]} stream requests'
    if snapshot.get("stopped"):
        result += f' · Partial result for {len(rows)} of {snapshot["requested"]} activities. {snapshot["stopped"]}'
    if snapshot.get("capped"):
        result += " · Media size limit reached"
    return result


def summary(snapshot):
    rows = snapshot["entries"]
    missing = sum(max(0, (a["count"] or 0) - a["loaded"]) for a in rows)
    print(coverage(snapshot))
    if missing:
        print(f"{missing} listed media items unavailable or unsupported. Open the originals in Strava.")
    if snapshot["capped"] or snapshot.get("stopped"):
        print("Choose a shorter date range or try --photos-only.")


def feed_html(trips, *, private=False):
    """Adapt the included v3 journal without editing its source file."""
    page = TEMPLATE.read_text(encoding="utf8")
    slot = '<script id="tripFeed" type="application/json">[]</script>'
    if slot not in page or "const samples=[" not in page or "let data=samples.slice()" not in page:
        raise Problem("Use the bundled journal template.")
    # Remove sample photos, sample data, auto-discovery and IndexedDB reads.
    page = page[:page.index("const mediaAssets=")] + "const mediaAssets={};\n" + page[page.index("const asset=name=>"):]
    page = page[:page.index("const samples=[")] + "const samples=[];\n" + page[page.index("let data=samples.slice()"):]
    page = page.replace("let data=samples.slice()", """let data=JSON.parse($('tripFeed').textContent).map(raw=>{
      const t=fromFeed(raw);t.links=raw.links||[];return t
    })""", 1)
    page = re.sub(r"^start\(\);", "$('demo').hidden=$('aboutDemo').hidden=$('add').hidden=true;", page, flags=re.M)
    page = page.replace('const pristine="<!doctype html>\\n"+document.documentElement.outerHTML;', "const pristine='';")
    page = page.replace("const describe=kind=>", "const describe=kind=>['Running','Other','Downhill','Cross-country','Snowshoe','Snowboarding'].includes(kind)?kind:", 1)
    page = page.replace("Hiking:'hike',Cycling:'ride'", "Hiking:'hike',Running:'run',Cycling:'ride'", 1)
    page = page.replace("const activities=['Hiking','Cycling','Skiing'];",
                        "const activities=[...new Set(JSON.parse($('tripFeed').textContent).flatMap(t=>[t.kind,...(t.routeKinds||[])]))];", 1)
    page = page.replace("t.kind==='Skiing'?", "['Skiing','Downhill','Snowboarding'].includes(t.kind)?")
    page = page.replace("kind==='Skiing'?stats.down", "['Skiing','Downhill','Snowboarding'].includes(kind)?stats.down")
    if private:
        page = page.replace("const allowBasemaps=true;", "const allowBasemaps=false;")
        # Resolve photo GPS and timestamps within the source activity even if
        # another day's ride crossed precisely the same road.
        page = page.replace("src:safeSource(m.src),routeIndex:Number.isInteger(m.routeIndex)?m.routeIndex:undefined,lat:m.lat",
                            "src:safeSource(m.src),routeIndex:raw.links.indexOf(m.activity),lat:m.lat")
        page = page.replace("...matchRouteMedia(m,points,stats.dist)", "...matchWithinActivity(m,points,stats.dist)")
        page = page.replace("function matchRouteMedia(m,points,dist){", """
function matchWithinActivity(m,points,dist){
 if(!Number.isInteger(m.routeIndex)||m.routeIndex<0||m.at!=null)return matchRouteMedia(m,points,dist);
 const begin=points.findIndex(p=>p[4]===m.routeIndex);
 if(begin<0)return {at:null,how:'Unpinned'};
 let end=begin+1;while(end<points.length&&points[end][4]===m.routeIndex)end++;
 const segment=points.slice(begin,end),result=matchRouteMedia(m,segment,measure(segment).dist);
 if(result.at!=null)result.at=line(dist[begin],dist[end-1],result.at);
 return result
}
function matchRouteMedia(m,points,dist){""",1)
        page = page.replace("if(!t.temporary)$('mapLabel').innerHTML=", "if(false)$('mapLabel').innerHTML=")
        page = page.replace("$('mapLabel').title='View this point in Google Maps'", "$('mapLabel').title=''")
        page = page.replace("function choose(i,j=-1){", """function choose(i,j=-1){
          $('tripNote').innerHTML=(i<0?trip.links:[trip.links[i]]).map((id,n)=>
          '<a class="origin" target="_blank" rel="noreferrer" href="https://www.strava.com/activities/'+Number(id)+'">View on Strava'+(i<0&&trip.links.length>1?' · '+(n+1):'')+'</a>').join(' &nbsp; ');
          const noteId=trip.links.length===1?trip.links[0]:trip.links[i];
          const description=$('description-'+noteId);
          if(description){
            const note=document.createElement('span');
            note.className='postText';
            note.textContent=description.textContent;
            $('tripNote').prepend(note);
          }""")
        page = re.sub(r"^ \$\('tripNote'\)\.textContent=.*?;$", "", page, flags=re.M)
        page = page.replace('id="routeFile"', 'id="routeFile" hidden', 1)
        page = page.replace('id="bio">About us', 'id="bio">Activities', 1)
        page = page.replace("$('bio').onclick=()=>{", "$('bio').onclick=()=>{$('logbook').showModal();return;", 1)
    # Do this last, after all transformations, so user content stays inert.
    payload = encode(trips).decode().replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return page.replace(slot, slot.replace("[]", payload), 1)


def preview_deadline(data):
    if "journal_deadline" in data:
        return min(time.time() + TTL, data["journal_deadline"])
    return data["at"] + TTL


def private_page(data):
    rows = []
    for item in data["entries"]:
        uid = int(item["id"])
        name, sport, day = [html.escape(item[k]) for k in ("name", "sport", "date")]
        if item["group"]:
            name = f'<a class="openRoute" href="#trip/{url.quote(item["group"])}">{name}</a>'
        description = html.escape(item.get("description") or "")
        if description:
            description = f'<div class="postText" id="description-{uid}">{description}</div>'
        videos = item.get("videos",0)
        count = str(item["loaded"]) + (f' of {item["count"]}' if item["count"] else "") + " photos"
        if videos or item.get("video_records"):
            count = f'{item["loaded"]-videos} photos · {videos} of {item["video_records"]} videos'
        source = " · " + html.escape(item["source"]) if item.get("source", "none") != "none" else ""
        if item.get("route_source"):
            source += " · " + html.escape(item["route_source"])
        rows.append(f"""<article><strong>{name}</strong><br>{day} · {sport} · {count}{source}
          <a class="origin" rel="noreferrer" target="_blank" href="https://www.strava.com/activities/{uid}">View on Strava</a>
          {description}</article>""")
    title = "Private activity journal"
    name = {"mom": "Susan", "dad": "John"}.get(data.get("profile"))
    if name:
        title = name + " · " + title
    when = dt.datetime.fromtimestamp(data["at"]).strftime("%b %d, %Y at %H:%M")
    msg = f'Only on this Mac · Updated {when} · <a href="{ACCESS}" rel="noreferrer" target="_blank">Manage access</a>'
    content = '<h2>Activities</h2><p>' + html.escape(coverage(data)) + '</p><p>' + msg + '</p>' + ("".join(rows) or "No activities in this date range.")
    style = """<style>.private{text-align:center;padding:14px;background:#152928;color:#faf9f4;
      font:500 14px/1.5 system-ui}.private a{color:inherit}.origin{font:bold .9rem system-ui;color:#c24300;
      display:inline-block;margin-left:7px}#logbook article{border-top:1px solid #ced5cc;padding:17px 0;}
      #logbook .postText,#tripNote .postText{display:block;white-space:pre-wrap;overflow-wrap:anywhere;
      color:#243b32;font:400 1rem/1.55 system-ui;margin:8px 0;max-width:72ch}
      .openRoute{color:#185e55}
      #logbook p{font-size:14px;margin-bottom:20px}#logbook{font:16px/1.7 system-ui;max-width:min(680px,92vw)}</style>"""
    deadline = int(preview_deadline(data) * 1000)
    expire = """<script>
      function expireJournal(){if(Date.now()>=DEADLINE)location.replace('about:blank')}
      setInterval(expireJournal,30000);addEventListener('pageshow',expireJournal);
      document.addEventListener('visibilitychange',expireJournal);expireJournal();
      document.querySelectorAll('.openRoute').forEach(a=>a.onclick=()=>document.getElementById('logbook').close());
    </script>""".replace("DEADLINE", str(deadline))
    if not data["trips"]:
        return (f'<!doctype html><meta charset="utf-8"><title>{title}</title>{style}'
                f'<main id="logbook" style="margin:32px auto">{content}</main>{expire}').encode()
    page = feed_html(data["trips"], private=True)
    addition = f"""{style}<div class="private">{title} · {msg}</div>
      <dialog id="logbook"><button class="close round" onclick="this.closest('dialog').close()" aria-label="Close">×</button>
      <div class="padded">{content}</div></dialog>{expire}"""
    # A direct route link can select a description on the first render.
    marker = '<script id="tripFeed"'
    return page.replace(marker, addition + marker, 1).encode()


class PreviewServer(socketserver.ThreadingMixIn, LocalServer):
    daemon_threads = True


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


def journal_reader(snapshot, path, deadline):
    """Only the selected entry's clips are reachable under the random preview URL."""
    page = private_page(snapshot)
    clips = {}
    if "journal_deadline" in snapshot and snapshot.get("profile") == PROFILE:
        for trip in snapshot["trips"]:
            for item in trip["media"]:
                src = item.get("src","")
                match = CLIP_PATH.fullmatch(src) if item.get("video") else None
                if match:
                    clips[path+src] = (CACHE / "offline" / src,CLIP_TYPES[match[1]])

    class Reader(LocalHandler):
        def do_GET(self):
            if not self.okay() or time.time() >= deadline:
                return self.send(404,b"")
            if self.path == path and self.command == "GET":
                return self.send(200,page)
            if self.path not in clips:
                return self.send(404,b"")
            file,mime = clips[self.path]
            if file.parent.is_symlink() or file.is_symlink() or not file.is_file():
                return self.send(404,b"")
            with file.open("rb") as source:
                size = os.fstat(source.fileno()).st_size
                if not 0 < size <= VIDEO_LIMIT:
                    return self.send(404,b"")
                requested = self.headers.get("Range")
                span = clip_range(requested,size)
                if not span:
                    self.send_response(416)
                    self.send_header("Content-Range",f"bytes */{size}")
                    self.send_header("Content-Length","0")
                    self.end_headers()
                    return
                start,stop = span
                self.send_response(206 if requested else 200)
                self.send_header("Content-Type",mime)
                self.send_header("Cache-Control","no-store, private")
                self.send_header("Cross-Origin-Resource-Policy","same-origin")
                self.send_header("X-Content-Type-Options","nosniff")
                self.send_header("Accept-Ranges","bytes")
                self.send_header("Content-Length",str(stop-start))
                if requested:
                    self.send_header("Content-Range",f"bytes {start}-{stop-1}/{size}")
                self.end_headers()
                if self.command == "HEAD":
                    return
                source.seek(start)
                while source.tell() < stop and time.time() < deadline:
                    chunk = source.read(min(stop-source.tell(),256*1024))
                    if not chunk:
                        break
                    self.wfile.write(chunk)

        do_HEAD = do_GET

    return Reader


def serve(snapshot):
    path = "/" + secrets.token_urlsafe(24) + "/"
    deadline = min(time.time() + 900, preview_deadline(snapshot))
    reader = journal_reader(snapshot,path,deadline)
    with PreviewServer(("127.0.0.1", 0), reader) as server:
        server.timeout = 1
        link = f"http://127.0.0.1:{server.server_port}{path}"
        print("Opening your private journal. Reloads are available for 15 minutes.\n"
              "Press Ctrl+C to end the preview server. The loaded tab still works.\n" + link, flush=True)
        webbrowser.open(link)
        while time.time() < deadline:
            server.handle_request()


def last_sunday(now):
    # Python Monday=0. Use local wall time so the job follows daylight savings.
    due = (now - dt.timedelta(days=(now.weekday() + 1) % 7)).replace(hour=9, minute=0, second=0, microsecond=0)
    return due if due <= now else due - dt.timedelta(days=7)


def schedule_plist(executable, copy):
    return plistlib.dumps({
        "Label": LABEL,
        "ProgramArguments": [str(executable), "-I", str(copy), "--profile", PROFILE, "tick"],
        "RunAtLoad": True, "StartInterval": 21600,  # Local expiry and missed-run checks.
        "StartCalendarInterval": {"Weekday": 0, "Hour": 9, "Minute": 0},
        "ProcessType": "Background",
        "StandardOutPath": str(ROOT / "job.log"),
        "StandardErrorPath": str(ROOT / "job.log")
    })


def weekly(enable):
    if sys.platform != "darwin":
        raise Problem("The included weekly installer requires macOS.")
    domain = "gui/" + str(os.getuid())
    cmd = ["/bin/launchctl"]
    if enable:
        credentials()
    if AGENT.exists():
        result = subprocess.run(cmd + ["bootout", domain + "/" + LABEL], capture_output=True)
        if result.returncode and subprocess.run(cmd + ["print", domain + "/" + LABEL], capture_output=True).returncode == 0:
            raise Problem("Could not stop the existing weekly job. Check macOS Login Items.")
        AGENT.unlink()
    copy = ROOT / "weekly.py"
    (ROOT / "weekly-limits").unlink(missing_ok=True)
    if not enable:
        for path in (SNAP, STAMP, copy):
            path.unlink(missing_ok=True)
        print("Weekly sync disabled. Weekly preview cleared. Offline downloads unchanged.")
        return
    write(copy, SOURCE.read_bytes())
    write(AGENT, schedule_plist(sys.executable, copy))
    write(ROOT / "job.log", b"")
    result = subprocess.run(cmd + ["bootstrap", domain, str(AGENT)], capture_output=True)
    if result.returncode:
        AGENT.unlink(missing_ok=True)
        raise Problem("Could not install the LaunchAgent. Check Login Items and run weekly on again.")
    print("Weekly refresh enabled for Sundays at 9 AM local time. The Mac must be logged in.")


def download_state():
    """Inspect a checkpoint without changing it, including after a long pause."""
    path = CACHE / "offline" / "session.json"
    try:
        state = json.loads(path.read_bytes())
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        raise Problem("Cannot read the download checkpoint. Offline files left intact.") from None
    if (not isinstance(state, dict) or state.get("profile") != PROFILE
            or type(state.get("athlete")) is not int or type(state.get("at")) not in (int,float)
            or not math.isfinite(state["at"])):
        raise Problem("Unexpected download checkpoint. Offline files left intact.")
    return state


def check_journal_window(state):
    age = time.time() - state["at"]
    if age < 0:
        raise Problem("Check the Mac clock. The session starts in the future. Offline files left intact.")
    if age >= JOURNAL_WINDOW:
        raise Problem("Seven-day cache limit reached. Offline files left intact. Manual cleanup is due.")


def expire():
    """Only the separate weekly preview may be cleaned up automatically."""
    if SNAP.exists() and (not AGENT.exists() or time.time() - SNAP.stat().st_mtime >= TTL):
        SNAP.unlink(missing_ok=True)


def saved_entry(path):
    """Read the entry header without decoding the photos in the trip payload."""
    with gzip.open(path,"rb") as src:
        head = src.read(65536).decode("utf8",errors="ignore")
    start = re.search(r'"entries"\s*:\s*\[\s*', head)
    if start:
        try:
            return json.JSONDecoder().raw_decode(head, start.end())[0]
        except ValueError:
            pass
    return json.loads(gzip.decompress(path.read_bytes()))["entries"][0]


def media_totals(entry):
    videos = entry.get("videos", 0)
    return dict(photos=entry["loaded"]-videos, videos=videos,
                video_records=entry.get("video_records",0),
                gaps=max(0, (entry.get("count") or 0) - entry["loaded"]))


RETRYABLE_V1 = {"HLS unapproved stream host", "HLS unfinished or live stream",
                "file poster or unsupported response"}


def history_boundary(rows):
    # Repeat the oldest UTC second so activities tied across pages are preserved.
    starts = [timestamp(row.get("start_date")) for row in rows]
    return min(starts) // 1000 + 1 if starts and None not in starts else None


def split_history_page(api, before, page, deadline):
    """Read a failed 200-item page in aligned slices. Only subdivide a 404."""
    rows, missing = [], []
    requests = consecutive = 0

    def read_slice(offset, size):
        nonlocal requests, consecutive
        # A single faulty item costs at most 16 subdivision reads. Bound outages.
        if requests >= 40 or consecutive >= 8 or time.time() >= deadline:
            raise ProfileError("Stopped subdividing the activity list. Batch left unchanged.")
        requests += 1
        try:
            part = api.get("/athlete/activities", before=before, page=offset//size+1, per_page=size)
        except Status as err:
            if err.code != 404:
                raise ProfileError(f"Activity list subdivision failed. {err}") from None
            consecutive += 1
            if size == 1:
                missing.append(offset+1)
                return
            # 100 -> 50 -> 25 -> 5 -> 1. Each child starts on a page boundary.
            child = size // (2 if size % 2 == 0 else 5)
            for start in range(offset, offset+size, child):
                read_slice(start, child)
            return
        consecutive = 0
        if not isinstance(part, list) or len(part) > size:
            raise ProfileError("Invalid activity list subdivision. Batch left unchanged.")
        rows.extend(part)

    start = (page-1)*200
    read_slice(start, 100)
    read_slice(start+100, 100)
    # All-empty subpages cannot establish the end after a failed parent request.
    if not rows or len({int(r["id"]) for r in rows}) != len(rows):
        raise ProfileError("Activity list subdivisions were empty or overlapped. Batch left unchanged.")
    return rows, missing


class JournalDownload:
    """One private offline journal session. Only the current list page is queued."""
    def __init__(self, api):
        self.api, self.meter = api, api.meter
        self.name = PROFILE
        self.folder = CACHE / "offline"
        self.session = self.folder / "session.json"
        self.pending = self.folder / "pending.json.gz"
        self.page = self.folder / "page.json.gz"
        self.checks = Counter()
        self.repairs = []
        self.rechecked_history = False
        self.targeted = set()
        size_misses = 0
        self.years = Counter()
        self.oldest = None
        self.repair_misses = 0
        self.state = download_state()
        if self.state:
            if self.state["athlete"] != api.cfg["athlete_id"]:
                raise Problem("This journal belongs to a different athlete. Offline files left intact.")
            check_journal_window(self.state)
        if not self.state:
            if self.folder.exists() and any(self.folder.iterdir()):
                raise Problem("Unrecognized files in the offline journal directory. No files changed.")
            self.state = dict(at=time.time(), profile=PROFILE, athlete=api.cfg["athlete_id"],
                              page=0, index=0, count=0, photos=0, skipped=0, gaps=0, done=False)
            self.save()
        self.rows = []
        if self.state["page"] and not self.state["done"]:
            queued = json.loads(gzip.decompress(self.page.read_bytes()))
            if queued["page"] != self.state["page"]:
                # An interruption between the two atomic writes of a new page.
                for key in ("before", "list_page", "boundary", "last_ids", "skipped",
                            "history_pending", "history_scanned"):
                    if key in queued:
                        self.state[key] = queued[key]
                self.state.update(page=queued["page"], index=0)
            self.rows = queued["items"]
        self.memo = json.loads(gzip.decompress(self.pending.read_bytes())) if self.pending.exists() else {}
        self.seen = set()
        # Earlier versions either skipped videos or tried direct files only.
        self.state.setdefault("video_checked", {})
        stream_checked = self.state.setdefault("stream_checked", {})
        self.state.setdefault("retry_checks", {})
        totals = dict(photos=0, videos=0, video_records=0, gaps=0)
        for path in self.folder.glob("*.route"):
            entry = saved_entry(path)
            uid = path.stem
            self.seen.add(int(uid))
            counts = self.prior_counts(uid,entry)
            self.record_date(entry)
            checks = self.previous_checks(uid,entry)
            self.checks.update(checks)
            for key, value in counts.items():
                totals[key] += value
            unchecked_gap = "videos" not in entry and counts["gaps"] and uid not in self.state["video_checked"]
            missing = counts["video_records"] > counts["videos"] and "video_diagnostics" not in entry
            version = entry.get("video_reader",1)
            size_retry = version < 3 and checks.get("activity size limit",0) > 0
            format_retry = (version < 2 and uid not in self.state["retry_checks"]
                            and RETRYABLE_V1.intersection(checks))
            if counts["video_records"] > counts["videos"] and (size_retry or format_retry):
                if size_retry:
                    size_misses += checks["activity size limit"]
                self.targeted.add(uid)
                self.repairs.append(path)
            elif uid not in stream_checked and uid not in self.state["retry_checks"] and (unchecked_gap or missing):
                self.repairs.append(path)
        self.repairs.sort(key=lambda path: path.stem in self.targeted)
        self.state.update(totals, count=len(self.seen))
        self.save()
        if self.repairs:
            print(f"{PROFILE.title()} · checking {len(self.repairs)} earlier activities for missing videos", flush=True)
        if size_misses:
            print(f"{PROFILE.title()} · retrying {size_misses} videos skipped by the old activity size limit", flush=True)
        self.report_dates()

    def record_date(self, entry):
        day = entry.get("date")
        if isinstance(day,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",day):
            self.years[day[:4]] += 1
            self.oldest = min(day, self.oldest or day)

    def report_dates(self):
        if self.oldest:
            counts = " · ".join(f"{year} ({n})" for year,n in sorted(self.years.items()))
            print(f"{self.name.title()} · oldest saved {self.oldest} · saved routes by year · {counts}", flush=True)

    def previous_checks(self, uid, entry):
        if entry.get("video_reader",1) >= VIDEO_READER and "video_diagnostics" in entry:
            return entry["video_diagnostics"]
        return self.state["retry_checks"].get(uid,entry.get("video_diagnostics",
                                                       self.state["stream_checked"].get(uid,{})))

    def prior_counts(self, uid, entry):
        # Earlier failed video checks only recorded the count in session.json.
        counts = media_totals(entry)
        counts["video_records"] = max(counts["video_records"],self.state["video_checked"].get(uid,0))
        return counts

    def has_work(self):
        return (bool(self.repairs) and self.repair_misses < 2) or not self.state["done"]

    def record_checks(self, checks):
        if checks:
            first = not self.checks
            self.checks.update(checks)
            if first:
                print(f"{self.name.title()} · {video_summary(self.checks)}", flush=True)

    def recover_videos(self):
        path = self.repairs[-1]
        uid = path.stem
        result = self.api.optional(f"/activities/{int(uid)}/photos", photo_sources="true", size=1600)
        available = isinstance(result,list)
        if not available:
            print(f"{self.name.title()} · earlier media list unavailable. Skipping this activity.",flush=True)
            result = []
        records = [r for r in result if isinstance(r,dict) and media_links(r)[0]]
        budget = PhotoBudget(offline=self.folder)
        clips = []
        header = saved_entry(path)
        previous = self.prior_counts(uid,header)
        prior_checks = self.previous_checks(uid,header)
        indicated = previous["video_records"]
        if records:
            old = path.stat()
            snapshot = json.loads(gzip.decompress(path.read_bytes()))
            entry, trip = snapshot["entries"][0], snapshot["trips"][0]
            if str(entry["id"]) != uid or trip["links"] != [uid] or snapshot["profile"] != self.name:
                raise Problem("Unexpected activity in offline journal. Stopping before changing it.")
            existing = [m for m in trip["media"] if m.get("video")]
            budget.video_remaining = max(0,budget.video_remaining-sum(
                len(m["src"]) for m in existing if m["src"].startswith("data:")))
            clips = download_photos(records,entry,trip["tracks"][0],budget,set(),
                                    videos_only=True,saved_clips=existing)
            indicated = max(indicated, budget.video_records, previous["videos"]+len(clips))
        budget.video_diagnostics.update({k:v for k,v in prior_checks.items() if k.endswith(" saved")})
        missing_checks = indicated - sum(budget.video_diagnostics.values())
        if missing_checks > 0:
            label = "video absent on recheck" if available else "media list unavailable"
            budget.video_diagnostics[label] += missing_checks
        if clips:
            for clip in clips:
                clip["activity"] = uid
            trip["media"].extend(clips)
            entry.update(loaded=entry["loaded"]+len(clips),videos=previous["videos"]+len(clips),
                         video_records=indicated, video_reader=VIDEO_READER, video_diagnostics=dict(budget.video_diagnostics))
            if prior_checks.get("activity size limit") and not media_totals(entry)["gaps"] and entry["videos"] == indicated:
                snapshot["capped"] = False
            write(path,gzip.compress(encode(snapshot),compresslevel=1))
            os.utime(path, ns=(old.st_atime_ns,old.st_mtime_ns))
            self.state["retry_checks"].pop(uid,None)
            for key,value in media_totals(entry).items():
                self.state[key] += value-previous[key]
        else:
            self.state["video_records"] += indicated-previous["video_records"]
            self.state["retry_checks"][uid] = dict(budget.video_diagnostics)
        self.state["video_checked"][uid] = indicated
        self.checks -= Counter(prior_checks)
        self.record_checks(budget.video_diagnostics)
        self.repairs.pop()
        if clips:
            self.repair_misses = 0
        elif not available or (uid not in self.targeted and (indicated or not result)):
            self.repair_misses += 1
        self.save()
        if self.repairs and self.repair_misses >= 2:
            print(f"{self.name.title()} · two checks added no clips. Deferring {len(self.repairs)} "
                  "older checks until a new clip downloads.", flush=True)
        if not self.repairs or self.repair_misses >= 2:
            self.report()

    def save(self):
        self.state["video_diagnostics"] = dict(self.checks)
        self.state["video_deferred"] = len(self.repairs) if self.repair_misses >= 2 else 0
        self.state["history_gaps"] = sum(len(batch["slots"]) for batch in self.state.get("history_pending", []))
        # The progress monitor only needs aggregate counts, never app IDs or keys.
        if self.meter.read_usage:
            self.state["app_reads"] = self.meter.read_usage
        else:
            self.state.pop("app_reads", None)
        write(self.session, encode(self.state))

    def optional(self, endpoint, **kwargs):
        # Reuse a completed detail or stream if the next read hits a limit.
        if endpoint not in self.memo:
            value = self.api.optional(endpoint, **kwargs)
            if endpoint.endswith("/photos"):
                return value
            if isinstance(value, dict) and not endpoint.endswith("/streams"):
                value = {k:value[k] for k in ("name","description","map","photos","total_photo_count") if k in value}
            self.memo[endpoint] = value
            write(self.pending, gzip.compress(encode(self.memo), compresslevel=1))
        return self.memo[endpoint]

    def next_page(self):
        s = self.state
        if s.get("history_scanned"):
            return self.finish_history()
        # page counts committed batches. list_page restarts at 1 for an older date range.
        page = s.get("list_page", s["page"]) + 1
        before = s.get("before", int(s["at"]) + 1)
        retry = False
        missing = []
        try:
            rows = self.api.get("/athlete/activities", before=before, page=page, per_page=200)
        except Status as err:
            # Older checkpoints have only the GPS rows of the last processed page.
            boundary = s.get("boundary") or history_boundary(self.rows)
            if err.code != 404 or page == 1 or not boundary or boundary >= before:
                raise ProfileError(f"Activity list page {page} failed. {err}") from None
            print(f"{self.name.title()} · activity list page {page} returned {err}. "
                  "Retrying by date from the previous batch.", flush=True)
            retry = True
            before, page = boundary, 1
            try:
                rows = self.api.get("/athlete/activities", before=before, page=page, per_page=200)
            except Status as repeat:
                if repeat.code != 404:
                    raise ProfileError(f"Activity list retry by date failed. {repeat}") from None
                print(f"{self.name.title()} · date retry returned {repeat}. "
                      "Splitting the failed page into smaller batches.", flush=True)
                rows, missing = split_history_page(self.api, before, page, s["at"]+JOURNAL_WINDOW)
                print(f"{self.name.title()} · {len(rows)} list entries readable · "
                      f"{len(missing)} unresolved positions. Continuing with accessible activities.", flush=True)
        if not isinstance(rows, list):
            raise ProfileError("Unexpected activity list.")
        if not rows:
            s["history_scanned"] = True
            return self.finish_history()
        ids = [int(a["id"]) for a in rows]
        if retry:
            starts = [timestamp(a.get("start_date")) for a in rows]
            if any(t is None or t >= before * 1000 for t in starts):
                raise ProfileError("Activity list retry returned an invalid date range.")
        elif ids == s.get("last_ids"):
            raise ProfileError("Strava repeated a results page. Paused to avoid duplicate requests.")
        pending = list(s.get("history_pending", []))
        if missing:
            pending.append(dict(before=before, slots=missing, known=ids))
        self.queue_page(rows, before, page, pending)

    def finish_history(self):
        """An empty list ends pagination. Unreadable positions remain retryable."""
        s = self.state
        pending = s.get("history_pending", [])
        if not pending:
            s["done"] = True
            self.save()
            self.page.unlink(missing_ok=True)
            print(f"{self.name.title()} · reached the end of the authorized activity list.", flush=True)
            return
        if not self.rechecked_history:
            recovered, unresolved = [], []
            for batch in pending:
                remaining = []
                known = set(batch["known"])
                for slot in batch["slots"]:
                    check_journal_window(s)
                    try:
                        part = self.api.get("/athlete/activities", before=batch["before"], page=slot, per_page=1)
                    except Status as err:
                        if err.code != 404:
                            raise ProfileError(f"Activity list recheck failed. {err}") from None
                        part = []
                    if not isinstance(part, list) or len(part) > 1:
                        raise ProfileError("Invalid activity list recheck.")
                    # A moved or empty position is ambiguous. It is not a recovery.
                    boundary = history_boundary(part)
                    if (not boundary or boundary > batch["before"] or int(part[0]["id"]) in known
                            or int(part[0]["id"]) in self.seen):
                        remaining.append(slot)
                        continue
                    known.add(int(part[0]["id"]))
                    recovered.extend(part)
                if remaining:
                    unresolved.append(dict(batch, slots=remaining, known=sorted(known)))
            self.rechecked_history = True
            if recovered:
                print(f"{self.name.title()} · recovered {len(recovered)} activity list entries.", flush=True)
                return self.queue_page(recovered, s["before"], s["list_page"], unresolved)
        raise ProfileError(f"Reached the end of the list with {s['history_gaps']} unresolved positions. "
                           "Run again later to recheck them.")

    def queue_page(self, rows, before, page, pending):
        s = self.state
        previous = set(s.get("last_ids", ()))
        fields = ("id","name","start_date","start_date_local","sport_type","type","total_photo_count","map")
        items, skipped = [], s["skipped"]
        for a in rows:
            if not visible(self.api, a) or int(a["id"]) in self.seen or int(a["id"]) in previous:
                continue
            if not has_gps(a):
                skipped += 1
                continue
            items.append({k:a[k] for k in fields if k in a})
        progress = dict(page=s["page"]+1, list_page=page, before=before, boundary=history_boundary(rows),
                        last_ids=[int(a["id"]) for a in rows], skipped=skipped,
                        history_pending=pending, history_scanned=s.get("history_scanned",False))
        write(self.page, gzip.compress(encode(dict(progress, items=items)), compresslevel=1))
        self.rows = items
        s.update(progress, index=0)
        self.save()

    def step(self):
        s = self.state
        if PROFILE != self.name:
            raise Problem("Wrong journal profile selected.")
        check_journal_window(s)
        if self.repairs and self.repair_misses < 2:
            return self.recover_videos()
        if s["index"] == len(self.rows):
            self.next_page()
            return
        row = self.rows[s["index"]]
        uid = int(row["id"])
        if uid not in self.seen:
            snapshot = fetch_rows(self, [row], quiet=True, offline=self.folder)
            if snapshot["stopped"]:
                raise ReadLimit(snapshot["stopped"])
            if snapshot["entries"]:
                entry = snapshot["entries"][0]
                snapshot["at"] = s["at"]
                snapshot["reads"] = None
                write(self.folder / f"{uid}.route", gzip.compress(encode(snapshot), compresslevel=1))
                s["count"] += 1
                self.record_date(entry)
                for key,value in media_totals(entry).items():
                    s[key] += value
                self.record_checks(entry.get("video_diagnostics"))
                if entry.get("videos"):
                    self.repair_misses = 0
            else:
                s["skipped"] += 1
            self.seen.add(uid)
        s["index"] += 1
        self.save()
        self.pending.unlink(missing_ok=True)
        self.memo.clear()
        if s["count"] and s["count"] % 10 == 0:
            self.report()

    def report(self):
        s = self.state
        print(f'{self.name.title()} · {s["count"]} routes · {s["photos"]} photos · '
              f'{s["videos"]} videos saved of {s["video_records"]} indicated · '
              f'{s["skipped"]} skipped · {s["gaps"]} listed media unavailable', flush=True)
        if s.get("history_gaps"):
            print(f'{self.name.title()} · {s["history_gaps"]} activity list positions unresolved', flush=True)
        if self.checks:
            print(f"{self.name.title()} · {video_summary(self.checks)}", flush=True)


def download_profiles(profiles, wait, *, separate_app=None, share_app_from=None):
    print("Private journal download · no automatic deletion of offline files.")
    print("Keep Terminal open. Press Control-C to pause. Run the same command to resume.")
    with contextlib.ExitStack() as locks:
        meters = {}
        jobs = []
        if separate_app and (set(profiles) != {"mom","dad"} or separate_app not in profiles):
            raise Problem("Choose Mom or Dad with --both to separate an existing connection.")
        if share_app_from and (separate_app or set(profiles) != {"mom","dad"} or share_app_from not in profiles):
            raise Problem("Choose one existing app with --both --share-app-from mom or dad.")
        # Hold both locks before prompting or changing either connection.
        for name in profiles:
            select_profile(name)
            for directory in (ROOT, CACHE):
                directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                directory.chmod(0o700)
            lock = locks.enter_context((ROOT / "sync.lock").open("a"))
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Problem(f"{name.title()} already has a sync running.") from None
        if separate_app:
            ensure_separate_app(separate_app)
        elif share_app_from:
            ensure_shared_app(share_app_from)
        new_app = None
        for name in profiles:
            select_profile(name)
            expire()
            if not ACCOUNT.exists():
                # Only reuse app credentials entered during a joint first setup.
                # Never silently inherit the other parent's saved personal app.
                setup(None, app=new_app, private_window=True)
                if len(profiles) > 1 and name == profiles[0]:
                    cfg = credentials()
                    new_app = (cfg["client_id"], cfg["client_secret"])
            api = APIClient()
            # One meter per registered application, one OAuth client per athlete.
            api.meter = meters.setdefault(int(api.cfg["client_id"]), ReadMeter())
            jobs.append(JournalDownload(api))
        for job in jobs:
            if len(jobs) > 1:
                job.state["joint_app_count"] = len(meters)
            else:
                job.state.pop("joint_app_count", None)
            job.save()
        if len(jobs) > 1:
            print("Mom and Dad · separate Strava apps" if len(meters) > 1 else "Mom and Dad · shared Strava app",
                  flush=True)
        deadline = min(job.state["at"] for job in jobs) + JOURNAL_WINDOW
        print(f"Manual cache cleanup due by {dt.datetime.fromtimestamp(deadline):%b %d, %Y at %H:%M} local time.")
        active = [job for job in jobs if job.has_work()]
        paused = False
        failed = []
        try:
            while active:
                # Ready profiles alternate. A sleeping app cannot stall a different app.
                now = time.time()
                job = min(active, key=lambda item: max(now, item.meter.resume_at))
                active.remove(job)
                meter = job.meter
                if max(now, meter.resume_at) >= job.state["at"] + JOURNAL_WINDOW:
                    print(f"{job.name.title()} · cache window reached before the next read. Offline files intact.")
                    paused = True
                    continue
                if meter.resume_at:
                    if meter.resume_at > now:
                        if not wait:
                            paused = True
                            break
                        time.sleep(meter.resume_at - now)
                    meter.resume()
                select_profile(job.name)
                try:
                    job.step()
                except ReadLimit:
                    active.insert(0, job)
                    meter.pause()
                    affected = [item for item in active if item.meter is meter]
                    for item in affected:
                        item.save()
                        item.report_dates()
                    who = " and ".join(item.name.title() for item in affected)
                    usage = " · daily reads {used}/{limit}".format(**meter.read_usage) if meter.read_usage else ""
                    print(f"{who} · Rate limit · {meter.calls} app reads this run{usage} · next window "
                          f"{dt.datetime.fromtimestamp(meter.resume_at):%b %d at %H:%M} local time.", flush=True)
                    continue
                except (ProfileError, Status) as err:
                    job.save()
                    failed.append(job.name.title())
                    print(f"{job.name.title()} · {err} · paused at saved checkpoint.", flush=True)
                    continue
                if job.has_work():
                    active.append(job)
            if failed:
                raise Problem(f"Download incomplete for {', '.join(failed)}. Resume with the same command.")
            if not paused:
                print("Reached the end of the authorized history.")
            if any(job.repairs for job in jobs):
                print("Some earlier video checks remain deferred.")
        finally:
            for job in jobs:
                job.report()
                job.report_dates()
            print(f"Strava API reads this run · {sum(m.calls for m in meters.values())}")


def offline_entry(number):
    state = download_state()
    if state:
        check_journal_window(state)
        if not ACCOUNT.exists() or credentials().get("athlete_id") != state["athlete"]:
            raise Problem("Reconnect the original athlete before opening this journal.")
    files = sorted((CACHE / "offline").glob("*.route"), key=lambda p:p.stat().st_mtime)
    if not state or not 1 <= number <= len(files):
        raise Problem(f"Choose a downloaded entry from 1 to {len(files)}." if files else "No current offline journal.")
    snapshot = json.loads(gzip.decompress(files[number-1].read_bytes()))
    # The temporary viewer uses the journal window, without resetting its start.
    snapshot["journal_deadline"] = state["at"] + JOURNAL_WINDOW
    return snapshot


def read_cache():
    expire()
    if SNAP.exists():
        try:
            data = json.loads(gzip.decompress(SNAP.read_bytes()))
            if 0 <= time.time() - data["at"] < TTL:
                return data
        except (OSError, ValueError, KeyError, EOFError):
            pass
        SNAP.unlink(missing_ok=True)
    return None


def get_range(args, default_days):
    if getattr(args, "since", None):
        after = dt.datetime.combine(args.since, dt.time(), tzinfo=UTC)
        until = (dt.datetime.combine(args.until + dt.timedelta(days=1), dt.time(), tzinfo=UTC)
                 if args.until else dt.datetime.now(UTC))
        if not after < until <= after + dt.timedelta(days=90):
            raise Problem("Choose a date window of 1–90 days.")
        return int(after.timestamp()), int(until.timestamp())
    end = int(time.time()) + 1
    return end - 86400 * (getattr(args, "days", None) or default_days), end


def pull(args, reuse=False):
    photos_only = getattr(args, "photos_only", False)
    streams = getattr(args, "streams", False)
    special = bool(photos_only or streams or getattr(args, "since", None) or getattr(args, "title", None) or
                   (args.command != "setup" and getattr(args, "days", None)))
    if reuse and not special:
        cached = read_cache()
        if cached and all(row.get("group") for row in cached["entries"]):
            return cached
    api = APIClient()
    start, end = get_range(args, api.cfg["days"])
    snapshot = fetch(api, start, end, getattr(args, "title", None), photos_only, streams=streams)
    if AGENT.exists() and not special and not snapshot.get("stopped"):
        write(SNAP, gzip.compress(encode(snapshot), compresslevel=1))
        write(STAMP, str(int(time.time())).encode())
        (ROOT / "weekly-limits").unlink(missing_ok=True)
    return snapshot


def tick(args):
    expire()
    if not AGENT.exists() or not ACCOUNT.exists():
        return
    previous = int(STAMP.read_text()) if STAMP.exists() else 0
    due = int(last_sunday(dt.datetime.now()).timestamp())
    if previous >= due:
        return
    # A partial preview is never cached. Avoid fetching the same first batch
    # every six hours for a week when the whole window cannot fit.
    marker = ROOT / "weekly-limits"
    failures = marker.read_text().splitlines().count(str(due)) if marker.exists() else 0
    if failures >= 2:
        return
    try:
        limited = pull(args).get("stopped")
    except ReadLimit:
        limited = True
    if limited:
        write(marker, (f"{due}\n" * (failures + 1)).encode())
        print("Weekly read limit reached.", "Try a shorter window or refresh manually." if failures
              else "Will retry once at the next check.")
        return
    print("Weekly refresh completed", dt.datetime.now().isoformat(timespec="minutes"))


def combine(folder, output):
    """Build a separate journal from trips made in the offline editor."""
    trips = []
    ids = set()
    marker = '<script id="tripFeed" type="application/json">'
    for path in sorted(folder.glob("*.html")):
        if path.resolve() in (output.resolve(), TEMPLATE.resolve(), HOMEPAGE.resolve()):
            continue
        page = path.read_text(encoding="utf8")
        raw = page.partition(marker)[2].partition("</script>")[0]
        if not raw:
            raise Problem(f"{path.name} is not a saved trip from Fratamico Adventures.")
        entries = json.loads(raw)
        if not isinstance(entries, list) or len(entries) != 1:
            raise Problem(f"Expected one saved, manually created trip per file in {folder}.")
        trip = entries[0]
        uid = str(trip.get("id", ""))
        if not re.fullmatch("local-[0-9]+", uid) or trip.get("links"):
            raise Problem("Only HTML created by Add trip → Save trip as HTML can be combined.")
        if uid in ids:
            raise Problem("Two files have the same trip ID. Keep just the edition you want.")
        ids.add(uid)
        if not trip.get("tracks") or not all(useful(line) and all(valid(p) for p in line) for line in trip["tracks"]):
            raise Problem(f"Check the route coordinates in {path.name}.")
        if trip.get("kind") == "Biking":
            trip["kind"] = "Cycling"
        if trip.get("kind") not in ("Hiking", "Skiing", "Cycling"):
            raise Problem(f"Unknown activity type in {path.name}.")
        # The journal has already assigned media offsets. Drop exact track times.
        for line in trip["tracks"]:
            for point in line:
                point[3:] = [None]
        for m in trip.get("media", []):
            if not re.match(r"data:(image|video)/[a-z0-9+-]+;base64,", m.get("src", ""), re.I):
                raise Problem(f"Only embedded photos or videos are accepted in {path.name}.")
        trips.append(trip)
    if not trips:
        raise Problem("Put saved trip HTML files made from your originals in the input folder.")
    if output.resolve() in (TEMPLATE.resolve(), HOMEPAGE.resolve()) or output.resolve().parent == folder.resolve():
        raise Problem("Choose an output file outside the input folder and keep the template separate.")
    if output.suffix.lower() != ".html":
        raise Problem("Choose an .html output file.")
    trips.sort(key=lambda t: t.get("date", ""), reverse=True)
    write(output, feed_html(trips).encode())
    print(f"Built {output} with {len(trips)} trips. Nothing has been uploaded.")
    print("Review the routes, captions, and original embedded media including EXIF before sharing.")


def days(n):
    n = int(n)
    if not 1 <= n <= 90:
        raise argparse.ArgumentTypeError("Choose between 1 and 90 days.")
    return n


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, default="default", help="Choose whose private journal to use")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check-photos", help="Test one activity in memory without saving credentials")
    plan = commands.add_parser("estimate", help="Estimate reads for all visible history using only activity lists")
    plan.add_argument("--connect", action="store_true", help="Authorize and save the selected profile if it is new")
    download = commands.add_parser("download", help="Fill or resume the temporary private journal without opening it")
    download.add_argument("--both", action="store_true", help="Resume Mom and Dad with each profile's saved connection")
    switching = download.add_mutually_exclusive_group()
    switching.add_argument("--separate-app", choices=("mom","dad"),
                           help="With --both, connect this athlete's personal app if still using the shared app")
    switching.add_argument("--share-app-from", choices=("mom","dad"),
                           help="With --both, authorize the other athlete using this profile's app")
    download.add_argument("--wait", action="store_true", help="Wait for quota resets while Terminal stays open")
    offline = commands.add_parser("offline", help="Open one downloaded entry without an API request")
    offline.add_argument("number", type=int, help="Entry number starting at 1")
    register = commands.add_parser("setup", help="Connect via Strava and open the private journal")
    register.add_argument("--include-private", action="store_true", help="Also request Only You activities and privacy zones")
    register.add_argument("--days", type=days, default=DEFAULT_DAYS, help="Rolling sync window (default 21 days)")
    register.add_argument("--weekly", action="store_true", help="Enable weekly refresh on this Mac after setup")
    for name, desc in [("view", "Open the private journal, fetching if needed"), ("sync", "Refresh now and open the journal")]:
        cmd = commands.add_parser(name, help=desc)
        dates = cmd.add_mutually_exclusive_group()
        dates.add_argument("--days", type=days)
        dates.add_argument("--from", dest="since", type=dt.date.fromisoformat, metavar="YYYY-MM-DD")
        cmd.add_argument("--to", dest="until", type=dt.date.fromisoformat, metavar="YYYY-MM-DD", help="Inclusive end date, UTC")
        cmd.add_argument("--title", help="Group the selected range into one trip per sport")
        cmd.add_argument("--photos-only", action="store_true", help="Skip activities known to have zero photos")
        cmd.add_argument("--streams", action="store_true", help="Request point times and elevations for each GPS route (extra read)")
        if name == "sync":
            cmd.add_argument("--no-open", action="store_true", help="Print counts without opening the journal")
    commands.add_parser("weekly", help="Install or remove the Sunday 9 AM macOS job").add_argument("mode", choices=("on", "off"))
    commands.add_parser("status", help="Show schedule and connection status without any secrets")
    commands.add_parser("disconnect", help="Revoke and remove the connection and weekly preview only").add_argument(
        "--local-only", action="store_true", help="Use after revoking through Strava settings")
    build = commands.add_parser("build", help="Combine manually saved trips from your original files")
    build.add_argument("folder", type=Path, help="Directory of HTML exports from Add trip")
    build.add_argument("--replace", action="store_true", help="Overwrite the selected journal file")
    build.add_argument("--out", type=Path, default=Path("Family-Journal.html"))
    commands.add_parser("tick", help="Internal maintenance for the weekly job")
    args = parser.parse_args()
    if getattr(args, "separate_app", None) and not args.both:
        parser.error("--separate-app requires --both")
    if getattr(args, "share_app_from", None) and not args.both:
        parser.error("--share-app-from requires --both")
    if getattr(args, "until", None) and not args.since:
        parser.error("--to requires --from")
    return args


def main():
    os.umask(0o077)
    args = arguments()
    select_profile(args.profile)
    if args.command == "download":
        return download_profiles(("mom","dad") if args.both else (args.profile,), args.wait,
                                 separate_app=args.separate_app, share_app_from=args.share_app_from)
    if args.command == "check-photos":
        return check_photos()
    if args.command == "build":
        if args.out.exists() and not args.replace:
            raise Problem("Output file exists. Choose another --out file or explicitly use --replace.")
        combine(args.folder, args.out)
        return
    for directory in (ROOT, CACHE):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        directory.chmod(0o700)
    with (ROOT / "sync.lock").open("a") as mutex:
        try:
            fcntl.flock(mutex, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if args.command == "tick":
                return
            raise Problem("Another sync is running. Try again in a moment.") from None
        expire()
        if args.command == "tick":
            tick(args)
            return
        if args.command == "estimate":
            if args.connect and not ACCOUNT.exists():
                setup(include_private=None)
            estimate(APIClient())
            return
        if args.command == "offline":
            return serve(offline_entry(args.number))
        if args.command == "status":
            print("Local authorization saved:", ACCOUNT.exists())
            print("Weekly job installed:", AGENT.exists())
            print("Last successful scheduled-window refresh:",
                  dt.datetime.fromtimestamp(int(STAMP.read_text())) if STAMP.exists() else "none")
            print("Recent private preview cached:", SNAP.exists())
            offline = download_state()
            if offline:
                print(f'Offline journal · {offline["count"]} routes · {offline["photos"]} photos · {offline.get("videos",0)} videos')
            return
        if args.command == "disconnect":
            if AGENT.exists():
                weekly(False)
            disconnect(args.local_only)
            return
        if args.command == "weekly":
            weekly(args.mode == "on")
            if args.mode == "on":
                tick(args)
            return
        if not TEMPLATE.exists() and not getattr(args, "no_open", False):
            raise Problem("Run node build.cjs in the website folder to restore examples/demo.html.")
        if args.command == "setup":
            setup(args.include_private, args.days)
            if args.weekly:
                weekly(True)
        snapshot = pull(args, reuse=args.command == "view")
        summary(snapshot)
    if not getattr(args, "no_open", False):
        serve(snapshot)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
    except Problem as err:
        print("Fratamico Adventures:", err, file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as err:
        # Never include a request URL, token, response body or user data in scheduled logs.
        print("Fratamico Adventures:", type(err).__name__, "while reading local files, starting the preview, "
              "or interpreting a response. Check permissions and the included template.", file=sys.stderr)
        sys.exit(1)

