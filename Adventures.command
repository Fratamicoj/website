#!/bin/zsh
cd "$(dirname "$0")" || exit 1
exec /usr/bin/python3 -B scripts/match_photos.py --browse
