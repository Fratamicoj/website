"""Make a temporary family journal in memory from completed local recordings."""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass, replace
import datetime as dt
import gzip
import hashlib
import json
import math
from pathlib import Path
import re

from . import cluster
from .tracks import dist

SRC = Path(__file__).resolve().parents[1] / "src"
LIBRARY = SRC.parent.parent / "TravelLibrary"
KINDS = {"AlpineSki":"Downhill", "NordicSki":"Cross-country", "Snowshoe":"Snowshoe",
         "Snowboard":"Snowboarding", "Hike":"Hiking", "Walk":"Hiking", "Run":"Running"}
MILE = 1609.344


def header(path, expected_start=None):
    # Files start with the entry, then the track, then potentially huge media.
    with gzip.open(path, "rb") as stream:
        head = bytearray()
        while len(head) < 16 * 1024 * 1024:
            part = stream.read(32768)
            if not part:
                break
            head.extend(part)
            if b'"routeNames":' in head[-len(part)-32:]:
                break
    text = head.decode("utf-8", "ignore")
    decoder = json.JSONDecoder()
    if expected_start is not None:
        # A new download must never give files left from an old session a new deadline.
        if not text.startswith('{"at":') or decoder.raw_decode(text,6)[0] != expected_start:
            raise ValueError("Recording belongs to a different journal session")
    def first(key):
        marker = '"' + key + '":['
        return decoder.raw_decode(text, text.index(marker) + len(marker))[0]
    return first("entries"), first("tracks")


@dataclass
class Recording:
    source: str
    path: Path
    day: dt.date
    kind: str
    name: str
    note: str
    length: float
    points: list
    photos: int
    videos: int
    tags: set
    number: int = -1
    watch: list | None = None
    local_media: tuple = ()
    previous_kind: str = ""

    def at_fraction(self, f):
        return self.points[round(f*(len(self.points)-1))]


def recording_key(recording_id):
    # Match a recording without including a link to the source account in Git.
    return hashlib.sha256(str(recording_id).encode("utf-8")).hexdigest()[:16]


def activity_review(path):
    """Use the shared recording key or the original ID in the local review."""
    decisions = {}
    if path is None or not path.exists():
        return decisions
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            sport = row["reviewed_sport"].strip()
            if not sport:
                continue
            source = {"John":"dad", "Susan":"mom"}[row["person"]]
            token = row.get("recording_key")
            if token is None and row.get("recording_id"):
                token = recording_key(row["recording_id"])
            key = (source, token, row["date"], row["recorded_sport"])
            if not re.fullmatch("[0-9a-f]{16}", token or "") or key in decisions or sport not in {*KINDS, "Ride", "Kayaking", "Other", "Elliptical"}:
                raise ValueError(f"Check the activity review for {row['date']}")
            decisions[key] = sport
    return decisions


def category(sport):
    return "Cycling" if sport.endswith("Ride") else KINDS.get(sport, "Other")


def recording(source, path, entry, points, reviewed_sport=None):
    sport = reviewed_sport or entry["sport"]
    if reviewed_sport == "Elliptical" and entry["loaded"]:
        raise ValueError("Review the media before excluding this indoor recording")
    if sport.startswith("Virtual") or sport == "Elliptical" or len(points) < 2:
        return None
    kind = category(sport)
    distance = [0.]
    for a,b in zip(points, points[1:]):
        distance.append(distance[-1] + dist(a,b))
    length = distance[-1]
    if length < 1:
        return None
    samples = []
    for i in range(97):
        target = length*(i/96)
        n = max(1, bisect_left(distance, target))
        f = (target-distance[n-1]) / (distance[n]-distance[n-1] or 1)
        samples.append([a+f*(b-a) for a,b in zip(points[n-1][:2], points[n][:2])])
    day = dt.date.fromisoformat(entry["date"])
    videos = entry.get("videos",0)
    name, note = entry.get("name",""), entry.get("description","")
    words = (name + " " + note).lower()
    tags = set()
    if source == "mom" and kind == "Cycling" and re.search(r"\bpatrol(?:ling|led|ler|lers|s)?\b", words):
        tags.add("patrol")
    if kind == "Cycling" and re.search(r"\baround (?:the )?(?:san diego )?bay\b",words):
        if any(32.61 < x < 32.69 and -117.18 < y < -117.128 for x,y in samples):
            tags.add("bay")
    if kind == "Hiking" and dist(samples[48],(32.83,-117.056)) < 40000 and any(dist(p,(32.83,-117.056)) < 3200 for p in samples):
        tags.add("mission")
    if re.search(r"\bhost(?:ing|s)?\b",words):
        tags.add("hosting")
    if source == "dad" and kind == "Cycling" and dt.date(2020,3,30) <= day <= dt.date(2020,9,20):
        if re.search(r"\bmitoc\b|last human cycling",words):
            tags.add("mitoc")
    original = category(entry["sport"])
    return Recording(source, path, day, kind, name, note, length, samples,
                     entry["loaded"]-videos, videos, tags,
                     previous_kind=original if original != kind else "")


