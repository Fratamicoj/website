"""Two monthly batches, with no live accounts or media."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts import family_library as library, fetch_recent as recent
from tests.test_library import gpx


class MonthlyTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.root = self.home / "TravelLibrary"
        library.init(self.root)

    def export(self, person, batch, title, stamp, extra=False):
        archive = self.root / "Exports" / person / "strava" / (batch + ".zip")
        shift = .00005 if person == "dad" else 0
        with ZipFile(archive, "w") as z:
            rows = ["Activity ID,Activity Date,Activity Name,Filename",
                    f"99,2027-01-05,{title},activities/99.gpx"]
            z.writestr("activities/99.gpx", gpx("2027-01-05", shift))
            if extra:
                rows.append("103,2027-02-09,February,activities/103.gpx")
                z.writestr("activities/103.gpx", gpx("2027-02-09", shift))
            z.writestr("activities.csv", "\n".join(rows)+"\n")
        os.utime(archive, (stamp, stamp))

    def test_overlapping_batches_use_newer_titles_and_keep_overrides(self):
        for who in ("mom", "dad"):
            self.export(who, "older", "Morning Ride", 1700000000)
        with redirect_stdout(StringIO()):
            self.assertEqual(len(library.refresh(self.root,stage="gps")), 1)
            self.export("mom", "newer", "Coast Ride", 1700200000, True)
            self.export("dad", "newer", "Bike ride", 1700200000, True)
            for _ in range(2):
                visits = library.refresh(self.root,stage="groups")
                self.assertEqual([len(v["tracks"]) for v in visits],[1,1])
                groups = library.refresh(self.root,stage="gps")
                self.assertEqual({t.title for t in groups[0]}, {"Coast Ride","Bike ride"})
                self.assertEqual(len((self.root/"Catalog/History.csv").read_text().splitlines()),5)
            self.export("mom", "late-copy", "Old title", 1700100000)
            self.assertEqual({t.title for t in library.refresh(self.root,stage="gps")[0]}, {"Coast Ride","Bike ride"})
            (self.root/"Trips.csv").write_text("file,title\n"+groups[0][0].file+",Family choice\n")
            self.assertIn("Family choice",[t.title for t in library.refresh(self.root,stage="gps")[0]])

    def test_recent_uses_both_profiles_and_only_lists(self):
        self.export("mom", "one", "My outing", 1700000000)
        with redirect_stdout(StringIO()):
            library.refresh(self.root,stage="gps")
        api = recent.journal
        select = api.select_profile
        before = api.PROFILE
        self.addCleanup(select,before)
        def choose(name):
            select(name,self.home)
        def connect(person, athlete):
            choose(person)
            api.ROOT.mkdir(parents=True,exist_ok=True)
            api.write(api.ACCOUNT,api.encode(dict(athlete_id=athlete,client_id=1,scope="activity:read")))
        connect("mom",1)
        connect("dad",2)
        requests=[]
        def listing(client, endpoint, **params):
            self.assertEqual(endpoint,"/athlete/activities")
            requests.append((api.PROFILE,params["page"],client.meter))
            self.assertEqual(params["before"]-params["after"],35*86400+1)
            if params["page"]>1:
                return []
            row = dict(id=99,start_latlng=[42,9],name="Private name")
            return [row,row,dict(row,id=103,private=True),dict(id=104)]
        out=StringIO()
        with patch.object(api,"select_profile",choose),patch.object(api.APIClient,"get",listing),redirect_stdout(out):
            self.assertEqual(recent.check(self.root,35),0)
            self.assertEqual([r[:2] for r in requests],[("mom",1),("mom",2),("dad",1),("dad",2)])
            self.assertIs(requests[0][2],requests[-1][2])
            self.assertIn("Susan · 1 recent GPS activities · 0 absent",out.getvalue())
            self.assertIn("John · 1 recent GPS activities · 1 absent",out.getvalue())
            self.assertNotIn("Private name",out.getvalue())
            api.ACCOUNT.unlink()
            with redirect_stderr(StringIO()):
                self.assertEqual(recent.check(self.root,35),1)
            self.assertFalse(api.CACHE.exists())
