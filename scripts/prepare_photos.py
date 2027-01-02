#!/usr/bin/env python3
"""Prepare one album for local review. Never connects to AWS or the network."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import family_library as lib, photo_review as review


def clean_jpeg(data):
    """Strip application and comment segments, including encoder-added EXIF and ICC."""
    if not data.startswith(b"\xff\xd8") or not data.endswith(b"\xff\xd9"):
        raise ValueError("Invalid JPEG derivative")
    out = bytearray(data[:2])
    pos = 2
    while pos + 4 <= len(data) and data[pos] == 255:
        marker = data[pos + 1]
        size = int.from_bytes(data[pos + 2:pos + 4], "big")
        end = pos + 2 + size
        if size < 2 or end > len(data):
            break
        if marker == 0xDA:
            return bytes(out) + data[pos:]
        if not (0xE0 <= marker <= 0xEF or marker == 0xFE):
            out.extend(data[pos:end])
        pos = end
    raise ValueError("Incomplete JPEG derivative")


def derivatives(photos, covers=None):
    """Bound temporary storage to a small batch, even for long trips."""
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        encoder = work / "web-photos"
        subprocess.run(["/usr/bin/swiftc", "-module-cache-path", str(work / "Modules"),
                        str(lib.HERE / "processing/web_photos.swift"), "-o", str(encoder)], check=True)
        items = sorted(photos.items())
        for start in range(0, len(items), 24):
            batch = items[start:start+24]
            with tempfile.TemporaryDirectory(dir=work) as tmp:
                jobs = []
                for sha, photo in batch:
                    folder = Path(tmp) / sha
                    folder.mkdir()
                    jobs.append(dict(source=str(photo.sources[0]), folder=str(folder),
                                     needsCover=covers is None or sha in covers))
                result = subprocess.run([str(encoder)], input=review.encode(jobs), check=True,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                success = json.loads(result.stdout)
                if len(success) != len(batch):
                    raise ValueError("Encoder did not finish the batch")
                for (sha, photo), ok in zip(batch, success):
                    if lib.digest_file(photo.sources[0]) != sha:
                        raise ValueError("A photo changed while preparing the album")
                    yield sha, ({name: clean_jpeg((Path(tmp) / sha / (name + ".jpg")).read_bytes())
                                 for name in review.VARIANTS if name != "cover" or covers is None or sha in covers}
                                if ok else None)


def suggested_cover(title, rows):
    file = lib.HERE / "data/development/covers.json"
    choices = lib.cached(file)
    # Local journals sometimes have an extra day at the beginning of the visit.
    # Require the selected bytes to belong to this actual, original-file album.
    matches = {value for name, value in choices.items() if name.rpartition(" / ")[0] == title}
    eligible = [row["sha"] for row in rows if row["sha"] in matches]
    return eligible[0] if len(eligible) == 1 else ""


def prepare(root, album, title, photos, issues, counts):
    dest = review.directory(root, album)
    objects = dest / "objects"
    if objects.is_symlink():
        raise ValueError("Use a physical derivative folder")
    rows, sizes = [], {}
    for sha, images in derivatives(photos):
        photo = photos[sha]
        names = [str(p.relative_to(root)) for p in photo.sources]
        if images is None:
            counts["unreadable"] += 1
            issues.append(dict(reason="unreadable", files=names))
            continue
        variants = {}
        for name, data in images.items():
            value = review.digest(data)
            variants[name] = value
            sizes[value] = len(data)
            path = objects / (value + ".jpg")
            if path.is_symlink():
                raise ValueError("Unexpected link in derivative folder")
            if not path.is_file() or lib.digest_file(path) != value:
                lib.write(path, data)
        rows.append(dict(sha=sha, title=photo.title, variants=variants, files=names,
                         day=photo.track.meta.get("localday", ""), how=photo.how, at=photo.at,
                         route=photo.track.meta.get("title") or photo.track.title,
                         fingerprint=photo.fingerprint(sha, variants)))
    counts.update(dict(unique_photos=len(rows), objects=len(sizes), bytes=sum(sizes.values()),
                       gallery_only=sum(r["at"] is None for r in rows)))
    rows.sort(key=lambda r: (r["day"], r["at"] if r["at"] is not None else 2, r["sha"]))
    suggested = suggested_cover(title, rows)
    # Keep previous edits as suggestions only. Always require a fresh selection.
    old = lib.cached(dest / "verified.json")
    if old:
        prior = old["selection"]
        if prior["album"] != album or old != review.receipt(prior, review.checksums(prior)):
            raise ValueError("Invalid previous receipt. Check the saved album")
        captions = {r["fingerprint"]: r["title"] for r in prior["photos"]}
        for row in rows:
            if row["fingerprint"] in captions:
                row["title"] = captions[row["fingerprint"]]
                if row["sha"] == prior["cover"]:
                    suggested = row["sha"]
    report = dict(album=album, title=title, photos=rows, issues=issues, counts=dict(counts),
                  suggested=suggested)
    page = (lib.HERE / "src/photo_review.html").read_text()
    page = page.replace("/* REVIEW_DATA */null", review.encode(report).decode().replace("<", r"\u003c"))
    lib.write(dest / "plan.json", review.encode(report))
    lib.write(dest / "Review.html", page.encode())
    print("Local review", dest / "Review.html")
    return report


def summary(counts, *, listing=False):
    print("Dry run · no network or uploads")
    keys = ("originals", "export_archives", "duplicates", "videos", "outside_scope", "unmatched",
            "conflicts", "metadata_warnings")
    print("Library · " + " · ".join(f"{k.replace('_', ' ')} {counts[k]:,}" for k in keys))
    if not listing:
        keys = ("unique_photos", "gallery_only", "unreadable", "objects", "bytes")
        print("Album · " + " · ".join(f"{k.replace('_', ' ')} {counts[k]:,}" for k in keys))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=lib.DEFAULT)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--album", help="Visit ID or unique title. Omit to list available visits.")
    mode.add_argument("--choose", action="store_true", help="Pick a visit by number and open the offline review")
    args = parser.parse_args()
    with review.library(args.root) as root:
        paths, counts = review.inventory(root)
        if not paths:
            summary(counts)
            print("No eligible originals. Add photos or import account ZIPs with match_photos.py --originals-only.")
            return
        albums, photos, issues = review.scan(root, paths, counts)
        if not args.album:
            summary(counts, listing=True)
            print(f"{len(photos):,} unique matched photos across permanent visits. Select one with --album.")
            choices = []
            for album, name in albums.items():
                days = [p.track.meta.get("localday", "") for p in photos.values() if p.album == album]
                if days:
                    choices.append(album)
                    print(f"{len(choices)}. {name} · {min(days)} · {len(days)} photos · {album}")
            if not args.choose or not choices:
                return
            choice = input("Visit number (Return to cancel) ").strip()
            if not choice:
                return
            if not choice.isdecimal() or not 1 <= int(choice) <= len(choices):
                parser.error("Choose a number from the list")
            args.album = choices[int(choice)-1]
        matches = [k for k, name in albums.items() if args.album in (k, name)]
        if len(matches) != 1:
            parser.error("Choose one permanent visit ID from the listing")
        album = matches[0]
        chosen = {sha: photo for sha, photo in photos.items() if photo.album == album}
        if not chosen:
            summary(counts)
            parser.error("No eligible photos for this visit. Check PhotoMatches.csv and Review.csv")
        prepare(root, album, albums[album], chosen, issues, counts)
        summary(counts)
        if args.choose:
            subprocess.run(["/usr/bin/open", str(review.directory(root, album) / "Review.html")], check=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit("Photo review stopped. " + str(exc))
