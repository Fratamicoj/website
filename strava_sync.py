#!/usr/bin/env python3
"""Fratamico Adventures • single-athlete local reader. Python 3.9+ on macOS."""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import fcntl
import getpass
import gzip
import html
import http.server
import json
import math
import os
from pathlib import Path
import plistlib
import re
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse as url
import urllib.request as client_http
import webbrowser

SOURCE = Path(__file__).resolve()
TEMPLATE = SOURCE.with_name("index.html")
ROOT = Path.home() / "Library/Application Support/TheLongWaySync"
CACHE = Path.home() / "Library/Caches/TheLongWaySync"
ACCOUNT = ROOT / "connection.json"
SNAP = CACHE / "private.json.gz"
STAMP = ROOT / "last-week"
LABEL = "local.thelongway.weekly"
AGENT = Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")
API = "https://www.strava.com/api/v3"
OAUTH = "https://www.strava.com/oauth/"
TTL = 24 * 3600
MIB = 1024 * 1024
UTC = dt.timezone.utc
CONNECT = "https://www.strava.com/settings/api"
ACCESS = "https://www.strava.com/settings/apps"
INFO = """Private reader for one athlete. By approving, you allow this script to read
your activity list, activity details, GPS, times, elevations and available
photos through Strava. The journal runs on your Mac. No uploads or posting.
A local account file stores the app credentials and rotating tokens with
owner-only permissions. Weekly mode caches the latest results for 24 hours.
Strava may collect usage information under its API Policy.
Run 'disconnect' to revoke and delete local data, or revoke at
https://www.strava.com/settings/apps and run 'disconnect --local-only'.
This is a self-managed app. The app owner handles support and deletion."""


class Problem(Exception):
    pass


class Status(Problem):
    def __init__(self, code):
        self.code = code
        super().__init__(f"HTTP {code}")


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


def request(address, *, form=None, auth=None, image=False, revoke=False):
    headers = {"User-Agent": "TheLongWay-Local/1.0", "Accept": "image/*" if image else "application/json"}
    if auth:
        headers["Authorization"] = auth
    req = client_http.Request(address, headers=headers, data=url.urlencode(form).encode() if form else None)
    for attempt in range(3):
        try:
            with client_http.build_opener(NoRedirect).open(req, timeout=25) as res:
                limit = (10 if image else 32) * MIB
                raw = res.read(limit + 1)
                if len(raw) > limit:
                    raise Problem("Response exceeded the local size limit.")
                if revoke:
                    return None
                if image:
                    mime = res.headers.get_content_type()
                    if mime not in ("image/jpeg", "image/png", "image/webp", "image/avif", "image/gif") or not raw:
                        raise Problem("Photo unavailable in a supported format.")
                    return "data:" + mime + ";base64," + base64.b64encode(raw).decode()
                return json.loads(raw)
        except urllib.error.HTTPError as err:
            code = err.code
            err.close()
            if form or attempt == 2 or code not in (500, 502, 503, 504):
                raise Status(code) from None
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
            SNAP.unlink(missing_ok=True)
            raise Problem("Strava declined authorization. Check the client ID and secret, then run setup again.") from None
        raise
    if not isinstance(result, dict) or not all(result.get(k) for k in ("access_token", "refresh_token", "expires_at")):
        raise Problem("Strava did not return a usable token. Run setup again.")
    for key in ("access_token", "refresh_token", "expires_at"):
        config[key] = result[key]
    if result.get("athlete"):
        config["athlete_id"] = int(result["athlete"]["id"])
    write(ACCOUNT, encode(config))


class LocalHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not put a callback code, private path or a media URL in logs.

    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def okay(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def send(self, status, body):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store, private")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; img-src data: blob:; media-src data: blob:; "
                         "style-src 'unsafe-inline'; font-src data:; script-src 'unsafe-inline'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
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


def authorize(client, scope):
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
            client_id=client, response_type="code", approval_prompt="force", scope=scope,
            redirect_uri=f"http://127.0.0.1:{server.server_port}/callback", state=state))
        print("Approve read access in Strava. If no window opens, use this URL on this Mac:\n" + link)
        webbrowser.open(link)
        until = time.monotonic() + 300
        while not answer and time.monotonic() < until:
            server.handle_request()
    if not answer:
        raise Problem("Sign-in timed out. Run setup again.")
    if isinstance(answer[0], Problem):
        raise answer[0]
    return answer[0]


