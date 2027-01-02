#!/usr/bin/env python3
"""Read the two original journals locally. Build private albums without syncing or accessing credentials."""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import datetime as dt
import gzip
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import unquote
import re
import secrets
import threading
import time
import webbrowser

import sys
if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from processing.adventures import SRC, catalog, totals
import strava_sync as journal
from strava_sync import feed_html

LIBRARY = SRC.parent.parent / "TravelLibrary"
CACHE = Path.home() / "Library/Caches/TheLongWaySync"
STARTS = {"mom":"10:13:11", "dad":"10:14:06"}
# Older checkouts have the standalone importer only. They can still build
# the public site from verified photos without opening an offline journal.
JOURNAL_WINDOW = getattr(journal, "JOURNAL_WINDOW", 0)
TYPES = {"image/jpeg","image/webp","image/png","image/avif","image/gif",
         *getattr(journal, "CLIP_TYPES", {}).values()}


def sessions():
    if not JOURNAL_WINDOW:
        return {}
    result = {}
    for profile,clock in STARTS.items():
        folder = CACHE/profile/"offline"
        expected = dt.datetime.fromisoformat("2026-12-31T"+clock+"-08:00").timestamp()
        if not 0 <= time.time()-expected < JOURNAL_WINDOW+4 or folder.is_symlink():
            continue
        path = folder/"session.json"
        if not path.is_file() or path.is_symlink():
            continue
        state = json.loads(path.read_bytes())
        start = state["at"]
        if (state["profile"] == profile and abs(start-expected) <= 4
                and 0 <= time.time()-start < JOURNAL_WINDOW):
            result[profile] = start
    return result


def snapshot(r):
    if r.path.is_symlink():
        raise ValueError("Unexpected file")
    with gzip.open(r.path,"rb") as src:
        return json.load(src)["trips"][0]


def album(spec, read=snapshot):
    owner,title,items = spec
    tracks,names,kinds,notes,media = [],[],[],[],[]
    for i,outing in enumerate(items):
        main = outing[0]
        # One path may have two journal entries. Keep both titles on the route
        # and the original activity title on each photographer's own shots.
        titles = dict.fromkeys(r.name for r in outing if r.name)
        names.append(main.day.strftime("%b %d").replace(" 0"," ")+" · "+" / ".join(titles))
        notes.append("\n\n".join(dict.fromkeys(r.note for r in outing if r.note)))
        kinds.append(main.kind)
        for r in outing:
            if r.source=="watch":
                if r is main:
                    tracks.append(r.watch)
                for j,m in enumerate(r.local_media):
                    shot = {k:m[k] for k in ("lat","lon","time") if k in m}
                    shot.update(routeIndex=i,routeAt=m.get("at"),title=m["title"],
                                caption=m.get("caption",m["title"]),activityTitle=r.name,
                                video=m.get("video",False),src=f"media/{r.number}/{j}")
                    media.append(shot)
                continue
            raw = read(r)
            if r is main:
                tracks.append(r.watch or raw["tracks"][0])
            for j,m in enumerate(raw["media"]):
                shot = {k:m[k] for k in ("lat","lon","time","video") if k in m}
                shot.update(routeIndex=i, src=f"media/{r.number}/{j}",
                            caption=m.get("caption") or "",activityTitle=r.name,
                            title=m.get("caption") or m.get("title") or r.name)
                media.append(shot)
            del raw
    return dict(id=owner,title=title,kind=kinds[0] if len(set(kinds))==1 else "Mixed",
                date=items[0][0].day.isoformat(),lastDay=items[-1][0].day.isoformat(),
                routeNames=names,routeKinds=kinds,tracks=tracks,notes=notes,media=media)


