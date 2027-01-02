# Fratamico Adventures

Open [index.html](index.html) in a browser to explore the family’s real trips. The site starts on the world map. Choose a destination for its visit maps, routes, and replays. Mammoth Lakes and San Diego also have seasonal heatmaps.

In the updated gallery, choose a year on the left or swipe across years on a phone. After visiting an album, use Back or **All adventures** to return to the same card and search results.

Copy an adventure link such as `#adventure/cycling_across_america` to open the entire trip. Copy its map link, `#where_we_went/cycling_across_america`, to go to the map. A year link such as `#adventures/2026` opens that year in the gallery.

To watch the East Africa highlight on this Mac, run `./PreviewHighlights.command` and leave Terminal open. The hosted page plays the video directly.

See [PROJECT.md](PROJECT.md) for current trip counts, grouping decisions, and the review queue.

## Updating the site

For photos, follow the [release guide](scripts/PHOTO_RELEASE.md). The ordinary map build omits photos. Use the verified photo build to keep an existing gallery.

1. Add GPS files, exports, or photos to the local library as described [below](#gps-library-for-the-family).
2. Double-click **Refresh.command** and check the local **Preview.html** and **Library.html**. New imports stay on the Mac until you prepare and commit a public snapshot.
3. To update the public maps after review, run `/usr/bin/python3 -B scripts/family_library.py --prepare-site` in this repository. This replaces the root `index.html` with all mapped trips, including visit dates, route names, and precise coordinates. It leaves out exact recording times, photo captions, and media files.
4. Open `index.html` and run `node tests/test_public.cjs`. Review and commit the prepared homepage. A push to `main` triggers [GitHub Pages](.github/workflows/pages.yml), which checks the family site and serves only that HTML file.

### Repository layout

- [index.html](index.html) is the family homepage. The world map and routes are embedded. Street and trail backgrounds load online.
- [src/](src/) contains the website templates, styles, scripts, fonts, map assets, and sample media. Start with [page.html](src/page.html), [atlas.js](src/atlas.js), and [icons.js](src/icons.js).
- [processing/](processing/) reads tracks, groups outings, matches media, and generates the family edition.
- [tests/](tests/) covers the website, imports, and optional sync.
- [examples/demo.html](examples/demo.html) is the standalone editor and template with eight sample trips. Try Corsica for three rides with photos. Find the credits under **Sample sources**.
- [scripts/family_library.py](scripts/family_library.py) updates the local collection. [Journal.command](Journal.command) and [strava_sync.py](strava_sync.py) are separate tools for optional private Strava sync.

After editing `src/`, run `node build.cjs` with Node.js 18 or newer to rebuild the demo template. Run `node build.cjs --check` to confirm it matches the sources, then refresh the family preview. Rebuild the public snapshot separately when ready.

This repository is public. The original 200 recordings in `GarminActivities/` remain accessible through GitHub even though the Pages deployment excludes them. Keep new recordings, private media, and credentials outside the checkout.

## GPS library for the family

Run `/usr/bin/python3 -B scripts/family_library.py` from the checkout on a Mac with Python 3.9+ and the Xcode command line tools. This creates a private `TravelLibrary` directory next to the checkout. Keep that directory local. The original FIT files can contain health data and device information, and the route previews may reveal home addresses. These steps do not use an API, upload the library, or alter the prepared family homepage.

1. **From a watch** — Connect one Garmin, choose MTP or File Transfer if asked, and double-click `ImportWatch.command` in the library. The tool reads only FIT files in the Garmin Activity folder and keeps up to 100 distinct GPS recordings, newest first by available file dates. It never deletes files from the device. It can only copy what is still stored there. A drive visible in Finder works directly. MTP requires Homebrew's `libusb` and exclusive access to the transfer interface. Quit other transfer apps first. On a transfer error, reconnect and try again. A repeat import does not overwrite existing recordings.
2. **From an export** — Double-click `AddFiles.command` to select original FIT, GPX, TCX, their gzip versions, media, or ZIPs for either parent. For [Garmin Connect](https://connect.garmin.com/app/activities), select an activity, then the gear and **Export Original** or **Export to GPX**. Add the full [Garmin export ZIP](https://www.garmin.com/account/datamanagement/) once available. The list CSV is optional and has no route geometry. Strava account exports with activity files and media can be added later.
3. **From folders** — Alternatively, copy archives into `Exports/`, tracks into `Tracks/`, and photos, videos, and same-stem caption text files into `Media/`. Open `Refresh.command` after changing files. Content already extracted from an archive remains in the library even after removing the ZIP.
4. **Review** — Open `TravelLibrary/Preview.html` for the family edition with local media. Open `Library.html` for import totals, uncertain matches, and reports. Keep the preview and its media together.

### Rebuilding from all activities

Use `TravelLibrary/Tracks/` as the single source folder, with any number of subfolders. Alternatively select a directory with **AddFiles.command** to copy supported GPS files. Keep the original directory outside the repository. **Refresh.command** scans every source, compares the path shape and timing of shared outings, and rebuilds the journal. Originals stay on disk. Return visits on different dates remain distinct. GPS-free files are indexed in `Catalog/Sources.csv` and never produce map dots. Traces with fewer than ten points and less than 30 meters wait for review.

`processing/cluster.py` groups different sports in the same visit. The optional local GeoNames city list shipped with `reverse_geocoder` helps name unfamiliar places. To use another copy, set `JOURNAL_CITIES` to the path of its `rg_cities1000.csv`. All lookups stay offline. Review nearest-town names before sharing.

- `Places.csv` defines named regions with a center, radius in kilometers, IANA time zone, and layout. The closest matching region relative to its radius wins based on nine samples along the route. Choose `trip` for individual visits, `seasonal` for a single destination with season and year filters, `local` for a secondary collection grouped by day, or `archive` for a collapsed list. Set `winter_from` and `summer_from` to month numbers. The first local date sets the visit's season. Across New Year, December and January belong to the same winter. Set `gap_days` for the maximum days between recorded dates on the same visit.
- `Journeys.csv` groups named places on a multi-stop trip. Use a unique trip title, inclusive ISO dates, and place names separated by a vertical bar. Future recordings that match those dates and places join the journey. An explicit trip in `Trips.csv` takes precedence.
- Other destinations use GPS proximity within 45 km or connecting endpoints within 15 km and a gap of at most three calendar days. With no time zone rule, dates use UTC. `Catalog/Visits.csv` lists the suggested visits, dates, primary recordings, and basis for grouping. Edit the rules above and refresh to revise them.

### Homepage and maps

Open the generated `TravelLibrary/Preview.html` to start at the world map. The homepage, carousel, and next-trip link use one entry per trip, ordered by the last day of the visit. Recurring places such as Mammoth Lakes and San Diego use one entry across all seasons and years. Related visits share one dot and one card. Choose **See adventures** to open their dated list. Independent trips keep separate dots. Expand the map and zoom in to separate them, or use the arrows to browse every trip. The **Latest visit** button takes you directly to the newest visit. The standalone templates in this repository continue to use sample data.

The world dots use public domain [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) land polygons at 1:50 million. Local maps use data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [OpenFreeMap](https://openfreemap.org/) serves [OpenMapTiles](https://openmaptiles.org/) vector tiles for visible maps. The HTML reads the tiles locally. Requests reveal the approximate viewport to the tile service. They do not include the original tracks, photos, or captions. The separate private Strava API reader disables basemap requests.

The offline Mammoth overlay uses OSM runs, lifts, and landmarks from [Trailcheat](https://github.com/peptoklife/trailcheat/tree/main/ski/mammoth-mountain/data). The bundled data in `src/routeData.json` and `src/mammoth.json` uses latitude, longitude order. No server or API key is required to open a page. With no network, use the route overlays or try **Retry** after reconnecting.

### Shared recordings and seasonal heatmaps

Identical file contents count once, including gzip copies. Two recordings of the same outing can also match if the starts are within five minutes, the times overlap by at least 85% of the longer recording, and the shorter path is at least 88% as long. The importer compares 31 positions at equal fractions along the routes. The median separation must be at most 75 m, and at least 29 positions must be within 190 m. Conflicting winter sports and borderline matches stay separate for review. Both originals remain available for matching media. A later visit to the same trail is a new outing.

Seasonal places use one fixed 25 m grid per place. Each square counts distinct local start dates among the selected activities. The heatmap uses the original track points and skips gaps over 250 m or two minutes. The downhill filter estimates climbs from elevation over roughly 80 m, so it can miss lift rides or hide real skiing. Toggle **Include uphill sections** for full coverage. The individual visit map always includes uphill sections. Heatmap data is cached locally in `Catalog/Coverage/`. See `Catalog/SeasonSports.csv` for counts by season, year, and sport.

The watch’s recorded sport takes precedence over a filename hint. For generic FIT profiles the importer can recognize a named snowshoe profile. Correct the `kind` column of `Trips.csv` with `Downhill`, `Cross-country`, or `Snowshoe` as needed. Correct both recordings of a shared outing together. Check `Catalog/Review.csv` after refreshing.

### Editing a match

- `Trips.csv` accepts a filename or a relative path under Tracks. Use the same trip name for multiple outings, including different sports, or add a title, region, person, or sport. Set `separate` to `yes` to undo a merge.
- `Captions.csv` accepts a filename or path under Media, a caption, and optionally a recording filename under `track`. Use `taken_at` with an ISO timestamp including its UTC offset, GPS coordinates, or `at` with a number between 0 and 1 for a fraction of a specified track. A known recording with no reliable pin keeps the photo in the gallery. An ambiguous match waits for review.
- `Catalog/` contains generated tables, match reasons, and local previews. Make corrections in the two editable CSVs above. The importer regenerates the reports on every refresh. Data with no time zone uses GPS or a manual match unless a zone is supplied for the current run.

### Commands

```sh
/usr/bin/python3 -B scripts/family_library.py --watch --limit 100
/usr/bin/python3 -B scripts/family_library.py --open ~/Downloads/ride.gpx
/usr/bin/python3 -B scripts/family_library.py --timezone Europe/Paris
/usr/bin/python3 -B -m unittest -q
```

The USB interface is tested with simulated MTP responses. Device compatibility and the oldest available date depend on the watch. The library never counts a CSV row as a mapped activity.

## Optional Strava reader for Mac

## First run

1. Use the athlete’s own Mac login. Open [Strava API settings](https://www.strava.com/settings/api) while signed into that athlete’s Strava account. Strava currently requires a subscription to create an application. A new single-player app works for the account that created it.
2. Create or open a personal app. Give it a name such as Fratamico Adventures, use the authorization callback domain `localhost`, and complete the remaining fields truthfully. Keep the client ID and secret handy. Never put the secret in an HTML file, message, screenshot, or shared folder.
3. Double-click **Journal.command**. Choose **1** to try it once or **2** for a first sync plus Sunday updates. Enter the client ID and paste the secret in the hidden Terminal prompt. Sign in and approve read access in the browser. Only Strava sees your password.
4. When the journal opens, try **Explore trip**, then a route or photo. **Activities** lists everything in the requested date window, including entries without GPS. Click **View on Strava** for the source. The map includes activities with usable GPS only.
5. Later, double-click **Journal.command** and choose **3** to view, **4** to refresh, **6** to stop the schedule, or **8** to disconnect.

The included Python script uses only the standard library. Python 3.9 or later is required. If needed, use the [macOS installer](https://www.python.org/downloads/macos/). If Finder will not run the menu, open Terminal, type `cd ` with a space, drag the website folder onto Terminal, press Return, and run one of the following commands.

## Commands

| Purpose | Command |
| --- | --- |
| Connect and preview | `python3 strava_sync.py setup` |
| Connect, preview, and enable Sundays at 9 a.m. | `python3 strava_sync.py setup --weekly` |
| Connect including Only You activities and hidden map zones | `python3 strava_sync.py setup --include-private` |
| Set a shorter recurring window when connecting | `python3 strava_sync.py setup --days 10 --weekly` |
| Open the private journal | `python3 strava_sync.py view` |
| Force a refresh | `python3 strava_sync.py sync` |
| Inspect the last week without opening the viewer | `python3 strava_sync.py sync --days 7 --no-open` |
| View a past trip grouped by sport | `python3 strava_sync.py view --from 2025-06-08 --to 2025-06-20 --title "Corsica"` |
| Turn the schedule on or off | `python3 strava_sync.py weekly on` or `python3 strava_sync.py weekly off` |
| Check local status | `python3 strava_sync.py status` |
| Revoke authorization and delete local sync data | `python3 strava_sync.py disconnect` |

Dates are inclusive UTC calendar days. Replace the Corsica dates with your own. Without a title, each activity is its own entry. With a title, the viewer combines GPS activities of the same journal category in chronological order. Narrow the dates to exclude routine workouts. Walks appear under Hiking and snowboard activities under Skiing. Exact sport names appear in Activities.

## What sync does

- The default read permission covers Everyone and Followers activities and excludes privacy-zone data. The `--include-private` option requests wider read access. Neither mode requests write access.
- The script fetches the rolling 21-day window again, deduplicates activities by ID, and replaces the local snapshot. That picks up new activities, later photo additions, edits, and removals in the window. Choose a custom window up to 90 days for an older trip. It is a recent-activity viewer, with no permanent API archive.
- It requests GPS, time, and altitude streams. When unavailable, it can use a simplified route from the activity summary. Indoor and manual activities are listed separately. Strava may omit parts of a route.
- It tries the older owner-only activity photos endpoint and falls back to the primary photo from the current activity details API when a photo list is unavailable. Access, sizes, and metadata vary. It reads supported native photos, excluding video downloads and linked Instagram posts. It never sends the bearer token to image hosts. The viewer matches photos within the correct activity by coordinates and capture time when possible. Unplaced shots remain in the gallery. The photo count in Activities helps identify gaps.
- The reader caps transfers at 90 API calls per run, 10 MiB per image, and 96 MiB of encoded images per preview. If rate-limited, wait before retrying with fewer days. There is no attempt to bypass a quota or restricted endpoint.
- Sunday updates use a macOS LaunchAgent in the logged-in user session. The Mac needs internet access, a valid Python installation, and a logged-in account. The job runs when enabled if a refresh is due. A check on login and every six hours clears stale data and catches missed Sunday runs. Active sessions use local time. A sleeping or offline Mac can delay a run. Check status and the local job log after a missed update. Re-run `weekly on` if Python or the sync script changes.
- Without weekly mode, the preview stays in process memory. With weekly mode, a fresh default-window snapshot may be reused for 24 hours. Expired snapshots are excluded and cleaned up on the next local check. Custom date ranges and grouped views are temporary. The browser loads a self-contained page from a random loopback address with a random path. The preview server stops after 15 minutes, or press Control+C. The open page expires after 24 hours from fetch. Close private tabs after use. Use **view** to open the journal again.
- Authorization uses a browser callback on 127.0.0.1. The script refreshes expiring access tokens and replaces rotated refresh tokens. You may have to reconnect if access is revoked, the app changes, or the subscription lapses. An authorization error calls for **setup** again. Run one athlete’s account per macOS login. Setup replaces the saved account for this login. Disconnect first if changing athletes.

## Privacy and local files

The account file contains credentials in plaintext with owner-only filesystem permissions. Keep the Mac login private and exclude the following folders from sharing. Strava may collect usage information under its API Policy. This self-managed reader sends requests to Strava and photo hosts. There is no separate operator receiving the athlete’s data.

- Credentials, last successful refresh time, installed job copy, and job log live in `~/Library/Application Support/TheLongWaySync/`.
- The transient weekly cache lives in `~/Library/Caches/TheLongWaySync/`.
- The installed schedule lives at `~/Library/LaunchAgents/local.thelongway.weekly.plist`.

Use **disconnect** for revocation and local deletion. If you already revoked through [Connected Apps](https://www.strava.com/settings/apps), run `python3 strava_sync.py disconnect --local-only` and close private tabs. Do not send anyone those folders, the preview URL, the cache, or a saved copy of a private preview.

## A separate family website

Use original files from the GPS device or recording app, plus photos and videos you have permission to share. The API reader never feeds a public site. The API rules limit visibility and storage. Read the [API Agreement](https://www.strava.com/legal/api) and [API Policy](https://www.strava.com/legal/api_policy). [Strava’s own export options](https://support.strava.com/en-us/articles/15401919-how-do-i-export-my-strava-data) are also available for personal backups.

1. Prepare your originals. Trim home locations and sensitive sections first. If the site will be public, use shareable copies of photos and videos with sensitive metadata removed. You can place images by hand if you remove their GPS and times.
2. Open [demo.html](examples/demo.html) directly. Scroll to **Add trip**. Drop in one trip’s GPX or TCX files and media, check the automatically placed photos, adjust placements, and save. Choose **Save trip as HTML** on the new trip.
3. Put the individual trip HTML exports in a folder called **Trips** inside this package. Keep one export per trip. Run `python3 strava_sync.py build Trips`.
4. Open **Family-Journal.html**. The builder removes exact track timestamps and combines those trips into one offline website. It retains precise route coordinates, dates, names, captions, and the embedded media bytes, including any remaining EXIF. Review all of those before sharing. Rebuild with `python3 strava_sync.py build Trips --replace` after adding another trip. No upload is performed.

## Verification and references

Run `python3 -B -m unittest -v`, `node tests/test_maps.cjs`, `node tests/test_heatmap.cjs`, and `node tests/test_public.cjs` from the repository root for offline tests. These use simulated API responses, temporary files, and no network. The script has no embedded account or tokens.

- [Developer registration](https://developers.strava.com/docs/getting-started/)
- [OAuth scopes and token refresh](https://developers.strava.com/docs/authentication/)
- [Activity list, activity details, and streams](https://developers.strava.com/docs/reference/)
- [Earlier photo API documentation](https://strava.github.io/api/v3/activity_photos/)
- [Request limits](https://developers.strava.com/docs/rate-limits/)

