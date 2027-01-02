# Fratamico Adventures

Open [the site](https://fratamicoadventures.com/) or [the local homepage](index.html). [README.md](README.md) has the monthly routine. [The data guide](data/README.md) explains the private folders and editable rules. Keep the sibling `TravelLibrary` and its backups outside Git.

## Where things stand

On January 1, 2027, `main` reached `dd98704`. The [Pages job](https://github.com/Fratamicoj/website/actions/runs/53266342895) stopped before deployment because the homepage test needed `src/backToTop.js`. The corrected [workflow](.github/workflows/pages.yml) checks out that file and publishes only the checked homepage. Verify the next run and compare the live page with the reviewed file. A push alone does not prove deployment.

The prepared homepage has 90 cards, 113 regional pins, and 27 visits with GPS. It includes the East Africa highlight and the previously published routes, with the old Cycling Central Europe link restored. There is no public photo feed yet. Use the [verified CloudFront release](scripts/PHOTO_RELEASE.md) to add galleries. Keep the original activity titles, captions, and recorded GPS.

## Monthly refresh

1. Run [Fetch.command](Fetch.command) to compare both Strava activity lists with processed account exports. The default 35-day overlap covers a typical monthly check. A missing ID indicates an export to check. It does not establish that a route or media file is missing.
2. Put new account ZIPs under `TravelLibrary/Exports/mom/strava/` and `TravelLibrary/Exports/dad/strava/`. Use a distinct filename for each batch. Both accounts need a full baseline export for the permanent collection. Keep ZIP modification times intact. A newer table can correct a title and a family override still wins.
3. Run [Process.command](Process.command) for a permanent import and local preview. Review [visits](../TravelLibrary/Catalog/Visits.csv), [recording decisions](../TravelLibrary/Catalog/Sources.csv), [photo matches](../TravelLibrary/Catalog/PhotoMatches.csv), and [unresolved files](../TravelLibrary/Catalog/Review.csv). The process leaves the public page alone.
4. [Adventures.command](Adventures.command) additionally compares active private journals. The reader uses each checkpoint’s original start and checks the timestamp of each route. The combined preview expires with the earlier journal after seven days. The December 31 sessions expire on January 7 around 10:13 AM Pacific. Reopening the page or reconnecting does not renew them. Keep account exports separate from the temporary cache.

## Reviewing adventure ideas

Open **Adventures** in the root page to browse all 90 adventure cards. Keep editing tools off the website, including the local version. Review the [private summary](data/development/adventure-summary.csv) for dates and counts. To rename, split, or merge an adventure, edit the inclusive dates, area, and title in [Adventures.csv](../TravelLibrary/Adventures.csv), then refresh the local albums. Each outing belongs to one primary album. Stories can reuse those outings without changing the totals.

**Name the adventure for what John and Susan did.** Use the ride days, recorded distances, and route descriptions together. Short walks can outnumber the rides on a cycling tour. For example, the California trip has rides on all nine active days, and all seven days of the Ohio trip were rides on the Ohio to Erie Trail. Keep established event names such as **California Coast Classic** and **Northwest Tandem Rally**. Leave mixed trips such as **East Africa** under their place names.

The [adventure title list](data/adventure-titles.csv) matches the starting month and original name in the family spreadsheet. It covers **Cycling Across America** and 45 more visits, including 36 cycling trips, eight hiking trips, and one ski trip. The 2018 trip is **Cycling the French Riviera**. The mixed 2024 trip remains **The French Riviera**. Keep the destination field unchanged so return visits stay connected. When renaming an adventure, update the matching cover key in the private `covers.json` and any entry in `src/highlights.json`. Refresh the albums and check the gallery and the map together.

Keep **Cycling Holland** for the May 2025 trip. Use **City to Shore — New Jersey** for the Bike MS fundraiser. The weekend album includes two shorter rides as well as the two event days. Count only the main rides for event mileage.

**Return visits** share one dot and one card. **See adventures** lists each visit with its own date, title, and map. **Latest visit** opens the most recent one. Search includes the earlier visits and former place names. [San Francisco Bay Area](index.html#visits/san_francisco_bay_area) has eight visits. [Napa & Sonoma](index.html#visits/napa_and_sonoma) has two and stays separate.

The [grouping list](data/adventure-groups.csv) matches original names and starting months. The 43 visits in 14 groups keep their albums. Nine nearby outings including Dana Point, San Clemente, North County, Julian, and Aguanga join San Diego’s seasons. Kingsland belongs to Hiking the Southwest. Mammoth Lakes includes the Mono Lake, Mono County, Eastern Sierra, and Bishop area day trips. Keep separate journeys through these areas intact.

The January 1 regrouping leaves **90 homepage cards** and **119 underlying albums**. The local journal retained all 4,565 routes, 13,784 photo placements, and 483 video placements. The public build contains maps only.

The January 1 pass turned 102 groups of nearby activities into 52 proposed adventures from 2016–2020. New Zealand combines nine stops into one trip. Alaska to Vancouver includes both the interior and coastal stops. The main boundary to confirm is October 2018. The French Riviera, Corsica, The Italian coast, and Sicily & Calabria are four consecutive albums. July 2024 keeps the Tour du Mont Blanc, French Riviera, and Corsica separate. **Cycling Across America** includes the whole journey, with a separate link for John’s rides. The importer reads “Across America” in the family spreadsheet as “Cycling Across America.” Short stops use provisional place names.

The January 1 local build covers February 2016 through December 2026. Of 5,487 downloaded records, six virtual or elliptical activities were excluded. Pairing the 916 outings recorded by both people left 4,565 routes. Of 125 mapped watch outings, 115 matched the journals and ten remain for review. San Diego has 2,364 routes, Mammoth Lakes 465, and Washington, D.C., 139. These three places retain stories and seasonal albums.

The 116 album covers stayed with their visits. Of the 90 cards, 87 have a cover photo. Baja California, Vancouver, and Howe Sound use artwork. The generated counts below apply only to the original-file library.

## Permanent library and embedded maps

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
- **Published trip links** still open the original 27 mapped visits. The named adventures for Bastrop & Austin, Bogotá, Cycling Central Europe, and Paso Robles by Tandem accept both the old recording links and the new adventure links. Check these links in the public page and local preview when revising the grouping rules.
- **Adventure links** use the page headings. `#adventures` opens the gallery, `#adventure/bastrop_and_austin` opens the adventure, and `#where_we_went/bastrop_and_austin` opens the map. Selecting a route adds its name to the address. Duplicate route names get a numeric suffix. Individual visits from a seasonal map include their starting date.
- **Returning from a route.** Browser Back returns to the overview or route you came from, including the map position, zoom, and your place in the page and route list. Forward reopens the route. Opening a copied route link in a new tab starts there. Use **Show all** to see the whole adventure.
- **Photo links.** Copy the address while viewing a photo. For example, `#adventure/east_africa/photo/12` opens the twelfth photo. Links count photos and local videos separately in album order. A selected route stays in the address. Arrows and swipes update the same history entry. Click or tap the dark background, use Close, or press Escape to return. Back closes an in-page viewer and Forward restores the last picture. A link opened in a new tab returns to its thumbnail when closed. After restarting the Mac preview, use the new local address with the same fragment.
- **Repeat visits** include the year, as in `#adventure/cycling_corsica_2018`, and add the month or day if needed. Seasonal adventures include the destination, season, year range, and activity. Older album, gallery, and recording links still work in the corresponding library. Use named links for sharing because imports can reassign local numbers. Keep the original IDs for loading data and matching photos.
- **Use John and Susan** in stories, album titles, links, and journal headings. Keep the existing import folders and Strava profile IDs unchanged.
- **The homepage features adventures.** Browse by map or gallery. Recurring destinations open a list of visits or, for Mammoth Lakes, San Diego, and Washington, D.C., a seasonal overview.
- **World map dates.** A recurring destination’s dot shows the first and last years recorded in the active library. Mammoth Lakes, San Diego, and Washington, D.C., each span 2016–2026 in the local journal. A single year appears once. Undated places show only the region. Separate trips linked by **All visits** keep their individual years.
- **Homepage titles.** The featured adventure, map labels, and gallery cards leave room below the baseline for letters such as the “g” in **Cycling Across America**. Long titles can wrap on the cover and cards.
- **The timeline follows the gallery.** Click a year or drag along the left edge of the gallery on a computer. On a phone, swipe across the years and tap one. A coral dot marks the current year. Each year starts with a large cover on phones, followed by smaller photos and titles.
- **Bookmarking a year.** Click or copy a year in **Our adventures** or **Through the seasons**. A link such as `#adventures/2018` opens the 2018 gallery. In the local albums, `#seasons/mammoth_lakes/2025?season=Winter&sport=Downhill` opens that winter's downhill albums. The heatmap uses `#places/Mammoth%20Lakes?season=Winter&sport=Downhill&year=2025`. Winter links use the starting year. Clicking adds a history entry, dragging adds one per gesture, and scrolling alone only moves the coral dot. A copied link opens the year. Returning from an album also restores the card's position.
- **Through the seasons** pairs winter and summer by starting year in Mammoth Lakes, San Diego, and Washington DC. Winter keeps its full date range. The seasons sit side by side on wide screens and stack on phones. The album with the most photos and an available cover leads each season. Every picture opens its own album. An activity icon stands in when that album has no cover. Choose a season or activity directly, then use the year timeline to move through the results. The seasonal heatmaps have their own horizontal year timeline.
- **Returning to the gallery.** Open an album from a card and use browser Back or **All adventures** to restore that card, its position, and any search. Each history entry keeps its own place, including repeat visits such as Corsica. Albums opened from a list of visits still link to their destination. A changed screen size can shift a card to keep it visible.
- **An album appears once**, in the year of its latest recorded day or its listed date. Undated stories follow the dated albums. Search shows matches across years in one grid. Clearing the search restores the timeline. These display rules leave the map, album membership, and return visits unchanged.
- **The header follows the selected adventure.** The tint behind the map ranges from 62% opacity at the center of the header to 72% at the right edge. This lets the cover photo show through behind the dotted world map on wider screens. On phones the map sits below the photo. The pictures in `pics/` stay separate from the header and albums.
- **Back to top.** The tandem and navigation scroll away with the cover. After one screen of scrolling, a small arrow appears at the lower right. It returns to the top of the current page, keeping the adventure, route, filters, and address intact. It hides while a viewer is open and skips animation when reduced motion is enabled.
- **About us** opens with John and Susan and their tandem at Sydney Harbour Bridge. Two smaller photos show them riding past red cliffs and beside the water. On phones these sit below the Sydney picture. The three web copies in `data/about/` load when the panel opens. Keep this folder with the local site and the originals in `pics/`. If the photos are unavailable, the panel uses the first adventure cover.
- **Where we *went*** heads the map and route list for every trip. Drag with a mouse or one finger at any zoom level, including the opening view. Click or tap a route line or number to select it. Scroll over the map with a mouse or trackpad, or use **+** and **−**, to zoom in and out. Zooming out past the full route shows the surrounding region. **Fit all routes** recenters the whole trip.
- **Trip highlights** appears above the photos or below the regional map when there is no gallery. Play starts the video inside the adventure. Leaving the adventure stops playback. John’s *Gorilla Rwanda 2024* has a square frame. Set `"shape": "square"` for square films to avoid adding side bars. Other highlights default to widescreen. Some shots have borders in the recording itself.
- **Trip gallery** and **Route gallery** show **Photos**, **Videos**, and **Both** from left to right when the selection contains both formats. A new trip starts on **Both**. The counts follow the current route, and **All routes** restores the trip gallery. A play badge marks each clip. Opening a thumbnail limits the viewer to the visible items and keeps the original photo and video link numbers. The gallery filter leaves map pins and Trip highlights alone. Single-format galleries skip the toggle. The verified gallery format supports still photos.
- **On this Mac**, double-click [PreviewHighlights.command](PreviewHighlights.command) to watch the East Africa film, or use [Adventures.command](Adventures.command) to refresh and browse. The [preview server](scripts/highlight_preview.py) opens the whole page at a temporary address on `127.0.0.1`. YouTube receives the site origin without the private path. The server makes the current local albums and their media available on this Mac until the library expires or changes. Reopen the preview after refreshing. A directly opened `file://` page cannot send the web referrer YouTube needs, so it shows a still and launch instructions to avoid Error 153. The hosted site plays videos directly.
- **Adding a highlight.** In [highlights.json](src/highlights.json), use the exact `trip` name, starting `month` in YYYY-MM format, and a `title`. Supply either the 11-character `youtube` ID or the `powerpoint` URL from the iframe's `src` in PowerPoint for the web under **File → Share → Embed this Presentation**. Use a OneDrive embed or SharePoint embed view that visitors can open without signing in. Entries appear in file order. The normal homepage build includes these links separately from the photo feed. Public Git history and the published page expose every listed URL, including unlisted videos.
- **Photos on the map.** The adventure header shows the route count, distance, and gallery total. The **Photos** switch in the lower right starts off on multi-route overviews and on for individual routes. The choice lasts for the current trip. **Show on map** in the viewer turns photos back on. Turning photos off leaves the gallery and routes unchanged.
- **Photos without a precise location.** If no items can be placed along the trip, the switch shows a strip of numbered photos along the map edge. Pick a number to see that route and its photos and clips. A route with no media has no switch. Trips with known positions keep their map pins. The hosted gallery has no outing assignments, so a regional map without photo coordinates shows a trip strip without numbers. Never fill in missing coordinates from the shape of a route.
- **Matching rounded squares** frame route numbers and photos on the map and in the route list. Replay uses the same shape for photo stops. The overview favors still photos from across the visible journey, including both ends when space allows. It shows up to three thumbnails on maps narrower than 510 pixels and up to six on wider maps. On crowded trips, thumbnails can sit farther from their pins. The connecting lines pass behind the route numbers. Zoom in or select one route for more pictures.
- **Forest** uses dark green routes and matching numbered markers. Hover over a line, number, or list entry to bring the whole route forward in bold coral. Keyboard focus works the same way. When the highlight ends, the selected route stays coral. Numbered markers sit beside the tracks so nearby routes stay readable. On crowded maps, hover over the list entry or zoom in to reveal a number that could not fit. Photo captions have no color dots.
- **Mammoth Lakes** gets one destination page. Choose **Winter** or **Summer & fall**, then a year or all years, then a visit. A winter spans New Year. Keep a hike on a ski vacation in the same album as the ski days. The first recorded local day determines the season. The current rule starts winter in November and summer in May, with up to four days between recorded dates in one visit.
- **Cycling and skiing.** Use **Cycling** for rides in albums, activity filters, maps, and the trip editor. Keep the family's original wording in titles and captions. The local journal moves a ride into **Downhill** when its title describes skiing without suggesting cycling or a different ski discipline, and at least 70% of its sampled route falls within 250 m of the other person's downhill samples on the same day. Check for a shared outing separately.
- **Eastern Sierra day trips.** Mammoth Lakes includes Mono Lake, the Bishop area, and both Lundy Canyon visits formerly called Eastern Sierra and Mono County. The four stops added seven routes and 48 photos. Find the kayaking in [summer 2020 Other](index.html#adventure/mammoth_lakes_summer_2020_other) and the hikes in [summer 2020 Hiking](index.html#adventure/mammoth_lakes_summer_2020_hiking) and [summer 2024 Hiking](index.html#adventure/mammoth_lakes_summer_2024_hiking). The former names remain searchable. [The grouping rules](processing/cluster.py) check nine points per route. Five must land in the same area around Mono Lake, Rock Creek, or Bishop. Existing place rules and separately named journeys take priority. The four provisional notes no longer create separate map pins.
- **Mammoth ski days.** Ten ski recordings from winters 2018–19 through 2020–21 had been marked as rides. Two matched existing routes. All seven from winter 2019–20 now appear in that winter's Downhill album, which has 31 routes and 39 photos. The old `#album/c0-41` bookmark opens that album in the current local library. The other winters still include actual rides.
- **Activity review.** The January 1 audit found 37 more mislabeled recordings across the original 133 adventures before consolidating Mammoth Lakes. Sixteen belong in Hiking (including walks), 12 in Snowshoe, four in Cycling, one in Cross-country, and four in Other (three kayak outings and a motor scooter tour). One additional ride was an indoor elliptical workout without media. Three more shared outings now have one route each. All primary photos, videos, captions, recorded locations, and homepage covers stayed with their adventures.
- **Activity corrections.** The [38 shared decisions](data/activity-corrections.csv) match each person, date, original sport, and a stable key derived from the recording ID. They apply before story selection and pairing. Two people on the same trail may be doing different activities. The [local review](data/development/activity-review.csv) keeps notes, original IDs, and unresolved entries outside Git. A blank `reviewed_sport` adds no correction. Shared decisions take precedence over local notes. Refresh with [Adventures.command](Adventures.command) after an edit.
- **Mammoth heatmaps** open on downhill skiing across all winters. Choose cross-country, snowshoe, hiking and walking, cycling, or all sports when available. Hover over a visit to isolate it or open it to see the entire trip. **Fit all** restores outlying tracks. Each 25 m square gets one count per local outing date, even after multiple laps or recordings that day. Counts across sports can overlap. Downhill hides estimated climbs by default to reduce the effect of lift rides. **Include uphill sections** restores them. Visit maps keep the full route.
- **Cycling Central Europe** is one September 2026 journey with stops in Lucerne, Linz, Krems, and Český Krumlov. The dates and places in [Journeys.csv](../TravelLibrary/Journeys.csv) let later uploads join that journey.
- **Bogotá**, **Bastrop & Austin**, and **Paso Robles by Tandem** each have their own album. Use a standalone trip for a new destination unless it deserves a recurring collection.
- **San Diego** includes MITOC Last Human Cycling, Susan’s Mission Trails volunteering, and the ride around San Diego Bay. Bay candidates need both a matching description and a route through the Silver Strand area. Mission Trails shows nearby walks and hikes. Neither a visit nor a mention establishes a volunteer shift.
- **[Last Human Cycling](index.html#adventure/san_diego)** leads the San Diego stories. Each cyclist represents one rider still in the MIT Outing Club challenge. John is in coral. Open a row for John’s own words. The opening quote gives John’s first impression of competing against younger riders. The finish opens directly on his victory quote. Keep the focus on the ride and leave out correspondence details. The five counts John reported were 34 at 20 km, 11 at 100 km, five at 100 miles, two at the 230 km target, and one at the finish. John won with a 150-mile ride, just over 240 km. The final two rows describe the target and outcome of the same week. Keep the [milestones](data/stories.json) independent of the route totals. The [chart](src/cycling.js) appears in the local journal, on the seasonal map, and above the San Diego photo gallery when available.
- **Mammoth stories** cover mountain hosting and the National Park Service. Keep these independent of the sport filters. The private preview links posts that mention hosting and leaves the parks story independent of recorded days.
- **Washington, D.C.** includes Susan’s trail patrol on the W&OD. The local place rule uses Eastern time. Matching ride days are based on patrol mentions in Susan’s local cycling posts. They are a starting point for review.
- **Story links** describe the activity directly, as in “80+ rides around the bay,” “days as mountain hosts,” “patrol rides,” and “challenge rides.” Use + for plural bay, hosting, patrol, and challenge counts based on distinct matching days.
- **Editing stories** uses [stories.json](data/stories.json). A title, introduction, and short text can appear without a route. Use the optional private `TravelLibrary/Stories.json` to replace a place’s whole story entry for local review. The three recurring places can show stories before original recordings arrive.
- **One shared outing gets one route.** Keep both parents’ original recordings and combine their photos. Exact file copies collapse automatically. Compare timing, overlap, distance, sport, and path shape for different recordings. Keep uncertain pairs separate for review. Repeating a favorite route on another day counts as another outing.

## Next work

- After deployment, check map contrast on light and dark covers and confirm the live HTML matches the prepared page. Check the tandem, **Back to top**, route selection, return visits, the East Africa player, and Back on a phone and desktop.
- Import both original archives. Check the ten uncertain watch matches, seven open activity labels, the January 16, 2026 snowshoe classification, one missing list position, and the unavailable clip against those originals.
- Check the recurring story links, San Diego opening, and victory quote after the next gallery refresh. Confirm individual MITOC qualifying rides against the original exports before totaling mileage. Check the October 2018 boundaries, Dana Point under San Diego, Mono Lake under Mammoth Lakes, and both Corsica visits. Confirm the shared outings keep both sets of photos.
- Before releasing photos, regenerate the plan, check the family AWS profile, verify delivery through CloudFront, and follow the [release checklist](scripts/PHOTO_RELEASE.md). Check the three About us images, Cycling Across America map pins, captions, and gallery order on the live page.

## Keeping this guide current

The default [library refresh](scripts/family_library.py) manages only the summary between the family-summary markers. Keep manual decisions and status outside it. Keep source filenames, credentials, private paths, and individual coordinates out of this guide. Run the [offline checks](README.md#verification) before sharing changes.
