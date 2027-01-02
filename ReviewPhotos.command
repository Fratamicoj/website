#!/bin/zsh
set -e
cd -- "${0:A:h}"
/usr/bin/python3 -B -u scripts/index_photos.py --videos
