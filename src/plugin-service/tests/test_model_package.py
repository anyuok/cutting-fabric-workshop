import io,json,tempfile,unittest,zipfile
from pathlib import Path
import torch
from app.model_package import export_model,import_model

class ModelPackageTests(unittest.TestCase):
    def test_roundtrip_and_tampering_rejected_without_overwriting_active(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);assets=root/'assets';(assets/'training_runtime/checkpoints').mkdir(parents=True)
            base=assets/'training_runtime/checkpoints/sam2_hiera_tiny.pt'
            torch.save({'model':{'weight':torch.ones(2)}},base)
            (assets/'training_runtime/manifest.json').write_text(json.dumps({'commit':'fixed'}))
            folder=root/'local_data/training'/('a'*32);folder.mkdir(parents=True)
            torch.save({'model':{'weight':torch.zeros(2)}},folder/'candidate.pt')
            (folder/'state.json').write_text(json.dumps({'status':'completed','eligible':False,'smoke':True}))
            package=export_model(folder,assets)
            ident=import_model(io.BytesIO(package),root,assets)
            target=root/'local_data/training'/ident
            self.assertFalse(json.loads((target/'state.json').read_text(encoding='utf-8'))['eligible'])
            self.assertTrue(torch.equal(torch.load(target/'candidate.pt',weights_only=True)['model']['weight'],torch.zeros(2)))
            self.assertFalse((root/'models/active.json').exists())
            source=zipfile.ZipFile(io.BytesIO(package));bad=io.BytesIO()
            with zipfile.ZipFile(bad,'w') as z:
                for name in source.namelist():z.writestr(name,b'bad' if name=='weights.npz' else source.read(name))
            bad.seek(0)
            with self.assertRaises(ValueError):import_model(bad,root,assets)
            self.assertEqual(len(list((root/'local_data/training').iterdir())),2)
            (folder/'state.json').write_text(json.dumps({'status':'completed','eligible':True,'smoke':False,'baseline_iou':.5,'candidate_iou':.7,'gate':{'eligible':False,'reasons':['part regressed'],'regressions':[]}}))
            imported=import_model(io.BytesIO(export_model(folder,assets)),root,assets)
            self.assertFalse(json.loads((root/'local_data/training'/imported/'state.json').read_text(encoding='utf-8'))['eligible'])
            large={'eligible':False,'reasons':['a'*500]*1000,'regressions':[{'part':'x'*100,'prompt':'point','baseline':.9,'candidate':.5,'delta':-.4}]*1000,'cases':1000}
            (folder/'state.json').write_text(json.dumps({'status':'completed','eligible':False,'smoke':False,'gate':large}))
            package=export_model(folder,assets)
            with zipfile.ZipFile(io.BytesIO(package)) as z:self.assertLess(z.getinfo('manifest.json').file_size,65536)
            import_model(io.BytesIO(package),root,assets)

    def test_unexpected_archive_entries_rejected(self):
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as z:z.writestr('../outside','x')
        data.seek(0)
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):import_model(data,Path(t),Path(t))
