import unittest
from atsn.asr_regions import validate_regions


class SpeechRegionsTests(unittest.TestCase):
    def test_regions_preserve_original_timeline(self):
        regions = [{"start": 0, "end": 16000}, {"start": 16000*3600, "end": 16000*3601}]
        self.assertEqual(validate_regions(regions, 16000*18000), regions)

    def test_overlapping_out_of_order_or_out_of_audio_regions_are_rejected(self):
        invalid = [[{"start": -1, "end": 10}], [{"start": 5, "end": 4}],
                   [{"start": 0, "end": 101}], [{"start": 0, "end": 20}, {"start": 10, "end": 30}]]
        for regions in invalid:
            with self.subTest(regions=regions), self.assertRaisesRegex(ValueError, "INVALID_SPEECH_REGIONS"):
                validate_regions(regions, 100)
