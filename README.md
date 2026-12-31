# The Long Way

A family travel journal for cycling, skiing, and hiking trips. Open [index.html](index.html) locally in a browser to see eight sample trips. Try Corsica to explore three rides and the photos along each route. The example GPS paths come from published routes and piste data. The images, dates, and photo placements illustrate what an album could look like. See **Map sources** in the journal for credits.

## Working on the website

- **View** — Open `index.html` directly. The maps, fonts, photo samples, and short video are embedded. No account, dependency installation, or server is needed.
- **Edit** — Work in `src/`. The layout starts in `page.html`, with the world map in `atlas.js`, trip maps in `detail.js`, and photo matching in `import.js`.
- **Rebuild** — Run `node build.cjs` with Node.js 18 or later. Commit the source and updated `index.html` together. Run `node build.cjs --check` to verify they match.
- **Family trips** — Use **Add trip** in the footer with original photos and GPS tracks. For Garmin, [export the activity to GPX or TCX](https://support.garmin.com/en-US/?faq=W1TvTPW8JZ6LfJSfK512Q8). See [A separate family website](#a-separate-family-website) to combine trips into a shareable journal. Loading a trip in the editor keeps it local to your browser.
- **Private sync** — The optional Mac tool below opens a local view of one athlete’s recent activities. It does not publish activities, write to the website, or push private data into Git.

This is a public source repository. Keep personal recordings, private activity data, and credentials outside the checkout. Check every route, photo, and embedded metadata field before publishing any family album. The checked-in website uses example content only.

## Optional Strava reader for Mac

## First run

1. Use the athlete’s own Mac login. Open [Strava API settings](https://www.strava.com/settings/api) while signed into that athlete’s Strava account. Strava currently requires a subscription to create an application. A new single-player app works for the account that created it.
2. Create or open a personal app. Give it a name such as The Long Way, use the authorization callback domain `localhost`, and complete the remaining fields truthfully. Keep the client ID and secret handy. Never put the secret in an HTML file, message, screenshot, or shared folder.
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
2. Open **index.html** directly. Scroll to **Add trip**. Drop in one trip’s GPX or TCX files and media, check the automatically placed photos, adjust placements, and save. Choose **Save trip as HTML** on the new trip.
3. Put the individual trip HTML exports in a folder called **Trips** inside this package. Keep one export per trip. Run `python3 strava_sync.py build Trips`.
4. Open **Family-Journal.html**. The builder removes exact track timestamps and combines those trips into one offline website. It retains precise route coordinates, dates, names, captions, and the embedded media bytes, including any remaining EXIF. Review all of those before sharing. Rebuild with `python3 strava_sync.py build Trips --replace` after adding another trip. No upload is performed.

## Verification and references

Run `python3 -B -m unittest -v` in this folder for offline tests. These use simulated API responses, temporary files, and no network. The script has no embedded account or tokens.

- [Developer registration](https://developers.strava.com/docs/getting-started/)
- [OAuth scopes and token refresh](https://developers.strava.com/docs/authentication/)
- [Activity list, activity details, and streams](https://developers.strava.com/docs/reference/)
- [Earlier photo API documentation](https://strava.github.io/api/v3/activity_photos/)
- [Request limits](https://developers.strava.com/docs/rate-limits/)

