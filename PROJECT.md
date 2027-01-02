# Fratamico Adventures · Family travel journal

**Open [index.html](index.html) at the top of the website repository.** The dotted world map opens with the most recent trip highlighted. The trip’s photo appears when available. Otherwise the cover shows an outline of its routes. Click a pin or use the arrows to preview another trip. Choose **Explore trip** to see its routes or **Explore seasons** for a recurring destination.

This journal is for John and Susan’s hiking, biking, and skiing trips. Start with a place, choose a visit, and explore the recorded routes. A photo can open at the point where they took it, and the whole trip should also have a gallery with captions and videos.

## Where things stand

The last project review was December 31, 2026. The project lives in [Fratamicoj/website](https://github.com/Fratamicoj/website). On the Mac, `website/` and `TravelLibrary/` are siblings. The links into the library work locally.

| Open | What it shows |
| --- | --- |
| [index.html](index.html) | Family homepage prepared for GitHub Pages with real trips, visit dates, routes, and seasonal maps |
| [Preview.html](../TravelLibrary/Preview.html) | Local preview of every import with matched photos and videos |
| [Library.html](../TravelLibrary/Library.html) | Import results, files needing review, and links to the catalogs |
| [demo.html](examples/demo.html) | Sample content and the manual trip editor |

On this Mac, the project folder also has an `index.html` shortcut to the repository homepage. `TravelLibrary/` holds the working data and preview. `Archive/` keeps earlier drafts, research, and generated design assets outside Git.

The family site is generated locally. Keep the library together for linked photos and videos. The world map, GPS traces, and Mammoth ski runs and lifts are embedded. Online, each trip, replay, seasonal heatmap, and map preview can show OpenStreetMap geography. The browser requests visible map tiles from OpenFreeMap, which reveals the approximate map area. The refresh reads family files locally and sends no tracks, captions, or photos to the tile service. When tiles are unavailable, the recorded routes still work. Choose **Retry** to reload the map.

Map credits sit at the lower right below each local map. The two links credit OpenStreetMap and OpenMapTiles. Each grid of map previews shares one line. The dotted world map stays clear. The [README](README.md#homepage-and-maps) and the Mammoth data retain source and license details.

The family chose to publish the real trips and maps. An ordinary refresh updates the local preview and this summary. The [publication step](README.md#updating-the-site) prepares the repository homepage with precise map geometry and trip dates, omitting exact recording times and local media. The [Pages workflow](.github/workflows/pages.yml) deploys only that file after a push to `main`. The original 200 FIT files from commit `896818b` remain in the public repository. The local library has its own verified copies.

The activity filters share [one icon set](src/icons.js) with the seasonal maps. All uses a grid, Mixed uses crossing arrows, Downhill shows a crouched skier, Cross-country shows a skier striding on flat terrain, and Snowshoe shows a bound snowshoe. Hiking and Biking use a hiker and a bicycle.

## Current library

<!-- family-summary:start -->

**6 homepage cards** · **125 mapped outings** across **27 visits** from September 2025 to December 2026.

- **Recording files** — 200 total, 73 without a usable GPS path, 1 grouped with another recording, and 1 held for review.
- **Photos and videos** — 0 linked to outings and 0 unassigned.
- **Review queue** — 2 open items across recordings and media.

| Destination | Presentation | Visits | Outings |
| --- | --- | ---: | ---: |
| Mammoth Lakes | Season and year | 10 | 95 |
| San Diego | Season and year | 13 | 18 |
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
| San Diego | Winter | 2025–26 | 5 | 8 |
| San Diego | Winter | 2026–27 | 1 | 2 |
| San Diego | Summer & fall | 2025 | 4 | 5 |
| San Diego | Summer & fall | 2026 | 3 | 3 |

| Destination | Activity across all seasons | Outings | Distinct days |
| --- | --- | ---: | ---: |
| Mammoth Lakes | Downhill | 63 | 61 |
| Mammoth Lakes | Hike &amp; walk | 12 | 11 |
| Mammoth Lakes | Cross-country | 9 | 8 |
| Mammoth Lakes | Snowshoe | 9 | 9 |
| Mammoth Lakes | Biking | 2 | 2 |
| San Diego | Hike &amp; walk | 14 | 12 |
| San Diego | Biking | 4 | 4 |

<!-- family-summary:end -->

[Source inventory](../TravelLibrary/Catalog/Sources.csv) · [Visits and routes](../TravelLibrary/Catalog/Visits.csv) · [Sports by season](../TravelLibrary/Catalog/SeasonSports.csv) · [Photo matches](../TravelLibrary/Catalog/PhotoMatches.csv) · [Review queue](../TravelLibrary/Catalog/Review.csv)

## How the family wants to tell the stories

- **Tandem logo.** The family chose D, with Susan riding behind John. Her short hair sweeps back. The header, footer, and destinations share [the two riders](src/tandem.svg). The [favicon](src/favicon.svg) uses thicker lines at 16 pixels. Both SVGs are embedded in the HTML. Keep option A, the bike from Sydney, as an alternate [logo](src/alternates/tandem-a.svg) and [favicon](src/alternates/tandem-a-favicon.svg).
- **Use John and Susan** in stories, album titles, links, and journal headings. Keep the existing import folders and Strava profile IDs unchanged. Preserve original captions and recorded activity titles.
- **The homepage features trips.** Each standalone trip has one card, globe location, and album containing all its routes and photos. A return visit stays distinct unless the place uses the seasonal layout. Each seasonal destination has one card and one map location across all years. Every trip pin stays at its own map coordinates at all zoom levels. Nearby dots can overlap. Clicking an overlap selects the closest center. Use the arrows or keyboard to reach trips at the same point. The newest recorded local date sets the order. The next-trip button follows the same list.
- **Mammoth Lakes** gets one destination page. Choose **Winter** or **Summer & fall**, then a year or all years, then a visit. A winter spans New Year. Keep a hike on a ski vacation in the same album as the ski days. The first recorded local day determines the season. The current rule starts winter in November and summer in May, with up to four days between recorded dates in one visit.
- **Mammoth heatmaps** open on downhill skiing across all winters. Choose cross-country, snowshoe, hiking and walking, biking, or all sports when available. Hover over a visit to isolate it or open it to see the entire trip. **Fit all** restores outlying tracks. Each 25 m square gets one count per local outing date, even after multiple laps or recordings that day. Counts across sports can overlap. Downhill hides estimated climbs by default to reduce the effect of lift rides. **Include uphill sections** restores them. Visit maps keep the full route.
- **Central Europe** is one September 2026 journey with stops in Lucerne, Linz, Krems, and Český Krumlov. The dates and places in [Journeys.csv](../TravelLibrary/Journeys.csv) let later uploads join that journey.
- **Bogotá**, **Bastrop & Austin**, and **Paso Robles** each have their own album. Use a standalone trip for a new destination unless it deserves a recurring collection.
- **San Diego** has a single seasonal destination like Mammoth, with a gap of up to three days between activities in a visit. Select **Summer & fall** to compare biking and walking routes. Both places use the local calendar in California. To add another recurring place, set its layout to `seasonal` in `Places.csv`.
- **One shared outing gets one route.** Keep both parents’ original recordings and combine their photos. Exact file copies collapse automatically. Compare timing, overlap, distance, sport, and path shape for different recordings. Keep uncertain pairs separate for review. Repeating a favorite route on another day counts as another outing.

- **The header follows the selected adventure.** A lighter tint lets the cover photo show through behind the dotted world map on wider screens. On phones the map sits below the photo. The pictures in `pics/` stay separate from the header and albums.
- **About us** opens with John and Susan and their tandem at Sydney Harbour Bridge. Two smaller photos show them riding past red cliffs and beside the water. On phones these sit below the Sydney picture. The three web copies in `data/about/` load when the panel opens. Keep this folder with the local site and the originals in `pics/`. If the photos are unavailable, the panel uses the first adventure cover.

## Photos for the public site

Follow [the release guide](scripts/PHOTO_RELEASE.md) for the AWS access check, upload, GitHub Pages deployment, live verification, and recovery. Use the named family profile only. The family profile `fratamico-adventures` is configured on Lauren’s Mac in `us-east-2`. The read-only `--check-access` command checks identity, bucket ownership, and one planned key in S3. The release confirms write access by uploading one missing approved photo and verifying its exact bytes through CloudFront before uploading the rest. A failed simulation alone does not establish a bucket policy problem.


The photo selection is what appears in [index.html](index.html) on this Mac. [John’s photo workflow](scripts/README.md#reviewing-and-publishing-photos) keeps the album order and cover choices. Each photo keeps its own caption, activity title, and recorded coordinates even if the same picture appears elsewhere. Keep family writing verbatim. A shared route displays both titles when they differ. The local viewer shows capture times and a Google Maps link for photos with GPS. Route estimates never replace missing coordinates.

| Location | Contents |
| --- | --- |
| GitHub and Pages | Site code and generated homepage. The default page has maps. An explicit verified photo build adds image references, covers, album order, captions, activity titles, and available photo coordinates. All included details are public. |
| S3 and CloudFront | Optimized JPEGs for thumbnails, covers, and large views. Identical images share one object per distinct size. |
| Private family library and local preview | Original files, imported activity descriptions, precise times, videos, private records, and working files. Keep a separate backup of family originals and writing. The local preview expires. |

The January 1 offline check covered 133 adventures, 130 covers, and 13,784 photo placements from 13,754 distinct pictures. It found 838 nonempty photo captions, 13,784 activity title associations, and 5,068 recorded photo locations. The offline plan includes 27,751 optimized album files plus three About us photos (435 KB), totaling 7.89 GB before any remote skips. The public snapshot still has maps only. No photo upload or deployment has taken place. Only a verified image collection can be included with `scripts/build_site.py --index-photos`.

## Adding another batch

1. Put both parents’ FIT, GPX, or TCX files in [Tracks](../TravelLibrary/Tracks/). Subfolders are fine. Put Garmin or Strava export ZIPs in [Exports](../TravelLibrary/Exports/). Alternatively, [AddFiles.command](../TravelLibrary/AddFiles.command) copies selected files or a folder of GPS tracks and runs the refresh.
2. Put photos, videos, and same-name caption text files in [Media](../TravelLibrary/Media/). For example, pair `ridge.jpg` with `ridge.txt`. The importer uses capture time and GPS when available. A known outing can keep a photo in its gallery even when there is no reliable map pin.
3. After copying files or changing rules, run [Refresh.command](../TravelLibrary/Refresh.command). It scans the full library again, rebuilds the local preview, and updates the tables in this guide. Check the review queue, open a visit, and verify its map and gallery.
4. Correct any mismatches in the tables below and refresh again. The generated HTML and catalog reports are replaced each time.

| To change | Edit |
| --- | --- |
| Destination radius, time zone, seasonal months, visit gap, or layout | [Places.csv](../TravelLibrary/Places.csv) |
| A trip spanning several places and a date range | [Journeys.csv](../TravelLibrary/Journeys.csv) |
| A particular recording’s trip, title, person, or sport, or undo a merge with `separate=yes` | [Trips.csv](../TravelLibrary/Trips.csv) |
| A caption, recording match, time, coordinates, or route position from 0 to 1 | [Captions.csv](../TravelLibrary/Captions.csv) |

**Data sources.** Garmin’s activity-list CSV can supply dates and titles. A map needs an actual track. The full Garmin archive was requested. Add it when available, then use Strava exports to fill gaps. [ImportWatch.command](../TravelLibrary/ImportWatch.command) attempts up to 100 GPS recordings still on a connected watch. The USB reader was tested with simulated transfers. [Journal.command](Journal.command) is a separate, optional private Strava reader with weekly sync. That sync is independent of the family website.

## Next work

Verify that the About us panel uses the album cover until the three verified images are available.

- Follow the [photo release guide](scripts/PHOTO_RELEASE.md) to confirm the named AWS profile, verify the CloudFront assets, and check the deployed homepage. Keep the maps-only build until the upload succeeds.

1. Confirm live basemap delivery on a networked browser. Local checks covered vector tile decoding, map alignment, offline ski features, credit links, overlapping world map pins, and navigation. Review the January 16, 2026 outing with the family. Both recordings indicate cross-country while one filename suggests snowshoe. If necessary set `kind` to `Snowshoe` for both rows in `Trips.csv`, then refresh. Check a few uphill sections against the original visit maps.
2. Add the remaining activity history and the first set of family photos, captions, and videos. Check a shared outing, a repeat route, and a trip across New Year. Confirm that the Across America ride links to John’s rides and that the Mission Trails and W&OD stories credit Susan.
3. Verify the tandem in the live header, footer, destinations, and browser tab after deployment. Choose which photos to publish and revisit visibility of the original recordings.

## Keeping this guide current

The default [library refresh](scripts/family_library.py) updates only the marked **Current library** summary. The figures come from the generated catalogs. Changes to the project status, design decisions, or next steps belong in the surrounding text. Keep personal coordinates, raw filenames, and credentials out of the guide.

See [README.md](README.md) for setup and commands. [tracks.py](processing/tracks.py) reads recordings, [cluster.py](processing/cluster.py) groups visits, [heatmap.py](processing/heatmap.py) computes coverage, [destinations.py](processing/destinations.py) builds the family edition, and [src/](src/) contains the website source. Run `/usr/bin/python3 -B -m unittest -q`, `node tests/test_heatmap.cjs && node tests/test_maps.cjs && node tests/test_public.cjs`, and `node build.cjs --check` from the repo to verify changes.
