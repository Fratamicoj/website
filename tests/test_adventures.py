"""Local fixtures only. No athlete accounts, network, or family data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from dataclasses import replace
import datetime as dt
import csv
import gzip
import json

from scripts import adventure_preview as preview
from processing import adventures as a, cluster
from scripts import family_library, local_site


class AdventureTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        family_library.init(self.root)
        self.people = [(p,self.root/p) for p in ("mom","dad")]
        for _,folder in self.people:
            folder.mkdir()
        self.plans = self.root/"Adventures.csv"
        self.plans.write_text(self.plans.read_text()+
            "Island,2024-07-18,2024-07-25,42,9,90,feature,West\n"
            "Mainland,2024-07-18,2024-07-25,44,7,90,trip,East\n")

    def save(self,who,index,day=22,lat=42,reverse=False,sport="Ride",name="Local"):
        f = self.people[who][1]/(str(index)+".route")
        pts = [[lat,9,None,None],[lat+.01,9.01,None,None],[lat+.015,9.02,None,None]]
        if reverse:
            pts.reverse()
        entry = dict(id=str(index),sport=sport,loaded=1,name=name,description="Note",date=f"2024-07-{day}")
        shot = dict(caption="Lunch",src="data:image/jpeg;base64,YWJj",lat=lat,lon=9)
        trip = dict(tracks=[pts],routeNames=["Local"],media=[shot])
        f.write_bytes(gzip.compress(json.dumps(dict(entries=[entry],trips=[trip]),
                                               separators=(",",":")).encode()))
        return f

    def test_ski_recorded_as_ride_keeps_both_titles_and_old_album_slot(self):
        rules = self.root/"Places.csv"
        rules.write_text(rules.read_text()+"Peak,42,9,30,Europe/Paris,seasonal,5,11,3\n")
        self.save(0,1,name="Good day for skiing!")
        self.save(1,2,sport="AlpineSki",name="Morning activity")
        self.save(1,3,sport="NordicSki",day=23)
        self.save(0,4,sport="Hike",day=24)
        feed,albums,_,stats = a.catalog(self.root,self.people)
        self.assertEqual(stats["paired"],1)
        parts = feed[0]["summary"]["parts"]
        self.assertEqual([p["sport"] for p in parts],["Hiking","Downhill","Cross-country"])
        self.assertEqual(parts[1]["aliases"],[{"id":"c0-3","sport":"Cycling"}])
        self.assertNotIn("c0-3",albums)
        ski = preview.album(albums[parts[1]["id"]])
        self.assertEqual(ski["routeKinds"],["Downhill"])
        self.assertEqual({m["activityTitle"] for m in ski["media"]},{"Good day for skiing!","Morning activity"})

    def test_ski_title_needs_independent_same_day_slope_evidence(self):
        self.save(0,1,name="Morning ski")
        self.save(1,2,sport="AlpineSki")
        self.save(0,3,name="Après ski bike ride")
        self.save(0,4,name="Road to ski area",lat=42.1)
        self.save(0,5,name="Ride")
        self.save(0,6,name="Ski runs",day=23)
        self.save(0,7,name="Morning spring ski",day=24)
        self.save(0,8,sport="AlpineSki",day=24)
        _,_,rows,_ = a.catalog(self.root,self.people)
        corrected = [r.name for r in rows if r.previous_kind]
        self.assertEqual(corrected,["Morning ski"])
        self.assertEqual(sum(r.kind=="Cycling" for r in rows),5)

    def test_review_applies_before_tags_and_pairing_and_keeps_originals(self):
        path = self.save(0,1,sport="Ride",name="Walk after patrol")
        original = path.read_bytes()
        self.save(1,2,sport="Walk",name="Evening walk")
        self.save(0,3,sport="Ride",name="Walk after patrol",day=23)
        self.save(1,4,sport="Ride",day=24)
        review = self.root/"review.csv"
        review.write_text("date,person,recording_id,recorded_sport,reviewed_sport\n"
                          "2024-07-22,Susan,1,Ride,Walk\n"
                          "2024-07-23,Susan,3,Ride,\n"
                          "2024-07-24,John,4,Run,Hike\n")
        _,albums,rows,stats = a.catalog(self.root,self.people,review_path=review)
        self.assertEqual((stats["reviewed"],stats["paired"]),(1,1))
        self.assertNotIn("patrol",rows[0].tags)
        self.assertIn("patrol",rows[2].tags)
        album = preview.album(albums["c0"])
        self.assertEqual(album["routeKinds"],["Hiking","Cycling","Cycling"])
        self.assertEqual([m["routeIndex"] for m in album["media"]],[0,0,1,2])
        self.assertEqual(path.read_bytes(),original)

    def test_new_seasonal_sport_keeps_old_slots_and_ambiguous_redirects_out(self):
        rules = self.root/"Places.csv"
        rules.write_text(rules.read_text()+"Peak,42,9,30,Europe/Paris,seasonal,5,11,3\n")
        self.save(0,1,sport="Workout")
        self.save(0,2,sport="Workout",day=23)
        self.save(1,3,sport="Ride",day=24)
        review = self.root/"review.csv"
        review.write_text("date,person,recording_id,recorded_sport,reviewed_sport\n"
                          "2024-07-22,Susan,1,Workout,Snowshoe\n"
                          "2024-07-23,Susan,2,Workout,NordicSki\n")
        feed,albums,_,_ = a.catalog(self.root,self.people,review_path=review)
        parts = feed[0]["summary"]["parts"]
        self.assertEqual([(p["sport"],p["id"]) for p in parts],
                         [("Snowshoe","c0-2"),("Cross-country","c0-3"),("Cycling","c0-1")])
        self.assertNotIn("c0-0",albums)
        self.assertFalse(any("aliases" in p for p in parts))

    def test_shared_decisions_work_without_the_private_review(self):
        self.save(0,1,sport="Ride")
        self.save(0,2,sport="Ride")
        data = self.root/"data"
        data.mkdir()
        (data/"stories.json").write_text("{}")
        review = data/"activity-corrections.csv"
        review.write_text("date,person,recording_key,recorded_sport,reviewed_sport\n"
                          f"2024-07-22,Susan,{a.recording_key('1')},Ride,Walk\n")
        with patch.object(a,"LIBRARY",self.root), patch.object(a,"SRC",self.root/"src"):
            _,_,rows,stats = a.catalog(self.root,self.people)
        self.assertEqual(stats["reviewed"],1)
        self.assertEqual([r.kind for r in rows],["Hiking","Cycling"])

    def test_review_does_not_silently_drop_media_or_accept_typos(self):
        self.save(0,1)
        review = self.root/"review.csv"
        header = "date,person,recording_id,recorded_sport,reviewed_sport\n"
        for value in ("Elliptical","Snowshe","Walk\n2024-07-22,Susan,1,Ride,Hike"):
            review.write_text(header+"2024-07-22,Susan,1,Ride,"+value+"\n")
            with self.assertRaises(ValueError):
                a.catalog(self.root,self.people,review_path=review)

    def test_ordered_rules_and_regrouping(self):
        plans = list(cluster.adventures(self.root))
        day = dt.date(2024,7,18)
        self.assertEqual(cluster.adventure(day,(42,9),plans)["title"],"Island")
        self.assertEqual(cluster.adventure(day,(44,7),plans)["title"],"Mainland")
        self.assertIsNone(cluster.adventure(day,(44,15),plans))
        self.assertIsNone(cluster.adventure(day-dt.timedelta(days=1),(42,9),plans))
        self.save(0,1)
        self.save(1,2,23)
        self.assertEqual(len(a.catalog(self.root,self.people)[0]),1)
        self.plans.write_text(self.plans.read_text().replace("Island,2024-07-18","Renamed,2024-07-23")+
                             "First day,2024-07-22,2024-07-22,42,9,90,trip,West\n")
        self.assertEqual([c["title"] for c in a.catalog(self.root,self.people)[0]],["Renamed","First day"])

    def test_both_albums_one_route(self):
        first = self.save(0,1)
        second = self.save(1,2,lat=42.00001)
        originals = first.read_bytes(),second.read_bytes()
        self.save(1,3,day=23)
        self.save(1,4,sport="VirtualRide")
        (first.parent/"bad.route").write_bytes(b"invalid")
        feed,albums,rows,warnings = a.catalog(self.root,self.people)
        self.assertEqual(warnings["excluded"],1)
        self.assertEqual(warnings["unreadable"],1)
        self.assertEqual(feed[0]["summary"]["routes"],2)
        self.assertEqual(feed[0]["summary"]["photos"],3)
        trip = preview.album(albums[feed[0]["id"]])
        self.assertEqual([m["routeIndex"] for m in trip["media"]],[0,0,1])
        self.assertTrue(all(m["title"]=="Lunch" and m["src"].startswith("media/") for m in trip["media"]))
        self.assertEqual(preview.resource(rows[0],None),("image/jpeg",b"abc"))
        self.assertEqual(originals,(first.read_bytes(),second.read_bytes()))

    def test_local_site_uses_separate_album_data_and_one_copy_per_photo(self):
        first = self.save(0,1)
        other = self.save(1,2,lat=42.00001)
        originals = first.read_bytes(),other.read_bytes()
        self.save(1,3,day=23)
        feed,albums,rows,_ = a.catalog(self.root,self.people)
        site = self.root/"development"
        def read(file,kind):
            script = file.read_text()
            self.assertTrue(script.startswith("document.currentScript."+kind+"="))
            self.assertNotIn("base64",script)
            return json.loads(script.split("=",1)[1].rstrip(";\n"))
        with patch.object(local_site,"cover_scores",side_effect=lambda _,src:{s:1 for s in src}):
            local_site.build(feed,albums,rows,4102444800,lambda:True,site)
            manifest = read(site/"library.js","library")
            self.assertEqual(manifest["expires"],4102444800000)
            card = manifest["feed"][0]
            self.assertEqual(card["summary"]["routes"],2)
            with (site/"adventure-summary.csv").open(encoding="utf-8-sig",newline="") as f:
                [summary] = csv.DictReader(f)
            self.assertEqual((summary["Adventure"],summary["Routes"],summary["Photos"]),("Island","2","3"))
            self.assertNotIn("media",card)
            self.assertEqual(len(list((site/"media").glob("*.jpg"))),1)
            name = manifest["albums"][card["id"]].removeprefix(local_site.PREFIX)
            trip = read(site/name,"album")
            self.assertEqual([m["routeIndex"] for m in trip["media"]],[0,0,1])
            self.assertEqual(trip["cover"],card["cover"])
            self.assertTrue(all(m["title"]=="Lunch" and m["src"]==card["cover"] for m in trip["media"]))
            self.assertEqual((site/card["cover"].removeprefix(local_site.PREFIX)).read_bytes(),b"abc")
            with self.assertRaises(ValueError):
                local_site.build(feed,albums,rows,4102444800,lambda:False,site)
            self.assertEqual(read(site/"library.js","library"),manifest)
            self.assertEqual((first.read_bytes(),other.read_bytes()),originals)

    def test_shared_route_retains_both_original_posts(self):
        self.save(0,1)
        self.save(1,2)
        feed,albums,rows,_ = a.catalog(self.root,self.people)
        first,second=rows
        first.name,second.name="Strava lost the first mile","A ride with friends"
        first.note,second.note="Trail\nStravated","Sunshine"
        item=preview.album(albums[feed[0]["id"]],read=lambda r:dict(
            tracks=[r.points],media=[dict(caption="Dad's bike" if r is first else "",
                title=r.name,lat=42,lon=9,time=12345,source="provider notice")]))
        self.assertEqual(item["notes"],["Trail\nStravated\n\nSunshine"])
        self.assertEqual(item["routeNames"],["Jul 22 · "+first.name+" / "+second.name])
        self.assertEqual([m["activityTitle"] for m in item["media"]],[first.name,second.name])
        self.assertEqual([m["caption"] for m in item["media"]],["Dad's bike",""])
        self.assertEqual([m["title"] for m in item["media"]],["Dad's bike",second.name])
        self.assertTrue(all("source" not in m and m["time"]==12345 for m in item["media"]))

    def test_saved_cover_survives_backfill_only_for_a_recurring_place(self):
        self.save(0,1)
        feed,albums,rows,_ = a.catalog(self.root,self.people)
        scores={"chosen.jpg":1,"other.jpg":2}
        def choose():
            local_site.covers(feed,albums,{rows[0].number:list(scores)},scores,{"Island / 2025-01-01":"chosen"})
            return feed[0]["cover"]
        self.assertEqual(choose(),"other.jpg")
        feed[0]["summary"]["section"]="place"
        self.assertEqual(choose(),"chosen.jpg")

    def test_destination_keeps_same_title_visits_separate(self):
        self.save(0,1,day=22)
        self.save(1,2,day=28)
        self.plans.write_text(self.plans.read_text().replace("feature,West","feature,West,Coast")+
                              "Island,2024-07-28,2024-07-29,42,9,90,note,West,Coast\n")
        feed,albums,_,_ = a.catalog(self.root,self.people)
        self.assertEqual([t["destination"] for t in feed],["Coast","Coast"])
        self.assertEqual([t["summary"]["section"] for t in feed],["note","feature"])
        self.assertEqual(len(albums),2)
        # Before the optional destination field, a shared title meant one album.
        self.plans.write_text(self.plans.read_text().replace(",Coast","").replace(",destination",""))
        self.assertEqual(len(a.catalog(self.root,self.people)[0]),1)

    def test_long_ride_with_an_offset_start(self):
        for who,offset in enumerate([0,.004]):
            f=self.save(who,who)
            value=json.loads(gzip.decompress(f.read_bytes()))
            value["trips"][0]["tracks"]=[[[42+offset,9],[42.5,9],[43,9]]]
            f.write_bytes(gzip.compress(json.dumps(value,separators=(",",":")).encode()))
        feed,_,rows,_ = a.catalog(self.root,self.people)
        self.assertFalse(a.same_ride(*rows))
        self.assertEqual(feed[0]["summary"]["routes"],1)
        self.assertEqual(feed[0]["summary"]["photos"],2)
        self.assertFalse(a.follows(rows[0].points,[[42,9],[42.5,9.1],[43,9]],True))
        self.save(1,3)
        self.assertEqual(a.catalog(self.root,self.people)[0][0]["summary"]["routes"],3)

    def test_repeats_and_ambiguity(self):
        self.save(0,1)
        self.save(1,2,reverse=True)
        self.assertEqual(a.catalog(self.root,self.people)[0][0]["summary"]["routes"],2)
        self.save(1,2)
        self.save(1,3)
        self.assertEqual(a.catalog(self.root,self.people)[0][0]["summary"]["routes"],3)

    def test_watch_requires_a_unique_match(self):
        self.save(0,1,sport="Workout")
        r = a.catalog(self.root,self.people)[2][0]
        watch = replace(r,source="watch",kind="Snowshoe",watch=[[42,9],[42.015,9.02]])
        self.assertEqual(a.attach_watch([[r]],[watch,watch]),(0,2))
        self.assertIsNone(r.watch)
        self.assertEqual(a.attach_watch([[r]],[watch]),(1,0))
        self.assertEqual(r.kind,"Snowshoe")
        self.assertEqual(r.watch,watch.watch)

    def test_local_photos_on_shared_and_new_outings(self):
        self.save(0,1)
        self.save(1,2)
        root=self.root.resolve()
        source=root/"Media"/"family photo.jpg"
        source.write_bytes(b"sample")
        def original(day,lat=42):
            start=dt.datetime(2024,7,day,12,tzinfo=dt.timezone.utc).timestamp()*1000
            leg=[[lat,9,None,start],[lat+.01,9.01,None,start+60000],[lat+.015,9.02,None,start+120000]]
            return ("Cycling",leg,"Test ride",[dict(src="Media/family%20photo.jpg",at=.4,title="Lunch")])
        feed,albums,rows,stats=a.catalog(root,self.people,[original(22),original(23),original(22,43)])
        self.assertEqual((stats["watch_used"],stats["watch_added"],stats["watch_review"]),(1,1,1))
        self.assertEqual(feed[0]["summary"]["routes"],2)
        self.assertEqual(feed[0]["summary"]["photos"],4)
        result=preview.album(albums[feed[0]["id"]])
        self.assertEqual([m["routeIndex"] for m in result["media"]],[0,0,0,1])
        self.assertEqual(result["media"][-1]["routeAt"],.4)
        self.assertNotIn("family%20photo",json.dumps(result))
        self.assertEqual(preview.resource(rows[-1],None),("image/jpeg",source))
        unsafe=replace(rows[-1],local_media=({"src":"Media/../Adventures.csv"},))
        with self.assertRaises(ValueError):
            preview.resource(unsafe,0)

    def test_eastern_sierra_journal_uses_mammoth_local_dates_and_sports(self):
        rules = self.root/"Places.csv"
        rules.write_text(rules.read_text()+"Mammoth Lakes,37.65,-118.98,32,America/Los_Angeles,seasonal,11,5,4\n")
        def outing(day,lat,lon,kind):
            start=dt.datetime(2024,11,day,1,tzinfo=dt.timezone.utc).timestamp()*1000
            return (kind,[[lat,lon,None,start],[lat+.01,lon,None,start+60000]],"Outing",[])
        originals=[outing(1,38,-119.1,"Other"),outing(2,37.4,-118.75,"Hiking")]
        feed,_,_,_=a.catalog(self.root,self.people,originals)
        card,=feed
        self.assertEqual((card["title"],card["date"]),("Mammoth Lakes","2024-10-31"))
        self.assertEqual({(p["season"],p["sport"]) for p in card["summary"]["parts"]},
                         {("Summer","Other"),("Winter","Hiking")})

    def test_places_precede_trips_and_a_story_needs_no_route(self):
        rules = self.root/"Places.csv"
        rules.write_text(rules.read_text()+"San Diego,42,9,30,America/Los_Angeles,seasonal,11,5,3\n")
        self.save(0,1)
        feed,albums,_,_ = a.catalog(self.root,self.people)
        self.assertEqual(feed[0]["title"],"San Diego")
        s = feed[0]["summary"]
        self.assertTrue(s["stories"])
        self.assertNotIn("id",s["stories"][0])
        self.assertEqual(s["parts"][0]["sport"],"Cycling")
        self.assertEqual(len(albums),1)

    def test_sport_titles_apply_to_the_reviewed_visit_only(self):
        def title(name, month):
            return cluster.adventure_title(name, dt.date.fromisoformat(month + "-01"))
        self.assertEqual(title("California coast","2023-09"),"Cycling the California Coast")
        self.assertEqual(title("Ohio to Lake Erie","2026-09"),"Cycling the Ohio to Erie Trail")
        self.assertEqual(title("Across America","2026-06"),"Cycling Across America")
        self.assertEqual(title("California Coast Classic","2019-09"),"California Coast Classic")
        self.assertEqual(title("The French Riviera","2018-10"),"Cycling the French Riviera")
        self.assertEqual(title("The French Riviera","2024-07"),"The French Riviera")
        self.assertEqual(title("Lake Tahoe","2022-03"),"Skiing Lake Tahoe")
        self.assertEqual(title("Lake Tahoe","2022-08"),"Lake Tahoe")
        self.assertEqual(title("East Africa","2024-05"),"East Africa")

    def test_sport_title_preserves_the_route_and_destination(self):
        self.plans.write_text("title,from,through,latitude,longitude,radius_km,section,region,destination,map_pin\n"
                              "Corsica,2024-07-18,2024-07-25,42,9,90,feature,France,Corsica,42 9\n")
        self.save(0,1,name="Calvi loop")
        feed,albums,_,_ = a.catalog(self.root,self.people)
        trip, = feed
        self.assertEqual((trip["title"],trip["destination"]),("Cycling Corsica","Corsica"))
        album = preview.album(albums[trip["id"]])
        self.assertEqual(album["title"],trip["title"])
        self.assertEqual(album["routeNames"],["Jul 22 · Calvi loop"])
        self.assertEqual(album["media"][0]["caption"],"Lunch")

    def test_across_america_uses_johns_name_and_only_his_rides(self):
        self.plans.write_text(self.plans.read_text().replace("Island,", "Cycling Across America,"))
        self.save(0,1,day=22)
        self.save(1,2,day=23)
        feed,albums,_,_ = a.catalog(self.root,self.people)
        self.assertEqual(feed[0]["title"],"Cycling Across America")
        summary = feed[0]["summary"]
        self.assertIn("John",summary["intro"])
        ride = summary["ride"]
        self.assertEqual(ride["title"],"Cycling Across America · John’s ride")
        self.assertEqual(preview.album(albums[ride["id"]])["date"],"2024-07-23")

    def test_preview_is_local_and_escapes_text(self):
        self.save(0,1)
        feed = a.catalog(self.root,self.people)[0]
        feed[0]["title"] = "</script><script>unexpected()</script>"
        html = preview.homepage(feed,12345)
        self.assertNotIn(feed[0]["title"].encode(),html)
        self.assertIn(b"const allowBasemaps=false",html)
        self.assertIn(b"const expires=12345000",html)
        for label in (b"Review groupings", b"groupReview", b"Edit Adventures.csv"):
            self.assertNotIn(label, html)
        self.assertNotIn(b"YWJj",html.split(b'id="tripFeed"')[1].split(b'</script>')[0])

    def test_journal_dates_are_independent_and_do_not_renew_old_routes(self):
        start = dt.datetime.fromisoformat("2027-02-01T10:00:00-08:00").timestamp()
        f = self.root/"mom/offline/session.json"
        f.parent.mkdir()
        def checkpoint(at, profile="mom"):
            f.write_text(json.dumps(dict(profile=profile,at=at,athlete=7)))
        with patch.object(preview,"CACHE",self.root),patch.object(preview.time,"time",return_value=start+8):
            checkpoint(start)
            self.assertEqual(preview.sessions(),{"mom":start})
            route = self.save(0,1)
            raw = json.loads(gzip.decompress(route.read_bytes()))
            route.write_bytes(gzip.compress(json.dumps(dict(at=start,**raw),separators=(",",":")).encode()))
            self.assertEqual(a.catalog(self.root,self.people,starts=preview.sessions())[3]["downloaded"],1)
            checkpoint(start+6)
            self.assertEqual(a.catalog(self.root,self.people,starts=preview.sessions())[3]["downloaded"],0)
            checkpoint(start+9)
            self.assertEqual(preview.sessions(),{})
            checkpoint(start, "dad")
            self.assertEqual(preview.sessions(),{})
            checkpoint(start)
        with patch.object(preview,"CACHE",self.root),patch.object(preview.time,"time",return_value=start+7*86400):
            self.assertEqual(preview.sessions(),{})
            self.assertTrue(f.is_file())
