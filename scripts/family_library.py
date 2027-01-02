#!/usr/bin/env python3
"""Build a local travel library from folders of recordings and media, with no API login."""
from __future__ import annotations

import argparse
from functools import lru_cache
import csv
import datetime as dt
from bisect import bisect_left, bisect_right
import fcntl
import hashlib
import html
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote
import xml.etree.ElementTree as ET
import zipfile
from zoneinfo import ZoneInfo

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from strava_sync import feed_html, write
from processing import cluster, destinations, heatmap, history, project_notes
from processing.tracks import EXT, UTC, Track, compare, discipline, dist, load_track, when

HERE = Path(__file__).resolve().parents[1]
DEFAULT = HERE.parent / "TravelLibrary"
VIDEOS = {".mov", ".mp4", ".webm", ".m4v"}
PICTURES = {".jpg", ".jpeg", ".heic", ".heif", ".png", ".webp", ".avif", ".tif", ".tiff"}
MEDIA = PICTURES | VIDEOS
SIDECARS = {".txt", ".xmp"}
TABLES = {"activities.csv", "media.csv", "captions.csv", "trips.csv"}
MAX_FILE = 1024 * 1024 * 1024


def key(s):
    return re.sub("[^a-z0-9]", "", (s or "").lower())


def rows(data):
    for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig", errors="replace"))):
        yield {key(k): v.strip() for k,v in row.items() if k and isinstance(v,str) and v.strip()}


def write_rows(path, columns, values):
    stream = io.StringIO(newline="")
    out = csv.writer(stream)
    out.writerow(columns)
    for row in values:
        out.writerow(["'"+v if isinstance(v,str) and v.startswith(("=", "+", "-", "@")) else v for v in row])
    write(path, stream.getvalue().encode("utf-8-sig"))


