# Publishing photos, videos, and route albums

Use this guide when updating the galleries or route albums on [Fratamico Adventures](https://fratamicoadventures.com). An upload makes the files publicly accessible through CloudFront. A push to `main` separately deploys the prepared homepage and referenced route albums. Verify both operations before reporting a release. Never publish a maps-only rebuild over a live gallery by accident.

## What belongs where

| Destination | Contents |
| --- | --- |
| [Fratamicoj/website](https://github.com/Fratamicoj/website) | Code, tests, the generated `index.html`, and public route JSON under `public-albums/`. Its public `photoFeed` holds the CloudFront base, image hashes, cover choices, and ordered placements. Each placement has its own caption, activity title, and recorded GPS when available. |
| Private S3 bucket `fratamicoadventures-media` in `us-east-2` | Optimized JPEGs under `photos/v1/<sha256>.jpg` and video clips under `photos/v1/<sha256>.mp4`. CloudFront serves them at `https://d1sv1htalr3poi.cloudfront.net/`. Image keys describe the bytes. Identical bytes can serve multiple sizes and captions. |
| Private Mac and backups | The sibling `TravelLibrary`, source files, original descriptions, exact times, source videos, `data/development/`, `data/about/`, `private/photo-plan/`, credentials, and local profile configuration. These folders never go into Git or a bulk upload. The temporary preview is not a backup. |

Keep the family’s writing exactly as imported. Omit generated source notices, internal IDs, and local paths. Never infer missing photo GPS from a nearby route. Capture times help place photos locally. Optimized images contain no EXIF. Public coordinates and captions are readable by anyone with the page or its Git history.

## Prepare locally

1. Start at the repository root on a Mac with Xcode command line tools, Python 3.9+, Node 18+, FFmpeg (including ffprobe), and AWS CLI v2. Read [PROJECT.md](../PROJECT.md), inspect `git status --short --branch`, and check for other sessions editing the site. Follow [the folder guide](../data/README.md) for new imports. Keep the current working library beside the checkout.
2. Use [Adventures.command](../Adventures.command) for changes to local groupings or imports. An existing valid local album set is sufficient to plan photos. On an older checkout without the offline journal reader, use the Mac that built the approved albums. Do not extend the session deadline or assume a fresh clone contains the family library.
3. Open [index.html](../index.html) from disk. Check covers, both activity titles on shared outings, gallery order, captions, GPS, and the three About us pictures when present. The file can use local images, so it cannot establish that CloudFront works. Preserve `data/development/covers.json`. Use [the separate originals workflow](README.md#optional-separate-review-for-new-originals) for a single reviewed permanent visit.
4. Check the inventory and run the full offline plan, or double-click [ReviewPhotos.command](../ReviewPhotos.command) for the full plan. Compare the counts with the family’s intended selection. The plan binds the album hashes, expiry, optimized file keys, and any About us images. Rebuild after changes. Check both the photo and video counts. The uploader must use the same `--videos` choice as the plan.

Each distinct MP4 gets a JPEG preview. FFmpeg copies H.264 video and optional AAC audio into a new file with playback information at the start. It removes source tags, chapters, and additional streams. The public feed carries the original captions, activity titles, and any recorded coordinates for each use. Recorded voices and any identifying content in the footage will be public.

```sh
node tests/test_local.cjs
/usr/bin/python3 -B scripts/index_photos.py --videos --inventory
/usr/bin/python3 -B scripts/index_photos.py --videos
```

## Check access without uploading

Use only the named family profile. Never try personal profiles, change defaults, copy CloudShell credentials, or include account details in Git. CloudShell and a local CLI use separate sessions. If local sign-in is needed, use [AWS console sign-in for the CLI](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html) with the family account and the named profile. The user completes authentication in the browser. A successful console login alone does not confirm bucket access.

Set `ACCOUNT_ID` in the local shell to the family’s independently confirmed 12-digit account ID. Do not derive the expected ID from whichever account happens to be signed in. With the current plan, run the access check.

```sh
aws configure list-profiles
/usr/bin/python3 -B scripts/upload_photos.py --index --videos --check-access --profile fratamico-adventures --account-id "${ACCOUNT_ID:?Set the confirmed family account ID}"
```

This read-only check verifies the caller, the expected bucket owner, and a real S3 metadata request for one planned key. A missing object is normal on a first release. A 403 stops the run. Confirm the family identity can inspect the bucket and objects, distinguish a missing key from access denied, and create new objects under the photo prefix. The check never uploads files and makes no claim about write access. No IAM simulation permission is needed. A DNS error requires a networked environment. An absent profile requires family sign-in. Never make the bucket public.

## Upload and verify

After authorization for this selection, run the uploader. Do not sync a directory. Keep the Mac awake. Allow free disk space for the staged web copies and bandwidth for both upload and verification.

```sh
/usr/bin/python3 -B -u scripts/upload_photos.py --index --videos --routes --upload --profile fratamico-adventures --account-id "${ACCOUNT_ID:?Set the confirmed family account ID}"
```

The uploader prepares the album photos, clips, and video thumbnails, checks hashes against the plan, inspects existing objects, skips exact matches, and conditionally creates missing keys. It never deletes bucket objects. The first missing image is a real approved file. The uploader must create it with `If-None-Match: *` and verify it through CloudFront before sending any more. A mixed release also checks one MP4 before the bulk transfer. If all objects already exist, it verifies them without a test write.

The uploader fetches every expected image and clip through CloudFront and compares its MIME type, size, and SHA-256 before writing `private/photo-plan/verified.json` and the local `data/development/photo-links.js`. A denied PutObject stops the upload. Check the family role and bucket policy for the photo prefix. A failed CloudFront check can leave a file in S3. Retry the same approved plan to reuse exact matches. Never manufacture a receipt or use a prior receipt as proof of a failed run.

The `--routes` option prepares the public album index and a separate JSON file per album. These files include the recorded route geometry, elevation, visit dates, activity titles, caption text, verified media hashes, and route assignments. They omit exact recording times, private notes, source identifiers, and credentials. Check that the route selection is intended for public sharing before committing it. The same files support the season browser, gallery filters, and replay. Only referenced album files are staged for Pages.

## Build and release

For code, layout, or map changes with an unchanged photo selection, reuse the last matching verified receipt. A fresh checkout needs the private receipt and library from a trusted backup to regenerate the site. For changed photos or captions, repeat planning and verification. Identical objects will be reused.

```sh
/usr/bin/python3 -B scripts/build_site.py --index-photos
node build.cjs --check
/usr/bin/python3 -B -m unittest -q
node tests/test_public.cjs index.html --index-photos
node tests/test_photo_delivery.cjs index.html --videos
node tests/test_public_albums.cjs
node tests/test_photo_ui.cjs
node tests/test_adventures.cjs
node tests/test_maps.cjs
node tests/test_heatmap.cjs
git diff --check
git status --short --branch
```

Serve the prepared homepage and `public-albums/` together over HTTP to check the hosted edition on mobile and desktop. Check the header, cards, repeated shots, full viewer, Google Maps links, and About us collage. The public gallery uses the approved public maps. Both viewers use the same route and replay interface. The deployment checks require both stills and clips.

Update [PROJECT.md](../PROJECT.md) outside the generated summary. Stage explicit site, source, test, and documentation paths. Review the staged diff and commits ahead of the remote before pushing. Exclude unrelated work. [Pages](../.github/workflows/pages.yml) deploys `index.html` and its referenced public albums on a push to `main`. A feature branch does not publish the site.

After the Pages run succeeds, check the actual domain.

```sh
node tests/test_photo_delivery.cjs index.html --videos --live
node tests/test_public_albums.cjs --live
```

The check compares the deployed HTML with the prepared page and verifies sample CloudFront bytes for cards, thumbnails, large images, video clips, posters, and the collage. It also checks that the server accepts byte ranges for video seeking. If it fails, check the Pages commit, propagation, and CDN responses. Record the release commit, verified counts, and outstanding issues in the project notes. For a rollback, publish the prior known-good homepage through a new reviewed commit. Removing a reference does not revoke access to an already uploaded object.
