"""Playback-monitor audio analysis. Audio stays in memory on the PC."""
import math
import importlib.util
import os
import selectors
import shutil
import subprocess
import sys
import time
from array import array
from threading import Event, Lock, Thread

RATE = 16000
BLOCK_BYTES = 320 * 2 * 2  # 20 ms of stereo, signed 16-bit PCM.


class AudioEnvelope:
    def __init__(self, rate=RATE, channels=2):
        self.rate = rate
        self.channels = channels
        self.level = 0.0
        self.low = [0.0] * channels
        self.waveform = []

    def update(self, pcm):
        if not pcm or len(pcm) % (2 * self.channels):
            raise ValueError('Expected complete interleaved s16le samples')
        samples = array('h')
        samples.frombytes(pcm)
        if sys.byteorder != 'little':
            samples.byteswap()
        # Capture 320 mono values per 20 ms block for the LCD.
        frames = len(samples) // self.channels
        self.waveform = [sum(samples[i*self.channels:(i+1)*self.channels]) / (32768*self.channels)
                         for i in (min(frames-1, j*frames//320) for j in range(320))]
        full, bass = 0.0, 0.0
        alpha = 1 - math.exp(-2 * math.pi * 180 / self.rate)
        for i, sample in enumerate(samples):
            value = sample / 32768.0
            channel = i % self.channels
            self.low[channel] += alpha * (value - self.low[channel])
            full += value * value
            bass += self.low[channel] ** 2
        rms = math.sqrt(full / len(samples))
        low_rms = math.sqrt(bass / len(samples))
        target = min(1.0, max(rms * 3, low_rms * 6)) if rms > 0.002 else 0.0
        blend = 0.65 if target > self.level else 0.1
        self.level += blend * (target - self.level)
        return self.level


class MusicMonitor:
    def __init__(self):
        self.lock = Lock()
        self.stop_event = Event()
        self.thread = None
        self.level = 0.0
        self.error = None
        self.source = None
        self.process = None
        self.waveform = []
        self.visual_time = 0.0
        self.visual_until = 0.0

    def visual_active(self):
        return time.monotonic() < self.visual_until

    def visual_snapshot(self):
        with self.lock:
            fresh = time.monotonic() - self.visual_time < .3
            return (list(self.waveform), self.level) if fresh else ([], 0.0)

    def available(self):
        if sys.platform == 'win32':
            return importlib.util.find_spec('pyaudiowpatch') is not None
        return bool(shutil.which('parec') and shutil.which('pactl'))

    def start(self):
        with self.lock:
            if self.thread and self.thread.is_alive():
                return
            if not self.available():
                if sys.platform == 'win32':
                    raise RuntimeError('Windows music requires PyAudioWPatch; run Setup.cmd')
                raise RuntimeError('Music mode requires parec and pactl (install libpulse on CachyOS)')
            self.stop_event.clear()
            self.error = None
            self.thread = Thread(target=self._run_windows if sys.platform == 'win32' else self._run, name='ScreenForgeMusic', daemon=True)
            self.thread.start()

    def sample(self):
        with self.lock:
            return self.level

    def status(self):
        with self.lock:
            return dict(available=self.available(), active=bool(self.thread and self.thread.is_alive()),
                        level=self.level, error=self.error, source=self.source)

    def close(self):
        self.stop_event.set()
        with self.lock:
            process = self.process
        if process and process.poll() is None:
            try:
                process.terminate()
            except ProcessLookupError:
                pass
        if self.thread:
            self.thread.join(timeout=5)
        with self.lock:
            self.level = 0.0
            self.error = None
            self.source = None
            self.waveform = []
            self.visual_time = 0.0

    def _default_sink(self):
        result = subprocess.run(['pactl', 'get-default-sink'], capture_output=True,
                                text=True, check=True, timeout=2)
        name = result.stdout.strip()
        if not name:
            raise RuntimeError('No default playback device')
        return name

    def _run(self):
        while not self.stop_event.is_set():
            process = None
            try:
                sink = self._default_sink()
                # This special source explicitly selects playback, never the microphone.
                process = subprocess.Popen(['parec', '--device=@DEFAULT_MONITOR@', '--raw',
                    '--client-name=Screen Forge', '--stream-name=Screen Forge Music',
                    '--format=s16le', '--rate=16000', '--channels=2', '--latency-msec=50'],
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
                with self.lock:
                    self.process = process
                    self.source = sink
                    self.error = None
                envelope = AudioEnvelope()
                buffer = bytearray()
                last_frame = time.monotonic()
                next_device_check = last_frame + 3
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout, selectors.EVENT_READ)
                    while not self.stop_event.is_set():
                        if process.poll() is not None:
                            raise RuntimeError('Playback monitor disconnected')
                        for key, _ in selector.select(timeout=0.1):
                            chunk = os.read(key.fd, 4096)
                            if not chunk:
                                raise RuntimeError('Playback monitor closed')
                            buffer.extend(chunk)
                            while len(buffer) >= BLOCK_BYTES:
                                pcm = bytes(buffer[:BLOCK_BYTES])
                                del buffer[:BLOCK_BYTES]
                                value = envelope.update(pcm)
                                with self.lock:
                                    self.level = value
                                    self.waveform = envelope.waveform
                                    self.visual_time = time.monotonic()
                                last_frame = time.monotonic()
                        if time.monotonic() - last_frame > 0.3:
                            with self.lock:
                                self.level = 0.0
                        if time.monotonic() >= next_device_check:
                            if self._default_sink() != sink:
                                break  # Reopen against the new default speaker/headphones.
                            next_device_check = time.monotonic() + 3
            except Exception as error:
                if not self.stop_event.is_set():
                    with self.lock:
                        self.level = 0.0
                        self.error = f'Playback audio unavailable; retrying: {error}'
            finally:
                if process:
                    if process.poll() is None:
                        try:
                            process.terminate()
                        except ProcessLookupError:
                            pass
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    if process.stdout:
                        process.stdout.close()
                with self.lock:
                    self.process = None
                    self.level = 0.0
            if self.stop_event.wait(1):
                break

    def _run_windows(self):
        import pyaudiowpatch as pa
        while not self.stop_event.is_set():
            try:
                with pa.PyAudio() as audio:
                    device = audio.get_default_wasapi_loopback()
                    if not device.get('isLoopbackDevice'):
                        raise RuntimeError('Default playback loopback device unavailable')
                    channels = int(device['maxInputChannels'])
                    rate = int(device['defaultSampleRate'])
                    if channels < 1 or rate < 1:
                        raise RuntimeError('Invalid playback audio format')
                    envelope = AudioEnvelope(rate, channels)
                    latest = [time.monotonic()]
                    callback_error = [None]

                    def callback(data, frames, timing, flags):
                        if self.stop_event.is_set():
                            return (None, pa.paComplete)
                        try:
                            value = envelope.update(data)
                            with self.lock:
                                self.level = value
                                self.waveform = envelope.waveform
                                self.visual_time = time.monotonic()
                            latest[0] = time.monotonic()
                            return (None, pa.paContinue)
                        except Exception as error:
                            callback_error[0] = error
                            return (None, pa.paAbort)

                    with self.lock:
                        self.source = device['name']
                        self.error = None
                    with audio.open(format=pa.paInt16, channels=channels, rate=rate,
                                    input=True, input_device_index=device['index'],
                                    frames_per_buffer=max(1, rate // 50),
                                    stream_callback=callback) as stream:
                        next_check = time.monotonic() + 3
                        while not self.stop_event.wait(0.1):
                            if callback_error[0] is not None:
                                raise RuntimeError(str(callback_error[0]))
                            if not stream.is_active():
                                raise RuntimeError('Playback monitor disconnected')
                            now = time.monotonic()
                            if now - latest[0] > 0.3:
                                with self.lock:
                                    self.level = 0.0
                            if now >= next_check:
                                # Refresh PortAudio's endpoint inventory for output changes.
                                with pa.PyAudio() as probe:
                                    current = probe.get_default_wasapi_loopback()
                                if (current['name'], current['defaultSampleRate'], current['maxInputChannels']) != (
                                        device['name'], device['defaultSampleRate'], device['maxInputChannels']):
                                    break
                                next_check = now + 3
            except Exception as error:
                if not self.stop_event.is_set():
                    with self.lock:
                        self.error = f'Playback audio unavailable; retrying: {error}'
            finally:
                with self.lock:
                    self.level = 0.0
            if self.stop_event.wait(1):
                break

