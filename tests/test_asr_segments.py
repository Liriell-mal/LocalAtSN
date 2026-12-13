import unittest
from types import SimpleNamespace
from evaluation.asr_segments_probe import split_at_pauses


def segment(text, values):
    words = [SimpleNamespace(start=a, end=b, word=t) for a, b, t in values]
    return SimpleNamespace(start=words[0].start, end=words[-1].end, text=text, words=words)


class ASRGroupingTests(unittest.TestCase):
    def test_long_pause_separates_sources_without_changing_words(self):
        value = segment(" No approval. Maybe tomorrow?", [(0, 1, " No"), (1, 2, " approval."),
                         (3600, 3601, " Maybe"), (3601, 3602, " tomorrow?")])
        result, warning = split_at_pauses(value)
        self.assertIsNone(warning)
        self.assertEqual([s["text"] for s in result], ["No approval.", "Maybe tomorrow?"])
        self.assertEqual([(s["start"], s["end"]) for s in result], [(0, 2), (3600, 3602)])

    def test_mismatch_keeps_complete_original(self):
        value = segment("The figure is 83, not 38.", [(0, 2, " The figure is 38.")])
        result, warning = split_at_pauses(value)
        self.assertIsNotNone(warning)
        self.assertEqual(result[0]["text"], "The figure is 83, not 38.")

    def test_short_pauses_do_not_fragment_sentences(self):
        value = segment("A conditional decision.", [(0, 1, "A"), (1.3, 2, " conditional"), (3, 4, " decision.")])
        result, warning = split_at_pauses(value)
        self.assertIsNone(warning); self.assertEqual(len(result), 1)
