# Fratamico Adventures

[Open the website](https://fratamicoadventures.com/) · [Project decisions](PROJECT.md) · [Import folders](data/README.md) · [Release guide](scripts/PHOTO_RELEASE.md)

## Monthly refresh on the Mac

Use the checkout beside the family’s `TravelLibrary`. A fresh clone contains the public site and 200 original watch recordings. Restore the private library and its CSV rules from backup before rebuilding.

| Step | What to run | Result |
| --- | --- | --- |
| Check both accounts | `./Fetch.command` | Compares 35 days of GPS activity IDs from Susan and John with their imported Strava lists. Add `--days 60` for a longer gap, up to 90 days. |
| Add originals | Put each new ZIP in its [account folder](data/README.md#where-new-files-go) | Use `../TravelLibrary/Exports/mom/strava/` and `../TravelLibrary/Exports/dad/strava/`. Leave each ZIP intact. |
| Rebuild locally | `./Process.command` | Imports the files, combines shared outings, applies place and trip rules, matches media, and opens the permanent preview. |
| Review | Open `../TravelLibrary/Library.html` | Check [visits](../TravelLibrary/Catalog/Visits.csv) and [exceptions](../TravelLibrary/Catalog/Review.csv). Adjust the rules and run Process again. |

The list check needs both profiles connected in [Journal.command](Journal.command). It only reports counts. It cannot request a full account archive, detect every edit to an existing post, or verify media availability. Export each account separately for durable originals, including for title and photo changes. The import works offline without sign-in. Neither command publishes anything.

For the combined temporary preview, run `./Adventures.command`. For the East Africa film, use `./PreviewHighlights.command` and leave Terminal open. See [the script guide](scripts/README.md) for individual stages, [the private reader](scripts/STRAVA.md) for setup, and [the project guide](PROJECT.md) for trip naming, galleries, and map behavior.

## Updating the site

Use macOS, Python 3.9+, Node 18+, and Xcode command line tools. Edit the templates under `src/`. The importer lives in `scripts/`, grouping logic in `processing/`, and shared rules in `data/`.

1. Review the private preview and run the checks below. Use the [photo and video release](scripts/PHOTO_RELEASE.md) for new galleries. For layout changes with the same media, run `/usr/bin/python3 -B scripts/build_site.py --index-photos` with the verified receipt. Pages rejects a maps-only build.
2. Check `index.html` and `public-albums/` together over HTTP, inspect the exact Git diff, stage only the intended files, and commit. Keep `private/`, `pics/`, personal exports, and local media out of Git.
3. Push the reviewed commit to `main`. Check [Pages](https://github.com/Fratamicoj/website/actions/workflows/pages.yml) and compare [the live homepage](https://fratamicoadventures.com/) with the new file. The workflow deploys `index.html` and the referenced route JSON in `public-albums/`.

## Verification

```sh
/usr/bin/python3 -B -m unittest -q
node build.cjs --check
for suite in about adventures heatmap highlights local maps photo_ui public; do
  node "tests/test_${suite}.cjs" || break
done
git diff --check
```

The local test checks the combined albums while their manifest is valid. For a public photo release, also run the separate [delivery checks](scripts/PHOTO_RELEASE.md).

## Homepage and maps

Open `index.html` for the full local journal. The world map, carousel, and photo grid each have one entry per adventure, ordered by the latest visit. Mammoth Lakes, San Diego, and Washington, D.C., each have one entry across all seasons and years. Independent trips keep separate dots at their own coordinates. Expand and zoom the map or use the arrows to browse overlapping dots. For heatmaps of original recordings, open `TravelLibrary/Preview.html`.

The world dots use public domain [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) land polygons at 1:50 million. Local maps use data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [OpenFreeMap](https://openfreemap.org/) serves [OpenMapTiles](https://openmaptiles.org/) vector tiles for visible maps. The HTML reads the tiles locally. Requests reveal the approximate viewport to the tile service. They do not include the original tracks, photos, or captions. The separate private Strava API reader disables basemap requests.

The offline Mammoth overlay uses OSM runs, lifts, and landmarks from [Trailcheat](https://github.com/peptoklife/trailcheat/tree/main/ski/mammoth-mountain/data). The bundled data in `src/routeData.json` and `src/mammoth.json` uses latitude, longitude order. No server or API key is required to open a page. With no network, use the route overlays or try **Retry** after reconnecting.

