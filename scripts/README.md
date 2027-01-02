# Rebuilding Fratamico Adventures

Start with [the monthly refresh](../README.md#monthly-refresh-on-the-mac). `./Fetch.command` checks recent activity lists using both saved profiles. `./Process.command` runs `scripts/match_photos.py --originals-only --browse` for the permanent collection. The commands below can be run separately from the repository root. Each stage runs its prerequisites.

| Command | Result in the local library |
| --- | --- |
| `/usr/bin/python3 -B scripts/import_gps.py` | Reconciles both parents’ Garmin and Strava originals. Check `Catalog/GPS.csv` for the source of each route and `Catalog/GpsReview.csv` for uncertain matches. |
| `/usr/bin/python3 -B scripts/group_trips.py` | Applies the trip rules. Check `Catalog/Visits.csv`, `Catalog/Sources.csv`, and `Catalog/SeasonSports.csv`. |
| `/usr/bin/python3 -B scripts/match_photos.py` | Joins photos, clips, and captions, refreshes the original-file preview, and builds the local albums used by `index.html`. Add `--browse` to open the result. |
| `/usr/bin/python3 -B scripts/build_site.py` | Rebuilds the templates, writes the root `index.html`, prepares the private albums while available, and verifies the embedded maps. The command never publishes. |

## The two sources

The first three commands scan the permanent library and also compare both unexpired private journals in memory while they are available. Add `--originals-only` to skip that comparison. A separate `--root` library runs independently. The permanent catalogs, [Preview.html](../../TravelLibrary/Preview.html), and public build exclude temporary journal data. A report of zero permanent media means there are no matched originals in Media or account exports yet.

A shared outing keeps the original files, displays one path, and brings together both galleries. A location pin requires a reliable match. A known activity can still have gallery photos when their position is uncertain. A unique original match supplies a timed track for the combined album. Original tracks on a different day can be added independently. Possible conflicts on the same day stay in the permanent preview for review.

Open [index.html](../index.html) directly to see the combined site. The private build checks the original sessions, writes into ignored `data/development/`, and records the first session deadline. The page falls back to the original maps when that deadline passes. No automatic cleanup runs. The separate [journal check](adventure_preview.py) accepts `--check` to test a sample without opening a browser.

[local_site.py](local_site.py) stores each distinct media file once. [covers.m](../processing/covers.m) ranks images locally for clarity, exposure, color, and framing. Local [cover choices](../data/README.md#private-development-files) take priority. Run `node tests/test_local.cjs` to check every album and cover offline.

## Maintenance

[family_library.py](family_library.py) owns shared import logic. The [processing modules](../processing/) handle GPS parsing, comparisons, grouping, map coverage, and rendering. The optional downloader remains separate at the root. Only the list check and [private reader](STRAVA.md) need a Strava connection. The four Python stages in the table run offline.

Back up the private library before moving computers. Restore it next to the checkout before rebuilding the homepage. Use [PROJECT.md](../PROJECT.md) for decisions, review items, and verification commands.

## Publishing photos, videos, and route albums

See [MEDIA_PUBLISHING.md](MEDIA_PUBLISHING.md) for account checks, release steps, verification, and recovery.

### John’s trip update

1. Open [index.html](../index.html) in the checkout and confirm the albums look right. The visible pictures and covers are the selection. No second picker is needed.
2. Double-click [ReviewPhotos.command](../ReviewPhotos.command). This checks all the active albums and sizes their pictures offline. It leaves the original files and the site alone. The private plan contains hashes, a snapshot identifier, and the same expiry as the local album session. Rerun after changing the albums.
3. Check the picture count and size, then review the caption, activity title, GPS, and capture time counts. **Stop here for a dry run.** Nothing is uploaded, and no account is needed.

For a quick inventory run `/usr/bin/python3 -B scripts/index_photos.py --videos --inventory`. A trial with `--album "Cycling Central Europe"` measures a single adventure without replacing the full plan. The launcher includes `--videos` for the full gallery.

The full plan also checks the three **About us** web copies in `data/about/` when that folder is present. Keep `sydney.jpg`, `cliffs.jpg`, and `lakeside.jpg` together when moving the site to another Mac. The first is a 1,280-pixel cover and the others are 480-pixel thumbnails. These images have no embedded metadata and stay outside the trip counts. The uploader checks the same three files against the plan. Only a verified photo build adds their CloudFront references to the published page. The originals in `pics/` stay local.

The planner reads the current album list and ignores stale files. FFmpeg prepares the selected clips, including audio, and creates JPEG poster images. It verifies each distinct photograph once. Repeated gallery positions and story covers reuse the same assets. The Mac encoder applies orientation and writes fresh JPEGs without EXIF. It caps the long edge at 480 pixels for thumbnails, 1,280 for selected covers, and 2,400 for large images. Small photos stay small.

The S3 bucket holds optimized images and MP4 clips for the site. The verified Pages build embeds a gallery in `index.html` with the CDN references, album order, captions, activity titles, and available GPS coordinates. This keeps each caption with its own use of the picture. A text change leaves the image keys unchanged. Review these fields before committing the page to the public repository. A map link opens only when someone selects the coordinates. Exact photo times, activity descriptions, and the source files stay local. Keep the private library and its backups separate from the website.

### Live release after explicit approval

CloudFront makes any uploaded picture public immediately. Use a named AWS CLI v2 profile and the expected account ID. The uploader requires access to check bucket ownership and object checksums, distinguish missing keys, and conditionally create objects. It rejects the default profile and discards ambient AWS settings. The read-only access check uses STS and S3. The live upload verifies the first new photo through CloudFront before sending the rest. Confirm the family has permission to publish the selected copies before a live release.

For a future authorized upload, set `ACCOUNT_ID` to the expected 12-digit account ID. Run these steps separately.

```sh
/usr/bin/python3 -B scripts/upload_photos.py --index --videos --routes --upload --profile fratamico-adventures --account-id "$ACCOUNT_ID"
/usr/bin/python3 -B scripts/build_site.py --index-photos
node tests/test_public.cjs index.html --index-photos
node tests/test_photo_delivery.cjs index.html --videos
node tests/test_public_albums.cjs
```

Omit `--upload` for an offline rehearsal. The live uploader checks the named account and bucket first. It re-encodes the photos and compares them with the plan before writing any objects. It never syncs a folder. It skips matching immutable objects and never deletes or overwrites bucket objects. Repeat the command after an interruption. Reads, storage, and delivery can incur charges. Only successful verification of every image through CloudFront writes the local delivery receipt. The image build matches galleries to public adventures, including separate visits with the same name. A missing or ambiguous match stops the build.

An ordinary build without the photo flag produces maps only. The file-based site keeps its local routes and positions. To see the hosted gallery separately, serve `index.html` and `public-albums/` together over HTTP. Review cards, galleries, the viewer, and map links on mobile and desktop before a separate Pages deployment. Removing a link does not make a previously uploaded image private.

### Optional separate review for new originals

Use `scripts/match_photos.py --originals-only` and `scripts/prepare_photos.py --choose` to review one newly imported visit with a separate photo selection. The saved JSON works with `scripts/upload_photos.py` followed by the file path. A verified visit can be built with `scripts/build_site.py --reviewed-media`. Keep that visit workflow separate from the full index selection.
