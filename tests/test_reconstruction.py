import copy
import json
import unittest
from atsn.schema import transcript, fingerprint
from atsn.thematic import source_spans, verify
from atsn.editorial import reconstruct, checked
from atsn.document import original_document


class Rewriter:
    context = 16384
    identity = {"name": "test-double-not-an-actual-model"}

    def __init__(self):
        self.calls = []

    def generate(self, system, prompt, output_tokens, schema):
        value = json.loads(prompt)
        if 'draft' in value:
            return {**value['draft'], 'issues': []}
        ids = [s['id'] for s in value['segments']]
        return {'sections': [
            {'title': 'Timing', 'paragraphs': [{'text': 'The target is two working days, with bank holidays excluded.', 'source_ids': ids}]},
            {'title': 'Scope', 'paragraphs': [{'text': 'Both policies retain an exception.', 'source_ids': [ids[0]]}]}]}



class ReconstructionTests(unittest.TestCase):
    def source(self):
        return transcript([{"start": 0, "end": 10, "text": "Um, two days. This covers both policies; keep the exception."},
                           {"start": 90, "end": 100, "text": "Bank holidays do not count."}], 100, "en")

    def test_multiple_units_per_segment_preserve_offsets_and_all_characters(self):
        source = self.source()
        spans = source_spans(source)
        self.assertGreater(len(spans), len(source["segments"]))
        for segment in source["segments"]:
            matched = [s for s in spans if s["source_id"] == segment["id"]]
            self.assertEqual("".join(s["text"] for s in matched), segment["text"])
            for s in matched:
                self.assertEqual(segment["text"][slice(*s["offset"])], s["text"])

    def test_reconstruction_combines_distant_sources_and_is_not_marked_verified(self):
        source = self.source(); notes = reconstruct(source, Rewriter())
        self.assertEqual(len(notes["sections"]), 2)
        paragraph = notes["sections"][0]["passages"][0]
        self.assertEqual({r["source_id"] for r in paragraph["sources"]}, {"s000001", "s000002"})
        self.assertNotIn(paragraph["text"], [s["text"] for s in source["segments"]])
        self.assertIsNone(verify(source, notes)["semantic_recall"])
        doc = original_document(source, notes)
        self.assertEqual(doc["blocks"][1]["verification"], "ai-reconstructed-unverified")

    def test_structural_citation_checks_do_not_claim_semantic_truth(self):
        source = self.source(); notes = reconstruct(source, Rewriter())
        notes["sections"][0]["passages"][0]["text"] = "An unsupported assertion with structurally valid references."
        notes.pop("sha256")
        self.assertIsNone(verify(source, notes)["factual_consistency"])
        notes["sections"][0]["passages"][0]["sources"][0]["offset"] = [0, 999]
        with self.assertRaisesRegex(ValueError, "REFERENCE"):
            verify(source, notes)

    def test_invalid_or_duplicate_headings_and_missing_accounting_are_rejected(self):
        source = self.source(); notes = reconstruct(source, Rewriter())
        for mutation in ("heading", "duplicate", "coverage"):
            bad = copy.deepcopy(notes); bad.pop("sha256")
            if mutation == "heading": bad["sections"][0]["title"] = "bad\nheading"
            if mutation == "duplicate": bad["sections"][1]["title"] = bad["sections"][0]["title"]
            if mutation == "coverage": bad["coverage"] = []
            with self.assertRaises(ValueError): verify(source, bad)

    def test_missing_and_invented_evidence_never_silently_pass(self):
        batch = source_spans(self.source(), 'segments')
        for value in ({'sections': []}, {'sections': [{'title': 'Timing', 'paragraphs':
                      [{'text': 'x', 'source_ids': ['invented']}]}]}):
            with self.assertRaises(ValueError): checked(value, batch)

    def test_generated_citation_trailers_are_removed_but_literal_ids_are_preserved(self):
        batch = source_spans(self.source(), 'segments')
        value = {'sections': [{'title': 'Timing', 'paragraphs': [
            {'text': 'Two days. [s000001] s000002', 'source_ids': ['s000001', 's000002']}]}]}
        self.assertEqual(checked(value, batch)['sections'][0]['paragraphs'][0]['text'], 'Two days.')
        batch[0]['text'] += ' The literal ticket identifier is s000002.'
        self.assertEqual(checked(value, batch)['sections'][0]['paragraphs'][0]['text'], value['sections'][0]['paragraphs'][0]['text'])
        value['sections'][0]['paragraphs'][0]['text'] = '[s000001]'
        with self.assertRaisesRegex(ValueError, 'EMPTY_RECONSTRUCTED_PARAGRAPH'):
            checked(value, source_spans(self.source(), 'segments'))

    def test_long_source_discovers_fresh_topics_and_combines_distant_segments(self):
        class LongModel(Rewriter):
            context = 6000
            def generate(self, system, prompt, output_tokens, schema):
                value = json.loads(prompt)
                if value.get('selected_topic') is not None:
                    assert set(value['document_themes']) == {'Timing', 'Equipment'}
                if 'draft' in value: return {**value['draft'], 'issues': []}
                if 'topics' in value:
                    if 'document_themes' not in value:
                        return {'themes':[t['title'] for t in value['topics']]}
                    return {'assignments': {str(t['index']):t['title'] for t in value['topics']}}
                if 'selected_topic' not in value:
                    self.calls.append({'mapping_ids': [s['id'] for s in value['segments']]})
                    return {'assignments': [{'id': s['id'], 'topics': ['Timing'] if s['id'] in {'s000001', 's000020'} else ['Equipment']} for s in value['segments']]}
                return {'sections': [{'title': value['selected_topic'], 'paragraphs': [
                    {'text': 'Reconstructed contextual information.', 'source_ids': [s['id'] for s in value['segments']]}]}]}
        source = transcript([{'start': n*10, 'end': (n+1)*10,
            'text': ('Context and a substantive qualification. '*9)} for n in range(20)], 200, 'en')
        model = LongModel(); notes = reconstruct(source, model, max_bytes=1000)
        self.assertEqual(notes['execution'], 'global_topics')
        self.assertGreater(len(model.calls), 1)
        timing = next(s for s in notes['sections'] if s['title']=='Timing')
        self.assertEqual({r['source_id'] for p in timing['passages'] for r in p['sources']}, {'s000001','s000020'})
        self.assertFalse(notes['fallback_used'])
        verify(source, notes)

    def test_uncited_source_segment_is_preserved_in_visible_fallback(self):
        class Incomplete(Rewriter):
            def generate(self, system, prompt, output_tokens, schema):
                value = json.loads(prompt)
                if 'draft' in value: return {**value['draft'], 'issues': []}
                return {'sections': [{'title': 'Timing', 'paragraphs': [{'text': 'Two days.', 'source_ids': ['s000001']}]}]}
        source=self.source(); notes=reconstruct(source, Incomplete())
        self.assertTrue(notes['fallback_used'])
        self.assertEqual(notes['sections'][-1]['passages'][0]['text'], source['segments'][-1]['text'])
        verify(source, notes)

    def test_failed_consolidation_does_not_expand_unmerged_subtopics(self):
        class BadConsolidation(Rewriter):
            context = 6000
            def generate(self, system, prompt, output_tokens, schema):
                value = json.loads(prompt)
                if 'topics' in value:
                    if 'document_themes' not in value:
                        return {'themes':['Requirements','Qualifications']}
                    return {'assignments': {}}
                if 'selected_topic' in value:
                    raise AssertionError('Writing unmerged subtopics must not be attempted')
                return {'assignments': [{'id':s['id'],'topics':['Subject '+s['id']]} for s in value['segments']]}
        source = transcript([{'start':n*10,'end':(n+1)*10,'text':'A substantive detail and its qualification. '*9} for n in range(20)],200,'en')
        notes = reconstruct(source, BadConsolidation(), max_bytes=1000)
        self.assertTrue(notes['fallback_used'])
        self.assertEqual(len(notes['sections']), 1)
        self.assertEqual(len(notes['sections'][0]['passages']), 20)
        self.assertEqual(sum(w['stage']=='global_topics' for w in notes['warnings']), 2)
        verify(source, notes)

    def test_mapping_failure_retains_all_text_as_visible_fallback(self):
        class Bad(Rewriter):
            def generate(self, *args, **kwargs):
                raise ValueError("MODEL_OUTPUT_INCOMPLETE")
        source = self.source(); notes = reconstruct(source, Bad())
        self.assertTrue(notes["fallback_used"])
        self.assertIn("EXTRACTIVE_FALLBACK_USED", [w["code"] for w in notes["warnings"]])
        self.assertEqual(" ".join(p["text"] for s in notes["sections"] for p in s["passages"]),
                         " ".join(s["text"].strip() for s in source_spans(source)))
        verify(source, notes)

    def test_contextual_empty_acknowledgement_does_not_return_as_fallback(self):
        class NoiseModel(Rewriter):
            def generate(self, system, prompt, output_tokens, schema):
                value=json.loads(prompt)
                if 'candidate' in value:return {'non_content':True,'reason':'Empty acknowledgement after the same statement; no new decision.'}
                if 'draft' in value:return {**value['draft'],'issues':[]}
                return {'sections':[{'title':'Budget','paragraphs':[{'text':'The budget is unchanged.','source_ids':['s000001']}]}]}
        for text,expected in [('Yeah, yeah, right, right.',False),('No, the budget is not approved.',True)]:
            source=transcript([{'start':0,'end':10,'text':'The budget is unchanged.'},
                               {'start':10,'end':20,'text':text}],20,'en')
            notes=reconstruct(source,NoiseModel())
            self.assertEqual(notes['fallback_used'],expected)
            self.assertIsNone(verify(source,notes)['semantic_recall'])
            if not expected:
                self.assertEqual(notes['non_content_decisions'][0]['verification'],'model-assessed-unverified')
                self.assertEqual(source['segments'][1]['text'],text)
