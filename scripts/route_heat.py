"""Count distinct passes on a grid using only verified seasonal album tracks."""
import base64
from collections import defaultdict
import json
import math
import struct


def cells(track, origin, step):
    previous = None
    for lat, lon, *_ in track:
        x = round((lon - origin[1]) / step[1])
        y = round((origin[0] - lat) / step[0])
        yield x, y
        if previous:
            a, b = previous
            n = max(abs(x - a), abs(y - b))
            # Fill between samples, without drawing through long GPS gaps.
            if n * step[0] * 111195 < 500:
                for i in range(1, n):
                    yield round(a + (x-a)*i/n), round(b + (y-b)*i/n)
        previous = x, y


def passes(points):
    """Rearm a cell after leaving its immediate neighborhood on this track."""
    active = set()
    previous = None
    for point in points:
        if point == previous:
            continue
        previous = point
        x, y = point
        active = {(a, b) for a, b in active if abs(a-x) <= 1 and abs(b-y) <= 1}
        if point not in active:
            active.add(point)
            yield point


def coverage(index, folder):
    maps = {}
    for place in index["feed"]:
        summary = place["summary"]
        if summary["section"] != "place":
            continue
        size = 25 if place["title"] == "Mammoth Lakes" else 80
        origin = None
        groups = defaultdict(lambda: defaultdict(int))
        outings = defaultdict(int)
        paths = defaultdict(list)
        for part in summary["parts"]:
            sport = part["sport"]
            album = json.loads((folder / (index["albums"][part["id"]] + ".json")).read_bytes())
            for track in album["tracks"]:
                if not track:
                    continue
                if origin is None:
                    origin = [round(v, 2) for v in track[0][:2]]
                    step = [size / 111195, size / (111195 * math.cos(math.radians(origin[0])))]
                outings[sport] += 1
                outings["All activities"] += 1
                for point in passes(cells(track, origin, step)):
                    groups[sport][point] += 1
                    groups["All activities"][point] += 1
                # Keep original lines for short outings that look pixelated
                # at trail scale. Large collections keep the compact grid.
                if paths[sport] is not None:
                    if len(paths[sport]) + len(track) > 25000:
                        paths[sport] = None
                    else:
                        for i, (lat, lon, *_) in enumerate(track):
                            paths[sport].append(((lon-origin[1])/step[1], (origin[0]-lat)/step[0], i == 0))
        sports = {}
        for sport, counts in groups.items():
            if paths[sport]:
                # Negative counts start a new line. Never join separate outings.
                data = b"".join(struct.pack("<ffh", x, y, counts[round(x), round(y)] * (-1 if start else 1))
                                for x, y, start in paths[sport])
            else:
                data = b"".join(struct.pack("<hhH", x, y, n) for (x, y), n in sorted(counts.items()))
            sports[sport] = dict(origin=origin, step=step, outings=outings[sport], lines=bool(paths[sport]),
                                 grid=base64.b64encode(data).decode("ascii"))
        if sports:
            maps[place["title"]] = sports
    return maps
