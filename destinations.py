"""Build the private destination index. No remote map or geocoding calls."""
from __future__ import annotations

import base64
import heatmap
from collections import defaultdict
import datetime as dt
import json
from pathlib import Path


def date_range(a,b):
    if not a:
        return "Undated"
    a,b=dt.date.fromisoformat(a),dt.date.fromisoformat(b)
    if a==b:
        return f"{a:%b} {a.day}, {a.year}"
    start=f"{a:%b} {a.day}" + (f", {a.year}" if a.year!=b.year else "")
    end=(f"{b:%b} " if a.month!=b.month or a.year!=b.year else "")+f"{b.day}, {b.year}"
    return start+" – "+end


def sketch(t):
    result=[]
    for leg in t.legs:
        step=max(1,(len(leg)+169)//170)
        result.append([[round(x,5),round(y,5)] for x,y,*_ in [*leg[:-1:step],leg[-1]]])
    return result


def render(visits,shots,cache_dir=None):
    src=Path(__file__).resolve().parent/"src"
    sections=defaultdict(list)
    for v in visits:
        tracks=v["tracks"]
        key=v["name"] if v["layout"] in ("seasonal","local") else v["uid"]
        stops=list(dict.fromkeys(t.meta["stop"] for t in tracks if t.meta.get("stop")))
        sections[key].append(dict(name=v["name"],stops=stops,when=date_range(v["start"],v["end"]),
                                  days=v["days"],outings=len(tracks),season=v["season"],year=v["period"],
                                  layout=v["layout"],sports=list(v["sports"]),
                                  heat=([heatmap.outing(t,t.meta["center"],cache_dir) for t in tracks]
                                        if v["layout"]=="seasonal" else []),
                                  media=sum(len(shots.get(t,[])) for t in tracks),
                                  url="Journal.html#trip/family-"+v["uid"],
                                  paths=[leg for t in tracks for leg in sketch(t)]))
    def rank(seq):
        g=seq[0]
        return ({"seasonal":0,"trip":1,"local":2,"archive":3}[g["layout"]],
                -len(g["stops"]),-len(g["sports"]),-sum(v["outings"] for v in seq))
    values=sorted(sections.values(),key=rank)
    data=json.dumps(values,separators=(",",":"),allow_nan=False).replace("<",r"\u003c").replace("&",r"\u0026")
    page=(src/"destinations.html").read_text(encoding="utf-8")
    for name in ("display","italic","sans"):
        page=page.replace("{{"+name+"}}",base64.b64encode((src/"fonts"/(name+".woff")).read_bytes()).decode())
    for name in ("ilicense","slicense"):
        page=page.replace("{{"+name+"}}",(src/"fonts"/(name+".txt")).read_text(encoding="utf-8"))
    page=page.replace("{{heatcode}}",(src/"heatmap.js").read_text(encoding="utf-8"))
    return page.replace("{{cell}}",str(heatmap.CELL)).replace("{{data}}",data)


def family_page(journal, index):
    """Bundle the two views, keeping visit links, filters and browser history local."""
    src = Path(__file__).resolve().parent / "src"
    frame = (src / "family.html").read_text(encoding="utf-8")
    # Local reports are available from Library.html. Keep only internal
    # navigation in this edition so the maps also work away from the folder.
    index = index.replace('<a href="Library.html">Library</a>', '')
    index = index.replace('<span><a href="Catalog/Visits.csv">Visit list</a> &nbsp; / &nbsp; <a href="Library.html">Review library →</a></span>', '')
    embedded = json.dumps(index, ensure_ascii=False).replace("<", r"\u003c")
    frame = frame.replace("{{destinations}}", embedded)
    journal = journal.replace('href="Destinations.html"', 'href="#places"')
    # The original Mac shortcut lives in outputs/. Some browsers resolve
    # relative media against that URL even when the HTML is a symlink.
    media = """function familyMedia(value){
 const src=safeSource(value);
 if(location.protocol==='file:'&&location.pathname.endsWith('/outputs/The-Long-Way.html')&&
    (src.startsWith('Media/')||src.startsWith('Catalog/Previews/')))return '../TravelLibrary/'+src;
 return src
}
"""
    journal = journal.replace("function fromFeed(raw){", media+"function fromFeed(raw){", 1)
    journal = journal.replace("src:safeSource(m.src),", "src:familyMedia(m.src),", 1)
    return journal.replace("</body>", frame + "</body>", 1)
