#!/bin/zsh
# Single-use private test. No profile, schedule, cache, or publication.
set -u
cd -- "${0:A:h}" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
python3 -I -B strava_sync.py check-photos
result=$?
printf '\nPress Return to close this check.  '
read -r answer
exit "$result"
