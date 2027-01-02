"""Build on-demand public albums from a selected journal and verified web media."""
from __future__ import annotations

import json
from pathlib import Path
import re

from scripts import index_photos as ix, index_gallery, photo_review as review, family_library as lib


def pick(row, keys):
    return {key: row[key] for key in keys.split() if key in row}


def tracks(record):
    # Times are used locally for positioning only. Never export a fourth field.
    return [[point[:3] for point in leg] for leg in record["tracks"]]


def export(plan, variants, delivered, checksum, target):
    """Keep all original route points and trip membership. Omit journal notes and times."""
    plan.check()
    if not plan.clips and plan.counts["videos"]:
        raise ValueError("The full route build requires the video selection")
    if not {k for pair in variants.values() for k in pair.values()} <= set(delivered):
        raise ValueError("Incomplete verified cover or media set")

    def with_cover(row, keys):
        item = pick(row, keys)
        if row.get("cover"):
            item["cover"] = variants[Path(row["cover"]).stem]["cover"]
        return item

    feed = []
    for card in plan.manifest["feed"]:
        item = with_cover(card, "id title date lastDay region destination kind")
        item["tracks"] = tracks(card)
        summary = card["summary"]
        counts = "id title routes days photos videos miles"
        info = pick(summary, "section intro kinds routes days photos videos miles")
        info["parts"] = [with_cover(p, counts+" year season sport aliases") for p in summary["parts"]]
        info["stories"] = [with_cover(p, counts+" key body") for p in summary["stories"]]
        if summary.get("ride"):
            info["ride"] = with_cover(summary["ride"], counts)
        item["summary"] = info
        feed.append(item)

    # Use the same match/order code as the Mac before discarding recording times.
    ordered = index_gallery.ordered_photos(plan, routes=True)
    albums = {}
    for uid, rows in ordered.items():
        rel = plan.manifest["albums"][uid]
        raw, _ = ix.read_script(plan.site / rel[len(ix.BASE):], "album", Path(rel).stem)
        album = with_cover(raw, "id title kind date lastDay routeNames routeKinds")
        album["tracks"] = tracks(raw)
        album["media"] = []
        for row in rows:
            position = pick(row, "routeIndex at how")
            if "how" in position and position["how"] not in ("Multiple passes", "Off route", "Unpinned"):
                raise ValueError("Unexpected gallery position")
            if type(position["routeIndex"]) is not int or not 0 <= position["routeIndex"] < len(album["tracks"]):
                raise ValueError("Unknown route in selected album")
            if position.get("at") is not None and not 0 <= position["at"] <= 1:
                raise ValueError("Invalid route position")
            pair = variants[Path(row["src"]).stem]
            picture = dict(pick(row, "caption activityTitle lat lon video"), src=pair["src"], thumb=pair["thumb"])
            index_gallery.validate_picture(picture)
            if raw.get("cover") == row["src"]:
                position["poster"] = pair["cover"]
            album["media"].append(dict(picture, **position))
        content = review.encode(album)
        albums[uid] = review.digest(content)
        lib.write(target / (albums[uid]+".json"),content)
    plan.check()
    if set(albums) != set(plan.albums):
        raise ValueError("Not all selected albums were exported")
    index = dict(feed=feed, albums=albums, checksum=checksum)
    lib.write(target/"index.json",review.encode(index))
    print(f"Prepared {len(albums)} albums with {plan.counts['routes']:,} routes")
    return index


def attach(page, checksum, folder):
    manifest = folder/"index.json"
    if not manifest.exists():
        return page
    index = json.loads(manifest.read_bytes())
    if index["checksum"] != checksum:
        raise ValueError("The route albums and media differ. Rebuild them together.")
    for sha in index["albums"].values():
        if not re.fullmatch("[0-9a-f]{64}",sha) or lib.digest_file(folder/(sha+".json")) != sha:
            raise ValueError("A prepared album changed")
    marker = '<script id="photoFeed" type="application/json">'
    payload = review.encode(index).decode().replace("<",r"\u003c")
    from scripts.route_heat import coverage
    heat = review.encode(coverage(index, folder)).decode().replace("<", r"\u003c")
    page = page.replace(marker, '<script id="routeHeat" type="application/json">'+heat+'</script>'+marker, 1)
    return page.replace(marker,'<script id="albumFeed" type="application/json">'+payload+'</script>'+marker,1)
