import copy
import json
import unittest
from unittest.mock import patch
from atsn.context_blocks import build, restore
from atsn.contextual import reconstruct, outcome
from atsn.schema import transcript
from atsn.thematic import verify
from atsn.inference import Ollama, ModelRequestError, diagnostics
from atsn.budget import budget


def source(texts):
    return transcript([{'start': i, 'end': i+1, 'text': t} for i, t in enumerate(texts)], len(texts), 'en')


class Model:
    context = 32768
    identity = {'name': 'test-only'}
    def __init__(self): self.calls = []
    def generate(self, system, prompt, output_tokens, schema):
        value = json.loads(prompt); self.calls.append(value)
        if 'draft' in value: return {**value['draft'], 'issues': []}
        return {'sections': [{'title': 'Budget', 'paragraphs': [
            {'text': 'The budget remains conditional.', 'source_ids': [s['id'] for s in value['segments']]}]}]}


class ContextTests(unittest.TestCase):
    def test_acceptance_links_do_not_confuse_resegmented_ids(self):
        from evaluation.prepare_rc2_review import gold_origins
        original=source(['First original sentence.','Second original sentence.'])
        fine=source(['First','original sentence. Second original sentence.'])
        self.assertEqual(gold_origins(fine,original,[{'source_id':'s000002','offset':[0,18]}]),{'s000001'})
        self.assertEqual(gold_origins(fine,original,[{'source_id':'s000002','offset':[19,44]}]),{'s000002'})

    def test_compact_display_does_not_span_uncited_gaps(self):
        from atsn.references import label
        refs=[{'source_id':f's{i:06}', 'start':i, 'end':i+1} for i in [1,2,2,4]]
        self.assertEqual(label(refs),'s000001–s000002 [00:00:01–00:00:03]; s000004 [00:00:04–00:00:05]')
    def test_exact_unicode_roundtrip_whitespace_empty_and_oversized(self):
        original = source(['', '  Prix: 12.5 euros.\n', 'é漢' * 1800, '\t no decision.  ', ''])
        before = copy.deepcopy(original); mapping = build(original)
        self.assertEqual(original, before)
        self.assertEqual(restore(mapping), {s['id']: s['text'] for s in original['segments']})
        self.assertEqual(mapping, build(original))
        self.assertTrue(all(len(b['text'].encode()) <= 1600 for b in mapping['blocks']))
        for b in mapping['blocks']:
            for r in b['sources']:
                s = next(s for s in original['segments'] if s['id'] == r['source_id'])
                self.assertEqual((r['start'], r['end']), (s['start'], s['end']))
                self.assertEqual(r['text'], s['text'][slice(*r['offset'])])

    def test_resegmentation_does_not_change_context_text(self):
        text = 'A conditional proposal with 14 days to reply. No agreement was reached.'
        coarse = build(source([text]))
        fine = build(source(text.split(' ')))
        self.assertEqual([b['text'] for b in coarse['blocks']], [b['text'] for b in fine['blocks']])

    def test_sentence_boundary_not_decimal_and_no_overlap(self):
        mapping = build(source(['Price 12.50 euros. ' + 'The qualified second sentence. '*7]), 70)
        self.assertEqual(mapping['blocks'][0]['text'], 'Price 12.50 euros. The qualified second sentence. ')
        self.assertTrue(all(a['range'][1] == b['range'][0] for a,b in zip(mapping['blocks'], mapping['blocks'][1:])))

    def test_compact_generation_expands_exact_references_for_editor(self):
        original = source(['The budget', 'remains conditional.'])
        model = Model(); notes = reconstruct(original, model)
        self.assertEqual(model.calls[0]['segments'][0]['id'], 'b1')
        self.assertEqual({r['source_id'] for r in notes['sections'][0]['passages'][0]['sources']}, {'s000001','s000002'})
        self.assertIsNone(verify(original, notes)['semantic_recall'])
        model.calls.append({'later_screen':'must not change the frozen generated document'})
        self.assertIsNone(verify(original, notes)['semantic_recall'])
        bad = copy.deepcopy(notes); bad.pop('sha256'); bad['sections'][0]['passages'][0]['sources'][0]['offset'][1] += 1
        with self.assertRaisesRegex(ValueError, 'REFERENCE'): verify(original, bad)

    def test_timeout_stops_remaining_calls_and_labels_full_fallback_failed(self):
        class Timeout(Model):
            def generate(self, *args):
                self.calls.append('timeout')
                raise ModelRequestError('LOCAL_MODEL_TIMEOUT', {})
        model = Timeout(); original = source(['A substantive condition. '*500])
        notes = reconstruct(original, model)
        self.assertEqual(model.calls, ['timeout'])
        self.assertEqual(outcome(notes), ('extractive-fallback', 'failed'))
        verify(original, notes)

    def test_saturated_output_has_changed_budget_then_bounded_split(self):
        class Saturated(Model):
            def generate(self, system, prompt, output_tokens, schema):
                self.calls.append((prompt, output_tokens))
                raise ValueError('MODEL_OUTPUT_INCOMPLETE')
        model = Saturated(); original = source(['A detailed source qualification. '*130])
        notes = reconstruct(original, model)
        self.assertEqual(len(model.calls), len(set(model.calls)))
        self.assertEqual(len(model.calls), 4)
        self.assertIn('INFERENCE_FAILURE_BUDGET_EXHAUSTED',[w['code'] for w in notes['warnings']])
        self.assertLessEqual(len(model.calls), 4*len(build(original)['blocks']))
        self.assertEqual(notes['reconstruction_status'], 'failed')

    def test_schema_budget_and_failed_request_measurements(self):
        self.assertFalse(budget(4096, 's', 'p', 2000, {'enum':['x'*2000]})['fits'])
        model = Ollama('test', context=32768); model.identity = {}; model.preloaded = True
        with patch.object(model, 'request', side_effect=ModelRequestError('LOCAL_MODEL_HTTP_500', diagnostics(b'private source', 500))):
            with self.assertRaisesRegex(RuntimeError, 'HTTP_500'): model.generate('s', 'p')
        self.assertEqual(len(model.calls), 1)
        self.assertFalse(model.calls[0]['success'])
        self.assertNotIn('private source', json.dumps(model.calls))
        self.assertEqual(model.calls[0]['diagnostics']['reported_category'], 'unclassified')
