"""Index Garmin or Strava activity summaries independently of downloaded tracks."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

from .tracks import UTC, sport


def parse_date(value):
    value = value.strip()
    try:
        return dt.datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError:
        for pattern in ("%b %d, %Y, %I:%M:%S %p", "%b %d, %Y, %H:%M:%S", "%Y-%m-%d %H:%M:%S",
                        "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %I:%M:%S %p", "%m/%d/%Y"):
            try:
                return dt.datetime.strptime(value, pattern)
            except ValueError:
                pass
    return None


def records(path):
    raw=path.read_bytes()
    content=raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig", errors="replace")
    lines=content.splitlines(keepends=True)
    if not lines:
        return
    delimiter=max([",",";","\t"],key=lines[0].count)
    reader=csv.reader(lines,delimiter=delimiter)
    fields=[re.sub(r"[^0-9a-z]","",s.lower()) for s in next(reader)]
    for row in reader:
        result={}
        for name,v in zip(fields,row):
            if v.strip() and name:
                result.setdefault(name,v.strip())
        yield result


def place_hint(name, kind):
    # Only recognize a location from Garmin-style activity titles.
    suffix=r"(road cycling|cycling|gravel cycling|mountain biking|biking|hiking|walking|running|trail running|skiing|resort skiing|backcountry skiing|snowboarding|ride|run|hike)"
    stem=re.sub(r"\s+"+suffix+r"$","",name.strip(),flags=re.I)
    if stem==name.strip() or stem.lower() in ("morning","evening","afternoon","lunch","night","indoor","outdoor","virtual","early morning","a","my"):
        return ""
    return stem


def index(paths, warnings, *, scope=None):
    unique={}
    for p in paths:
        if p.suffix.lower()!=".csv" or p.name.lower() in ("trips.csv","captions.csv","media.csv"):
            continue
        owner,source=scope(p) if scope else ("","")
        count,invalid=0,0
        for row in records(p):
            day=parse_date(row.get("date") or row.get("activitydate") or row.get("starttime") or "")
            if not day:
                invalid+=1
                continue
            name=row.get("title") or row.get("activityname") or row.get("activitytype") or "Activity"
            kind=row.get("activitytype") or row.get("sport") or ""
            location=row.get("location") or place_hint(name,kind)
            # Distinguish uploads from separate people until GPS can confirm a match.
            who=row.get("person") or row.get("athlete") or ""
            data=dict(start=day.isoformat(), title=name, sport=kind, place=location, kind=sport(kind),
                      distance=row.get("distance",""), duration=row.get("time") or row.get("elapsedtime",""),
                      athlete=who, activity_id=row.get("activityid",""), file=row.get("filename",""))
            uid=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()[:16]
            if owner and source=="strava" and data["activity_id"]:
                # One activity may be present in several monthly exports with a newer title.
                uid=hashlib.sha256(f"{source}/{owner}/{data['activity_id']}".encode()).hexdigest()[:16]
                unique[uid]=dict(data,uid=uid,sources=[])
            entry=unique.setdefault(uid,dict(data,uid=uid,sources=[]))
            if p.name not in entry["sources"]:
                entry["sources"].append(p.name)
            count+=1
        if invalid:
            warnings.append((p.name,f"{invalid} CSV rows missing a supported date. Check column names and regional date format."))
    return sorted(unique.values(),key=lambda i:i["start"])


def time_groups(entries):
    """Tentative groups. No inferred GPS or shared-ride merges from summary rows."""
    areas=defaultdict(set)
    for entry in entries:
        if entry["place"]:
            areas[entry["place"].casefold()].add(entry["start"][:7])
    groups=[]
    for row in entries:
        place=row["place"]
        repeated=bool(place) and len(areas[place.casefold()])>=4
        day=dt.date.fromisoformat(row["start"][:10])
        current=groups[-1] if groups else None
        if current:
            previous=current["rows"][-1]
            gap=(day-dt.date.fromisoformat(previous["start"][:10])).days
            old=current["place"]
            if gap>2 or (place and old and place.casefold()!=old.casefold()) or (gap and (repeated or current["repeated"])):
                current=None
            elif (day-dt.date.fromisoformat(current["start"])).days>14:
                current=None
        if current is None:
            current=dict(start=day.isoformat(),place=place,repeated=repeated,rows=[])
            groups.append(current)
        current["rows"].append(row)
        current["end"]=day.isoformat()
        if not current["place"]:
            current["place"]=place
        current["repeated"] |= repeated
    for g in groups:
        g["status"]="Recurring area" if g["repeated"] else ("Place and dates" if g["place"] else "Dates only")
        g["sports"]=", ".join(sorted(set(r["sport"] or "Other" for r in g["rows"])))
    return groups


def annual(entries):
    totals=Counter(r["start"][:4] for r in entries)
    return sorted(totals.items(),reverse=True)


def save(root, entries, groups, writer):
    writer(root/"Catalog/History.csv",
           ["id","start","activity","type","distance_as_exported","duration","place_hint","person","inputs"],
           ((r["uid"],r["start"],r["title"],r["sport"],r["distance"],r["duration"],r["place"],r["athlete"],
             " | ".join(r["sources"])) for r in entries))
    writer(root/"Catalog/DateGroups.csv",["from","through","place_hint","activities","sports","basis","history_ids"],
           ((g["start"],g["end"],g["place"],len(g["rows"]),g["sports"],g["status"],
             ",".join(r["uid"] for r in g["rows"])) for g in groups))



def match_recordings(entries, groups):
    """Keep catalog rows independent. Link to GPS only on a unique, high-confidence match."""
    bytime=defaultdict(set)
    byfile=defaultdict(set)
    for i,g in enumerate(groups):
        for t in g:
            byfile[Path(t.file).name].add(i)
            if t.start:
                # Garmin CSV often uses wall clock time without an offset.
                bytime[int(t.start)//60 % 15].add(i)
    for r in entries:
        candidates=byfile.get(Path(r["file"]).name,set()) if r["file"] else set()
        if len(candidates)==1:
            reason="Filename"
        else:
            candidates=set()
            date=dt.datetime.fromisoformat(r["start"])
            moment=date.replace(tzinfo=date.tzinfo or UTC).timestamp()
            duration=None
            if re.fullmatch(r"\d+:\d\d:\d\d(?:\.\d+)?",r["duration"]):
                h,m,s=r["duration"].split(":")
                duration=int(h)*3600+int(m)*60+float(s)
            length=re.sub(r"[^\d.]","",r["distance"].replace(",",""))
            values=[]
            if re.fullmatch(r"\d+(?:\.\d+)?",length):
                values=[float(length)*scale for scale in (1000,1609.344) if float(length)>0]
            minute=int(moment)//60
            for i in set.union(*(bytime[(minute+d)%15] for d in (-1,0,1))):
                for t in groups[i]:
                    if not t.start:
                        continue
                    if r["kind"]!="Other" and t.kind!="Other" and r["kind"]!=t.kind:
                        continue
                    delta=moment-t.start
                    if abs(delta)>14*3600 or abs(delta-900*round(delta/900))>45:
                        continue
                    if date.tzinfo and abs(delta)>45:
                        continue
                    if values and min(abs(t.recorded_length-v) for v in values)>max(100,t.recorded_length*.06):
                        continue
                    if duration and abs(t.end-t.start-duration)>max(120,duration*.2):
                        continue
                    if not values and (not duration or abs(delta)>45):
                        continue
                    candidates.add(i)
            reason="Time and summary"
        if len(candidates)==1:
            item=groups[next(iter(candidates))][0]
            item.meta.setdefault("activityname",r["title"])
            if r["place"]:
                item.meta.setdefault("region",r["place"])
            if item.kind=="Other":
                item.kind=r["kind"]
            yield (r["uid"],r["title"],item.file,reason)
        else:
            yield (r["uid"],r["title"],"","Review" if candidates else "Awaiting GPS")
