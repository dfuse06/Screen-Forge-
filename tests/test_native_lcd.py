import io
import struct
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
from PIL import Image
from screen_forge.native_lcd import NativeLCD, UsbTransport, init_report, panel_identity, jpeg_reports, select_interface, MAGIC, SIZE


def response(pm=128, sub=1):
    raw = bytearray(init_report())
    raw[4:6] = bytes((sub, pm))
    return bytes(raw)


class NativeTests(unittest.TestCase):
    def test_windows_report_id_byte(self):
        transport=UsbTransport()
        transport.device=Mock()
        transport.ep_out=2
        for transferred in (512,513):
            transport.device.write.return_value=transferred
            transport.write(init_report())
        for transferred in (0,64,511,514):
            transport.device.write.return_value=transferred
            with self.assertRaisesRegex(RuntimeError,f"{transferred} of 512"):
                transport.write(init_report())

    def test_interface_selection(self):
        class Interface(list):
            def __init__(self, number, endpoints):
                super().__init__(SimpleNamespace(bEndpointAddress=a,bmAttributes=t) for a,t in endpoints)
                self.bInterfaceNumber=number
                self.bAlternateSetting=0
        interrupt=Interface(0,[(0x02,3),(0x81,3)])
        bulk=Interface(1,[(0x03,2),(0x82,2)])
        self.assertEqual(select_interface([interrupt]),(0,0x02,0x81))
        self.assertEqual(select_interface([bulk,interrupt]),(0,0x02,0x81))
        self.assertEqual(select_interface([bulk]),(1,0x03,0x82))
        with self.assertRaisesRegex(RuntimeError,"data interface"):
            select_interface([bulk,Interface(2,[(0x04,2),(0x83,2)])])
        with self.assertRaises(RuntimeError):
            select_interface([Interface(0,[(0x02,1),(0x81,1)])])

    def test_handshake(self):
        report = init_report()
        self.assertEqual(len(report), 512)
        self.assertEqual(report[:4], MAGIC)
        self.assertEqual(report[12], 1)
        self.assertEqual(panel_identity(response()), 1)
        for reply in (b'', bytes(512), response(52), response(sub=3)):
            with self.assertRaises(RuntimeError):
                panel_identity(reply)

    def test_frame_packets(self):
        for sub in (1, 2):
            reports = list(jpeg_reports(Image.new('RGB',SIZE,'purple'),sub))
            self.assertTrue(all(len(r)==512 for r in reports))
            packet = b''.join(reports)
            self.assertEqual(struct.unpack('<4sHHHHI',packet[:16]),(MAGIC,2,0,*SIZE,2))
            length = struct.unpack('<I',packet[16:20])[0]
            with Image.open(io.BytesIO(packet[20:20+length])) as frame:
                self.assertEqual(frame.size,SIZE if sub==1 else SIZE[::-1])
            self.assertEqual(set(packet[20+length:])-{0},set())
        with self.assertRaises(ValueError):
            list(jpeg_reports(Image.new('RGB',(320,240)),1))

    @patch('screen_forge.native_lcd.time.sleep')
    def test_connect_send_release(self,sleep):
        transport = Mock()
        transport.read.return_value = response()
        lcd = NativeLCD('0416:5302',lambda:transport)
        with self.assertRaises(RuntimeError):
            lcd.send(Image.new('RGB',SIZE))
        self.assertEqual(lcd.connect(),SIZE)
        transport.write.assert_called_once_with(init_report())
        lcd.send(Image.new('RGB',SIZE))
        self.assertGreater(transport.write.call_count,1)
        lcd.disconnect()
        transport.close.assert_called_once()

    @patch('screen_forge.native_lcd.time.sleep')
    def test_failed_handshake_releases(self,sleep):
        transport=Mock()
        transport.read.return_value=response(52)
        lcd=NativeLCD('0416:5302',lambda:transport)
        with self.assertRaises(RuntimeError):lcd.connect()
        transport.close.assert_called_once()
        self.assertIsNone(lcd.sub)
        with self.assertRaises(ValueError):NativeLCD('0416:5302@other')

    @patch('screen_forge.native_lcd.time.sleep')
    def test_revision_407_passive_probe(self,sleep):
        transport=Mock(firmware=0x0407)
        transport.passive_probe.return_value=b'\xda\xdb\xdc\xdd\x00\x3a'
        lcd=NativeLCD('0416:5302',lambda:transport)
        with self.assertRaises(RuntimeError):lcd.connect()
        transport.write.assert_not_called()
        transport.close.assert_called_once()
        transport.reset_mock()
        transport.passive_probe.return_value=b''
        transport.read.return_value=response()
        self.assertEqual(lcd.connect(),SIZE)
        transport.write.assert_called_once_with(init_report())
        lcd.disconnect()

if __name__=='__main__':unittest.main()
