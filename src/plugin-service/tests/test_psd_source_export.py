import io,unittest,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from psd_tools.constants import Resource
from psd_tools.psd.image_resources import ImageResource
from psd_tools.psd.vector import Path as PsdPath,PathFillRule,InitialFillRule,ClosedPath,ClosedKnotUnlinked
from app.psd_export import annotate_psd,read_piece_paths,PATH_SLOTS,_set_vector_mask,parse_carrier_name,_ascii_slug
from app.psd_import import read_regions
from app.reference import layer_paths


def path_resources(psd):
    """Return (id, name, subpaths) for document-level path resources in enum slots."""
    found=[]
    for key in psd._record.image_resources.keys():
        value=getattr(key,'value',key)
        if isinstance(value,int) and value in PATH_SLOTS:
            item=psd._record.image_resources[key]
            parsed=PsdPath.frombytes(item.data)
            found.append((value,item.name,[p for p in parsed if hasattr(p,'is_closed')]))
    return sorted(found)


def _square_source(size=(200,120),box=(160,80),left=10,top=10,name='panel'):
    document=PSDImage.new('RGB',size)
    document.create_pixel_layer(Image.new('RGBA',box,'white'),name=name,left=left,top=top)
    raw=io.BytesIO();document.save(raw)
    return raw.getvalue()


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
        layers=list(out.descendants());self.assertEqual(len(layers),4)
        carriers=[l for l in layers if parse_carrier_name(l.name)]
        sources=[l for l in layers if not parse_carrier_name(l.name)]
        self.assertEqual([l.name for l in sources],['left','right'])
        self.assertEqual(len(carriers),2)
        # Paths live on carrier groups (组加蒙版); no source raster is clipped.
        self.assertFalse(any(l.has_vector_mask() for l in sources))
        self.assertTrue(all(l.is_group() and l.has_vector_mask() for l in carriers))
        # Source pixels must stay bit-identical to the untouched source document.
        before=PSDImage.open(io.BytesIO(data))
        original={l.name:np.array(l.topil()) for l in before.descendants()}
        for layer in sources:
            np.testing.assert_array_equal(np.array(layer.topil()),original[layer.name])
        paths=path_resources(out)
        self.assertEqual([p[0] for p in paths],[2000,2001])
        self.assertEqual([len(p[2]) for p in paths],[1,1])
        self.assertTrue(all('| layer 0' in paths[0][1] and '| layer 1' in paths[1][1] for _ in [0]))
        self.assertEqual(layers[0].bbox,(20,30,120,180))
        # Unified readback from document-level paths, not from layer masks.
        left=read_piece_paths(out,'left',source_layer_index=0)
        self.assertEqual(len(left),1)
        # Paths are normalized by work_size and read back in document pixels.
        self.assertAlmostEqual(left[0][0][0],20,places=3)
        self.assertAlmostEqual(left[0][0][1],30,places=3)
        self.assertEqual(len(read_piece_paths(out,'right',source_layer_index=1)),1)
        self.assertEqual(read_piece_paths(out,'missing',source_layer_index=9),[])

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

    def test_merged_layer_pieces_export_as_named_groups_with_paths(self):
        data=_square_source()
        pieces=[
            {'name':'panel-1','sourceLayerIndex':0,'paths':[[[20,20],[60,20],[60,60],[20,60]]]},
            {'name':'panel-2','sourceLayerIndex':0,'paths':[[[100,20],[140,20],[140,60],[100,60]]]},
        ]
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(data)
            result=annotate_psd(p,pieces,(200,120),[0])
        out=PSDImage.open(io.BytesIO(result))
        named={l.name:l for l in out.descendants()}
        self.assertTrue(named['panel'].is_visible())
        self.assertIn('裁片路径',named)
        # Source layer keeps no mask; carrier groups under 裁片路径 hold the paths.
        self.assertFalse(named['panel'].has_vector_mask())
        carriers=[l for l in out.descendants() if parse_carrier_name(l.name)]
        self.assertEqual(len(carriers),2)
        self.assertTrue(all(l.is_group() and l.has_vector_mask() for l in carriers))
        paths=path_resources(out)
        self.assertEqual([p[0] for p in paths],[2000,2001])
        self.assertEqual([len(p[2][0]) for p in paths],[4,4])
        # Both pieces share one source layer; identity must come from the name.
        for piece in pieces:
            read=read_piece_paths(out,piece['name'],source_layer_index=0)
            self.assertEqual(len(read),1)
            self.assertAlmostEqual(read[0][0][0],piece['paths'][0][0][0],places=3)

    def test_shared_readback_chain_five_pieces_one_layer(self):
        """DH1036-equivalent: five pieces from one layer must all round-trip."""
        data=_square_source()
        names=['body-1','body-2','strip-1','strip-2','strip-3']
        pieces=[{'name':name,'sourceLayerIndex':0,
                 'paths':[[[20+i*5,20],[60+i*5,20],[60+i*5,60],[20+i*5,60]]]}
                for i,name in enumerate(names)]
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(data)
            result=annotate_psd(p,pieces,(200,120),[0])
        out=PSDImage.open(io.BytesIO(result))
        self.assertEqual(len(path_resources(out)),5)
        for piece in pieces:
            read=read_piece_paths(out,piece['name'],source_layer_index=0)
            self.assertEqual(len(read),1,piece['name'])
            actual=np.asarray(read[0],float)[:,:2]
            expected=np.asarray(piece['paths'][0],float)[:,:2]
            self.assertLessEqual(float(np.linalg.norm(actual-expected,axis=1).max(initial=0.)),1.)

    def test_carrier_vector_mask_holds_path_without_touching_source(self):
        """Photoshop-visible path lives on a carrier group; the source raster is untouched."""
        data=_square_source()
        piece={'name':'panel','sourceLayerIndex':0,'paths':[[[20,20],[60,20],[60,60],[20,60]]]}
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(data)
            result=annotate_psd(p,[piece],(200,120),[0])
        out=PSDImage.open(io.BytesIO(result))
        carrier=next(l for l in out.descendants() if (parse_carrier_name(l.name) or (None,))[0]=='panel')
        self.assertTrue(carrier.is_group())
        self.assertTrue(carrier.has_vector_mask())
        read=layer_paths(carrier,out.size)
        self.assertEqual(len(read),1)
        actual=np.asarray(read[0],float)[:,:2]
        expected=np.asarray(piece['paths'][0],float)[:,:2]
        self.assertLessEqual(float(np.linalg.norm(actual-expected,axis=1).max(initial=0.)),1.)
        # Empty group carriers have no pixels that could hide the source layer.
        self.assertEqual(list(carrier),[])
        source=next(l for l in out.descendants() if l.name=='panel')
        self.assertFalse(source.has_vector_mask())
        before=PSDImage.open(io.BytesIO(data))
        np.testing.assert_array_equal(np.array(source.topil()),
                                      np.array(list(before.descendants())[0].topil()))

    def test_export_does_not_change_reimported_pieces(self):
        """Carriers are skipped on re-import, so the pieces stay what they were."""
        data=_square_source()
        piece={'name':'panel','sourceLayerIndex':0,'paths':[[[20,20],[60,20],[60,60],[20,60]]]}
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(data)
            result=annotate_psd(p,[piece],(200,120),[0])
        before=read_regions(io.BytesIO(data))
        after=read_regions(io.BytesIO(result))
        self.assertEqual([r['name'] for r in after['regions']],[r['name'] for r in before['regions']])
        self.assertFalse(any(parse_carrier_name(r['name']) for r in after['regions']))

    def test_merged_export_does_not_change_reimported_pieces(self):
        """A merged nest re-imports exactly as the unexported document does."""
        data=_square_source()
        pieces=[{'name':'p%d'%i,'sourceLayerIndex':0,
                 'paths':[[[20+i*40,20],[50+i*40,20],[50+i*40,60],[20+i*40,60]]]} for i in range(3)]
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(data)
            result=annotate_psd(p,pieces,(200,120),[0])
        before=read_regions(io.BytesIO(data))
        after=read_regions(io.BytesIO(result))
        self.assertEqual([r['name'] for r in after['regions']],[r['name'] for r in before['regions']])
        self.assertFalse(any(parse_carrier_name(r['name']) for r in after['regions']))

    def test_repeated_export_import_does_not_duplicate_pieces(self):
        """Export → import → re-export → re-import must stay idempotent."""
        data=_square_source()
        piece={'name':'panel','sourceLayerIndex':0,'paths':[[[20,20],[60,20],[60,60],[20,60]]]}
        baseline=[r['name'] for r in read_regions(io.BytesIO(data))['regions']]
        current=data
        for _ in range(3):
            with TemporaryDirectory() as directory:
                path=Path(directory)/'source.psd';path.write_bytes(current)
                current=annotate_psd(path,[piece],(200,120),[0])
            self.assertEqual([r['name'] for r in read_regions(io.BytesIO(current))['regions']],baseline)

    def test_slot_exhausted_export_reimports_unchanged(self):
        """Beyond 18 slots the stacked carriers still never become pieces."""
        data=_square_source()
        pieces=[{'name':'p%02d'%i,'sourceLayerIndex':0,
                 'paths':[[[20+i,20],[60+i,20],[60+i,60],[20+i,60]]]} for i in range(19)]
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(data)
            result=annotate_psd(p,pieces,(200,120),[0])
        before=read_regions(io.BytesIO(data))
        after=read_regions(io.BytesIO(result))
        self.assertEqual([r['name'] for r in after['regions']],[r['name'] for r in before['regions']])
        self.assertFalse(any(parse_carrier_name(r['name']) for r in after['regions']))

    def test_hidden_carrier_does_not_silently_drop_pieces(self):
        data=_square_source()
        piece={'name':'panel','sourceLayerIndex':0,'paths':[[[20,20],[60,20],[60,60],[20,60]]]}
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(data)
            result=annotate_psd(p,[piece],(200,120),[0])
        psd=PSDImage.open(io.BytesIO(result))
        for layer in psd.descendants():
            if parse_carrier_name(layer.name):layer.visible=False
        raw=io.BytesIO();psd.save(raw)
        res=read_regions(io.BytesIO(raw.getvalue()))
        # A hidden carrier must never erase the piece without a trace.
        self.assertTrue(res['regions'] or res['skipped_layers'],
                        '隐藏承载图层不得静默丢片')

    def test_foreign_carrier_like_layer_does_not_suppress_alpha_tracing(self):
        """A user's own transparent '· 路径' layer must not be taken for ours."""
        d=PSDImage.new('RGB',(200,120))
        d.create_pixel_layer(Image.new('RGBA',(160,80),'white'),name='front',left=10,top=10)
        foreign=d.create_pixel_layer_from_array(np.zeros((120,200,4),np.uint8),
                                                name='guide · 路径',top=0,left=0)
        _set_vector_mask(foreign,[ClosedPath(items=[
            ClosedKnotUnlinked(preceding=(y/120,x/200),anchor=(y/120,x/200),leaving=(y/120,x/200))
            for x,y in [(20,20),(60,20),(60,60),(20,60)]],operation=0,index=0)])
        # Re-assigning names writes the unicode layer name, as annotate_psd does.
        for layer in d.descendants():layer.name=layer.name
        raw=io.BytesIO();d.save(raw)
        res=read_regions(io.BytesIO(raw.getvalue()))
        # No exported resource and no index tag, so it stays an ordinary layer.
        self.assertNotIn('guide',[r['name'] for r in res['regions']])

    def test_first_export_keeps_a_foreign_path_layer(self):
        """Cleaning a previous export must never remove the user's own layer."""
        d=PSDImage.new('RGB',(200,120))
        d.create_pixel_layer(Image.new('RGBA',(160,80),'white'),name='panel',left=10,top=10)
        foreign=d.create_pixel_layer_from_array(np.zeros((120,200,4),np.uint8),
                                                name='guide · 路径',top=0,left=0)
        _set_vector_mask(foreign,[ClosedPath(items=[
            ClosedKnotUnlinked(preceding=(y/120,x/200),anchor=(y/120,x/200),leaving=(y/120,x/200))
            for x,y in [(20,20),(60,20),(60,60),(20,60)]],operation=0,index=0)])
        for layer in d.descendants():layer.name=layer.name
        raw=io.BytesIO();d.save(raw)
        piece={'name':'panel','sourceLayerIndex':0,'paths':[[[20,20],[60,20],[60,60],[20,60]]]}
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(raw.getvalue())
            result=annotate_psd(p,[piece],(200,120),[0])
        out=PSDImage.open(io.BytesIO(result))
        self.assertIn('guide · 路径',[l.name for l in out.descendants()])

    def test_index_tag_points_at_source_layer_when_carrier_precedes_it(self):
        """A carrier sitting before its source must not shift the index tag."""
        w,h=200,120
        knots=[ClosedKnotUnlinked(preceding=(y/h,x/w),anchor=(y/h,x/w),leaving=(y/h,x/w))
               for x,y in [(20,20),(60,20),(60,60),(20,60)]]
        blob=PsdPath(items=[PathFillRule(),InitialFillRule(0),
                            ClosedPath(items=knots,operation=0,index=0)]).tobytes(padding=1)
        d=PSDImage.new('RGB',(w,h))
        carrier=d.create_pixel_layer_from_array(np.zeros((h,w,4),np.uint8),
                                                name='panel · 路径',top=0,left=0)
        _set_vector_mask(carrier,[ClosedPath(items=knots,operation=0,index=0)])
        d.create_pixel_layer(Image.new('RGBA',(160,80),'white'),name='panel',left=10,top=10)
        # A path resource from an earlier export marks this as our own document.
        d._record.image_resources[2000]=ImageResource(
            key=Resource(2000),name='Cut 001 | %s | layer 1'%_ascii_slug('panel'),data=blob)
        for layer in d.descendants():layer.name=layer.name
        raw=io.BytesIO();d.save(raw)
        piece={'name':'panel','sourceLayerIndex':1,'paths':[[[20,20],[60,20],[60,60],[20,60]]]}
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(raw.getvalue())
            result=annotate_psd(p,[piece],(w,h),[1])
        before=read_regions(io.BytesIO(raw.getvalue()))
        after=read_regions(io.BytesIO(result))
        # Carriers never become pieces, whatever their order or index tag.
        self.assertEqual([r['name'] for r in after['regions']],[r['name'] for r in before['regions']])
        self.assertFalse(any(parse_carrier_name(r['name']) for r in after['regions']))

    def test_group_source_layer_export_reimports_unchanged(self):
        """A piece whose source layer is a group re-imports as before."""
        d=PSDImage.new('RGB',(200,120))
        group=d.create_group(name='pieces')
        group.create_pixel_layer(Image.new('RGBA',(160,80),'white'),name='panel',left=10,top=10)
        raw=io.BytesIO();d.save(raw)
        piece={'name':'panel','sourceLayerIndex':0,'paths':[[[20,20],[60,20],[60,60],[20,60]]]}
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(raw.getvalue())
            result=annotate_psd(p,[piece],(200,120),[0])
        before=read_regions(io.BytesIO(raw.getvalue()))
        after=read_regions(io.BytesIO(result))
        self.assertEqual([r['name'] for r in after['regions']],[r['name'] for r in before['regions']])
        self.assertFalse(any(parse_carrier_name(r['name']) for r in after['regions']))

    def test_carrier_detection_conditions_are_load_bearing(self):
        """Suffix, vector mask and transparency must each be required."""
        from app.psd_import import _carrier_shaped_layers
        w,h=200,120
        knots=[ClosedKnotUnlinked(preceding=(y/h,x/w),anchor=(y/h,x/w),leaving=(y/h,x/w))
               for x,y in [(20,20),(60,20),(60,60),(20,60)]]
        def shaped_for(name,masked,transparent):
            d=PSDImage.new('RGB',(w,h))
            array=np.zeros((h,w,4),np.uint8) if transparent else np.full((h,w,4),255,np.uint8)
            layer=d.create_pixel_layer_from_array(array,name=name,top=0,left=0)
            if masked:_set_vector_mask(layer,[ClosedPath(items=knots,operation=0,index=0)])
            for l in d.descendants():l.name=l.name
            raw=io.BytesIO();d.save(raw)
            return len(_carrier_shaped_layers(PSDImage.open(io.BytesIO(raw.getvalue()))))
        self.assertEqual(shaped_for('x · 路径',True,True),1)
        for label,name,masked,transparent in [('missing suffix','x',True,True),
                                              ('missing vector mask','x · 路径',False,True),
                                              ('opaque','x · 路径',True,False)]:
            with self.subTest(label):
                self.assertEqual(shaped_for(name,masked,transparent),0)

    def test_legacy_vector_mask_readback_still_works(self):
        """Old products (vector-mask carrier) remain readable through the unified function."""
        data=_square_source()
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(data)
            psd=PSDImage.open(p)
            layer=list(psd.descendants())[0]
            _set_vector_mask(layer,[ClosedPath(items=[
                ClosedKnotUnlinked(preceding=(y/120,x/200),anchor=(y/120,x/200),leaving=(y/120,x/200))
                for x,y in [(20,20),(60,20),(60,60),(20,60)]],operation=0,index=0)])
            legacy=Path(directory)/'legacy.psd';psd.save(legacy)
            out=PSDImage.open(legacy)
        self.assertFalse(path_resources(out))
        read=read_piece_paths(out,'panel',source_layer_index=0)
        self.assertEqual(len(read),1)
        self.assertEqual(len(read[0]),4)

    def test_path_slots_use_enum_only_and_degrade_when_full(self):
        """Legal enum slots only; exhaustion degrades to carriers, never fails."""
        data=_square_source()
        w,h=200,120
        knots=[ClosedKnotUnlinked(preceding=(y/h,x/w),anchor=(y/h,x/w),leaving=(y/h,x/w))
               for x,y in [(10,10),(60,10),(60,60),(10,60)]]
        blob=PsdPath(items=[PathFillRule(),InitialFillRule(0),
                            ClosedPath(items=knots,operation=0,index=0)]).tobytes(padding=1)
        piece={'name':'panel-1','sourceLayerIndex':0,'paths':[[[10,10],[60,10],[60,60],[10,60]]]}
        with TemporaryDirectory() as directory:
            source=Path(directory)/'source.psd';source.write_bytes(data)
            occupied=PSDImage.open(source)
            for slot in range(2000,2010):
                occupied._record.image_resources[slot]=ImageResource(
                    key=Resource(slot),name='Existing',data=blob)
            ten=Path(directory)/'ten.psd';occupied.save(ten)
            result=annotate_psd(ten,[piece],(w,h),[0])
            written=path_resources(PSDImage.open(io.BytesIO(result)))
            new_ids=[value for value,name,_ in written if '| layer 0' in name]
            self.assertEqual(new_ids,[2990])
            self.assertEqual(len(written),11)
            full=PSDImage.open(ten)
            for slot in range(2990,2998):
                full._record.image_resources[slot]=ImageResource(
                    key=Resource(slot),name='Existing',data=blob)
            full_path=Path(directory)/'full.psd';full.save(full_path)
            # No legal slot left: the export still succeeds and the path stays
            # readable through the carrier layer's vector mask.
            degraded=annotate_psd(full_path,[piece],(w,h),[0])
        out=PSDImage.open(io.BytesIO(degraded))
        self.assertEqual(len(path_resources(out)),18)
        read=read_piece_paths(out,'panel-1',source_layer_index=0)
        self.assertEqual(len(read),1)
        actual=np.asarray(read[0],float)[:,:2]
        expected=np.asarray(piece['paths'][0],float)[:,:2]
        self.assertLessEqual(float(np.linalg.norm(actual-expected,axis=1).max(initial=0.)),1.)

    def test_more_pieces_than_path_slots_still_export(self):
        data=_square_source()
        pieces=[{'name':'p%02d'%i,'sourceLayerIndex':0,
                 'paths':[[[20+i,20],[60+i,20],[60+i,60],[20+i,60]]]} for i in range(19)]
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(data)
            out=PSDImage.open(io.BytesIO(annotate_psd(p,pieces,(200,120),[0])))
        self.assertEqual(len(path_resources(out)),18)
        for piece in pieces:
            read=read_piece_paths(out,piece['name'],source_layer_index=0)
            self.assertEqual(len(read),1,piece['name'])
            # Geometry, not just presence: a slot-exhausted piece must still
            # read back its own path from its carrier layer.
            actual=np.asarray(read[0],float)[:,:2]
            expected=np.asarray(piece['paths'][0],float)[:,:2]
            self.assertLessEqual(float(np.linalg.norm(actual-expected,axis=1).max(initial=0.)),1.,piece['name'])

    def test_name_match_wins_over_a_wrong_layer_index(self):
        """A wrong index must not redirect a name match to another piece."""
        data=_square_source()
        pieces=[{'name':'p0','sourceLayerIndex':0,'paths':[[[20,20],[60,20],[60,60],[20,60]]]},
                {'name':'p1','sourceLayerIndex':0,'paths':[[[80,20],[120,20],[120,60],[80,60]]]}]
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(data)
            out=PSDImage.open(io.BytesIO(annotate_psd(p,pieces,(200,120),[0])))
        read=read_piece_paths(out,'p0',source_layer_index=1)
        self.assertEqual(len(read),1)
        self.assertAlmostEqual(read[0][0][0],20,places=3)

    def test_ambiguous_index_miss_falls_back_to_carrier(self):
        """A name miss with many index hits must not return another piece."""
        data=_square_source()
        pieces=[{'name':'p%02d'%i,'sourceLayerIndex':0,
                 'paths':[[[20+i,20],[60+i,20],[60+i,60],[20+i,60]]]} for i in range(19)]
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(data)
            out=PSDImage.open(io.BytesIO(annotate_psd(p,pieces,(200,120),[0])))
        read=read_piece_paths(out,'p18',source_layer_index=0)
        self.assertEqual(len(read),1)
        self.assertAlmostEqual(read[0][0][0],38,places=3)

    def test_non_rgb_sources_export_without_touching_pixels(self):
        """CMYK and grayscale sources must not be covered by the carrier."""
        for mode in ('CMYK','GRAYSCALE'):
            with self.subTest(mode=mode):
                d=PSDImage.new(mode,(200,120))
                d.create_pixel_layer(Image.new('RGBA',(160,80),'white'),name='panel',left=10,top=10)
                raw=io.BytesIO();d.save(raw);data=raw.getvalue()
                piece={'name':'panel','sourceLayerIndex':0,'paths':[[[20,20],[60,20],[60,60],[20,60]]]}
                with TemporaryDirectory() as directory:
                    p=Path(directory)/'source.psd';p.write_bytes(data)
                    result=annotate_psd(p,[piece],(200,120),[0])
                before=np.array(PSDImage.open(io.BytesIO(data)).composite(force=True))
                out=PSDImage.open(io.BytesIO(result))
                after=np.array(out.composite(force=True))
                self.assertEqual(int((before!=after).any(axis=-1).sum()),0)
                carrier=next(l for l in out.descendants() if (parse_carrier_name(l.name) or (None,))[0]=='panel')
                self.assertTrue(carrier.is_group() and carrier.has_vector_mask())
                self.assertEqual(list(carrier),[])

    def test_same_named_source_layers_read_back_by_index(self):
        """A correct layer index must never lose to a same-named other layer."""
        d=PSDImage.new('RGB',(200,120))
        d.create_pixel_layer(Image.new('RGBA',(60,60),'white'),name='panel',left=10,top=10)
        d.create_pixel_layer(Image.new('RGBA',(60,60),'white'),name='panel',left=100,top=10)
        raw=io.BytesIO();d.save(raw)
        pieces=[{'name':'panel','sourceLayerIndex':0,'paths':[[[10,10],[40,10],[40,40],[10,40]]]},
                {'name':'panel','sourceLayerIndex':1,'paths':[[[100,10],[130,10],[130,40],[100,40]]]}]
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(raw.getvalue())
            out=PSDImage.open(io.BytesIO(annotate_psd(p,pieces,(200,120),[0,1])))
        second=read_piece_paths(out,'panel',source_layer_index=1)
        self.assertEqual(len(second),1)
        self.assertAlmostEqual(second[0][0][0],100,places=3)
        self.assertAlmostEqual(second[0][0][1],10,places=3)

    def test_carrier_is_group_with_vector_mask_not_full_canvas_pixels(self):
        """Carrier is an empty group with a vector mask (组加蒙版), not a full-canvas layer."""
        from app.psd_export import _carrier_bounds
        d=PSDImage.new('RGB',(600,800))
        d.create_pixel_layer(Image.new('RGBA',(100,150),'white'),name='left',left=20,top=30)
        raw=io.BytesIO();d.save(raw)
        paths=[[[10,15],[60,15],[60,90],[10,90]]]
        piece={'name':'left','sourceLayerIndex':0,'paths':paths}
        with TemporaryDirectory() as directory:
            p=Path(directory)/'source.psd';p.write_bytes(raw.getvalue())
            out=PSDImage.open(io.BytesIO(annotate_psd(p,[piece],(300,400),[0])))
        carrier=next(l for l in out.descendants() if (parse_carrier_name(l.name) or (None,))[0]=='left')
        self.assertTrue(carrier.is_group() and carrier.has_vector_mask())
        self.assertEqual(list(carrier),[])
        # Bounds helper still scales path box to document pixels for callers.
        left,top,right,bottom=_carrier_bounds(paths,(300,400),(600,800))
        self.assertGreaterEqual(left,20-2);self.assertGreaterEqual(top,30-2)
        self.assertLess((right-left)*(bottom-top),600*800)

if __name__=='__main__':unittest.main()