def setup(args):
    if not sys.stdin.isatty():
        raise Problem("Run setup in a private Terminal window.")
    print(INFO)
    print("\nCreate or open your own application at", CONNECT, "\nUse localhost as the Authorization Callback Domain.")
    scope = "activity:read_all" if args.include_private else "activity:read"
    if args.include_private:
        print("You requested Only You activities and privacy-zone locations as well.")
    else:
        print("Reads Everyone and Followers activities. No write permission.")
    client = input("Client ID (digits): ").strip()
    if not re.fullmatch(r"[0-9]+", client):
        raise Problem("The Client ID must be a number.")
    secret = getpass.getpass("Client secret (hidden, paste it here only): ").strip()
    if not secret:
        raise Problem("Missing client secret.")
    config = dict(client_id=client, client_secret=secret, scope=scope, days=args.days)
    code = authorize(client, scope)
    token(config, grant_type="authorization_code", code=code)
    SNAP.unlink(missing_ok=True)
    STAMP.unlink(missing_ok=True)
    print("Connected. Future runs refresh authorization automatically.")


def disconnect(local_only):
    if ACCOUNT.exists() and not local_only:
        cfg = credentials()
        basic = base64.b64encode((cfg["client_id"] + ":" + cfg["client_secret"]).encode()).decode()
        try:
            request(OAUTH + "revoke", form={"token": cfg["refresh_token"], "token_type_hint": "refresh_token"},
                    auth="Basic " + basic, revoke=True)
        except Problem:
            raise Problem("Revocation failed. Revoke at " + ACCESS + " then run disconnect --local-only.") from None
    for path in (SNAP, ACCOUNT, STAMP, ROOT / "job.log"):
        path.unlink(missing_ok=True)
    print("Local credentials, cached activities and photos deleted. Close any open private journal tabs.")


class APIClient:
    def __init__(self):
        self.cfg = credentials()
        self.calls = 0

    def get(self, endpoint, **params):
        if self.calls >= 90:
            raise Problem("Stopped before the read limit. Retry with a shorter date window in 15 minutes.")
        for attempt in range(2):
            if attempt or time.time() + 300 >= self.cfg["expires_at"]:
                token(self.cfg, grant_type="refresh_token", refresh_token=self.cfg["refresh_token"])
            try:
                self.calls += 1
                return request(API + endpoint + ("?" + url.urlencode(params) if params else ""),
                               auth="Bearer " + self.cfg["access_token"])
            except Status as err:
                if err.code == 429:
                    raise Problem("Strava rate limit reached. Retry later or choose a shorter date window.") from None
                if err.code != 401:
                    raise
                SNAP.unlink(missing_ok=True)
                if attempt:
                    raise Problem("Access is no longer valid. Run setup to reconnect.") from None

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
    """Fallback when the detailed GPS stream is missing."""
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


def gps(api, a):
    if a.get("manual") or a.get("trainer"):
        return []
    streams = api.optional(f"/activities/{a['id']}/streams", keys="latlng,time,altitude", key_by_type="true") or {}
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
    if not useful(points):
        points = line_points((a.get("map") or {}).get("summary_polyline") or "")
    return points if useful(points) else []


def photo_location(location, track):
    # Legacy photo responses sometimes used longitude first. Only accept a
    # coordinate close to this activity. The journal resolves repeated passes.
    if not track or not isinstance(location, (list, tuple)) or len(location) != 2:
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


