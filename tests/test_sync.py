"""Offline checks. No credentials, launchctl changes, network calls, or real account data."""
import datetime as dt
import json
from pathlib import Path
import plistlib
import tempfile
import time
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import strava_sync as s

PIC = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+pnncAAAAASUVORK5CYII="
TRACK = [[42, 8.6, 30, 1704067200000], [42.01, 8.6, 37, 1704067800000]]
ALBUM = {"title": "A <trip>", "id": "local-42", "date": "2024-01-01", "kind": "Biking", "tracks": [TRACK],
         "media": [{"title": "Bridge", "src": PIC, "at": 0.5}]}


class FakeAPI:
    cfg = dict(athlete_id=77, scope="activity:read")
    calls = 0

    def get(self, endpoint, **params):
        self.calls += 1
        if endpoint == "/athlete/activities":
            a = dict(id=1, name="Road </script><script>bad()</script>", sport_type="Ride",
                     start_date="2024-01-01T00:00:00Z", total_photo_count=2)
            return [a, a, dict(a, id=2, name="Climb", total_photo_count=1),
                    dict(a, id=3, private=True), dict(a, id=4, athlete={"id": 88}),
                    dict(a, id=5, manual=True, name="Manual", total_photo_count=0)]
        if endpoint.endswith("/streams"):
            return dict(latlng={"data": [[42, 8.6], [42.01, 8.6]]}, altitude={"data": [30, 37]}, time={"data": [0, 600]})
        if endpoint.endswith("/1/photos"):
            return [{"urls": {"1600": "https://x.cloudfront.net/a.jpg"}, "location": [8.6, 42.005]},
                    {"urls": {"600": "https://x.cloudfront.net/b.jpg"}, "created_at": "2024-01-01T00:04:00Z"}]
        if endpoint.endswith("/2/photos"):
            return None
        if endpoint == "/activities/2":
            return {"photos": {"primary": {"urls": {"600": "https://cdn.strava.com/p.jpg"}}}}
        raise AssertionError(endpoint)

    optional = get


def fake_snapshot():
    with patch.object(s, "request", return_value=PIC) as load:
        snap = s.fetch(FakeAPI(), 1, 2, title="Coast")
        for call in load.call_args_list:
            assert call.kwargs == {"image": True}
        return snap


