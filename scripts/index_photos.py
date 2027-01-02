#!/usr/bin/env python3
"""Plan the exact photo set used by the current file-based index.html. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import family_library as lib, photo_review as review, prepare_photos

BASE = "data/development/"
WORK = lib.HERE / "private/photo-plan"
PHOTO = re.compile(r"data/development/media/([0-9a-f]{64})\.(?:jpg|png|webp|avif|gif)")
VIDEO = re.compile(r"data/development/media/([0-9a-f]{64})\.mp4")
ALBUM = re.compile(r"data/development/albums/([0-9a-f]{64})\.js")
ABOUT = ("sydney", "cliffs", "lakeside")


def about_photos(folder, work=None):
    """Only the three prepared web copies, in display order. Never scan the originals."""
    if not folder.exists():
        return []
    keys = []
    for name in ABOUT:
        path = folder / (name + ".jpg")
        if path.resolve() != path or not path.is_file():
            raise ValueError("Missing About us web photo")
        data = path.read_bytes()
        if prepare_photos.clean_jpeg(data) != data:
            raise ValueError("About us requires JPEGs without embedded metadata")
        sha = review.digest(data)
        if work is not None:
            lib.write(work / (sha + ".jpg"), data)
        keys.append(sha)
    return keys


def read_script(path, kind, sha=None):
    """Parse the generated data wrapper strictly as JSON. Never execute local scripts."""
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("Unexpected link in the local album set")
    raw = path.read_bytes()
    if sha and review.digest(raw) != sha:
        raise ValueError("Album checksum mismatch")
    marker = ("document.currentScript." + kind + "=").encode()
    data = raw.strip()
    if not data.startswith(marker) or not data.endswith(b";"):
        raise ValueError("Unrecognized local album format")
    return json.loads(data[len(marker):-1]), review.digest(raw)


@dataclass
class Snapshot:
    site: Path
    manifest: dict
    version: str
    sources: dict
    covers: set
    albums: list
    counts: Counter
    clips: dict = field(default_factory=dict)

    def check(self):
        if time.time() * 1000 >= self.manifest["expires"]:
            raise ValueError("The local album session expired. Refresh before planning")
        if lib.digest_file(self.site / "library.js") != self.version:
            raise ValueError("The local albums changed. Rerun to plan the new selection")


def snapshot(site, album=None, *, videos=False):
    manifest, version = read_script(site / "library.js", "library")
    plan = Snapshot(site, manifest, version, {}, set(), [], Counter())
    plan.check()
    feed = [entry for entry in manifest["feed"] if not album or album in (entry["id"], entry["title"])]
    if not feed or (album and len(feed) != 1):
        raise ValueError("Choose the exact title or ID of one visible adventure")
    seen = set()
    for entry in feed:
        summary = entry["summary"]
        primary = summary["parts"] or [entry]
        extras = [p for p in [*summary["stories"], summary.get("ride")] if p and p.get("id")]
        main_photos = set()
        n = clip_count = routes = 0
        for part in primary + extras:
            uid = part["id"]
            path = manifest["albums"][uid]
            match = ALBUM.fullmatch(path)
            if not match or uid in seen:
                raise ValueError("Unrecognized or repeated album")
            seen.add(uid)
            record, _ = read_script(site / path[len(BASE):], "album", match[1])
            if record["id"] != entry["id"] or record.get("cover", "") != part.get("cover", ""):
                raise ValueError("Album owner or cover changed")
            is_main = part in primary
            if is_main:
                routes += len(record["tracks"])
            local = set()
            for item in record["media"]:
                clip = bool(item.get("video"))
                if clip:
                    clip_count += int(is_main)
                    if not is_main or not videos:
                        continue
                src = item["src"]
                match = (VIDEO if clip else PHOTO).fullmatch(src)
                i = item["routeIndex"]
                if not match or type(i) is not int or not 0 <= i < len(record["tracks"]):
                    raise ValueError("Invalid local media or route reference")
                path = site / src[len(BASE):]
                sources = plan.clips if clip else plan.sources
                if match[1] in sources and path != sources[match[1]]:
                    raise ValueError("Conflicting paths for the same file")
                if match[1] not in sources:
                    if path.resolve() != path or not path.is_file() or lib.digest_file(path) != match[1]:
                        raise ValueError("Missing or changed photo or clip. Refresh this album before proceeding")
                    sources[match[1]] = path
                    plan.counts["source_bytes"] += path.stat().st_size
                if clip:
                    plan.counts["video_gps"] += item.get("lat") is not None and item.get("lon") is not None
                    continue
                local.add(src)
                if is_main:
                    n += 1
                    main_photos.add(src)
                    plan.counts["captions"] += bool(item.get("caption"))
                    plan.counts["activity_titles"] += bool(item.get("activityTitle"))
                    plan.counts["gps"] += item.get("lat") is not None and item.get("lon") is not None
                    plan.counts["times"] += item.get("time") is not None
                else:
                    plan.counts["story_placements"] += 1
            if part.get("cover"):
                if part["cover"] not in local:
                    raise ValueError("Album cover is not a photo in this album")
                plan.covers.add(Path(part["cover"]).stem)
            plan.albums.append(uid)
        if (n, clip_count, routes) != (summary["photos"], summary["videos"], summary["routes"]):
            raise ValueError("Adventure totals disagree with the index")
        if entry.get("cover"):
            if entry["cover"] not in main_photos:
                raise ValueError("Homepage cover outside its own adventure")
            plan.covers.add(Path(entry["cover"]).stem)
            plan.counts["card_covers"] += 1
        plan.counts.update(adventures=1, photos=n, videos=clip_count, routes=routes)
    if not album and seen != set(manifest["albums"]):
        raise ValueError("Unreachable albums in the local index")
    plan.check()
    return plan


def measure(plan, work=None):
    """Encode once per file. Temporary JPEGs are discarded as each batch completes."""
    photos = {sha: review.Photo(None, None, "", [p], "") for sha, p in plan.sources.items()}
    sizes, variants = {}, {}
    for number, (sha, images) in enumerate(prepare_photos.derivatives(photos, plan.covers), 1):
        if not images:
            raise ValueError("Could not decode a visible photo")
        output = {}
        for name, data in images.items():
            if name == "cover" and sha not in plan.covers:
                continue
            value = review.digest(data)
            if work is not None and value not in sizes:
                lib.write(work / (value + ".jpg"), data)
            sizes[value] = len(data)
            output[name] = value
        variants[sha] = output
        if number % 500 == 0:
            plan.check()
            print(f"Checked {number:,} of {len(photos):,} unique photos", flush=True)
    if set(variants) != set(photos):
        raise ValueError("Incomplete set of optimized pictures")
    plan.check()
    print(f"{len(sizes):,} distinct web files · {sum(sizes.values()):,} bytes before remote skips", flush=True)
    return variants


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--videos", action="store_true", help="Include gallery clips and JPEG previews")
    parser.add_argument("--album", help="Exact adventure title or ID. Default is every visible adventure.")
    parser.add_argument("--inventory", action="store_true", help="Check the selection without encoding images")
    args = parser.parse_args()
    os.umask(0o077)
    plan = snapshot(lib.HERE / BASE, args.album, videos=args.videos)
    about = [] if args.album else about_photos(lib.HERE / "data/about")
    if about:
        print(f"About us · {len(about)} additional web photos")
    c = plan.counts
    print(f"Offline index.html plan · {c['adventures']} adventures · {len(plan.albums)} albums and highlights · "
          f"{c['routes']:,} routes · {c['card_covers']} homepage covers")
    print(f"{c['photos']:,} photo placements · {len(plan.sources):,} distinct files · "
          f"{c['story_placements']:,} extra story placements · {c['videos']:,} videos {'included' if args.videos else 'excluded'}")
    print(f"{c['captions']:,} captions · {c['activity_titles']:,} with activity titles · "
          f"{c['gps']:,} with GPS · {c['times']:,} with capture times")
    print(f"{c['source_bytes']:,} source bytes · {len(plan.covers)} distinct covers at all levels", flush=True)
    if args.videos:
        print(f"{len(plan.clips):,} distinct clips · {c['video_gps']:,} video placements with GPS")
    if not args.inventory and plan.sources:
        variants = measure(plan)
        if args.videos:
            from scripts import web_videos
            variants.update(web_videos.measure(plan))
        if not args.album:
            from scripts import index_gallery
            index_gallery.layout(plan, variants)
            plan.check()
            print("Checked the gallery order, captions, activity titles, and saved GPS coordinates.")
            lib.write(WORK / "renditions.json", review.encode(dict(version=plan.version,
                      expires=plan.manifest["expires"], variants=variants, about=about, videos=args.videos)))
    print("No network requests, uploads, or site changes.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit("Index photo check stopped. " + str(exc))
