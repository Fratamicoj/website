#!/bin/zsh
# Compare both recent Strava lists with the family's imported exports.
set -eu
cd -- "${0:A:h}"
exec /usr/bin/python3 -B -m scripts.fetch_recent "$@"