class Checks(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        for key in ("ROOT", "CACHE", "ACCOUNT", "STAMP", "AGENT", "SNAP"):
            change = patch.object(s, key, self.base / key)
            change.start()
            self.addCleanup(change.stop)

    def test_state_scope_and_code(self):
        path = "/callback?scope=read,activity:read&code=TEST&state=key"
        self.assertIsNone(s.validate_callback(path, "different", "activity:read"))
        self.assertEqual(s.validate_callback(path, "key", "activity:read"), "TEST")
        with self.assertRaises(s.Problem):
            s.validate_callback(path, "key", "activity:read_all")

    def test_401_rotation(self):
        original = dict(client_id="1", client_secret="secret", access_token="test", refresh_token="old", expires_at=time.time()+900)
        s.write(s.ACCOUNT, s.encode(original))
        results = [s.Status(401), dict(access_token="renewed", refresh_token="new", expires_at=time.time()+3600), []]
        with patch.object(s, "request", side_effect=results) as mocked:
            api = s.APIClient()
            self.assertEqual(api.get("/athlete/activities"), [])
        self.assertEqual(mocked.call_args_list[-1].kwargs["auth"], "Bearer renewed")
        self.assertEqual(s.credentials()["refresh_token"], "new")
        self.assertEqual(s.ACCOUNT.stat().st_mode & 0o777, 0o600)

    def test_revocation(self):
        s.write(s.ACCOUNT, s.encode(dict(client_id="1",client_secret="x",refresh_token="old")))
        s.write(s.SNAP, b"private")
        with patch.object(s, "request") as post:
            s.disconnect(False)
            self.assertEqual(post.call_args.kwargs["form"]["token"], "old")
        self.assertFalse(s.ACCOUNT.exists() or s.SNAP.exists())

    def test_limits_and_api_errors(self):
        s.write(s.ACCOUNT, s.encode(dict(access_token="x", expires_at=time.time()+700)))
        with patch.object(s, "request", side_effect=s.Status(429)), self.assertRaisesRegex(s.Problem, "rate limit"):
            s.APIClient().get("/athlete/activities")
        with patch.object(s, "request", side_effect=s.Status(404)):
            self.assertIsNone(s.APIClient().optional("/activities/1/photos"))

    def test_media_and_routes(self):
        data = fake_snapshot()
        self.assertEqual(len(data["entries"]), 3)
        self.assertEqual(len(data["trips"]), 1)
        trip = data["trips"][0]
        self.assertEqual(trip["tracks"], [TRACK, TRACK])
        self.assertEqual(len(trip["media"]), 3)
        self.assertEqual(trip["media"][0]["lat"], 42.005)
        self.assertEqual(trip["media"][1]["time"], 1704067440000)
        self.assertNotIn("at", trip["media"][2])
        self.assertFalse(s.trusted_image("https://attacker.com/strava.com"))
        self.assertFalse(s.trusted_image("https://cdn.strava.com@localhost/"))
        self.assertFalse(s.trusted_image("http://cdn.strava.com/img"))

    def test_fallback(self):
        poly = "_p~iF~ps|U_ulLnnqC_mqNvxq" + chr(96) + "@"
        self.assertEqual([p[:2] for p in s.line_points(poly)], [[38.5, -120.2], [40.7,-120.95], [43.252,-126.453]])
        self.assertEqual(s.line_points(poly[:-1]), [])

    def test_reader(self):
        body = s.private_page(fake_snapshot()).decode()
        self.assertNotIn("<script>bad()", body)
        self.assertIn("View on Strava", body)
        self.assertIn('id="routeFile" hidden', body)
        self.assertIn('id="logbook"', body)
        self.assertNotIn("access_token", body)
        self.assertIn("No activities", s.private_page(dict(at=time.time(), trips=[], entries=[])).decode())

    def test_journal_profile_names(self):
        snapshot = fake_snapshot()
        for profile, name in (("mom", "Susan"), ("dad", "John")):
            page = s.private_page(dict(snapshot, profile=profile)).decode()
            self.assertIn(name + " · Private activity journal", page)

    def test_weekly(self):
        now = dt.datetime(2026,12,30,10)
        self.assertEqual(s.last_sunday(now), dt.datetime(2026,12,27,9))
        self.assertEqual(s.last_sunday(dt.datetime(2026,12,27,8)), dt.datetime(2026,12,20,9))
        job = plistlib.loads(s.schedule_plist("/usr/bin/python3", "file.py"))
        self.assertEqual(job["StartCalendarInterval"], {"Weekday":0,"Hour":9,"Minute":0})
        s.AGENT.touch()
        s.ACCOUNT.touch()
        s.write(s.SNAP,s.gzip.compress(s.encode(dict(at=time.time()-s.TTL-1))))
        self.assertIsNone(s.read_cache())
        self.assertFalse(s.SNAP.exists())
        with patch.object(s, "pull") as pull:
            s.tick(None)
            pull.assert_called_once()
            s.write(s.STAMP, str(int(time.time())).encode())
            s.tick(None)
            pull.assert_called_once()

    def test_new_photo_and_removal(self):
        s.AGENT.touch()
        s.write(s.ACCOUNT, s.encode(dict(days=21,scope="activity:read")))
        args = SimpleNamespace(command="sync")
        one = fake_snapshot()
        two = dict(at=time.time(), entries=[], trips=[], capped=False)
        with patch.object(s, "fetch", side_effect=[one, two]) as upstream:
            s.pull(args)
            self.assertEqual(s.pull(args,reuse=True)["trips"][0]["media"][0]["activity"], "1")
            self.assertEqual(upstream.call_count, 1)
            s.pull(args)
            self.assertEqual(s.read_cache()["trips"], [])
            self.assertEqual(upstream.call_count, 2)

    def test_date_selection(self):
        args=SimpleNamespace(since=dt.date(2024,1,1), until=dt.date(2024,1,7))
        start, end=s.get_range(args,21)
        self.assertEqual(start, 1704067200)
        self.assertEqual(end-start, 7*86400)
        args.until=dt.date(2024,6,1)
        with self.assertRaises(s.Problem):
            s.get_range(args,21)

    def test_multiple_pages(self):
        api=FakeAPI()
        def pages(endpoint, **params):
            self.assertEqual(endpoint, "/athlete/activities")
            start=(params["page"]-1)*100
            return [dict(id=i,start_date="2024-01-01T01:00:00Z",manual=True,total_photo_count=0)
                    for i in range(start,min(102,start+100))]
        api.get=pages
        result=s.fetch(api,1,2)
        self.assertEqual(len(result["entries"]),102)
        self.assertFalse(result["trips"])

    def test_build(self):
        folder = self.base/"Trips"
        folder.mkdir()
        out = self.base/"Journal.html"
        for n in [1,2]:
            trip = dict(ALBUM, id=f"local-{n}")
            (folder/f"{n}.html").write_text('<script id="tripFeed" type="application/json">'+json.dumps([trip])+'</script>')
        s.combine(folder, out)
        data = out.read_text().split('type="application/json">')[1].split("</script>")[0]
        self.assertEqual(len(json.loads(data)), 2)
        self.assertNotIn("1704067200000", data)
        self.assertNotIn("logbook", out.read_text())
        (folder/"unsafe.html").write_text(s.private_page(fake_snapshot()).decode())
        with self.assertRaises(s.Problem):
            s.combine(folder,out)


if __name__ == "__main__":
    unittest.main()
