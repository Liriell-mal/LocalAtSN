import json
import unittest
from pathlib import Path
from atsn.boundaries import windows, dependent_cut
from atsn.context_blocks import build, restore
from atsn.schema import transcript
from atsn.thematic import verify


class BoundaryTests(unittest.TestCase):
    def test_dependency_chains_stay_with_antecedents_in_both_languages(self):
        cases=[('The printer brochure promises eighty sheets a minute. ',
                'That does not include checking missing pages. It is not a staffing commitment. '),
               ('La brochure annonce quatre-vingts feuilles par minute. ',
                'Cela ne comprend pas le classement. Ce chiffre ne garantit aucun effectif. '),
               ('The proposed deadline is Friday. ',
                'However, approval is still required. Unless it arrives, work must wait. '),
               ('La date propos\u00e9e est vendredi. ',
                'Toutefois, une autorisation reste obligatoire. Sinon, le travail attendra. ')]
        for claim,caveat in cases:
            filler='A separate room needs painting. '*7
            text=filler+claim+caveat+'New storage shelves arrive later. '*5
            capacity=len((filler+claim).encode('utf-8'))+5
            chunks=[text[a:b] for a,b in (w['range'] for w in windows(text,capacity))]
            self.assertTrue(any(claim+caveat in part for part in chunks))
            self.assertEqual(''.join(chunks),text)
            self.assertTrue(all(len(p.encode('utf-8'))<=capacity for p in chunks))

    def test_introduction_not_stranded_and_unavoidable_dependency_is_explicit(self):
        self.assertTrue(dependent_cut('Let me clarify the order of work. ','The survey comes first.'))
        self.assertTrue(dependent_cut('Je corrige un point. ','Le devis reste conditionnel.'))
        rows=windows('The initial claim. '+'That condition remains unconfirmed. '*20,80)
        self.assertTrue(any(row['forced'] for row in rows))

    def test_real_dense_reference_boundary_and_resegmentation_roundtrip(self):
        root=Path(__file__).resolve().parents[1]
        source=json.loads((root/'evaluation/fixtures/rc2-workshop-dense-en.json').read_text('utf-8'))
        text=' '.join(s['text'] for s in source['segments'])
        words=text.split(' ')
        fine=transcript([{'start':i,'end':i+1,'text':' '.join(words[i:i+7])} for i in range(0,len(words),7)],len(words),'en')
        coarse_map=build(source,version='context-blocks-2');fine_map=build(fine,version='context-blocks-2')
        self.assertEqual([b['text'] for b in coarse_map['blocks']],[b['text'] for b in fine_map['blocks']])
        self.assertEqual(restore(fine_map),{s['id']:s['text'] for s in fine['segments']})
        windows_text=[text[a:b] for a,b in [w['range'] for w in coarse_map['windows']]]
        self.assertTrue(any('hardware brochure' in p and 'That does not include' in p for p in windows_text))
        self.assertTrue(any('Returning to the network' in p and 'switch is on' in p for p in windows_text))

    def test_existing_version_one_notes_remain_verifiable(self):
        from atsn.thematic import reference
        source = transcript([{'start': 0, 'end': 1, 'text': 'A synthetic condition remains undecided.'}], 1, 'en')
        mapping = build(source, version='context-blocks-1')
        refs = [reference(r) for b in mapping['blocks'] for r in b['sources']]
        notes = {'source_sha256': source['sha256'], 'source_granularity': 'context',
                 'context_mapping_sha256': mapping['sha256'],
                 'sections': [{'title': 'Condition', 'passages': [{
                     'text': 'The condition is still undecided.', 'sources': refs,
                     'provenance': 'ai-reconstructed-unverified'}]}],
                 'coverage': [{'unit': r['id'], 'source_id': r['source_id'],
                               'topic': 'Condition', 'disposition': 'cited_not_semantically_verified'} for r in refs]}
        self.assertIsNone(verify(source, notes)['semantic_recall'])
        notes['context_builder'] = {'version': 'context-blocks-2'}
        with self.assertRaisesRegex(ValueError, 'CONTEXT_MAPPING_HASH_MISMATCH'):
            verify(source, notes)
