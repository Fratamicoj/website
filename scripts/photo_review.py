"""Private review and receipt format for permanent family originals only."""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re

from scripts import family_library as lib

CDN = "https://d1sv1htalr3poi.cloudfront.net"
PREFIX = "photos/v1/"
VARIANTS = ("thumb", "cover", "src")
ALBUM = re.compile(r"family-visit-[a-z0-9-]+")
HASH = re.compile(r"[a-f0-9]{64}")
PRIVATE_TEXT = re.compile(
    r"[/\\]|[\x00-\x1f]|(?:^|\s)\S+\.(?:jpe?g|png|webp|tiff?|heic|heif|avif)\b|"
    r"\b(?:IMG|DSC|PXL)[_ -]?\d{3,}|\b(?:AKIA|ASIA)[A-Z0-9]{16}|"
    r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d|(?:access[_ -]?token|secret[_ -]?key)\b", re.I)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def key(sha):
    if not isinstance(sha, str) or not HASH.fullmatch(sha):
        raise ValueError("Invalid photo checksum")
    return PREFIX + sha + ".jpg"


def directory(root, album):
    if not isinstance(album, str) or not ALBUM.fullmatch(album):
        raise ValueError("Invalid album ID")
    dest = root / "Publishing" / album
    if dest.resolve() != dest:
        raise ValueError("Keep review files in a physical folder outside the repository")
    return dest


@contextmanager
def library(path):
    os.umask(0o077)
    root = path.expanduser().resolve()
    if root == lib.HERE or lib.HERE in root.parents:
        raise ValueError("Keep the library outside the website")
    for name in ("Media", "Tracks", "Exports", "Catalog"):
        folder = root / name
        if not folder.is_dir() or folder.is_symlink():
            raise ValueError("Run the originals-only library refresh first")
    with (root / ".lock").open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield root


def inventory(root):
    counts = Counter()
    paths = []
    for path in lib.files(root / "Media"):
        rel = path.relative_to(root / "Media")
        suffix = path.suffix.lower()
        if suffix in lib.VIDEOS:
            counts["videos"] += 1
        elif suffix in lib.PICTURES:
            # Imported is the permanent account ZIP extractor's output.
            if rel.parts[0] in ("mom", "dad", "Imported") and path.resolve() == path:
                paths.append(path)
                counts["originals"] += 1
            else:
                counts["outside_scope"] += 1
    counts["export_archives"] = sum(p.suffix.lower() == ".zip" for p in lib.files(root / "Exports"))
    return paths, counts


@dataclass
class Photo:
    track: object
    at: float | None
    title: str
    sources: list
    how: str

    @property
    def album(self):
        return "family-" + self.track.meta["cluster"]

    def fingerprint(self, sha, variants):
        # An approval cannot silently move to a different outing, pin or rendition.
        return digest(encode([self.album, self.track.meta["suggestion"], self.track.id,
                              self.track.digest, self.at, sha, variants]))


def safe_title(text, sources):
    return (isinstance(text, str) and len(text) <= 500 and not PRIVATE_TEXT.search(text)
            and all(text.casefold() != p.stem.replace("_", " ").casefold()
                    and text.casefold() != p.stem.casefold() for p in sources))


def match(root, groups, table, paths, counts, zone=None):
    # Inspect each copy independently before collapsing identical bytes. A later
    # CSV row must never silently overwrite the other parent's route or caption.
    warnings = []
    cache = lib.cached(root / "Catalog/media.json")
    photos = lib.get_media(root, paths, table, cache, warnings, merge_copies=False)
    by_hash = defaultdict(list)
    for _, path, _, _, meta in photos:
        track, at, how = lib.locate(meta, groups, zone)
        caption = meta.get("caption") or meta.get("description") or meta.get("comment") or ""
        by_hash[lib.digest_file(path)].append((path, track, at, how, caption))
    result = {}
    issues = []
    counts["metadata_warnings"] = len(warnings)
    counts["duplicates"] = len(photos) - len(by_hash)
    for sha, copies in by_hash.items():
        sources = [row[0] for row in copies]
        linked = [row for row in copies if row[1] is not None]
        titles = {row[4] for row in copies if row[4] and safe_title(row[4], sources)}
        positions = {round(row[2], 6) for row in linked if row[2] is not None}
        if not linked:
            reason = "unmatched"
        elif len({row[1].id for row in linked}) > 1 or len(positions) > 1 or len(titles) > 1:
            reason = "conflicts"
        else:
            _, track, at, how, _ = max(linked, key=lambda row: row[2] is not None)
            result[sha] = Photo(track, at, next(iter(titles), ""), sources, how)
            continue
        counts[reason] += 1
        issues.append(dict(reason=reason, files=[str(p.relative_to(root)) for p in sources]))
    return result, issues


def scan(root, paths, counts):
    tracks = lib.files(root / "Tracks")
    lookup, table = lib.metadata_tables(root, tracks + lib.files(root / "Media"))
    groups, _ = lib.original_groups(root, tracks, lookup, None, [])
    visits = lib.cluster.propose(groups, list(lib.cluster.places(root)), list(lib.cluster.journeys(root)),
                                 list(lib.cluster.adventures(root)))
    albums = {"family-" + v["uid"]: v["name"] for v in visits}
    photos, issues = match(root, groups, table, paths, counts)
    return albums, photos, issues


def validate(selection, photos):
    """Accept a bounded selection of current IDs. Never accept paths or URLs."""
    if not isinstance(selection, dict) or set(selection) != {"album", "photos", "cover"}:
        raise ValueError("Use the approval saved from the review page")
    album = selection["album"]
    if not isinstance(album, str) or not ALBUM.fullmatch(album) or not isinstance(selection["photos"], list):
        raise ValueError("Invalid photo selection")
    selected = {}
    for row in selection["photos"]:
        if not isinstance(row, dict) or set(row) != {"sha", "title", "variants", "fingerprint"}:
            raise ValueError("Invalid approval row")
        sha, variants = row["sha"], row["variants"]
        key(sha)
        photo = photos.get(sha)
        if not photo or photo.album != album or sha in selected:
            raise ValueError("A selected photo is missing, duplicated, or no longer matches this album")
        if not safe_title(row["title"], photo.sources):
            raise ValueError("Use a short caption without filenames, links, or private details")
        if not isinstance(variants, dict) or set(variants) != set(VARIANTS):
            raise ValueError("Missing image size")
        for value in variants.values():
            key(value)
        if row["fingerprint"] != photo.fingerprint(sha, variants):
            raise ValueError("A route, photo, or position changed. Review the album again")
        selected[sha] = photo
    if not selected or not isinstance(selection["cover"], str) or selection["cover"] not in selected:
        raise ValueError("Choose one of the selected pictures as the cover")
    return selected


def checksums(selection):
    return sorted({sha for row in selection["photos"] for sha in row["variants"].values()})


def receipt(selection, verified):
    if sorted(verified) != checksums(selection):
        raise ValueError("Incomplete CloudFront verification")
    return dict(version=1, cdn=CDN, selection=selection, delivered=sorted(verified),
                checksum=digest(encode(selection)))


def reviewed_shots(root, groups, table, zone):
    """Reconcile private verification receipts against this exact library build."""
    paths, counts = inventory(root)
    photos, _ = match(root, groups, table, paths, counts, zone)
    shots = defaultdict(list)
    for file in sorted((root / "Publishing").glob("*/verified.json")):
        if file.parent != directory(root, file.parent.name) or file.is_symlink():
            raise ValueError("Invalid receipt path")
        record = json.loads(file.read_bytes())
        selection = record.get("selection") if isinstance(record, dict) else None
        selected = validate(selection, photos)
        if selection["album"] != file.parent.name or record != receipt(selection, checksums(selection)):
            raise ValueError("Invalid verification receipt. Verify the album again")
        for row in selection["photos"]:
            photo = selected[row["sha"]]
            urls = {name: CDN + "/" + key(value) for name, value in row["variants"].items()}
            item = dict(src=urls["src"], thumb=urls["thumb"], title=row["title"], at=photo.at)
            if row["sha"] == selection["cover"]:
                item["poster"] = urls["cover"]
            shots[photo.track].append(item)
    if not shots:
        raise ValueError("No verified albums. The public homepage was left unchanged")
    return shots
