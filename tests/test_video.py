"""Playback checks use generated media, a mocked HTTPS client, and no Strava account."""
import base64
import gzip
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

import strava_sync as s

ROOT = "https://cdn.strava.com/play/"
MASTER = ROOT + "master.m3u8?signature=private"
VOD = b"#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\n%s\n#EXT-X-ENDLIST\n"


class VideoChecks(unittest.TestCase):
    def test_compressed_playlist_and_mux_children(self):
        master = (b"\xef\xbb\xbf  #EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=900\nhttps://other.invalid/hi.m3u8\n"
                  b"#EXT-X-STREAM-INF:BANDWIDTH=500\nhttps://cdn.mux.com/mid.m3u8\n")
        segment = b"G" + bytes(187)
        payloads = {MASTER: gzip.compress(master),
                    "https://cdn.mux.com/mid.m3u8": gzip.compress(VOD % b"https://edge.mux.com/part.ts"),
                    "https://edge.mux.com/part.ts": segment}
        def respond(req,**kw):
            self.assertIsNone(req.get_header("Authorization"))
            response = io.BytesIO(payloads.pop(req.full_url))
            response.headers = SimpleNamespace(get_content_type=lambda:"application/octet-stream")
            return response
        mp4 = b"\x00\x00\x00\x18ftypisom" + bytes(16) + b"moovvide...mdat"
        with patch.object(s.client_http,"build_opener") as opener, patch.object(s,"join_clip",return_value=mp4) as join:
            opener.return_value.open.side_effect = respond
            self.assertTrue(s.request(MASTER,video=True).startswith("data:video/mp4;base64,"))
            join.assert_called_once_with([(segment,"mpegts")])
        self.assertFalse(payloads)
        self.assertFalse(s.trusted_image("https://edge.mux.com/part.ts"))
        for bad in ("https://x.mux.com.other.example/x","http://edge.mux.com/x","https://u@edge.mux.com/x"):
            self.assertFalse(s.trusted_image(bad,stream_part=True))
        for mime in ("binary/octet-stream","text/plain","application/mp4"):
            self.assertEqual(s.video_mime(mime,mp4),"video/mp4")
            self.assertIsNone(s.video_mime(mime,b"<html>error</html>"))
        with self.assertRaisesRegex(s.VideoError,"size limit"):
            s.video_payload(gzip.compress(bytes(2048)),128)
        with self.assertRaisesRegex(s.VideoError,"invalid gzip"):
            s.video_payload(b"\x1f\x8b",1024)

    def test_rendition_fallback_has_limits(self):
        master = b"#EXTM3U\n" + b"".join(
            b"#EXT-X-STREAM-INF:BANDWIDTH=%d\n%d.m3u8\n" % (n,n) for n in range(4))
        with patch.object(s,"request",side_effect=[b"#EXTM3U\n",VOD % b"x.ts",b"G"+bytes(187)]) as fetch, \
                patch.object(s,"join_clip",return_value=b"ok"):
            self.assertEqual(s.hls_video(MASTER,master),b"ok")
            self.assertEqual([c.args[0] for c in fetch.call_args_list],[ROOT+"3.m3u8",ROOT+"2.m3u8",ROOT+"x.ts"])
        with patch.object(s,"request",side_effect=s.Status(404)) as fetch:
            with self.assertRaisesRegex(s.VideoError,"HTTP 404"):
                s.hls_video(MASTER,master)
            self.assertEqual(fetch.call_count,3)
        with patch.object(s,"request",side_effect=s.Status(403)) as fetch:
            with self.assertRaises(s.Status):
                s.hls_video(MASTER,master)
            self.assertEqual(fetch.call_count,1)
        with patch.object(s,"request",return_value=VOD % b"#EXT-X-KEY:METHOD=AES-128\nx.ts") as fetch:
            with self.assertRaisesRegex(s.VideoError,"protected"):
                s.hls_video(MASTER,master)
            self.assertEqual(fetch.call_count,1)

    def test_formats_and_safe_diagnostics(self):
        self.assertEqual(s.media_links({"urls":{"1600":MASTER}}),(True,[MASTER]))
        direct = ROOT+"one.mp4"
        self.assertEqual(s.media_links({"video":{"hls_url":MASTER,"url":direct}}),(True,[direct,MASTER]))
        budget = s.PhotoBudget()
        videos = [dict(media_type="video",urls={"1600":ROOT+"poster.jpg"}),
                  dict(media_type="video",video_url="https://bad.example.com/file.mp4"),
                  dict(media_type="video"),dict(hls_url=MASTER),dict(video_url=direct)]
        with patch.object(s,"request",side_effect=[s.Status(403),s.Problem("private")]) as download:
            self.assertFalse(s.download_photos(videos,{"id":1},[],budget,set()))
        self.assertEqual(download.call_count,2)
        self.assertEqual(budget.video_records,5)
        self.assertEqual(budget.video_diagnostics,{"poster only":1,"unapproved media host":1,
                         "no video link":1,"HLS HTTP 403":1,"file network or response error":1})
        self.assertNotIn("private",s.video_summary(budget.video_diagnostics))

    def test_refuse_protected_live_and_unsafe_sources(self):
        for playlist in [VOD % b"file:///local", VOD % b"http://cdn.strava.com/file.ts",
                         VOD % b"https://untrusted.example/clip.ts", VOD % b"https://user@cdn.strava.com/key",
                         VOD % b"https://cdn.strava.com:8000/x",VOD % b"#EXT-X-BYTERANGE:100\nx.ts",
                         VOD % b'#EXT-X-KEY:METHOD=AES-128,URI="ignored"\nx.ts',
                         (VOD % b"x.ts").split(b"#EXT-X-ENDLIST")[0]]:
            with self.subTest(playlist=playlist), patch.object(s,"request") as request:
                with self.assertRaises(s.VideoError):
                    s.hls_video(MASTER,playlist)
                request.assert_not_called()

    def test_reject_missing_segments(self):
        with patch.object(s,"request",return_value=b"") as request:
            with self.assertRaisesRegex(s.VideoError,"empty segment"):
                s.hls_video(MASTER,VOD % b"x.ts")
            request.assert_called_once_with(ROOT+"x.ts",part_limit=64*s.MIB)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires FFmpeg")
    def test_generated_streams(self):
        for fmt, audio in [("mpegts",True),("mpegts",False),("fmp4",True),("fmp4",False)]:
            with self.subTest(fmt=fmt,audio=audio), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                command = ["ffmpeg","-v","error","-f","lavfi","-i","color=c=green:s=96x64:r=10:d=2"]
                if audio:
                    command += ["-f","lavfi","-i","sine=frequency=440:duration=2","-c:a","aac"]
                command += ["-c:v","libx264","-g","10","-pix_fmt","yuv420p","-f","hls",
                            "-hls_time","1","-hls_segment_type",fmt,"-hls_playlist_type","vod","clip.m3u8"]
                subprocess.run(command,cwd=tmp,check=True,timeout=20)
                master = (b"#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=10\nlow/clip.m3u8\n"
                          b"#EXT-X-STREAM-INF:BANDWIDTH=500\nhigh/clip.m3u8\n")
                def respond(req,**kw):
                    self.assertIsNone(req.get_header("Authorization"))
                    if req.full_url == MASTER:
                        payload = master
                    else:
                        self.assertTrue(req.full_url.startswith(ROOT+"high/"))
                        payload = (folder / Path(urlsplit(req.full_url).path).name).read_bytes()
                    response = io.BytesIO(payload)
                    response.headers = SimpleNamespace(get_content_type=lambda:"application/vnd.apple.mpegurl")
                    return response
                with patch.object(s.client_http,"build_opener") as opener:
                    opener.return_value.open.side_effect = respond
                    data = s.request(MASTER,video=True)
                self.assertTrue(data.startswith("data:video/mp4;base64,"))
                raw = base64.b64decode(data.split(",")[1])
                meta = subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_entries",
                    "stream=codec_name,nb_read_frames","-of","json","-i","pipe:0"],input=raw,timeout=15)
                codecs = {x["codec_name"]:int(x["nb_read_frames"]) for x in json.loads(meta)["streams"]}
                self.assertEqual(codecs["h264"],20)
                self.assertEqual(codecs.get("aac",0)>0,audio)
                subprocess.run(["ffmpeg","-v","error","-xerror","-i","pipe:0","-f","null","-"],
                               input=raw,timeout=15,check=True)

    def test_separate_audio_and_relative_segment_urls(self):
        master = (b'#EXTM3U\n#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="snd",DEFAULT=YES,URI="audio/clip.m3u8"\n'
                  b'#EXT-X-STREAM-INF:BANDWIDTH=1200,AUDIO="snd"\nvideo/clip.m3u8\n')
        segment = b"G" + bytes(187)
        audio = b"\xff\xf1" + bytes(50)
        replies = {"audio/clip.m3u8":VOD % b"part.aac", "video/clip.m3u8":VOD % b"part.ts",
                   "audio/part.aac":audio, "video/part.ts":segment}
        def fetch(addr,*,part_limit):
            self.assertLessEqual(part_limit,64*s.MIB)
            self.assertTrue(addr.startswith(ROOT))
            return replies.pop(addr[len(ROOT):])
        with patch.object(s,"request",side_effect=fetch), patch.object(s,"join_clip") as remux:
            s.hls_video(MASTER,master)
            self.assertFalse(replies)
            remux.assert_called_once_with([(segment,"mpegts"),(audio,"aac")])
