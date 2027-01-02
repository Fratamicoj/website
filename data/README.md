# Family data

Open **local** in Finder for working files. It links to the sibling [TravelLibrary](../../TravelLibrary/) on this Mac. The default import creates the shortcut. Git ignores it. Keep a backup of that library, including its CSV files. Cloning the website alone cannot restore the private library.

## Where new files go

| Source | Mom | Dad |
| --- | --- | --- |
| Garmin FIT, GPX, or TCX | `local/Tracks/mom/garmin/` | `local/Tracks/dad/garmin/` |
| Strava FIT, GPX, or TCX | `local/Tracks/mom/strava/` | `local/Tracks/dad/strava/` |
| Garmin account ZIP | `local/Exports/mom/garmin/` | `local/Exports/dad/garmin/` |
| Strava account ZIP | `local/Exports/mom/strava/` | `local/Exports/dad/strava/` |
| Photos, videos, and caption files | `local/Media/mom/` | `local/Media/dad/` |

Gzipped tracks also work. Leave a ZIP intact so its activity table can connect photos to the correct recordings. A mixed folder under Tracks works for older batches. The person and service folders make identical filenames easier to distinguish. Add a new subfolder for each batch if filenames repeat.

Open [index.html](../index.html) to browse. Use [Process.command](../Process.command) for permanent imports. With both temporary journals active, [Adventures.command](../Adventures.command) also rebuilds their combined preview. For new originals, keep a caption in a text file next to its photo, such as `ridge.txt` with `ridge.jpg`. See the [scripts guide](../scripts/README.md) for the matching reports.

Keep each export’s modification time and use distinct ZIP names. When the same activity appears again, the importer uses the title from the newer ZIP. Explicit family corrections take priority.

## Editing the journal

| File | Purpose |
| --- | --- |
| [stories.json](stories.json) | Introductions and stories suitable for the website, including volunteering and hosting |
| [editorial-stories.json](editorial-stories.json) | Reviewed annual-letter introductions and year highlights; exact title/date matching, independent of media |
| [adventure-stories.md](adventure-stories.md) | Reusable Markdown companion and source register |
| `local/Adventures.csv` | Names, regions, inclusive dates, areas, short stops, highlights, return visits, and regional map pins |
| `local/Places.csv` | Recurring places, time zones, seasons, and visit boundaries |
| `local/Journeys.csv` | Date ranges that join several places in one trip |
| `local/Trips.csv` | Overrides for individual recordings, including `separate=yes` |
| `local/Captions.csv` | Captions and corrections to recording matches or map positions |
| `local/Catalog/` | Generated reports and thumbnail cache. Edit the input tables above to correct a result. |

A common `destination` links dated visits from their albums and their map previews. They share one card and one dot. Each visit keeps its date and link. The [grouping list](adventure-groups.csv) uses original names and starting months to collect dated visits, add local outings to seasonal albums, or include a stop in a longer journey. Change `title` to rename an adventure. The [adventure title list](adventure-titles.csv) pairs a trip’s original name and starting month with the title shown on the site. Use it for selected visits with a clear focus, such as **Cycling the California Coast**. Keep the `destination` shared across related visits. The `region` appears alongside it. A regional `map_pin` is a latitude and longitude separated by a space. Leave it blank for a trip that should only appear once original tracks arrive.

The [garmin](garmin/) folder holds the 200 watch files already tracked in Git. The importer copies missing files into the local library and verifies existing copies. Use the local folders for every new batch.

## Private development files

`development/` is a generated directory ignored by Git. It contains a manifest, per-album scripts, cached records, and a single copy of each distinct media file. The January 1 albums reference about 10.5 GiB of distinct media. Leave extra space for cached files. Keep this directory off public servers. Opening the HTML from disk reads the manifest, then loads full albums as needed.

[adventure-summary.csv](development/adventure-summary.csv) lists the current local albums, first and last activity dates, related visits, and totals. Refreshing the local site replaces this report. Make changes in `local/Adventures.csv` or `local/Places.csv` to keep them.