def trusted_image(link):
    if not isinstance(link, str):
        return False
    try:
        loc = url.urlsplit(link)
        return (loc.scheme == "https" and loc.username is None and loc.port in (None, 443)
                and bool(loc.hostname) and loc.hostname.endswith((".cloudfront.net", ".strava.com", ".stravausercontent.com"))
                and re.fullmatch(r"[a-z0-9\-.]+", loc.hostname) is not None)
    except ValueError:
        return False


def images(api, a, track, budget):
    total = a.get("total_photo_count")
    if total == 0 or budget[0] <= 0:
        return []
    path = f"/activities/{a['id']}"
    # This older owner-only endpoint is best effort. Activity detail is the
    # supported fallback, and may expose just one photo and no GPS metadata.
    records = api.optional(path + "/photos", photo_sources="true", size=1600)
    if not isinstance(records, list) or not any(rec.get("urls") for rec in records):
        summary = (api.optional(path) or {}).get("photos") or {}
        records = [summary["primary"]] if summary.get("primary") else []
    media = []
    seen = set()
    for rec in records:
        if str(rec.get("activity_id", a["id"])) != str(a["id"]) or rec.get("video_url") or rec.get("source") == 2:
            continue
        item = rec.get("unique_id") or rec.get("id")
        links = rec.get("urls") or {}
        if not isinstance(links, dict) or (item and item in seen):
            continue
        for key in sorted(links, key=lambda x: int(x) if str(x).isdigit() else 0, reverse=True):
            link = links[key]
            if not trusted_image(link) or link in seen:
                continue
            try:
                data = request(link, image=True)  # Separate request, no Strava authorization header.
            except Problem:
                continue
            if len(data) > budget[0]:
                budget[0] = 0
                return media
            budget[0] -= len(data)
            seen.update((item, link))
            entry = dict(src=data, title=rec.get("caption") or a.get("name") or "Activity photo")
            entry.update(photo_location(rec.get("location"), track))
            when = timestamp(rec.get("created_at"))
            if when:
                entry["time"] = when  # Never infer from upload time.
            media.append(entry)
            break
    return media


def activity_type(sport):
    if sport.endswith("Ride") or sport in ("Handcycle", "Velomobile"):
        return "Biking"
    if sport.endswith("Ski") or sport == "Snowboard":
        return "Skiing"
    if sport.endswith("Run"):
        return "Running"
    if sport in ("Hike", "Walk", "Snowshoe"):
        return "Hiking"
    return "Other"


def fetch(api, start, stop, title=None):
    seen = set()
    rows = []
    for page in range(1, 101):
        page_data = api.get("/athlete/activities", after=start - 1, before=stop, page=page, per_page=100)
        if not isinstance(page_data, list):
            raise Problem("Unexpected activities response.")
        if not page_data:
            break
        for a in page_data:
            uid = int(a["id"])
            owner = (a.get("athlete") or {}).get("id")
            if owner and api.cfg.get("athlete_id") and int(owner) != api.cfg["athlete_id"]:
                continue
            if uid in seen or (a.get("private") and api.cfg["scope"] != "activity:read_all"):
                continue
            seen.add(uid)
            rows.append(a)
        if len(page_data) < 100:
            break
    rows.sort(key=lambda a: a.get("start_date", ""), reverse=True)
    budget = [96 * MIB]
    listing, groups = [], {}
    for a in rows:
        uid = str(int(a["id"]))
        name = a.get("name") or "Activity"
        day = (a.get("start_date_local") or a["start_date"])[:10]
        sport = a.get("sport_type") or a.get("type") or "Activity"
        kind = activity_type(sport)
        track = gps(api, a)
        media = images(api, a, track, budget)
        key = "group-" + kind if title else "activity-" + uid
        listing.append(dict(id=uid, date=day, name=name, sport=sport,
                            device=a.get("device_name") or "", count=a.get("total_photo_count"),
                            loaded=len(media), group=key if track else None, extras=[] if track else media))
        if not track:
            continue
        trip = groups.setdefault(key, dict(id=key, title=title or name, date=day, region=sport, kind=kind,
                                           tracks=[], routeNames=[], media=[], links=[]))
        trip["tracks"].insert(0, track)
        trip["routeNames"].insert(0, name)
        trip["links"].insert(0, uid)
        for image in media:
            image["activity"] = uid
        trip["media"].extend(media)
    trips = list(groups.values())
    if title and len(trips) > 1:
        for trip in trips:
            trip["title"] = f"{title} · {trip['kind']}"
    return dict(at=time.time(), entries=listing, trips=trips, capped=budget[0] <= 0)


