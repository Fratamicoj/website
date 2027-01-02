"""Organize deduplicated GPS outings into visits and destinations, offline."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import datetime as dt
from functools import lru_cache
from hashlib import sha256
import importlib.util
import math
from pathlib import Path
import os
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .tracks import dist, UTC

FIELDS = ("place","latitude","longitude","radius_km","timezone","layout","winter_from","summer_from","gap_days")
LAYOUTS = {"trip","seasonal","local","archive"}
REGIONS = {"Mammoth Lakes":"California", "San Diego":"California",
           "Washington DC":"D.C. · Maryland · Virginia"}


def key(text):
    return sha256(text.encode()).hexdigest()[:16]


def places(root):
    """Overlapping circles prefer the closest center relative to its radius."""
    with (root/"Places.csv").open(encoding="utf-8-sig",newline="") as f:
        for n,row in enumerate(csv.DictReader(f),2):
            if not any(row.values()):
                continue
            try:
                name = row["place"].strip()
                center = (float(row["latitude"]),float(row["longitude"]))
                radius = float(row["radius_km"])
                tz = ZoneInfo(row["timezone"]) if row.get("timezone") else UTC
                layout = (row.get("layout") or "trip").strip().lower()
                winter = int(row.get("winter_from") or (11 if center[0]>=0 else 5))
                summer = int(row.get("summer_from") or (5 if center[0]>=0 else 11))
                gap = int(row.get("gap_days") or 3)
                if not (name and abs(center[0])<=90 and abs(center[1])<=180 and 0<radius<=2000
                        and 1<=summer<=12 and 1<=winter<=12 and winter!=summer
                        and gap>=0 and layout in LAYOUTS):
                    raise ValueError("Check name, coordinates, radius, months, gap and layout")
                yield dict(name=name,center=center,radius=radius*1000,zone=tz,
                           layout=layout,winter=winter,summer=summer,gap=gap)
            except (KeyError,ValueError,TypeError,ZoneInfoNotFoundError) as e:
                raise ValueError(f"Places.csv row {n} is invalid. {e}") from e


def nearest_rule(t,rules):
    sample = [t.at_fraction(f/8) for f in range(9)]
    def score(rule):
        return sorted(dist(p,rule["center"]) for p in sample)[4]/rule["radius"]
    best = min(rules,key=score,default=None)
    return best if best and score(best)<=1 else None


@lru_cache(maxsize=1)
def city_index():
    """Optional GeoNames city list from reverse_geocoder. No network lookups."""
    db=defaultdict(list)
    src = os.getenv("JOURNAL_CITIES")
    module = importlib.util.find_spec("reverse_geocoder")
    if not src and module and module.origin:
        src = Path(module.origin).with_name("rg_cities1000.csv")
    if not src:
        src = next(Path("/opt/anaconda3/lib").glob("python*/site-packages/reverse_geocoder/rg_cities1000.csv"),None)
    if src and Path(src).is_file():
        with Path(src).open(encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                x,y = float(r["lat"]),float(r["lon"])
                db[math.floor(x),math.floor(y)].append(((x,y),r["name"]))
    return db


def town(t):
    p=t.at_fraction(.5)
    x,y=map(math.floor,p)
    db=city_index()
    nearest=min(((dist(p,c),name) for i in range(x-1,x+2) for j in range(y-2,y+3)
                 for c,name in db.get((i,(j+180)%360-180),())),default=(math.inf,None))
    return nearest[1] if nearest[0]<=40000 else None


def season(date,rule):
    """Name the season by its starting year, including cross-year winters."""
    a,b=rule["winter"],rule["summer"]
    winter = (date.month-a)%12 < (b-a)%12
    first,after=(a,b) if winter else (b,a)
    year = date.year - int(date.month<first)
    label = str(year)
    if first>after and after>1:
        label += f"–{(year+1)%100:02d}"
    return ("Winter" if winter else "Summer"),label


def date_of(t,rule):
    if t.start is None:
        return None
    return dt.datetime.fromtimestamp(t.start,rule["zone"] if rule else UTC).date()


@lru_cache(maxsize=1)
def adventure_titles():
    """Keep an editorial name specific to one visit, even for repeat destinations."""
    path = Path(__file__).resolve().parents[1] / "data/adventure-titles.csv"
    names = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["month"], row["original"]
            if key in names or not row["title"].strip():
                raise ValueError(f"Check the adventure title for {key}")
            names[key] = row["title"].strip()
    return names


def adventure_title(name, start):
    return adventure_titles().get((start.strftime("%Y-%m"), name), name)


def journeys(root):
    with (root/"Journeys.csv").open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            if not any(row.values()):
                continue
            locations={n.strip().casefold() for n in row["places"].split("|") if n.strip()}
            start=dt.date.fromisoformat(row["from"])
            end=dt.date.fromisoformat(row["through"])
            if not locations or not row["trip"].strip() or end<start:
                raise ValueError("Check trip, dates and places in Journeys.csv")
            yield (adventure_title(row["trip"].strip(),start),start,end,locations)


def adventures(root):
    """An optional, ordered list of date AND area rules for named adventures."""
    path = root / "Adventures.csv"
    if not path.exists():
        return
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for n, row in enumerate(csv.DictReader(stream), 2):
            if not any(row.values()):
                continue
            try:
                name = row["title"].strip()
                begin, end = (dt.date.fromisoformat(row[k].strip()) for k in ("from", "through"))
                center = float(row["latitude"]), float(row["longitude"])
                radius = float(row["radius_km"])
                section = row["section"].strip()
                pin = (row.get("map_pin") or "").strip()
                if pin:
                    lat,lon = map(float,pin.split())
                    if not (-90 <= lat <= 90 and -180 <= lon <= 180 and (row.get("region") or "").strip()):
                        raise ValueError("A map pin needs latitude, longitude and region")
                    pin = (round(lat,1),round(lon,1))
                if not (name and begin <= end and abs(center[0]) <= 90 and abs(center[1]) <= 180
                        and 0 < radius <= 20040 and section in ("feature","trip","note")):
                    raise ValueError("Check title, dates, coordinates, radius and section")
                yield dict(title=adventure_title(name, begin), begin=begin, end=end, center=center, radius=radius*1000,
                           section=section, region=(row.get("region") or "").strip(),
                           destination=(row.get("destination") or "").strip(),pin=pin or None)
            except (KeyError, ValueError, TypeError, AttributeError) as e:
                raise ValueError(f"Adventures.csv row {n} is invalid. {e}") from e


def adventure(day, point, plans):
    return next((p for p in plans if p["begin"] <= day <= p["end"]
                 and dist(point,p["center"]) <= p["radius"]), None)


def album_key(plan):
    """A destination links visits for the map. Keep each dated album intact."""
    if plan.get("destination"):
        return (plan["title"],plan["begin"].isoformat(),plan["destination"])
    return plan["title"]


def named_id(name, start="", destination=""):
    identity = "named:"+name
    if destination:
        identity += "\0"+start+"\0"+destination
    return "visit-"+key(identity)


def visits(groups,rules,itineraries=(),plans=()):
    """Explicit trip names win. Group by location and dates across sports."""
    named=defaultdict(list)
    buckets=[]
    active=[]
    for group in sorted(groups,key=lambda g:g[0].start or 0):
        t=group[0]
        rule=nearest_rule(t,rules)
        day=date_of(t,rule)
        t.meta["localday"]=day.isoformat() if day else ""
        explicit=next((r.meta["trip"] for r in group if r.meta.get("trip")),None)
        t.meta.pop("destination",None)
        t.meta.pop("visit_from",None)
        t.meta.pop("trip_region",None)
        if rule:
            t.meta["stop"]=rule["name"]
            t.meta["center"]=rule["center"]
        if not explicit and day and plans and (not rule or rule["layout"]!="seasonal"):
            plan=adventure(day,t.at_fraction(.5),plans)
            if plan:
                explicit=album_key(plan)
                t.meta["trip_region"]=plan["region"]
                if plan.get("destination"):
                    t.meta.update(destination=plan["destination"],visit_from=plan["begin"].isoformat())
        if not explicit and day and rule:
            explicit=next((n for n,start,end,locations in itineraries
                           if start<=day<=end and rule["name"].casefold() in locations),None)
        if explicit:
            named[explicit].append((t,rule,day))
            continue
        bucket=None
        if day:
            active=[b for b in active if t.start-b[-1][0].start<=(2+(b[-1][1]["gap"] if b[-1][1] else 3))*86400]
            for candidate in reversed(active):
                last,previous,lastday=candidate[-1]
                if rule!=previous or (day-lastday).days>(rule["gap"] if rule else 3):
                    continue
                if rule:
                    if rule["layout"]=="local" and day!=lastday:
                        continue
                else:
                    near=dist(t.at_fraction(.5),last.at_fraction(.5))<=45000
                    onward=dist(last.points[-1],t.points[0])<=15000
                    if not near and not onward:
                        continue
                    if not onward and (day-candidate[0][2]).days>14:
                        continue
                bucket=candidate
                break
        if bucket is None:
            bucket=[]
            buckets.append(bucket)
            if day:
                active.append(bucket)
        bucket.append((t,rule,day))
    for name,items in named.items():
        yield name[0] if isinstance(name,tuple) else name,items
    for items in buckets:
        yield None,items


def propose(groups,rules,itineraries=(),plans=()):
    result=[]
    for fixed,items in visits(groups,rules,itineraries,plans):
        tracks=[r[0] for r in items]
        t=tracks[0]
        rule=items[0][1] if all(r[1]==items[0][1] for r in items) else None
        dates=[r[2] for r in items if r[2]]
        first=min(dates).isoformat() if dates else ""
        last=max(dates).isoformat() if dates else ""
        layout=rule["layout"] if rule and not fixed else "trip"
        location=rule["name"] if rule else None
        label=fixed or location
        if not label:
            names=Counter(a.meta.get("region") or town(a) for a in tracks)
            names.pop(None,None)
            label=names.most_common(1)[0][0] if names else "Unnamed trip"
        title=label
        if not rule and not fixed and len(tracks)==1:
            title=t.meta.get("title") or t.meta.get("activityname") or label
        tag=year=""
        if layout=="seasonal" and dates:
            tag,year=season(min(dates),rule)
        # Explicit trip names are stable even if earlier recordings arrive.
        uid=(named_id(fixed,t.meta.get("visit_from",""),t.meta.get("destination",""))
             if fixed else "visit-"+key("gps:"+t.digest))
        if not dates and not fixed:
            layout="archive"
        kinds=Counter(a.kind for a in tracks)
        for a in tracks:
            a.meta.update(suggestion=title,cluster=uid,area=location or label,season=tag,period=year)
        result.append(dict(uid=uid,name=title,layout=layout,season=tag,period=year,
                           start=first,end=last,days=len(set(dates)),sports=dict(kinds),
                           km=sum(a.recorded_length for a in tracks)/1000,tracks=tracks,
                           basis="Manual" if fixed else ("Place rule" if rule else "GPS proximity")))
    return sorted(result,key=lambda v:v["start"],reverse=True)


def save_catalog(root,result,writer):
    writer(root/"Catalog/Visits.csv",
           ["place","layout","season","year","first_day","last_day","active_days","outings","sports",
            "gps_km","basis","album","primary_files"],
           ((v["name"],v["layout"],v["season"],v["period"],v["start"],v["end"],v["days"],
             len(v["tracks"]),", ".join(f"{n} {s}" for s,n in v["sports"].items()),round(v["km"],2),
             v["basis"],"family-"+v["uid"]," | ".join(t.file for t in v["tracks"])) for v in result))
    writer(root/"Catalog/GpsGroups.csv",["suggested_trip","first","last","outings","files"],
           ((v["name"],v["start"],v["end"],len(v["tracks"])," | ".join(t.file for t in v["tracks"]))
            for v in result if len(v["tracks"])>1))
