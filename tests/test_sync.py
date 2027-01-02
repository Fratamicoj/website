"""Offline checks. No credentials, launchctl changes, network calls, or real account data."""
import datetime as dt
import contextlib
import io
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
LINE = "_cj_G_uns@o}@?"
GEOMETRY = [[42, 8.6, None, None], [42.01, 8.6, None, None]]
VIDEO = {"activity_id":1, "unique_id":"clip-one", "media_type":"video",
         "video_url":"https://cdn.strava.com/clip.mp4?signature=private",
         "urls":{"1600":"https://cdn.strava.com/still.jpg"}, "caption":"The descent",
         "location":[42.005,8.6], "created_at":"2024-01-01T00:04:00Z"}
CLIP = "data:video/mp4;base64,dGVzdA=="
ALBUM = {"title": "A <trip>", "id": "local-42", "date": "2024-01-01", "kind": "Biking", "tracks": [TRACK],
         "media": [{"title": "Bridge", "src": PIC, "at": 0.5}]}


class FakeAPI:
    cfg = dict(athlete_id=77, scope="activity:read")
    calls = 0

    def get(self, endpoint, **params):
        self.calls += 1
        if endpoint == "/athlete/activities":
            if params["page"] > 1:
                return []
            a = dict(id=1, name="Road </script><script>bad()</script>", sport_type="Ride",
                     start_date="2024-01-01T00:00:00Z", total_photo_count=2, start_latlng=[42,8.6])
            return [a, a, dict(a, id=2, name="Climb", total_photo_count=1),
                    dict(a, id=3, private=True), dict(a, id=4, athlete={"id": 88}),
                    dict(a, id=5, manual=True, name="Manual", total_photo_count=0, start_latlng=[]),
                    dict(a, id=6, sport_type="Elliptical", start_latlng=None, end_latlng=[],
                         map={"summary_polyline":""}, total_photo_count=4)]
        if endpoint.endswith("/streams"):
            return dict(latlng={"data": [[42, 8.6], [42.01, 8.6]]}, altitude={"data": [30, 37]}, time={"data": [0, 600]})
        if endpoint.endswith("/1/photos"):
            return [{"urls": {"1600": "https://x.cloudfront.net/a.jpg"}, "location": [8.6, 42.005],
                     "caption": "Sunrise & snow"},
                    {"urls": {"600": "https://x.cloudfront.net/b.jpg"}, "created_at": "2024-01-01T00:04:00Z"}]
        if endpoint.endswith("/2/photos"):
            return None
        if endpoint == "/activities/1":
            return {"map":{"polyline":LINE}, "description": "Day one\nWind & rain <script>bad()</script>"}
        if endpoint == "/activities/2":
            return {"map":{"polyline":LINE}, "description": "Long climb", "photos": {"primary": {"urls": {"600": "https://cdn.strava.com/p.jpg"}}}}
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

    def test_auto_approval_only_for_returning_grant(self):
        for reuse,prompt in ((True,"auto"),(False,"force")):
            with patch.object(s,"LocalServer") as server, contextlib.redirect_stdout(io.StringIO()) as printed:
                local = server.return_value.__enter__.return_value
                local.server_port = 34567
                local.handle_request.side_effect = KeyboardInterrupt
                with self.assertRaises(KeyboardInterrupt):
                    s.authorize("7","activity:read",private_window=True,reuse_grant=reuse)
            query = s.url.parse_qs(s.url.urlsplit(printed.getvalue().strip().splitlines()[-1]).query)
            self.assertEqual(query["approval_prompt"],[prompt])
            self.assertEqual(query["scope"],["activity:read"])
            self.assertNotIn("client_secret",query)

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

    def test_history_404_diagnostics_only_report_fixed_category(self):
        for body,flag in [(b"not json",False),(b'{"errors":null}',False),
                          (b'{"message":"private","errors":[{"resource":"Upload","field":"id","code":"invalid"}]}',True)]:
            target = s.API + "/athlete/activities?before=100"
            error = s.urllib.error.HTTPError(target,404,"private",{},io.BytesIO(body))
            meter = s.ReadMeter()
            with patch.object(s.client_http,"build_opener") as opener, self.assertRaises(s.Status) as caught:
                opener.return_value.open.side_effect = error
                s.request(target,meter=meter)
            self.assertEqual(meter.calls,1)
            self.assertEqual(caught.exception.invalid_upload,flag)
            self.assertNotIn("private",str(caught.exception))
            self.assertNotIn(target,str(caught.exception))

    def test_history_split_preserves_all_other_positions(self):
        for bad in [{position} for position in range(1,201)] + [{2,199},{4,5}]:
            calls = []
            def get(path, *, before, page, per_page):
                self.assertEqual((path,before),("/athlete/activities",12345))
                calls.append((page,per_page))
                slots=range((page-1)*per_page+1,page*per_page+1)
                if bad.intersection(slots):
                    raise s.Status(404)
                return [dict(id=i) for i in slots]
            rows, missing = s.split_history_page(SimpleNamespace(get=get),12345,1,time.time()+300)
            self.assertEqual(missing,sorted(bad))
            self.assertEqual([r["id"] for r in rows],[i for i in range(1,201) if i not in bad])
            self.assertLessEqual(len(calls),16*len(bad))

    def test_history_split_honors_quota_and_rejects_false_results(self):
        api=FakeAPI()
        for error in (s.ReadLimit("quota"),s.Status(403),s.Status(503)):
            with patch.object(api,"get",side_effect=error) as get:
                with self.assertRaises(s.ReadLimit if isinstance(error,s.ReadLimit) else s.ProfileError):
                    s.split_history_page(api,100,1,time.time()+300)
                get.assert_called_once()
        for bad in ([],[dict(id=1)]):
            with patch.object(api,"get",return_value=bad),self.assertRaises(s.ProfileError):
                s.split_history_page(api,100,1,time.time()+300)
        with patch.object(api,"get") as get, self.assertRaises(s.ProfileError):
            s.split_history_page(api,100,1,time.time()-1)
        get.assert_not_called()

    def test_actual_attempts_and_shared_app_limits(self):
        meter = s.ReadMeter()
        headers = {"X-RateLimit-Limit":"400,4000", "X-RateLimit-Usage":"73,3890",
                   "X-ReadRateLimit-Limit":"200,2000", "X-ReadRateLimit-Usage":"66,1998"}
        meter.observe(headers)
        self.assertEqual(meter.remaining, 2)
        with patch.object(s.client_http, "build_opener") as build, patch.object(s.time, "sleep"):
            build.return_value.open.side_effect = OSError("timeout")
            with self.assertRaises(s.ReadLimit):
                s.request(s.API + "/athlete/activities", meter=meter)
            self.assertEqual(build.return_value.open.call_count, 2)
            self.assertEqual(meter.calls, 2)
        meter.observe({**headers, "X-ReadRateLimit-Usage":"1,10"})
        self.assertEqual(meter.remaining, 110)  # overall daily remaining
        meter.observe({**headers, "X-ReadRateLimit-Usage":"200,320"})
        self.assertEqual(meter.remaining, 0)
        meter.observe({"X-RateLimit-Usage":"unavailable"})
        self.assertEqual(meter.remaining, 0)

    def test_request_cost_mixed_history(self):
        # Exercise the real request/meter path against a local simulated transport.
        s.write(s.ACCOUNT, s.encode(dict(access_token="test", expires_at=time.time()+700, scope="activity:read")))
        activities = [dict(id=i, sport_type="Elliptical", start_latlng=[], end_latlng=[0,0],
                           map={"summary_polyline":None}, total_photo_count=5) for i in range(100)]
        activities += [dict(id=i, start_date="2024-01-01T00:00:00Z", sport_type="Kayaking",
                            map={"summary_polyline":LINE}, total_photo_count=5 if i<102 else 0)
                       for i in range(100,110)]
        paths, downloads = [], []
        def respond(req, **kwargs):
            url = s.url.urlsplit(req.full_url)
            if url.hostname == "cdn.strava.com":
                self.assertFalse(req.has_header("Authorization"))
                downloads.append(url.path)
                reply = io.BytesIO(b"test jpeg")
                reply.headers = SimpleNamespace(get_content_type=lambda:"image/jpeg")
                return reply
            self.assertEqual(url.hostname, "www.strava.com")
            paths.append(url.path)
            if url.path.endswith("/athlete/activities"):
                page = s.url.parse_qs(url.query)["page"][0]
                result = activities if page=="1" else []
            elif url.path.endswith("/photos"):
                result = [dict(caption=f"Caption {i}", location=[42.003,8.6],
                               urls={"1600":f"https://cdn.strava.com/{url.path.split('/')[-2]}-{i}.jpg"})
                          for i in range(5)]
            else:
                self.assertIn(int(url.path.split("/")[-1]),range(100,110))
                result = {"description":"Ridge", "map":{"polyline":LINE}}
            reply = io.BytesIO(s.encode(result))
            reply.headers = {}
            return reply
        with patch.object(s.client_http,"build_opener") as build:
            build.return_value.open.side_effect = respond
            result = s.fetch(s.APIClient(),1,2)
        self.assertEqual(result["skipped"],100)
        self.assertEqual(result["reads"],14)  # two list pages + ten details + two photo lists
        self.assertEqual(len(paths),14)
        self.assertEqual(len(downloads),10)
        self.assertEqual(len(result["trips"]),10)
        self.assertIn("10 photos loaded of 10 listed",s.coverage(result))
        self.assertEqual(result["trips"][0]["media"][4]["title"],"Caption 4")

    def test_route_sources_without_sport_filter(self):
        api = FakeAPI()
        row = dict(id=1, start_date="2024-01-01T00:00:00Z", sport_type="Elliptical",
                   trainer=True, total_photo_count=0, end_latlng=[42,8.6])
        api.get = lambda path, **kw: [row] if kw["page"]==1 else []
        with patch.object(api, "optional", wraps=api.optional) as reads:
            detailed = s.fetch(api,1,2,streams=True)
        self.assertEqual(detailed["trips"][0]["tracks"], [TRACK])
        self.assertEqual([c.args[0] for c in reads.call_args_list], ["/activities/1","/activities/1/streams"])
        row.update(map={"summary_polyline":LINE})
        def unavailable(path, **kw):
            if path == "/activities/1":
                return None
            self.fail(path)
        api.optional = unavailable
        result = s.fetch(api,1,2)
        self.assertEqual(result["entries"][0]["route_source"], "summary map")
        self.assertEqual(result["trips"][0]["tracks"], [GEOMETRY])

    def test_unknown_photo_count_and_stream_recovery(self):
        api = FakeAPI()
        row = dict(id=1, start_date="2024-01-01T00:00:00Z", start_latlng=[42,8.6])
        api.get = lambda path, **kw: [row] if kw["page"]==1 else []
        paths = []
        def read(path, **kw):
            paths.append(path)
            if path == "/activities/1":
                return {"photos":{"count":0}}
            if path.endswith("/streams"):
                return {"latlng":{"data":[[42,8.6],[42.01,8.6]]}}
            self.fail(path)
        api.optional = read
        result = s.fetch(api,1,2)
        self.assertEqual(result["entries"][0]["route_source"], "GPS stream")
        self.assertEqual(paths, ["/activities/1","/activities/1/streams"])
        paths.clear()
        self.assertFalse(s.fetch(api,1,2,photos_only=True)["entries"])
        self.assertEqual(paths, ["/activities/1"])

    def test_media_and_routes(self):
        data = fake_snapshot()
        self.assertEqual(len(data["entries"]), 2)
        self.assertEqual(data["skipped"], 2)
        self.assertEqual(len(data["trips"]), 1)
        trip = data["trips"][0]
        self.assertEqual(trip["tracks"], [GEOMETRY, GEOMETRY])
        self.assertEqual(len(trip["media"]), 3)
        self.assertEqual(trip["media"][0]["lat"], 42.005)
        self.assertEqual(trip["media"][1]["time"], 1704067440000)
        self.assertNotIn("at", trip["media"][2])
        self.assertFalse(s.trusted_image("https://attacker.com/strava.com"))
        self.assertFalse(s.trusted_image("https://cdn.strava.com@localhost/"))
        self.assertFalse(s.trusted_image("http://cdn.strava.com/img"))

    def test_photo_list_unavailable_or_incomplete(self):
        api = FakeAPI()
        def respond(endpoint, **kw):
            if endpoint.endswith("/1/photos"):
                return [None, {"urls": {"1600": "https://cdn.strava.com/placeholder.jpg"}},
                        {"activity_id": 99, "urls": {"600": "https://cdn.strava.com/wrong.jpg"}},
                        {"urls": {"600": "https://cdn.strava.com/expired.jpg"}}]
            if endpoint == "/activities/1":
                return {"photos":{"primary":{"urls":{"600":"https://cdn.strava.com/cover.jpg"}}}}
            return api.get(endpoint, **kw)
        api.optional = respond
        with patch.object(s, "request", side_effect=[s.Status(403),PIC,PIC]) as load:
            result = s.fetch(api, 1, 2, photos_only=True)
        self.assertEqual([row["id"] for row in result["entries"]], ["1","2"])
        self.assertEqual([item.args[0].split("/")[-1] for item in load.call_args_list],
                         ["expired.jpg","cover.jpg","p.jpg"])
        self.assertIn("2 photos loaded of 3 listed", s.coverage(result))
        self.assertIn("1 of 2 photos · primary only", s.private_page(result).decode())

    def test_mixed_video_and_photo_preserve_metadata_and_budget(self):
        api = FakeAPI()
        row = api.get("/athlete/activities",page=1)[0]
        def respond(path, **kw):
            if path.endswith("/photos"):
                return [VIDEO, VIDEO, {"urls":{"600":"https://cdn.strava.com/one.jpg"}}]
            return api.get(path, **kw)
        api.optional = respond
        with patch.object(s,"request",side_effect=[CLIP,PIC]) as requests:
            result = s.fetch_rows(api,[row])
        self.assertEqual([c.kwargs for c in requests.call_args_list],[{"video":True},{"image":True}])
        video, photo = result["trips"][0]["media"]
        self.assertTrue(video["video"])
        self.assertEqual(video["caption"],"The descent")
        self.assertEqual(video["activity"],"1")
        self.assertEqual(video["lat"],42.005)
        self.assertEqual(video["time"],1704067440000)
        self.assertEqual(photo["src"],PIC)
        self.assertEqual(s.media_totals(result["entries"][0]),dict(photos=1,videos=1,video_records=1,gaps=0))
        page=s.private_page(result).decode()
        self.assertIn(CLIP,page)
        self.assertNotIn("signature=private",page)
        self.assertIn("1 of 1 videos",page)
        budget=s.PhotoBudget(video_remaining=1)
        with patch.object(s,"request",side_effect=[CLIP,PIC]):
            media, _, _ = s.images(api,row,TRACK,budget,{})
        self.assertEqual([m["src"] for m in media],[PIC])
        self.assertTrue(budget.video_capped)
        self.assertFalse(budget.capped)

    def test_video_rejects_posters_dash_wrong_owner_and_untrusted_links(self):
        poster=VIDEO["urls"]
        records=[dict(VIDEO,video_url=None),dict(VIDEO,video_url="https://cdn.strava.com/x.mpd"),
                 dict(VIDEO,video_url="https://cdn.strava.com.example.org/clip.mp4"),
                 dict(VIDEO,activity_id=99),dict(VIDEO,source=2)]
        api=FakeAPI()
        api.optional=lambda *a,**kw:records
        with patch.object(s,"request",side_effect=AssertionError("Unexpected download")):
            media,_,_=s.images(api,{"id":1},TRACK,s.PhotoBudget(),{"photos":{"primary":{"urls":poster}}})
        self.assertFalse(media)
        with patch.object(s.client_http,"build_opener") as opener:
            for mime, body in [("image/jpeg",b"jpeg"),("video/mp4",b"<html>error</html>"),
                               ("application/octet-stream",b"#EXTM3U")]:
                response=io.BytesIO(body)
                response.headers=SimpleNamespace(get_content_type=lambda:mime)
                opener.return_value.open.return_value=response
                with self.assertRaises(s.Problem):
                    s.request(VIDEO["video_url"], video=True)
                self.assertIsNone(opener.return_value.open.call_args.args[0].get_header("Authorization"))
            with self.assertRaises(s.Problem):
                s.request(VIDEO["video_url"], video=True, auth="Bearer never-forward")

    def test_video_recovery_preserves_old_content_and_is_repeatable(self):
        api=FakeAPI()
        api.meter=s.ReadMeter()
        job=s.JournalDownload(api)
        with patch.object(s,"request",return_value=PIC):
            rows=s.fetch_rows(api,api.get("/athlete/activities",page=1)[:1])
        entry=rows["entries"][0]
        entry.pop("videos")
        entry.pop("video_records")
        entry.pop("video_diagnostics")
        entry.pop("video_reader")
        entry["count"]=3
        job.state.update(count=1,photos=2,gaps=1,done=True)
        job.state.pop("video_checked",None)
        job.save()
        path=job.folder/"1.route"
        s.write(path,s.gzip.compress(s.encode(rows)))
        modified=path.stat().st_mtime_ns
        with contextlib.redirect_stdout(io.StringIO()), patch.object(api,"optional",side_effect=[
                s.ReadLimit("wait"),[VIDEO,{"urls":{"600":"https://cdn.strava.com/already.jpg"}}]]) as reads:
            first=s.JournalDownload(api)
            with self.assertRaises(s.ReadLimit):
                first.step()
            self.assertEqual(s.saved_entry(path),entry)
            job=s.JournalDownload(api)
            self.assertTrue(job.has_work())
            with patch.object(s,"request",return_value=CLIP) as download:
                job.step()
            download.assert_called_once_with(VIDEO["video_url"],video=True)
            self.assertEqual([call.args[0] for call in reads.call_args_list],["/activities/1/photos"]*2)
            self.assertFalse(s.JournalDownload(api).has_work())
        s.write(s.ACCOUNT,s.encode({"athlete_id":api.cfg["athlete_id"]}))
        current=s.offline_entry(1)
        self.assertEqual(current["trips"][0]["media"][:2],rows["trips"][0]["media"])
        self.assertEqual(current["trips"][0]["tracks"],rows["trips"][0]["tracks"])
        self.assertTrue(current["trips"][0]["media"][2]["video"])
        self.assertEqual(path.stat().st_mtime_ns,modified)
        self.assertEqual((job.state["photos"],job.state["videos"],job.state["gaps"]),(2,1,0))

    def test_recheck_previously_identified_clips_just_once(self):
        api = FakeAPI()
        api.meter = s.ReadMeter()
        job = s.JournalDownload(api)
        with patch.object(s,"request",return_value=PIC):
            snap = s.fetch_rows(api,api.get("/athlete/activities",page=1)[:1])
        entry = snap["entries"][0]
        entry.pop("video_diagnostics")
        entry.pop("video_reader")
        entry["count"] = 3
        for uid in ("1","2"):
            entry["id"] = uid
            snap["trips"][0]["links"] = [uid]
            if uid == "1":
                entry["video_records"] = 1
            else:
                entry.pop("video_records")
                entry.pop("videos")
            s.write(job.folder / (uid+".route"),s.gzip.compress(s.encode(snap)))
        job.state.update(done=True,video_checked={"2":1})
        job.save()
        def old_media(path,**kw):
            return [dict(VIDEO,activity_id=path.split("/")[2])]
        output = io.StringIO()
        with contextlib.redirect_stdout(output), patch.object(api,"optional",side_effect=old_media) as reads:
            job = s.JournalDownload(api)
            self.assertEqual(len(job.repairs),2)
            self.assertEqual(job.state["video_records"],2)
            with patch.object(s,"request",side_effect=[CLIP,s.Status(403)]):
                job.step()
                job.step()
            self.assertEqual(reads.call_count,2)
            self.assertFalse(job.has_work())
            resumed = s.JournalDownload(api)
            self.assertFalse(resumed.has_work())
            for current in (job,resumed):
                self.assertEqual(current.state["video_records"],2)
                self.assertEqual(current.state["videos"],1)
                self.assertEqual(current.state["gaps"],1)
                self.assertEqual(current.state["photos"],4)
                self.assertEqual(current.state["video_diagnostics"],{"file saved":1,"file HTTP 403":1})
        self.assertNotIn("signature",output.getvalue()+job.session.read_text())

    def test_upgrade_partial_clip_and_preserve_prior_media(self):
        api = FakeAPI()
        api.meter = s.ReadMeter()
        job = s.JournalDownload(api)
        with patch.object(s,"request",return_value=PIC):
            snap = s.fetch_rows(api,api.get("/athlete/activities",page=1)[:1])
        entry = snap["entries"][0]
        entry.pop("video_reader")
        entry.update(loaded=3,count=4,videos=1,video_records=2,
                     video_diagnostics={"HLS saved":1,"HLS unfinished or live stream":1})
        trip = snap["trips"][0]
        trip["media"].append(dict(src=CLIP,video=True,time=s.timestamp(VIDEO["created_at"])))
        path = job.folder/"1.route"
        s.write(path,s.gzip.compress(s.encode(snap)))
        job.state.update(done=True)
        job.save()
        other = dict(VIDEO,unique_id="new",created_at="2024-01-01T00:12:00Z",video_url="https://cdn.strava.com/new.m3u8")
        with contextlib.redirect_stdout(io.StringIO()), patch.object(api,"optional",side_effect=[
                s.ReadLimit("wait"),[VIDEO,other]]) as reads:
            job = s.JournalDownload(api)
            self.assertEqual(job.oldest,"2024-01-01")
            self.assertEqual(job.years,{"2024":1})
            with self.assertRaises(s.ReadLimit):
                job.step()
            self.assertEqual(s.saved_entry(path),entry)
            job = s.JournalDownload(api)
            with patch.object(s,"request",return_value=CLIP+"new") as fetch:
                job.step()
            fetch.assert_called_once_with(other["video_url"],video=True)
            self.assertEqual([c.args[0] for c in reads.call_args_list],["/activities/1/photos"]*2)
            for current in (job,s.JournalDownload(api)):
                self.assertFalse(current.has_work())
                self.assertEqual(current.state["video_diagnostics"],{"HLS saved":2})
                self.assertEqual((current.state["videos"],current.state["video_records"],current.state["gaps"]),(2,2,0))
            saved = json.loads(s.gzip.decompress(path.read_bytes()))["trips"][0]
            self.assertEqual(saved["media"][:3],trip["media"])
            self.assertEqual(saved["tracks"],trip["tracks"])

    def test_ambiguous_existing_clip_does_not_fill_a_gap(self):
        budget = s.PhotoBudget()
        with patch.object(s,"request",return_value=CLIP+"different"):
            clips = s.download_photos([VIDEO],{"id":1},[],budget,set(),videos_only=True,saved_clips=[dict(src=CLIP)])
        self.assertFalse(clips)
        self.assertFalse(budget.video_diagnostics.get("file saved"))

    def test_size_repair_preserves_existing_clips_and_retries_only_missing_ones(self):
        api = FakeAPI()
        api.meter = s.ReadMeter()
        job = s.JournalDownload(api)
        with patch.object(s,"request",return_value=PIC):
            snap = s.fetch_rows(api,api.get("/athlete/activities",page=1)[:1])
        entry,trip = snap["entries"][0],snap["trips"][0]
        entry.update(loaded=3,count=8,videos=1,video_records=6,video_reader=2,
                     video_diagnostics={"file saved":1,"activity size limit":5})
        snap["capped"] = True
        trip["media"].append(dict(src=CLIP,video=True,time=s.timestamp(VIDEO["created_at"])))
        path = job.folder/"1.route"
        s.write(path,s.gzip.compress(s.encode(snap)))
        original = path.read_bytes()
        job.state.update(done=True)
        job.save()
        records = [VIDEO]+[dict(VIDEO,unique_id=str(i),video_url=f"https://cdn.strava.com/v{i}.mp4",
                                created_at=f"2024-01-01T00:{i:02}:00Z") for i in range(5,10)]
        payloads = [bytes([i])*20 for i in range(5)]
        data = ["data:video/mp4;base64,"+s.base64.b64encode(b).decode() for b in payloads]
        with contextlib.redirect_stdout(io.StringIO()), patch.object(s,"EMBED_VIDEO_LIMIT",len(CLIP)), \
                patch.object(api,"optional",side_effect=[s.ReadLimit("pause"),records]) as reads, \
                patch.object(s,"request",side_effect=data) as fetch:
            job = s.JournalDownload(api)
            self.assertEqual(len(job.repairs),1)
            with self.assertRaises(s.ReadLimit):
                job.step()
            self.assertEqual(path.read_bytes(),original)
            job = s.JournalDownload(api)
            job.step()
            self.assertEqual([c.args[0] for c in reads.call_args_list],["/activities/1/photos"]*2)
            self.assertEqual([c.args[0] for c in fetch.call_args_list],[r["video_url"] for r in records[1:]])
            for current in (job,s.JournalDownload(api)):
                self.assertFalse(current.has_work())
                self.assertEqual(current.state["video_diagnostics"],{"file saved":6})
                self.assertEqual((current.state["videos"],current.state["video_records"],current.state["gaps"]),(6,6,0))
                self.assertEqual(current.state["photos"],2)
        updated = json.loads(s.gzip.decompress(path.read_bytes()))
        self.assertFalse(updated["capped"])
        self.assertEqual(updated["trips"][0]["tracks"],trip["tracks"])
        media = updated["trips"][0]["media"]
        self.assertEqual(media[:3],trip["media"])
        for clip, expected in zip(media[3:],payloads):
            self.assertRegex(clip["src"],s.CLIP_PATH)
            self.assertEqual(clip["caption"],VIDEO["caption"])
            file = job.folder/clip["src"]
            self.assertEqual(file.read_bytes(),expected)
            self.assertEqual(file.stat().st_mode & 0o777,0o600)
        self.assertEqual(len(list((job.folder/"clips").iterdir())),5)

    def test_new_activity_overflow_and_smaller_later_clip(self):
        api = FakeAPI()
        api.meter = s.ReadMeter()
        row = api.get("/athlete/activities",page=1)[0]
        records = [dict(VIDEO,unique_id=str(i),video_url=f"https://cdn.strava.com/{i}.mp4") for i in range(3)]
        big = "data:video/mp4;base64,"+s.base64.b64encode(b"large"*20).decode()
        small = "data:video/mp4;base64,YWJj"
        with patch.object(s,"EMBED_VIDEO_LIMIT",len(CLIP)+len(small)), \
                patch.object(api,"get",side_effect=[[row],[]]), \
                patch.object(api,"optional",side_effect=[{"map":{"polyline":LINE},"total_photo_count":3},records]), \
                patch.object(s,"request",side_effect=[CLIP,big,small]),contextlib.redirect_stdout(io.StringIO()):
            job = s.JournalDownload(api)
            job.step()
            job.step()
            job.step()
            self.assertFalse(s.JournalDownload(api).has_work())
        entry = json.loads(s.gzip.decompress((job.folder/"1.route").read_bytes()))
        sources = [x["src"] for x in entry["trips"][0]["media"]]
        self.assertEqual([sources[0],sources[2]],[CLIP,small])
        self.assertEqual((job.folder/sources[1]).read_bytes(),b"large"*20)
        self.assertEqual(job.state["videos"],3)
        self.assertFalse(entry["capped"])
        self.assertEqual(job.state["gaps"],0)

    def test_failed_size_recheck_retains_route_and_does_not_loop(self):
        api = FakeAPI()
        api.meter = s.ReadMeter()
        job = s.JournalDownload(api)
        with patch.object(s,"request",return_value=PIC):
            snap = s.fetch_rows(api,api.get("/athlete/activities",page=1)[:1])
        snap["entries"][0].update(video_reader=2,count=3,video_records=1,video_diagnostics={"activity size limit":1})
        path = job.folder/"1.route"
        original = s.gzip.compress(s.encode(snap))
        s.write(path,original)
        job.state.update(done=True)
        job.save()
        with patch.object(api,"optional",return_value=[VIDEO]),patch.object(s,"request",side_effect=s.Status(403)), \
                contextlib.redirect_stdout(io.StringIO()):
            job = s.JournalDownload(api)
            job.step()
            again = s.JournalDownload(api)
        self.assertFalse(again.has_work())
        self.assertEqual(again.state["video_diagnostics"],{"file HTTP 403":1})
        self.assertEqual(path.read_bytes(),original)

    def test_unmatched_recovery_removes_only_uncommitted_staging(self):
        folder = self.base/"offline"
        folder.mkdir()
        budget = s.PhotoBudget(offline=folder,video_remaining=0)
        with patch.object(s,"request",return_value="data:video/mp4;base64,YWJj"):
            self.assertFalse(s.download_photos([VIDEO],{"id":1},[],budget,set(),videos_only=True,
                                               saved_clips=[dict(src=CLIP)]))
        self.assertFalse(list(folder.iterdir()))

    def test_duplicate_and_interrupted_overflow_are_reused_without_replacement(self):
        folder = self.base/"offline"
        folder.mkdir()
        records = [VIDEO,dict(VIDEO,unique_id="second",video_url="https://cdn.strava.com/second.mp4")]
        def collect():
            with patch.object(s,"request",return_value=CLIP):
                return s.download_photos(records,{"id":1},[],s.PhotoBudget(offline=folder,video_remaining=0),set())
        first,second = collect()
        self.assertEqual(first["src"],second["src"])
        dest = folder/first["src"]
        before = dest.stat().st_ino
        self.assertEqual(collect(),[first,second])
        self.assertEqual(dest.stat().st_ino,before)
        dest.write_bytes(b"other contents")
        with self.assertRaisesRegex(s.Problem,"Existing clip differs"):
            collect()
        self.assertEqual(dest.read_bytes(),b"other contents")

    def test_clip_preview_only_active_journal_with_seek_and_expiry(self):
        snap = fake_snapshot()
        snap["journal_deadline"] = time.time()+600
        src = "clips/"+"c"*64+".mp4"
        item = dict(video=True,src=src,activity="1",title="Clip")
        snap["trips"][0]["media"].append(item)
        folder = s.CACHE/"offline"
        s.write(folder/src,b"0123456789")
        other = "clips/"+"a"*64+".mp4"
        s.write(folder/other,b"hidden")
        root = "/private/"
        handler = s.journal_reader(snap,root,time.time()+60)
        def request(path,byte_range=None,method="GET",host="127.0.0.1:8888"):
            message = f"{method} {path} HTTP/1.0\r\nHost: {host}\r\n"
            if byte_range:
                message += "Range: "+byte_range+"\r\n"
            buf = io.BytesIO((message+"\r\n").encode())
            response = io.BytesIO()
            sock = SimpleNamespace(settimeout=lambda t:None,makefile=lambda *a:buf,sendall=response.write)
            handler(sock,("127.0.0.1",12345),SimpleNamespace(server_port=8888))
            return response.getvalue().split(b"\r\n\r\n",1)
        meta,page = request(root)
        self.assertIn(src.encode(),page)
        self.assertIn(b"media-src 'self'",meta)
        meta,body = request(root+src)
        self.assertIn(b"200 OK",meta)
        self.assertIn(b"video/mp4",meta)
        self.assertEqual(body,b"0123456789")
        self.assertEqual(request(root+src,method="HEAD")[1],b"")
        for query,expected in [("bytes=0-1",b"01"),("bytes=2-5",b"2345"),("bytes=8-",b"89"),("bytes=-3",b"789")]:
            meta,body = request(root+src,query)
            self.assertIn(b"206 Partial Content",meta)
            self.assertEqual(body,expected)
        for bad in ("bytes=-0","bytes=10-","bytes=4-2","bytes=1-2,3-4","bytes=-"):
            self.assertIn(b"416 ",request(root+src,bad)[0])
        for path in (root+other,"/"+src,root+"../"+src):
            self.assertIn(b"404 ",request(path)[0])
        self.assertIn(b"404 ",request(root+src,host="other")[0])
        with patch.object(s.time,"time",return_value=time.time()+120):
            self.assertIn(b"404 ",request(root+src)[0])

    def test_retry_known_video_failures_once_even_after_two_misses(self):
        api = FakeAPI()
        api.meter = s.ReadMeter()
        job = s.JournalDownload(api)
        with patch.object(s,"request",return_value=PIC):
            snap = s.fetch_rows(api,api.get("/athlete/activities",page=1)[:1])
        entry = snap["entries"][0]
        entry.pop("video_reader")
        before = {}
        for i,label in enumerate(sorted(s.RETRYABLE_V1),1):
            entry.update(id=str(i),count=3,video_records=1,video_diagnostics={label:1})
            snap["trips"][0]["links"] = [str(i)]
            path = job.folder/f"{i}.route"
            before[path] = s.gzip.compress(s.encode(snap))
            s.write(path,before[path])
        job.state.update(done=True)
        job.save()
        def media(endpoint,**kw):
            return [dict(VIDEO,activity_id=endpoint.split("/")[2])]
        with contextlib.redirect_stdout(io.StringIO()), patch.object(api,"optional",side_effect=media) as reads:
            job = s.JournalDownload(api)
            self.assertEqual(len(job.targeted),3)
            with patch.object(s,"request",side_effect=s.VideoError("still image returned")):
                for _ in range(3):
                    job.step()
            self.assertEqual(reads.call_count,3)
            for current in (job,s.JournalDownload(api)):
                self.assertFalse(current.has_work())
                self.assertEqual(current.state["video_diagnostics"],{"file still image returned":3})
                self.assertEqual((current.state["video_records"],current.state["videos"],current.state["photos"]),(3,0,6))
            for path,original in before.items():
                self.assertEqual(path.read_bytes(),original)

    def test_defer_older_checks_after_two_misses(self):
        api = FakeAPI()
        api.meter = s.ReadMeter()
        job = s.JournalDownload(api)
        with patch.object(s,"request",return_value=PIC):
            snap = s.fetch_rows(api,api.get("/athlete/activities",page=1)[:1])
        entry = snap["entries"][0]
        entry.pop("video_diagnostics")
        entry.pop("video_reader")
        entry.update(count=3,video_records=1)
        for uid in ("1","2","3"):
            entry["id"] = uid
            snap["trips"][0]["links"] = [uid]
            s.write(job.folder / (uid+".route"),s.gzip.compress(s.encode(snap)))
        job.state.update(done=True)
        job.save()
        def posters(path,**kw):
            return [dict(VIDEO,video_url=None,activity_id=path.split("/")[2])]
        with contextlib.redirect_stdout(io.StringIO()), patch.object(api,"optional",side_effect=posters) as reads:
            job = s.JournalDownload(api)
            job.step()
            job.step()
            self.assertEqual(reads.call_count,2)
            self.assertFalse(job.has_work())
            self.assertEqual(job.state["video_deferred"],1)
            self.assertEqual(job.state["video_diagnostics"],{"poster only":2})
            self.assertEqual(job.state["video_records"],3)
            self.assertEqual(job.state["videos"],0)
            job.state["done"] = False
            self.assertTrue(job.has_work())

    def test_post_text_per_activity_and_detail_reuse(self):
        api = FakeAPI()
        with patch.object(api, "optional", wraps=api.optional) as reads, patch.object(s, "request", return_value=PIC):
            result = s.fetch(api, 1, 2, title="Coast")
        paths = [c.args[0] for c in reads.call_args_list]
        self.assertEqual(paths.count("/activities/1"), 1)
        self.assertEqual(paths.count("/activities/2"), 1)  # description and primary photo
        self.assertEqual(paths, ["/activities/1", "/activities/1/photos", "/activities/2", "/activities/2/photos"])
        self.assertEqual(result["stream_reads"], 0)
        trip = result["trips"][0]
        self.assertEqual(trip["links"], ["2", "1"])
        self.assertEqual(trip["media"][0]["title"], "Sunrise & snow")
        self.assertEqual(trip["media"][2]["title"], "Climb")
        self.assertEqual(trip["media"][2]["caption"], "")
        page = s.private_page(result).decode()
        self.assertIn('id="description-1">Day one\nWind &amp; rain &lt;script&gt;', page)
        self.assertIn('id="description-2">Long climb', page)
        self.assertNotIn("<script>bad()", page)
        self.assertIn("note.textContent=description.textContent", page)

    def test_no_photo_fetch_if_track_unavailable(self):
        api = FakeAPI()
        def respond(path, **kw):
            self.assertFalse(path.endswith("/photos"))
            return None
        api.optional = respond
        with patch.object(s, "request", side_effect=AssertionError("Unexpected image download")):
            result = s.fetch(api, 1, 2)
        self.assertFalse(result["trips"])
        self.assertFalse(result["entries"])
        self.assertEqual(result["unmapped"], 2)
        self.assertEqual(result["skipped"], 2)

    def test_partial_result_does_not_replace_complete_weekly_preview(self):
        api = FakeAPI()
        api.optional = lambda path, **kw: (_ for _ in ()).throw(s.ReadLimit("Read limit")) if path == "/activities/2" else api.get(path, **kw)
        with patch.object(s, "request", return_value=PIC):
            result = s.fetch(api, 1, 2)
        self.assertEqual(len(result["trips"][0]["media"]),2)
        self.assertIn("Partial result for 1 of 2",s.coverage(result))
        s.AGENT.touch()
        s.write(s.SNAP,b"prior")
        s.write(s.ACCOUNT,s.encode(dict(days=21,scope="activity:read")))
        with patch.object(s, "fetch", return_value=result):
            s.pull(SimpleNamespace(command="sync"))
        self.assertEqual(s.SNAP.read_bytes(), b"prior")
        self.assertFalse(s.STAMP.exists())

    def test_photo_only_does_not_reuse_weekly_cache(self):
        s.AGENT.touch()
        s.write(s.ACCOUNT,s.encode(dict(days=21,scope="activity:read")))
        s.write(s.SNAP,s.gzip.compress(s.encode(fake_snapshot())))
        fresh = dict(at=time.time(), entries=[], trips=[], capped=False)
        with patch.object(s,"fetch",return_value=fresh) as upstream:
            result = s.pull(SimpleNamespace(command="view",photos_only=True),reuse=True)
        self.assertEqual(result,fresh)
        self.assertTrue(upstream.call_args.args[-1])
        self.assertEqual(len(s.read_cache()["entries"]),2)

    def test_fallback(self):
        poly = "_p~iF~ps|U_ulLnnqC_mqNvxq" + chr(96) + "@"
        self.assertEqual([p[:2] for p in s.line_points(poly)], [[38.5, -120.2], [40.7,-120.95], [43.252,-126.453]])
        self.assertEqual(s.line_points(poly[:-1]), [])

    def test_one_time_photo_check(self):
        def query(endpoint, **params):
            if endpoint == "/athlete/activities":
                if params["page"] == 1:
                    return [dict(id=1,athlete=dict(id=42),total_photo_count=8,sport_type="Elliptical"),
                            dict(id=2,athlete=dict(id=99),total_photo_count=12,start_latlng=[42,8.6])]
                return [dict(id=3,athlete=dict(id=42),total_photo_count=2,name="Private title",start_latlng=[42,8.6])]
            if endpoint == "/activities/3":
                return {"description":"Private description","map":{"polyline":LINE}}
            if endpoint == "/activities/3/photos":
                return [dict(location=[42.004,8.6],created_at="2024-01-01T00:04:00Z",caption="Private caption",
                             urls={"1600":"https://cdn.strava.com/photo.jpg"}),
                        dict(location=None,uploaded_at="2024-01-01T01:00:00Z",caption=None,
                             urls={"600":"https://cdn.strava.com/other.jpg"})]
            raise AssertionError(endpoint)
        with patch.object(s,"request",return_value=PIC) as request:
            report = "\n".join(s.photo_check(query,42))
        self.assertIn("2 images retrieved",report)
        self.assertIn("Route from activity map · 2 GPS points",report)
        self.assertIn("1 returned · 1 within 180 m",report)
        self.assertIn("timestamps · 1 returned",report)
        self.assertIn("title present · description present",report)
        self.assertIn("1 nonempty · field returned for 2 of 2 photos",report)
        self.assertNotIn("Private",report)
        self.assertNotIn("42.004",report)
        self.assertNotIn("https://",report)
        for call in request.call_args_list:
            self.assertEqual(call.kwargs,{"image":True})
        self.assertFalse(s.ACCOUNT.exists() or s.SNAP.exists())

    def test_one_time_check_reports_missing_endpoint(self):
        def query(endpoint, **params):
            if endpoint == "/athlete/activities":
                return [dict(id=15,athlete=dict(id=42),total_photo_count=3,map={"summary_polyline":LINE})]
            if endpoint == "/activities/15":
                return {"description":"  ", "photos":{"primary":{"location":None}}}
            raise s.Status(403)
        report = "\n".join(s.photo_check(query,42))
        self.assertIn("photo list · HTTP 403",report)
        self.assertIn("primary only",report)
        self.assertIn("coordinates · 0 returned",report)
        self.assertIn("title missing · description blank",report)
        self.assertIn("field returned for 0 of 1 photos",report)

    def test_reader(self):
        body = s.private_page(fake_snapshot()).decode()
        self.assertNotIn("<script>bad()", body)
        self.assertIn("View on Strava", body)
        self.assertIn('id="routeFile" hidden', body)
        self.assertIn('id="logbook"', body)
        self.assertNotIn("access_token", body)
        self.assertIn("No activities", s.private_page(dict(at=time.time(), trips=[], entries=[])).decode())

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
        with patch.object(s, "pull", return_value={}) as pull:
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
        visited = []
        def pages(endpoint, **params):
            self.assertEqual(endpoint, "/athlete/activities")
            self.assertEqual(params["per_page"], 200)
            visited.append(params["page"])
            a = dict(id=1,start_date="2024-01-01T01:00:00Z",total_photo_count=0,end_latlng=[42,8.6])
            return {1:[a], 2:[a,dict(a,id=2)], 3:[]}[params["page"]]
        api.get=pages
        result=s.fetch(api,1,2)
        self.assertEqual(visited, [1,2,3])
        self.assertEqual([row["id"] for row in result["entries"]], ["1","2"])
        self.assertEqual(api.calls, 2)

    def test_estimate_all_history_uses_only_listing_and_saves_nothing(self):
        api = FakeAPI()
        api.meter = s.ReadMeter()
        def listing(path, **kwargs):
            self.assertEqual(path, "/athlete/activities")
            self.assertEqual(set(kwargs), {"page","per_page"})
            api.meter.charge()
            return FakeAPI().get(path, **kwargs)
        api.get = listing
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            s.estimate(api)
        self.assertEqual(api.calls, 0)
        self.assertIn("2 with GPS evidence · 2 skipped", out.getvalue())
        self.assertIn("List reads used now · 2", out.getvalue())
        self.assertIn("for that history · 4", out.getvalue())
        self.assertNotIn("Climb", out.getvalue())
        self.assertFalse(s.SNAP.exists())

    def test_repeated_page_stops_and_duplicate_image_is_tried_once(self):
        with self.assertRaisesRegex(s.Problem, "repeated"):
            list(s.activity_rows(lambda *args, **kw: [dict(id=1)]))
        photo = {"urls":{"600":"https://cdn.strava.com/a.jpg","1600":"https://cdn.strava.com/a.jpg"}}
        api = FakeAPI()
        api.optional = lambda *args, **kw: [photo, photo]
        with patch.object(s, "request", side_effect=s.Status(403)) as req:
            media, source, _ = s.images(api, {"id":1}, TRACK, s.PhotoBudget(), {"photos":{"primary":photo}})
        self.assertFalse(media)
        self.assertEqual(source,"unavailable")
        self.assertEqual(req.call_count, 1)

    def test_cached_view_uses_no_api_and_scheduled_limits_are_bounded(self):
        s.AGENT.touch()
        s.ACCOUNT.touch()
        s.write(s.SNAP,s.gzip.compress(s.encode(fake_snapshot())))
        with patch.object(s,"APIClient",side_effect=AssertionError("Unexpected API access")):
            self.assertEqual(len(s.pull(SimpleNamespace(command="view"),reuse=True)["trips"]),1)
        with patch.object(s,"pull",side_effect=[s.ReadLimit("quota"),{"stopped":"quota"}]) as pull:
            with contextlib.redirect_stdout(io.StringIO()):
                for _ in range(5):
                    s.tick(SimpleNamespace(command="tick"))
            self.assertEqual(pull.call_count,2)
        self.assertFalse(s.STAMP.exists())
        self.assertEqual(len(s.read_cache()["trips"]),1)

    def test_build(self):
        folder = self.base/"Trips"
        folder.mkdir()
        out = self.base/"Journal.html"
        for n in [1,2]:
            trip = dict(ALBUM, id=f"local-{n}", kind="Biking" if n==1 else "Cycling")
            (folder/f"{n}.html").write_text('<script id="tripFeed" type="application/json">'+json.dumps([trip])+'</script>')
        s.combine(folder, out)
        data = out.read_text().split('type="application/json">')[1].split("</script>")[0]
        self.assertEqual([t["kind"] for t in json.loads(data)], ["Cycling","Cycling"])
        self.assertNotIn("1704067200000", data)
        self.assertNotIn("logbook", out.read_text())
        (folder/"unsafe.html").write_text(s.private_page(fake_snapshot()).decode())
        with self.assertRaises(s.Problem):
            s.combine(folder,out)


