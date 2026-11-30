import io,unittest,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from app.psd_export import annotate_psd
from app.reference import layer_paths

class SourceExportTests(unittest.TestCase):
    def test_write_all_paths_at_original_size_without_overwriting(self):
        d=PSDImage.new('RGB',(600,800))
        d.create_pixel_layer(Image.new('RGBA',(100,150),'white'),name='left',left=20,top=30)
        d.create_pixel_layer(Image.new('RGBA',(100,150),'white'),name='right',left=300,top=30)
        raw=io.BytesIO();d.save(raw);data=raw.getvalue()
        pieces=[{'name':'left','sourceLayerIndex':0,'paths':[[[10,15,10,15,15,15],[60,15],[60,90],[10,90]]]},
                {'name':'right','sourceLayerIndex':1,'paths':[[[150,15],[200,15],[200,90],[150,90]]]}]
        with TemporaryDirectory() as directory:
            path=Path(directory)/'source.psd';path.write_bytes(data)
            result=annotate_psd(path,pieces,(300,400),[0,1])
            self.assertEqual(path.read_bytes(),data)
        out=PSDImage.open(io.BytesIO(result));self.assertEqual(out.size,(600,800))
        layers=list(out.descendants());self.assertEqual(len(layers),2)
        self.assertTrue(all(l.has_vector_mask() for l in layers))
        self.assertEqual(layers[0].bbox,(20,30,120,180))
        self.assertAlmostEqual(layer_paths(layers[0],out.size)[0][0][0],20,places=3)
        self.assertAlmostEqual(layer_paths(layers[0],out.size)[0][0][4],30,places=3)

    def test_export_refreshes_preview_when_piece_is_removed(self):
        d=PSDImage.new('RGBA',(100,100))
        d.create_pixel_layer(Image.new('RGBA',(20,20),'white'),name='a',left=5,top=5)
        d.create_pixel_layer(Image.new('RGBA',(20,20),'red'),name='b',left=60,top=60)
        raw=io.BytesIO();d.save(raw)
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(raw.getvalue())
            output=annotate_psd(p,[{'sourceLayerIndex':0,'paths':[[[5,5],[24,5],[24,24],[5,24]]]}],(100,100),[0,1])
        result=PSDImage.open(io.BytesIO(output))
        stored=np.array(result.topil().convert('RGB'))
        rendered=np.array(result.composite(force=True).convert('RGB'))
        np.testing.assert_allclose(stored,rendered,atol=1)

    def test_reject_unknown_layer_reference(self):
        d=PSDImage.new('RGB',(100,100));d.create_pixel_layer(Image.new('RGB',(40,40),'white'),name='piece')
        raw=io.BytesIO();d.save(raw)
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(raw.getvalue())
            for index in [None,-1,999,'0']:
                with self.assertRaises(ValueError):annotate_psd(p,[{'sourceLayerIndex':index,'paths':[[[0,0],[5,0],[0,5]]]}],(100,100),[0])

    def test_merged_layer_pieces_export_as_vector_groups(self):
        d=PSDImage.new('RGB',(200,120))
        d.create_pixel_layer(Image.new('RGBA',(160,80),'white'),name='panel',left=10,top=10)
        raw=io.BytesIO();d.save(raw)
        pieces=[
            {'name':'panel-1','sourceLayerIndex':0,'paths':[[[20,20],[60,20],[60,60],[20,60]]]},
            {'name':'panel-2','sourceLayerIndex':0,'paths':[[[100,20],[140,20],[140,60],[100,60]]]},
        ]
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(raw.getvalue())
            result=annotate_psd(p,pieces,(100,60),[0])
        out=PSDImage.open(io.BytesIO(result))
        named={l.name:l for l in out.descendants()}
        self.assertTrue(named['panel'].is_visible())
        self.assertIn('裁片路径',named)
        self.assertTrue(named['panel-1'].has_vector_mask())
        self.assertTrue(named['panel-2'].has_vector_mask())
        self.assertEqual(len(layer_paths(named['panel-1'],out.size)),1)

if __name__=='__main__':unittest.main()
