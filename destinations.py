"""Build the private destination index. No remote map or geocoding calls."""
from __future__ import annotations

import base64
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


def render(visits,shots):
    src=Path(__file__).resolve().parent/"src"
    sections=defaultdict(list)
    for v in visits:
        tracks=v["tracks"]
        key=v["name"] if v["layout"] in ("seasonal","local") else v["uid"]
        stops=list(dict.fromkeys(t.meta["stop"] for t in tracks if t.meta.get("stop")))
        sections[key].append(dict(name=v["name"],stops=stops,when=date_range(v["start"],v["end"]),
                                  days=v["days"],outings=len(tracks),season=v["season"],year=v["period"],
                                  layout=v["layout"],sports=list(v["sports"]),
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
    return page.replace("{{data}}",data)
