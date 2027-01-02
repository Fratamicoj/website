"""No live services. Synthetic originals, two tracks, and an in-memory object store."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile
import zlib

from scripts import family_library as lib, photo_review as review, prepare_photos, upload_photos as upload
from tests.test_library import gpx


def fixture_png(width, height, color, orientation=1):
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    # TIFF IFD with orientation and a private source description.
    tags = (b"II\x2a\0\x08\0\0\0" + struct.pack("<H", 2)
            + struct.pack("<HHII", 270, 2, 12, 38)
            + struct.pack("<HHII", 274, 3, 1, orientation) + bytes(4) + b"secret-test\0")
    scanlines = b"".join(b"\0" + bytes([color, 60 + y * 130 // height, 88]) * width for y in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"eXIf", tags) + chunk(b"tEXt", b"description\0private GPS")
            + chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b""))


def fixture(root):
    lib.init(root)
    (root / ".lock").touch()
    (root / "Tracks/mom/garmin/first.gpx").write_bytes(gpx())
    (root / "Tracks/dad/garmin/other.gpx").write_bytes(gpx(shift=.00005))
    (root / "Trips.csv").write_text("file,trip,title,region\nfirst.gpx,Test Island,Harbor loop,The coast\n"
                                    "other.gpx,Test Island,Harbor loop,The coast\n")
    a = fixture_png(3000, 1500, 38, 6)
    b = fixture_png(320, 200, 204)
    for name, data in (("mom/IMG_1001.png", a), ("dad/copy.png", a), ("dad/IMG_1002.png", b),
                       ("mom/unused.png", fixture_png(20, 20, 0)), ("mom/video.mov", b"video"),
                       ("private.png", fixture_png(32, 32, 50))):
        (root / "Media" / name).write_bytes(data)
    (root / "Captions.csv").write_text(
        "file,caption,track,taken_at,at\n"
        "mom/IMG_1001.png,Harbor at sunrise,first.gpx,2024-06-01T10:05:00Z,\n"
        "dad/copy.png,,other.gpx,,0.5\n"
        "dad/IMG_1002.png,IMG_1002,other.gpx,,\n")
    return review.digest(a), review.digest(b)


def selection(report, cover):
    return dict(album=report["album"], cover=cover,
                photos=[{k: row[k] for k in ("sha", "title", "variants", "fingerprint")}
                        for row in report["photos"]])


class Store:
    def __init__(self):
        self.objects = {}
        self.writes = 0
        self.interrupt = False
        self.missing = False

    def check(self):
        pass

    def exists(self, sha, size):
        return sha in self.objects

    def put(self, sha, path):
        if self.interrupt and self.writes:
            raise InterruptedError()
        assert sha not in self.objects
        self.objects[sha] = path.read_bytes()
        self.writes += 1

    def verify(self, sha, size):
        if self.missing or review.digest(self.objects[sha]) != sha or len(self.objects[sha]) != size:
            raise ValueError("Missing from CloudFront")


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.root = self.work / "Library"
        self.a, self.b = fixture(self.root)
        native = patch.object(lib, "native", side_effect=lambda root, jobs: [{} for _ in jobs])
        native.start()
        self.addCleanup(native.stop)
        quiet = contextlib.redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    def scan(self):
        paths, self.counts = review.inventory(self.root)
        albums, self.photos, self.issues = review.scan(self.root, paths, self.counts)
        self.album, = albums
        self.title = albums[self.album]

    def test_scope_duplicates_and_conflicts(self):
        self.scan()
        self.assertEqual(set(self.photos), {self.a, self.b})
        self.assertIs(self.photos[self.a].track, self.photos[self.b].track)
        self.assertAlmostEqual(self.photos[self.a].at, .5, places=4)
        self.assertIsNone(self.photos[self.b].at)
        self.assertEqual(self.photos[self.b].title, "")
        for key in ("duplicates", "videos", "outside_scope", "unmatched"):
            self.assertEqual(self.counts[key], 1, key)
        table = self.root / "Captions.csv"
        table.write_text(table.read_text().replace("copy.png,,", "copy.png,Other caption,"))
        self.scan()
        self.assertNotIn(self.a, self.photos)
        self.assertEqual(self.counts["conflicts"], 1)
        with self.assertRaises(ValueError):
            review.directory(self.root, "../development")
        with self.assertRaises(ValueError):
            review.key("../raw.jpg")

    def test_account_export_association(self):
        image = fixture_png(110, 90, 167)
        archive = self.root / "Exports/dad/strava/account.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("activities.csv", "Filename,Media\nactivities/ride.gpx,media/bay.png\n")
            z.writestr("activities/ride.gpx", gpx("2024-06-02"))
            z.writestr("media/bay.png", image)
        lib.refresh(self.root)
        paths, counts = review.inventory(self.root)
        _, photos, _ = review.scan(self.root, paths, counts)
        photo = photos[review.digest(image)]
        self.assertIn("Imported/dad/strava", photo.track.file)
        self.assertIsNone(photo.at)
        self.assertEqual(photo.title, "")

    def test_offline_upload_and_missing_original(self):
        self.scan()
        with patch.object(prepare_photos, "derivatives",
                          side_effect=lambda photos: ((s, {k: s.encode()+k.encode() for k in review.VARIANTS})
                                                      for s in photos)):
            report = prepare_photos.prepare(self.root, self.album, self.title, self.photos, self.issues, self.counts)
            approved = selection(report, self.a)
            approved["photos"] = approved["photos"][:1]
            approval = self.work / "approval.json"
            approval.write_bytes(review.encode(approved))
            with patch.object(upload, "Amazon") as client, patch.object(sys, "argv", [
                    "upload_photos", str(approval), "--root", str(self.root)]):
                upload.main()
                client.assert_not_called()
                for p in self.photos[self.a].sources:
                    p.unlink()
                with self.assertRaisesRegex(ValueError, "missing"):
                    upload.main()
                client.assert_not_called()

    @unittest.skipUnless(sys.platform == "darwin", "requires macOS ImageIO")
    def test_mac_photo_publication(self):
        self.scan()
        with patch.object(lib, "cached", side_effect=lambda p: {"Test Island / 2024-05-31": self.a}
                          if p.name == "covers.json" else {}):
            report = prepare_photos.prepare(self.root, self.album, self.title, self.photos, self.issues, self.counts)
        self.assertEqual(report["suggested"], self.a)
        approved = selection(report, self.b)
        dest = review.directory(self.root, self.album)
        for row in approved["photos"]:
            for name, sha in row["variants"].items():
                data = (dest / "objects" / (sha + ".jpg")).read_bytes()
                for marker in [b"Exif", b"secret-test", b"private GPS", b"ICC_PROFILE", b"http://ns.adobe"]:
                    self.assertNotIn(marker, data)
                sof = next(k for k in [b"\xff\xc0", b"\xff\xc2"] if k in data)
                h, w = struct.unpack_from(">HH", data, data.index(sof) + 5)
                size = {"thumb":480, "cover":1280, "src":2400}[name]
                self.assertEqual((w, h), (size//2, size) if row["sha"] == self.a else (320, 200))
        for k, v in [("title", "IMG_1001.png"), ("title","file:///private"), ("src","https://example.com"),
                     ("fingerprint", "0"*64)]:
            bad = copy.deepcopy(approved)
            bad["photos"][0][k] = v
            with self.assertRaises(ValueError):
                review.validate(bad, self.photos)
        files = upload.stage(approved, self.photos, self.work)
        self.assertEqual(len(files), 4)  # One small picture can supply all three uses.
        store = Store()
        store.interrupt = True
        receipt = dest / "verified.json"
        with self.assertRaises(InterruptedError):
            upload.transfer(self.root, approved, files, store)
        self.assertFalse(receipt.exists())
        store.interrupt = False
        store.missing = True
        with self.assertRaisesRegex(ValueError, "Missing"):
            upload.transfer(self.root, approved, files, store)
        self.assertFalse(receipt.exists())
        store.missing = False
        upload.transfer(self.root, approved, files, store)
        upload.transfer(self.root, approved, files, store)
        self.assertEqual(store.writes, len(files))
        with patch.object(lib, "HERE", self.work):
            lib.refresh(self.root, prepare_site=True)
            page = self.work / "index.html"
            self.assertNotIn(review.CDN, page.read_text())
            lib.refresh(self.root, prepare_site=True, reviewed_media=True)
            html = page.read_text()
            for private in ["IMG_1001", "IMG_1002", "first.gpx", "secret-test", str(self.root), self.a, self.b]:
                self.assertNotIn(private, html)
            subprocess.run(["node", str(Path(__file__).with_name("test_public.cjs")), str(page)], check=True,
                           stdout=subprocess.PIPE)
            trip, = json.loads(html.split('id="tripFeed" type="application/json">')[1].split("</script>")[0])
            self.assertEqual(len(trip["tracks"]), 1)
            self.assertEqual(len(trip["media"]), 2)
            self.assertEqual([m["routeIndex"] for m in trip["media"]], [0, 0])
            self.assertEqual([m["at"] for m in trip["media"]], [.5, None])
            self.assertEqual(trip["cover"], trip["media"][1]["poster"])
            record = json.loads(receipt.read_bytes())
            record["delivered"].pop()
            receipt.write_bytes(review.encode(record))
            with self.assertRaisesRegex(ValueError, "Invalid verification"):
                lib.refresh(self.root, prepare_site=True, reviewed_media=True)
            self.assertEqual(page.read_text(), html)


class AwsTests(unittest.TestCase):
    def test_access_check_uses_only_the_explicit_profile_and_does_not_upload(self):
        from scripts import index_photos as ix
        with tempfile.TemporaryDirectory() as temp, patch.object(ix,"WORK",Path(temp)), \
                patch.object(upload,"Amazon") as make, patch.object(ix,"measure") as measure, \
                patch.object(sys,"argv",["upload_photos","--index","--check-access",
                             "--profile","family","--account-id","123456789012"]):
            (ix.WORK/"renditions.json").write_text(json.dumps({"variants":{"a":{"src":"b"*64}}}))
            upload.main()
            make.assert_called_once_with("family","123456789012")
            make.return_value.check.assert_called_once_with()
            make.return_value.exists.assert_called_once_with("b"*64)
            make.return_value.put.assert_not_called()
            measure.assert_not_called()

    def test_batched_checks_preserve_key_order_across_page_boundaries(self):
        keys=list(range(215))
        self.assertEqual(upload.batches("Checked",keys,lambda k:k*2),[k*2 for k in keys])


    def test_first_live_write_must_verify_before_bulk_upload_even_on_resume(self):
        with tempfile.TemporaryDirectory() as temp:
            files = {}
            for data in (b"a", b"bb", b"ccc"):
                sha = review.digest(data)
                files[sha] = Path(temp)/sha
                files[sha].write_bytes(data)
            for resume in (False, True):
                store = Store()
                if resume:
                    store.objects[review.digest(b"a")] = b"a"
                initial = set(store.objects)
                def fail_new(sha, size):
                    if sha not in initial:
                        raise ValueError("CloudFront returned the wrong image")
                with patch.object(store, "verify", side_effect=fail_new):
                    with self.assertRaisesRegex(ValueError, "wrong image"):
                        upload.deliver(files, files, store)
                self.assertEqual(store.writes, 1)
                self.assertEqual(set(upload.deliver(files, files, store)), set(files))
                self.assertEqual(store.writes, len(files) - len(initial))
                upload.deliver(files, files, store)
                self.assertEqual(store.writes, len(files) - len(initial))

    def test_access_check_inspects_only_sts_and_s3(self):
        client = upload.Amazon("family", "123456789012")
        with patch.object(client, "aws", side_effect=[
                {"Account":"123456789012"}, {}, None]) as aws:
            client.check()
            self.assertFalse(client.exists("b"*64))
            self.assertEqual([c.args[:2] for c in aws.call_args_list], [
                ("sts", "get-caller-identity"), ("s3api", "head-bucket"), ("s3api", "head-object")])
            self.assertIn("--expected-bucket-owner",aws.call_args.args)
        head=dict(ChecksumSHA256=upload.checksum("b"*64), ContentLength=123,
                  ContentType=upload.MIME, CacheControl=upload.CACHE)
        with patch.object(client, "aws", return_value=head):
            self.assertTrue(client.exists("b"*64))
            self.assertTrue(client.exists("b"*64,123))
            with self.assertRaisesRegex(ValueError, "conflicts"):
                client.exists("b"*64,124)

    def test_denied_first_put_stops_before_other_objects(self):
        with tempfile.TemporaryDirectory() as temp:
            files={}
            for data in (b"one", b"two"):
                sha=review.digest(data)
                files[sha]=Path(temp)/sha
                files[sha].write_bytes(data)
            client=Mock()
            client.exists.return_value=False
            client.put.side_effect=ValueError("S3 denied PutObject")
            with self.assertRaisesRegex(ValueError, "PutObject"):
                upload.deliver(files, files, client)
            client.put.assert_called_once()
            client.verify.assert_not_called()

    def test_explicit_profile_and_conditional_put(self):
        for profile in ("default", "DEFAULT", None, ""):
            with self.assertRaises(ValueError):
                upload.Amazon(profile, "123456789012")
        client = upload.Amazon("family", "123456789012")
        result = Mock(returncode=0, stdout=b'{"Account":"111111111111"}')
        with patch.dict(os.environ, AWS_ACCESS_KEY_ID="test", AWS_PROFILE="default"), \
                patch.object(subprocess, "run", return_value=result) as run:
            with self.assertRaisesRegex(ValueError, "Wrong AWS"):
                client.check()
            self.assertEqual(run.call_count, 1)
            client.put("a"*64, Path("/tmp/fake"))
            cmd = run.call_args.args[0]
            self.assertEqual(cmd[cmd.index("--profile")+1], "family")
            self.assertNotIn("AWS_ACCESS_KEY_ID", run.call_args.kwargs["env"])
            self.assertNotIn("AWS_PROFILE", run.call_args.kwargs["env"])
            self.assertIn("--expected-bucket-owner", cmd)
            self.assertIn("--checksum-sha256", cmd)
            self.assertEqual(cmd[cmd.index("--if-none-match")+1], "*")
            self.assertNotIn("--acl", cmd)
            self.assertIn(upload.CACHE, cmd)
            self.assertIn("image/jpeg", cmd)
            result.returncode, result.stderr = 1, b"AccessDenied (403)"
            with self.assertRaisesRegex(ValueError, "head-object"):
                client.exists("a"*64, 10)
            with self.assertRaisesRegex(ValueError, "S3 denied PutObject"):
                client.put("a"*64,Path("/tmp/fake"))
            result.stderr = b"missing (404)"
            self.assertFalse(client.exists("a"*64, 10))
            result.returncode, result.stdout = 0, b"{}"
            with self.assertRaisesRegex(ValueError, "conflicts"):
                client.exists("a"*64, 10)

    def test_cloudfront_compares_the_returned_bytes(self):
        client = upload.Amazon("family", "123456789012")
        with patch.object(upload.urllib.request, "build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            sha = review.digest(b"abc")
            response.status = 200
            response.headers.get_content_type.return_value = "image/jpeg"
            response.geturl.return_value = review.CDN + "/" + review.key(sha)
            response.read.return_value = b"bad"
            with self.assertRaisesRegex(ValueError, "unexpected"):
                client.verify(sha, 3)
            response.read.return_value = b"abc"
            client.verify(sha, 3)