`development/selection.json` lists cover candidates by adventure. To change a choice, set the corresponding key in `development/covers.json` to the selected filename without its extension, then refresh. Only photos in the adventure qualify. Preserve that small override file when rebuilding from scratch. The source photos remain unchanged.

## Rebuilding from all activities

Use `TravelLibrary/Tracks/` as the single source folder, with any number of subfolders. Alternatively select a directory with **AddFiles.command** to copy supported GPS files. Keep the original directory outside the repository. **Refresh.command** scans every source, compares the path shape and timing of shared outings, and rebuilds the journal. Originals stay on disk. Return visits on different dates remain distinct. GPS-free files are indexed in `Catalog/Sources.csv` and never produce map dots. Traces with fewer than ten points and less than 30 meters wait for review.

`processing/cluster.py` groups different sports in the same visit. The optional local GeoNames city list shipped with `reverse_geocoder` helps name unfamiliar places. To use another copy, set `JOURNAL_CITIES` to the path of its `rg_cities1000.csv`. All lookups stay offline. Review nearest-town names before sharing.

- `Places.csv` defines named regions with a center, radius in kilometers, IANA time zone, and layout. The closest matching region relative to its radius wins based on nine samples along the route. Choose `trip` for individual visits, `seasonal` for a single destination with season and year filters, `local` for a secondary collection grouped by day, or `archive` for a collapsed list. Set `winter_from` and `summer_from` to month numbers. The first local date sets the visit's season. Across New Year, December and January belong to the same winter. Set `gap_days` for the maximum days between recorded dates on the same visit.
- `Journeys.csv` groups named places on a multi-stop trip. Use a unique trip title, inclusive ISO dates, and place names separated by a vertical bar. Future recordings that match those dates and places join the journey. An explicit trip in `Trips.csv` takes precedence.
- Other destinations use GPS proximity within 45 km or connecting endpoints within 15 km and a gap of at most three calendar days. With no time zone rule, dates use UTC. `Catalog/Visits.csv` lists the suggested visits, dates, primary recordings, and basis for grouping. Edit the rules above and refresh to revise them.

### Shared recordings and seasonal heatmaps

Identical file contents count once, including gzip copies. Two recordings of the same outing can also match if the starts are within five minutes, the times overlap by at least 85% of the longer recording, and the shorter path is at least 88% as long. The importer compares 31 positions at equal fractions along the routes. The median separation must be at most 75 m, and at least 29 positions must be within 190 m. Conflicting winter sports and borderline matches stay separate for review. Both originals remain available for matching media. A later visit to the same trail is a new outing.

Seasonal places use one fixed 25 m grid per place. Each square counts distinct local start dates among the selected activities. The heatmap uses the original track points and skips gaps over 250 m or two minutes. The downhill filter estimates climbs from elevation over roughly 80 m, so it can miss lift rides or hide real skiing. Toggle **Include uphill sections** for full coverage. The individual visit map always includes uphill sections. Heatmap data is cached locally in `Catalog/Coverage/`. See `Catalog/SeasonSports.csv` for counts by season, year, and sport.

The watch’s recorded sport takes precedence over a filename hint. For generic FIT profiles the importer can recognize a named snowshoe profile. Correct the `kind` column of `Trips.csv` with `Downhill`, `Cross-country`, or `Snowshoe` as needed. Correct both recordings of a shared outing together. Check `Catalog/Review.csv` after refreshing.

### Editing a match

- `Trips.csv` accepts a filename or a relative path under Tracks. Use the same trip name for multiple outings, including different sports, or add a title, region, person, or sport. Set `separate` to `yes` to undo a merge.
- `Captions.csv` accepts a filename or path under Media, a caption, and optionally a recording filename under `track`. Use `taken_at` with an ISO timestamp including its UTC offset, GPS coordinates, or `at` with a number between 0 and 1 for a fraction of a specified track. A known recording with no reliable pin keeps the photo in the gallery. An ambiguous match waits for review.
- `Catalog/` contains generated tables, match reasons, and local previews. Make corrections in the two editable CSVs above. The importer regenerates the reports on every refresh. Data with no time zone uses GPS or a manual match unless a zone is supplied for the current run.
