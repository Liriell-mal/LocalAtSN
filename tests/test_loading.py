import json
import unittest
from unittest.mock import patch
from atsn.inference import Ollama, ModelRequestError, diagnostics
from atsn.contextual import reconstruct
from atsn.schema import transcript


class LoadingTests(unittest.TestCase):
    def model(self):
        model=Ollama('test',context=32768);model.identity={'name':'test'}
        return model

    def test_preload_retries_without_source_then_reuses_confirmed_context(self):
        model=self.model();requests=[];loads=0
        def request(path,body=None):
            nonlocal loads
            requests.append((path,body))
            if path=='/api/generate':
                loads+=1
                if loads<3:raise ModelRequestError('LOCAL_MODEL_HTTP_500',diagnostics(b'CUDA error: shared object initialization failed',500))
                return {'done':True}
            if path=='/api/ps':return {'models':[{'name':'test','context_length':32768}]}
            return {'done':True,'message':{'content':'{"ok":true}'}}
        with patch.object(model,'request',side_effect=request),patch('atsn.inference.time.sleep') as delay:
            model.generate('system','PRIVATE INPUT');model.generate('system','SECOND INPUT')
        self.assertEqual(delay.call_args_list, [((2,),),((5,),)])
        self.assertEqual(loads,3)
        self.assertTrue(all('prompt' not in body and 'messages' not in body for path,body in requests if path=='/api/generate'))
        self.assertEqual(len([r for r in requests if r[0]=='/api/chat']),2)
        self.assertNotIn('PRIVATE INPUT',json.dumps(model.calls))

    def test_load_failure_never_splits_source_and_preserves_full_fallback(self):
        model=self.model()
        source=transcript([{'start':0,'end':10,'text':'A qualified substantive statement. '*300}],10,'en')
        with patch.object(model,'request',side_effect=ModelRequestError('LOCAL_MODEL_HTTP_500',diagnostics(b'CUDA error: shared object initialization failed',500))) as request,patch('atsn.inference.time.sleep'):
            notes=reconstruct(source,model)
        self.assertEqual(request.call_count,3)
        self.assertTrue(all(c.args[0]=='/api/generate' for c in request.call_args_list))
        self.assertEqual(notes['content_mode'],'extractive-fallback')
        self.assertEqual(notes['reconstruction_status'],'failed')
        self.assertIn('LOCAL_MODEL_INITIALIZATION_FAILED',[w['code'] for w in notes['warnings']])

    def test_timeout_unknown_completion_is_not_retried(self):
        model=self.model()
        with patch.object(model,'request',side_effect=ModelRequestError('LOCAL_MODEL_TIMEOUT',{'server_completion_unknown':True})) as request:
            with self.assertRaisesRegex(RuntimeError,'INITIALIZATION_FAILED'):model.preload()
        self.assertEqual(request.call_count,1)

    def test_cuda_initialization_is_not_claimed_to_be_memory_saturation(self):
        row=diagnostics(b'Load failed: CUDA error: shared object initialization failed',500)
        self.assertEqual(row['reported_category'],'cuda_initialization')
        self.assertEqual(row['failure_phase'],'model_initialization')
        self.assertEqual(diagnostics(b'failed to load model: out of memory',500)['reported_category'],'memory_allocation')
        self.assertEqual(diagnostics(b'unknown',500)['reported_category'],'unclassified')

    def test_preload_requires_requested_resident_context(self):
        model=self.model()
        with patch.object(model,'request',side_effect=[{'done':True},{'models':[{'name':'test','context_length':8192}]}]):
            with self.assertRaisesRegex(RuntimeError,'INITIALIZATION_FAILED'):model.preload(attempts=1)
