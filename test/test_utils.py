import os
import subprocess
import sys
import unittest
from unittest import mock

from pydub import audio_segment
from pydub import utils


def environment_without_path():
    env = dict(os.environ)
    env.pop("PATH", None)
    return env


class WhichTests(unittest.TestCase):

    def test_which_without_path(self):
        with mock.patch.dict(os.environ, environment_without_path(),
                             clear=True):
            self.assertNotIn("PATH", os.environ)
            self.assertIsNone(utils.which("definitely-not-a-program-qwop"))

    def test_import_without_path(self):
        # importing pydub used to raise KeyError: 'PATH'
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        code = "from pydub import AudioSegment; print(AudioSegment.converter)"
        result = subprocess.run([sys.executable, "-c", code], cwd=root,
                                env=environment_without_path(),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(result.returncode, 0,
                         result.stderr.decode("utf-8", "replace"))
        self.assertIn(result.stdout.decode().strip(), ("ffmpeg", "avconv"))


class DefaultConverterTests(unittest.TestCase):

    def test_converter_is_looked_up_on_first_use(self):
        class Segment(object):
            converter = audio_segment._DefaultConverter()

        with mock.patch.object(audio_segment, "get_encoder_name",
                               return_value="my-ffmpeg") as lookup:
            self.assertEqual(lookup.call_count, 0)
            self.assertEqual(Segment.converter, "my-ffmpeg")
            self.assertEqual(Segment().converter, "my-ffmpeg")
            self.assertEqual(lookup.call_count, 1)

    def test_converter_can_still_be_assigned(self):
        class Segment(object):
            converter = audio_segment._DefaultConverter()

        seg = Segment()
        seg.converter = "/opt/ffmpeg/bin/ffmpeg"
        self.assertEqual(seg.converter, "/opt/ffmpeg/bin/ffmpeg")
        Segment.converter = "/usr/local/bin/ffmpeg"
        self.assertEqual(Segment.converter, "/usr/local/bin/ffmpeg")
        self.assertEqual(Segment().converter, "/usr/local/bin/ffmpeg")


class FailedProcess(object):
    returncode = 1

    def communicate(self, input=None):
        return b"", b"something went wrong"


class SupportedCodecsTests(unittest.TestCase):

    def test_failed_codec_query_returns_two_empty_sets(self):
        # get_supported_codecs is cached; test the undecorated function
        uncached = utils.get_supported_codecs.__wrapped__
        with mock.patch.object(utils, "Popen", return_value=FailedProcess()):
            self.assertEqual(uncached(), (set(), set()))

            # used to raise IndexError on the [] that was returned
            with mock.patch.object(utils, "get_supported_codecs", uncached):
                self.assertEqual(utils.get_supported_decoders(), set())
                self.assertEqual(utils.get_supported_encoders(), set())


if __name__ == "__main__":
    unittest.main()