class ProfileChecks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.addCleanup(s.select_profile, "default")

    def connect(self, name, athlete, client="1"):
        s.select_profile(name, self.home)
        new = dict(access_token=f"token-{athlete}", refresh_token="new",
                   expires_at=time.time()+3600, athlete=dict(id=athlete))
        with patch.object(s, "request", return_value=new):
            s.token(dict(client_id=client, client_secret="secret", days=21, scope="activity:read"),
                    grant_type="authorization_code", code="from-browser")

    @contextlib.contextmanager
    def joint_cli(self, *switch):
        select = s.select_profile
        with contextlib.ExitStack() as ctx:
            ctx.enter_context(patch.object(s, "select_profile", side_effect=lambda p:select(p,self.home)))
            ctx.enter_context(patch.object(s.os, "umask"))
            ctx.enter_context(patch.object(s.sys, "argv", ["strava_sync.py","download","--both","--wait",
                                                         *(switch or ("--separate-app","dad"))]))
            ctx.enter_context(patch.object(s.sys.stdin,"isatty",return_value=True))
            ctx.enter_context(patch.object(s,"serve",side_effect=AssertionError("No preview")))
            ctx.enter_context(patch.object(s.client_http,"build_opener",side_effect=AssertionError("No network")))
            yield ctx.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def test_separate_app_switches_only_dad_and_resumes_in_place(self):
        self.connect("mom",11)
        mom_file, original_mom = s.ACCOUNT, s.ACCOUNT.read_bytes()
        self.connect("dad",22)
        s.write(s.ACCOUNT,s.encode(dict(s.credentials(),scope="activity:read_all",days=14)))
        job = s.JournalDownload(s.APIClient())
        previous = job.folder/"40.route"
        saved = s.gzip.compress(s.encode(dict(entries=[dict(id="40",date="2024-01-01",loaded=2,count=2,videos=1,video_records=1)])))
        s.write(previous,saved)
        row = dict(id=41, start_date="2023-01-01T00:00:00Z",total_photo_count=1)
        s.write(job.page,s.gzip.compress(s.encode(dict(page=3,items=[row]))))
        s.write(job.pending,s.gzip.compress(s.encode({"/activities/41":{"map":{"polyline":LINE}}})))
        job.state.update(page=3,count=1)
        job.save()
        calls = []
        def remote(address, **kw):
            if address == s.OAUTH+"token":
                self.assertEqual(s.PROFILE,"dad")
                form = kw["form"]
                self.assertEqual((form["client_id"],form["client_secret"]),("2","new-app-secret"))
                if form["grant_type"] == "authorization_code":
                    return dict(athlete={"id":22},access_token="short",refresh_token="new-refresh",expires_at=time.time()+30)
                self.assertEqual(form["refresh_token"],"new-refresh")
                return dict(access_token="new-access",refresh_token="rotated",expires_at=time.time()+3600)
            self.assertEqual(kw["auth"],"Bearer "+("token-11" if s.PROFILE=="mom" else "new-access"))
            calls.append((s.PROFILE,s.url.urlsplit(address).path))
            if s.PROFILE=="dad" and calls[-1][1].endswith("/athlete/activities"):
                self.assertEqual(s.url.parse_qs(s.url.urlsplit(address).query)["page"],["4"])
            return []
        with self.joint_cli() as logs, patch("builtins.input",side_effect=["2"]), \
                patch.object(s.getpass,"getpass",return_value="new-app-secret") as prompt, \
                patch.object(s,"authorize",return_value="new-code") as authorize, \
                patch.object(s,"request",side_effect=remote):
            s.main()
            s.main()  # Repeating the migration command must not ask again.
            s.download_profiles(("mom","dad"),False)
            prompt.assert_called_once()
            authorize.assert_called_once_with("2","activity:read_all",private_window=True,reuse_grant=False)
            self.assertIn("separate Strava apps",logs.getvalue())
            for private in ("new-app-secret","new-code","new-refresh","new-access","rotated"):
                self.assertNotIn(private,logs.getvalue())
        self.assertEqual(calls,[("mom","/api/v3/athlete/activities"),("dad","/api/v3/activities/41/photos"),
                                ("dad","/api/v3/athlete/activities")])
        self.assertEqual(mom_file.read_bytes(),original_mom)
        s.select_profile("dad",self.home)
        cfg = s.credentials()
        self.assertEqual((cfg["client_id"],cfg["athlete_id"],cfg["days"],cfg["refresh_token"]),("2",22,14,"rotated"))
        self.assertEqual(s.ACCOUNT.stat().st_mode & 0o777,0o600)
        self.assertEqual(previous.read_bytes(),saved)
        state = s.download_state()
        self.assertEqual((state["at"],state["count"],state["photos"],state["videos"]),(job.state["at"],2,1,1))
        self.assertEqual(state["joint_app_count"],2)

    def test_separate_app_rejects_shared_id_wrong_athlete_and_failed_authorization(self):
        self.connect("mom",11)
        mom = s.ACCOUNT
        self.connect("dad",22)
        job = s.JournalDownload(s.APIClient())
        s.write(s.SNAP,b"weekly")
        original = {path:path.read_bytes() for path in (mom,s.ACCOUNT,job.session,s.SNAP)}
        wrong = dict(athlete={"id":11},access_token="wrong",refresh_token="wrong",expires_at=time.time()+3600)
        with self.joint_cli(), patch("builtins.input",side_effect=["001","2","2","2"]), \
                patch.object(s.getpass,"getpass",return_value="secret") as prompt, \
                patch.object(s,"authorize",side_effect=["code","code",s.Problem("cancelled")]), \
                patch.object(s,"request",side_effect=[wrong,s.Status(400)]) as http:
            for message in ("shared app","different athlete","declined","cancelled"):
                with self.assertRaisesRegex(s.Problem,message):
                    s.main()
                for path,data in original.items():
                    self.assertEqual(path.read_bytes(),data)
            self.assertEqual(prompt.call_count,3)
            self.assertEqual(http.call_count,2)

    def test_share_app_uses_dads_own_grant_and_preserves_both_journals(self):
        self.connect("mom",11)
        s.write(s.ACCOUNT,s.encode(dict(s.credentials(),client_secret="source-app-secret")))
        source, original = s.ACCOUNT, s.ACCOUNT.read_bytes()
        mom = s.JournalDownload(s.APIClient())
        mom.state["done"] = True
        mom.save()
        self.connect("dad",22,client="2")
        s.write(s.ACCOUNT,s.encode(dict(s.credentials(),scope="activity:read_all",days=9)))
        dad = s.JournalDownload(s.APIClient())
        saved = s.gzip.compress(s.encode(dict(entries=[dict(date="2017-09-30",loaded=2,count=2)])))
        s.write(dad.folder/"42.route",saved)
        s.write(dad.page,s.gzip.compress(s.encode(dict(page=17,items=[]))))
        dad.state.update(page=17,count=1)
        dad.save()
        def remote(address, **kw):
            self.assertEqual(s.PROFILE,"dad")
            if address == s.OAUTH+"token":
                self.assertEqual(kw["form"],dict(grant_type="authorization_code",code="dad-code",
                                                 client_id="1",client_secret="source-app-secret"))
                return dict(athlete={"id":22},access_token="dad-access",refresh_token="dad-refresh",
                            expires_at=time.time()+3600)
            self.assertEqual(kw["auth"],"Bearer dad-access")
            self.assertEqual(s.url.parse_qs(s.url.urlsplit(address).query)["page"],["18"])
            return []
        with self.joint_cli("--share-app-from","mom") as logs, \
                patch("builtins.input",side_effect=AssertionError("Unexpected input")), \
                patch.object(s.getpass,"getpass",side_effect=AssertionError("Unexpected secret prompt")), \
                patch.object(s,"authorize",return_value="dad-code") as auth, \
                patch.object(s,"request",side_effect=remote) as http:
            s.main()
            s.main()
        auth.assert_called_once_with("1","activity:read_all",private_window=True,reuse_grant=True)
        self.assertEqual(http.call_count,2)
        self.assertIn("Mom and Dad · shared Strava app",logs.getvalue())
        for secret in ("source-app-secret","dad-code","dad-access","dad-refresh"):
            self.assertNotIn(secret,logs.getvalue())
        self.assertEqual(source.read_bytes(),original)
        self.assertEqual((dad.folder/"42.route").read_bytes(),saved)
        for job in (mom,dad):
            s.select_profile(job.name,self.home)
            state = s.download_state()
            self.assertTrue(state["done"])
            self.assertEqual((state["at"],state["joint_app_count"]),(job.state["at"],1))
        cfg = s.credentials()
        self.assertEqual((cfg["athlete_id"],cfg["client_id"],cfg["days"],cfg["refresh_token"]),
                         (22,"1",9,"dad-refresh"))

    def test_share_app_rejects_wrong_athlete_and_preserves_connections_on_cancel(self):
        self.connect("mom",11)
        source = s.ACCOUNT
        self.connect("dad",22,client="2")
        dad = s.JournalDownload(s.APIClient())
        initial = {p:p.read_bytes() for p in (source,s.ACCOUNT,dad.session)}
        wrong = dict(athlete={"id":11},access_token="wrong",refresh_token="wrong",expires_at=time.time()+3600)
        with self.joint_cli("--share-app-from","mom"), \
                patch.object(s,"authorize",side_effect=["code","code",s.Problem("cancelled")]), \
                patch.object(s,"request",side_effect=[wrong,s.Status(400)]) as http:
            for message in ("different athlete","declined","cancelled"):
                with self.assertRaisesRegex(s.Problem,message):
                    s.main()
                for p,content in initial.items():
                    self.assertEqual(p.read_bytes(),content)
            self.assertEqual(http.call_count,2)

    def test_independent_rate_limits_do_not_block_other_athlete(self):
        reset = (int(time.time())//86400 + 1)*86400
        clock = [reset-1200]
        calls, meters = [], {}
        def remote(address, **kw):
            who = s.PROFILE
            self.assertEqual(kw["auth"],"Bearer "+("token-11" if who=="mom" else "token-22"))
            self.assertTrue(address.startswith(s.API+"/athlete/activities?"))
            meter = kw["meter"]
            meter.charge()
            calls.append((who,clock[0]))
            if who not in meters:
                meters[who] = meter
                meter.observe({"X-ReadRateLimit-Limit":"200,2000" if who=="mom" else "100,1000",
                               "X-ReadRateLimit-Usage":"10,2000" if who=="mom" else "100,450"})
                raise s.Status(429)
            self.assertIs(meter,meters[who])
            return []
        def sleep(seconds):
            if clock[0] == reset-1200:
                for profile,used,limit in [("mom",2000,2000),("dad",450,1000)]:
                    s.select_profile(profile)
                    state = s.download_state()
                    self.assertEqual(state["joint_app_count"],2)
                    self.assertEqual(state["app_reads"],dict(at=clock[0],used=used,limit=limit))
            clock[0] += seconds
        with patch.object(s.time,"time",side_effect=lambda:clock[0]), patch.object(s.time,"sleep",side_effect=sleep):
            self.connect("mom",11)
            self.connect("dad",22,client="2")
            with self.joint_cli() as logs, patch.object(s,"request",side_effect=remote):
                s.download_profiles(("mom","dad"),True)
            self.assertIsNot(meters["mom"],meters["dad"])
            self.assertEqual(calls,[("mom",reset-1200),("dad",reset-1200),("dad",reset-897),("mom",reset+3)])
            self.assertIn("daily reads 2000/2000",logs.getvalue())
            self.assertIn("daily reads 450/1000",logs.getvalue())

    def test_no_wait_finishes_unlimited_profile_only(self):
        self.connect("mom",11)
        self.connect("dad",22,client="2")
        with self.joint_cli(), patch.object(s,"request",side_effect=[s.Status(429),[]]) as remote, \
                patch.object(s.time,"sleep",side_effect=AssertionError("No wait")):
            s.download_profiles(("mom","dad"),False)
            self.assertEqual([call.kwargs["auth"] for call in remote.call_args_list],["Bearer token-11","Bearer token-22"])
        for name in ("mom","dad"):
            s.select_profile(name,self.home)
            self.assertEqual(s.download_state()["done"],name=="dad")

    def test_history_404_legacy_checkpoint_retries_by_date_and_survives_interruption(self):
        self.connect("dad",22)
        api = s.APIClient()
        job = s.JournalDownload(api)
        row = dict(id=1, start_date="2017-09-30T08:00:00Z", total_photo_count=0,
                   start_date_local="2017-10-01T01:00:00Z", map={"summary_polyline":LINE})
        # Legacy checkpoint with a saved GPS row and a filtered indoor activity.
        indoor = dict(id=2, start_date=row["start_date"])
        original = s.gzip.compress(s.encode(dict(entries=[dict(id="1", date="2017-10-01", loaded=0)])))
        s.write(job.folder/"1.route", original)
        s.write(job.page,s.gzip.compress(s.encode(dict(page=17,items=[row]))))
        job.state.update(page=17,index=1,last_ids=[1,2],count=1,skipped=1)
        job.save()
        start = job.state["at"]
        bound = s.timestamp(row["start_date"])//1000+1
        older = dict(row,id=4,start_date="2017-09-29T08:00:00Z")
        batch = [row,indoor,dict(row,id=3),older,dict(indoor,id=5)]
        with patch.object(api,"get",side_effect=[s.Status(404),batch,[]]) as pages, \
                patch.object(api,"optional",return_value={}) as details, \
                contextlib.redirect_stdout(io.StringIO()) as logs:
            job = s.JournalDownload(api)
            with patch.object(job,"save",side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                job.step()  # New page written, session update interrupted.
            job = s.JournalDownload(api)
            self.assertEqual((job.state["index"],job.state["skipped"]),(0,2))
            job.step()
            job = s.JournalDownload(api)
            job.step()
            self.assertFalse(job.state["done"])
            job.step()
        self.assertIn("Dad · activity list page 18 returned HTTP 404",logs.getvalue())
        self.assertEqual([(c.kwargs["page"],c.kwargs["before"]) for c in pages.call_args_list],
                         [(18,int(start)+1),(1,bound),(2,bound)])
        self.assertEqual([c.args[0] for c in details.call_args_list],["/activities/3","/activities/4"])
        self.assertEqual((job.state["at"],job.state["count"],job.state["skipped"]),(start,3,2))
        self.assertTrue(job.state["done"])
        self.assertEqual((job.folder/"1.route").read_bytes(),original)

    def test_history_404_retry_failure_preserves_progress_and_other_profile_finishes(self):
        self.connect("mom",11)
        self.connect("dad",22,client="2")
        job = s.JournalDownload(s.APIClient())
        indoor = dict(id=2,start_date="2017-09-30T08:00:00Z")
        with patch.object(job.api,"get",return_value=[indoor]):
            job.step()
        before = job.page.read_bytes()
        first = job.state.copy()
        # Mom still has a second list request when Dad's retry fails.
        def outage(*args, **kwargs):
            if s.PROFILE=="dad":
                raise s.Status(404)
            return [] if s.download_state()["page"] else [indoor]
        with self.joint_cli() as logs, patch.object(s,"request",side_effect=outage) as req:
            with self.assertRaisesRegex(s.Problem,"incomplete for Dad"):
                s.download_profiles(("mom","dad"),True)
        self.assertLessEqual(req.call_count,12)
        self.assertIn("Dad · date retry returned HTTP 404",logs.getvalue())
        self.assertIn("Batch left unchanged",logs.getvalue())
        self.assertNotIn("Reached the end of the authorized history.",logs.getvalue())
        self.assertNotIn("token-",logs.getvalue())
        self.assertNotIn("https://",logs.getvalue())
        self.assertEqual(job.page.read_bytes(),before)
        s.select_profile("dad", self.home)
        after = s.download_state()
        for key in ("at","before","page","index","count","skipped","done"):
            self.assertEqual(after[key],first[key])
        s.select_profile("mom", self.home)
        self.assertTrue(s.download_state()["done"])
        with self.joint_cli(), patch.object(s,"request",return_value=[]) as resume:
            s.download_profiles(("mom","dad"),True)
        resume.assert_called_once()
        s.select_profile("dad", self.home)
        self.assertTrue(s.download_state()["done"])

    def test_bad_upload_isolated_then_older_pages_and_later_repair(self):
        self.connect("dad",22)
        api=s.APIClient()
        job=s.JournalDownload(api)
        # Page one of the date retry includes a known boundary row, a bad upload,
        # two new routes, and indoor activities. Another route is on the next page.
        batch=[dict(id=i,start_date="2017-09-30T00:00:00Z",total_photo_count=0)
               for i in range(1,202)]
        for i in (2,68,180,201):
            batch[i-1]["map"]={"summary_polyline":LINE}
        s.write(job.page,s.gzip.compress(s.encode(dict(page=17,items=[batch[0]]))))
        job.state.update(page=17,index=1,last_ids=[1],skipped=1)
        job.save()
        job=s.JournalDownload(api)
        baseline=job.session.read_bytes()
        calls=[]
        mode="quota"
        def remote(path, *, before, page, per_page):
            calls.append((page,per_page))
            if (page,per_page)==(18,200):
                raise s.Status(404)
            if mode=="quota" and per_page==50:
                raise s.ReadLimit("pause")
            rows=batch[(page-1)*per_page:page*per_page]
            if any(r["id"]==68 for r in rows):
                if mode=="missing":
                    return []
                if mode=="moved":
                    return [batch[68]]
                if mode!="fixed":
                    raise s.Status(404,invalid_upload=True)
            return rows
        with patch.object(api,"get",side_effect=remote),patch.object(api,"optional",return_value={}) as reads, \
                contextlib.redirect_stdout(io.StringIO()) as logs:
            with self.assertRaises(s.ReadLimit):
                job.step()
            self.assertEqual(job.session.read_bytes(),baseline)
            mode="broken"
            job=s.JournalDownload(api)
            job.step()
            self.assertEqual(job.state["history_gaps"],1)
            self.assertFalse(job.state["done"])
            job=s.JournalDownload(api)
            for _ in range(4):
                job.step()
            self.assertEqual(job.state["count"],3)
            self.assertEqual(job.state["skipped"],197)
            self.assertEqual(job.state["gaps"],0)
            with self.assertRaisesRegex(s.ProfileError,"1 unresolved"):
                job.step()
            job.save()
            self.assertTrue(job.state["history_scanned"])
            self.assertFalse(job.state["done"])
            for mode in ("missing","moved","broken"):
                job=s.JournalDownload(api)
                with self.assertRaisesRegex(s.ProfileError,"1 unresolved"):
                    job.step()
                self.assertEqual(calls[-1],(68,1))
                self.assertFalse(job.state["done"])
            mode="fixed"
            job=s.JournalDownload(api)
            job.step()
            job=s.JournalDownload(api)
            job.step()
            job.step()
        self.assertTrue(job.state["done"])
        self.assertEqual(job.state["history_gaps"],0)
        self.assertEqual(job.state["count"],4)
        self.assertEqual(job.state["skipped"],197)
        self.assertEqual([c.args[0] for c in reads.call_args_list],
                         ["/activities/2","/activities/180","/activities/201","/activities/68"])
        self.assertIn("invalid upload ID",logs.getvalue())
        self.assertNotIn("/activities/",logs.getvalue())

    def test_refresh_404_is_distinct_from_missing_data(self):
        self.connect("mom",11)
        api = s.APIClient()
        api.cfg["expires_at"] = 0
        with patch.object(s,"request",side_effect=s.Status(404)) as remote:
            with self.assertRaisesRegex(s.ProfileError,"Authorization refresh failed. HTTP 404"):
                api.optional("/activities/1")
            with self.assertRaisesRegex(s.ProfileError,"Authorization refresh failed. HTTP 404"):
                s.JournalDownload(api).step()
        self.assertEqual([c.args[0] for c in remote.call_args_list],[s.OAUTH+"token"]*2)
        self.assertFalse(s.download_state()["done"])

    def test_history_404_is_bounded_and_does_not_mean_done(self):
        self.connect("dad",22)
        api = s.APIClient()
        job = s.JournalDownload(api)
        row = dict(id=2,start_date="2017-09-30T08:00:00Z")
        with patch.object(api,"get",side_effect=[s.Status(404),[row],s.Status(404),
                [dict(row,start_date="2019-01-01T00:00:00Z")],s.Status(404),[row],s.Status(404)]) as pages:
            with self.assertRaisesRegex(s.ProfileError,"page 1 failed. HTTP 404"):
                job.step()
            job.step()
            with self.assertRaisesRegex(s.ProfileError,"invalid date range"):
                job.step()
            job.step()  # A date retry that only returns the overlapping activity.
            with self.assertRaisesRegex(s.ProfileError,"page 2 failed. HTTP 404"):
                job.step()
        self.assertEqual(pages.call_count,7)
        self.assertEqual(job.state["skipped"],1)
        self.assertFalse(s.download_state()["done"])

    def test_estimate_first_parent_login_and_reuse(self):
        for profile, athlete, answer, scope in [("mom",11,"","activity:read"),("dad",22,"y","activity:read_all")]:
            args = ["strava_sync.py","--profile",profile,"estimate","--connect"]
            token = dict(access_token="temporary-access", refresh_token="temporary-refresh",
                         expires_at=time.time()+3600, athlete={"id":athlete})
            select = s.select_profile
            with contextlib.ExitStack() as ctx:
                ctx.enter_context(patch.object(s, "select_profile", side_effect=lambda p:select(p,self.home)))
                ctx.enter_context(patch.object(s.os, "umask"))
                ctx.enter_context(patch.object(s.sys, "argv", args))
                ctx.enter_context(patch.object(s.sys.stdin, "isatty", return_value=True))
                ctx.enter_context(patch("builtins.input", side_effect=[answer,"123"]))
                ctx.enter_context(patch.object(s.getpass, "getpass", return_value="app-secret"))
                auth = ctx.enter_context(patch.object(s, "authorize", return_value="oauth-code"))
                http = ctx.enter_context(patch.object(s, "request", side_effect=[token, [], []]))
                ctx.enter_context(patch.object(s, "pull", side_effect=AssertionError("Unexpected preview")))
                output = ctx.enter_context(contextlib.redirect_stdout(io.StringIO()))
                s.main()
                s.main()
                auth.assert_called_once_with("123",scope)
                self.assertEqual(s.credentials()["athlete_id"], athlete)
                self.assertFalse(s.SNAP.exists() or s.AGENT.exists())
                self.assertNotIn("app-secret", output.getvalue())
                for call in http.call_args_list[1:]:
                    self.assertTrue(call.args[0].startswith(s.API+"/athlete/activities?"))
                    self.assertNotIn("after=",call.args[0])

    def test_profile_separation_and_weekly_jobs(self):
        self.connect("mom",11)
        s.write(s.SNAP, b"mom")
        mom = s.ACCOUNT, s.SNAP, s.AGENT, s.STAMP
        self.connect("dad",22)
        dad = s.ACCOUNT, s.SNAP, s.AGENT, s.STAMP
        self.assertTrue(set(mom).isdisjoint(dad))
        self.assertEqual(s.credentials()["athlete_id"],22)
        job = plistlib.loads(s.schedule_plist("/usr/bin/python3","weekly.py"))
        self.assertEqual(job["ProgramArguments"][-3:],["--profile","dad","tick"])
        self.assertTrue(job["Label"].endswith(".dad"))
        with self.assertRaisesRegex(s.Problem,"different athlete"):
            self.connect("dad",11)
        self.assertEqual(s.credentials()["athlete_id"],22)
        with contextlib.redirect_stdout(io.StringIO()):
            s.disconnect(True)
        self.assertFalse(dad[0].exists())
        self.assertEqual(mom[1].read_bytes(),b"mom")
        with self.assertRaisesRegex(s.Problem,"already connected under mom"):
            self.connect("dad",11)
        self.assertFalse(dad[0].exists())
        with self.assertRaises(ValueError):
            s.select_profile("../mom",self.home)

    def test_joint_download_connects_both_and_resumes_between_detail_and_photos(self):
        select = s.select_profile
        order = []
        logs = io.StringIO()
        first = True
        meters = []
        def remote(address, **kw):
            nonlocal first
            who = s.PROFILE
            athlete = 11 if who=="mom" else 22
            path = s.url.urlsplit(address).path
            if address == s.OAUTH+"token":
                self.assertEqual(kw["form"]["code"], "approval-"+who)
                return dict(athlete={"id":athlete},access_token=who,refresh_token="fake",expires_at=time.time()+3600)
            if kw.get("image"):
                self.assertEqual(kw, {"image":True})
                return PIC
            self.assertEqual(kw["auth"],"Bearer "+who)
            meter = kw["meter"]
            meters.append(meter)
            meter.charge()
            order.append((who,path))
            if path.endswith("/athlete/activities"):
                params=s.url.parse_qs(s.url.urlsplit(address).query)
                self.assertNotIn("after",params)
                if params["page"]==["2"]:
                    return []
                return [dict(id=99, sport_type="Elliptical",total_photo_count=20),
                        dict(id=athlete,athlete={"id":athlete},sport_type="Kayaking",name=who,
                             start_date="2014-01-02T00:00:00Z",start_latlng=[42,8.6],total_photo_count=1)]
            if path.endswith("/photos"):
                self.assertTrue(path.endswith(f"/{athlete}/photos"))
                return [dict(caption="Caption "+who,location=[42.004,8.6],urls={"1600":"https://cdn.strava.com/item.jpg"})]
            self.assertTrue(path.endswith(f"/activities/{athlete}"))
            if first:
                meter.remaining=0
                first = False
            return {"description":"Text "+who, "map":{"polyline":LINE}}
        with contextlib.ExitStack() as ctx:
            ctx.enter_context(patch.object(s, "select_profile", side_effect=lambda name:select(name,self.home)))
            ctx.enter_context(patch.object(s.sys.stdin, "isatty",return_value=True))
            ctx.enter_context(patch("builtins.input",side_effect=["","123","yes"]))
            secret=ctx.enter_context(patch.object(s.getpass,"getpass",return_value="app-secret"))
            approval=ctx.enter_context(patch.object(s,"authorize",side_effect=["approval-mom","approval-dad"]))
            ctx.enter_context(patch.object(s,"request",side_effect=remote))
            ctx.enter_context(patch.object(s,"serve",side_effect=AssertionError("No preview")))
            ctx.enter_context(contextlib.redirect_stdout(logs))
            s.download_profiles(("mom","dad"),False)
            self.assertEqual([who for who,_ in order],["mom","dad","mom"])
            self.assertTrue(all(meter is meters[0] for meter in meters))
            s.download_profiles(("mom","dad"),False)
            s.download_profiles(("mom","dad"),False)
            self.assertEqual(approval.call_count,2)
            secret.assert_called_once()
            self.assertEqual(len(order),8)
            for who in ("mom","dad"):
                select(who,self.home)
                self.assertTrue(s.download_state()["done"])
                self.assertEqual(s.download_state()["joint_app_count"],1)
                self.assertEqual(s.download_state()["skipped"],1)
                data=s.offline_entry(1)
                self.assertEqual(data["entries"][0]["description"], "Text "+who)
                self.assertEqual(data["trips"][0]["media"][0]["caption"], "Caption "+who)
                self.assertFalse(s.AGENT.exists() or s.SNAP.exists())
                self.assertEqual(len(list((s.CACHE/"offline").glob("*.route"))),1)
            with patch.object(s.time,"time",return_value=time.time()+s.TTL+1):
                s.expire()
                self.assertTrue(s.download_state()["done"])
                self.assertGreater(s.preview_deadline(s.offline_entry(1)),s.time.time())
            select("mom",self.home)
            self.assertTrue(s.download_state()["done"])
            s.disconnect(True)
            self.assertTrue(s.download_state()["done"])
            self.assertTrue((s.CACHE/"offline"/"11.route").exists())
            with self.assertRaisesRegex(s.Problem,"Reconnect"):
                s.offline_entry(1)
        self.assertNotIn("app-secret",logs.getvalue())
        self.assertNotIn("Caption ",logs.getvalue())

    def test_download_interruption_and_quarter_hour_wait(self):
        self.connect("mom",11)
        select = s.select_profile
        api = s.APIClient()
        a = dict(id=1,name="A",start_date="2005-05-03T00:00:00Z",total_photo_count=0,map={"summary_polyline":LINE})
        with contextlib.ExitStack() as ctx:
            ctx.enter_context(patch.object(s,"select_profile",side_effect=lambda name:select(name,self.home)))
            ctx.enter_context(patch.object(s,"APIClient",return_value=api))
            pages = ctx.enter_context(patch.object(api,"get",side_effect=[[a,dict(a,id=2)],[]]))
            reads = ctx.enter_context(patch.object(api,"optional",side_effect=[{},KeyboardInterrupt(),s.ReadLimit("wait"),{}]))
            wait = ctx.enter_context(patch.object(s.time,"sleep"))
            ctx.enter_context(contextlib.redirect_stdout(io.StringIO()))
            with self.assertRaises(KeyboardInterrupt):
                s.download_profiles(("mom",),True)
            self.assertEqual(s.download_state()["count"],1)
            s.download_profiles(("mom",),True)
            self.assertEqual(s.download_state()["count"],2)
            self.assertEqual(pages.call_count,2)
            self.assertEqual([c.args[0] for c in reads.call_args_list].count("/activities/1"),1)
            wait.assert_called_once()
            self.assertLessEqual(wait.call_args.args[0],903)

    def test_existing_journal_survives_a_daily_quota_pause_and_restarts(self):
        self.connect("mom",11)
        api = s.APIClient()
        select = s.select_profile
        row = dict(id=1,name="Test",start_date="2016-12-31T00:00:00Z",
                   total_photo_count=0,map={"summary_polyline":LINE})
        start = time.time()
        clock = [start]
        def quota(*args,**kwargs):
            api.meter.daily_exhausted = True
            raise s.ReadLimit("wait")
        def sleep(seconds):
            clock[0] += seconds
        with contextlib.ExitStack() as ctx:
            ctx.enter_context(contextlib.redirect_stdout(io.StringIO()))
            ctx.enter_context(patch.object(s,"select_profile",side_effect=lambda name:select(name,self.home)))
            ctx.enter_context(patch.object(s,"APIClient",return_value=api))
            ctx.enter_context(patch.object(s.time,"time",side_effect=lambda:clock[0]))
            wait = ctx.enter_context(patch.object(s.time,"sleep",side_effect=sleep))
            pages = ctx.enter_context(patch.object(api,"get",side_effect=[[row,dict(row,id=2)],[]]))
            with patch.object(api,"optional",side_effect=[{},KeyboardInterrupt()]):
                with self.assertRaises(KeyboardInterrupt):
                    s.download_profiles(("mom",),False)
            path = s.CACHE/"offline"/"1.route"
            original = path.read_bytes()
            clock[0] += 25*3600
            before = s.download_state()
            self.assertEqual(before["count"],1)
            with patch.object(api,"optional",side_effect=quota):
                with patch.object(s.time,"sleep",side_effect=KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        s.download_profiles(("mom",),True)
            with patch.object(api,"optional",side_effect=[s.ReadLimit("retry"),{}]) as fetch:
                s.download_profiles(("mom",),True)
            wait.assert_called_once()
            self.assertEqual([call.args[0] for call in fetch.call_args_list],["/activities/2"]*2)
            self.assertEqual(pages.call_count,2)
            state = s.download_state()
            self.assertEqual(state["at"],start)
            self.assertTrue(state["done"])
            self.assertEqual(state["count"],2)
            self.assertEqual(path.read_bytes(),original)

    def test_age_clock_and_profile_errors_never_erase_completed_or_in_progress_files(self):
        self.connect("dad",22)
        api = s.APIClient()
        job = s.JournalDownload(api)
        for name in ("42.route","pending.json.gz","page.json.gz","unrelated.txt"):
            s.write(job.folder/name,b"preserve this")
        def contents():
            return {p.name:p.read_bytes() for p in job.folder.iterdir()}
        expected = contents()
        for offset in (-3600,s.JOURNAL_WINDOW,s.JOURNAL_WINDOW+86400):
            with self.subTest(offset=offset), patch.object(s.time,"time",return_value=job.state["at"]+offset):
                s.expire()
                self.assertEqual(s.download_state()["at"],job.state["at"])
                with self.assertRaises(s.Problem):
                    job.step()
                with self.assertRaises(s.Problem):
                    s.JournalDownload(api)
                self.assertEqual(contents(),expected)
        for invalid in (s.encode(dict(job.state,profile="mom")),b"{bad-json",b"null"):
            s.write(job.session,invalid)
            before = contents()
            with self.assertRaises(s.Problem):
                s.JournalDownload(api)
            self.assertEqual(contents(),before)

    def test_auth_failures_and_reconnection_keep_downloads(self):
        self.connect("mom",11)
        api = s.APIClient()
        job = s.JournalDownload(api)
        path = job.folder/"1.route"
        s.write(path,b"saved clip and route")
        checkpoint = job.session.read_bytes()
        with patch.object(s,"request",side_effect=s.Status(400)), self.assertRaises(s.Problem):
            s.token(api.cfg,grant_type="refresh_token",refresh_token="fake")
        with patch.object(s,"request",side_effect=[s.Status(401),
                dict(access_token="reissued",refresh_token="fake",expires_at=time.time()+3600),
                s.Status(401)]), self.assertRaises(s.Problem):
            api.get("/athlete/activities")
        with patch.object(s.sys.stdin,"isatty",return_value=True), patch.object(s,"authorize",return_value="test"), \
                patch.object(s,"request",return_value=dict(athlete=dict(id=11),access_token="x",
                             refresh_token="y",expires_at=time.time()+3600)), contextlib.redirect_stdout(io.StringIO()):
            s.setup(False,app=("1","fake"))
            s.disconnect(True)
        with self.assertRaisesRegex(s.Problem,"different athlete"):
            self.connect("mom",22)
        self.assertEqual(path.read_bytes(),b"saved clip and route")
        self.assertEqual(job.session.read_bytes(),checkpoint)

    def test_date_range_with_authenticated_api_and_separate_photo_request(self):
        self.connect("dad",22)
        def upstream(address, **kw):
            if address.startswith(s.API):
                self.assertEqual(kw["auth"], "Bearer token-22")
                self.assertIsInstance(kw["meter"], s.ReadMeter)
                if "/athlete/activities?" in address:
                    if "page=2&" in address:
                        return []
                    self.assertIn("after=1704067199",address)
                    self.assertIn("before=1704672000",address)
                    return [dict(id=71, athlete=dict(id=22), name="Winter", sport_type="AlpineSki",
                                 start_date="2024-01-01T00:00:00Z",total_photo_count=2,start_latlng=[42,8.6])]
                if address == s.API + "/activities/71":
                    return {"description":"Powder day","map":{"polyline":LINE}}
                if "/activities/71/photos?" in address:
                    return [dict(activity_id=71,caption=c,urls={"1600":f"https://cdn.strava.com/{c}.jpg"})
                            for c in ("Morning","Summit")]
            self.assertEqual(kw, {"image":True})
            return PIC
        args = ["strava_sync.py","--profile","dad","view","--from","2024-01-01",
                "--to","2024-01-07","--title","Mammoth","--photos-only"]
        with patch.object(s.sys,"argv",args), patch.object(s,"request",side_effect=upstream):
            snap = s.pull(s.arguments(),reuse=True)
        self.assertEqual([p["title"] for p in snap["trips"][0]["media"]],["Morning","Summit"])
        self.assertIn("2 photos loaded of 2 listed",s.coverage(snap))
        page = s.private_page(snap)
        self.assertIn("John · Private activity journal",page.decode())
        self.assertIn("Susan · Private activity journal",s.private_page(dict(snap,profile="mom")).decode())
        self.assertIn(b"Powder day",page)
        self.assertNotIn(b"token-22",page)
        self.assertFalse(s.SNAP.exists())


if __name__ == "__main__":
    unittest.main()
