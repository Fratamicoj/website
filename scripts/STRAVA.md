# Private Strava reader for Mac

Run commands from the website root. For the monthly check, run `./Fetch.command`. **B** resumes a private history download within its original seven-day window. It does not advance a monthly checkpoint. See [monthly refresh](../README.md#monthly-refresh-on-the-mac) for permanent imports.

## First run

1. Each athlete may use their own app in [Strava API settings](https://www.strava.com/settings/api), or both may authorize a shared app with capacity for both parents. Use `localhost` as the callback domain. The owner enters the client ID and secret privately in Terminal. Keep secrets out of chat, Git, and screenshots.
2. Open **Journal.command** and enter **B** to download both private journals under one trusted Mac login. Each user of that login can access both. On a joint first setup with neither parent connected, **B** uses one app for both. To start with independent apps, connect each parent separately with **M** or **D** and **13** before using **B**. For separate Mac logins, use **M** or **D** and then **13** in the corresponding login.
3. For each new connection, the athlete chooses whether to include Only You activities and hidden map areas. The default is Everyone and Followers. Open the printed authorization link in a fresh Chrome Incognito window on this Mac. Check the athlete name before approval. Close the first Incognito session before the second login. The script stores separate OAuth credentials and opens no preview.
4. Keep Terminal open. The joint command alternates between ready accounts. Each app observes its own limits. A pause applies to every profile using that app, and other apps can continue. Control-C pauses it. Repeat the same command to resume from the saved position during the seven-day window. **14** opens one downloaded activity by number after pausing or finishing.
5. For an estimate only, choose **M** or **D** and then **12**. Option **1** connects and opens a 21-day preview. Option **2** also enables weekly previews. Use **10** for a trip by date, **11** for recent activities with photos, **7** for status, or **8** to disconnect.

The included Python script uses only the standard library. Python 3.9 or later is required. If needed, use the [macOS installer](https://www.python.org/downloads/macos/). If Finder will not run the menu, open Terminal, type `cd ` with a space, drag the website folder onto Terminal, press Return, and run one of the following commands.

## Switch an existing profile to its own app

Press Control-C once in the current download. Open **Journal.command**, choose **D**, then **15**. For Mom, use **M** instead. The other profile must already be connected. Enter the selected athlete’s new Client ID and Client Secret in Terminal. The secret stays hidden. Open the printed link in a fresh Chrome Incognito session on this Mac and approve as that athlete. No access token or refresh token needs to be copied.

The reader preserves the selected profile’s read permissions and preview window. It checks the athlete against the saved account and journal before replacing that profile’s connection. A cancelled sign-in, wrong athlete, or rejected key leaves the previous connection and offline files intact. This does not revoke the previous app at Strava. Both downloads resume from their original checkpoints. Look for **Mom and Dad · separate Strava apps**. Use **B** on future runs. Repeating **15** reuses the separate connections once they are in place.

## Return to a shared app

To use Mom’s existing app for Dad again, run the shared-app command below. In Chrome, check that Strava is signed in as **Dad** before opening the link printed by Terminal. Strava can reuse his previous approval automatically. If asked, approve as Dad. The script uses the saved app ID and secret locally. Each parent has a separate athlete token. Changing apps replaces the selected athlete’s saved connection, so returning to a previous app needs a fresh browser exchange even if the approval remains valid.

The reader checks the athlete against Dad’s saved identity and checkpoint before replacing his connection. It keeps his existing read scope and the original journal dates. Look for **Mom and Dad · shared Strava app**. The two profiles then share one rate limit. Repeating the same command reuses the connection. An activity list HTTP 404 can still occur after switching apps.

## Reader commands

The joint command uses both profiles in one Mac login. For single-profile commands, replace `dad` with `mom` as needed. No activity data or credentials go into Git.

| Purpose | Command |
| --- | --- |
| Download both private journals, waiting at quota resets | `python3 -I -B strava_sync.py download --both --wait` |
| Connect Dad’s personal app once and resume both | `python3 -I -B strava_sync.py download --both --wait --separate-app dad` |
| Reconnect Dad through Mom’s app and resume unfinished work | `python3 -I -B strava_sync.py download --both --wait --share-app-from mom` |
| Download one journal up to the current quota | `python3 -I -B strava_sync.py --profile dad download` |
| Open the first downloaded activity | `python3 -I -B strava_sync.py --profile dad offline 1` |
| Connect and preview | `python3 strava_sync.py --profile dad setup` |
| Connect, preview, and enable Sundays at 9 a.m. | `python3 strava_sync.py --profile dad setup --weekly` |
| Connect including Only You activities and hidden map zones | `python3 strava_sync.py --profile dad setup --include-private` |
| Set a shorter recurring window when connecting | `python3 strava_sync.py --profile dad setup --days 10 --weekly` |
| Open the private journal | `python3 strava_sync.py --profile dad view` |
| Connect if needed and estimate from activity lists only | `python3 strava_sync.py --profile dad estimate --connect` |
| Include point times and elevations for a particular trip | `python3 strava_sync.py --profile dad view --from 2025-06-08 --to 2025-06-20 --streams` |
| Force a refresh | `python3 strava_sync.py --profile dad sync` |
| Inspect the last week without opening the viewer | `python3 strava_sync.py --profile dad sync --days 7 --no-open` |
| Show trips with photos from a chosen period | `python3 strava_sync.py --profile dad view --from 2026-09-14 --to 2026-09-23 --title "Central Europe" --photos-only` |
| View a past trip grouped by sport | `python3 strava_sync.py --profile dad view --from 2025-06-08 --to 2025-06-20 --title "Corsica"` |
| Turn the schedule on or off | `python3 strava_sync.py --profile dad weekly on` or `python3 strava_sync.py --profile dad weekly off` |
| Check local status | `python3 strava_sync.py --profile dad status` |
| Revoke authorization and remove the connection and weekly preview | `python3 strava_sync.py --profile dad disconnect` |

Dates are inclusive UTC calendar days. Replace the Corsica dates with your own. Without a title, each activity is its own entry. With a title, the viewer combines GPS activities of the same journal category in chronological order. Narrow the dates to exclude routine workouts. Walks appear under Hiking and snowboard activities under Skiing. Exact sport names appear in Activities.

## Temporary downloads

**An activity list returned HTTP 404.** Resume with the ordinary download command. After a failed page and a failed date retry, the reader divides that batch into smaller requests down to individual list positions. It uses the existing read budget and pauses if failures are widespread. A label of `invalid upload ID` appears only when Strava reports that specific error. The reader logs no response bodies.

An empty page ends pagination. Unresolved positions count separately from photo or video gaps and keep the journal incomplete. Once pagination ends, the reader rechecks these positions once per run. If the problem persists, retry later or compare with an original account export. An unresolved position alone says nothing about whether the activity contains GPS or media.

**Download** starts from the newest visible GPS activities, with no activity date cutoff. It uses the same route and photo selection as the viewer. It only requests new list pages as needed, saves completed activities individually, and keeps the unfinished activity’s detail or stream so a quota stop before the photo list does not cost another detail request. Without `--wait`, the command stops at the current limit. With `--wait`, it waits until the quarter-hour or midnight UTC, subject to session expiry. Leave the Mac awake. No weekly job is installed by this command.

**Offline files have no automatic deletion timer.** The reader keeps each profile’s saved activities, embedded media, additional clips, and progress in its own `offline` folder under `~/Library/Caches/TheLongWaySync/`. An interrupted run resumes from the same session, including after the first 24 hours. Logging in again, a failed token refresh, a status check, and disconnecting all leave the offline files in place. The separate weekly preview still has a 24-hour cache.

**Activities with many videos.** The offline reader embeds up to 96 MiB of encoded video per activity. When a clip would exceed that total, it saves the original downloaded video in that profile’s private `offline/clips/` folder and continues with the other clips. Each video still has a 64 MiB limit. Keep the clips folder with the activity files. Option **14** plays these clips from this Mac with seeking enabled. Keep Terminal open while watching. Reopen the activity when the 15-minute viewer session ends.

**Recover earlier size skips.** Press Control-C once and rerun the usual download or choose **B**. The reader checks activities previously marked `activity size limit` once, without repeating the activity or route requests. It compares existing videos by unique capture time or identical content, keeps the original media, and saves recovered clips. The retry needs an available video link. A missing link, a failed response, or an individual file above 64 MiB can still prevent recovery. Normal previews and weekly updates remain self-contained.

**If upgrading from the original reader**, press Control-C in its Terminal and rerun the download command. An already running process keeps its original cleanup behavior. Confirm that the new startup message says “no automatic deletion of offline files.” If a weekly job was installed using an older copy, reinstall it with `weekly on` for that profile before resuming.

**Manual cleanup is required.** The reader prints the deadline at startup and stops fetching and displaying this journal seven days after its original start. Reconnecting or restarting does not reset that clock. The files remain on disk until manually removed or cleared by macOS. Remove the affected profile’s offline data manually within the [Strava API Policy](https://www.strava.com/legal/api_policy) cache period, or sooner on revocation or deletion request. Use account exports and your own originals for the separate permanent website library.

## What sync does

- The default read permission covers Everyone and Followers activities and excludes privacy-zone data. The `--include-private` option requests wider read access. Neither mode requests write access.
- The script fetches the rolling 21-day window again, deduplicates activities by ID, and replaces the local snapshot. That picks up new activities, later photo additions, edits, and removals in the window. Choose a custom window up to 90 days for an older trip. It is a recent-activity viewer, with no permanent API archive.
- Activity lists cost one read per page of up to 200 activities. The reader follows short pages through the final empty page and deduplicates activity IDs. **Estimate** scans all authorized dates and reports counts without requesting individual details, streams, or photos. Its estimate covers the additional detail and photo-list reads. Running a separate preview lists the selected dates again.
- A route line or a valid start or end coordinate qualifies any sport for a closer look. A workout with no visible GPS evidence costs zero additional reads. Hidden routes can be missed. When neither the activity map nor the summary map draws a usable route, the reader tries one GPS stream. An unusable result skips the photo request.
- One detail request usually supplies the route line, title, description, and backup cover photo. A second read gets photo metadata and URLs if the count is positive or unknown. Image files download separately from the photo host. The one-time **CheckStrava.command** test reports route source and post text availability without printing the text.
- Map lines have no per-point times or elevations. Use **10** with the time and elevation option or pass `--streams` to request those values for a particular trip. This adds up to one read per route and helps match photos with only capture times or ambiguous GPS on repeated passes.

The owner-only photo list can include direct MP4, MOV, or WebM files, or a video playlist (HLS). The reader tries the highest-bandwidth rendition first. If a playlist link is unavailable or incomplete, it can try up to two other renditions from that playlist. It accepts compressed playlists and HTTPS links to Mux subdomains within playlists. Local FFmpeg combines complete, unencrypted streams into an MP4 without re-encoding. Only the streaming option needs FFmpeg. The reader checks the local PATH and standard Homebrew locations. Direct video files still work without it.

**Video checks** summarizes outcomes for the current session. For example, `HLS saved` means a playlist yielded a saved MP4, `poster only` means the record offered only a still image, and `HLS HTTP 403` means the host denied a request. A video indication alone does not establish that a playable link was included. Diagnostics contain counts and fixed labels. Media requests exclude Strava account tokens, and FFmpeg receives local bytes only. The reader skips unsupported hosts, redirects, protected, live, or byte-range playlists, DASH, and Instagram posts. It limits each stream to 256 additional requests and its downloaded segments to 64 MiB. It retains captions, coordinates, and capture times when available. Unplaced media stay in the gallery.

On resume, the reader makes a one-time pass over older records flagged for an unapproved stream host, an unfinished playlist, or a poster or unsupported response. Each affected activity normally costs one media-list API read. The reader keeps saved photos, tracks, and clips. On a partial recovery, it matches existing clips by unique timestamp or identical bytes before appending new ones. If it cannot identify a previous clip, it leaves the activity intact. Further restarts skip completed checks. Two unavailable lists or two unsuccessful checks for older unclassified gaps can defer remaining checks until another clip downloads. A gap alone could also be a photo.

At startup, at quota pauses, and on exit, Terminal shows the oldest saved activity date and GPS route counts by calendar year. These omit queued activities. The earliest year may still be in progress. Compare the same months across years when estimating remaining work.

- The reader checks the read and overall limits by app ID and counts retries. Every athlete uses their own authorization, including on refresh. A quota pause never switches credentials. The checkpoint records the joint app count and the latest daily read usage, limit, and observation time when available. Profiles on the same app report a shared total. A local 90-read allowance applies until Strava supplies both sets of headers. Each photo is limited to 10 MiB and each video to 64 MiB. Photos and videos have separate 96 MiB limits for embedded data per preview or downloaded activity. Offline downloads store additional videos separately. A rate-limited run preserves the previous complete weekly preview. Scheduled runs retry once at the next check after hitting a read limit, then wait for the next Sunday cycle. Manual refresh remains available.
- Sunday updates use a macOS LaunchAgent in the logged-in user session. The Mac needs internet access, a valid Python installation, and a logged-in account. The job runs when enabled if a refresh is due. A check on login and every six hours clears stale data and catches missed Sunday runs. Active sessions use local time. A sleeping or offline Mac can delay a run. Check status and the local job log after a missed update. Re-run `weekly on` if Python or the sync script changes.
- Without weekly mode, the preview stays in process memory. With weekly mode, a fresh default-window snapshot may be reused for 24 hours. Expired snapshots are excluded and cleaned up on the next local check. Custom date ranges and grouped views are temporary. The browser loads a self-contained page from a random loopback address with a random path. The preview server stops after 15 minutes, or press Control+C. The open page expires after 24 hours from fetch. Close private tabs after use. Use **view** to open the journal again.
- Authorization uses a browser callback on 127.0.0.1. The script refreshes expiring access tokens and replaces rotated refresh tokens. You may have to reconnect if access is revoked, the app changes, or the subscription lapses. An authorization error calls for **setup** again. Use separate macOS logins for privacy. The profile names separate files and schedules. Anyone sharing the same Mac login could open either profile. Setup checks the athlete ID to avoid replacing a different athlete. The reader refuses to mix a new athlete with an existing offline journal.

## Privacy and local files

The account file contains credentials in plaintext with owner-only filesystem permissions. Keep the Mac login private and exclude the following folders from sharing. Strava may collect usage information under its API Policy. This self-managed reader sends requests to Strava and photo hosts. There is no separate operator receiving the athlete’s data.

- Credentials, last successful refresh time, weekly quota retry markers, installed job copy, and job log live in `~/Library/Application Support/TheLongWaySync/`.
- The transient weekly cache lives in `~/Library/Caches/TheLongWaySync/`.
- The original schedule lives at `~/Library/LaunchAgents/local.thelongway.weekly.plist`. Named profiles have a `mom/` or `dad/` subfolder under each data location and a corresponding `.mom.plist` or `.dad.plist` suffix on their job.

Use **disconnect** to revoke access and remove the connection and weekly preview. Remove offline copies manually as described above. If you already revoked through [Connected Apps](https://www.strava.com/settings/apps), run `python3 strava_sync.py --profile dad disconnect --local-only` with the appropriate profile and close private tabs. Do not send anyone those folders, the preview URL, the cache, or a saved copy of a private preview.

## References

- [Developer registration](https://developers.strava.com/docs/getting-started/)
- [OAuth scopes and token refresh](https://developers.strava.com/docs/authentication/)
- [Activity list, activity details, and streams](https://developers.strava.com/docs/reference/)
- [Earlier photo API documentation](https://strava.github.io/api/partner/v3/activity_photos/)
- [Request limits](https://developers.strava.com/docs/rate-limits/)
