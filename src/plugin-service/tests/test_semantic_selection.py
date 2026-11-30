import base64
import io
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
from server import app
from app.semantic_selection import validate_point, read_result


class SemanticSelectionTests(unittest.TestCase):
    def test_model_name_whitelist(self):
        from app.semantic_selection import validate_model
        self.assertEqual(validate_model('partglee'),'partglee')
        for model in ['../partglee',None,[],True,'other']:
            with self.subTest(model=model), self.assertRaises(ValueError):validate_model(model)

    def test_partglee_worker_dispatch_and_variable_output(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from app.semantic_selection import semantic_candidates
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);python=root/'training_runtime/semantic_eval_env/Scripts/python.exe'
            python.parent.mkdir(parents=True);python.touch()
            weight=root/'models/partglee/PartGLEE_RN50.pth';weight.parent.mkdir(parents=True);weight.touch()
            commands=[]
            def run(command,**kwargs):
                commands.append(command)
                np.savez(command[3],masks=np.full((2,8,8),255,np.uint8),scores=np.array([.1,.2]))
                return SimpleNamespace(returncode=0,stderr='')
            with patch('app.semantic_selection.ASSET_ROOT',root),patch('app.semantic_selection.data_root',return_value=root),patch('app.semantic_selection.subprocess.run',side_effect=run):
                masks,scores=semantic_candidates(np.zeros((8,8,3),np.uint8),[3,3],model='partglee')
            self.assertTrue(commands[0][1].endswith('partglee_candidates.py'))
            self.assertEqual(masks.shape,(2,8,8));self.assertEqual(scores,[.1,.2])

    def test_extreme_image_does_not_expand_without_bound(self):
        from app.semantic_selection import inference_size
        self.assertEqual(inference_size(1000,1000),(640,640))
        for size in [(20000,1),(1,20000),(20000,100)]:
            w,h=inference_size(*size)
            self.assertLessEqual(max(w,h),1536)
            self.assertGreaterEqual(min(w,h),1)

    def test_invalid_point_is_rejected(self):
        for point in ([True,2], [-1,2], [8,2], [float('nan'),2], [1], 'xy'):
            with self.subTest(point=point), self.assertRaises(ValueError):
                validate_point(point,8,8)

    def test_invalid_worker_output_is_rejected(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'out.npz'
            np.savez(path,masks=np.zeros((6,7,8),np.uint8),scores=np.zeros(6))
            with self.assertRaises(ValueError):
                read_result(path,(8,8))

    def test_partglee_count_does_not_relax_semantic_sam_check(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'out.npz'
            for count in [0,2,7]:
                np.savez(path,masks=np.zeros((count,8,8),np.uint8),scores=np.zeros(count))
                if count<=6:
                    self.assertEqual(len(read_result(path,(8,8),expected_count=None)[0]),count)
                else:
                    with self.assertRaises(ValueError):read_result(path,(8,8),expected_count=None)
                with self.assertRaises(ValueError):read_result(path,(8,8))

    def test_api_partglee_and_unknown_model(self):
        out=io.BytesIO();Image.new('RGB',(8,8)).save(out,format='PNG')
        image='data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()
        with patch('server.semantic_candidates',return_value=(np.zeros((2,8,8),np.uint8),[.1,.2])) as worker:
            response=app.test_client().post('/api/semantic/candidates',json={'image':image,'point':[3,3],'model':'partglee'})
            self.assertEqual(response.status_code,200);self.assertEqual(response.get_json()['model'],'partglee')
            self.assertEqual(len(response.get_json()['candidates']),2);self.assertEqual(worker.call_args.kwargs['model'],'partglee')
            worker.reset_mock()
            response=app.test_client().post('/api/semantic/candidates',json={'image':image,'point':[3,3],'model':'../bad'})
            self.assertEqual(response.status_code,400);worker.assert_not_called()

    def test_api_returns_candidates_without_automatic_selection(self):
        out=io.BytesIO();Image.new('RGB',(8,8),'white').save(out,format='PNG')
        image='data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()
        masks=np.zeros((6,8,8),np.uint8);masks[:,1:7,1:7]=255
        with patch('server.semantic_candidates',return_value=(masks,np.arange(6)/10)):
            response=app.test_client().post('/api/semantic/candidates',json={'image':image,'point':[3,3]})
        self.assertEqual(response.status_code,200)
        data=response.get_json();self.assertEqual(len(data['candidates']),6)
        self.assertNotIn('mask',data)
        self.assertNotIn('index',data)
        self.assertTrue(all('paths' in option and 'mask' in option for option in data['candidates']))

    def test_api_rejects_invalid_point_before_worker(self):
        out=io.BytesIO();Image.new('RGB',(8,8)).save(out,format='PNG')
        image='data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()
        with patch('server.semantic_candidates') as worker:
            response=app.test_client().post('/api/semantic/candidates',json={'image':image,'point':[9,3]})
        self.assertEqual(response.status_code,400);worker.assert_not_called()


if __name__=='__main__':unittest.main()