def resource(r, index):
    if r.source=="watch":
        items=r.local_media
        item=items[index] if index is not None else next(m for m in items if not m.get("video"))
        p=r.path/unquote(item["src"])
        roots=(r.path/"Media",r.path/"Catalog/Previews")
        if not p.is_file() or p.resolve()!=p or not any(base in p.parents for base in roots):
            raise ValueError("Outside the local media library")
        mime={".jpg":"image/jpeg",".jpeg":"image/jpeg",".webp":"image/webp",".png":"image/png",
              ".avif":"image/avif",".mp4":"video/mp4",".m4v":"video/mp4",".mov":"video/quicktime",
              ".webm":"video/webm"}.get(p.suffix.lower())
        if not mime:
            raise ValueError("Unsupported media format")
        return mime,p
    items = snapshot(r)["media"]
    item = items[index] if index is not None else next(m for m in items if not m.get("video"))
    return unpack_resource(r,item)


def unpack_resource(r,item):
    src = item["src"]
    match = journal.CLIP_PATH.fullmatch(src) if item.get("video") and JOURNAL_WINDOW else None
    if match and item.get("video"):
        p = r.path.parent/src
        if not p.is_file() or p.parent.is_symlink() or p.is_symlink():
            raise ValueError("Missing clip")
        return journal.CLIP_TYPES[match[1]],p
    prefix,encoded = src.split(",",1)
    mime = prefix[5:].split(";")[0]
    if mime not in TYPES or prefix != f"data:{mime};base64":
        raise ValueError("Unknown media type")
    return mime, base64.b64decode(encoded,validate=True)


def homepage(feed, deadline):
    # Adapt the unpopulated template first. Never substitute into family text.
    page = feed_html([]).replace("const allowBasemaps=true;","const allowBasemaps=false;")
    page = page.replace("if(!t.temporary)$('mapLabel').innerHTML=", "if(false)$('mapLabel').innerHTML=")
    page = page.replace("$('mapLabel').title='View this point in Google Maps'", "$('mapLabel').title=''")
    page = page.replace('id="routeFile"', 'id="routeFile" hidden', 1)
    page = page.replace('<video preload="metadata"', '<video preload="none"')
    page = page.replace('</head>', '<style>'+(SRC/"adventures.css").read_text()+'</style></head>',1)
    code = (SRC/"adventures.js").read_text().replace("/* DEADLINE */0",str(int(deadline*1000)))
    marker = '<script id="tripFeed" type="application/json">[]</script>'
    if marker not in page or "/* OPTIONAL_LOCAL_JOURNAL */" not in page:
        raise ValueError("Rebuild the template with node build.cjs.")
    page = page.replace("/* OPTIONAL_LOCAL_JOURNAL */", code,1)
    raw = json.dumps(feed,separators=(",",":"),allow_nan=False).replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026")
    return page.replace(marker,marker.replace("[]",raw),1).encode()


def reader(prefix, active, page, albums, rows):
    # Limit simultaneous decoding of large recordings, including aborted browser requests.
    workers = threading.BoundedSemaphore(2)
    class Reader(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            if (self.headers.get("Host") != "127.0.0.1:"+str(self.server.server_port)
                    or not self.path.startswith(prefix)
                    or self.headers.get("Sec-Fetch-Site") == "cross-site"):
                return self.send_error(404)
            tail = self.path[len(prefix):]
            with workers:
                try:
                    if sessions() != active:
                        return self.send_error(410)
                    if not tail:
                        mime,payload = "text/html; charset=utf-8",page
                    elif tail.startswith("album/"):
                        value = album(albums[tail[6:]])
                        mime,payload = "application/json",json.dumps(value,allow_nan=False).encode()
                    elif re.fullmatch(r"cover/\d{1,7}|media/\d{1,7}/\d{1,5}",tail):
                        _,number,*index = tail.split("/")
                        mime,payload = resource(rows[int(number)],int(index[0]) if index else None)
                    else:
                        return self.send_error(404)
                    if sessions() != active:
                        return self.send_error(410)
                    self.deliver(mime,payload)
                except (BrokenPipeError,ConnectionResetError):
                    return
                except (OSError,ValueError,KeyError,IndexError,EOFError,StopIteration,TypeError):
                    self.send_error(404)

        def deliver(self,mime,payload):
            size = payload.stat().st_size if isinstance(payload,Path) else len(payload)
            requested = self.headers.get("Range")
            span = journal.clip_range(requested,size)
            if not span:
                self.send_response(416)
                self.send_header("Content-Range",f"bytes */{size}")
                self.end_headers()
                return
            lo,hi = span
            self.send_response(206 if requested else 200)
            if requested:
                self.send_header("Content-Range",f"bytes {lo}-{hi-1}/{size}")
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(hi-lo))
            self.send_header("Accept-Ranges","bytes")
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy",
                "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                "img-src 'self' data:; font-src data:; media-src 'self'; connect-src 'self'; "
                "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            if self.command == "HEAD":
                return
            if isinstance(payload,Path):
                with payload.open("rb") as stream:
                    stream.seek(lo)
                    while lo < hi:
                        chunk = stream.read(min(hi-lo,256*1024))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        lo += len(chunk)
            else:
                self.wfile.write(memoryview(payload)[lo:hi])
    return Reader


