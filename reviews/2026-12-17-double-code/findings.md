# 独立代码审查

初版 14 项合成测试通过，仍复现 F-01。使用真实 psd_tools 内存层，仅模拟读取入口和蒙版、剪贴属性，不当作真实生产样本。在仓库根执行 Python。

```python
import sys
sys.path[:0]=['src/plugin-service','output/tests/plugin-service']
import app.psd_import as p
from test_style3_outline_copy import OutlineCopyTests
from types import SimpleNamespace as NS
from PIL import Image
from psd_tools import PSDImage
from psd_tools.api.layers import Group,PixelLayer
from unittest.mock import patch,PropertyMock
t=OutlineCopyTests(); t.setUp()
doc=PSDImage.new('RGBA',(400,160))
def add(owner,a):
    img=Image.new('RGBA',(400,160),'white');img.putalpha(Image.fromarray(a))
    return PixelLayer.frompil(img,owner,name='paper')
main=add(doc,t.base)
gp=Group.new(doc,name='group')
copy=add(gp,t.copy)
k=NS(anchor=(.4,.4),preceding=(.2,.3),leaving=(.5,.4))
z=NS(anchor=(.7,.7),preceding=(.2,.6),leaving=(.6,.2))
for mode in ['ordinary','masked','group','clipped','rootmask','rootclipped','groupclipped','partial','ambiguous']:
    target=main if mode in ('rootmask','rootclipped') else copy
    with patch.object(p,'open_psd',return_value=doc), patch.object(PixelLayer,'vector_mask',property(lambda l:NS(paths=[[k,z]]) if l is target and mode in ('masked','rootmask') else None)), patch.object(Group,'vector_mask',property(lambda l:NS(paths=[[k,z]]) if mode=='group' else None)), patch.object(PixelLayer,'clipping',property(lambda l:l is target and mode in ('clipped','rootclipped'))), patch.object(Group,'clipping',property(lambda l:mode=='groupclipped')):
        if mode=='partial': gp.opacity=220
        if mode=='ambiguous':
            gp.opacity=255
            doc.insert(0,add(doc,t.base))
        out=p.read_regions(None,False)
        print(mode,len(out['regions']),out['skipped_layers'])
```

初版实跑，普通副本 3 片，组蒙版 6 片，组不透明度不足 6 片，双主版歧义 9 片。根、候选两锚矢量蒙版及根、候选、组剪贴五项各出 3 片，均应保留 6 片。单独复查 layer_paths=[]、_sheet_edges 调用 2 次、skipped_layers=['paper']。对两份未制作原稿只读核对，3XL L2/L26、2XL L2/L30 均无像素、矢量蒙版和剪贴，组未剪贴。

## 全量审查范围

- 以 style3fix-before.txt 为基准，检查 read_regions 到 _sheet_edges、_is_outline_copy 及墨刺判定。主版需已逐岛生成且每片仅一环，重复框、不完整、独立生产岛、偏心孔、次孔、低于 min_piece 的有效孔及暗色 U 形缺口按拒绝样例核查。整版同框同 Alpha、等宽且未提供任何独立语义的边带仍只能按方案几何判定，不能由此推断任意 PSD 设计意图。
- 原枚举索引保留，未改变路径拟合、蒙版写出、P-15、平台契约、鉴权、日志及存储。新增状态限单次读取，不共享租户或并发缓存。兼容回退可撤销辅助谓词、参照记录和早退分支。
- 基于同框预筛，主版保存两套压缩位图及轮廓。轮廓提取、连通域和距离变换仍有按像素分配的工作内存，异常岛比较可能额外创建整图掩码。未做超大 PSD 压测。真实成品回读以独立验证者的报告为准，不由合成测试替代。

## 第二轮只复核 F-01

最终 psd_import.py:757–764 已逐层排除矢量蒙版与剪贴，SHA256 F8C1345013654CFA8936D1BB8B8B6BB2E91E56D7F8D92F1524F710841149F05C。矩阵按顺序实跑得到 3、6、6、6、6、6、6、6、9 片，只有普通副本记入 skipped_layers。五个误删入口全部恢复，既有四个对照未变。python -m unittest discover -s output/tests/plugin-service -p test_style3_outline_copy.py 最终 20 项通过，含 LayerGuardTests。同步核对新批准的 style3-spur.md 和 double-retrace/judge.md，最终实现使用原环最短连续包络、暗色和纯白半透明对应、唯一根部连接格、往返和邻接数、同岛带深距离，不再使用已否定的过滤后 21 点判据。
