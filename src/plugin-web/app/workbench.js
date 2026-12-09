/* Arrange existing controls once; all project state and handlers stay in place. */
const workbenchLeft=document.querySelector('main>aside'),workbenchRight=document.querySelector('aside.right');
const advanced=document.createElement('dialog');advanced.id='advancedDialog';advanced.innerHTML='<div class="previewHead"><b>训练与少用设置</b><button id="closeAdvanced">关闭 ×</button></div><div class="advancedBody"><p>日常保留、去除、描边、补缝、范围和参考图已放在主界面。这里只留训练和单独的模型点选。</p><details id="modelTools"><summary>单独模型点选（一般不必使用）</summary><div id="modelControls"></div></details><details id="rangeSettings"><summary>路径简化等少用参数</summary><div id="rangeControls"></div></details><details id="referenceSettings"><summary>参考裁片详情</summary><div id="referenceControlsArea"></div></details><details id="learningSettings"><summary>本地样本与训练</summary><div id="learningControls"></div></details><details><summary>其他说明</summary><div id="legacyControls"></div></details></div>';document.body.append(advanced);$('closeAdvanced').onclick=()=>advanced.close();advanced.addEventListener('click',e=>{if(e.target===advanced)advanced.close()});
function relocate(target,selector){const element=typeof selector==='string'?document.querySelector(selector):selector;if(element)target.append(element);return element}
function newButton(id,text,handler){const b=document.createElement('button');b.id=id;b.textContent=text;b.onclick=handler;return b}
function railTool(mode,text,title){const b=relocate(workbenchLeft,'[data-tool='+mode+']');b.textContent=text;b.title=title;b.classList.add('railTool');return b}
const oldLeft=[...workbenchLeft.children];for(const e of oldLeft)relocate($('legacyControls'),e);workbenchLeft.id='toolRail';workbenchLeft.setAttribute('aria-label','裁切工具');
for(const [mode,text,title] of [['seamPoint','保留 +','点击或沿同一衣片内部划线，按衣服裁边立刻选出整块'],['seamRemove','去除 −','点在要去掉的部位上，沿拼缝减去整片'],['seamPen','描边 P','沿衣服拼接线点击拐点，Enter闭合'],['seamGuide','补缝','在断开的接缝两端落点，Enter保存分隔线'],['polygon','多边形','逐点圈选，Enter闭合'],['node','修边 A','拖动锚点或曲线手柄，Delete删点'],['add','补回','像素笔刷补回细节'],['erase','擦除','像素笔刷擦掉细节'],['box','范围','拖动边角调整识别范围，内部拖动整体移动'],['hand','抓手 H','按住空格临时抓手（同 PS）；或点此常驻抓手']])railTool(mode,text,title);
const whole=relocate(workbenchLeft,'#wholeGarment');whole.textContent='整件';whole.title='先选中整件服饰，再去除不需要的部位';whole.classList.add('railTool');
const openReference=newButton('openReference','参考图',()=>$('choosePattern').click());openReference.hidden=true;openReference.title='当前部署入口已临时屏蔽，二期恢复';workbenchLeft.append(openReference);
const openSamples=newButton('openSamples','样本',()=>status('当前部署未包含模型，样本库与训练入口已临时屏蔽'));openSamples.hidden=true;openSamples.title='当前部署入口已临时屏蔽，二期恢复';workbenchLeft.append(openSamples);
const moreTools=newButton('moreTools','训练',()=>status('当前部署未包含模型，样本库与训练入口已临时屏蔽'));moreTools.hidden=true;moreTools.title='当前部署入口已临时屏蔽，二期恢复';workbenchLeft.append(moreTools);
const context=document.createElement('div');context.id='contextToolbar';document.querySelector('.workspace>.bar').before(context);context.innerHTML='<span id="toolCaption">保留选区</span><div id="selectionContext" class="contextGroup"></div><div id="penContext" class="contextGroup"></div><div id="brushContext" class="contextGroup"></div><div id="rangeContext" class="contextGroup"></div><div class="contextSpacer"></div><div id="commonContext" class="contextGroup"></div>';
relocate($('selectionContext'),'#candidate');
const only=newButton('keepOnly','仅留本块',()=>{document.querySelector('[data-tool=seamPoint]').click();seamKeepOnly=true;render();status('点击目标部位，仅留下这一块；范围外选区保留，Ctrl Z可撤销')});only.title='从当前选区中仅保留点中的一块；没有选区时按图像边线选取';$('selectionContext').append(only);relocate($('selectionContext'),'#seamCandidate');relocate($('selectionContext'),'#seamModelAssist');
for(const id of ['seamFinish','seamBack','seamCancel'])relocate($('penContext'),'#'+id);
const brushLabel=$('brush').closest('label');relocate($('brushContext'),brushLabel);relocate($('rangeContext'),'#rangePolygonTool');relocate($('commonContext'),'#cancelBox');
relocate($('commonContext'),'#seamLinearize');relocate($('commonContext'),'#refineSelection');$('refineSelection').textContent='SAM精修';$('refineSelection').title='按当前选区做 SAM 精修边界，可撤销；不会自动覆盖其他已选部位';relocate($('commonContext'),'#seamUndoGuide');
for(const id of ['undo','newSelection','clear'])relocate($('commonContext'),'#'+id);$('newSelection').textContent='新选区';$('clear').textContent='清空';
const brand=document.querySelector('header span');brand.textContent='服装裁片工作台';const project=$('project').closest('label');project.classList.add('projectName');project.firstChild.textContent='';document.querySelector('header b').after(project);$('project').setAttribute('aria-label','款式名称');
for(const mode of ['point','negative','deleteNode'])relocate($('modelControls'),'[data-tool='+mode+']');relocate($('modelControls'),'#recognize');
relocate($('selectionContext'),$('seamStrength').closest('label'));
for(const id of ['seamUndoGuide','seamLinearize']){const e=$(id);if(e&&!e.closest('#commonContext'))relocate($('rangeControls'),e)}
for(const id of ['deleteNode','vector'])relocate($('rangeControls'),'#'+id);relocate($('rangeControls'),$('smooth').closest('label'));
relocate($('patternDialog'),'#referencePanel');$('referencePanel').querySelector('small').textContent='参考裁片';relocate($('learningControls'),'#learningPanel');
const sampleShortcut=newButton('openTraining','样本与训练',()=>{$('sampleLibrary').click()});$('learningControls').prepend(sampleShortcut);
// Keep context-sensitive polygon controls available without a long scrolling panel.
for(const id of ['undoPolygonPoint','cancelPolygon','closePolygon'])relocate($('penContext'),'#'+id);
const rightPreview=$('previewPanel'),pieceArea=document.createElement('section');pieceArea.id='piecePanel';pieceArea.innerHTML='<div class="pieceHead"><b>当前裁片</b></div><div id="pieceFields"></div><details id="pieceCode"><summary>生产编码（可选）</summary></details>';
relocate(pieceArea.querySelector('#pieceFields'),$('name').closest('label'));relocate(pieceArea.querySelector('#pieceCode'),$('code').closest('label'));for(const id of ['commit','count','pieces'])relocate(pieceArea,'#'+id);
workbenchRight.replaceChildren(rightPreview,pieceArea);rightPreview.querySelector('small').textContent='裁切预览';$('commit').textContent='完成切片 → 下一片';
const footer=document.querySelector('.workspace>footer');footer.textContent='按住空格＝临时抓手 · Alt + 滚轮缩放 · Ctrl/Cmd Z 撤销 · Enter完成 · Esc取消';
const hint=document.createElement('span');hint.id='toolHint';document.querySelector('.workspace>.bar').append(hint);
// Reset isolate mode only on an explicit tool choice, not when rendering a result.
document.addEventListener('click',e=>{if(e.target.closest('[data-tool]'))seamKeepOnly=false},true);
const workbenchRender=render;let workbenchMode='';render=function(){workbenchRender();if(!image&&!busy)status('PSD 单件裁片 → 检查轮廓 → 导出 PSD');
 const selection=['seamPoint','seamRemove','point','negative'].includes(tool),pen=['seamPen','seamGuide','polygon','node','deleteNode'].includes(tool),brush=['add','erase'].includes(tool),range=['box','rangePolygon'].includes(tool);
 $('selectionContext').hidden=!selection;$('penContext').hidden=!pen;$('brushContext').hidden=!brush;$('rangeContext').hidden=!range;
 for(const id of ['seamFinish','seamBack','seamCancel'])$(id).hidden=!['seamPen','seamGuide'].includes(tool);for(const id of ['undoPolygonPoint','cancelPolygon','closePolygon'])$(id).hidden=tool!=='polygon';
 $('cancelBox').hidden=!recognitionRange&&!rangeDrawing;only.hidden=!['seamPoint','seamRemove'].includes(tool);$('seamCandidate').hidden=!['seamPoint','seamRemove'].includes(tool);$('seamModelAssist').hidden=true;$('candidate').hidden=!['point','negative'].includes(tool);only.classList.toggle('active',seamKeepOnly);$('toolCaption').textContent=seamKeepOnly?'仅留本块':({point:'模型保留',negative:'模型去除',seamPoint:'保留区域',seamRemove:'去除区域',seamPen:'沿线描边',seamGuide:'补一段接缝',polygon:'多边形圈选',node:'钢笔修边',add:'笔刷补回',erase:'笔刷擦除',box:'调整识别范围',rangePolygon:'多边形范围',hand:'移动画布'})[tool]||'辅助工具';
 if(workbenchMode!==tool){workbenchMode=tool;$('toolHint').textContent=selection?'在同一衣片内部点击或沿裁边划线；模型不会自动覆盖已选部位':brush?'按住拖动涂抹；圆圈表示笔刷大小':range?'拖边角调整；内部拖动整体移动':tool==='node'?'拖锚点修边，双击边线加点，Delete删点':pen?'沿边缘落点，Enter闭合，Esc取消':''}
};
// A draw mode cannot be safely changed by opening a modal mid-stroke.
for(const b of workbenchLeft.querySelectorAll('[data-tool]')){const handler=b.onclick;b.onclick=e=>{if(advanced.open)advanced.close();return handler(e)}}
const advancedModelClick=e=>{if(e.target.closest('[data-tool],#refineSelection,#recognize,#wholeGarment,#rangePolygonTool'))advanced.close()};advanced.addEventListener('click',advancedModelClick);
window.addEventListener('resize',()=>{if(image)fit()});render();
