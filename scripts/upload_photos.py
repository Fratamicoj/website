#!/usr/bin/env python3
"""Check a saved selection offline by default. Only --upload can write to S3."""
from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import family_library as lib, photo_review as review, prepare_photos

BUCKET = "fratamicoadventures-media"
REGION = "us-east-2"
CACHE = "public, max-age=31536000, immutable"
MIME = "image/jpeg"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Amazon:
    def __init__(self, profile, account):
        if (not profile or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", profile)
                or profile.casefold() == "default" or not re.fullmatch(r"[0-9]{12}", account or "")):
            raise ValueError("Live uploads require a named non-default --profile and 12-digit --account-id")
        self.profile = profile
        self.owner = ["--expected-bucket-owner", account]
        self.account = account
        self.videos = set()

    def key(self, sha):
        name = review.key(sha)
        return name[:-4]+".mp4" if sha in self.videos else name

    def mime(self, sha):
        return "video/mp4" if sha in self.videos else MIME

    def aws(self, service, action, *args):
        # Discard ambient credentials, endpoint overrides and profile settings.
        env = {k: v for k, v in os.environ.items() if not k.startswith("AWS_")}
        env.update(AWS_EC2_METADATA_DISABLED="true", AWS_IGNORE_CONFIGURED_ENDPOINT_URLS="true")
        command = ["aws", "--profile", self.profile, "--region", REGION, "--no-cli-pager",
                   "--output", "json", service, action, *args]
        result = subprocess.run(command, capture_output=True, env=env, timeout=120)
        if result.returncode:
            if action == "head-object" and b"(404)" in result.stderr:
                return None
            if b"profile" in result.stderr and b"could not be found" in result.stderr:
                raise ValueError("Named AWS profile missing. Check aws configure list-profiles on this Mac")
            # Never echo credentials, account details, or raw server responses.
            if b"Could not connect" in result.stderr or b"Could not resolve" in result.stderr:
                raise ValueError(f"Cannot reach AWS for {action}. Check the network connection")
            if b"ExpiredToken" in result.stderr or b"refresh token has expired" in result.stderr.lower():
                raise ValueError("The family AWS session expired. Sign in again with the named profile")
            denied = b"AccessDenied" in result.stderr or b"(403)" in result.stderr
            if denied and action == "put-object":
                raise ValueError(f"S3 denied PutObject for {BUCKET}/{review.PREFIX}. "
                                 "Check the family role and the bucket policy. No overwrite attempted")
            if denied and action == "head-object":
                raise ValueError("S3 denied head-object. Check GetObject and ListBucket access for the photo prefix")
            if action == "put-object" and (b"PreconditionFailed" in result.stderr or b"(412)" in result.stderr):
                raise ValueError("S3 reports that the key already exists. Nothing was overwritten. Retry the same plan")

            raise ValueError(f"AWS {action} failed. Check the named profile and its permissions")
        return json.loads(result.stdout or b"{}")

    def check(self):
        caller = self.aws("sts", "get-caller-identity")
        if caller.get("Account") != self.account:
            raise ValueError("Wrong AWS account")
        self.aws("s3api", "head-bucket", "--bucket", BUCKET, *self.owner)

    def exists(self, sha, size=None):
        head = self.aws("s3api", "head-object", "--bucket", BUCKET, "--key", self.key(sha),
                        "--checksum-mode", "ENABLED", *self.owner)
        if head is None:
            return False
        if (head.get("ChecksumSHA256") != checksum(sha)
                or (size is not None and head.get("ContentLength") != size)
                or head.get("ContentType") != self.mime(sha) or head.get("CacheControl") != CACHE):
            raise ValueError("Existing S3 object conflicts with the plan. No overwrite allowed")
        return True

    def put(self, sha, path):
        self.aws("s3api", "put-object", "--bucket", BUCKET, "--key", self.key(sha),
                 "--body", str(path), "--if-none-match", "*", "--checksum-sha256", checksum(sha),
                 "--content-type", self.mime(sha), "--cache-control", CACHE, *self.owner)

    def verify(self, sha, size):
        url = review.CDN + "/" + self.key(sha)
        try:
            with urllib.request.build_opener(NoRedirect()).open(url, timeout=30) as response:
                data = response.read(size + 1)
                if (response.status != 200 or response.geturl() != url or
                        response.headers.get_content_type() != self.mime(sha) or len(data) != size or
                        review.digest(data) != sha):
                    raise ValueError("CloudFront returned unexpected photo content")
        except (OSError, urllib.error.URLError) as exc:
            raise ValueError("CloudFront delivery failed. Retry the same selection later") from exc


