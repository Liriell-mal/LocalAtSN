"""Synthetic PDF integration regressions; run with the approved bridge Python.

Separate from the stdlib suite because actual rendering loads reviewed ReportLab.
No recording, private job, ASR or inference is used. Current sample PDFs go to work/.
"""
import copy
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from atsn.document import build_document, content, original_document
from atsn.engine import Manager
from atsn.pdf import render, _FontMarkup
from atsn.schema import transcript, fingerprint
from atsn.server import export_path
from atsn.storage import Store, write
from atsn.thematic import source_spans, reference
from evaluation.check_pdfs import inspect_pdf

TEXT = ('Synthetic French: été, naïve. Thai: \u0e01\u0e34. '
        'CJK: \u53b2 / \u5440 / \u5bb3. Existing replacement symbols: \ufffd / \ufffd. '
        'Literal markup: <b>unchanged</b> & (parentheses).')
POINTS = (0x0E34, 0x53B2, 0x5440, 0x5BB3, 0xFFFD)


def notes_fixture(source, text=TEXT, title='Synthetic symbols \u53b2'):
    refs = [reference(s) for s in source_spans(source, 'segments')]
    notes = {'schema': 'localatsn.notes.v2', 'source_granularity': 'segments',
             'architecture': 'synthetic-pdf-test', 'source_sha256': source['sha256'],
             'sections': [{'title': title, 'passages': [{'text': text, 'sources': refs,
                          'provenance': 'ai-reconstructed-unverified'}]}],
             'coverage': [{'unit': r['id'], 'source_id': r['source_id'], 'topic': title,
                          'disposition': 'cited_not_semantically_verified'} for r in refs],
             'warnings': [], 'fallback_used': False}
    notes['sha256'] = fingerprint(notes)
    return notes


