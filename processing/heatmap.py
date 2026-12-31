"""Per-outing coverage for the offline map. The browser unions cells by local day."""
from bisect import bisect_left
import hashlib
import json
import math

from .tracks import load_track
from strava_sync import write

CELL = 25  # metres


def layer(t):
    return "Hike & walk" if t.discipline in ("Walking", "Hiking") else t.discipline


def coverage(legs, center, alpine):
    """Return visited cells, plus cells seen only on sustained uphill sections."""
    lat, lon = center
    unit = 111195 / CELL
    east = unit * math.cos(math.radians(lat))
    main, climbing = set(), set()
    for leg in legs:
        pts = [(((p[1]-lon+180)%360-180)*east, (lat-p[0])*unit, p[2], p[3]) for p in leg]
        lengths = [0.]
        for a, b in zip(pts, pts[1:]):
            lengths.append(lengths[-1]+math.hypot(a[0]-b[0], a[1]-b[1])*CELL)
        for i, (a,b) in enumerate(zip(pts, pts[1:])):
            if lengths[i+1]-lengths[i] > 250:
                continue
            if a[3] is not None and b[3] is not None and abs(b[3]-a[3])>120:
                continue
            target = main
            if alpine:
                # Estimate uphill travel over about 80 m. Local altitude noise
                # and flat run-outs should not erase an entire downhill trail.
                lo = max(0, bisect_left(lengths,lengths[i]-40)-1)
                hi = min(len(pts)-1, bisect_left(lengths,lengths[i+1]+40))
                z0,z1 = pts[lo][2],pts[hi][2]
                if z0 is not None and z1 is not None and z1-z0>max(3,(lengths[hi]-lengths[lo])*.055):
                    target=climbing
            dx,dy=b[0]-a[0],b[1]-a[1]
            steps=max(1,math.ceil(max(abs(dx),abs(dy))*2))
            for j in range(steps+1):
                target.add((round(a[0]+dx*j/steps),round(a[1]+dy*j/steps)))
    return {"cells":sorted(main), "uphill":sorted(climbing-main)}


def outing(t, center, cache_dir):
    """Cache by source recording and grid origin, independent of visit assignments."""
    alpine = layer(t)=="Downhill"
    path = None
    data = None
    if cache_dir:
        ident = json.dumps([t.digest,center,alpine,CELL,1])
        path = cache_dir/(hashlib.sha256(ident.encode()).hexdigest()+".json")
        if path.exists():
            try:
                data=json.loads(path.read_bytes())
            except (OSError,ValueError):
                pass
    if data is None:
        raw=t
        if hasattr(t,"original"):
            p,zone=t.original
            raw=load_track(p,t.file,t.meta,zone)
        data=coverage(raw.legs,center,alpine)
        if path:
            write(path,json.dumps(data,separators=(",",":")).encode())
    return dict(data,day=t.meta["localday"],sport=layer(t))


def counts(visits):
    """Use the same days and activity filters as the HTML."""
    stats={}
    for v in visits:
        if v["layout"]!="seasonal":
            continue
        for t in v["tracks"]:
            key=(v["name"],v["season"],v["period"],layer(t))
            row=stats.setdefault(key,[0,set()])
            row[0]+=1
            row[1].add(t.meta["localday"])
    return [(*key,n,len(days)) for key,(n,days) in sorted(stats.items())]