def checksum(sha):
    return base64.b64encode(bytes.fromhex(sha)).decode("ascii")


def stage(selection, photos, work):
    """Re-encode from eligible originals. Never send bytes from a review folder."""
    selected = review.validate(selection, photos)
    expected = {row["sha"]: row["variants"] for row in selection["photos"]}
    files = {}
    for sha, images in prepare_photos.derivatives(selected):
        if images is None or {n: review.digest(data) for n, data in images.items()} != expected[sha]:
            raise ValueError("Selected picture changed or failed to decode. Prepare again")
        for name, data in images.items():
            value = expected[sha][name]
            path = work / (value + ".jpg")
            if value not in files:
                lib.write(path, data)
                files[value] = path
    if sorted(files) != review.checksums(selection):
        raise ValueError("Missing photo size")
    return files


def transfer(root, selection, files, amazon):
    target = review.directory(root, selection["album"]) / "verified.json"
    delivered = deliver(files, review.checksums(selection), amazon)
    # The last complete receipt survives any interruption or failed verification.
    lib.write(target, review.encode(review.receipt(selection, delivered)))
    print("Saved the verified album locally. Site generation and deployment are separate.")


def batches(label, keys, operation):
    """Bound concurrent AWS calls. Finish one batch before scheduling the next."""
    if len(keys) < 64:
        return list(map(operation, keys))
    results = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for start in range(0, len(keys), 100):
            results.extend(pool.map(operation, keys[start:start+100]))
            print(f"{label} {len(results):,} of {len(keys):,}", flush=True)
    return results


def deliver(files, expected, amazon):
    if sorted(files) != sorted(expected) or not files:
        raise ValueError("Incomplete selection")
    amazon.check()
    sizes = {}
    for sha, path in files.items():
        if path.is_symlink() or lib.digest_file(path) != sha:
            raise ValueError("Staged derivative changed")
        sizes[sha] = path.stat().st_size

    def inspect(sha):
        return amazon.exists(sha, sizes[sha])

    def verify(sha):
        amazon.verify(sha, sizes[sha])
        return sha

    def first_upload(sha):
        print("Testing delivery with one planned file before the remaining uploads.", flush=True)
        amazon.put(sha, files[sha])
        verify(sha)
        print("S3 accepted the file and CloudFront returned the exact bytes.", flush=True)

    # Check the smallest image first. A new release can fail fast, and a retry
    # must still prove a real write if this image was already present.
    sample = min(sizes, key=sizes.get)
    missing = []
    if not inspect(sample):
        first_upload(sample)
        missing.append(sample)
    else:
        verify(sample)
    # Test an actual MP4 before a large mixed upload. A bucket or CDN can
    # allow the JPEG prefix while rejecting playback of a clip.
    clips = [sha for sha in files if files[sha].suffix == ".mp4"]
    delivered = [sample]
    if clips and sample not in clips:
        trial = min(clips, key=sizes.get)
        if inspect(trial):
            verify(trial)
        else:
            first_upload(trial)
            missing.append(trial)
        delivered.append(trial)
    remaining = [sha for sha in files if sha not in delivered]
    pending = [sha for sha, found in zip(remaining, batches("Checked", remaining, inspect)) if not found]
    if not missing and pending:
        first = pending.pop(0)
        first_upload(first)
        missing.append(first)
        delivered.append(first)
        remaining.remove(first)
    batches("Uploaded", pending, lambda sha: amazon.put(sha, files[sha]))
    missing.extend(pending)
    delivered.extend(batches("Verified", remaining, verify))
    print(f"{len(missing)} uploaded · {len(files)-len(missing)} already present · {len(delivered)} verified")
    return delivered