def correct_ski_rides(rows):
    """Some ski days were saved as rides. Require both a ski title and independent GPS evidence."""
    downhill = defaultdict(list)
    for r in rows:
        if r.kind == "Downhill":
            downhill[r.day].append(r)
    for r in rows:
        if r.previous_kind or r.kind != "Cycling" or not re.search(r"\bski(?:ing)?\b", r.name, re.I):
            continue
        if re.search(r"\b(?:bik\w*|cycl\w*|ride|riding|mtb|nordic|xc|cross.country|backcountry)\b", r.name, re.I):
            continue
        # Skiers can take different lifts and laps. This checks the ski area,
        # leaving the stricter, ordered comparison in pair() to decide duplicates.
        for ski in downhill[r.day]:
            if ski.source == r.source:
                continue
            hits = sum(any(dist(p,q) <= 250 for q in ski.points) for p in r.points)
            if hits >= .7 * len(r.points):
                r.previous_kind, r.kind = r.kind, "Downhill"
                r.tags.difference_update(("bay", "mitoc", "patrol"))
                break


def follows(samples, path, start_offset):
    """Compare samples with the actual line, in travel order, allowing a delayed start."""
    along = [0.]
    for a,b in zip(path,path[1:]):
        along.append(along[-1]+dist(a,b))
    hits = 0
    for i,p in enumerate(samples):
        # Ignore at most 5% at the end where the devices started or stopped
        # apart. The opposite endpoint has already been checked.
        if (i if start_offset else len(samples)-1-i) < .05*(len(samples)-1):
            continue
        fraction = i/(len(samples)-1)
        left = max(1,bisect_left(along,(fraction-.05)*along[-1]))
        right = min(len(path),bisect_left(along,(fraction+.05)*along[-1])+1)
        scale = math.cos(math.radians(p[0]))
        for j in range(left,right):
            a,b = path[j-1],path[j]
            x,y = a[0]-p[0],(a[1]-p[1])*scale
            dx,dy = b[0]-a[0],(b[1]-a[1])*scale
            f = min(1,max(0,-(x*dx+y*dy)/(dx*dx+dy*dy or 1)))
            if math.hypot(x+f*dx,y+f*dy)*111195 <= 30:
                hits += 1
                break
    return hits >= .97*(len(samples)-math.ceil(.05*(len(samples)-1)))


def same_ride(a,b,check_offset=False):
    """A conservative shape test. Reversed loops and repeats stay separate."""
    if a.source == b.source or a.kind != b.kind or a.day != b.day:
        return False
    length = max(a.length,b.length)
    if min(a.length,b.length) < .89*length:
        return False
    # Compare in ride order, tolerating small differences in device starts.
    tolerance = min(300, max(45, length*.012))
    ends = [dist(a.points[i],b.points[i]) for i in (0,-1)]
    def close(p,q):
        return sum(min(dist(x,y) for y in q[max(0,i-2):i+3]) < tolerance
                   for i,x in enumerate(p)) >= .92*len(p)
    if max(ends) <= tolerance*2 and close(a.points,b.points) and close(b.points,a.points):
        return True
    # A late start can put equal-distance samples hundreds of metres apart.
    # Check both full lines only for nearly equal rides with a shared endpoint.
    if (not check_offset or a.kind != "Cycling" or {a.source,b.source} != {"mom","dad"} or
            min(a.length,b.length) < .96*length or min(ends)>50 or max(ends)>min(600,.06*length)):
        return False
    try:
        start_offset = ends[0] > ends[1]
        return (follows(a.points,header(b.path)[1],start_offset) and
                follows(b.points,header(a.path)[1],start_offset))
    except (OSError,ValueError,EOFError,IndexError,TypeError):
        return False


def pair(rows):
    buckets = defaultdict(list)
    for r in rows:
        buckets[r.day,r.kind].append(r)
    for records in buckets.values():
        # Never broaden the match if either person has another candidate.
        if len(records)==2 and same_ride(*records,check_offset=True):
            yield sorted(records,key=lambda r:-r.length)
            continue
        matches = [[b for b in records if same_ride(a,b)] for a in records]
        for i,row in enumerate(records):
            if len(matches[i]) == 1:
                partner = matches[i][0]
                if len(matches[records.index(partner)]) == 1:
                    if row.source == "mom":
                        yield sorted([row,partner],key=lambda r:-r.length)
                    continue
            yield [row]


