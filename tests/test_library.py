"""Exercise local imports without needing a USB device, account, or network."""
import contextlib
import csv
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts import family_library as lib
from processing import garmin_watch as watch, heatmap
from processing.tracks import CRC_TABLE, read_fit


def gpx(day="2024-06-01", shift=0):
    pts = "".join(
        f'<trkpt lat="{42+i*.001+shift}" lon="9"><time>{day}T10:{i:02}:00Z</time></trkpt>'
        for i in range(11))
    return f'<gpx><trk><type>Cycling</type><trkseg>{pts}</trkseg></trk></gpx>'.encode()


def fit(seed=0, indoor=False, profile=None):
    # Standard definition for Record(timestamp, position_lat, position_long).
    body = struct.pack("<BBBHB",0x40,0,0,20,3) + bytes([253,4,134,0,4,133,1,4,133])
    if profile is not None:
        code, label = profile
        definition = struct.pack("<BBBHB",0x40,0,0,12,2) + bytes([0,1,0,3,16,7])
        body = definition + bytes([0,code]) + label.encode().ljust(16,b"\0") + body
    for i in range(10):
        lat = 0x7fffffff if indoor else 500000000+i*10000
        body += struct.pack("<BIii",0,1070000000+seed+i*60,lat,100000000)
    data = struct.pack("<BBHI4s",12,16,100,len(body),b".FIT")+body
    crc = 0
    for b in data:
        crc = (crc >> 8) ^ CRC_TABLE[(crc ^ b) & 255]
    return data + struct.pack("<H",crc)


class LibraryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"Library"
        lib.init(self.root)
        self.tracks = self.root/"Tracks"
        self.media = self.root/"Media"
        reader = patch.object(lib,"native",side_effect=lambda root,jobs:[{} for _ in jobs])
        reader.start()
        self.addCleanup(reader.stop)
        quiet = contextlib.redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__,None,None,None)

    def rows(self, filename):
        with (self.root/"Catalog"/filename).open(encoding="utf-8-sig",newline="") as f:
            return list(csv.DictReader(f))

    def test_checkout_seeds_the_watch_files_once_and_preserves_local_changes(self):
        repo=self.root.parent/"checkout"
        seed=repo/"data/garmin"
        seed.mkdir(parents=True)
        (seed/"one.fit").write_bytes(fit())
        with patch.object(lib,"HERE",repo):
            lib.connect_local_data(self.root)
            lib.connect_local_data(self.root)
            self.assertEqual((repo/"data/local").resolve(),self.root.resolve())
            copy,=lib.files(self.tracks)
            self.assertEqual(copy.read_bytes(),fit())
            copy.write_bytes(fit(150))
            with self.assertRaises(ValueError):
                lib.connect_local_data(self.root)
            self.assertEqual(copy.read_bytes(),fit(150))
            self.assertEqual((seed/"one.fit").read_bytes(),fit())

    def test_winter_profiles_and_conflicting_watches(self):
        for code, name, expected in [(12,"","Cross-country"),(13,"","Downhill"),
                                     (35,"","Snowshoe"),(0,"Snowshoe","Snowshoe")]:
            self.assertEqual(read_fit(fit(profile=(code,name)))[1],expected)
        (self.tracks/"A_snowshoe.fit").write_bytes(fit(profile=(12,"")))
        (self.tracks/"B.fit").write_bytes(fit(profile=(13,"")))
        lib.refresh(self.root)
        self.assertEqual({r["discipline"] for r in self.rows("Recordings.csv")},{"Cross-country","Downhill"})
        self.assertEqual([r["status"] for r in self.rows("Sources.csv")],["Mapped","Mapped"])
        reasons = [r["reason"] for r in self.rows("Review.csv")]
        self.assertTrue(any("check discipline" in r for r in reasons))
        self.assertTrue(any("Filename suggests" in r for r in reasons))
        (self.root/"Trips.csv").write_text("file,kind\nA_snowshoe.fit,Snowshoe\n")
        lib.refresh(self.root)
        self.assertEqual({r["discipline"] for r in self.rows("Recordings.csv")},{"Snowshoe","Downhill"})
        self.assertFalse(any("Filename suggests" in r["reason"] for r in self.rows("Review.csv")))

    def test_grid_laps_gaps_and_climbs(self):
        leg = [(0,i*.0002,i*3,i*4) for i in range(11)]
        uphill = heatmap.coverage([leg],(0,0),True)
        self.assertTrue(uphill["uphill"])
        self.assertFalse(uphill["cells"])
        regular = heatmap.coverage([leg],(0,0),False)
        self.assertEqual(regular["cells"],uphill["uphill"])
        self.assertEqual(regular,heatmap.coverage([leg,leg[::-1],leg],(0,0),True))
        for gap in [(0,.1,0,20),(0,.001,0,240)]:
            self.assertFalse(heatmap.coverage([[leg[0],gap]],(0,0),False)["cells"])

    def test_family_edition_and_unique_days(self):
        (self.root/"Places.csv").write_text(
            "place,latitude,longitude,radius_km,timezone,layout,winter_from,summer_from,gap_days\n"
            "Mountain,42,9,20,Europe/Paris,seasonal,11,5,4\n")
        ride=gpx("2025-12-20").replace(b"Cycling",b"AlpineSki")
        (self.tracks/"morning.gpx").write_bytes(ride)
        (self.tracks/"copy.gpx").write_bytes(ride)
        (self.tracks/"afternoon.gpx").write_bytes(ride.replace(b"T10:",b"T14:"))
        (self.tracks/"next.gpx").write_bytes(ride.replace(b"-20T",b"-21T"))
        trips=lib.refresh(self.root)
        row, = self.rows("SeasonSports.csv")
        self.assertEqual((row["sport"],row["outings"],row["days"]),("Downhill","3","2"))
        page=(self.root/"Preview.html").read_text()
        self.assertIn('id="goTrips" href="#adventures"',page)
        self.assertNotIn('World dots from',page)
        self.assertNotIn('id="showCredits"',page)
        self.assertIn('© OpenStreetMap</a> · <a href="https://openmaptiles.org/"',page)
        embedded=json.JSONDecoder().raw_decode(page.split("frame.srcdoc=",1)[1])[0]
        index=json.loads(embedded.split('id="feed" type="application/json">')[1].split('</script>')[0])
        visit=index[0][0]
        self.assertEqual(visit["url"],"Preview.html#trip/"+trips[0]["id"])
        self.assertEqual(len(visit["heat"]),3)
        self.assertTrue(all(row["cells"] for row in visit["heat"]))
        self.assertEqual(len({row["day"] for row in visit["heat"]}),2)
        self.assertEqual(trips,lib.refresh(self.root))
        self.assertEqual(page,(self.root/"Preview.html").read_text())

    def test_public_site_is_explicit_and_maps_only(self):
        site=self.root.parent/"index.html"
        site.write_text("existing homepage")
        with patch.object(lib, "HERE", site.parent):
            with self.assertRaisesRegex(ValueError,"No mapped trips"):
                lib.refresh(self.root, prepare_site=True)
            (self.tracks/"outing.gpx").write_bytes(gpx("2025-12-20"))
            lib.refresh(self.root)
            self.assertEqual(site.read_text(),"existing homepage")
            source=self.root/"Media"/"private.jpg"
            source.write_bytes(b"test fixture")
            photo=(source.name,source,source,False,{"caption":"Private caption","track":"outing.gpx","at":0.5,
                "latitude":"42.005","longitude":"9","takenat":"2025-12-20T10:05:00Z"})
            with patch.object(lib,"get_media",return_value=[photo]):
                lib.refresh(self.root,prepare_site=True)
            def feed(path):
                return json.loads(path.read_text().split('id="tripFeed" type="application/json">')[1].split('</script>')[0])
            preview=feed(self.root/"Preview.html")[0]
            public=feed(site)[0]
            self.assertTrue(preview["media"])
            shot=preview["media"][0]
            self.assertEqual((shot["caption"],shot["lat"],shot["lon"]),("Private caption",42.005,9))
            self.assertEqual(shot["time"],lib.when("2025-12-20T10:05:00Z")*1000)
            self.assertEqual(public["media"],[])
            self.assertTrue(preview["tracks"][0][0][3])
            self.assertTrue(all(p[3] is None for leg in public["tracks"] for p in leg))
            self.assertEqual(public["tracks"][0][0][:3],preview["tracks"][0][0][:3])
            for term in ("Private caption","private.jpg","Private preview","Preview.html#trip/"):
                self.assertFalse(term in site.read_text(),term)
            self.assertTrue("index.html#trip/" in site.read_text())

    def test_returning_to_named_destination(self):
        (self.tracks/"first.gpx").write_bytes(gpx())
        (self.tracks/"next.gpx").write_bytes(gpx(day="2025-06-02"))
        rules = self.root/"Adventures.csv"
        rules.write_text(rules.read_text()+
             "Island,2024-06-01,2024-06-02,42,9,20,trip,West,The Coast\n"
             "Island,2025-06-01,2025-06-02,42,9,20,trip,West,The Coast\n")
        visits=lib.refresh(self.root)
        self.assertEqual([t["destination"] for t in visits],["The Coast","The Coast"])
        self.assertEqual([t["title"] for t in visits],["Island","Island"])
        self.assertNotEqual(visits[0]["id"],visits[1]["id"])
        self.assertEqual([t["date"] for t in visits],["2025-06-02","2024-06-01"])

    def test_shared_trip_and_repeat(self):
        (self.tracks/"mom.gpx").write_bytes(gpx())
        (self.tracks/"dad.gpx").write_bytes(gpx(shift=.00005))
        (self.tracks/"next.gpx").write_bytes(gpx(day="2024-06-02"))
        (self.tracks/"return.gpx").write_bytes(gpx(day="2025-06-02"))
        for i in range(3):
            name = f"c{i}.webp"
            (self.media/name).write_bytes((lib.HERE/"src/media"/name).read_bytes())
        (self.root/"Captions.csv").write_text(
            "file,caption,track,taken_at,latitude,longitude,at\n"
            "c0.webp,Lake,,2024-06-01T10:05:00Z,,,\n"
            "c1.webp,Lunch,mom.gpx,,,,\n"
            "c2.webp,Uncertain,,,42.005,9,\n")
        trips = lib.refresh(self.root)
        self.assertEqual(trips,lib.refresh(self.root))
        self.assertEqual([len(t["tracks"]) for t in trips],[1,2])
        self.assertEqual(len(self.rows("Recordings.csv")),4)
        self.assertEqual(len(self.rows("GpsGroups.csv")),1)
        self.assertEqual((self.tracks/"mom.gpx").read_bytes(),gpx())
        self.assertEqual((self.tracks/"dad.gpx").read_bytes(),gpx(shift=.00005))
        photos = {m["title"]:m for m in trips[1]["media"]}
        self.assertEqual(set(photos),{"Lake","Lunch"})
        self.assertAlmostEqual(photos["Lake"]["at"],.25,places=4)
        self.assertIsNone(photos["Lunch"]["at"])
        self.assertEqual(photos["Lunch"]["routeIndex"],0)
        self.assertTrue(any("Several possible" in r["reason"] for r in self.rows("Review.csv")))
        (self.root/"Trips.csv").write_text("file,separate\nmom.gpx,yes\n")
        self.assertEqual(sum(len(t["tracks"]) for t in lib.refresh(self.root)),4)

    def test_summary_and_gps_are_independent(self):
        p = self.tracks/"Activities.csv"
        p.write_text("Activity Type,Date,Title,Distance,Time\n"
                     "Cycling,2024-06-01 12:00:00,Corte Cycling,1.11,00:10:00\n"
                     "Cycling,2024-06-02 12:00:00,Corte Cycling,1.11,00:10:00\n")
        (self.tracks/"Activities (1).csv").write_bytes(p.read_bytes())
        self.assertEqual(lib.refresh(self.root),[])
        self.assertFalse("Journal.html" in (self.root/"Preview.html").read_text())
        self.assertEqual(len(self.rows("History.csv")),2)
        self.assertEqual(len(self.rows("DateGroups.csv")),1)
        (self.tracks/"one.gpx").write_bytes(gpx())
        self.assertEqual(lib.refresh(self.root)[0]["title"],"Corte Cycling")
        self.assertEqual([r["file"] for r in self.rows("Crosswalk.csv")],["one.gpx",""])

    def test_nested_zip(self):
        child = io.BytesIO()
        with zipfile.ZipFile(child,"w") as z:
            z.writestr("2024/one.fit",fit())
            z.writestr("../ignore.fit",fit(123))
        with zipfile.ZipFile(self.root/"Exports/original.zip","w") as z:
            z.writestr("DI_CONNECT/DI-Connect-Fitness-Uploaded-Files/files.zip",child.getvalue())
            z.writestr("DI_CONNECT/Wellness/ignore.fit",fit(456))
        self.assertEqual(len(lib.refresh(self.root)),1)
        self.assertEqual(len(lib.refresh(self.root)),1)
        self.assertEqual([p.name for p in lib.files(self.tracks)],["one.fit"])

    def test_two_people_two_services_same_filenames(self):
        # Both athletes' exports can contain the same generic track and camera names.
        for owner,day in (("mom","2024-06-01"),("dad","2024-06-02")):
            folder=self.root/"Exports"/owner/"strava"
            with zipfile.ZipFile(folder/"export.zip","w") as archive:
                archive.writestr("activities/ride.gpx",gpx(day))
                archive.writestr("media/camera.jpg",owner.encode())
                archive.writestr("activities.csv","Activity ID,Filename,Media\n1,activities/ride.gpx,media/camera.jpg\n")
                archive.writestr("media.csv","Filename,Activity ID,Caption\nmedia/camera.jpg,1,"+owner+" photo\n")
            (self.tracks/owner/"garmin"/"ride.gpx").write_bytes(gpx(day))
        def record(jobs,values):
            return [{} for _ in values]
        groups=lib.refresh(self.root,stage="gps")
        self.assertEqual(len(groups),2)
        self.assertTrue(all(len(g)==2 for g in groups))
        self.assertEqual({(row["person"],row["source"]) for row in self.rows("GPS.csv")},
                         {("mom","strava"),("mom","garmin"),("dad","strava"),("dad","garmin")})
        self.assertFalse((self.root/"Preview.html").exists())
        lib.refresh(self.root,stage="groups")
        self.assertTrue(self.rows("Visits.csv"))
        self.assertFalse((self.root/"Preview.html").exists())
        with patch.object(lib,"native",side_effect=record):
            trips=lib.refresh(self.root,stage="photos")
        self.assertEqual({m["title"] for t in trips for m in t["media"]},{"mom photo","dad photo"})
        for row in self.rows("PhotoMatches.csv"):
            self.assertIn(row["caption"].split()[0],row["track"])

    def test_location_map_is_replaced_by_matching_real_track(self):
        rules=self.root/"Adventures.csv"
        rules.write_text(rules.read_text()+"Coast,2024-06-01,2024-06-02,42,9,100,trip,Island,,42.1 9.2\n")
        (self.tracks/"earlier.gpx").write_bytes(gpx("2022-01-01"))
        def pins():
            page=(self.root/"Preview.html").read_text()
            return json.loads(page.split('id="mapFeed" type="application/json">')[1].split('</script>')[0])
        lib.refresh(self.root)
        pin,=pins()
        self.assertEqual(pin["region"],"Island")
        self.assertEqual(pin["pin"],[42.1,9.2])
        self.assertNotIn("tracks",pin)
        (self.tracks/"later.gpx").write_bytes(gpx())
        self.assertEqual(lib.refresh(self.root)[0]["id"],pin["id"])
        self.assertEqual(pins(),[])

    def test_mammoth_day_trips_share_a_season_without_absorbing_a_through_trip(self):
        places=self.root/"Places.csv"
        places.write_text(places.read_text()+"Mammoth Lakes,37.65,-118.98,32,America/Los_Angeles,seasonal,11,5,4\n")
        rules=self.root/"Adventures.csv"
        rules.write_text(rules.read_text()+
            "Mono Lake,2024-06-02,2024-06-02,38,-119.1,35,note,California,,38 -119.1\n"
            "Mono County,2024-06-03,2024-06-03,38.26,-119.23,45,note,California,,38.3 -119.2\n"
            "Bishop area,2024-06-04,2024-06-04,37.36,-118.46,45,note,California,,37.4 -118.5\n"
            "Eastern Sierra,2020-10-12,2020-10-12,38.26,-119.23,45,note,California,,38.3 -119.2\n"
            "Sierra crossing,2024-06-06,2024-06-06,37.36,-118.4,60,trip,California,,37.4 -118.4\n"
            "Yosemite,2024-06-07,2024-06-07,37.74,-119.59,20,trip,California,,37.7 -119.6\n"
            "Lake Tahoe,2024-06-08,2024-06-08,39,-120,60,trip,California,,39 -120\n")
        for day,(lat,lon) in enumerate([(37.65,-118.98),(38,-119.1),(38.04,-119.24),
                                        (37.41,-118.76),(37.36,-118.4),(37.36,-118.4),(37.74,-119.59)],1):
            track=gpx(f"2024-06-{day:02}",lat-42).replace(b'lon="9"',f'lon="{lon}"'.encode())
            (self.tracks/f"{day}.gpx").write_bytes(track)
        trips=lib.refresh(self.root)
        self.assertEqual([(t["title"],len(t["tracks"])) for t in trips],
                         [("Yosemite",1),("Sierra crossing",1),("Mammoth Lakes",5)])
        self.assertTrue(trips[-1]["seasonal"])
        page=(self.root/"Preview.html").read_text()
        pins=json.loads(page.split('id="mapFeed" type="application/json">')[1].split('</script>')[0])
        self.assertEqual([p["title"] for p in pins],["Lake Tahoe"])

    def test_san_diego_evening_and_southwest_stop_keep_the_right_trip(self):
        places=self.root/"Places.csv"
        places.write_text(places.read_text()+"San Diego,32.8,-117.13,55,America/Los_Angeles,seasonal,11,5,3\n")
        rules=self.root/"Adventures.csv"
        rules.write_text(rules.read_text()+
            "Dana Point,2024-03-01,2024-03-01,33.46,-117.7,15,trip,California,,33.5 -117.7\n"
            "The Southwest,2020-10-30,2020-11-14,32,-106,100,trip,Texas,,32 -106\n"
            "Kingsland,2020-11-07,2020-11-07,30.66,-98.44,25,note,Texas,,30.7 -98.4\n"
            "Sonoma,2025-01-15,2025-01-15,38.3,-122.5,20,trip,California,,38.3 -122.5\n")
        for day,lat,lon in [("2024-03-02",33.46,-117.7),("2020-11-07",30.66,-98.44),("2020-11-04",32,-106)]:
            path=gpx(day,lat-42).replace(b'lon="9"',f'lon="{lon}"'.encode())
            (self.tracks/f"{day}.gpx").write_bytes(path.replace(b"T10:",b"T01:") if day=="2024-03-02" else path)
        trips=lib.refresh(self.root)
        self.assertEqual([(t["title"],len(t["tracks"])) for t in trips],[("San Diego",1),("Hiking the Southwest",2)])
        self.assertEqual(trips[0]["date"],"2024-03-01")
        page=(self.root/"Preview.html").read_text()
        pin,=json.loads(page.split('id="mapFeed" type="application/json">')[1].split('</script>')[0])
        self.assertEqual((pin["title"],pin["destination"]),("Sonoma","Napa & Sonoma"))

    def test_watch_limit_and_repeat(self):
        items = [("a.fit",fit(indoor=True)), ("bad.fit",b"truncated"), ("first.fit",fit()),
                 ("another.fit",fit()), ("second.fit",fit(86400)), ("third.fit",fit(172800))]
        for _ in range(2):
            self.assertEqual(watch.copy_gps(self.root,items,2),2)
        self.assertEqual(sorted(p.name for p in lib.files(self.tracks)),["first.fit","second.fit"])
        lib.refresh(self.root)
        self.assertEqual(len(self.rows("Recordings.csv")),2)

    def test_mtp_activity_folder_only(self):
        def info(name,folder=True):
            data = bytearray(52)
            struct.pack_into("<H",data,4,0x3001 if folder else 0x3000)
            return data+bytes([len(name)+1])+(name+"\0").encode("utf-16le")
        def listing(*handles):
            return struct.pack("<"+"I"*(len(handles)+1),len(handles),*handles)
        answers = {(watch.OPEN,1):None,(watch.STORES,):listing(1),
                   (watch.HANDLES,1,0,0xffffffff):listing(2,3),
                   (watch.INFO,2):info("GARMIN"),(watch.INFO,3):info("Music"),
                   (watch.HANDLES,1,0,2):listing(4,5),
                   (watch.INFO,4):info("Activity"),(watch.INFO,5):info("Monitoring"),
                   (watch.HANDLES,1,0,4):listing(6,7),
                   (watch.INFO,6):info("one.fit",False),(watch.INFO,7):info("ignore.xml",False),
                   (watch.READ,6):fit(), (watch.CLOSE,):None}
        pending = []
        def transfer(data=None):
            if data is None:
                return pending.pop(0)
            size,kind,op,tx = struct.unpack_from("<IHHI",data)
            self.assertEqual(kind,1)
            self.assertEqual(size,len(data))
            args = struct.unpack("<"+"I"*((size-12)//4),data[12:])
            payload = answers.pop((op,*args))
            if payload:
                pending.extend([struct.pack("<IHHI",12+len(payload),2,op,tx),payload,b""])
            pending.append(struct.pack("<IHHI",12,3,0x2001,tx))
        reader = watch.Reader(transfer)
        reader.request(watch.OPEN,1)
        self.assertEqual(list(reader.activities()),[("one.fit",fit())])
        reader.request(watch.CLOSE)
        self.assertEqual(answers,{})
        with self.assertRaises(ValueError):
            reader.request(0x100b,6)

    def test_season_year_reimport_and_mixed_sports(self):
        (self.root/"Places.csv").write_text(
            "place,latitude,longitude,radius_km,timezone,layout,winter_from,summer_from,gap_days\n"
            "Mountain,42,9,20,Europe/Paris,seasonal,11,5,4\n")
        for date in ["2025-12-31","2026-01-01","2026-07-20","2026-12-08"]:
            track=gpx(date)
            if date=="2026-01-01":
                track=track.replace(b"Cycling",b"Skiing")
            (self.tracks/f"{date}.gpx").write_bytes(track)
        trips=lib.refresh(self.root)
        self.assertEqual([a["kind"] for a in trips],["Cycling","Cycling","Mixed"])
        self.assertEqual(trips[-1]["routeKinds"],["Cycling","Skiing"])
        self.assertEqual([(r["season"],r["year"],r["outings"]) for r in self.rows("Visits.csv")],
                         [("Winter","2026–27","1"),("Summer","2026","1"),("Winter","2025–26","2")])
        folder=self.tracks/"another source"
        folder.mkdir()
        (folder/"copy.gpx").write_bytes(gpx("2025-12-31"))
        self.assertEqual(trips,lib.refresh(self.root))
        self.assertEqual(sum(r["status"]=="Shared route" for r in self.rows("Sources.csv")),1)

    def test_multi_stop_and_overrides(self):
        (self.root/"Places.csv").write_text(
            "place,latitude,longitude,radius_km,timezone,layout\n"
            "Town A,42,9,20,Europe/Paris,trip\nTown B,46,9,20,Europe/Rome,trip\n")
        (self.root/"Journeys.csv").write_text(
            "trip,from,through,places\nCrossing,2024-06-01,2024-06-12,Town A | Town B\n")
        (self.tracks/"a.gpx").write_bytes(gpx())
        (self.tracks/"b.gpx").write_bytes(gpx("2024-06-09",4))
        (self.tracks/"return.gpx").write_bytes(gpx("2024-09-01",4))
        trips=lib.refresh(self.root)
        self.assertEqual([a["title"] for a in trips],["Town B","Crossing"])
        self.assertEqual(len(trips[1]["tracks"]),2)
        (self.root/"Trips.csv").write_text("file,trip\nb.gpx,A separate stop\n")
        self.assertEqual([a["title"] for a in lib.refresh(self.root)],["Town B","A separate stop","Crossing"])

    def test_short_trace_and_no_gps(self):
        (self.tracks/"indoor.fit").write_bytes(fit(indoor=True))
        (self.tracks/"short.gpx").write_text(
            '<gpx><trk><trkseg><trkpt lat="42" lon="9"/><trkpt lat="42.00001" lon="9"/></trkseg></trk></gpx>')
        self.assertEqual(lib.refresh(self.root),[])
        self.assertEqual([r["status"] for r in self.rows("Sources.csv")],["No GPS path","Review"])
        self.assertEqual(len(self.rows("Review.csv")),1)
        (self.root/"Trips.csv").write_text("file,trip\nshort.gpx,First steps\n")
        self.assertEqual(len(lib.refresh(self.root)),1)


    def test_project_guide_updates_only_the_default_library(self):
        notes = self.root.parent/"PROJECT.md"
        start = "Personal introduction\n<!-- family-summary:start -->"
        end = "<!-- family-summary:end -->\nPersonal decisions\n"
        notes.write_text(start+"\nOld numbers\n"+end)
        (self.root/"Places.csv").write_text(
            "place,latitude,longitude,radius_km,timezone,layout,winter_from,summer_from,gap_days\n"
            "Peak | Lake,42,9,20,Europe/Paris,seasonal,11,5,4\n")
        (self.tracks/"a.gpx").write_bytes(gpx("2025-12-31"))
        (self.tracks/"b.gpx").write_bytes(gpx("2026-01-01"))
        with patch.object(lib, "HERE", notes.parent):
            lib.refresh(self.root)
            self.assertIn("Old numbers",notes.read_text())
            with patch.object(lib, "DEFAULT", self.root):
                lib.refresh(self.root)
                first=notes.read_text()
                self.assertTrue(first.startswith(start))
                self.assertTrue(first.endswith(end))
                self.assertNotIn("Old numbers",first)
                self.assertIn(r"| Peak \| Lake | Winter | 2025–26 | 1 | 2 |",first)
                self.assertIn(r"| Peak \| Lake | Cycling | 2 | 2 |",first)
                self.assertNotIn("a.gpx",first)
                (self.tracks/"c.gpx").write_bytes(gpx("2026-07-01"))
                lib.refresh(self.root)
                second=notes.read_text()
                self.assertIn("3 mapped outings",second)
                self.assertIn("Summer & fall | 2026 | 1 | 1",second)
                with patch.object(lib.project_notes,"write") as write_notes:
                    lib.refresh(self.root)
                    write_notes.assert_not_called()

    def test_guide_marker_error_keeps_manual_edits(self):
        notes=self.root.parent/"PROJECT.md"
        for original in ("Notes\n","<!-- family-summary:end -->\n<!-- family-summary:start -->\n"):
            notes.write_text(original)
            with self.assertRaises(ValueError):
                lib.project_notes.update(notes,self.root/"Catalog")
            self.assertEqual(notes.read_text(),original)


    def test_many_years_gps(self):
        import datetime
        start=datetime.date(2011,1,1)
        for i in range(100):
            day=start+datetime.timedelta(days=260*(i//5)+i%5)
            (self.tracks/f"{i}.gpx").write_bytes(gpx(day.isoformat(),(i//5)*.6))
        trips = lib.refresh(self.root)
        self.assertEqual(len(trips),20)
        self.assertTrue(all(len(t["tracks"])==5 for t in trips))
        self.assertEqual(len(self.rows("Recordings.csv")),100)


if __name__=="__main__":
    unittest.main()
