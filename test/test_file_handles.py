import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from pydub import audio_segment
from pydub import utils

data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")



class CallerFileHandleTests(unittest.TestCase):
    """File objects passed in belong to the caller and must stay open;
    files pydub opens from a path must be closed again."""

    def test_files_opened_from_a_path_are_closed(self):
        opened = []

        def tracking_open(*args, **kwargs):
            f = open(*args, **kwargs)
            opened.append(f)
            return f

        raw = dict(sample_width=2, frame_rate=32000, channels=2)
        cases = [
            ("test1.wav", {}),
            ("test1.wav", {"format": "wav"}),
            ("test1.wav", {"start_second": 1, "duration": 1}),
            ("test1.mp3", {}),
            ("test1.raw", dict(raw, format="raw")),
            ("test1.raw", dict(raw, format="raw", start_second=1)),
        ]
        with mock.patch.object(utils, "open", tracking_open, create=True):
            for name, kwargs in cases:
                del opened[:]
                audio_segment.AudioSegment.from_file(
                    os.path.join(data_dir, name), **kwargs)
                self.assertTrue(opened, (name, kwargs))
                for f in opened:
                    self.assertTrue(f.closed, (name, kwargs))

    def test_from_file_leaves_the_file_open(self):
        for name, format in (("test1.wav", "wav"), ("test1.mp3", "mp3")):
            with open(os.path.join(data_dir, name), "rb") as f:
                seg = audio_segment.AudioSegment.from_file(f, format=format)
                self.assertFalse(f.closed)
                f.seek(0)
                again = audio_segment.AudioSegment.from_file(f, format=format)
                self.assertEqual(again.raw_data, seg.raw_data)

    def test_mediainfo_json_leaves_the_file_open(self):
        with open(os.path.join(data_dir, "test1.mp3"), "rb") as f:
            info = utils.mediainfo_json(f)
            self.assertFalse(f.closed)
        self.assertIn("audio", [s["codec_type"] for s in info["streams"]])

    def test_only_files_opened_here_are_closed(self):
        path = os.path.join(data_dir, "test1.wav")
        fd, close_fd = utils._fd_or_path_or_tempfile(path, "rb",
                                                     tempfile=False)
        try:
            self.assertTrue(close_fd)
        finally:
            fd.close()

        with open(path, "rb") as f:
            fd, close_fd = utils._fd_or_path_or_tempfile(f, "rb",
                                                         tempfile=False)
            self.assertIs(fd, f)
            self.assertFalse(close_fd)


if __name__ == "__main__":
    unittest.main()