def from_index(args):
    from scripts import index_photos as ix, index_gallery
    saved = json.loads((ix.WORK / "renditions.json").read_bytes())
    client = Amazon(args.profile, args.account_id) if args.upload or args.check_access else None
    if client:
        client.check()
        if args.check_access:
            sample = next(iter(saved["variants"].values()))["thumb" if saved.get("videos") else "src"]
            present = client.exists(sample)
            state = "already present" if present else "not yet uploaded"
            print(f"Account and bucket confirmed. S3 checked a planned image ({state}). "
                  "Read-only check passed. The first live upload tests write access.")
            return
    if args.videos != saved.get("videos", False):
        raise ValueError("Use the same --videos choice for the plan and upload")
    plan = ix.snapshot(lib.HERE / ix.BASE, videos=args.videos)
    if saved["version"] != plan.version or set(saved["variants"]) != (set(plan.sources) | set(plan.clips)):
        raise ValueError("The visible set changed. Run index_photos.py again")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        about = ix.about_photos(lib.HERE / "data/about", work)
        if about != saved.get("about", []):
            raise ValueError("About us changed. Run index_photos.py again")
        variants = ix.measure(plan, work)
        if args.videos:
            from scripts import web_videos
            variants.update(web_videos.measure(plan, work))
        if variants != saved["variants"]:
            raise ValueError("The image sizes changed. Repeat the full dry run")
        files = {p.stem:p for p in work.iterdir() if p.suffix in (".jpg",".mp4")}
        if not args.upload:
            index_gallery.layout(plan, variants)
            plan.check()
            print("Offline dry run. No AWS or CloudFront requests.")
            return
        index_gallery.publish(plan, variants, files, client, about, routes=args.routes)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("approval", type=Path, nargs="?")
    parser.add_argument("--index", action="store_true", help="Use the last full index.html photo plan")
    parser.add_argument("--routes", action="store_true", help="Prepare public album tracks after verification")
    parser.add_argument("--videos", action="store_true", help="Include the clips from the reviewed index plan")
    parser.add_argument("--root", type=Path, default=lib.DEFAULT)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--upload", action="store_true", help="Make the reviewed photos publicly accessible")
    mode.add_argument("--check-access", action="store_true", help="Check the named account, bucket, and a planned key without writing")
    parser.add_argument("--profile")
    parser.add_argument("--account-id")
    args = parser.parse_args()
    if args.routes and not args.videos:
        parser.error("--routes requires --videos")
    if args.videos and not args.index:
        parser.error("--videos requires --index")
    if args.check_access and not args.index:
        parser.error("--check-access requires --index")
    if args.index == bool(args.approval):
        parser.error("Choose --index or one approval file")
    if args.index:
        os.umask(0o077)
        return from_index(args)
    with review.library(args.root) as root, tempfile.TemporaryDirectory() as tmp:
        selection = json.loads(args.approval.expanduser().read_bytes())
        paths, counts = review.inventory(root)
        _, photos, _ = review.scan(root, paths, counts)
        files = stage(selection, photos, Path(tmp))
        print(f"{len(selection['photos'])} approved photos · {len(files)} unique objects · "
              f"{sum(p.stat().st_size for p in files.values()):,} bytes before remote skips")
        if not args.upload:
            print("Offline dry run. No AWS or CloudFront requests.")
            return
        transfer(root, selection, files, Amazon(args.profile, args.account_id))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit("Photo transfer stopped. " + str(exc))
