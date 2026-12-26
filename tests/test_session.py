import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from screen_forge.session import Session, DEFAULT_KEY
from screen_forge.themes import Theme
from screen_forge.app import Studio

class SessionTests(unittest.TestCase):
    def test_first_launch_is_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Session(Path(tmp)/"session.json")
            self.assertEqual(s.load(),Theme())
            self.assertFalse(s.auto_connect)
            self.assertFalse(s.audio)
            self.assertEqual(s.key,DEFAULT_KEY)

    def test_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"nested"/"session.json"
            s=Session(p)
            t=Theme(mode="Gauges",rotation=180,title="DFUSE",font_name="Arial Black",width=1280,height=480)
            s.save(t,"0416:5302",True,True)
            loaded=Session(p)
            self.assertEqual(loaded.load(),t)
            self.assertTrue(loaded.auto_connect)
            self.assertTrue(loaded.audio)
            self.assertEqual(loaded.key,"0416:5302")
            self.assertFalse(p.with_suffix(".tmp").exists())
            before=p.stat().st_mtime_ns
            s.save(t,"0416:5302",True,True)
            self.assertEqual(p.stat().st_mtime_ns,before)

    def test_bad_session_is_preview_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"session.json"
            p.write_text('{"mode":"invalid","auto_connect":true}')
            s=Session(p)
            self.assertEqual(s.load(),Theme())
            self.assertFalse(s.auto_connect)
            self.assertTrue(s.error)

    def test_strict_preference(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"session.json"
            p.write_text(json.dumps({"auto_connect":"false","device_key":"invalid"}))
            s=Session(p);s.load()
            self.assertFalse(s.auto_connect)
            self.assertEqual(s.key,DEFAULT_KEY)

    def test_retry_is_bounded_and_stoppable(self):
        studio=Mock()
        studio.closing=False
        studio.output=None
        studio.auto_connect.get.return_value=True
        studio.key.get.return_value=DEFAULT_KEY
        studio.auto_attempts=3
        for _ in range(8):Studio.try_auto_connect(studio)
        self.assertEqual(studio.start_output.call_count,3)
        studio.auto_attempts=2
        Studio.stop_output(studio)
        Studio.try_auto_connect(studio)
        self.assertEqual(studio.start_output.call_count,3)

if __name__=="__main__":unittest.main()