def _preview_tracks(root):
    path = root/"Preview.html"
    if not path.is_file() or path.is_symlink():
        return
    marker = '<script id="tripFeed" type="application/json">'
    _,found,data = path.read_text(encoding="utf-8").partition(marker)
    if not found:
        return
    for trip in json.loads(data.split("</script>",1)[0]):
        for kind,points in zip(trip["routeKinds"],trip["tracks"]):
            yield kind,points,trip["title"],()


def watch_recordings(root, rules, originals=None, plans=()):
    """The staged commands pass the current import, even before a preview is built."""
    for kind,points,name,media in (_preview_tracks(root) if originals is None else originals):
        if not points or not points[0][3]:
            continue
        if kind == "Biking":  # Older Preview.html files
            kind = "Cycling"
        start = dt.datetime.fromtimestamp(points[0][3]/1000,dt.timezone.utc)
        entry = dict(date=start.date().isoformat(),sport="Ride" if kind=="Cycling" else "Hike",
                     name=name,loaded=len(media),videos=sum(bool(m.get("video")) for m in media))
        r = recording("watch",root,entry,points)
        if not r:
            continue
        area,_,_ = cluster.match_outing(r,rules,plans,r.day,start.timestamp())
        zone = area["zone"] if area else dt.timezone.utc
        yield replace(r,day=start.astimezone(zone).date(),kind=kind,watch=points,local_media=tuple(media))


def attach_watch(outings, watches, rows=None):
    """A watch track can improve one primary path. Never add a second copy to an album."""
    by_day = defaultdict(list)
    for outing in outings:
        by_day[outing[0].day].append(outing[0])
    candidates = []
    for w in watches:
        matches = [r for r in by_day[w.day] if
                   same_ride(w,replace(r,kind=w.kind) if r.kind=="Other" else r)]
        candidates.append((w,matches))
    uses = Counter(r.number for _,matches in candidates for r in matches)
    used = added = 0
    owners = {o[0].number:o for o in outings}
    for w,matches in candidates:
        if len(matches) == 1 and uses[matches[0].number] == 1:
            r = matches[0]
            r.watch = w.watch
            r.kind = w.kind
            r.length = w.length
            r.points = w.points
            used += 1
            if rows is not None and w.local_media:
                w.number = len(rows)
                rows.append(w)
                owners[r.number].append(w)
        elif rows is not None and not by_day[w.day]:
            # A date with no download is safe to add. Leave possible same-day
            # duplicates in the permanent library for the family to review.
            w.number = len(rows)
            rows.append(w)
            outings.append([w])
            added += 1
    return used,len(candidates)-used-added


def arrange(outings, rules, plans):
    # Recurring places span years. A named trip can cross regions, borders and sports.
    named = {}
    stops = []
    for outing in outings:
        r = outing[0]
        rule,_,plan = cluster.match_outing(r,rules,plans,r.day)
        if rule and rule["layout"] == "seasonal":
            name = rule["name"]
            group = named.setdefault(name,dict(title=name,section="place",region=cluster.REGIONS.get(name,name),rule=rule,items=[]))
        elif plan:
            group = named.setdefault(cluster.album_key(plan),dict(title=plan["title"],section=plan["section"],
                                        region=plan["region"],destination=plan.get("destination",""),items=[]))
        else:
            for group in reversed(stops):
                last = group["items"][-1][0]
                if ((r.day-last.day).days <= 3 and
                    (dist(r.points[0],last.points[-1]) <= 15000 or
                     dist(r.at_fraction(.5),last.at_fraction(.5)) <= 45000)):
                    break
            else:
                name = (rule and rule["name"]) or cluster.town(r) or "Unplaced stop"
                group = dict(title=name,section="review",region=cluster.REGIONS.get(name,name),items=[])
                stops.append(group)
        group["items"].append(outing)
    for g in [*named.values(),*stops]:
        g["items"].sort(key=lambda o:o[0].day)
        yield g


def totals(items):
    return dict(routes=len(items), days=len({o[0].day for o in items}),
                photos=sum(r.photos for o in items for r in o),
                videos=sum(r.videos for o in items for r in o),
                miles=round(sum(o[0].length for o in items)/MILE,1))


def cover(items):
    return next(("cover/"+str(r.number) for o in reversed(items) for r in o if r.photos), "")