def summary(snapshot):
    rows = snapshot["entries"]
    count = sum(a["loaded"] for a in rows)
    missing = sum(max(0, (a["count"] or 0) - a["loaded"]) for a in rows)
    print(f"{len(rows)} activities, {sum(bool(a['group']) for a in rows)} GPS routes, {count} photos.")
    if missing:
        print(f"{missing} listed media items unavailable or unsupported. Open the originals in Strava.")
    if snapshot["capped"]:
        print("Hit the local photo size limit. Use a shorter date window.")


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
    page = page.replace("Hiking:'hike',Biking:'ride'", "Hiking:'hike',Running:'run',Biking:'ride'", 1)
    page = page.replace("const activities=['Hiking','Biking','Skiing'];",
                        """const activities=[...new Set(JSON.parse($('tripFeed').textContent).flatMap(t=>[t.kind,...(t.routeKinds||[])]))];
glyph.Running='<circle cx="15" cy="4" r="2"/><path d="M3 13l5-5 5 1 4 4h5M13 9l-4 6 5 2 2 5M9 15l-3 4H1"/>';
glyph.Other=glyph.route;glyph.Mixed=glyph.route;
glyph.Downhill=glyph.Snowboarding=glyph['Cross-country']=glyph.Skiing;
glyph.Snowshoe=glyph.Hiking;""", 1)
    page = page.replace("t.kind==='Skiing'?", "['Skiing','Downhill','Snowboarding'].includes(t.kind)?")
    page = page.replace("kind==='Skiing'?stats.down", "['Skiing','Downhill','Snowboarding'].includes(kind)?stats.down")
    page = page.replace("</style>", ".filters{flex-wrap:wrap;row-gap:4px}</style>", 1)
    if private:
        page = page.replace("const allowBasemaps=true;", "const allowBasemaps=false;")
        # Resolve photo GPS and timestamps within the source activity even if
        # another day's ride crossed precisely the same road.
        page = page.replace("src:safeSource(m.src),routeIndex:Number.isInteger(m.routeIndex)?m.routeIndex:undefined,lat:m.lat",
                            "src:safeSource(m.src),routeIndex:raw.links.indexOf(m.activity),lat:m.lat")
        page = page.replace("...matchMedia(m,points,stats.dist)", "...matchWithinActivity(m,points,stats.dist)")
        page = page.replace("function matchMedia(m,points,dist){", """
function matchWithinActivity(m,points,dist){
 if(!Number.isInteger(m.routeIndex)||m.routeIndex<0||m.at!=null)return matchMedia(m,points,dist);
 const begin=points.findIndex(p=>p[4]===m.routeIndex);
 if(begin<0)return {at:null,how:'Unpinned'};
 let end=begin+1;while(end<points.length&&points[end][4]===m.routeIndex)end++;
 const segment=points.slice(begin,end),result=matchMedia(m,segment,measure(segment).dist);
 if(result.at!=null)result.at=line(dist[begin],dist[end-1],result.at);
 return result
}
function matchMedia(m,points,dist){""",1)
        page = page.replace("if(!t.temporary)$('mapLabel').innerHTML=", "if(false)$('mapLabel').innerHTML=")
        page = page.replace("$('mapLabel').title='View this point in Google Maps'", "$('mapLabel').title=''")
        page = page.replace("function choose(i,j=-1){", """function choose(i,j=-1){
          $('tripNote').innerHTML=(i<0?trip.links:[trip.links[i]]).map((id,n)=>
          '<a class="origin" target="_blank" rel="noreferrer" href="https://www.strava.com/activities/'+Number(id)+'">View on Strava'+(i<0&&trip.links.length>1?' · '+(n+1):'')+'</a>').join(' &nbsp; ');""")
        page = re.sub(r"^ \$\('tripNote'\)\.textContent=.*?;$", "", page, flags=re.M)
        page = page.replace('id="routeFile"', 'id="routeFile" hidden', 1)
        page = page.replace('id="bio">About us', 'id="bio">Activities', 1)
        page = page.replace("$('bio').onclick=()=>{", "$('bio').onclick=()=>{$('logbook').showModal();return;", 1)
    # Do this last, after all transformations, so user content stays inert.
    payload = encode(trips).decode().replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return page.replace(slot, slot.replace("[]", payload), 1)


