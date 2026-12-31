"""Propose trips from recorded locations and times, retaining manual overrides."""
from collections import defaultdict
import datetime as dt
from tracks import UTC,dist


def day(track):
    return dt.datetime.fromtimestamp(track.start,UTC).date().isoformat() if track.start else ""


def cell(track):
    p=track.points[0]
    return round(p[0]*10),round(p[1]*10)


def suggest(groups):
    recurring=defaultdict(set)
    for g in groups:
        if day(g[0]):
            recurring[cell(g[0])].add(day(g[0])[:7])
    sets=[]
    for group in groups:
        t=group[0]
        if not t.start or any(r.meta.get("trip") for r in group):
            continue
        regular=len(recurring[cell(t)])>=4
        bucket=None
        for b in reversed(sets):
            last=b[-1]
            gap=t.start-last.end
            if gap>72*3600 or t.kind!=last.kind:
                continue
            near=dist(t.points[0],last.points[0])<=35000
            connected=dist(t.points[0],last.points[-1])<=15000
            if not near and not connected:
                continue
            if day(t)!=day(last) and (regular or len(recurring[cell(last)])>=4) and near:
                continue
            if (t.start-b[0].start)>14*86400 and near and dist(t.points[0],b[0].points[0])<35000:
                continue
            bucket=b
            break
        if bucket is None:
            bucket=[]
            sets.append(bucket)
        bucket.append(t)
    proposals=[]
    for b in sets:
        if len(b)<2:
            continue
        first=b[0]
        label=first.meta.get("region") or {"Biking":"Rides","Running":"Runs","Hiking":"Hikes","Skiing":"Ski days"}.get(first.kind,"Outings")
        name=f"{label} · {day(first)}"
        uid="auto-"+first.id
        for t in b:
            t.meta["suggestion"]=name
            t.meta["cluster"]=uid
        proposals.append((name,day(first),day(b[-1]),len(b)," | ".join(t.file for t in b)))
    return proposals