def digest_file(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()


def native(root, jobs=None):
    base = root/"Catalog"
    binary = base/"read-media"
    src = HERE/"processing"/"media.swift"
    if not binary.exists() or binary.stat().st_mtime < src.stat().st_mtime:
        subprocess.run(["/usr/bin/swiftc","-suppress-warnings","-module-cache-path",
                        str(base/"Modules"),str(src),"-o",str(binary)], check=True)
    args = [str(binary)] + (["--pick"] if jobs is None else [])
    return json.loads(subprocess.check_output(args,input=json.dumps(jobs).encode()))


def init(root):
    for name in ("Exports","Tracks","Media","Catalog","Catalog/Previews"):
        dest = root/name
        dest.mkdir(parents=True,exist_ok=True,mode=0o700)
        if dest.is_symlink():
            raise ValueError("Choose a physical library folder")
    for person in ("mom","dad"):
        for source in ("garmin","strava"):
            for folder in ("Tracks","Exports"):
                (root/folder/person/source).mkdir(parents=True,exist_ok=True,mode=0o700)
        (root/"Media"/person).mkdir(exist_ok=True,mode=0o700)
    for name, header in [("Trips.csv",["file","trip","title","region","person","kind","separate"]),
                         ("Captions.csv",["file","caption","track","taken_at","latitude","longitude","at"]),
                         ("Places.csv",cluster.FIELDS),
                         ("Adventures.csv",["title","from","through","latitude","longitude","radius_km","section","region","destination","map_pin"]),
                         ("Journeys.csv",["trip","from","through","places"])]:
        if not (root/name).exists():
            write_rows(root/name,header,[])
    for label, mode in [("AddFiles","--pick"), ("Refresh",""), ("ImportWatch","--watch"),
                        ("AddPostedPhotos","--posted")]:
        command = root/(label+".command")
        import shlex
        body = ('#!/bin/zsh\nset -e\ncd -- "${0:A:h}"\n' +
                shlex.quote(sys.executable)+" -B "+shlex.quote(str(HERE/"scripts/family_library.py"))+
                ' --root "$PWD" --open '+mode+'\n')
        write(command,body.encode())
        command.chmod(0o700)


def connect_local_data(root):
    """Create the ignored shortcut and seed a new library from the original watch files."""
    data = HERE / "data"
    local = data / "local"
    if not local.is_symlink() and not local.exists():
        local.symlink_to(os.path.relpath(root, data), target_is_directory=True)
    if local.resolve() != root.resolve():
        raise ValueError("data/local points to a different library. Check the shortcut before importing.")
    target = root / "Tracks" / "GarminActivities"
    if target.is_symlink():
        raise ValueError("Use a physical folder for the original Garmin files.")
    seed = data / "garmin"
    if not seed.exists():
        seed = HERE / "GarminActivities"
    for source in files(seed):
        if not EXT.search(source.name):
            continue
        dest = target / source.name
        if dest.exists():
            if dest.is_symlink() or digest_file(dest) != digest_file(source):
                raise ValueError("A Garmin original has a conflicting copy. Both were left unchanged.")
            continue
        with source.open("rb") as src:
            write(dest, src.read())


def put(root, src):
    category = ("Tracks" if EXT.search(src.name) or (src.suffix.lower()==".csv" and src.name.lower() not in ("captions.csv","media.csv")) else
                "Media" if src.suffix.lower() in MEDIA|SIDECARS or src.name.lower() in ("captions.csv","media.csv") else
                "Exports" if src.suffix.lower()==".zip" else None)
    if not category or not src.is_file():
        return False
    dest = root/category/src.name
    if dest.exists():
        checksum = digest_file(src)
        if src.samefile(dest) or checksum==digest_file(dest):
            return True
        suffix = "".join(src.suffixes)
        dest = dest.with_name(src.name[:-len(suffix)]+"-"+checksum[:12]+suffix)
        if dest.exists() and digest_file(dest)==checksum:
            return True
    with src.open("rb") as f, dest.open("xb") as out:
        shutil.copyfileobj(f,out)
    return True


def provenance(name):
    """Read the optional person and platform from a relative library path."""
    parts=[part.casefold() for part in Path(name).parts[:-1]]
    person=next((p for p in parts if p in ("mom","dad")),"")
    platform=next((p for p in parts if p in ("garmin","strava","garminactivities")),"")
    return person,("garmin" if platform=="garminactivities" else platform)


def unpack(archive, root, warnings):
    """Read only activity files, media and matching tables, including nested Garmin ZIPs."""
    limits = [0,0]
    owner,source=provenance(archive.relative_to(root))
    modified=archive.stat().st_mtime_ns
    def scan(z, depth=0, mode=""):
        members = z.infolist()
        paths = ["/"+m.filename.lower() for m in members]
        if any("/di_connect/" in name for name in paths):
            mode="garmin"
        elif any(n.endswith("/activities.csv") for n in paths):
            mode="strava"
        for item,name in zip(members,paths):
            if item.is_dir() or "__macosx" in name:
                continue
            sub = PurePosixPath(item.filename)
            if sub.is_absolute() or ".." in sub.parts or "\\" in item.filename or any(t.startswith(".") for t in sub.parts):
                continue
            if mode=="garmin" and not re.search(r"/di-connect-(?:fitness-)?uploaded-files/",name):
                continue
            suffix = sub.suffix.lower()
            if mode=="strava" and "/activities/" not in name and "/media/" not in name and sub.name.lower() not in TABLES:
                continue
            is_zip = suffix == ".zip" and depth<3
            is_track = EXT.search(sub.name)
            if not (is_zip or is_track or suffix in MEDIA|SIDECARS or sub.name.lower() in TABLES):
                continue
            if mode=="garmin" and not (is_zip or is_track):
                continue
            limits[0]+=item.file_size
            limits[1]+=1
            if limits[0]>40*MAX_FILE or limits[1]>100000:
                raise ValueError("archive exceeds extraction limits")
            if item.file_size>MAX_FILE*(4 if is_zip else 1):
                warnings.append((sub.name,"too large, add individually"))
                continue
            # Python 3.9's ZIP reader needs seekable() on nested archive streams.
            buffer = tempfile.TemporaryFile() if is_zip else tempfile.SpooledTemporaryFile(max_size=8*1024**2)
            with buffer as tmp, z.open(item) as stream:
                h=hashlib.sha256()
                for chunk in iter(lambda:stream.read(1024**2),b""):
                    tmp.write(chunk)
                    h.update(chunk)
                tmp.seek(0)
                if is_zip:
                    with zipfile.ZipFile(tmp) as child:
                        scan(child,depth+1)
                    continue
                category = "Tracks" if is_track or sub.name.lower()=="activities.csv" else "Media"
                target=root/category/"Imported"/owner/(source or mode)/h.hexdigest()[:16]/sub.name
                created = not target.exists()
                if created:
                    target.parent.mkdir(parents=True,exist_ok=True)
                    with target.open("xb") as out:
                        shutil.copyfileobj(tmp,out)
                # Hash directories do not encode which export is newer. Remember the
                # ZIP date only on the generated CSV, including exact re-exports.
                if sub.name.lower() in TABLES and (created or modified > target.stat().st_mtime_ns):
                    os.utime(target, ns=(modified,modified), follow_symlinks=False)
    with zipfile.ZipFile(archive) as z:
        scan(z)


def files(folder):
    return sorted(p for p in folder.rglob("*") if p.is_file() and not p.is_symlink()
                  and not any(q.startswith(".") for q in p.relative_to(folder).parts)
                  and folder.resolve() in p.resolve().parents)


def table_order(root, path):
    # Apply older exports first, then loose files and finally the family overrides.
    parts = path.relative_to(root).parts
    imported = len(parts) > 2 and parts[1] == "Imported"
    return (not imported, path.stat().st_mtime_ns if imported else 0, path)


def metadata_tables(root, paths):
    """Resolve export names inside their own person's library before joining."""
    byfile,media,ids={},{},{}
    index={}
    for path in paths:
        category="Tracks" if EXT.search(path.name) else "Media"
        if root/category not in path.parents:
            continue
        relative=path.relative_to(root/category).as_posix()
        person,source=provenance(relative)
        index.setdefault((category,path.name),[]).append((person,source,relative))

    def resolve(category,name,scope):
        if not scope:
            return name
        person,source=scope
        matches=[relative for owner,platform,relative in index.get((category,Path(name).name),[])
                 if (not person or person==owner) and (not source or source==platform)]
        if len(matches)==1:
            return matches[0]
        # Never silently fall back to a different family member's same-named file.
        return "" if person or source else Path(name).name

    # The user's tables, containing relative paths or filenames, take precedence.
    refs={}
    tables=sorted((f for f in paths if f.name.lower() in TABLES),key=lambda p:table_order(root,p))
    for p in tables+[root/"Trips.csv",root/"Captions.csv"]:
        scope=provenance(p.relative_to(root)) if p.parent!=root else None
        tracks=p.name.lower() in ("activities.csv","trips.csv")
        for row in rows(p.read_bytes()):
            name=row.get("file") or row.get("filename") or row.get("mediafilename") or row.get("path")
            if not name:
                continue
            name=resolve("Tracks" if tracks else "Media",name,scope)
            if not name:
                continue
            if tracks:
                byfile.setdefault(name,{}).update(row)
                if row.get("activityid"):
                    ids[scope,row["activityid"]]=name
                for ref in re.split(r"\s*[|;]\s*",row.get("media","")):
                    match=resolve("Media",ref,scope) if ref else ""
                    if match:
                        media.setdefault(match,{}).setdefault("track",name)
            else:
                if row.get("track") and scope:
                    row["track"]=resolve("Tracks",row["track"],scope) or "__unresolved_track__"
                media.setdefault(name,{}).update(row)
                if row.get("activityid"):
                    refs[name]=(scope,row["activityid"])
    for name,ref in refs.items():
        if ref in ids:
            media[name].setdefault("track",ids[ref])
    return byfile, media


def sidecar(p):
    values={}
    for ext in (".xmp",".XMP",".txt"):
        for f in (p.with_suffix(ext), Path(str(p)+ext)):
            if not f.is_file() or f.is_symlink() or f.stat().st_size>1024*1024:
                continue
            text=f.read_text("utf8",errors="replace").strip()
            if ext==".txt":
                values["caption"]=text
            elif "<!DOCTYPE" not in text.upper():
                try:
                    doc=ET.fromstring(text)
                    for e in doc.iter():
                        if e.tag.endswith("}description"):
                            values["caption"]=" ".join(e.itertext()).strip()
                        for k,v in e.attrib.items():
                            if k.split("}")[-1] in ("DateTimeOriginal","DateCreated","CreateDate"):
                                values["time"]=v
                except ET.ParseError:
                    pass
    return values


def get_media(root, paths, table, cache, warnings, *, merge_copies=True):
    records, jobs, pending = {}, [], []
    for p in paths:
        if p.suffix.lower() not in MEDIA:
            continue
        name=p.relative_to(root/"Media").as_posix()
        info=p.stat()
        identity=f"{info.st_size}:{info.st_mtime_ns}"
        previous=cache.get(name,{})
        same=previous.get("identity")==identity
        digest=previous["digest"] if same else digest_file(p)
        target=root/"Catalog/Previews"/(digest+".jpg")
        meta={"person":provenance(name)[0],**(previous.get("tags",{}) if same else {}), **sidecar(p),**table.get(p.name,{}),**table.get(name,{})}
        if merge_copies and digest in records:
            records[digest][-1].update(meta)
            continue
        video=p.suffix.lower() in VIDEOS
        records[digest if merge_copies else name]=[name,p,target,video,meta]
        if same and (video or target.exists()):
            continue
        jobs.append([str(p),str(target)])
        pending.append((name,identity,digest,meta))
    if jobs and sys.platform=="darwin":
        for start in range(0,len(jobs),100):
            try:
                batch = native(root,jobs[start:start+100])
            except (OSError,subprocess.CalledProcessError,ValueError):
                warnings.append(("Photos","Mac metadata reader unavailable. Use Captions.csv to place photos."))
                break
            for (name,identity,digest,meta),tags in zip(pending[start:],batch):
                if tags.get("warning"):
                    warnings.append((name,tags["warning"]))
                    continue
                cache[name]={"identity":identity,"digest":digest,"tags":tags}
                for k,v in tags.items():
                    meta.setdefault(k,v)
    return list(records.values())


def group_tracks(tracks, warnings):
    groups, exact, active = [], {}, []
    for t in sorted(tracks,key=lambda t:(t.start or 0,t.file)):
        separate=t.meta.get("separate","").lower() in ("1","yes","true")
        match=None if separate else exact.get(t.digest)
        active=[g for g in active if t.start is not None and g[0].start>=t.start-900]
        if not match and not separate and t.times:
            for group in active:
                other=group[0]
                if other.meta.get("separate","").lower() in ("1","yes","true"):
                    continue
                relation=compare(t,other)
                if relation=="duplicate":
                    match=group
                    break
                if relation:
                    warnings.append((t.file,"Kept both. Compare with "+other.file+" ("+relation+")."))
        if match:
            match.append(t)
        else:
            match=[t]
            groups.append(match)
            if t.times:
                active.append(match)
        if not separate:
            exact[t.digest]=match
    for g in groups:
        g.sort(key=lambda t:(t.recorded_count if t.times else 0,len(t.points),sum(p[2] is not None for p in t.points)),reverse=True)
        override=next((r.meta["kind"] for r in g if r.meta.get("kind")),None)
        if override:
            g[0].discipline=discipline(override)
        elif g[0].discipline in ("Skiing","Other"):
            g[0].discipline=next((r.discipline for r in g if r.discipline not in ("Other","Skiing")),g[0].discipline)
        if not override:
            for t in g:
                hint=discipline(Path(t.file).stem)
                if hint in ("Downhill","Cross-country","Snowshoe") and hint!=g[0].discipline:
                    warnings.append((t.file,f"Filename suggests {hint}. Recorded sport is {g[0].discipline}. Check kind in Trips.csv."))
    return groups


@lru_cache(maxsize=12)
def full_track(t):
    if not hasattr(t,"original"):
        return t
    p,zone=t.original
    return load_track(p,t.file,t.meta,zone)


def near_path(track, location):
    import math
    lat,lon=location
    if not hasattr(track,"bounds"):
        lats,lons=zip(*(p[:2] for p in track.points))
        track.bounds=min(lats),max(lats),min(lons),max(lons)
    s,n,w,e=track.bounds
    scale=max(.00001,math.cos(math.radians(lat)))
    if not s-.002<=lat<=n+.002 or (e-w<180 and not w-.002/scale<=lon<=e+.002/scale):
        return None
    track=full_track(track)
    choices=[]
    for i, p in enumerate(track.points):
        u,v=((p[1]-lon+180)%360-180)*scale, p[0]-lat
        if i not in track.breaks:
            dx,dy=u-x,v-y
            r=max(0,min(1,-(x*dx+y*dy)/(dx*dx+dy*dy or 1)))
            error=math.hypot(x+r*dx,y+r*dy)*111195
            if error<=180:
                choices.append((error,track.interpolate(i-1,i,r)[1]))
        x,y=u,v
    if not choices:
        return None
    error,at=min(choices)
    repeated=any(d<=error+20 and abs(at-f)>.06 for d,f in choices)
    return error,None if repeated else at


def coordinates(meta):
    gps=re.match(r"^([+-]\d+\.\d+)([+-]\d+\.\d+)",meta.get("gps",""))
    try:
        lat=float(meta.get("latitude",meta.get("lat",gps[1] if gps else "")))
        lon=float(meta.get("longitude",meta.get("lon",gps[2] if gps else "")))
        if abs(lat)<=90 and abs(lon)<=180:
            return lat,lon
    except (TypeError,ValueError):
        pass
    return None


def locate(meta, groups, zone):
    chosen=meta.get("track")
    force=None
    if not chosen and meta.get("person"):
        groups=[g for g in groups if any(not t.meta.get("person") or
                t.meta["person"].casefold()==meta["person"].casefold() for t in g)]
    if chosen:
        selected=[g for g in groups if any(t.file==chosen for t in g)]
        if not selected:
            selected=[g for g in groups if any(Path(t.file).name==Path(chosen).name for t in g)]
        if len(selected)!=1:
            return None,None,"Track reference missing or ambiguous"
        force=selected[0][0]
        groups=selected
        if "at" in meta:
            try:
                fraction=float(meta["at"])
                if 0<=fraction<=1:
                    return force,fraction,"Manual"
            except ValueError:
                pass
            return force,None,"Invalid manual position"
    location=coordinates(meta)
    stamp=when(meta.get("takenat") or meta.get("time") or meta.get("createdat"),zone)
    if not location and not stamp:
        return force,None,"No GPS or unambiguous capture time"
    results=[]
    for group in groups:
        t=group[0]
        if stamp and t.times and (stamp<t.start-120 or stamp>t.end+120):
            continue
        match=full_track(t).at_time(stamp) if stamp else None
        if match and (not location or dist(location,match[0])<=180):
            error=dist(location,match[0]) if location else 0
            results.append((error,t,match[1],"GPS + time" if location else "Time"))
        elif location:
            found=near_path(t,location)
            if found:
                error,at=found
                results.append((error+(200 if stamp and t.times else 400),t,at,"GPS" if at is not None else "Multiple passes"))
    results.sort(key=lambda result:result[0])
    if not results:
        return force,None,"No matching track"
    if len(results)>1 and results[1][0]-results[0][0]<40:
        return force,None,"Several possible activities"
    return results[0][1:]


def preview_leg(leg):
    # Keep full-resolution originals for matching. Limit points only in browser previews.
    stride=max(1,(len(leg)+1799)//1800)
    return [[round(p[0],6), round(p[1],6), p[2], round(p[3]*1000) if p[3] else None]
            for p in [*leg[:-1:stride], leg[-1]]]


def albums(groups, photos):
    collections={}
    for g in groups:
        t=g[0]
        extra={k:v for item in reversed(g) for k,v in item.meta.items()}
        kind=next((item.kind for item in g if item.kind!="Other"),"Other")
        if t.discipline in ("Downhill", "Cross-country", "Snowshoe", "Snowboarding"):
            kind=t.discipline
        title=extra.get("trip") or extra.get("suggestion")
        collections.setdefault(extra.get("cluster") or title or t.id,[]).append((t,extra,title,kind))
    output=[]
    for members in collections.values():
        kind=members[0][3] if len({m[3] for m in members})==1 else "Mixed"
        members.sort(key=lambda a:a[0].start or 0)
        first,extra,title,_=members[0]
        day=dt.datetime.fromtimestamp(first.start,UTC).date().isoformat() if first.start else ""
        uid=extra.get("cluster") or (hashlib.sha256((title+kind).encode()).hexdigest()[:16] if title else first.id)
        trip=dict(id="family-"+uid,title=title or extra.get("title") or extra.get("activityname") or first.title,
                  kind=kind,region=extra.get("trip_region") or extra.get("region") or cluster.REGIONS.get(title) or extra.get("area") or title or "",
                  season=extra.get("season",""),
                  date=extra.get("localday") or day,tracks=[],routeNames=[],routeKinds=[],media=[])
        trip["lastDay"]=members[-1][0].meta.get("localday") or trip["date"]
        trip["seasonal"]=bool(extra.get("season"))
        if extra.get("destination"):
            trip["destination"]=extra["destination"]
        total=sum(t.length for t,_,_,_ in members)
        offset=0
        for t,names,_,sport in members:
            start_index=len(trip["tracks"])
            name=names.get("title") or names.get("activityname")
            if not name and names.get("localday"):
                d=dt.date.fromisoformat(names["localday"])
                place=names.get("stop","")
                label=t.discipline if t.discipline!="Other" else ("Outing" if sport=="Other" else sport)
                name=" · ".join(p for p in (place if place not in (title or "") else "",label,d.strftime("%b %d").replace(" 0"," ")) if p)
            name=name or t.title
            for i,leg in enumerate(t.legs):
                trip["tracks"].append(preview_leg(leg))
                trip["routeKinds"].append(sport)
                trip["routeNames"].append(name if len(t.legs)==1 else f"{name} · {i+1}")
            for shot in photos.get(t,[]):
                m=shot.copy()
                if m["at"] is not None:
                    m["at"]=(offset+m["at"]*t.length)/total
                if len(t.legs)==1:
                    m["routeIndex"]=start_index
                trip["media"].append(m)
            offset+=t.length
        output.append(trip)
    return sorted(output,key=lambda t:(t["lastDay"],t["date"]),reverse=True)


def catalog_page(root,groups,shots,trips,warnings,entries,dates):
    e=html.escape
    count=sum(map(len,groups))
    def block(group):
        t=group[0]
        date=dt.date.fromisoformat(t.meta["localday"]).strftime("%b %d, %Y") if t.meta.get("localday") else "Undated"
        names=", ".join(e(item.file) for item in group)
        people=", ".join(sorted(set(item.meta["person"] for item in group if item.meta.get("person"))))
        label=e(next((item.meta.get("title") or item.meta.get("activityname") for item in group
                      if item.meta.get("title") or item.meta.get("activityname")),t.meta.get("suggestion",t.title)))
        count_label=str(len(group))+" recordings" if len(group)>1 else "1 recording"
        return f'<details><summary>{label} <small>{date} · {t.recorded_length/1609.344:.1f} mi · {count_label} · {len(shots.get(t,[]))} photos &amp; videos</small></summary><p>{e(people)} {names}</p></details>'
    content="".join(block(g) for g in reversed(groups))
    review="".join(f"<li><b>{e(n)}</b> · {e(v)}</li>" for n,v in warnings[:120])
    button='<a class="button" href="Preview.html">Explore the world map →</a>' if groups else '<a class="button" href="https://connect.garmin.com/app/activities">Open Garmin Connect ↗</a>'
    annual=history.annual(entries)
    years="".join(f'<div><b>{year}</b><meter min="0" max="{max(n for _,n in annual)}" value="{n}"></meter>{n}</div>' for year,n in annual)
    candidates="".join('<details><summary>'+e(g["place"] or g["sports"])+
                        '<small>'+g["start"]+' – '+g["end"]+' · '+str(len(g["rows"]))+' entries · '+g["status"]+
                        '</small></summary><p>'+'<br>'.join(e(r["start"][:10]+" · "+r["title"]) for r in g["rows"])+'</p></details>'
                        for g in reversed(dates) if len(g["rows"])>=2)
    from collections import Counter
    counts=Counter(g[0].meta.get("localday","")[:4] or "Undated" for g in groups)
    gps_years="".join(f'<div><b>{year}</b><meter min="0" max="{max(counts.values())}" value="{n}"></meter>{n} outings</div>' for year,n in sorted(counts.items(), reverse=True))
    summaries=(f'<details><summary>Optional CSV summaries · {len(entries)} records</summary>{years}'
               '<nav><a href="Catalog/History.csv">All summaries</a><a href="Catalog/DateGroups.csv">Date groups</a>'
               '<a href="Catalog/Crosswalk.csv">CSV to GPS matches</a></nav>'
               '<p>Dates and titles can suggest places. Only recorded GPS tracks appear on the map.</p>'
               +candidates+'</details>') if entries else ""
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fratamico Adventures · Library</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#faf8f1;color:#173d38;font:16px/1.6 system-ui;overflow-wrap:anywhere}}
header{{background:#103c3b;color:#fff9ed}}main,section{{width:min(90vw,1000px);margin:auto;padding:42px 0}}
h1,h2{{font-family:Georgia,serif;font-weight:400;line-height:1.04;letter-spacing:-.04em;margin:24px 0}}h1{{font-size:clamp(45px,8vw,88px)}}h2{{font-size:38px}}
header b{{text-transform:uppercase;font-size:12px;letter-spacing:.21em;color:#ffad82}}a{{color:inherit;text-underline-offset:4px}}.button{{display:inline-block;text-decoration:none;padding:11px 22px;border-radius:30px;background:#ffbc8f;color:#143633;font-weight:650;margin:6px 0}}
meter{{width:50%;height:18px;margin:0 15px}}nav{{display:flex;gap:22px;flex-wrap:wrap}}details,li{{border-top:1px solid #ced7cc;padding:14px 0}}li{{list-style:none}}ul{{padding:0}}summary{{font-weight:600;cursor:pointer}}small{{display:block;color:#516d66;font-weight:400}}
</style><header><section><b>Fratamico Adventures &nbsp; / &nbsp; Private library</b><h1>Our <i>outings</i></h1>
<p>{count} GPS recordings &nbsp;·&nbsp; {len(groups)} outings &nbsp;·&nbsp; {len(trips)} mapped visits &nbsp;·&nbsp; {sum(map(len,shots.values()))} photos and videos matched</p>{button}</section></header>
<main><nav><a href="Tracks/">Tracks</a><a href="Media/">Media</a><a href="Exports/">Exports</a><a href="Catalog/Sources.csv">All source files</a><a href="Catalog/Recordings.csv">Mapped recordings</a><a href="Catalog/PhotoMatches.csv">Photo matches</a></nav>
<h2>GPS activity history</h2>
{gps_years or '<p>Connect your Garmin and open <b>ImportWatch.command</b> in Finder to copy up to 100 GPS recordings. You can also add FIT, GPX, TCX, or ZIP files with <b>AddFiles.command</b>.</p>'}
<nav><a href="Catalog/Visits.csv">All visits</a><a href="Catalog/SeasonSports.csv">Sports by season</a><a href="Places.csv">Place rules</a><a href="Journeys.csv">Multi-stop trips</a><a href="Catalog/GpsGroups.csv">GPS trip suggestions</a><a href="Catalog/Review.csv">Review matches</a></nav>
{summaries}
<h2>Adding trips</h2>
<p>Drop both people’s full GPS archives into <a href="Tracks/">Tracks</a>, in any subfolders, and open <b>Refresh.command</b>. For repeat destinations, set the radius and season start months in Places.csv. For multi-stop trips, edit the date range and place names in Journeys.csv.</p><p>In Finder, open <b>AddFiles.command</b> to select recordings, photos, videos, or a ZIP. Or put files in the folders above and open <b>Refresh.command</b>. Your originals stay intact.</p>
<p>To start with one Garmin activity, choose <b>Activities → All Activities → select an activity → ⚙ → Export to GPX</b>. For the full account, use <a href="https://www.garmin.com/account/datamanagement/">Garmin Data Management</a>.</p>
<p>Give multiple outings the same trip name in <a href="Trips.csv">Trips.csv</a> to group them. Add captions and fix matches in <a href="Captions.csv">Captions.csv</a>. Reopen Refresh.command after changes.</p>
<h2>Review · {len(warnings)}</h2><ul>{review or '<li>Nothing waiting for review.</li>'}</ul><a href="Catalog/Review.csv">Full review list</a>
<h2>Recordings</h2>{content or 'Your first activity will appear here.'}
<p>Local preview only. Keep the entire library off public servers and GitHub.</p></main></html>"""


def library_tracks(root, sources, lookup, zone, warnings):
    result=[]
    # Bound the in-memory index. Keep complete source tracks on disk for photo placement.
    store=root/"Catalog/TrackIndex"
    store.mkdir(exist_ok=True)
    size=sum(1 for p in sources if EXT.search(p.name))
    per_track=1800 if size<200 else max(120,min(900,250000//max(1,size)))
    for p in sources:
        if not EXT.search(p.name):
            continue
        name=p.relative_to(root/"Tracks").as_posix()
        person,platform=provenance(name)
        meta={"person":person,"platform":platform,**lookup.get(p.name,{}),**lookup.get(name,{})}
        try:
            stat=p.stat()
            ident=json.dumps([name,stat.st_mtime_ns,stat.st_size,str(zone),meta,per_track,3],sort_keys=True)
            path=store/(hashlib.sha256(ident.encode()).hexdigest()+".json")
            item=cached(path)
            if not item:
                raw=load_track(p,name,meta,zone)
                legs=[]
                for leg in raw.legs:
                    step=max(1,(len(raw.points)+per_track-1)//per_track)
                    legs.append([*leg[:-1:step],leg[-1]])
                item=dict(title=raw.title,kind=raw.kind,discipline=raw.discipline,digest=raw.digest,legs=legs,
                          length=raw.length,count=len(raw.points),
                          lat=[min(pt[0] for pt in raw.points),max(pt[0] for pt in raw.points)],
                          lon=[min(pt[1] for pt in raw.points),max(pt[1] for pt in raw.points)])
                if any(dist(leg[0],q)>0 for leg in legs for q in leg[1:]):
                    write(path,json.dumps(item,separators=(",",":")).encode())
                else:
                    raw.recorded_length=raw.length
                    raw.recorded_count=len(raw.points)
                    result.append(raw)
                    continue
            t=Track(name,item["title"],item["kind"],item["legs"],item["digest"],meta)
            t.discipline=item["discipline"]
            t.recorded_length=item["length"]
            t.recorded_count=item["count"]
            t.bounds=(*item["lat"],*item["lon"])
            if len(t.points)<item["count"]:
                t.original=(p,zone)
            result.append(t)
        except (ValueError, ET.ParseError, OSError, EOFError, OverflowError,IndexError) as err:
            warnings.append((name,str(err)))
    return sorted(result,key=lambda t:t.start or 0)


def cached(path):
    if path.is_file():
        try:
            return json.loads(path.read_bytes())
        except (ValueError,OSError):
            pass
    return {}


def original_groups(root,track_sources,lookup,zone,warnings,entries=None):
    """Use identical grouping and GPS eligibility rules for review and publication."""
    tracks=library_tracks(root,track_sources,lookup,zone,warnings)
    # A valid indoor recording often has no GPS. Keep it out of the review queue.
    skipped={name for name,reason in warnings if reason=="no usable GPS path"}
    warnings[:]=[item for item in warnings if item[0] not in skipped]
    groups=group_tracks(tracks,warnings)
    if entries is not None:
        write_rows(root/"Catalog/Crosswalk.csv",["history_id","title","file","match"],history.match_recordings(entries,groups))
    valid=[]
    for g in groups:
        t=g[0]
        if (t.recorded_length<30 and t.recorded_count<10 and not any(r.meta.get("trip") for r in g)):
            warnings.append((t.file,"Very short GPS trace. Assign a trip in Trips.csv to include it."))
        else:
            valid.append(g)
    return valid,skipped


def refresh(root,zone=None,*,prepare_site=False,stage="full",journal_tracks=None,reviewed_media=False,index_photos=False):
    warnings=[]
    catalog=root/"Catalog"
    zips=cached(catalog/"archives.json")
    for folder in ("Exports","Tracks","Media"):
        for z in files(root/folder):
            if z.suffix.lower()!=".zip":
                continue
            k=z.relative_to(root).as_posix()
            ident=f"{z.stat().st_size}:{z.stat().st_mtime_ns}"
            if zips.get(k)==ident:
                continue
            try:
                unpack(z,root,warnings)
                zips[k]=ident
                write(catalog/"archives.json",json.dumps(zips).encode())
            except (zipfile.BadZipFile,RuntimeError,OSError,ValueError) as err:
                warnings.append((z.name,"Could not finish the archive. "+str(err)))
    track_sources=files(root/"Tracks")
    media_sources=files(root/"Media")
    summaries=sorted((p for p in track_sources if p.suffix.lower()==".csv"),key=lambda p:table_order(root,p))
    entries=history.index(summaries,warnings,scope=lambda p:provenance(p.relative_to(root)))
    dates=history.time_groups(entries)
    history.save(root,entries,dates,write_rows)
    lookup,table=metadata_tables(root,track_sources+media_sources)
    groups,skipped=original_groups(root,track_sources,lookup,zone,warnings,entries)
    if journal_tracks is not None and stage in ("gps","groups"):
        journal_tracks.extend(journal_inputs(groups,{}))
    write_rows(catalog/"GPS.csv",["outing","person","source","file","role","start_utc","kilometers"],
               ((g[0].id,t.meta.get("person",""),t.meta.get("platform",""),t.file,
                 "primary" if t is g[0] else "shared",
                 dt.datetime.fromtimestamp(t.start,UTC).isoformat() if t.start else "",
                 round(t.recorded_length/1000,3)) for g in groups for t in g))
    if stage=="gps":
        write_rows(catalog/"GpsReview.csv",["file","reason"],warnings)
        print(f"Original files · {sum(map(len,groups))} GPS recordings · {len(groups)} outings · {len(skipped)} without GPS")
        return groups
    places,plans=list(cluster.places(root)),list(cluster.adventures(root))
    visits=cluster.propose(groups,places,list(cluster.journeys(root)),plans)
    pins=destinations.place_pins(visits,plans,places)
    cluster.save_catalog(root,visits,write_rows)
    write_rows(catalog/"SeasonSports.csv",["place","season","year","sport","outings","days"],heatmap.counts(visits))
    membership={t.file:("Mapped" if t is g[0] else "Shared route",g[0].meta["suggestion"],g[0].id)
                for g in groups for t in g}
    source_names=[p.relative_to(root/"Tracks").as_posix() for p in track_sources if EXT.search(p.name)]
    write_rows(catalog/"Sources.csv",["source","status","visit","outing"],
               ((name,*membership.get(name,("No GPS path" if name in skipped else "Review","","")))
                for name in source_names))
    from collections import Counter
    annual=Counter(g[0].meta.get("localday","")[:4] or "Undated" for g in groups)
    summaries=dict(history.annual(entries))
    write_rows(catalog/"Years.csv",["year","gps_outings","summary_entries"],
               ((year,annual[year],summaries.get(year,0)) for year in sorted(set(annual)|set(summaries),reverse=True)))
    write_rows(catalog/"Recordings.csv",["outing","file","person","start_utc","sport","kilometers","map_source","trip","discipline","local_day","stop"],
               ((g[0].id,t.file,t.meta.get("person",""),dt.datetime.fromtimestamp(t.start,UTC).isoformat() if t.start else "",
                 t.kind,round(t.recorded_length/1000,3),"yes" if t is g[0] else "no",
                 t.meta.get("trip") or g[0].meta.get("suggestion",""),g[0].discipline,
                 g[0].meta.get("localday",""),g[0].meta.get("stop","")) for g in groups for t in g))
    if stage=="groups":
        write_rows(catalog/"GpsReview.csv",["file","reason"],warnings)
        print(f"Original files · {len(groups)} outings · {len(visits)} dated visits · {len(pins)} additional location maps")
        return visits
    cache=cached(catalog/"media.json")
    photos=get_media(root,media_sources,table,cache,warnings)
    write(catalog/"media.json",json.dumps(cache).encode())
    shots,report={},[]
    for name,p,target,video,meta in photos:
        t,at,how=locate(meta,groups,zone)
        caption=meta.get("caption") or meta.get("description") or meta.get("comment") or ""
        if not t or at is None:
            warnings.append((name,how+(" · gallery only" if t else " · unassigned")))
        report.append((name,caption,t.file if t else "",how,round(at,6) if at is not None else ""))
        if t:
            source=target if target.is_file() and not video else p
            src=quote(source.relative_to(root).as_posix(), safe="/").replace("~","%7E")
            shot=dict(src=src,caption=caption,title=caption or t.meta.get("title") or
                      t.meta.get("activityname") or t.discipline,video=video,at=at)
            location=coordinates(meta)
            if location:
                shot["lat"],shot["lon"]=location
            stamp=when(meta.get("takenat") or meta.get("time") or meta.get("createdat"),zone)
            if stamp is not None:
                shot["time"]=round(stamp*1000)
            shots.setdefault(t,[]).append(shot)
    write_rows(catalog/"PhotoMatches.csv",["file","caption","track","match","at"],report)
    write_rows(catalog/"Review.csv",["file","reason"],warnings)
    trips=albums(groups,shots)
    if journal_tracks is not None and stage in ("full","photos"):
        journal_tracks.extend(journal_inputs(groups,shots))
    index=destinations.render(visits,shots,catalog/"Coverage")
    if trips:
        preview=destinations.family_page(feed_html(trips),index,pins=pins)
    else:
        preview=index.replace("Journal.html#trips","Library.html").replace("Journal.html","Library.html")
    write(root/"Preview.html",preview.encode())
    write(root/"Library.html",catalog_page(root,groups,shots,trips,warnings,entries,dates).encode())
    if prepare_site:
        if not trips:
            raise ValueError("No mapped trips. The public homepage was left unchanged.")
        # Only explicit, verified selections may cross into the public feed.
        public_shots = {}
        if reviewed_media:
            from scripts.photo_review import reviewed_shots
            public_shots = reviewed_shots(root,groups,table,zone)
        public_trips = albums(groups,public_shots)
        for trip in public_trips:
            if trip["media"]:
                cover, = [m["poster"] for m in trip["media"] if "poster" in m]
                trip["cover"] = cover
            for leg in trip["tracks"]:
                for point in leg:
                    point[3] = None
        public_index = destinations.render(visits,public_shots,catalog/"Coverage") if shots or public_shots else index
        public_page = destinations.family_page(feed_html(public_trips),public_index,public=True,pins=pins)
        if index_photos:
            from scripts import index_gallery
            public_page = index_gallery.embed(public_page,public_trips,pins,HERE/"private/photo-plan/verified.json")
        write(HERE/"index.html",public_page.encode())
        print(f"Prepared {HERE/'index.html'} with trip dates and routes. No upload was made.")
    # Separate libraries and test fixtures must not change the family's project notes.
    if root.resolve() == DEFAULT.resolve():
        try:
            # Count a destination once, even when only some visits have routes.
            mapped={t["destination"] for t in trips if t.get("destination")}
            locations={p["destination"] or p["id"] for p in pins} - mapped
            repeats=sum(bool(t.get("destination")) for t in trips) - len(mapped)
            project_notes.update(HERE/"PROJECT.md", catalog, extra_pins=len(locations), grouped_visits=repeats)
        except (OSError, ValueError, csv.Error) as err:
            print(f"Library rebuilt. Could not update PROJECT.md ({err}).", file=sys.stderr)
    print(f"Original files · {len(source_names)} recordings, {len(skipped)} without a GPS path, {len(groups)} outings, "
          f"{len(trips)} visit maps, {sum(map(len,shots.values()))} linked media, {len(warnings)} review items.")
    print(root/"Library.html")
    return trips


def journal_inputs(groups,shots):
    """Pass the current import to the private reader without writing any journal data."""
    for g in groups:
        t=g[0]
        if not t.start or len(t.legs)!=1:
            continue
        kind=next((item.kind for item in g if item.kind!="Other"),"Other")
        if t.discipline in ("Downhill","Cross-country","Snowshoe","Snowboarding"):
            kind=t.discipline
        name=t.meta.get("title") or t.meta.get("activityname") or t.title
        if name == EXT.sub("",Path(t.file).name):
            name=t.discipline
        yield (kind,preview_leg(t.legs[0]),name,shots.get(t,[]))


def main(stage="full"):
    descriptions={"gps":"Scan both parents’ Garmin and Strava files, then reconcile GPS recordings.",
                  "groups":"Reconcile the recordings, then apply the editable trip and place rules.",
                  "photos":"Match local photos and videos to the latest outings and refresh the private site."}
    parser=argparse.ArgumentParser(description=descriptions.get(stage,__doc__))
    parser.add_argument("--root",type=Path,default=DEFAULT)
    parser.add_argument("--originals-only",action="store_true",help="Skip the temporary local journals")
    if stage=="photos":
        parser.add_argument("--browse",action="store_true",help="Open the combined local album after matching")
    parser.set_defaults(prepare_site=False,posted=False,open=False,reviewed_media=False,index_photos=False)
    if stage=="full":
        parser.add_argument("--prepare-site",action="store_true",help="Prepare the public index.html with dates and routes, excluding recording times")
        parser.add_argument("--index-photos",action="store_true",help="Include verified homepage galleries")
        parser.add_argument("--reviewed-media",action="store_true",help="Include only albums with verified CloudFront receipts")
        parser.add_argument("--posted",action="store_true",help="Review saved photos and attach them to specific outings locally")
        parser.add_argument("--open",action="store_true",help="Open the local library after processing")
    parser.add_argument("--watch",action="store_true",help="Copy recent GPS activities from one USB Garmin")
    parser.add_argument("--limit",type=int,default=100,help="GPS recording limit for watch imports")
    parser.add_argument("--pick",action="store_true",help="Choose files in Finder")
    parser.add_argument("--timezone",help="IANA zone for timestamps with no offset, e.g. Europe/Paris")
    parser.add_argument("inputs",type=Path,nargs="*",help="Files to copy into the library before scanning")
    args=parser.parse_args()
    root=args.root.expanduser().resolve()
    if args.index_photos and (not args.prepare_site or args.reviewed_media):
        parser.error("--index-photos requires --prepare-site and a single photo source")
    if args.reviewed_media and not args.prepare_site:
        parser.error("--reviewed-media requires --prepare-site")
    journal_tracks=[] if root==DEFAULT.resolve() and not args.originals_only and (args.prepare_site or stage!="full") else None
    if args.prepare_site and root != DEFAULT.resolve():
        parser.error("Only the default family library can prepare the public site.")
    if root==HERE or HERE in root.parents:
        parser.error("Keep private data outside the website repository.")
    os.umask(0o077)
    root.mkdir(parents=True,mode=0o700,exist_ok=True)
    if args.posted:
        if args.prepare_site or args.inputs or args.watch or args.pick:
            parser.error("Run --posted separately from other imports and publication.")
        if not (root/"Catalog/Recordings.csv").is_file():
            parser.error("Run the regular library refresh first.")
        from processing.posted import serve
        return serve(root,refresh,write_rows)
    with (root/".lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("An import is already running.")
        init(root)
        if root==DEFAULT.resolve():
            connect_local_data(root)
        if args.watch:
            from processing import garmin_watch
            if args.limit < 1:
                parser.error("--limit must be at least 1")
            try:
                count=garmin_watch.import_watch(root,args.limit)
                if not count:
                    raise garmin_watch.WatchError("No GPS activities were found in Garmin/Activity.")
            except (garmin_watch.WatchError, OSError) as err:
                msg=str(err)
                write(root/"Catalog/WatchStatus.txt",(msg+"\n").encode())
                print(msg, file=sys.stderr)
                return 1
            write(root/"Catalog/WatchStatus.txt",f"{count} GPS recordings verified.\n".encode())
        if args.pick:
            args.inputs.extend(Path(s) for s in native(root))
        for p in args.inputs:
            source=p.expanduser().resolve()
            if source.is_dir():
                if root==source or source in root.parents or root in source.parents:
                    print("Existing library folders are already included. Skipping",source.name)
                    continue
                for item in files(source):
                    if (EXT.search(item.name) or item.suffix.lower() in MEDIA|SIDECARS|{".zip"}
                            or item.name.lower() in TABLES):
                        put(root,item)
            elif not put(root,source):
                print("Unsupported file, skipped:",p.name)
        refresh(root,ZoneInfo(args.timezone) if args.timezone else None,prepare_site=args.prepare_site,
                stage=stage,journal_tracks=journal_tracks,reviewed_media=args.reviewed_media,index_photos=args.index_photos)
    browse=getattr(args,"browse",False)
    if journal_tracks is not None:
        from scripts import adventure_preview
        if adventure_preview.review(journal_tracks,stage,browse=browse,build_local=stage in ("full","photos")):
            return
    if browse:
        print("Opening the original-file library.",flush=True)
        subprocess.run(["/usr/bin/open",str(root/"Preview.html")],check=True)
    if args.open:
        subprocess.run(["/usr/bin/open",str(root/"Library.html")],check=True)


if __name__=="__main__":
    sys.exit(main())