class UnicodePDFTests(unittest.TestCase):
    def setUp(self):
        self.source = transcript([{'start': 0, 'end': 5, 'text': TEXT}], 5, 'fr')
        self.notes = notes_fixture(self.source)

    def inspect(self, data, expected, sample=None):
        result = inspect_pdf(data)
        self.assertGreater(result['pages'], 0)
        normalized = ' '.join(result['text'].split())
        self.assertIn(' '.join(expected.split()), normalized)
        if sample:
            (ROOT/'work'/('pdf-unicode-' + sample + '.pdf')).write_bytes(data)
        return result

    def test_transcript_reproduced_codepoints_survive_embedding(self):
        before = copy.deepcopy(self.source)
        data = render(self.source)
        result = self.inspect(data, TEXT, 'transcript')
        for cp in POINTS:
            self.assertEqual(result['text'].count(chr(cp)), TEXT.count(chr(cp)))
        self.assertIn(b'/FontFile2', data)
        self.assertEqual(self.source, before)

    def test_notes_body_and_heading_preserve_characters(self):
        before = copy.deepcopy((self.source, self.notes))
        result = self.inspect(render(self.source, self.notes), TEXT, 'notes')
        self.assertIn(self.notes['sections'][0]['title'], result['text'])
        self.assertEqual((self.source, self.notes), before)

    def edited(self):
        original = original_document(self.source, self.notes)
        blocks = []
        for i, (kind, bold, italic) in enumerate([
                ('heading', False, False), ('paragraph', True, False),
                ('bullet', False, True), ('number', True, True)]):
            blocks.append({'id': 'manual' + str(i), 'kind': kind,
                           'level': 2 if kind == 'heading' else 0, 'origins': [],
                           'runs': [{'text': f'Edited {i}: ' + TEXT, 'bold': bold, 'italic': italic}]})
        return build_document(original, blocks, 1)

    def test_edited_formats_markup_and_versions_are_preserved(self):
        edited = self.edited()
        before = copy.deepcopy((self.source, self.notes, edited))
        result = self.inspect(render(self.source, self.notes, document=edited), TEXT, 'edited')
        self.assertIn(self.source['sha256'], result['text'])
        self.assertIn(edited['sha256'], result['text'])
        for i in range(4):
            self.assertIn('Edited ' + str(i) + ':', result['text'])
        fonts = {r['font'].split('+')[-1] for r in result['font_runs']}
        self.assertTrue({'Arial-BoldMT', 'Arial-ItalicMT', 'Arial-BoldItalicMT'} <= fonts)
        self.assertTrue(any('Tahoma-Bold' in name for name in fonts))
        self.assertTrue(any('JhengHeiBold' in name for name in fonts))
        self.assertEqual((self.source, self.notes, edited), before)

    def test_source_only_unsupported_character_does_not_block_notes(self):
        source = transcript([{'start': 0, 'end': 1, 'text': 'Synthetic source \u0378'}], 1, 'en')
        notes = notes_fixture(source, 'Readable synthetic notes.', 'Synthetic notes')
        with self.assertRaisesRegex(ValueError, 'PDF_FONT_UNSUPPORTED_CHARACTER_EXPORT_JSON'):
            render(source)
        self.inspect(render(source, notes), 'Readable synthetic notes.')

    def test_unused_ai_text_does_not_block_edited_export(self):
        notes = notes_fixture(self.source, 'Synthetic original \u0378', 'Synthetic notes')
        original = original_document(self.source, notes)
        blocks = [content(b) for b in original['blocks']]
        blocks[-1]['runs'][0]['text'] = 'Readable user edit.'
        edited = build_document(original, blocks, 1)
        with self.assertRaisesRegex(ValueError, 'PDF_FONT_UNSUPPORTED_CHARACTER_EXPORT_JSON'):
            render(self.source, notes)
        self.inspect(render(self.source, notes, document=edited), 'Readable user edit.')

    def test_missing_fallback_does_not_drop_or_replace_characters(self):
        load = _FontMarkup._load
        def only_arial(fonts, name, filename):
            return load(fonts, name, filename) if name.startswith('AtSNArial') else None
        before = copy.deepcopy(self.source)
        with patch.object(_FontMarkup, '_load', only_arial):
            with self.assertRaisesRegex(ValueError, 'PDF_FONT_UNSUPPORTED_CHARACTER_EXPORT_JSON'):
                render(self.source)
        self.assertEqual(self.source, before)
        for char in ('\u0378', '\U00020000'):
            source = transcript([{'start': 0, 'end': 1, 'text': 'Synthetic ' + char}], 1)
            with self.assertRaisesRegex(ValueError, 'PDF_FONT_UNSUPPORTED_CHARACTER_EXPORT_JSON'):
                render(source)

    def test_restricted_embedding_permissions_are_rejected(self):
        fonts = _FontMarkup()
        for flags in (2, 4, 0x108, 0x208):
            with self.subTest(flags=flags):
                fake_font = Mock()
                fake_font.face.get_table.return_value = b'\x00' * 8 + struct.pack('>H', flags)
                fonts.font_type = Mock(return_value=fake_font)
                with self.assertRaisesRegex(ValueError, 'PDF_FONT_EMBEDDING_NOT_ALLOWED'):
                    fonts._load('SyntheticRestricted' + str(flags), 'arial.ttf')

    def test_saved_job_pdf_regeneration_keeps_edits_without_asr_or_llm(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'work') as temporary:
            store = Store(Path(temporary)/'jobs')
            identifier = store.create('synthetic.json', 'automatic', 'not-used')['id']
            path = store.job(identifier)
            for name, value in [('raw.json', self.source), ('transcript-v0.json', self.source),
                                ('transcript.json', self.source), ('notes.json', self.notes),
                                ('notes-edited.json', self.edited())]:
                write(path/name, value)
            originals = {p.name: p.read_bytes() for p in path.glob('*.json') if p.name != 'job.json'}
            store.update(identifier, transcript=True, notes=True, status='error',
                         error='PDF_FONT_UNSUPPORTED_CHARACTER_EXPORT_JSON')
            manager = Manager(store)
            stages = []
            original_stage = manager._stage
            def pdf_stage(job, stage):
                self.assertIn(stage, {'transcript_pdf', 'notes_pdf'})
                stages.append(stage)
                return original_stage(job, stage)
            try:
                with patch.object(manager, '_stage', pdf_stage):
                    manager._run(identifier, pdf_only=True)
                self.assertEqual(stages, ['transcript_pdf', 'notes_pdf'])
                self.assertEqual(store.get(identifier)['status'], 'complete')
                self.assertIsNone(store.get(identifier)['error'])
                self.assertTrue(path.is_dir())
                for name, raw in originals.items():
                    self.assertEqual((path/name).read_bytes(), raw)
                self.inspect(export_path(path, 'transcript.pdf').read_bytes(), TEXT)
                result = self.inspect(export_path(path, 'notes.pdf').read_bytes(), TEXT)
                self.assertIn('Edited 3:', result['text'])
            finally:
                manager.close()


if __name__ == '__main__':
    from atsn.security import offline
    from atsn.localasr import approved_imports
    offline()
    approved_imports()
    unittest.main(verbosity=2)
