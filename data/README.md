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

Open [index.html](../index.html) to browse. Use [Adventures.command](../Adventures.command) to refresh after new files arrive. Leave the two saved journals in place. For new originals, keep a caption in a text file next to its photo, such as `ridge.txt` with `ridge.jpg`. See the [scripts guide](../scripts/README.md) for the matching reports.

## Editing the journal

| File | Purpose |
| --- | --- |
| [stories.json](stories.json) | Introductions and stories suitable for the website, including volunteering and hosting |
| `local/Adventures.csv` | Names, regions, inclusive dates, areas, short stops, highlights, return visits, and regional map pins |
| `local/Places.csv` | Recurring places, time zones, seasons, and visit boundaries |
| `local/Journeys.csv` | Date ranges that join several places in one trip |
| `local/Trips.csv` | Overrides for individual recordings, including `separate=yes` |
| `local/Captions.csv` | Captions and corrections to recording matches or map positions |
| `local/Catalog/` | Generated reports and thumbnail cache. Edit the input tables above to correct a result. |

A common `destination` links dated visits from their albums and their map previews. They share one card and one dot. Each visit keeps its date and link. The [grouping list](adventure-groups.csv) uses original names and starting months to collect dated visits, add local outings to seasonal albums, or include a stop in a longer journey. Change `title` to rename an adventure. The [adventure title list](adventure-titles.csv) pairs a trip’s original name and starting month with the title shown on the site. Use it for selected visits with a clear focus, such as **Cycling the California Coast**. Keep the `destination` shared across related visits. The `region` appears alongside it. A regional `map_pin` is a latitude and longitude separated by a space. Leave it blank for a trip that should only appear once original tracks arrive.

The [GarminActivities](../GarminActivities/) folder holds the 200 watch files already tracked in Git. The importer copies missing files into the local library and verifies existing copies. Use the local folders for every new batch.

## Private development files

`development/` is a generated directory ignored by Git. It contains a manifest, per-album scripts, cached records, and a single copy of each distinct media file. The January 1 albums reference about 10.5 GiB of distinct media. Leave extra space for cached files. Keep this directory off public servers. Opening the HTML from disk reads the manifest, then loads full albums as needed.

[adventure-summary.csv](development/adventure-summary.csv) lists the current local albums, first and last activity dates, related visits, and totals. Refreshing the local site replaces this report. Make changes in `local/Adventures.csv` or `local/Places.csv` to keep them.

`development/selection.json` lists cover candidates by adventure. To change a choice, set the corresponding key in `development/covers.json` to the selected filename without its extension, then refresh. Only photos in the adventure qualify. Preserve that small override file when rebuilding from scratch. The source photos remain unchanged.
