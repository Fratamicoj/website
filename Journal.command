#!/bin/zsh
# Fratamico Adventures — run in the athlete’s own Mac login.
set -u
cd -- "${0:A:h}" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)' 2>/dev/null; then
  echo 'Install Python 3.9 or newer from https://www.python.org/downloads/macos/ first.'
  exit 1
fi
echo "Fratamico Adventures  /  Private Strava reader"
echo "Use your own Mac login and approve only your own account."
printf "Choose B to download both, M for Mom, D for Dad, or Return for the original profile  "
read -r who
case "${who:l}" in
  b|both) exec python3 -I -B strava_sync.py download --both --wait ;;
  m|mom) athlete=mom ;;
  d|dad) athlete=dad ;;
  ""|default) athlete=default ;;
  *) echo "Unknown profile. No changes made."; exit 1 ;;
esac
reader=(python3 -I strava_sync.py --profile "$athlete")
echo
echo "Selected profile — $athlete"
echo " 1   Connect and preview GPS activities from the last 21 days"
echo " 2   Connect and enable Sunday updates at 9 AM"
echo " 3   Open private journal"
echo " 4   Refresh now"
echo " 5   Enable weekly updates"
echo " 6   Stop weekly updates"
echo " 7   Check status"
echo " 8   Disconnect and remove the connection and weekly preview only"
echo " 9   Open Strava app registration"
echo "10   Preview a trip by date"
echo "11   Preview recent GPS activities with photos"
echo "12   Connect if needed and estimate all visible history from activity lists"
echo "13   Download this private journal without a preview and wait for rate resets"
echo "14   Open one downloaded activity without using any API reads"
if [[ "$athlete" != default ]]; then
  echo "15   Connect $athlete's own Strava app and resume both downloads"
fi
echo " 0   Exit"
printf "Choose a number and press Return  "
read -r choice
case "$choice" in
  1|2)
    printf "Also request Only You activities and hidden map areas? [y/N]  "
    read -r include
    journal_args=(setup)
    if [[ "${include:l}" == y || "${include:l}" == yes ]]; then journal_args+=(--include-private); fi
    if [[ "$choice" == 2 ]]; then journal_args+=(--weekly); fi
    "${reader[@]}" "${journal_args[@]}" ;;
  3) "${reader[@]}" view ;;
  4) "${reader[@]}" sync ;;
  5) "${reader[@]}" weekly on ;;
  6) "${reader[@]}" weekly off ;;
  7) "${reader[@]}" status ;;
  8) printf "Revoke access and remove the connection and weekly preview for $athlete? Offline files require manual cleanup. Type yes  "
     read -r confirm
     if [[ "$confirm" == yes ]]; then "${reader[@]}" disconnect; fi ;;
  9) open 'https://www.strava.com/settings/api' ;;
  10)
    echo "Enter up to 90 days. Dates are inclusive and use UTC."
    printf "First day (YYYY-MM-DD)  "; read -r first
    printf "Last day (YYYY-MM-DD)  "; read -r last
    printf "Trip name (leave blank for individual activities)  "; read -r trip
    printf "Skip activities with zero photos? [y/N]  "; read -r filter
    printf "Include per-point times and elevation (one extra read per mapped activity)? [y/N]  "; read -r streams
    journal_args=(view --from "$first" --to "$last")
    if [[ -n "$trip" ]]; then journal_args+=(--title "$trip"); fi
    if [[ "${filter:l}" == y || "${filter:l}" == yes ]]; then journal_args+=(--photos-only); fi
    if [[ "${streams:l}" == y || "${streams:l}" == yes ]]; then journal_args+=(--streams); fi
    "${reader[@]}" "${journal_args[@]}" ;;
  11) "${reader[@]}" view --photos-only ;;
  12) "${reader[@]}" estimate --connect ;;
  13) "${reader[@]}" download --wait ;;
  14)
    printf "Entry number (1 is the first downloaded)  "; read -r number
    "${reader[@]}" offline "$number" ;;
  15)
    [[ "$athlete" != default ]] || { echo "Choose Mom or Dad first."; exit 1; }
    exec caffeinate -i python3 -I -B strava_sync.py download --both --wait --separate-app "$athlete" ;;
  *) echo "No action taken." ;;
esac
