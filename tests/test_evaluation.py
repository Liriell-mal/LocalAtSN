import unittest
from evaluation.e2e import corrected_allocation_present


class WorkflowEvidenceTests(unittest.TestCase):
    def test_corrected_amount_accepts_actual_french_words_and_rejects_wrong_amount(self):
        self.assertTrue(corrected_allocation_present('quatre-vingt-deux mille sept cent trente et un euros'))
        self.assertTrue(corrected_allocation_present('82\u202f731 euros'))
        self.assertFalse(corrected_allocation_present('quatre-vingt-deux mille sept cent treize euros'))
        self.assertFalse(corrected_allocation_present('82713 euros; 827310 euros'))

    def test_corrected_amount_accepts_english_grouping_and_words(self):
        self.assertTrue(corrected_allocation_present('82,731 euros'))
        self.assertTrue(corrected_allocation_present('eighty-two thousand seven hundred and thirty-one euros'))
        self.assertTrue(corrected_allocation_present('eighty two thousand seven hundred thirty one euros'))
        self.assertFalse(corrected_allocation_present('82,713 euros; 82,731,000 euros'))
        self.assertFalse(corrected_allocation_present('eighty-two thousand seven hundred and thirteen euros'))
