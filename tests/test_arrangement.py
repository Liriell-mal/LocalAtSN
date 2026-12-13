import json
import unittest
from atsn.arrangement import arrange
from atsn.editorial import checked


class ArrangementTests(unittest.TestCase):
    def setUp(self):
        self.batch=[{'id':'b1','text':'It is proposed, not agreed. The amount is 12, conditional on approval.'}]
        self.draft=[{'title':'Budget','paragraphs':[
            {'text':'The amount is 12.','source_ids':['b1']},
            {'text':'The proposal is not agreed.','source_ids':['b1']}]}]

    def test_label_arrangement_keeps_all_words_and_refs_exactly_once(self):
        class Model:
            context=32768
            def generate(self,system,prompt,output,schema):
                value=json.loads(prompt)
                if 'topics' in value: return {'themes':['Financial limits']}
                return {'assignments':{p['id']:'Financial limits' for p in value['paragraphs']}}
        draft=self.draft+[{'title':'Authority','paragraphs':[{'text':'No agreement exists.','source_ids':['b1']}]}]
        warnings=[]; result=arrange(Model(),draft,'en',warnings)
        self.assertEqual([p for s in result for p in s['paragraphs']],[p for s in draft for p in s['paragraphs']])
        self.assertEqual(len(result),1);self.assertEqual(warnings,[])

    def test_compact_citation_trailer_removed_except_literal_source_identifier(self):
        value={'sections':[{'title':'Budget','paragraphs':[{'text':'Not agreed. b1','source_ids':['b1']}]}]}
        self.assertEqual(checked(value,self.batch)['sections'][0]['paragraphs'][0]['text'],'Not agreed.')
        self.batch[0]['text']+=' Part b1 is a literal identifier.'
        self.assertEqual(checked(value,self.batch)['sections'][0]['paragraphs'][0]['text'],'Not agreed. b1')
