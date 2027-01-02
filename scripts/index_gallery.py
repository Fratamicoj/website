"""Keep family text and coordinates on each use of a verified image."""
from __future__ import annotations

from collections import defaultdict
import json
import re
import subprocess
import tempfile
from pathlib import Path
from scripts import index_photos as ix, photo_review as review, family_library as lib


def ordered_photos(plan, *, routes=False):
    # A bounded temporary stream keeps the full library out of browser memory.
    ids = []
    with tempfile.TemporaryFile() as stream:
        for card in plan.manifest["feed"]:
            parts = card["summary"]["parts"] or [card]
            if routes:
                extras = [*card["summary"]["stories"], card["summary"].get("ride")]
                parts = [*parts, *(p for p in extras if p and p.get("id"))]
            for part in parts:
                path = plan.manifest["albums"][part["id"]]
                record, _ = ix.read_script(plan.site / path[len(ix.BASE):], "album", Path(path).stem)
                ids.append(part["id"])
                if any("caption" not in m or "activityTitle" not in m
                       for m in record["media"] if plan.clips or not m.get("video")):
                    raise ValueError("Refresh the local albums to include captions and activity titles")
                stream.write(review.encode(dict(tracks=record["tracks"], media=[
                    {k: m[k] for k in ("src","routeIndex","routeAt","time","lat","lon","at",
                                       "caption","activityTitle") if k in m}
                    for m in record["media"] if plan.clips or not m.get("video")])) + b"\n")
        stream.seek(0)
        output = subprocess.check_output(["node", str(Path(__file__).with_name("photo_order.cjs")),
                                         *(["--routes"] if routes else [])], stdin=stream)
    rows = output.splitlines()
    if len(rows) != len(ids):
        raise ValueError("Incomplete gallery order")
    return dict(zip(ids, map(json.loads, rows)))


def layout(plan, variants):
    """Use the current index's primary albums in order. A story is another view of those files."""
    result = []
    ordered = ordered_photos(plan)
    for card in plan.manifest["feed"]:
        if not card.get("cover"):
            continue
        rows = []
        for part in card["summary"]["parts"] or [card]:
            for item in ordered[part["id"]]:
                pair = variants[Path(item["src"]).stem]
                picture = dict(item, thumb=pair["thumb"], src=pair["src"])
                validate_picture(picture)
                rows.append(picture)
        cover = variants[Path(card["cover"]).stem]["cover"]
        result.append(dict(title=card["title"], month=card["date"][:7], cover=cover, pictures=rows))
    pictures = [m for group in result for m in group["pictures"]]
    videos = sum(bool(m.get("video")) for m in pictures)
    if len(pictures) - videos != plan.counts["photos"] or videos != (plan.counts["videos"] if plan.clips else 0):
        raise ValueError("Media counts changed while preparing the galleries")
    return result


def validate_picture(item):
    fields = {"thumb", "src", "caption", "activityTitle"}
    if isinstance(item, dict) and item.get("video") is True:
        fields.add("video")
    if not isinstance(item, dict) or set(item) not in (fields, fields | {"lat", "lon"}):
        raise ValueError("Unexpected gallery photo fields")
    for field in ("caption", "activityTitle"):
        value = item[field]
        if not isinstance(value, str) or re.search(
                r"file://|/Users/|data/development/|\b(?:AKIA|ASIA)[A-Z0-9]{16}|"
                r"\b(?:access[_ -]?token|secret[_ -]?key)\s*[:=]", value, re.I):
            raise ValueError("Review possible private data in the photo text")
    for axis, limit in (("lat", 90), ("lon", 180)):
        if axis in item and (type(item[axis]) not in (int, float) or not abs(item[axis]) <= limit):
            raise ValueError("Invalid photo location")
    for field in ("thumb", "src"):
        review.key(item[field])


def receipt(galleries, delivered, about=()):
    if not galleries:
        raise ValueError("No galleries to publish")
    if about and (not isinstance(about, list) or len(about) != len(ix.ABOUT)):
        raise ValueError("Incomplete About us collage")
    for key in about:
        review.key(key)
    used = set(about)
    for album in galleries:
        if set(album) != {"title", "month", "cover", "pictures"} or not album["pictures"]:
            raise ValueError("Unexpected gallery fields")
        used.add(album["cover"])
        review.key(album["cover"])
        for item in album["pictures"]:
            validate_picture(item)
            used.update([item["thumb"], item["src"]])
    if not used.issubset(delivered):
        raise ValueError("Missing verified gallery images")
    content = dict(galleries=galleries, about=about) if about else galleries
    record = dict(galleries=galleries, delivered=sorted(used), cdn=review.CDN,
                  checksum=review.digest(review.encode(content)))
    if about:
        record["about"] = about
    return record


def resolve(record, trips, pins):
    """Join to public card IDs without copying private tracks, notes or tags."""
    galleries = record["galleries"]
    if record != receipt(galleries, set(record["delivered"]), record.get("about", ())):
        raise ValueError("Invalid gallery receipt")
    targets = defaultdict(list)
    seasonal = set()
    for trip in [*trips, *pins]:
        if trip.get("seasonal"):
            if trip["title"] in seasonal:
                continue
            seasonal.add(trip["title"])
        targets[trip["title"]].append(trip)
    result = {}
    for group in galleries:
        options = targets[group["title"]]
        if len(options) > 1:
            options = [t for t in options if (t.get("month") or t.get("date", "")[:7]) == group["month"]]
        if len(options) != 1 or options[0]["id"] in result:
            raise ValueError("A gallery no longer has a unique matching adventure")
        result[options[0]["id"]] = dict(cover=group["cover"], pictures=group["pictures"])
    return result


def embed(page, trips, pins, receipt_file):
    record = json.loads(receipt_file.read_bytes())
    galleries = resolve(record, trips, pins)
    marker = '<script id="photoFeed" type="application/json">[]</script>'
    if page.count(marker) != 1:
        raise ValueError("Rebuild the template before adding verified galleries")
    feed = dict(cards=galleries, checksum=record["checksum"], base=review.CDN+"/"+review.PREFIX)
    if "about" in record:
        feed["about"] = record["about"]
    payload = review.encode(feed).decode()
    # A caption can contain markup, including a literal closing script tag.
    from scripts.public_albums import attach
    if 'id="tripFeed"' in page:
        page = attach(page, record["checksum"], lib.HERE / "public-albums")
    return page.replace(marker, marker.replace("[]", payload.replace("<", r"\u003c")), 1)


def publish(plan, variants, files, amazon, about=(), *, routes=False):
    from scripts.upload_photos import deliver
    galleries = layout(plan, variants)
    checks = {value for entry in variants.values() for value in entry.values()} | set(about)
    receipt(galleries, checks, about)
    plan.check()
    if plan.clips:
        amazon.videos = {variants[sha]["src"] for sha in plan.clips}
        if {key for key, path in files.items() if path.suffix == ".mp4"} != amazon.videos:
            raise ValueError("Staged video files do not match the selection")
    delivered = deliver(files, checks, amazon)
    record = receipt(galleries, set(delivered), about)
    if routes:
        from scripts.public_albums import export
        export(plan, variants, delivered, record["checksum"], lib.HERE / "public-albums")
    # Only the local browser needs source lookups, including secondary story covers.
    private = dict(checksum=record["checksum"], images=variants)
    lib.write(plan.site / "photo-links.js", b"document.currentScript.photos=" + review.encode(private) + b";\n")
    lib.write(ix.WORK / "verified.json", review.encode(record))
    print("Verified photos saved. Build the homepage separately with --index-photos.")