def private_page(data):
    rows = []
    for item in data["entries"]:
        uid = int(item["id"])
        name, sport, day = [html.escape(item[k]) for k in ("name", "sport", "date")]
        if item["group"]:
            name = f'<a class="openRoute" href="#trip/{url.quote(item["group"])}">{name}</a>'
        pics = "".join(f'<img loading="lazy" alt="Activity photo" src="{m["src"]}">' for m in item["extras"])
        count = str(item["loaded"]) + (f' of {item["count"]}' if item["count"] else "")
        rows.append(f"""<article><strong>{name}</strong><br>{day} · {sport} · {count} photos
          <a class="origin" rel="noreferrer" target="_blank" href="https://www.strava.com/activities/{uid}">View on Strava</a>
          {pics}</article>""")
    title = "Private activity journal"
    when = dt.datetime.fromtimestamp(data["at"]).strftime("%b %d, %Y at %H:%M")
    msg = f'Only on this Mac · Updated {when} · <a href="{ACCESS}" rel="noreferrer" target="_blank">Manage access</a>'
    content = '<h2>Activities</h2><p>' + msg + '</p>' + ("".join(rows) or "No activities in this date range.")
    style = """<style>.private{text-align:center;padding:14px;background:#152928;color:#faf9f4;
      font:500 14px/1.5 system-ui}.private a{color:inherit}.origin{font:bold .9rem system-ui;color:#c24300;
      display:inline-block;margin-left:7px}#logbook article{border-top:1px solid #ced5cc;padding:17px 0;}
      #logbook img{max-width:100%;margin:12px 0;border-radius:9px}.openRoute{color:#185e55}
      #logbook p{font-size:14px;margin-bottom:20px}#logbook{font:16px/1.7 system-ui;max-width:min(680px,92vw)}</style>"""
    deadline = int((data["at"] + TTL) * 1000)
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
    return page.replace("</body>", addition + "</body>", 1).encode()


def serve(snapshot):
    page = private_page(snapshot)
    path = "/" + secrets.token_urlsafe(24)
    deadline = min(time.time() + 900, snapshot["at"] + TTL)

    class Reader(LocalHandler):
        def do_GET(self):
            if self.okay() and self.path == path and time.time() < deadline:
                self.send(200, page)
            else:
                self.send(404, b"Not found")

    with LocalServer(("127.0.0.1", 0), Reader) as server:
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
        "ProgramArguments": [str(executable), "-I", str(copy), "tick"],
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
    if not enable:
        for path in (SNAP, STAMP, copy):
            path.unlink(missing_ok=True)
        print("Weekly sync disabled. Cached activity data cleared.")
        return
    write(copy, SOURCE.read_bytes())
    write(AGENT, schedule_plist(sys.executable, copy))
    write(ROOT / "job.log", b"")
    result = subprocess.run(cmd + ["bootstrap", domain, str(AGENT)], capture_output=True)
    if result.returncode:
        AGENT.unlink(missing_ok=True)
        raise Problem("Could not install the LaunchAgent. Check Login Items and run weekly on again.")
    print("Weekly refresh enabled for Sundays at 9 AM local time. The Mac must be logged in.")