def review(originals=None,stage="photos",*,browse=False,check=False,build_local=False):
    active = sessions()
    if len(active) != 2:
        return False
    deadline = min(active.values()) + JOURNAL_WINDOW
    print("Checking both local journals…",flush=True)
    feed,albums,rows,skipped = catalog(LIBRARY,[(p,CACHE/p/"offline") for p in active],originals)
    if sessions()!=active or not feed:
        return False
    print(f'Private preview · {skipped["downloaded"]} saved GPS recordings · '
          f'{skipped["paired"]} shared outings · {skipped["watch_used"]} original tracks matched · '
          f'{skipped["watch_added"]} additional · {skipped["watch_review"]} left for review')
    if stage=="gps":
        return True
    counts = Counter(t["summary"]["section"] for t in feed)
    print(f'{counts["place"]} recurring places · {counts["feature"]+counts["trip"]} trips · '
          f'{counts["note"]+counts["review"]} short stops to review')
    if stage=="groups":
        return True
    stats = {k:sum(t["summary"][k] for t in feed) for k in ("routes","photos","videos")}
    print(f'{stats["routes"]} routes · {stats["photos"]} photos · {stats["videos"]} videos · '
          f'{skipped["excluded"]} excluded · {skipped["unreadable"]} unreadable',flush=True)
    if build_local:
        from scripts.local_site import build
        build(feed,albums,rows,deadline,lambda:sessions()==active)
        if browse:
            from scripts.highlight_preview import open_album
            open_album()
        return True
    if not browse and not check:
        print("Double-click Adventures.command to see these albums. The temporary journals stay on this Mac.")
        return True
    page = homepage(feed,deadline)
    if check:
        spec = next((s for s in albums.values() if 1 < len(s[2]) < 20 and totals(s[2])["photos"]),
                    next(iter(albums.values())))
        t = album(spec)
        assert len(t["tracks"]) == len(spec[2])
        assert len(t["media"]) == totals(spec[2])["photos"]+totals(spec[2])["videos"]
        assert all(0 <= m["routeIndex"] < len(t["tracks"]) for m in t["media"])
        print("Local album and media assignments verified.")
        return True
    prefix = "/"+secrets.token_urlsafe(28)+"/"
    with ThreadingHTTPServer(("127.0.0.1",0),reader(prefix,active,page,albums,rows)) as server:
        server.timeout = 1
        url = f"http://127.0.0.1:{server.server_port}{prefix}"
        print("Keep this window open while browsing. Press Control-C to finish.",flush=True)
        if not webbrowser.open(url):
            print("Open this private address on this Mac only.\n"+url,flush=True)
        try:
            while time.time() < deadline:
                server.handle_request()
        except KeyboardInterrupt:
            pass
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="Verify local grouping and a sample album, then exit")
    args = parser.parse_args()
    if not review(check=args.check,browse=not args.check):
        raise SystemExit("Both original journals must still be available. The permanent library is separate.")


if __name__ == "__main__":
    main()
