"""Direct WinUSB/libusb path for the 1280x480 Type-2 LCD.

Wire-format reference: thermalright-trcc-linux 9.12.10 (GPL-3.0-or-later),
https://github.com/Lexonight1/thermalright-trcc-linux. This small implementation
uses the observed protocol fields, not the TRCC runtime or its source code.
"""
from io import BytesIO
import struct
import time
from PIL import Image

KEY = "0416:5302"
MAGIC = bytes.fromhex("da db dc dd")
REPORT = 512
SIZE = (1280, 480)


def init_report():
    return struct.pack("<4sIIII", MAGIC, 0, 0, 1, 0).ljust(REPORT, b"\0")


def panel_identity(reply):
    if len(reply) < 20 or reply[:4] != MAGIC or reply[12] != 1:
        raise RuntimeError("LCD identity was not confirmed; use the legacy backend.")
    sub, pm = reply[4:6]
    if pm != 128 or sub not in (1, 2):
        raise RuntimeError(f"Unsupported native panel identity PM={pm} SUB={sub}; use legacy.")
    return sub


def jpeg_reports(image, sub):
    if image.size != SIZE:
        raise ValueError("Native frame must match negotiated 1280x480 resolution")
    if sub not in (1, 2):
        raise ValueError("Unsupported panel orientation")
    image = image.convert("RGB")
    if sub == 2:
        image = image.transpose(Image.Transpose.ROTATE_270)
    for quality in (85, 75, 65, 50, 35, 20):
        buf = BytesIO()
        image.save(buf, "JPEG", quality=quality)
        payload = buf.getvalue()
        if len(payload) < 450000:
            break
    else:
        raise RuntimeError("JPEG exceeds panel frame limit")
    header = struct.pack("<4sHHHHII", MAGIC, 2, 0, *SIZE, 2, len(payload))
    packet = header + payload
    packet += bytes((-len(packet)) % REPORT)
    return (packet[i:i+REPORT] for i in range(0, len(packet), REPORT))


def select_interface(config):
    """Type-2 panels can expose interrupt rather than bulk report endpoints.

    Prefer interface zero, as used by the existing working transport. Accept
    another interface only when it has a single unambiguous data endpoint pair.
    Never select control or isochronous endpoints.
    """
    candidates = []
    observed = []
    for interface in config:
        if interface.bAlternateSetting != 0:
            continue
        endpoints = [(ep.bEndpointAddress, ep.bmAttributes & 3) for ep in interface]
        observed.append((interface.bInterfaceNumber, endpoints))
        addresses = {address for address, kind in endpoints if kind in (2, 3)}
        out = [ep for ep in addresses if not ep & 0x80]
        inp = [ep for ep in addresses if ep & 0x80]
        if len(out) == len(inp) == 1:
            candidates.append((interface.bInterfaceNumber, out[0], inp[0]))
    primary = [candidate for candidate in candidates if candidate[0] == 0]
    if len(primary) == 1:
        return primary[0]
    if len(candidates) == 1:
        return candidates[0]
    raise RuntimeError(f"Cannot identify a unique LCD data interface: {observed}")


class UsbTransport:
    """Claim only a matching bulk interface; never reset or change drivers/config."""
    def __init__(self):
        self.device = None
        self.interface = None
        self.util = None
        self.ep_out = self.ep_in = None
        self.firmware = None

    def open(self):
        try:
            import usb.core
            import usb.util
            import libusb_package
        except ImportError as exc:
            raise RuntimeError("Install native USB support using Setup-Native-LCD.cmd") from exc
        self.util = usb.util
        backend = libusb_package.get_libusb1_backend()
        if backend is None:
            raise RuntimeError("Native libusb backend unavailable")
        devices = list(usb.core.find(find_all=True, idVendor=0x0416, idProduct=0x5302, backend=backend))
        if len(devices) != 1:
            raise RuntimeError(f"Expected exactly one native LCD; found {len(devices)}. Use legacy for multiple panels.")
        self.device = devices[0]
        self.firmware = self.device.bcdDevice
        config = self.device.get_active_configuration()
        number,self.ep_out,self.ep_in = select_interface(config)
        usb.util.claim_interface(self.device, number)
        self.interface = number

    def write(self, report, timeout=1000):
        transferred = self.device.write(self.ep_out, report, timeout=timeout)
        # Windows HID can count its additional report-ID byte. Do not reject
        # that full report, but never continue after a truncated payload.
        if transferred not in (len(report), len(report)+1):
            raise RuntimeError(f"Incomplete LCD USB write: {transferred} of {len(report)} bytes transferred (endpoint 0x{self.ep_out:02x})")

    def read(self):
        return bytes(self.device.read(self.ep_in, REPORT, timeout=5000))

    def passive_probe(self):
        import usb.core
        try:
            return self.read()
        except usb.core.USBTimeoutError:
            return b""

    def close(self):
        device, interface = self.device, self.interface
        self.device = self.interface = None
        if device is not None:
            try:
                if interface is not None:
                    self.util.release_interface(device, interface)
            finally:
                self.util.dispose_resources(device)


class NativeLCD:
    def __init__(self, key, transport_factory=UsbTransport):
        if key.strip().lower() != KEY:
            raise ValueError("Native mode currently supports one 0416:5302 panel only")
        self.transport = transport_factory()
        self.sub = None

    def connect(self):
        try:
            self.transport.open()
            # Revision 4.07 also exists on streaming-only firmware. Give it
            # a chance to identify itself without sending a command first.
            if self.transport.firmware == 0x0407:
                time.sleep(3)
                if self.transport.passive_probe():
                    raise RuntimeError("Unsolicited LCD data: streaming firmware is not supported in native mode. Use legacy.")
            time.sleep(.05)
            self.transport.write(init_report())
            time.sleep(.2)
            self.sub = panel_identity(self.transport.read())
            return SIZE
        except Exception:
            self.disconnect()
            raise

    def send(self, image):
        if self.sub is None:
            raise RuntimeError("Native LCD is not connected")
        deadline = time.monotonic() + 5
        for report in jpeg_reports(image, self.sub):
            if time.monotonic() >= deadline:
                raise RuntimeError("LCD frame transfer timed out")
            self.transport.write(report)
        time.sleep(.001)

    def disconnect(self):
        self.sub = None
        self.transport.close()
