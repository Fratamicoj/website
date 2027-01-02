"""The active index is the photo selection. Private notes and media stay local."""
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from scripts import index_gallery as gallery, index_photos as images, photo_review as review
from scripts import local_site
from tests.test_photos import Store


class IndexPhotos(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.site = Path(temp.name).resolve()
        self.sha = review.digest(b"image")
        self.b = review.digest(b"other")
        self.src = images.BASE+"media/"+self.sha+".jpg"
        self.src2 = images.BASE+"media/"+self.b+".jpg"
        for src, raw in [(self.src, b"image"), (self.src2, b"other")]:
            local_site.store(self.site/src[len(images.BASE):], raw)
        local_site.store(self.site/"media"/("c"*64+".jpg"), b"extra")
        raw = dict(id="c0",cover=self.src,tracks=[[[42,9],[42.02,9]]],
                   notes=["Private note"],media=[
                       dict(src=self.src, routeIndex=0, title="Legacy label",at=None,
                            caption="Lunch </script>\n& sun",activityTitle="Long ride",time=1750000000000),
                       dict(src=self.src2, routeIndex=0, caption="Another photo",activityTitle="Long ride",at=.5),
                       dict(src=self.src,routeIndex=0,at=None,lat=0,lon=7,
                            caption="Same beach",activityTitle="Another ride"),
                       dict(src="unused.mov",video=True,routeIndex=0)])
        data = b"document.currentScript.album="+review.encode(raw)+b";\n"
        name = "albums/"+review.digest(data)+".js"
        local_site.store(self.site/name, data)
        summary = dict(parts=[],stories=[dict(id="c0-story",cover=self.src)],photos=3,videos=1,routes=1)
        card = dict(id="c0",title="Coast",date="2024-01-02",cover=self.src,summary=summary)
        self.manifest = dict(expires=(time.time()+300)*1000, feed=[card],
                             albums={"c0":images.BASE+name,"c0-story":images.BASE+name})
        self.write()

    def write(self):
        local_site.store(self.site/"library.js", b"document.currentScript.library="+review.encode(self.manifest)+b";")

    def test_exact_selection_with_per_placement_text_and_reuse(self):
        plan = images.snapshot(self.site)
        self.assertEqual(set(plan.sources), {self.sha, self.b})
        self.assertEqual(plan.counts["photos"], 3)
        self.assertEqual(plan.counts["story_placements"], 3)
        self.assertEqual(plan.counts["videos"], 1)
        self.assertEqual(plan.covers, {self.sha})
        data = {self.sha:dict(src=b"big",thumb=b"small",cover=b"cover"),
                self.b:dict(thumb=b"encoded",src=b"encoded")}
        variants = {sha:{k:review.digest(v) for k,v in sizes.items()} for sha,sizes in data.items()}
        files = {}
        for sizes in data.values():
            for raw in sizes.values():
                sha = review.digest(raw)
                files[sha] = self.site/(sha+".jpg")
                files[sha].write_bytes(raw)
        store = Store()
        with patch.object(images,"WORK",self.site):
            gallery.publish(plan,variants,files,store)
            gallery.publish(plan,variants,files,store)
        self.assertEqual(store.writes,4)
        record = json.loads((self.site/"verified.json").read_bytes())
        with self.assertRaises(ValueError):
            gallery.receipt(record["galleries"], set())
        cards = gallery.resolve(record,[],[dict(id="public",title="Coast",month="2024-01")])
        self.assertEqual(set(cards["public"]), {"cover","pictures"})
        self.assertEqual(cards["public"]["cover"],variants[self.sha]["cover"])
        pictures=cards["public"]["pictures"]
        self.assertEqual([p["src"] for p in pictures],
                         [variants[sha]["src"] for sha in (self.b,self.sha,self.sha)])
        self.assertEqual([p["caption"] for p in pictures],["Another photo","Lunch </script>\n& sun","Same beach"])
        self.assertEqual([p["activityTitle"] for p in pictures],["Long ride","Long ride","Another ride"])
        self.assertNotIn("lat",pictures[1])
        self.assertEqual([pictures[2]["lat"],pictures[2]["lon"]],[0,7])
        for value in ["Private","Legacy label","time","data/development",self.sha,self.b]:
            self.assertNotIn(value, json.dumps(cards))
        marker='<script id="photoFeed" type="application/json">[]</script>'
        html=gallery.embed(marker,[],[dict(id="public",title="Coast",month="2024-01")],self.site/"verified.json")
        self.assertEqual(html.count("</script>"),1)
        self.assertEqual(json.loads(html.split(">",1)[1].split("</script>")[0])["cards"],cards)
        for extra in [dict(lat=3),dict(lon=-189,lat=2),dict(lon=None,lat=0),dict(notes="Private"),
                      dict(time=10),dict(caption="file:///Users/me/picture.jpg")]:
            with self.assertRaises(ValueError):
                gallery.validate_picture(dict(pictures[0],**extra))
        with self.assertRaises(ValueError):
            gallery.resolve(record,[],[])

    def test_about_is_separate_ordered_and_verified(self):
        folder = self.site / "about"
        self.assertEqual(images.about_photos(folder), [])
        folder.mkdir()
        for i, name in enumerate((*images.ABOUT, "unselected")):
            (folder / (name + ".jpg")).write_bytes(b"\xff\xd8\xff\xda\x00\x02"+bytes([i])+b"\xff\xd9")
        work = self.site / "staged"
        work.mkdir()
        keys = images.about_photos(folder, work)
        self.assertEqual(len(keys), 3)
        for name, key in zip(images.ABOUT, keys):
            self.assertEqual((work / (key+".jpg")).read_bytes(), (folder / (name+".jpg")).read_bytes())
        albums = [dict(title="Coast", month="2024-01", cover=self.sha, pictures=[
            dict(src=self.sha, thumb=self.b, caption="", activityTitle="")])]
        delivered = {self.sha, self.b, *keys}
        with self.assertRaisesRegex(ValueError, "Missing verified"):
            gallery.receipt(albums, delivered-{keys[0]}, keys)
        record = gallery.receipt(albums, delivered, keys)
        receipt = self.site / "verified.json"
        receipt.write_bytes(review.encode(record))
        html = gallery.embed('<script id="photoFeed" type="application/json">[]</script>', [],
                             [dict(id="c0",title="Coast")], receipt)
        feed = json.loads(html.split(">",1)[1].split("</script>")[0])
        self.assertEqual(feed["about"], keys)
        self.assertEqual(list(feed["cards"]), ["c0"])
        record["about"].reverse()
        with self.assertRaisesRegex(ValueError, "Invalid gallery receipt"):
            gallery.resolve(record, [], [])
        (folder / "sydney.jpg").write_bytes(b"\xff\xd8\xff\xe1\x00\x06Exif\xff\xda\x00\x02\xff\xd9")
        with self.assertRaisesRegex(ValueError, "metadata"):
            images.about_photos(folder)

    def test_stale_or_missing_file(self):
        plan = images.snapshot(self.site)
        photo = plan.sources[self.sha]
        photo.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed photo"):
            images.snapshot(self.site)
        self.manifest["expires"] = 1
        self.write()
        with self.assertRaisesRegex(ValueError, "expired"):
            images.snapshot(self.site)
        with self.assertRaisesRegex(ValueError, "changed"):
            plan.check()

    def test_video_hashes_placement_and_verification(self):
        from scripts import upload_photos as upload
        with self.assertRaisesRegex(ValueError, "Invalid local media"):
            images.snapshot(self.site, videos=True)
        video = review.digest(b"source clip")
        path = images.BASE+"media/"+video+".mp4"
        local_site.store(self.site/path[len(images.BASE):], b"source clip")
        old = self.manifest["albums"]["c0"]
        album, _ = images.read_script(self.site/old[len(images.BASE):],"album")
        album["media"][-1].update(src=path, caption="The descent", activityTitle="Long ride",lat=0,lon=-12)
        data = b"document.currentScript.album="+review.encode(album)+b";"
        name = "albums/"+review.digest(data)+".js"
        local_site.store(self.site/name,data)
        self.manifest["albums"]["c0"] = images.BASE + name
        self.write()
        plan = images.snapshot(self.site,videos=True)
        self.assertEqual(set(plan.clips), {video})
        self.assertEqual(plan.counts["video_gps"],1)
        variants = {self.sha:dict(src=self.sha,thumb=self.b,cover=self.sha),
                    self.b:dict(src=self.b,thumb=self.b),
                    video:dict(src=review.digest(b"web mp4"),thumb=review.digest(b"poster"))}
        groups = gallery.layout(plan,variants)
        clip, = [item for item in groups[0]["pictures"] if item.get("video")]
        self.assertEqual(clip,dict(**variants[video],video=True,caption="The descent",
                                   activityTitle="Long ride",lat=0,lon=-12))
        with self.assertRaisesRegex(ValueError,"Missing verified"):
            gallery.receipt(groups,{self.sha,self.b,clip["thumb"]})
        with self.assertRaisesRegex(ValueError,"Unexpected gallery"):
            gallery.validate_picture(dict(clip,video=1))
        client = upload.Amazon("family","123456789012")
        client.videos={clip["src"]}
        self.assertTrue(client.key(clip["src"]).endswith(".mp4"))
        self.assertTrue(client.key(clip["thumb"]).endswith(".jpg"))
        with patch.object(client,"aws") as request:
            client.put(clip["src"],self.site/"a.mp4")
            self.assertIn("video/mp4",request.call_args.args)
            self.assertIn("--if-none-match",request.call_args.args)
        (self.site/path[len(images.BASE):]).write_bytes(b"different")
        with self.assertRaisesRegex(ValueError,"changed"):
            images.snapshot(self.site,videos=True)
