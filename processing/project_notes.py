"""Refresh only the catalog summary in the family project guide."""
from collections import Counter, defaultdict
import csv
from datetime import date
import html
import re

from strava_sync import write


START = b"<!-- family-summary:start -->"
END = b"<!-- family-summary:end -->"


def records(catalog, name):
    with (catalog / name).open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def label(value):
    # Treat imported place names as plain text, even if they contain Markdown.
    text = html.escape(" ".join(value.split()), quote=False)
    return re.sub(r"([\\|\x60*_\[\]~])", r"\\\1", text)


def summary(catalog, extra_pins=0, grouped_visits=0):
    sources = Counter(r["status"] for r in records(catalog, "Sources.csv"))
    media = Counter(bool(r["track"]) for r in records(catalog, "PhotoMatches.csv"))
    review = sum(1 for _ in records(catalog, "Review.csv"))
    visits = list(records(catalog, "Visits.csv"))
    by_place = defaultdict(list)
    seasons = defaultdict(list)
    for v in visits:
        by_place[v["place"], v["layout"]].append(v)
        if v["season"]:
            seasons[v["place"], v["season"], v["year"]].append(v)
    dates = [v[k] for v in visits for k in ("first_day", "last_day") if v[k]]
    span = ""
    if dates:
        months = {date.fromisoformat(d).replace(day=1) for d in (min(dates), max(dates))}
        span = " to ".join(d.strftime("%B %Y") for d in sorted(months))
    def quantity(n, noun):
        return f"{n:,} {noun}" + ("" if n == 1 else "s")

    home_count = sum(1 if layout=="seasonal" else len(group) for (_,layout),group in by_place.items()) - grouped_visits
    lines = [
        f"**{quantity(home_count+extra_pins, 'homepage card')}** · "
        + (f"{home_count} with recorded routes and {extra_pins} with location maps · " if extra_pins else "")
        + f"**{quantity(sources['Mapped'], 'mapped outing')}** across **{quantity(len(visits), 'visit')}**"
        + (f" from {span}." if span else "."),
        "",
        f"- **Recording files** — {sum(sources.values()):,} total, "
        f"{sources['No GPS path']:,} without a usable GPS path, "
        f"{sources['Shared route']:,} grouped with another recording, "
        f"and {sources['Review']:,} held for review.",
        f"- **Photos and videos** — {media[True]:,} linked to outings and {media[False]:,} unassigned.",
        f"- **Review queue** — {quantity(review, 'open item')} across recordings and media.",
    ]

    def total(group):
        return sum(int(v["outings"]) for v in group)

    if by_place:
        layouts = {"local":"Local collection","trip":"Standalone trip","seasonal":"Season and year","archive":"Archive"}
        lines += ["", "| Destination | Presentation | Visits | Outings |", "| --- | --- | ---: | ---: |"]
        for (name,layout),group in sorted(by_place.items(),key=lambda p:(-total(p[1]),p[0])):
            presentation=layouts[layout]
            if layout=="trip" and len(group)>1:
                presentation="Separate trips"
            lines.append(f"| {label(name)} | {presentation} | {len(group)} | {total(group)} |")
    if seasons:
        lines += ["", "| Destination | Season | Year | Visits | Outings |", "| --- | --- | --- | ---: | ---: |"]
        for (name,season,period),group in sorted(seasons.items(),key=lambda p:(p[0][0],p[0][1]!="Winter",p[0][2])):
            display = "Summer & fall" if season=="Summer" else season
            lines.append(f"| {label(name)} | {display} | {period} | {len(group)} | {total(group)} |")
    sports = defaultdict(Counter)
    for r in records(catalog, "SeasonSports.csv"):
        sports[r["place"],r["sport"]].update(outings=int(r["outings"]), days=int(r["days"]))
    if sports:
        lines += ["", "| Destination | Activity across all seasons | Outings | Distinct days |",
                  "| --- | --- | ---: | ---: |"]
        for (name,sport),counts in sorted(sports.items(),key=lambda p:(p[0][0],-p[1]["outings"],p[0][1])):
            lines.append(f"| {label(name)} | {label(sport)} | {counts['outings']} | {counts['days']} |")
    return "\n".join(lines)


def update(path, catalog, extra_pins=0, grouped_visits=0):
    """Keep hand edits byte-for-byte and skip unchanged files."""
    if not path.is_file() or path.is_symlink():
        return
    original = path.read_bytes()
    if original.count(START)!=1 or original.count(END)!=1 or original.index(END)<original.index(START):
        raise ValueError("Expected exactly one pair of family summary markers")
    before, _, rest = original.partition(START)
    after = rest.partition(END)[2]
    newline = b"\r\n" if b"\r\n" in original else b"\n"
    block = summary(catalog, extra_pins, grouped_visits).encode("utf-8").replace(b"\n",newline)
    result = before + START + newline*2 + block + newline*2 + END + after
    if result!=original:
        if path.read_bytes()!=original:
            raise ValueError("The guide changed during refresh")
        write(path,result)
