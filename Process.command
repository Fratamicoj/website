#!/bin/zsh
# Import originals, group shared outings, match media, and refresh the private preview.
set -eu
cd -- "${0:A:h}"
exec /usr/bin/python3 -B scripts/match_photos.py --originals-only --browse "$@"
