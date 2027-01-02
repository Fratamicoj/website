"""Prepare local H.264 clips for the gallery, with JPEG thumbnails and no source tags."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from scripts import family_library as lib, photo_review as review, prepare_photos


def probe(path):
    data = subprocess.check_output(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
                                    "-show_format", "-show_streams", "-of", "json", str(path)])
    info = json.loads(data)
    codecs = [s["codec_name"] for s in info["streams"] if s["codec_type"] in ("video", "audio")]
    if codecs not in (["h264"], ["h264", "aac"]) or float(info["format"]["duration"]) <= 0:
        raise ValueError("Expected a playable H.264 clip with optional AAC audio")
    return info


def render(source, dest):
    original = probe(source)
    command = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file", "-i", str(source)]
    # Keep only the media streams. Drop private container, stream, and chapter metadata.
    subprocess.run([*command, "-map", "0:v:0", "-map", "0:a:0?", "-map_metadata", "-1",
                    "-map_metadata:s", "-1", "-map_chapters", "-1", "-c", "copy", "-fflags", "+bitexact",
                    "-movflags", "+faststart", str(dest)], check=True)
    output = probe(dest)
    if abs(float(original["format"]["duration"]) - float(output["format"]["duration"])) > .2:
        raise ValueError("Clip duration changed while preparing the web copy")
    tags = {"major_brand", "minor_version", "compatible_brands", "encoder", "language", "handler_name", "vendor_id"}
    for entry in [output["format"], *output["streams"]]:
        if set(entry.get("tags", {})) - tags:
            raise ValueError("Unexpected metadata in the web clip")
    poster = subprocess.check_output([*command, "-map", "0:v:0", "-frames:v", "1",
        "-vf", "scale=480:480:force_original_aspect_ratio=decrease", "-q:v", "4", "-f", "image2pipe", "-c:v", "mjpeg", "-"])
    return prepare_photos.clean_jpeg(poster)


def measure(plan, work=None):
    variants = {}
    with tempfile.TemporaryDirectory() as temp:
        for number, (sha, source) in enumerate(sorted(plan.clips.items()), 1):
            dest = Path(temp) / (sha + ".mp4")
            thumb = render(source, dest)
            if lib.digest_file(source) != sha:
                raise ValueError("A clip changed during processing")
            video_key, poster_key = lib.digest_file(dest), review.digest(thumb)
            if work is not None:
                lib.write(work / (video_key + ".mp4"), dest.read_bytes())
                lib.write(work / (poster_key + ".jpg"), thumb)
            variants[sha] = dict(src=video_key, thumb=poster_key)
            dest.unlink()
            if number % 50 == 0:
                plan.check()
                print(f"Checked {number:,} of {len(plan.clips):,} clips", flush=True)
    plan.check()
    return variants
