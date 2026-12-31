#!/bin/zsh
# Fratamico Adventures — run on the athlete's Mac.
set -u
cd -- "${0:A:h}" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)' 2>/dev/null; then
  echo 'Install Python 3.9 or newer from https://www.python.org/downloads/macos/ first.'
  exit 1
fi
echo "Fratamico Adventures"
echo "1   Connect to Strava and preview"
echo "2   Connect and enable weekly updates every Sunday at 9 AM"
echo "3   Open private journal"
echo "4   Refresh now"
echo "5   Enable weekly updates"
echo "6   Stop weekly updates"
echo "7   Check status"
echo "8   Disconnect and delete private sync data"
echo "9   Open Strava app registration"
echo "0   Exit"
printf "Choose a number and press Return  "
read -r choice
case "$choice" in
  1) python3 -I strava_sync.py setup ;;
  2) python3 -I strava_sync.py setup --weekly ;;
  3) python3 -I strava_sync.py view ;;
  4) python3 -I strava_sync.py sync ;;
  5) python3 -I strava_sync.py weekly on ;;
  6) python3 -I strava_sync.py weekly off ;;
  7) python3 -I strava_sync.py status ;;
  8) printf "Revoke access and delete local credentials and cached data? Type yes  "
     read -r confirm
     if [[ "$confirm" == yes ]]; then python3 -I strava_sync.py disconnect; fi ;;
  9) open 'https://www.strava.com/settings/api' ;;
  0) exit 0 ;;
  *) echo "No action taken." ;;
esac

