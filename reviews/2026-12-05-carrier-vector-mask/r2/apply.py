import json,collections
p='critic.json'
d=json.load(open(p,encoding='utf-8'),object_pairs_hook=collections.OrderedDict)
d['round2']=collections.OrderedDict([
 ('reviewer','general-purpose-1 (round 2, independent verification)'),
 ('date','2026-12-05'),
 ('baselineForNewFindings','round-1 working-tree state (the diff under review); HEAD dbee127 has no read_piece_paths and no PATH_SLOTS at all'),
 ('method','Every fixed item re-verified by re-running the round-1 repro command verbatim plus an independent script; no proposer claim accepted without my own output.'),
 ('artifacts','reviews/2026-12-05-carrier-vector-mask/r2/*.py, critic-round2.md'),
])
R={
 'CVM-001':('fixed','Verified. Original repro now prints "changed 0 [0 0 0 0] [0 0 0 0]" (round 1: changed 1680, [0,0,0,0]->[255,255,255,255]). Independent r2/v001_colormode.py: CMYK planes=4 -> carrier array shape (42,42,5), alpha min=max=0.0, changed_px=0, source-layer pixels bit-identical, readback=1.'),
 'CVM-002':('fixed','Verified. Original repro now returns [100.0, 9.999997615814209] for source_layer_index=1 (expected [100,10]); index 0 still returns [10,10]. rank=(0 both / 1 index-only / 2 name-only) at psd_export.py:228 works.'),
 'CVM-003':('confirmed','Fix is INEFFECTIVE. Export no longer raises (19 pieces export OK, 18 slots used, 19 carriers), but read_piece_paths returns the WRONG path for every piece beyond slot capacity. p18 -> first anchor [20,20], expected [38,20], maxerr 18.0px. Cause: the carrier fallback at psd_export.py:233-238 is unreachable because all 18 resources carry "layer 0", so index_ok matches every one of them at rank 1 and slot 2000 (p00) wins. See new finding CVM-013.'),
 'CVM-004':('fixed','Verified. Original repro now prints "OK grayscale export len 26656" (round 1: ValueError "Expected 1 or 2 channels for color mode GRAYSCALE, got 4"). r2/v001_colormode.py: GRAYSCALE planes=1 -> carrier (42,42,2), alpha 0, changed_px=0.'),
 'CVM-005':('fixed','Verified. r2/v005_memory.py: 12598x7049 peak=279MB time=0.09s (round 1: 3464MB); 6299x6906 peak=143MB time=0.05s. Carrier area fraction 0.38%/0.78%. Full annotate_psd E2E on 6299x6906 with 5 pieces: peak=263MB, time=0.20s, output growth +103752 bytes total (round 1: ~5.6MB and ~2.6s per piece).'),
 'CVM-006':('confirmed','Still reproduces identically: read_regions returns 2 regions [("panel","alpha"),("panel · 路径","vector")]. I agree with the proposer that this needs app/psd_import.py and is out of scope for a psd_export-only change; NOT a P0/P1 blocker for this change, but it must stay open and block any release that advertises re-import of exported files.'),
 'CVM-007':('fixed','Verified. Original repro: carrier bbox now (19,29,121,181) on a 600x800 document, i.e. the path box (20,30)-(120,180) in document pixels padded 1px. Previously (0,0,300,400). Area fraction 3.2% of canvas.'),
 'CVM-008':('confirmed','Still reproduces: read_piece_paths(o,"NO-SUCH-PIECE",source_layer_index=0) returns body-1 path. The proposer reason (DH1036 _verify_export depends on the lenient behaviour) is weak: ai_cutline_export.py:29-42 passes a consistent source_layer_index and validates geometry, so it never relies on the index-only fallback. Recommend fixing, but it is genuinely P2, not a blocker.'),
 'CVM-009':('confirmed','Still reproduces: two pieces named "same" -> carriers ["same · 路径","same · 路径"], readback returns only the first. Agree P2, not a blocker. Note it now also defeats the carrier fallback added for CVM-003, because next() over same-named carriers picks the first.'),
 'CVM-010':('fixed','Verified. Docstring at psd_export.py:100-105 now states the limitation truthfully and the fallback at psd_export.py:236-237 additionally requires has_vector_mask(). Repro: names=["panel · 路径","panel · 路径 · 路径"], vector_mask_layers=["panel · 路径 · 路径"], readback=1 (correct). Residual: tests/test_psd_source_export.py:47-48 still classifies sources/carriers by the bare suffix, which would misclassify in this scenario (sources=[]). Latent only - no shipped test uses such a source name.'),
 'CVM-011':('confirmed','Only partially fixed. 3 of the 4 dimensions are now covered meaningfully (test_non_rgb_sources_export_without_touching_pixels, test_same_named_source_layers_read_back_by_index, test_carrier_pixel_box_covers_path_without_full_canvas). The ">18 pieces" dimension is covered only nominally: test_more_pieces_than_path_slots_still_export asserts only len(read)==1, which passes while p18 geometry is wrong by 18.0px. Round-trip (CVM-006) still has no test.'),
 'CVM-012':('fixed','Verified. Docstring at psd_export.py:207-210 now states that resources with any other naming are ignored. Original repro still returns readback 0, which is now the documented contract rather than an undocumented gap.'),
}
for f in d['findings']:
    r=R.get(f['id'])
    if r:
        f['status']=r[0];f['round2']=r[1]
