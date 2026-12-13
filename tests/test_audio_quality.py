import tempfile
import unittest
import wave
from pathlib import Path
from atsn.audio_quality import digital_silence
from atsn.schema import transcript


class AudioQualityTests(unittest.TestCase):
    def test_exact_silence_warning_retains_text_and_padding_protects_boundary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.wav"
            with wave.open(str(path), "wb") as audio:
                audio.setparams((1, 2, 1000, 0, "NONE", "not compressed"))
                audio.writeframes(b"\x01\x00" * 500 + bytes(3000))
            source = transcript([{"start": .1, "end": .2, "text": "Very quiet speech"},
                                 {"start": .55, "end": .65, "text": "Boundary speech"},
                                 {"start": 1, "end": 1.3, "text": "Hallucinated text"},
                                 {"start": 1.5, "end": 1.6, "text": ""}], 2)
            original_hash = source["sha256"]
            result = digital_silence(path, source)
            self.assertEqual(result["segment_ids"], ["s000003"])
            self.assertEqual(result["warning_count"], 1)
            self.assertEqual(source["sha256"], original_hash)
            self.assertEqual(source["segments"][2]["text"], "Hallucinated text")

    def test_nonzero_sample_is_not_classified_as_silence(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.wav"
            with wave.open(str(path), "wb") as audio:
                audio.setparams((1, 2, 1000, 0, "NONE", "not compressed"))
                audio.writeframes(bytes(999) + b"\x01" + bytes(1000))
            source = transcript([{"start": 0, "end": 1, "text": "Quiet"}], 1)
            self.assertEqual(digital_silence(path, source)["warning_count"], 0)
