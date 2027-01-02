"""Build the on-disk albums used by a double-click on the root index.html."""
from __future__ import annotations

from collections import defaultdict
import copy
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from scripts import adventure_preview as preview

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "data/development/"
SITE = ROOT / PREFIX
EXT = {"image/jpeg":"jpg","image/webp":"webp","image/png":"png","image/avif":"avif",
       "image/gif":"gif","video/mp4":"mp4","video/quicktime":"mov","video/webm":"webm"}


def encode(value):
    return json.dumps(value,separators=(",",":"),allow_nan=False).replace("<",r"\u003c").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def store(path, content):
    """Atomic derived files. Never change source recordings or the source cache."""
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(content)
            f.close()
            os.replace(tmp,path)
        finally:
            tmp.unlink(missing_ok=True)


def materialize(site, mime, content):
    if isinstance(content,Path):
        content=content.read_bytes()
    relative="media/"+digest(content)+"."+EXT[mime]
    dest=site/relative
    if not dest.exists() or dest.stat().st_size!=len(content):
        store(dest,content)
    return PREFIX+relative


def cached_record(site, r):
    """Decode each source once. Albums and highlights reuse the same media files."""
    if r.source=="watch":
        return dict(tracks=[r.watch],media=[dict(src=materialize(site,*preview.resource(r,j)))
                                          for j in range(len(r.local_media))])
    stat=r.path.stat()
    key=digest(encode([r.source,r.path.name,stat.st_mtime_ns,stat.st_size]))
    cache=site/"records"/(key+".json")
    if cache.is_file() and not cache.is_symlink():
        try:
            result=json.loads(cache.read_bytes())
            if all(m["src"].startswith(PREFIX+"media/") and
                   (site/m["src"][len(PREFIX):]).is_file() for m in result["media"]):
                return result
        except (ValueError,KeyError,TypeError,OSError):
            pass
    raw=preview.snapshot(r)
    media=[]
    for m in raw["media"]:
        item={k:m[k] for k in ("lat","lon","time","video","title","caption") if k in m}
        item["src"]=materialize(site,*preview.unpack_resource(r,m))
        media.append(item)
    result=dict(tracks=raw["tracks"],media=media)
    if r.path.stat().st_mtime_ns!=stat.st_mtime_ns:
        raise ValueError("A recording changed during the build. Run the build again.")
    store(cache,encode(result))
    return result


def prepare(site,rows,valid):
    if site.is_symlink() or any((site/d).is_symlink() for d in ("media","records","albums")):
        raise ValueError("Use a physical development folder.")
    assets={}
    for i,r in enumerate(rows):
        if i%100==0 and not valid():
            raise ValueError("The source journals changed. Stopping the local build.")
        entry=cached_record(site,r)
        assets[r.number]=[m["src"] for m in entry["media"]]
        if (i+1)%600==0:
            print(f"Prepared {i+1:,} of {len(rows):,} recordings",flush=True)
    return assets


def cover_scores(site, paths):
    """Measure every distinct image once, even when both parents posted the same shot."""
    source=ROOT/"processing/covers.m"
    cache=site/"scores.json"
    version=digest(source.read_bytes())
    scores={}
    if cache.exists():
        prior=json.loads(cache.read_bytes())
        if prior.get("version")==version:
            scores=prior["scores"]
    todo=sorted(set(paths)-scores.keys())
    if not todo:
        return scores
    executable=site/"score-covers"
    if not executable.exists() or executable.stat().st_mtime_ns<source.stat().st_mtime_ns:
        subprocess.run(["/usr/bin/clang","-O2","-fobjc-arc","-framework","Foundation",
                        "-framework","CoreGraphics","-framework","ImageIO",str(source),
                        "-o",str(executable)],check=True)
    for i in range(0,len(todo),512):
        batch=todo[i:i+512]
        raw=subprocess.check_output([str(executable)],input=encode([str(site/name[len(PREFIX):]) for name in batch]))
        values=[float(line) for line in raw.splitlines()]
        if len(values)!=len(batch):
            raise ValueError("Incomplete photo ratings")
        scores.update(zip(batch,values))
        store(cache,encode(dict(version=version,scores=scores)))
    return scores


