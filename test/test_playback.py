import os
import sys
import types
import unittest
from unittest import mock

from pydub import AudioSegment
from pydub import playback
from pydub.generators import Sine


def fake_pyaudio_module():
    """A stand-in for the pyaudio package that records what is played."""
    module = types.ModuleType("pyaudio")
    # the constants PortAudio uses
    module.paFloat32 = 1
    module.paInt32 = 2
    module.paInt24 = 4
    module.paInt16 = 8
    module.paInt8 = 16
    module.paUInt8 = 32
    module.instances = []

    class Stream(object):
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            self.written = []
            self.closed = False

        def write(self, data):
            self.written.append(bytes(data))

        def stop_stream(self):
            pass

        def close(self):
            self.closed = True

    class PyAudio(object):
        def __init__(self):
            self.streams = []
            self.terminated = False
            module.instances.append(self)

        def get_format_from_width(self, width, unsigned=True):
            # same mapping as pyaudio.get_format_from_width
            if width == 1:
                return module.paUInt8 if unsigned else module.paInt8
            return {2: module.paInt16, 3: module.paInt24,
                    4: module.paFloat32}[width]

        def open(self, **kwargs):
            stream = Stream(**kwargs)
            self.streams.append(stream)
            return stream

        def terminate(self):
            self.terminated = True

    module.PyAudio = PyAudio
    return module


class PyAudioPlaybackTests(unittest.TestCase):

    def play(self, seg):
        fake = fake_pyaudio_module()
        with mock.patch.dict(sys.modules, {"pyaudio": fake}):
            playback._play_with_pyaudio(seg)
        self.assertEqual(len(fake.instances), 1)
        pa = fake.instances[0]
        self.assertTrue(pa.terminated)
        self.assertEqual(len(pa.streams), 1)
        stream = pa.streams[0]
        self.assertTrue(stream.closed)
        self.assertEqual(stream.kwargs["channels"], seg.channels)
        self.assertEqual(stream.kwargs["rate"], seg.frame_rate)
        return fake, stream.kwargs["format"], b"".join(stream.written)

    def test_16_bit_samples_are_played_unchanged(self):
        seg = Sine(440).to_audio_segment(duration=600).set_channels(2)
        fake, format, played = self.play(seg)
        self.assertEqual(format, fake.paInt16)
        self.assertEqual(played, seg.raw_data)

    def test_8_bit_samples_are_converted_to_unsigned(self):
        seg = Sine(440).to_audio_segment(duration=600).set_sample_width(1)
        fake, format, played = self.play(seg)
        self.assertEqual(format, fake.paUInt8)
        # signed -> unsigned: add 128, i.e. flip the top bit of every byte
        self.assertEqual(played, bytes(b ^ 0x80 for b in seg.raw_data))
        self.assertEqual(bytes(b ^ 0x80 for b in [0x80, 0xFF, 0x00, 0x7F]),
                         b"\x00\x7f\x80\xff")


if __name__ == "__main__":
    unittest.main()
