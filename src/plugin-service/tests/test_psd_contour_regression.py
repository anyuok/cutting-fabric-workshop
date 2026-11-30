"""Optional real-PSD regression: notch open + outer contour fidelity.

Skip when the production 2XL source is not on this machine.
"""
import os,unittest
from pathlib import Path
import cv2,numpy as np
from app.psd_import import open_psd
from app.curve_fit import prepare_pattern_alpha,mask_paths,path_boundary_error
from app.psd_import import read_regions

DEFAULT_2XL=Path(r'e:\Nine_Cats_document\11.13 生产文件画路径\11.13 生产文件画路径\未制作\拼版\2XL.psd')
SOURCE=Path(os.environ.get('PSD_AUTO_SOURCE',DEFAULT_2XL))


@unittest.skipUnless(SOURCE.is_file(),'2XL production PSD not available')
class RealPsdContourRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(SOURCE,'rb') as f:
            cls.imported=read_regions(f)

    def test_import_keeps_fourteen_notches_and_fourteen_regions(self):
        self.assertEqual(self.imported['notch_count'],14)
        self.assertEqual(len(self.imported['regions']),14)

    def test_main_panel_outer_path_iou(self):
        # Outer-curve IoU (ignore inner holes). Sample cubics — anchor chords under-count smooth pens.
        main={'前片-2XL','后片-2XL','左袖-2XL','右袖-2XL','袋布中-2XL','袋布里-2XL','下摆-2XL','袋-2XL'}
        psd=open_psd(SOURCE)
        layers=list(psd.descendants())
        checked=0
        for region in self.imported['regions']:
            if region.get('source')!='alpha' or region['name'] not in main:continue
            layer=layers[region['layer_index']]
            rgba=np.asarray(layer.topil().convert('RGBA'))
            repaired,_=prepare_pattern_alpha(rgba[:,:,3],rgba[:,:,:3])
            paths=mask_paths(repaired,1.)
            self.assertTrue(paths,region['name'])
            solid=np.zeros_like(repaired)
            cv2.drawContours(solid,cv2.findContours((repaired>127).astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],-1,255,-1)
            fitted=np.zeros_like(repaired)
            loop=paths[0];samples=[]
            for i,node in enumerate(loop):
                nxt=loop[(i+1)%len(loop)]
                p0=np.array(node[:2],float);p1=np.array(node[4:6],float);p2=np.array(nxt[2:4],float);p3=np.array(nxt[:2],float)
                for t in np.linspace(0,1,12,endpoint=False):
                    u=1-t;samples.append(u*u*u*p0+3*u*u*t*p1+3*u*t*t*p2+t*t*t*p3)
            cv2.fillPoly(fitted,[np.rint(samples).astype(np.int32)],255)
            inter=np.count_nonzero((fitted>0)&(solid>0));union=np.count_nonzero((fitted>0)|(solid>0))
            iou=inter/max(union,1)
            # 袋布里 historically under-anchored; still forbid collapse below 0.90.
            floor=0.90 if '袋布里' in region['name'] else 0.985
            self.assertGreaterEqual(iou,floor,region['name']+' outer IoU '+str(iou))
            checked+=1
        self.assertGreaterEqual(checked,6)

    def test_sleeve_tip_not_falsely_squared(self):
        psd=open_psd(SOURCE)
        for layer in psd.descendants():
            if layer.name not in ('左袖-2XL','右袖-2XL'):continue
            rgba=np.asarray(layer.topil().convert('RGBA'))
            before=(rgba[:,:,3]>127).astype(np.uint8)*255
            after,_=prepare_pattern_alpha(rgba[:,:,3],rgba[:,:,:3])
            # Deep tip / armhole zones: prepare must not carve large new rectangles there.
            changed=((before>0)&(after==0)).astype(np.uint8)
            # Ink-cap opens are tiny; reject large new voids away from edges of small notches.
            num,labels,stats,_=cv2.connectedComponentsWithStats(changed)
            for i in range(1,num):
                area=int(stats[i,cv2.CC_STAT_AREA])
                w=int(stats[i,cv2.CC_STAT_WIDTH]);h=int(stats[i,cv2.CC_STAT_HEIGHT])
                self.assertTrue(area<400 or max(w,h)<=30,layer.name+' unexpected large void area='+str(area))


if __name__=='__main__':unittest.main()