def covers(feed,albums,assets,scores,overrides):
    """Use only images that belong to each album. Never borrow from another trip."""
    pools=defaultdict(list)
    photos={}
    for name,(owner,_,items) in albums.items():
        photos[name]=list(dict.fromkeys(src for outing in items for r in outing
                                        for src in assets[r.number] if src in scores and scores[src]>-90))
        pools[owner].extend(photos[name])
    used=set()
    review=[]
    for t in feed:
        owner=t["id"]
        pool=sorted(set(pools[owner]),key=lambda src:(-scores[src],src))
        key=t["title"]+" / "+t["date"]
        preferred=overrides.get(key)
        if not preferred and t["summary"].get("section")=="place":
            # A recurring place's first day moves back as we import earlier years.
            # Dated trips, including return visits, must keep their own choices.
            preferred=next((value for label,value in overrides.items()
                            if label.rpartition(" / ")[0]==t["title"]),None)
        choice=next((src for src in pool if Path(src).stem==preferred),None)
        if not choice:
            choice=next((src for src in pool if src not in used),pool[0] if pool else "")
        t["cover"]=choice
        if choice:
            used.add(choice)
        review.append(dict(key=key,selected=choice,best=pool[:32]))
        for part in t["summary"]["parts"]+t["summary"]["stories"]+[t["summary"].get("ride",{})]:
            if part.get("id"):
                part["cover"]=max(photos[part["id"]],key=scores.get,default="")
    return review


def adventure_summary(feed):
    """One private row per card. Story and season links don't add extra outings."""
    buf=io.StringIO(newline="")
    writer=csv.writer(buf)
    writer.writerow(["Adventure","Region","First activity","Last activity","Related visits",
                     "Active days","Routes","Photos","Videos","Activities"])
    for t in feed:
        s=t["summary"]
        row=[t["title"],t["region"],t["date"],t["lastDay"],t.get("destination",""),
             s["days"],s["routes"],s["photos"],s["videos"],", ".join(s["kinds"])]
        writer.writerow(["'"+x if isinstance(x,str) and x.lstrip().startswith(("=","+","-","@"))
                         else x for x in row])
    return buf.getvalue().encode("utf-8-sig")


def build(feed,albums,rows,deadline,valid,site=SITE):
    """Publish an atomic local manifest last, leaving the previous build usable meanwhile."""
    feed=copy.deepcopy(feed)
    assets=prepare(site,rows,valid)
    images={v for values in assets.values() for v in values
            if Path(v).suffix in {".jpg",".png",".webp",".gif",".avif"}}
    scores=cover_scores(site,images)
    file=site/"covers.json"
    choices=covers(feed,albums,assets,scores,json.loads(file.read_bytes()) if file.exists() else {})
    store(site/"selection.json",encode(choices))
    paths={}
    for key,spec in albums.items():
        if not valid():
            raise ValueError("The source journals changed. Stopping the local build.")
        item=preview.album(spec,read=lambda r:cached_record(site,r))
        for m in item["media"]:
            _,row,j=m["src"].split("/")
            m["src"]=assets[int(row)][int(j)]
        item["cover"]=next((part["cover"] for t in feed if t["id"]==spec[0]
                            for part in [t,*t["summary"]["parts"],*t["summary"]["stories"],t["summary"].get("ride",{})]
                            if part.get("id")==key),"")
        payload=b"document.currentScript.album="+encode(item)+b";\n"
        name="albums/"+digest(payload)+".js"
        if not (site/name).exists():
            store(site/name,payload)
        paths[key]=PREFIX+name
    manifest=dict(expires=int(deadline*1000),feed=feed,albums=paths)
    if time.time()>=deadline or not valid():
        raise ValueError("The local journals are no longer available.")
    store(site/"adventure-summary.csv",adventure_summary(feed))
    store(site/"library.js",b"document.currentScript.library="+encode(manifest)+b";\n")
    print(f'Local website · {len(feed)} adventures · {sum(bool(t["cover"]) for t in feed)} photo covers · '
          f'{len(paths)} albums and highlights',flush=True)
