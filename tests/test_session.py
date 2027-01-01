import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from screen_forge.session import Session, DEFAULT_KEY
from screen_forge.themes import Theme
from screen_forge.app import Studio

class SessionTests(unittest.TestCase):
    def test_first_launch_defaults_to_native(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Session(Path(tmp)/"session.json")
            self.assertEqual(s.load(),Theme())
            self.assertTrue(s.auto_connect)
            self.assertFalse(s.audio)
            self.assertEqual(s.key,DEFAULT_KEY)
            self.assertEqual(s.backend,"native")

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

    def test_bad_session_recovers_default_theme(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"session.json"
            p.write_text('{"mode":"invalid","auto_connect":true}')
            s=Session(p)
            self.assertEqual(s.load(),Theme())
            self.assertTrue(s.auto_connect)
            self.assertTrue(s.error)

    def test_native_backend_and_startup_persist(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"session.json"
            Session(p).save(Theme(),DEFAULT_KEY,True,False,"native")
            loaded=Session(p);loaded.load()
            self.assertEqual(loaded.backend,"native")
            self.assertTrue(loaded.auto_connect)
            data=json.loads(p.read_text())
            data['lcd_backend']='unknown'
            p.write_text(json.dumps(data))
            loaded=Session(p);loaded.load()
            self.assertEqual(loaded.backend,"native")
            self.assertTrue(loaded.auto_connect)

    @patch('screen_forge.app.Output')
    def test_native_startup_uses_selected_backend(self, output):
        studio=Mock()
        studio.output=None
        studio.closing=False
        studio.session.key=DEFAULT_KEY
        studio.display_mode='native'
        Studio.start_output(studio)
        self.assertEqual(output.call_args.kwargs['backend'],'native')
        studio.output=None
        studio.display_mode='legacy'
        Studio.start_output(studio)
        self.assertEqual(output.call_args.kwargs['backend'],'legacy')
        studio.output=None
        studio.display_mode='preview'
        output.reset_mock()
        Studio.start_output(studio)
        output.assert_not_called()

    def test_strict_preference(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"session.json"
            p.write_text(json.dumps({"auto_connect":"false","device_key":"invalid"}))
            s=Session(p);s.load()
            self.assertTrue(s.auto_connect)
            self.assertEqual(s.key,DEFAULT_KEY)

    def test_retry_is_bounded_and_stoppable(self):
        studio=Mock()
        studio.closing=False
        studio.output=None
        studio.display_mode='native'
        studio.auto_attempts=3
        for _ in range(8):Studio.try_auto_connect(studio)
        self.assertEqual(studio.start_output.call_count,3)
        studio.auto_attempts=2
        Studio.stop_output(studio)
        Studio.try_auto_connect(studio)
        self.assertEqual(studio.start_output.call_count,3)

if __name__=="__main__":unittest.main()