def expire():
    if SNAP.exists() and (not AGENT.exists() or time.time() - SNAP.stat().st_mtime >= TTL):
        SNAP.unlink(missing_ok=True)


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
    special = bool(getattr(args, "since", None) or getattr(args, "title", None) or
                   (args.command != "setup" and getattr(args, "days", None)))
    if reuse and not special:
        cached = read_cache()
        if cached:
            return cached
    api = APIClient()
    start, end = get_range(args, api.cfg["days"])
    SNAP.unlink(missing_ok=True)
    snapshot = fetch(api, start, end, getattr(args, "title", None))
    if AGENT.exists() and not special:
        write(SNAP, gzip.compress(encode(snapshot), compresslevel=1))
        write(STAMP, str(int(time.time())).encode())
    return snapshot


def tick(args):
    expire()
    if not AGENT.exists() or not ACCOUNT.exists():
        return
    previous = int(STAMP.read_text()) if STAMP.exists() else 0
    if previous < last_sunday(dt.datetime.now()).timestamp():
        pull(args)
        print("Weekly refresh completed", dt.datetime.now().isoformat(timespec="minutes"))


def combine(folder, output):
    """Build a separate journal from trips made in the offline editor."""
    trips = []
    ids = set()
    marker = '<script id="tripFeed" type="application/json">'
    for path in sorted(folder.glob("*.html")):
        if path.resolve() in (output.resolve(), TEMPLATE.resolve()):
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
        if trip.get("kind") not in ("Hiking", "Skiing", "Biking"):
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
    if output.resolve() == TEMPLATE.resolve() or output.resolve().parent == folder.resolve():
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
    commands = parser.add_subparsers(dest="command", required=True)
    register = commands.add_parser("setup", help="Connect via Strava and open the private journal")
    register.add_argument("--include-private", action="store_true", help="Also request Only You activities and privacy zones")
    register.add_argument("--days", type=days, default=21, help="Rolling sync window (default 21 days)")
    register.add_argument("--weekly", action="store_true", help="Enable weekly refresh on this Mac after setup")
    for name, desc in [("view", "Open the private journal, fetching if needed"), ("sync", "Refresh now and open the journal")]:
        cmd = commands.add_parser(name, help=desc)
        dates = cmd.add_mutually_exclusive_group()
        dates.add_argument("--days", type=days)
        dates.add_argument("--from", dest="since", type=dt.date.fromisoformat, metavar="YYYY-MM-DD")
        cmd.add_argument("--to", dest="until", type=dt.date.fromisoformat, metavar="YYYY-MM-DD", help="Inclusive end date, UTC")
        cmd.add_argument("--title", help="Group the selected range into one trip per sport")
        if name == "sync":
            cmd.add_argument("--no-open", action="store_true", help="Print counts without opening the journal")
    commands.add_parser("weekly", help="Install or remove the Sunday 9 AM macOS job").add_argument("mode", choices=("on", "off"))
    commands.add_parser("status", help="Show schedule and connection status without any secrets")
    commands.add_parser("disconnect", help="Revoke and remove the local connection and cache").add_argument(
        "--local-only", action="store_true", help="Use after revoking through Strava settings")
    build = commands.add_parser("build", help="Combine manually saved trips from your original files")
    build.add_argument("folder", type=Path, help="Directory of HTML exports from Add trip")
    build.add_argument("--replace", action="store_true", help="Overwrite the selected journal file")
    build.add_argument("--out", type=Path, default=Path("Family-Journal.html"))
    commands.add_parser("tick", help="Internal maintenance for the weekly job")
    args = parser.parse_args()
    if getattr(args, "until", None) and not args.since:
        parser.error("--to requires --from")
    return args


def main():
    os.umask(0o077)
    args = arguments()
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
        if args.command == "status":
            print("Local authorization saved:", ACCOUNT.exists())
            print("Weekly job installed:", AGENT.exists())
            print("Last successful scheduled-window refresh:",
                  dt.datetime.fromtimestamp(int(STAMP.read_text())) if STAMP.exists() else "none")
            print("Recent private preview cached:", SNAP.exists())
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
            raise Problem("Place the supplied index.html next to this script.")
        if args.command == "setup":
            setup(args)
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

