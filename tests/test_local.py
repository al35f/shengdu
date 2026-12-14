"""Run with the installed runtime: python -m unittest discover -s tests"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"LinguaVideo"))
sys.path.insert(0,str(ROOT))
import app
import engine
import install


class LocalTests(unittest.TestCase):
    def test_voice_choice(self):
        with mock.patch("original.available",return_value=False):
            self.assertEqual(app.Options().voice,"af_heart")
        with mock.patch("original.available",return_value=True):
            self.assertEqual(app.Options().voice,"original")

    def test_bad_job_id(self):
        for unsafe in ("..","abc",r"data\file","a"*32+"/other"):
            with self.assertRaises(app.HTTPException):
                app.path(unsafe)

    def test_subtitles(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)
            engine.captions(dest,[{"start":1.02,"end":3.1,"text":"Good morning!"}],
                            {"width":720,"height":1280},app.Options(mask=True).model_dump())
            srt=(dest/"english.srt").read_text(encoding="utf8")
            self.assertIn("00:00:01,020 --> 00:00:03,100",srt)
            self.assertIn("Good morning!",srt)

    def test_lock_files(self):
        wheels=install.read_lock("windows-wheels.json")
        self.assertEqual(set((ROOT/"requirements.txt").read_text().splitlines()),
                         {r["name"] for r in wheels if not r["name"].startswith("nvidia-")})
        for item in wheels+install.read_lock("models.json")+[install.FFMPEG]:
            self.assertRegex(item["sha256"],"^[a-f0-9]{64}$")
            self.assertTrue(item["url"].startswith("https://"))
            self.assertGreater(item["size"],0)
        for item in install.read_lock("models.json"):
            p=Path(item["path"])
            self.assertFalse(p.is_absolute() or ".." in p.parts)

    def test_cached_download(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"weights.bin"
            data=b"completed"
            dest.with_name(dest.name+".part").write_bytes(data)
            item=dict(size=len(data),sha256=hashlib.sha256(data).hexdigest())
            self.assertEqual(install.download(item,dest).read_bytes(),data)
            self.assertTrue(install.matches(dest,item))

if __name__=="__main__":
    unittest.main()
