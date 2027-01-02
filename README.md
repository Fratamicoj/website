# Fratamico Adventures

[Open the website](https://fratamicoadventures.com/) · [Project decisions](PROJECT.md) · [Import folders](data/README.md) · [Media publishing](scripts/MEDIA_PUBLISHING.md)

## First checkout

Use a Mac with Git, Xcode command line tools, Python 3.9+, and Node 18+. From the folder that will contain both `website` and `TravelLibrary`, run the clone command once.

```sh
git clone https://github.com/Fratamicoj/website.git
cd website
```

In an existing checkout, start at the repository root. Check for work in progress before syncing.

```sh
git status --short --branch
git remote -v
git fetch origin
git rev-list --left-right --count HEAD...origin/main
```

The counts are local-only, then remote-only commits. On clean `main`, use `git pull --ff-only origin main` to catch up. If both counts are positive, review both histories and reconcile the source changes before rebuilding. Never force-push over another person's work.

**To preview exactly what Pages serves**, run these commands from the repository root. Open [the preview](http://127.0.0.1:8000/) and stop with Control-C. This serves only the prepared site on this computer.

```sh
preview=$(mktemp -d) &&
cp index.html "$preview/" &&
cp -R public-albums "$preview/" &&
/usr/bin/python3 -m http.server 8000 --bind 127.0.0.1 --directory "$preview"
```

**To rebuild**, restore the family's backed-up `../TravelLibrary/` including its rules, and the matching private `private/photo-plan/verified.json` from the publishing Mac. Keep the existing `public-albums/index.json` with its album files. For gallery work restore private cover choices, About us originals, and valid source albums as described in the [release guide](scripts/MEDIA_PUBLISHING.md). Set up personal sign-ins locally. GitHub access, Strava authorization, and AWS access are separate. A clone alone can run the public tests without any of them.

## Monthly refresh on the Mac

Use the checkout beside the family’s `TravelLibrary`. A fresh clone contains the public site and 200 original watch recordings. Restore the private library and its CSV rules from backup before rebuilding.

| Step | What to run | Result |
| --- | --- | --- |
| Check both accounts | `./Fetch.command` | Compares 35 days of GPS activity IDs from Susan and John with their imported Strava lists. Add `--days 60` for a longer gap, up to 90 days. |
| Add originals | Put each new ZIP in its [account folder](data/README.md#where-new-files-go) | Use `../TravelLibrary/Exports/mom/strava/` and `../TravelLibrary/Exports/dad/strava/`. Leave each ZIP intact. |
| Rebuild locally | `./Process.command` | Imports the files, combines shared outings, applies place and trip rules, matches media, and opens the permanent preview. |
| Review | Open `../TravelLibrary/Library.html` | Check [visits](../TravelLibrary/Catalog/Visits.csv) and [exceptions](../TravelLibrary/Catalog/Review.csv). Adjust the rules and run Process again. |

For a single FIT, GPX, or TCX file, use `../TravelLibrary/Tracks/dad/strava/` for John or `../TravelLibrary/Tracks/mom/strava/` for Susan. Skip Fetch when importing offline. Keep older exports, use distinct batch names, and preserve modification times. Run Process and check the expected dates, titles, route count, and shared photos before proceeding.

**Publishing a new trip takes a separate step.** Process refreshes the permanent collection. The hosted galleries use a verified album snapshot. With both private journals current, run `./Adventures.command` and check the new trip in the combined preview. If sessions expired, consult [Strava setup](scripts/STRAVA.md) and refresh both accounts. If the trip or previous galleries are missing, resolve that before releasing. Follow [photo and route publication](scripts/MEDIA_PUBLISHING.md) including `--videos --routes` to replace the snapshot. Reusing the old receipt alone keeps the old albums.

The list check needs both profiles connected in [Journal.command](Journal.command). It only reports counts. It cannot request a full account archive, detect every edit to an existing post, or verify media availability. Export each account separately for durable originals, including for title and photo changes. The import works offline without sign-in. Neither command publishes anything.

For the combined temporary preview, run `./Adventures.command`. For the East Africa film, use `./PreviewHighlights.command` and leave Terminal open. See [the script guide](scripts/README.md) for individual stages, [the private reader](scripts/STRAVA.md) for setup, and [the project guide](PROJECT.md) for trip naming, galleries, and map behavior.

## Updating the site

| Change | Edit first |
| --- | --- |
| Layout, interactions, and maps | Templates, CSS, and JavaScript in `src/`. See `build.cjs` and `processing/destinations.py` for assembly. |
| Year highlights and trip introductions | `data/editorial-stories.json` and its companion `data/adventure-stories.md` |
| Recurring stories and films | `data/stories.json` and `src/highlights.json` |
| Trip names, grouping, and sport corrections | [Data rules](data/README.md#editing-the-journal) and [grouping decisions](PROJECT.md#reviewing-adventure-ideas). Refresh affected albums. |

For layout or copy changes with unchanged galleries, run `/usr/bin/python3 -B scripts/build_site.py --index-photos` on the prepared Mac. This also regenerates `examples/demo.html`, the private reader's template. Running `node build.cjs` alone updates only that template. A plain Python site build omits the gallery. Never publish it over the family site.

## Verification

Run from the root. The local loader test uses private albums only when available. The public album test checks files against the homepage and reports unused JSON. Review those paths against the new manifest and previous release before removing obsolete copies.

```sh
(
  set -e
  /usr/bin/python3 -B -m unittest -q
  node build.cjs --check
  for suite in about adventures editorial_stories heatmap highlights local maps photo_ui public_albums; do
    node "tests/test_${suite}.cjs"
  done
  node tests/test_public.cjs index.html --index-photos
  node tests/test_photo_delivery.cjs index.html --videos
  git diff --check
)
```

## GitHub Pages

The [workflow](.github/workflows/pages.yml) deploys prepared files on pushes to `main`. It does not run the importer or upload media. Keep Settings → Pages configured for GitHub Actions and `fratamicoadventures.com`. The publishing account needs write access to [Fratamicoj/website](https://github.com/Fratamicoj/website). If direct pushes are restricted, merge a reviewed pull request into main.

1. Preview the changed pages, update PROJECT.md, and run verification. Use `git status --short` and stage explicit paths with `git add --` followed by those paths. Include changed source, tests, documentation, regenerated template, homepage, and affected album files as applicable. Keep account exports, local photos, receipts, and credentials private.
2. Review `git diff --cached --stat`, `git diff --cached`, and `git diff --cached --check`. Commit with a descriptive message. Fetch again and review `git log --oneline origin/main..HEAD`. When authorized to publish from synchronized main, run `git push origin main`.
3. Check [Publish travel journal](https://github.com/Fratamicoj/website/actions/workflows/pages.yml) for that commit. After success, run both checks below and open the affected links on [the live site](https://fratamicoadventures.com/). If a release breaks the site, follow the [rollback instructions](scripts/MEDIA_PUBLISHING.md#build-and-release).

```sh
node tests/test_photo_delivery.cjs index.html --videos --live
node tests/test_public_albums.cjs --live
```

## Homepage and maps

Open `index.html` for the full local journal. The world map, carousel, and photo grid each have one entry per adventure, ordered by the latest visit. Mammoth Lakes, San Diego, and Washington, D.C., each have one entry across all seasons and years. Independent trips keep separate dots at their own coordinates. Expand and zoom the map or use the arrows to browse overlapping dots. For heatmaps of original recordings, open `TravelLibrary/Preview.html`.

The world dots use public domain [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) land polygons at 1:50 million. Local maps use data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [OpenFreeMap](https://openfreemap.org/) serves [OpenMapTiles](https://openmaptiles.org/) vector tiles for visible maps. The HTML reads the tiles locally. Requests reveal the approximate viewport to the tile service. They do not include the original tracks, photos, or captions. The separate private Strava API reader disables basemap requests.

The offline Mammoth overlay uses OSM runs, lifts, and landmarks from [Trailcheat](https://github.com/peptoklife/trailcheat/tree/main/ski/mammoth-mountain/data). The bundled data in `src/routeData.json` and `src/mammoth.json` uses latitude, longitude order. No server or API key is required to open a page. With no network, use the route overlays or try **Retry** after reconnecting.

