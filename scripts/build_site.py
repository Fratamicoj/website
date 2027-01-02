#!/usr/bin/env python3
"""Rebuild the website and verify the single HTML file for Pages. Never upload it."""
import argparse
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--originals-only", action="store_true", help="Skip the private journal refresh")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--index-photos", action="store_true", help="Attach verified galleries with captions, activity titles, and GPS")
    mode.add_argument("--reviewed-media", action="store_true", help="Use verified albums from TravelLibrary/Publishing")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    prepare = [sys.executable, "-B", "scripts/family_library.py", "--prepare-site"]
    if args.originals_only or args.reviewed_media or args.index_photos:
        prepare.append("--originals-only")
    if args.reviewed_media:
        prepare.append("--reviewed-media")
    if args.index_photos:
        prepare.append("--index-photos")
    check = ["node", "tests/test_public.cjs", "index.html",
             "--index-photos" if args.index_photos else "--reviewed-media" if args.reviewed_media else "--maps-only"]
    for command in (["node", "build.cjs"], prepare, check):
        subprocess.run(command, cwd=root, check=True)
