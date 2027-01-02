"""Build the private destination index. The build runs offline. Browsers can load a live basemap."""
from __future__ import annotations

import base64
from . import cluster, heatmap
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


def place_pins(visits, plans, places):
    """Editorial pins use only explicitly entered map locations, never a track or a search radius."""
    stories=json.loads((Path(__file__).resolve().parents[1]/"data/stories.json").read_bytes())
    present={v["uid"] for v in visits}
    seasonal={v["name"] for v in visits if v["layout"]=="seasonal"}
    bases={r["name"] for r in places if r["layout"]=="seasonal"}
    mammoth=cluster.mammoth_base(places)
    pins=[]
    for p in plans:
        if not p.get("pin") or p.get("seasonal") in bases or (mammoth and cluster.mammoth_note(p)):
            continue
        uid=cluster.named_id(p["title"],p["begin"].isoformat(),p["destination"])
        if uid in present:
            continue
        present.add(uid)
        pins.append(dict(id="family-"+uid,title=p["title"],region=p["region"],destination=p["destination"],
                         month=p["begin"].strftime("%Y-%m"),section=p["section"],pin=p["pin"],
                         story=stories.get(p["title"],{})))
    for place in places:
        name=place["name"]
        if place["layout"]=="seasonal" and name not in seasonal and name in stories and name in cluster.REGIONS:
            pins.append(dict(id="family-place-"+cluster.key(name),title=name,region=cluster.REGIONS[name],
                             month="",section="place",destination="",story=stories[name],
                             pin=[round(x,1) for x in place["center"]]))
    return pins


def render(visits,shots,cache_dir=None):
    src=Path(__file__).resolve().parents[1]/"src"
    stories=json.loads((src.parent/"data/stories.json").read_bytes())
    sections=defaultdict(list)
    for v in visits:
        tracks=v["tracks"]
        key=v["name"] if v["layout"] in ("seasonal","local") else v["uid"]
        stops=list(dict.fromkeys(t.meta["stop"] for t in tracks if t.meta.get("stop")))
        sections[key].append(dict(name=v["name"],region=tracks[0].meta.get("trip_region") or cluster.REGIONS.get(v["name"],""),stops=stops,when=date_range(v["start"],v["end"]),
                                  days=v["days"],outings=len(tracks),season=v["season"],year=v["period"],
                                  layout=v["layout"],sports=list(v["sports"]),
                                  origin=tracks[0].meta.get("center") if v["layout"]=="seasonal" else None,
                                  heat=([heatmap.outing(t,t.meta["center"],cache_dir) for t in tracks]
                                        if v["layout"]=="seasonal" else []),
                                  media=sum(len(shots.get(t,[])) for t in tracks),
                                  url="Journal.html#trip/family-"+v["uid"],
                                  paths=[leg for t in tracks for leg in sketch(t)]))
    for name,visits_for_place in sections.items():
        if name in stories:
            visits_for_place[0]["highlights"]=stories[name]
    def rank(seq):
        g=seq[0]
        return ({"seasonal":0,"trip":1,"local":2,"archive":3}[g["layout"]],
                -len(g["stops"]),-len(g["sports"]),-sum(v["outings"] for v in seq))
    values=sorted(sections.values(),key=rank)
    data=json.dumps(values,separators=(",",":"),allow_nan=False).replace("<",r"\u003c").replace("&",r"\u0026")
    page=(src/"destinations.html").read_text(encoding="utf-8")
    page=page.replace("{{tandem}}",(src/"tandem.svg").read_text(encoding="utf-8").strip())
    page=page.replace("{{favicon}}",base64.b64encode((src/"favicon.svg").read_bytes()).decode())
    for name in ("display","italic","sans"):
        page=page.replace("{{"+name+"}}",base64.b64encode((src/"fonts"/(name+".woff")).read_bytes()).decode())
    for name in ("ilicense","slicense"):
        page=page.replace("{{"+name+"}}",(src/"fonts"/(name+".txt")).read_text(encoding="utf-8"))
    mountain=(src/"mammoth.json").read_text(encoding="utf-8").strip()
    runs=json.loads((src/"routeData.json").read_bytes())["mt"]
    maps=(src/"vector.js").read_text()+"\n"+(src/"maps.js").read_text().replace("/* MOUNTAIN */{}",mountain)
    maps+="\nconst resortRuns="+json.dumps(runs,separators=(",",":")).replace("<",r"\u003c")+";"
    page=page.replace("{{maps}}",maps).replace("{{maps_css}}",(src/"maps.css").read_text())
    page=page.replace("{{cycling_css}}",(src/"cycling.css").read_text())
    page=page.replace("{{cycling}}",(src/"cycling.js").read_text())
    page=page.replace("{{icons}}",(src/"icons.js").read_text(encoding="utf-8"))
    page=page.replace("{{back_to_top}}",(src/"backToTop.js").read_text(encoding="utf-8"))
    page=page.replace("{{heatcode}}",(src/"heatmap.js").read_text(encoding="utf-8"))
    return page.replace("{{cell}}",str(heatmap.CELL)).replace("{{data}}",data)


