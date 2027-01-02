"""Read GPS records locally. Leave fitness and identity fields out of the journal."""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from bisect import bisect_left

UTC = dt.timezone.utc
MAX = 128 * 1024 * 1024
EXT = re.compile(r"\.(gpx|fit|tcx)(\.gz)?$", re.I)


def when(value, zone=None):
    if not value:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    raw = str(value).strip().replace("Z", "+00:00")
    raw = re.sub(r"^(\d{4}):(\d\d):(\d\d)", r"\1-\2-\3", raw)
    raw = re.sub(r"([+-]\d\d)(\d\d)$", r"\1:\2", raw)
    try:
        value = dt.datetime.fromisoformat(raw)
    except ValueError:
        return None
    if not value.tzinfo:
        if not zone:
            return None
        value = value.replace(tzinfo=zone)
        if value.utcoffset() != value.replace(fold=1).utcoffset():
            return None
    return value.timestamp()


def dist(a, b):
    dlat = math.radians(a[0]-b[0])
    dlon = math.radians(a[1]-b[1])
    cosine = math.cos(math.radians(a[0]))*math.cos(math.radians(b[0]))
    return 12742000 * math.asin(min(1, math.sqrt(math.sin(dlat/2)**2 + cosine*math.sin(dlon/2)**2)))


def sport(value):
    name = (value or "").lower()
    for pattern, kind in [(r"bike|biking|cycl|ride|gravel|mtb|vélo", "Cycling"),
                          (r"ski|snowboard|downhill|cross.country", "Skiing"), (r"run|jog", "Running"),
                          (r"hik|walk|trek", "Hiking")]:
        if re.search(pattern, name):
            return kind
    return "Other"


def discipline(value):
    """Preserve detailed sport labels while keeping the existing broad categories."""
    tag = re.sub(r"[^a-z]", "", (value or "").lower())
    if "snowshoe" in tag:
        return "Snowshoe"
    if "snowboard" in tag:
        return "Snowboarding"
    if tag in ("xc", "crosscountry", "nordic") or any(
        word in tag for word in ("xcski", "crosscountryski", "nordicski", "skateskiing")):
        return "Cross-country"
    if tag in ("downhill", "alpine") or any(
        word in tag for word in ("downhillski", "alpineski", "resortski")):
        return "Downhill"
    if "walk" in tag:
        return "Walking"
    return sport(value)


def read_xml(raw, zone):
    if b"<!DOCTYPE" in raw.upper():
        raise ValueError("unsupported XML declaration")
    doc = ET.fromstring(raw)
    for el in doc.iter():
        el.tag = el.tag.split("}")[-1]
    title = doc.findtext(".//trk/name") or doc.findtext(".//rte/name")
    activity = doc.find(".//Activity")
    kind = activity.get("Sport") if activity is not None else doc.findtext(".//trk/type")
    segments = []
    for node in doc.iter():
        if node.tag not in ("trkseg", "rte", "Track"):
            continue
        points = []
        for rec in node:
            if rec.tag not in ("trkpt", "rtept", "Trackpoint"):
                continue
            lat = rec.get("lat") or rec.findtext("Position/LatitudeDegrees")
            lon = rec.get("lon") or rec.findtext("Position/LongitudeDegrees")
            if not lat or not lon:
                continue
            alt = rec.findtext("ele") or rec.findtext("AltitudeMeters")
            time = when(rec.findtext("time") or rec.findtext("Time"), zone)
            points.append((float(lat), float(lon), float(alt) if alt else None, time))
        if points:
            segments.append(points)
    return title, kind, segments



def _crc_entry(byte):
    for _ in range(8):
        byte = (byte >> 1) ^ (0xa001 if byte & 1 else 0)
    return byte

CRC_TABLE = [_crc_entry(b) for b in range(256)]

def read_fit(raw):
    """Read standard FIT activity Record and Session messages, skipping developer data."""
    if len(raw) < 14 or raw[0] < 12 or raw[8:12] != b".FIT":
        raise ValueError("invalid FIT header")
    pos = raw[0]
    end = pos + int.from_bytes(raw[4:8], "little")
    if end + 2 != len(raw):
        raise ValueError("incomplete or chained FIT file")
    crc = 0
    for byte in raw:
        crc = (crc >> 8) ^ CRC_TABLE[(crc ^ byte) & 255]
    if crc:
        raise ValueError("FIT checksum mismatch")
    definitions, records, timestamp, kind = {}, [], None, None
    profile = None

    def take(n):
        nonlocal pos
        if pos + n > end:
            raise ValueError("truncated FIT message")
        pos += n
        return raw[pos-n:pos]

    while pos < end:
        h = take(1)[0]
        compressed = bool(h & 128)
        local = (h >> 5) & 3 if compressed else h & 15
        if not compressed and h & 64:
            architecture = take(2)[1]
            if architecture not in (0, 1):
                raise ValueError("invalid FIT architecture")
            order = "big" if architecture else "little"
            msg = int.from_bytes(take(2), order)
            fields = [tuple(take(3)) for _ in range(take(1)[0])]
            dev = sum(take(3)[1] for _ in range(take(1)[0])) if h & 32 else 0
            definitions[local] = (order, msg, fields, dev)
            continue
        if local not in definitions:
            raise ValueError("undefined FIT message")
        order, msg, fields, dev = definitions[local]
        row = {}
        tm = None
        if compressed and timestamp is not None:
            tm = timestamp + (((h & 31) - timestamp) % 32)
            timestamp = tm
        for key, size, typ in fields:
            if compressed and key == 253:
                continue
            block = take(size)
            if key == 253 and size == 4:
                val = int.from_bytes(block, order)
                if val != 0xffffffff:
                    tm = timestamp = val
            elif msg == 12 and key == 3:
                # Some watches save a custom Snowshoe profile under sport Generic.
                name = block.split(b"\0")[0].decode("utf-8", errors="replace")
                if discipline(name) in ("Snowshoe", "Cross-country", "Downhill"):
                    profile = discipline(name)
            elif (msg == 20 and key in (0, 1, 2, 78)) or (msg == 18 and key == 5) or (msg == 12 and key == 0):
                signed = (typ & 31) in (1, 3, 5, 14)
                val = int.from_bytes(block, order, signed=signed)
                if size and val != (1 << (8*size-int(signed))) - 1:
                    row[key] = val
        take(dev)
        if msg == 20 and 0 in row and 1 in row:
            altitude = row.get(78, row.get(2))
            records.append((row[0]*180/2**31, row[1]*180/2**31,
                            altitude/5-500 if altitude is not None else None,
                            tm+631065600 if tm is not None and tm >= 0x10000000 else None))
        if msg in (18, 12):
            code = row.get(5 if msg == 18 else 0)
            kind = {1:"Running",2:"Cycling",11:"Walking",12:"Cross-country",13:"Downhill",14:"Snowboarding",
                    17:"Hiking",21:"Cycling",35:"Snowshoe"}.get(code, kind)
    return None, kind or profile, [records]