d['findings'].append(collections.OrderedDict([
 ('id','CVM-013'),('ruleId','CORRECTNESS-DEGRADED-READBACK'),('severity','P2'),
 ('file','src/plugin-service/app/psd_export.py'),('line',228),
 ('claim','read_piece_paths 的承载图层回退分支（psd_export.py:233-238）在槽位耗尽场景下不可达：只要文档里存在任何一条 source_layer_index 相同的路径资源，index_ok 就会让 candidates 非空，rank=1 的最小槽位胜出，于是超出 18 槽的裁片静默读到别的裁片的路径。CVM-003 的降级因此只是把"导出硬失败"换成了"读回静默错误"，提议者"路径仍由承载图层矢量蒙版持有，read_piece_paths 回退分支新增承载图层匹配"的说法对 19 片场景不成立。'),
 ('evidence','r2/v_e2e.py 与内联脚本：19 片同源图层导出成功（bytes=98678，slots_used=2000-2009+2990-2997，carriers=19），read_piece_paths(o,"p18",source_layer_index=0) 首锚点=[19.999992847442627, 19.999995231628418]，期望=[38,20]，maxerr=18.0px。承载图层本身是对的：read_piece_paths(o,"p18",source_layer_index=None) 返回首锚点 [37.99999952316284, ...]，证明回退分支被 index 匹配挡在前面。诊断：p18 的 wanted_slug=p18-f58f9349ce 与任何资源都不匹配，但 18 条资源全部是 "| layer 0"，index_ok 全为真 → rank 全为 1 → 按槽位取 2000（p00）。'),
 ('repro','cd src/plugin-service && "C:/Users/EDY/AppData/Local/Programs/Python/Python312/python.exe" -c "import io,sys;import numpy as np;from PIL import Image;from psd_tools import PSDImage;from pathlib import Path;from tempfile import TemporaryDirectory;sys.path.insert(0,\'.\');from app.psd_export import annotate_psd,read_piece_paths;d=PSDImage.new(\'RGB\',(200,120));d.create_pixel_layer(Image.new(\'RGBA\',(160,80),\'white\'),name=\'panel\',left=10,top=10);r=io.BytesIO();d.save(r);td=TemporaryDirectory();p=Path(td.name)/\'s.psd\';p.write_bytes(r.getvalue());pieces=[{\'name\':\'p%02d\'%i,\'sourceLayerIndex\':0,\'paths\':[[[20+i,20],[60+i,20],[60+i,60],[20+i,60]]]} for i in range(19)];o=PSDImage.open(io.BytesIO(annotate_psd(p,pieces,(200,120),[0])));print(read_piece_paths(o,\'p18\',source_layer_index=0)[0][0][:2],\'expected [38,20]\')"'),
 ('suggestion','把 index_ok 降级为显式 opt-in（allow_index_fallback，默认 False），或让 rank=1 只在"该 source_layer_index 上没有任何 name_ok 候选"时生效；槽位耗尽时应优先走承载图层回退。tests/test_more_pieces_than_path_slots_still_export 必须补几何断言（maxerr<=1px），否则该用例无法发现本缺陷。'),
 ('whyRound1Missed','第 1 轮代码里 _set_path_resource 槽位耗尽时直接抛 ValueError，降级分支根本不可达，所以第 1 轮只验证了"19 片导出失败"，没有验证"降级后读回是否正确"。本轮修复首次让降级分支可达，才暴露回退被 index 匹配遮蔽。'),
 ('status','open'),('verifiedBy','general-purpose-1 (round 2)'),
]))
d['findings'].append(collections.OrderedDict([
 ('id','CVM-014'),('ruleId','CORRECTNESS-READBACK-IDENTITY'),('severity','P3'),
 ('file','src/plugin-service/app/psd_export.py'),('line',228),
 ('claim','CVM-002 的 rank 排序引入反向回归：当裁片名正确但调用方传的 source_layer_index 与该裁片自身资源不符、却与另一裁片的资源相符时，现在静默返回另一裁片的路径；修复前 name_ok 恒为 rank 0，会返回名称正确的那一条。这是 CVM-008 同一行代码的另一表现，也是"index 压过 name"的直接代价。'),
 ('evidence','内联脚本：p0(layer 0, 首锚点 10,10) 与 p1(layer 1, 首锚点 100,10)。read_piece_paths(o,"p0",source_layer_index=1) -> [100.0, 9.999997615814209]（p1 的几何）；read_piece_paths(o,"p1",source_layer_index=0) -> [9.999990463256836, ...]（p0 的几何）。正确调用（p0/idx0、p1/idx1）与 source_layer_index=None 均正确。'),
 ('repro','cd src/plugin-service && "C:/Users/EDY/AppData/Local/Programs/Python/Python312/python.exe" -c "import io,sys;from PIL import Image;from psd_tools import PSDImage;from pathlib import Path;from tempfile import TemporaryDirectory;sys.path.insert(0,\'.\');from app.psd_export import annotate_psd,read_piece_paths;d=PSDImage.new(\'RGB\',(200,120));d.create_pixel_layer(Image.new(\'RGBA\',(60,60),\'white\'),name=\'L0\',left=10,top=10);d.create_pixel_layer(Image.new(\'RGBA\',(60,60),\'white\'),name=\'L1\',left=100,top=10);r=io.BytesIO();d.save(r);td=TemporaryDirectory();p=Path(td.name)/\'s.psd\';p.write_bytes(r.getvalue());o=PSDImage.open(io.BytesIO(annotate_psd(p,[{\'name\':\'p0\',\'sourceLayerIndex\':0,\'paths\':[[[10,10],[40,10],[40,40],[10,40]]]},{\'name\':\'p1\',\'sourceLayerIndex\':1,\'paths\':[[[100,10],[130,10],[130,40],[100,40]]]}],(200,120),[0,1])));print(read_piece_paths(o,\'p0\',source_layer_index=1)[0][0][:2],\'asked p0, p1 geometry returned\')"'),
 ('suggestion','与 CVM-008 同源：把 index-only 命中改成显式 opt-in 或在 name_ok 与 index_ok 冲突时抛可定位错误。修 CVM-008 即可同时消掉本条。'),
 ('whyRound1Missed','第 1 轮代码里 name_ok 一律 rank 0，名称匹配永远赢，所以"名称对、索引错"的调用会返回正确裁片；第 1 轮只构造了"同名不同层"场景，没有构造"不同名、索引错"场景。'),
 ('status','open'),('verifiedBy','general-purpose-1 (round 2)'),
]))
json.dump(d,open(p,'w',encoding='utf-8'),ensure_ascii=False,indent=2)
print('statuses:')
for f in d['findings']: print(' ',f['id'],f['severity'],f['status'])