def family_page(journal, index, *, public=False, pins=()):
    """Bundle the two views, keeping visit links, filters and browser history local."""
    src = Path(__file__).resolve().parents[1] / "src"
    frame = (src / "family.html").read_text(encoding="utf-8")
    # Local reports are available from Library.html. Keep only internal
    # navigation in this edition so the maps also work away from the folder.
    index = index.replace('<a href="Library.html">Library</a>', '')
    index = index.replace('<span><a href="Catalog/Visits.csv">Visit list</a> &nbsp; / &nbsp; <a href="Library.html">Review library →</a></span>', '')
    # Keep frame navigation pointed at the file the reader actually opened.
    index = index.replace("Journal.html", "index.html" if public else "Preview.html")
    if public:
        # Only the family homepage includes curated links. The shared demo and
        # individual offline journals must not inherit unlisted video IDs.
        highlights = json.loads((src / "highlights.json").read_text(encoding="utf-8"))
        slot = '<script id="highlightFeed" type="application/json">[]</script>'
        if journal.count(slot) != 1:
            raise ValueError("Rebuild the journal template with node build.cjs.")
        payload = json.dumps(highlights, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
        journal = journal.replace(slot, slot.replace("[]", payload), 1)
        # Add only the reviewed editorial feed; never touch media or activity data.
        editorial = json.loads((src.parent / "data/editorial-stories.json").read_text(encoding="utf-8"))
        slot = '<script id="editorialFeed" type="application/json">{}</script>'
        if journal.count(slot) != 1:
            raise ValueError("Rebuild the journal template with node build.cjs.")
        payload = json.dumps(editorial, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
        journal = journal.replace(slot, slot.replace("{}", payload), 1)
        index = index.replace("Private preview · GPS tracks from the family library", "Fratamico Adventures")
        index = index.replace('Import GPS recordings from the <a href="Library.html">library</a> to see destinations.', 'No destinations yet.')
        # Load the private data only when the family opens the local HTML file.
        loader = (src/"local.js").read_text()
        # Photo collections and cached local albums can open without the seasonal map.
        stories = json.loads((src.parent/"data/stories.json").read_bytes())
        features = {place: card for place, entry in stories.items()
                    for card in entry.get("stories", []) if card.get("milestones")}
        loader = loader.replace("/* FEATURES */{}", json.dumps(features).replace("<", r"\u003c"))
        browser = (src/"adventures.js").read_text().replace("/* DEADLINE */0","library.expires")
        loader = loader.replace("/* LOCAL_BROWSER */",browser).replace(
            "/* LOCAL_STYLES */''",json.dumps((src/"adventures.css").read_text()))
        marker = "/* OPTIONAL_LOCAL_JOURNAL */\ncards();navigate(false);"
        if marker not in journal:
            raise ValueError("Rebuild the journal template with node build.cjs.")
        journal = journal.replace(marker,loader,1)
    embedded = json.dumps(index, ensure_ascii=False).replace("<", r"\u003c")
    frame = frame.replace("{{destinations}}", embedded)
    marker='<script id="mapFeed" type="application/json">[]</script>'
    if pins and marker not in journal:
        raise ValueError("Rebuild the template with node build.cjs.")
    payload=json.dumps(pins,ensure_ascii=False,allow_nan=False,separators=(",",":")).replace("<",r"\u003c").replace("&",r"\u0026")
    journal=journal.replace(marker,marker.replace("[]",payload),1)
    return journal.replace("</body>", frame + "</body>", 1)
