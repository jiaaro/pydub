import unittest
from array import array

from pydub import AudioSegment
from pydub.utils import get_array_type, get_min_max_value

try:
    import numpy as np
    from scipy.signal import butter, sosfilt
    from pydub import scipy_effects
except ImportError:
    scipy_effects = None


@unittest.skipIf(scipy_effects is None, "optional scipy dependency unavailable")
class ScipyFilterTests(unittest.TestCase):
    def test_filters_clip_before_integer_conversion(self):
        filters = (
            ("lowpass", 3000, lambda seg: seg.low_pass_filter(3000)),
            ("highpass", 300, lambda seg: seg.high_pass_filter(300)),
            ("band", [100, 3000], lambda seg: seg.band_pass_filter(100, 3000)),
        )
        for bits in (8, 16, 24, 32):
            input_lo, input_hi = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
            # Synthetic alternating steps, not an external audio recording.
            steps = [int(input_hi * .95)] * 110 + [int(input_lo * .95)] * 110
            if bits == 24:
                raw = b"".join(sample.to_bytes(3, "little", signed=True) for sample in steps) * 40
            else:
                raw = (array(get_array_type(bits), steps) * 40).tobytes()
            mono = AudioSegment(raw, sample_width=bits // 8,
                                frame_rate=44100, channels=1)
            # pydub promotes input PCM24 to its supported PCM32 representation.
            self.assertEqual(mono.sample_width, 4 if bits == 24 else bits // 8)
            lo, hi = get_min_max_value(mono.sample_width * 8)
            samples = mono.get_array_of_samples()
            for kind, freq, apply in filters:
                with self.subTest(bits=bits, kind=kind):
                    sos = butter(5, np.asarray(freq) / 22050, btype=kind, output="sos")
                    signal = sosfilt(sos, samples)
                    self.assertTrue(np.any((signal < lo) | (signal > hi)))
                    expected = np.clip(signal, lo, hi).astype(mono.array_type)
                    actual = apply(mono)
                    np.testing.assert_array_equal(actual.get_array_of_samples(), expected)
                    stereo = AudioSegment.from_mono_audiosegments(mono, mono.invert_phase())
                    result = apply(stereo)
                    for source, output in zip(stereo.split_to_mono(), result.split_to_mono()):
                        channel = sosfilt(sos, source.get_array_of_samples())
                        np.testing.assert_array_equal(output.get_array_of_samples(),
                                                      np.clip(channel, lo, hi).astype(mono.array_type))
                    self.assertEqual((result.channels, result.sample_width, result.frame_rate),
                                     (2, mono.sample_width, mono.frame_rate))


if __name__ == "__main__":
    unittest.main()
