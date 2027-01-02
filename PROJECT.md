# Fratamico Adventures · Family travel journal

**Open [index.html](index.html) in the website folder.** The dotted world map opens first with the most recent adventure highlighted. Click a dot or use the arrows to preview another adventure. Select **See adventure** to open the selected trip’s routes and photos or **See adventures** to browse a recurring destination by season or visit. Below the map, **Our adventures** brings all the albums together in one gallery, newest year first.

Fratamico Adventures is a family album. A whole trip can have one map and gallery. Places we return to have stories about hosting, volunteering, and local traditions alongside seasons and activities. A story can stand on its own even if no one recorded it.

## Where things stand

The last project review was January 1, 2027. The project lives in [Fratamicoj/website](https://github.com/Fratamicoj/website). On the Mac, `website/` and `TravelLibrary/` are siblings. The links into the library work locally.

| Open | What it shows |
| --- | --- |
| [index.html](index.html) | Family homepage prepared for GitHub Pages with real trips, visit dates, routes, and seasonal maps |
| [Preview.html](../TravelLibrary/Preview.html) | Local preview of every import with matched photos and videos |
| [Library.html](../TravelLibrary/Library.html) | Import results, files needing review, and links to the catalogs |
| [demo.html](examples/demo.html) | Sample content and the manual trip editor |

On this Mac, the project folder also has an `index.html` shortcut to the repository homepage. `TravelLibrary/` holds the working data and preview. `Archive/` keeps earlier drafts, research, and generated design assets outside Git.

The family site is generated locally. Keep the library together for linked photos and videos. The world map, GPS traces, and Mammoth ski runs and lifts are embedded. Online, each trip, replay, seasonal heatmap, and map preview can show OpenStreetMap geography. The browser requests visible map tiles from OpenFreeMap, which reveals the approximate map area. The refresh reads family files locally and sends no tracks, captions, or photos to the tile service. When tiles are unavailable, the recorded routes still work. Choose **Retry** to reload the map.

Trip maps, regional maps, and seasonal heatmaps keep the background map visible whenever tiles are available. Only loading status, **Retry** if needed, and credits appear below the map. The two links at the lower right credit OpenStreetMap and OpenMapTiles. Each grid of map previews shares one line. The dotted world map stays clear. The [README](README.md#homepage-and-maps) and the Mammoth data retain source and license details.

The family chose to publish the real trips and maps. An ordinary refresh updates the local preview and this summary. The [publication step](README.md#updating-the-site) prepares the repository homepage with precise map geometry and trip dates, omitting exact recording times and local media. The [Pages workflow](.github/workflows/pages.yml) deploys only that file after a push to `main`. The original 200 FIT files from commit `896818b` remain in the public repository. The local library has its own verified copies.

Seasonal maps retain activity filters and [distinct icons](src/icons.js). The adventure grid has no category tabs or badges. Search includes places, dates, activities, and story text.

## Current library

<!-- family-summary:start -->

**90 homepage cards** · 6 with recorded routes and 84 with location maps · **125 mapped outings** across **27 visits** from September 2025 to December 2026.

- **Recording files** — 200 total, 73 without a usable GPS path, 1 grouped with another recording, and 1 held for review.
- **Photos and videos** — 0 linked to outings and 0 unassigned.
- **Review queue** — 2 open items across recordings and media.

| Destination | Presentation | Visits | Outings |
| --- | --- | ---: | ---: |
| Mammoth Lakes | Season and year | 10 | 95 |
| San Diego | Season and year | 13 | 18 |
| Cycling Central Europe | Standalone trip | 1 | 5 |
| Bastrop &amp; Austin | Standalone trip | 1 | 3 |
| Bogotá | Standalone trip | 1 | 2 |
| Paso Robles by Tandem | Standalone trip | 1 | 2 |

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
| Mammoth Lakes | Cycling | 2 | 2 |
| San Diego | Hike &amp; walk | 14 | 12 |
| San Diego | Cycling | 4 | 4 |

<!-- family-summary:end -->

[Source inventory](../TravelLibrary/Catalog/Sources.csv) · [Visits and routes](../TravelLibrary/Catalog/Visits.csv) · [Sports by season](../TravelLibrary/Catalog/SeasonSports.csv) · [Photo matches](../TravelLibrary/Catalog/PhotoMatches.csv) · [Review queue](../TravelLibrary/Catalog/Review.csv)

## How the family wants to tell the stories

- **Tandem logo.** The family chose D, with Susan riding behind John. Her short hair sweeps back. The header, footer, and destinations share [the two riders](src/tandem.svg). The [favicon](src/favicon.svg) uses thicker lines at 16 pixels. Both SVGs are embedded in the HTML. Keep option A, the bike from Sydney, as an alternate [logo](src/alternates/tandem-a.svg) and [favicon](src/alternates/tandem-a-favicon.svg).
- **Published trip links** still open the original 27 mapped visits. The named adventures for Bastrop & Austin, Bogotá, and Paso Robles accept both the old recording links and the new album links. Check these links in the public page and local preview when revising the grouping rules.
- **Use John and Susan** in stories, album titles, links, and journal headings. Keep the existing import folders and Strava profile IDs unchanged. Preserve original captions and recorded activity titles.
- **The homepage features adventures.** Browse by map or gallery. Recurring destinations open a list of visits or, for Mammoth Lakes, San Diego, and Washington, D.C., a seasonal overview.
- **The timeline follows the gallery.** Click a year or drag along the left edge of the gallery on a computer. On a phone, swipe across the years and tap one. A coral dot marks the current year. Each year starts with a large cover on phones, followed by smaller photos and titles.
- **Returning to the gallery.** Open an album from a card and use browser Back or **All adventures** to restore that card, its position, and any search. Each history entry keeps its own place, including repeat visits such as Corsica. Albums opened from a list of visits still link to their destination. A changed screen size can shift a card to keep it visible.
- **An album appears once**, in the year of its latest recorded day or its listed date. Undated stories follow the dated albums. Search shows matches across years in one grid. Clearing the search restores the timeline. These display rules leave the map, album membership, and return visits unchanged.
- **World map dates.** Recurring destinations show the first and last recorded years in the active library. A single year appears once. Undated places show only the region. Each dated visit shows its own year.
- **The header follows the selected adventure.** A lighter tint lets the cover photo show through behind the dotted world map on wider screens. On phones the map sits below the photo. The pictures in `pics/` stay separate from the header and albums.
- **Back to top.** The tandem and navigation scroll away with the cover. After one screen of scrolling, a small arrow appears at the lower right. It returns to the top of the current page, keeping the adventure, route, filters, and address intact. It hides while a viewer is open and skips animation when reduced motion is enabled.
- **About us** opens with John and Susan and their tandem at Sydney Harbour Bridge. Two smaller photos show them riding past red cliffs and beside the water. On phones these sit below the Sydney picture. The three web copies in `data/about/` load when the panel opens. Keep this folder with the local site and the originals in `pics/`. If the photos are unavailable, the panel uses the first adventure cover.
- **Where we *went*** heads the map and route list for every trip. Drag with a mouse or one finger at any zoom level, including the opening view. Click or tap a route line or number to select it. Scroll over the map with a mouse or trackpad, or use **+** and **−**, to zoom in and out. Zooming out past the full route shows the surrounding region. **Fit all routes** recenters the whole trip.
- **Trip gallery** and **Route gallery** show **Photos**, **Videos**, and **Both** from left to right when the selection contains both formats. A new trip starts on **Both**. The counts follow the current route, and **All routes** restores the trip gallery. A play badge marks each clip. Opening a thumbnail limits the viewer to the visible items and keeps the original photo and video link numbers. The gallery filter leaves map pins and Trip highlights alone. Single-format galleries skip the toggle. The current public photo feed contains photos only.
- **Photos on the map.** Use the **Photos** switch in the lower right to show or hide thumbnails and their lines. Multi-route overviews start with photos off. Individual routes start with them on. The choice lasts for the current trip, and **Show on map** in the viewer turns photos back on. Only pictures with a position in the current view can appear. Turning photos off leaves the gallery and routes unchanged.
- **Matching rounded squares** frame route numbers and photos on the map and in the route list. Replay uses the same shape for photo stops. The overview favors still photos from across the visible journey, including both ends when space allows. It shows up to three thumbnails on maps narrower than 510 pixels and up to six on wider maps. On crowded trips, thumbnails can sit farther from their pins. The connecting lines pass behind the route numbers. Zoom in or select one route for more pictures.
- **Forest** uses dark green routes and matching numbered markers. Hover over a line, number, or list entry to bring the whole route forward in bold coral. Keyboard focus works the same way. When the highlight ends, the selected route stays coral. Numbered markers sit beside the tracks so nearby routes stay readable. On crowded maps, hover over the list entry or zoom in to reveal a number that could not fit. Photo captions have no color dots.
- **Mammoth Lakes** gets one destination page. Choose **Winter** or **Summer & fall**, then a year or all years, then a visit. A winter spans New Year. Keep a hike on a ski vacation in the same album as the ski days. The first recorded local day determines the season. The current rule starts winter in November and summer in May, with up to four days between recorded dates in one visit.
- **Mammoth heatmaps** open on downhill skiing across all winters. Choose cross-country, snowshoe, hiking and walking, cycling, or all sports when available. Hover over a visit to isolate it or open it to see the entire trip. **Fit all** restores outlying tracks. Each 25 m square gets one count per local outing date, even after multiple laps or recordings that day. Counts across sports can overlap. Downhill hides estimated climbs by default to reduce the effect of lift rides. **Include uphill sections** restores them. Visit maps keep the full route.
- **Central Europe** is one September 2026 journey with stops in Lucerne, Linz, Krems, and Český Krumlov. The dates and places in [Journeys.csv](../TravelLibrary/Journeys.csv) let later uploads join that journey.
- **Bogotá**, **Bastrop & Austin**, and **Paso Robles** each have their own album. Use a standalone trip for a new destination unless it deserves a recurring collection.
- **San Diego** has a single seasonal destination like Mammoth, with a gap of up to three days between activities in a visit. Select **Summer & fall** to compare cycling and walking routes. Both places use the local calendar in California. To add another recurring place, set its layout to `seasonal` in `Places.csv`.
- **One shared outing gets one route.** Keep both parents’ original recordings and combine their photos. Exact file copies collapse automatically. Compare timing, overlap, distance, sport, and path shape for different recordings. Keep uncertain pairs separate for review. Repeating a favorite route on another day counts as another outing.

## Photos for the public site

Follow [the release guide](scripts/PHOTO_RELEASE.md) for the AWS access check, upload, GitHub Pages deployment, live verification, and recovery. Use the named family profile only. The family profile `fratamico-adventures` is configured on Lauren’s Mac in `us-east-2`. The read-only `--check-access` command checks identity, bucket ownership, and one planned key in S3. The release confirms write access by uploading one missing approved photo and verifying its exact bytes through CloudFront before uploading the rest. A failed simulation alone does not establish a bucket policy problem.


The photo selection is what appears in [index.html](index.html) on this Mac. [John’s photo workflow](scripts/README.md#reviewing-and-publishing-photos) keeps the album order and cover choices. Each photo keeps its own caption, activity title, and recorded coordinates even if the same picture appears elsewhere. Keep family writing verbatim. A shared route displays both titles when they differ. The local viewer shows capture times and a Google Maps link for photos with GPS. Route estimates never replace missing coordinates.

| Location | Contents |
| --- | --- |
| GitHub and Pages | Site code and generated homepage. The default page has maps. An explicit verified photo build adds image references, covers, album order, captions, activity titles, and available photo coordinates. All included details are public. |
| S3 and CloudFront | Optimized JPEGs for thumbnails, covers, and large views. Identical images share one object per distinct size. |
| Private family library and local preview | Original files, imported activity descriptions, precise times, videos, private records, and working files. Keep a separate backup of family originals and writing. The local preview expires. |

The January 1 offline check covered 119 albums, 116 covers, and 13,784 photo placements from 13,754 distinct pictures. It found 838 nonempty photo captions, 13,784 activity title associations, and 5,068 recorded photo locations. A future release needs a fresh photo plan and a verified CloudFront build.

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

## Adventure names and links

**Return visits** share one dot and one card. **See adventures** lists each visit with its own date, title, and map. **Latest visit** opens the most recent one. Search includes the earlier visits and former place names. [San Francisco Bay Area](index.html#visits/san_francisco_bay_area) has eight visits. [Napa & Sonoma](index.html#visits/napa_and_sonoma) has two and stays separate.

The [grouping list](data/adventure-groups.csv) matches original names and starting months. The 43 visits in 14 groups keep their albums. Nine nearby outings including Dana Point, San Clemente, North County, Julian, and Aguanga join San Diego’s seasons. Kingsland belongs to Hiking the Southwest. Mammoth Lakes includes the Mono Lake, Mono County, Eastern Sierra, and Bishop area day trips. Keep separate journeys through these areas intact.

The January 1 regrouping leaves **90 homepage cards** and **119 underlying albums**. The local journal retained all 4,565 routes, 13,784 photo placements, and 483 video placements. The public build contains maps only.

- **Returning from a route.** Browser Back returns to the overview or route you came from, including the map position, zoom, and your place in the page and route list. Forward reopens the route. Opening a copied route link in a new tab starts there. Use **Show all** to see the whole adventure.

- **Photo links.** Copy the address while viewing a photo. For example, `#adventure/east_africa/photo/12` opens the twelfth photo. Links count photos and local videos separately in album order. A selected route stays in the address. Arrows and swipes update the same history entry. Click or tap the dark background, use Close, or press Escape to return. Back closes an in-page viewer and Forward restores the last picture. A link opened in a new tab returns to its thumbnail when closed. After restarting the Mac preview, use the new local address with the same fragment.

The [adventure title list](data/adventure-titles.csv) matches the starting month and original name in the family spreadsheet. It covers **Cycling Across America** and 45 more visits, including 36 cycling trips, eight hiking trips, and one ski trip. The 2018 trip is **Cycling the French Riviera**. The mixed 2024 trip remains **The French Riviera**. Keep the destination field unchanged so return visits stay connected. When renaming an adventure, update the matching cover key in the private `covers.json` and any entry in `src/highlights.json`. Refresh the albums and check the gallery and the map together.

**Cycling Across America** covers the whole journey. Its local album also links to John’s ride. The family spreadsheet can still use the original title. The website calls bike trips **Cycling** and checks for ski days recorded as rides.

The local journal applies [38 reviewed activity decisions](data/activity-corrections.csv) before pairing outings and selecting stories. Match by person, date, original sport, and a stable key derived from the recording ID. The optional local `data/development/activity-review.csv` holds working notes and can supplement the shared decisions. Leave `reviewed_sport` blank for uncertain entries. The shared list takes precedence. The importer preserves original titles, captions, and coordinates. When a seasonal album empties, its old link follows the recordings if they all went to one album.

Refresh the browser to see template changes in the Mac preview. Restart the preview after rebuilding the local albums.

Use the year timeline in **Our adventures** and **Through the seasons** to bookmark a year. Copy the adventure address to share a trip, or use **Where we went** to share its map. Open [PreviewHighlights.command](PreviewHighlights.command) to try the East Africa film on this Mac. The local player needs an HTTP address for YouTube to accept the video request.

## Next work

- **Grouped adventures.** After the next import, check Dana Point under San Diego, Mono Lake under Mammoth Lakes, and both Corsica visits. Confirm that opening a visit and returning to the gallery restores the search. Rebuild the offline photo plan before a verified photo release.

- **Back to top.** Check the arrow on a phone and a computer in **Our adventures**, **Through the seasons**, and a long trip gallery. Verify that it clears the phone’s bottom edge, disappears in the viewer, and returns to the header without adding a browser history entry.

- **Activity labels.** Recheck the private review after the next import. Confirm that winter 2019–20 opens under Downhill and that both people’s photos stay on shared routes. Resolve the seven uncertain journal entries and check the January 16, 2026 watch classification against the two snowshoe journal entries before editing the permanent catalog.

- **Photo links.** The offline check opened all 68 photos and eight clips in East Africa by link. On a phone and computer, check an outside tap, swipe, refresh, Back, and Forward from both an adventure and a selected route. Check a copied photo link again after publication or any change to album order.

- **Route history.** Offline tests at phone and desktop widths covered the Pfeiffer Big Sur hike from both California coast overviews. In a browser, open [California coast](index.html#adventure/california_coast), move the map, select the fifth route, and open a photo. Check that Back closes the photo, Back again restores the overview, and Forward reopens the hike. Repeat with a mapped trip after deployment.

Check `#adventure/cycling_the_california_coast`, `#adventure/cycling_the_ohio_to_erie_trail`, `#adventure/cycling_across_america`, the seasonal timelines, map links, and East Africa playback on a phone and a computer after deployment. This branch contains no private photo library. A push to this branch leaves GitHub Pages unchanged.

- **Route maps.** Offline checks with the four Dana Point routes covered dragging, route selection, and **Fit all routes** at phone and desktop widths. In a browser, check the Dana Point routes under [San Diego](index.html#adventure/san_diego) on this Mac and a mapped trip on a phone. Drag before zooming, try again after zooming out, and tap a route number.

The integration rehearsal includes the tandem, John and Susan, the About us collage, timeline history, route styling, and photo switch. It reconciles the routes release with 127 additional map pins. The 27 published visits retain their original routes and support existing links. The generated page in this snapshot has maps only. Before publishing, compare the current GitHub branches, review the final changes, and rebuild with verified photos for the photo release. The local album test verified that returning from Corsica in 2018 restores the search, the selected card, and its position. Repeat this check on a phone and a computer after publication, including Back, Forward, and **All adventures**. Check existing visit links and the map switch there too.

- **Cycling Across America.** The January 1 local album has 84 routes and GPS for 186 photos and 35 clips. Offline checks of the [full journey](index.html#adventure/cycling_across_america) at 17 map widths showed three to six photos from across the ride. Each opened the correct gallery item. After the next refresh, check the **Photos** switch in a phone and desktop browser, zoom in, and use **Fit all routes**. Check that John’s ride still has its own link.

- **Gallery filters.** The January 1 local checks covered all 239 albums and highlights, including 75 with photos and videos. On a phone and computer, check the spacing and tap targets in East Africa. Switch between its 68 photos and eight videos, open a clip, and try Back and Forward. Check **All routes** from a mixed route. Keep the local clips private when preparing the verified photo build.

Verify that the About us panel uses the album cover until the three verified images are available.

- Follow the [photo release guide](scripts/PHOTO_RELEASE.md) to confirm the named AWS profile, verify the CloudFront assets, and check the deployed homepage. Keep the maps-only build until the upload succeeds.

1. Confirm live basemap delivery on a networked browser. Local checks covered vector tile decoding, map alignment, offline ski features, credit links, overlapping world map pins, and navigation. Check a few uphill sections against the original visit maps. Check the selected and expanded map on phone and desktop after deployment. In this maps-only build, Mammoth Lakes and San Diego span 2025–2026. Washington, D.C., has no published visit date. Check both Corsica trips separately.
2. Add the remaining activity history and the first set of family photos, captions, and videos. Check a shared outing, a repeat route, and a trip across New Year. Confirm that Cycling Across America links to John’s rides and that the Mission Trails and W&OD stories credit Susan.
3. Verify the tandem in the live header, footer, destinations, and browser tab after deployment. Choose which photos to publish and revisit visibility of the original recordings.

## Keeping this guide current

The default [library refresh](scripts/family_library.py) updates only the marked **Current library** summary. The figures come from the generated catalogs. Changes to the project status, design decisions, or next steps belong in the surrounding text. Keep personal coordinates, raw filenames, and credentials out of the guide.

See [README.md](README.md) for setup and commands. [tracks.py](processing/tracks.py) reads recordings, [cluster.py](processing/cluster.py) groups visits, [heatmap.py](processing/heatmap.py) computes coverage, [destinations.py](processing/destinations.py) builds the family edition, and [src/](src/) contains the website source. Run `/usr/bin/python3 -B -m unittest -q`, `node tests/test_heatmap.cjs && node tests/test_maps.cjs && node tests/test_public.cjs`, and `node build.cjs --check` from the repo to verify changes.
