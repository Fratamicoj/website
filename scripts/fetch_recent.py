"""Check both athletes' recent GPS activity lists against their imported Strava exports."""
import argparse
import fcntl
import os
import sys
import time

from processing.history import records
from scripts.family_library import DEFAULT, files, provenance
import strava_sync as journal


def exported_ids(root):
    """An ID in an export indicates coverage of the list, not a verified route or photo."""
    found = {"mom": set(), "dad": set()}
    for path in files(root / "Tracks"):
        if path.name.lower() != "activities.csv":
            continue
        person, source = provenance(path.relative_to(root))
        if person in found and source == "strava":
            found[person].update(row["activityid"] for row in records(path) if row.get("activityid"))
    return found


def check(root, days):
    end = int(time.time()) + 1
    seen = exported_ids(root)
    meters = {}
    athletes = set()
    failed = False
    previous = journal.PROFILE
    try:
        for profile, name in (("mom", "Susan"), ("dad", "John")):
            journal.select_profile(profile)
            try:
                if not journal.ACCOUNT.is_file():
                    raise journal.Problem(f"Connect the {profile} profile in Journal.command first.")
                with (journal.ROOT / "sync.lock").open("a") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    api = journal.APIClient()
                    athlete = int(api.cfg["athlete_id"])
                    if athlete in athletes:
                        raise journal.Problem("Both profiles point to the same athlete. Check the connections.")
                    athletes.add(athlete)
                    api.meter = meters.setdefault(int(api.cfg["client_id"]), api.meter)
                    recent = {str(int(row["id"])) for row in journal.visible_activities(
                        api, after=end - days * 86400 - 1, before=end) if journal.has_gps(row)}
                missing = len(recent - seen[profile])
                print(f"{name} · {len(recent)} recent GPS activities · {missing} absent from imported Strava lists")
                if missing:
                    print(f"  Add a new account ZIP to {root / 'Exports' / profile / 'strava'}")
            except (journal.Problem, OSError, KeyError, TypeError, ValueError) as error:
                failed = True
                message = str(error) if isinstance(error, journal.Problem) else "Check the profile and try again when other syncs finish."
                print(f"{name} · {message}", file=sys.stderr)
    finally:
        journal.select_profile(previous)
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=journal.days, default=35, help="Look back 1–90 days (default 35)")
    args = parser.parse_args()
    os.umask(0o077)
    print(f"Last {args.days} days · activity lists only. No API activities are saved.")
    return check(DEFAULT, args.days)


if __name__ == "__main__":
    sys.exit(main())
