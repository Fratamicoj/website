"""Compare saved photo locations with Strava's current lists. Print counts only."""
import argparse
from collections import Counter, defaultdict
import fcntl
import os

from scripts import adventure_preview as preview
import strava_sync as journal

NAMES = {"mom": "Susan", "dad": "John"}


def compare(saved, records, uid, track):
    """Match within the activity by unique capture time. Never guess by list order."""
    current = defaultdict(list)
    for row in records:
        if (isinstance(row, dict) and str(row.get("activity_id", uid)) == uid
                and row.get("source") != 2 and not row.get("placeholder")):
            current[journal.timestamp(row.get("created_at"))].append(row)
    times = Counter(m.get("time") for m in saved)
    result = Counter()
    for item in saved:
        when = item.get("time")
        matches = current[when]
        if not when or times[when] != 1 or len(matches) != 1:
            result["unmatched"] += 1
            continue
        location = matches[0].get("location")
        if not location or location == [0, 0]:
            result["absent"] += 1
        elif (not isinstance(location, list) or len(location) != 2
              or not (journal.valid(location) or journal.valid(location[::-1]))):
            result["unexpected"] += 1
        elif not journal.photo_location(location, track):
            result["far"] += 1
        elif not journal.valid([item.get("lat"), item.get("lon")]):
            result["new"] += 1
        else:
            result["kept"] += 1
    return result


def report(title, profile, rows, active, api=None):
    counts = Counter()
    for row in rows:
        if preview.sessions() != active:
            raise journal.Problem("The local journal changed or expired.")
        trip = preview.snapshot(row)
        media = trip["media"]
        counts["items"] += len(media)
        counts["gps"] += sum(journal.valid([m.get("lat"), m.get("lon")]) for m in media)
        if api is None or not media:
            continue
        uid = str(int(row.path.stem))
        if trip["links"] != [uid]:
            raise journal.Problem("A recording does not match its saved activity.")
        records = api.get(f"/activities/{uid}/photos", photo_sources="true", size=1600)
        if not isinstance(records, list):
            raise journal.Problem("Strava did not return a photo list.")
        counts.update(compare(media, records, uid, trip["tracks"][0]))
    print(f'{title} · {NAMES[profile]} · GPS saved for {counts["gps"]} of {counts["items"]} items')
    if api is not None:
        print(f'  Current list · {counts["kept"]} still near · {counts["new"]} near without saved GPS'
              f' · {counts["far"]} beyond 180 m · {counts["absent"]} no location'
              f' · {counts["unexpected"]} unexpected format · {counts["unmatched"]} unmatched')


def check(titles, live=False):
    active = preview.sessions()
    if set(active) != set(NAMES):
        raise journal.Problem("Both original journal sessions must still be active.")
    _, albums, _, _ = preview.active_catalog(active)
    groups = defaultdict(list)
    for name in dict.fromkeys(titles):
        matches = [items for _, title, items in albums.values() if title == name]
        if len(matches) != 1:
            raise journal.Problem("Choose an exact, unique adventure title.")
        for outing in matches[0]:
            for row in outing:
                if row.source in NAMES and row.photos + row.videos:
                    groups[row.source, name].append(row)
    if not groups:
        raise journal.Problem("No saved journal media on the selected adventures.")
    for profile in active:
        selected = [(name, rows) for (p, name), rows in groups.items() if p == profile]
        if not selected:
            continue
        if not live:
            for name, rows in selected:
                report(name, profile, rows, active)
            continue
        journal.select_profile(profile)
        with (journal.ROOT / "sync.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            state = journal.download_state()
            api = journal.APIClient()
            if not state or state["at"] != active[profile] or state["athlete"] != api.cfg["athlete_id"]:
                raise journal.Problem("The saved journal does not match the authorized profile.")
            for name, rows in selected:
                report(name, profile, rows, active, api)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("titles", nargs="*", default=["Cycling the Ohio to Erie Trail", "East Africa"])
    parser.add_argument("--live", action="store_true", help="Read the selected activities' photo lists from Strava.")
    args = parser.parse_args()
    try:
        check(args.titles, args.live)
    except BlockingIOError:
        raise SystemExit("A sync is running. Retry after it finishes.")
    except journal.Problem as exc:
        raise SystemExit(str(exc))
    except (OSError, KeyError, TypeError, ValueError, EOFError):
        raise SystemExit("Could not verify the selected journals or lists. Check local access and the connection.")