def chapter(g, uid, stories, albums):
    items = g["items"]
    first, last = items[0][0], items[-1][0]
    by_kind = Counter(o[0].kind for o in items)
    title = g["title"]
    story = stories.get(title,{})
    summary = dict(section=g["section"],intro=story.get("intro",""),stories=[],parts=[],
                   kinds=list(by_kind), **totals(items))
    def add(part, label, group):
        albums[part] = (uid,label,group)
        return dict(id=part,title=label,cover=cover(group),**totals(group))
    if title == "Cycling Across America":
        rides = [[r] for o in items for r in o if r.source == "dad" and r.kind == "Cycling"]
        if rides:
            summary["ride"] = add(uid+"-ride",f"{title} · John’s ride",rides)
    if g["section"] == "place":
        for card in story.get("stories",[]):
            subset = [o for o in items if any(card["key"] in r.tags for r in o)]
            block = dict(card)
            if subset:
                block.update(add(uid+"-"+card["key"],card["title"],subset))
            summary["stories"].append(block)
        parts = defaultdict(list)
        original = defaultdict(set)
        for o in items:
            sport = o[0].kind
            season, year = cluster.season(o[0].day,g["rule"])
            parts[year,season,sport].append(o)
            for r in o:
                original[year,season,r.previous_kind or sport].add((year,season,sport))
        # Keep old numeric slots even when a correction creates a new album.
        # Redirect an empty slot only if all its outings moved together.
        def legacy_order(key):
            year,season,sport = key
            return year,season,"Biking" if sport == "Cycling" else sport
        slots = sorted(original, key=legacy_order, reverse=True)
        slots.extend(sorted(parts.keys() - original.keys(), key=legacy_order, reverse=True))
        ids = {key:f"{uid}-{n}" for n,key in enumerate(slots)}
        for key in sorted(parts, key=legacy_order, reverse=True):
            year,season,sport = key
            label = f"{title} · {sport}"
            block = add(ids[key],label,parts[key])
            block.update(year=year,season=season,sport=sport)
            for old,targets in original.items():
                if old not in parts and targets == {key}:
                    block.setdefault("aliases",[]).append(dict(id=ids[old],sport=old[2]))
            summary["parts"].append(block)
    else:
        add(uid,title,items)
    representative = items[len(items)//2][0]
    return dict(id=uid,title=title,date=first.day.isoformat(),lastDay=last.day.isoformat(),
                region=g["region"],destination=g.get("destination",""),kind=by_kind.most_common(1)[0][0],cover=cover(items),
                tracks=[representative.points],summary=summary)


def catalog(root, sessions, originals=None, *, review_path=None, starts=None):
    decisions = activity_review(review_path)
    if review_path is None and root == LIBRARY:
        # The shared list is authoritative. Local notes may add decisions for new entries.
        decisions = activity_review(SRC.parent/"data/development/activity-review.csv")
        decisions.update(activity_review(SRC.parent/"data/activity-corrections.csv"))
    plans, rules = list(cluster.adventures(root)), list(cluster.places(root))
    stories = json.loads((SRC.parent/"data/stories.json").read_bytes())
    if (root/"Stories.json").is_file():
        stories.update(json.loads((root/"Stories.json").read_bytes()))
    rows, albums, skipped = [], {}, Counter()
    for source,folder in sessions:
        for path in sorted(folder.glob("*.route")):
            if path.is_symlink() or not path.is_file():
                continue
            reviewed = None
            try:
                entry,points = header(path, starts[source] if starts is not None else None)
                key = (source, recording_key(entry.get("id","")), entry["date"], entry["sport"])
                reviewed = decisions.get(key)
                row = recording(source,path,entry,points,reviewed)
            except (OSError,ValueError,KeyError,EOFError,IndexError,TypeError):
                if reviewed:
                    raise
                skipped["unreadable"] += 1
                continue
            if reviewed:
                skipped["reviewed"] += 1
            if row:
                rows.append(row)
            else:
                skipped["excluded"] += 1
    rows.sort(key=lambda r:r.day)
    for n,r in enumerate(rows):
        r.number = n
    correct_ski_rides(rows)
    outings = list(pair(rows))
    skipped["downloaded"] = len(rows)
    skipped["paired"] = len(rows)-len(outings)
    n = len(outings)
    skipped["watch_used"],skipped["watch_review"] = attach_watch(
        outings,watch_recordings(root,rules,originals,plans),rows)
    skipped["watch_added"] = len(outings)-n
    outings.sort(key=lambda o:o[0].day)
    groups = sorted(arrange(outings,rules,plans),key=lambda g:g["items"][-1][0].day,reverse=True)
    feed = [chapter(g,"c"+str(n),stories,albums) for n,g in enumerate(groups)]
    return feed,albums,rows,skipped
