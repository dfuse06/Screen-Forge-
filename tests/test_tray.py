import unittest
from unittest.mock import Mock
from screen_forge.app import Studio
from screen_forge.tray import Tray, icon_image

class TrayTests(unittest.TestCase):
    def test_tray_icon(self):
        image=icon_image()
        self.assertEqual(image.size,(64,64))
        self.assertEqual(image.mode,"RGBA")

    def test_hidden_editor_keeps_display_running(self):
        studio=Mock()
        studio.tray.ready.is_set.return_value=True
        self.assertTrue(Studio.hide_editor(studio))
        self.assertTrue(studio.hidden_to_tray)
        studio.root.withdraw.assert_called_once()
        studio.save_session.assert_called_once()
        studio.stop_output.assert_not_called()

    def test_fallback_if_no_tray(self):
        studio=Mock()
        studio.tray.ready.is_set.return_value=False
        studio.hide_editor.side_effect=lambda:Studio.hide_editor(studio)
        Studio.request_close(studio)
        studio.root.withdraw.assert_not_called()
        studio.close.assert_called_once()

    def test_open_restores(self):
        studio=Mock()
        studio.hidden_to_tray=True
        Studio.show_editor(studio)
        self.assertFalse(studio.hidden_to_tray)
        studio.root.deiconify.assert_called_once()
        self.assertEqual(studio.frame_time,0)

    def test_event_delivery(self):
        tray=Tray()
        tray.events.put(("open",""))
        tray.events.put(("exit",""))
        self.assertEqual(list(tray.drain()),[("open",""),("exit","")])
        self.assertEqual(list(tray.drain()),[])

    def test_startup_timeout_restores_visibility(self):
        studio=Mock()
        studio.hidden_to_tray=True
        studio.closing=False
        studio.tray.ready.is_set.return_value=False
        Studio.tray_timeout(studio)
        studio.show_editor.assert_called_once()

if __name__=="__main__":unittest.main()
