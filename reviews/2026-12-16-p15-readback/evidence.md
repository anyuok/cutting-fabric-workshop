# P-15 离线裁片成品回读验证

2026-12-16，分支 feat/psd-batch-prototype-v2。纯验证未通过。未更改业务、未启用移尖或 F-01 补丁。依据 [第 1 轮](../../docs/07-计划/PSD批量裁片开发计划-v0.1.md) 的原尺寸、闭合、源层、锚点和控制柄回读要求。此处记录实测，不作方案或代码评审裁决。

## 正常输入

对已有授权的 8831 款式 1 5XL 原稿，实际运行 batch_cut.process_one，include_preview=True。用抛错哨兵守住 smooth_tip_arms，实际零调用。原稿 SHA-256 为 c93dfdb9060a028bf428c9ebb18cdac2a3ce7a52296557d99520d3c5cafed765，处理前后相同。工作图有缩放，输出为原尺寸 6299×6906。输出 SHA-256 为 e6794604b8737b00f08715c07d31adf5db5ebcb65794bafac828f750be853176，与既有无预览直接导出 labelcd-baseline.psd 相同，保留 c、d 两处效果。本次没有将 2XL 成品作为输入。

使用 psd-tools 按原始蒙版和资源各解码一次，10 个环均闭合，435 个锚点及前后柄两份逐值相同。源索引为 1 至 8、12、13，节点数依次为 4、17、37、38、39、40、45、44、69、102。去除新载体后逐层对比名称、类型、边界及可见性均一致。原生坐标相对于工作区四位小数指纹折回原尺寸的最大单轴差 0.000476 px 以内，仅是序列化实测值。不能转成业务公差。

## 反例

在导出函数返回后、临时文件落盘前，仅对合成夹具的内存副本逐项注入变化。真实 process_one 的验证、放入本地结果目录等步骤均照常执行。正常组以及以下三组均返回 ok=True 并生成文件。异常组均应拒绝。

|组|实际落盘差异|成品 SHA-256|
|---|---|---|
|control|400×300，两层同名 panel，首锚 x 约 20 和 200|068ff554236c17362b7b62ca56181f0f22c838758a04c3b7385317ecb1e6e98e|
|handle|第一个蒙版的首个出柄 x 从约 20 变 70，资源未变|5a73413ba1ff3f5b2a5a45dfdefcf1177e30342989c139e3e829d1c162eb743b|
|mapping|蒙版名称中的 L0 和 L1 交换，几何与资源不动|466cae4d5bc4162f7dca48f81d10084664ac5c2729ee0368d5827b946492a46c|
|resource|资源 2000、2001 名称不变，首锚 x 变为约 200 和 20|006cbadccb3a8db1813dff83e4ba6f717da2315316ee0a70826619dacbb13307|

独立验证使用另一份 256×256 单层合成文件，只改蒙版或资源的一个字节，使出柄 x 从 39 变 51，verify_output 同样未拦截。同名目标保护、坏输入拒绝和原件摘要检查正常。任务板原命令在本工作树实际发现 0 项。独立验证者从原 Electron 工作树只读载入历史测试，绑定当前工作树模块后 5/5 通过。不要将原命令退出成功视为执行了五项。

## 复现

当前 batch_cut.py 摘要为 f66164a83b8ce75ba99c0fa27714148c74cccd3b8e1fb3a71ea88f5e3c7e5c2b。仓库根执行以下 PowerShell，使用空的 negative 子目录，目录存在会中止。脚本只用于重现当前行为。

```powershell
@'
from pathlib import Path
import sys,io,json
from unittest.mock import patch
sys.path.insert(0,'src/plugin-service')
from app import batch_cut as bc,psd_export as pe
from psd_tools import PSDImage
from PIL import Image
root=Path('output/tests/artifacts/artifacts/p15-readback/negative')
root.mkdir(exist_ok=False)
src=root/'original.psd'
p=PSDImage.new('RGB',(400,300),depth=8)
for x,w in [(20,120),(200,80)]:p.create_pixel_layer(Image.new('RGBA',(w,90),'white'),name='panel',left=x,top=30)
p.save(src)
fn=pe.annotate_psd
def carriers(d):return [l for l in d.descendants() if pe.parse_carrier_name(l.name)]
def change(*args,**kw):
 d=PSDImage.open(io.BytesIO(fn(*args,**kw)))
 a,b=carriers(d)
 if mode=='mapping':a.name,b.name=b.name,a.name
 if mode=='handle':
  n=a.vector_mask.paths[0][0];n.leaving=(n.leaving[0],n.leaving[1]+.125)
 if mode=='resource':
  r,s=[v for v in d._record.image_resources.values() if pe.parse_path_resource(v.name)]
  r.data,s.data=s.data,r.data
 out=io.BytesIO();d._record.write(out);return out.getvalue()
results={}
for mode in ['control','mapping','handle','resource']:
 with patch.object(pe,'annotate_psd',change):
  try:r=bc.process_one(src,root/'out',Path(mode+'.psd'))
  except Exception as e:results[mode]=str(e);continue
  d=PSDImage.open(r['output'])
  results[mode]=[r['ok'],[(l.name,l.vector_mask.paths[0][0].leaving) for l in carriers(d)]]
print(results)
with (root/'results.json').open('x',encoding='utf8') as f:json.dump(results,f,ensure_ascii=False)
'@ | py -3 -X utf8 -B -
```

## 结论与边界

[verify_output](../../src/plugin-service/app/batch_cut.py#L138) 再调用 read_regions 得到裁片指纹，并未直接校验实际输出的两类矢量记录，也未比较源层索引。三种反例证明校验漏检，未证明正常生成会主动损坏文件。下一步需在临时文件成为可取结果前核对实际矢量与来源，回归同名、缩放、既有路径、仅蒙版无资源以及失败时无可取结果。正式修改尚未执行，原 P-09 结构风险和 P-14 平台接入不在本次验证范围。
