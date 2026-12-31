# The Long Way · Family travel journal

**Open [The-Long-Way.html](../TravelLibrary/The-Long-Way.html) on the Mac.** It starts with Mammoth’s heatmap. Select a sport and a winter, open a visit to explore its routes, or choose **World map** to browse the full journal. Use **Destinations** to return with the filters intact.

This journal is for Mom and Dad’s hiking, biking, and skiing trips. Start with a place, choose a visit, and explore the recorded routes. A photo can open at the point where they took it, and the whole trip should also have a gallery with captions and videos.

## Where things stand

The last project review was December 30, 2026. The project lives in [Fratamicoj/website](https://github.com/Fratamicoj/website). On the Mac, `website/` and `TravelLibrary/` are siblings. The links into the library work locally.

| Open | What it shows |
| --- | --- |
| [The-Long-Way.html](../TravelLibrary/The-Long-Way.html) | Family edition with the destination index, heatmaps, world map, and visit pages together |
| [Destinations.html](../TravelLibrary/Destinations.html) | Family destinations, seasonal filters, and links to visits |
| [Journal.html](../TravelLibrary/Journal.html) | World map, visit maps, individual routes, replay, and matched media |
| [Library.html](../TravelLibrary/Library.html) | Import results, files needing review, and links to the catalogs |
| [index.html](index.html) | The original website design with sample content |

The family previews are generated locally. On this Mac, the original `outputs/The-Long-Way.html` links to the refreshed family edition. The original samples remain in `outputs/The-Long-Way-Demo.html`. The maps are embedded in the family edition. Keep the library together for linked photos and videos. Refreshing them does not publish the site, sync GitHub, or replace the sample homepage. The initial 200 FIT files came from the repository’s `GarminActivities/` folder at commit `896818b`. The local library has its own copy. The repo remains public for now. The family plans to revisit visibility later.

## Current library

<!-- family-summary:start -->

**125 mapped outings** across **30 visits** from September 2025 to December 2026.

- **Recording files** — 200 total, 73 without a usable GPS path, 1 grouped with another recording, and 1 held for review.
- **Photos and videos** — 0 linked to outings and 0 unassigned.
- **Review queue** — 2 open items across recordings and media.

| Destination | Presentation | Visits | Outings |
| --- | --- | ---: | ---: |
| Mammoth Lakes | Season and year | 10 | 95 |
| San Diego | Local collection | 16 | 18 |
| Central Europe | Standalone trip | 1 | 5 |
| Bastrop &amp; Austin | Standalone trip | 1 | 3 |
| Bogotá | Standalone trip | 1 | 2 |
| Paso Robles | Standalone trip | 1 | 2 |

| Destination | Season | Year | Visits | Outings |
| --- | --- | --- | ---: | ---: |
| Mammoth Lakes | Winter | 2025–26 | 6 | 69 |
| Mammoth Lakes | Winter | 2026–27 | 2 | 22 |
| Mammoth Lakes | Summer & fall | 2025 | 1 | 2 |
| Mammoth Lakes | Summer & fall | 2026 | 1 | 2 |

| Destination | Activity across all seasons | Outings | Distinct days |
| --- | --- | ---: | ---: |
| Mammoth Lakes | Downhill | 63 | 61 |
| Mammoth Lakes | Hike &amp; walk | 12 | 11 |
| Mammoth Lakes | Cross-country | 9 | 8 |
| Mammoth Lakes | Snowshoe | 9 | 9 |
| Mammoth Lakes | Biking | 2 | 2 |

<!-- family-summary:end -->

[Source inventory](../TravelLibrary/Catalog/Sources.csv) · [Visits and routes](../TravelLibrary/Catalog/Visits.csv) · [Sports by season](../TravelLibrary/Catalog/SeasonSports.csv) · [Photo matches](../TravelLibrary/Catalog/PhotoMatches.csv) · [Review queue](../TravelLibrary/Catalog/Review.csv)

## How the family wants to tell the stories

- **Mammoth Lakes** gets one destination page. Choose **Winter** or **Summer & fall**, then a year or all years, then a visit. A winter spans New Year. Keep a hike on a ski vacation in the same album as the ski days. The first recorded local day determines the season. The current rule starts winter in November and summer in May, with up to four days between recorded dates in one visit.
- **Mammoth heatmaps** open on downhill skiing across all winters. Choose cross-country, snowshoe, hiking and walking, biking, or all sports when available. Hover over a visit to isolate it or open it to see the entire trip. **Fit all** restores outlying tracks. Each 25 m square gets one count per local outing date, even after multiple laps or recordings that day. Counts across sports can overlap. Downhill hides estimated climbs by default to reduce the effect of lift rides. **Include uphill sections** restores them. Visit maps keep the full route.
- **Central Europe** is one September 2026 journey with stops in Lucerne, Linz, Krems, and Český Krumlov. The dates and places in [Journeys.csv](../TravelLibrary/Journeys.csv) let later uploads join that journey.
- **Bogotá**, **Bastrop & Austin**, and **Paso Robles** each have their own album. Use a standalone trip for a new destination unless it deserves a recurring collection.
- **San Diego** lives in a separate local collection. This keeps regular outings accessible without filling the travel highlights with nearby routes.
- **One shared outing gets one route.** Keep both parents’ original recordings and combine their photos. Exact file copies collapse automatically. Compare timing, overlap, distance, sport, and path shape for different recordings. Keep uncertain pairs separate for review. Repeating a favorite route on another day counts as another outing.

## Adding another batch

1. Put both parents’ FIT, GPX, or TCX files in [Tracks](../TravelLibrary/Tracks/). Subfolders are fine. Put Garmin or Strava export ZIPs in [Exports](../TravelLibrary/Exports/). Alternatively, [AddFiles.command](../TravelLibrary/AddFiles.command) copies selected files or a folder of GPS tracks and runs the refresh.
2. Put photos, videos, and same-name caption text files in [Media](../TravelLibrary/Media/). For example, pair `ridge.jpg` with `ridge.txt`. The importer uses capture time and GPS when available. A known outing can keep a photo in its gallery even when there is no reliable map pin.
3. After copying files or changing rules, run [Refresh.command](../TravelLibrary/Refresh.command). It scans the full library again, rebuilds the family edition, and updates the tables in this guide. Check the review queue, open a visit, and verify its map and gallery.
4. Correct any mismatches in the tables below and refresh again. The generated HTML and catalog reports are replaced each time.

| To change | Edit |
| --- | --- |
| Destination radius, time zone, seasonal months, visit gap, or layout | [Places.csv](../TravelLibrary/Places.csv) |
| A trip spanning several places and a date range | [Journeys.csv](../TravelLibrary/Journeys.csv) |
| A particular recording’s trip, title, person, or sport, or undo a merge with `separate=yes` | [Trips.csv](../TravelLibrary/Trips.csv) |
| A caption, recording match, time, coordinates, or route position from 0 to 1 | [Captions.csv](../TravelLibrary/Captions.csv) |

**Data sources.** Garmin’s activity-list CSV can supply dates and titles. A map needs an actual track. The full Garmin archive was requested. Add it when available, then use Strava exports to fill gaps. [ImportWatch.command](../TravelLibrary/ImportWatch.command) attempts up to 100 GPS recordings still on a connected watch. The USB reader was tested with simulated transfers. [Journal.command](Journal.command) is a separate, optional private Strava reader with weekly sync. That sync is independent of the family website.

## Next work

1. Review the January 16, 2026 outing with the family. Both recordings indicate cross-country while one filename suggests snowshoe. If necessary set `kind` to `Snowshoe` for both rows in `Trips.csv`, then refresh. Check a few uphill sections against the original visit maps.
2. Add the remaining activity history and the first set of family photos, captions, and videos. Check a shared outing, a repeat route, and a trip across New Year.
3. Review the public version with the family before publishing it. Decide which routes and photos to share and revisit repository visibility.

## Keeping this guide current

The default [library refresh](family_library.py) updates only the marked **Current library** summary. The figures come from the generated catalogs. Changes to the project status, design decisions, or next steps belong in the surrounding text. Keep personal coordinates, raw filenames, and credentials out of the guide.

See [README.md](README.md) for setup and commands. [tracks.py](tracks.py) reads recordings, [cluster.py](cluster.py) groups visits, [heatmap.py](heatmap.py) computes coverage, [destinations.py](destinations.py) builds the family edition, and [src/](src/) contains the website source. Run `/usr/bin/python3 -B -m unittest -q`, `node test_heatmap.cjs`, and `node build.cjs --check` from the repo to verify changes.