@dataclass(eq=False)
class Track:
    file: str
    title: str
    kind: str
    legs: list
    digest: str
    meta: dict = field(default_factory=dict)

    def __post_init__(self):
        self.discipline = self.kind
        self.points, self.lengths, self.breaks = [], [], set()
        total = 0
        for leg in self.legs:
            self.breaks.add(len(self.points))
            for i, p in enumerate(leg):
                if i:
                    total += dist(leg[i-1], p)
                self.points.append(p)
                self.lengths.append(total)
        self.recorded_count = len(self.points)
        self.recorded_length = self.length = total
        if not total:
            raise ValueError("no usable GPS path")
        timed = [(p[3], i) for i, p in enumerate(self.points) if p[3] is not None]
        timed.sort()
        self.times = [item[0] for item in timed]
        self.indices = [item[1] for item in timed]
        self.start = self.times[0] if timed else None
        self.end = self.times[-1] if timed else None
        self.id = hashlib.sha256((self.digest + self.file).encode()).hexdigest()[:16]

    def interpolate(self, a, b, r):
        p, q = self.points[a], self.points[b]
        lat = p[0] + (q[0]-p[0])*r
        lon = p[1] + ((q[1]-p[1]+180)%360-180)*r
        return (lat, lon), (self.lengths[a] + (self.lengths[b]-self.lengths[a])*r)/self.length

    def at_time(self, t):
        if t is None or not self.times:
            return None
        j = bisect_left(self.times, t)
        if j < len(self.times) and self.times[j] == t:
            i = self.indices[j]
            return self.points[i][:2], self.lengths[i]/self.length
        if j == 0 or j == len(self.times):
            return None
        a, b = self.indices[j-1], self.indices[j]
        gap = self.times[j] - self.times[j-1]
        if gap > 900 or b in self.breaks or b != a+1:
            return None
        return self.interpolate(a, b, (t-self.times[j-1])/gap)

    def at_fraction(self, f):
        target = f*self.length
        j = max(1, min(len(self.points)-1, bisect_left(self.lengths, target)))
        return self.interpolate(j-1, j, (target-self.lengths[j-1])/(self.lengths[j]-self.lengths[j-1] or 1))[0]


def load_track(path, name, meta, zone):
    with (gzip.open if path.suffix.lower()==".gz" else open)(path,"rb") as source:
        raw = source.read(MAX+1)
    if len(raw)>MAX:
        raise ValueError("track file exceeds 128 MiB")
    title, kind, legs = read_fit(raw) if EXT.search(name)[1].lower()=="fit" else read_xml(raw, zone)
    legs = [leg for leg in legs if len(leg)>1 and any(p[:2]!=leg[0][:2] for p in leg)]
    for leg in legs:
        if any(not(abs(p[0])<=90 and abs(p[1])<=180 and (p[2] is None or math.isfinite(p[2]))) for p in leg):
            raise ValueError("invalid track coordinates")
    title = meta.get("title") or meta.get("activityname") or title or EXT.sub("",path.name)
    detail = discipline(meta.get("kind") or kind or meta.get("activitytype"))
    if detail == "Other":
        detail = discipline(meta.get("activitytype") or title)
    track = Track(name, title, sport(detail), legs, hashlib.sha256(raw).hexdigest(), meta)
    track.discipline = detail
    return track


def compare(a,b):
    """Use both time and path. A repeated trail on a different day stays separate."""
    if a.digest==b.digest:
        return "duplicate"
    if not a.times or not b.times or a.end<=a.start or b.end<=b.start:
        return ""
    overlap=min(a.end,b.end)-max(a.start,b.start)
    duration=max(a.end-a.start,b.end-b.start)
    if overlap < duration*.65 or abs(a.start-b.start)>900:
        return ""
    length_ratio=min(a.length,b.length)/max(a.length,b.length)
    if length_ratio<.65:
        return ""
    offsets=sorted(dist(a.at_fraction(i/30),b.at_fraction(i/30)) for i in range(31))
    if offsets[15]>250:
        return ""
    specific = {"Downhill","Cross-country","Snowshoe","Snowboarding"}
    if a.discipline in specific and b.discipline in specific and a.discipline!=b.discipline:
        return "check discipline"
    if a.kind!=b.kind and "Other" not in (a.kind,b.kind):
        return "check sport"
    same = (overlap>=duration*.85 and abs(a.start-b.start)<=300 and length_ratio>=.88
            and offsets[15]<=75 and offsets[28]<=190)
    return "duplicate" if same else "check overlap"
