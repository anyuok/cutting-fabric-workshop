/* Scope paths use pen nodes; sampled points keep all existing mask APIs aligned. */
const rangeEditButton=document.createElement('button');rangeEditButton.id='rangeEditButton';rangeEditButton.dataset.tool='rangeEdit';rangeEditButton.textContent='范围修边';rangeEditButton.title='像钢笔一样调整橙色范围：拖点、Alt拖点拉曲线、双击边线加点、Delete删点，Enter完成';$('cancelBox').before(rangeEditButton);
let rangeEditActive=null,rangeEditDrag=null;
function rangeEditNodes(){return recognitionRange?.nodes||recognitionRange?.points||[]}
function rangeEditValid(nodes){const points=RangeEditGeometry.flatten(nodes);return RangeEditGeometry.validNodes(nodes,image.width,image.height)&&RangeGeometry.valid(points)}
function rangeEditApply(nodes,record=true){
 if(!rangeEditValid(nodes)){jointMessage('范围越界或边线交叉，已保留原范围；请调整节点位置');return false}
 if(record)checkpoint();recognitionRange={...recognitionRange,type:'polygon',nodes:structuredClone(nodes),points:RangeEditGeometry.flatten(nodes)};rangeInvalidateChoices();rangeSync();render();return true;
}
function rangeEditStart(){
 if(!image||!recognitionRange)return jointMessage('请先用智能范围或手动范围设置边界');if(busy)return jointMessage('正在识别，请完成后再修边');
 if(seamAnchor||poly.length||rangeDrawing)return jointMessage('请先完成或取消当前描边');
 const nodes=RangeEditGeometry.validNodes(recognitionRange.nodes,image.width,image.height)?recognitionRange.nodes:recognitionRange.points;
 recognitionRange={...recognitionRange,type:'polygon',nodes:structuredClone(nodes)};rangeEditActive=null;rangeMode('rangeEdit');
 jointMessage('范围修边：拖动方形锚点；Alt拖锚点拉曲线，拖圆形手柄调弧线；双击边线加点，Delete删点。Enter完成后保留。');
}
function rangeEditCancelDrag(){
 if(!rangeEditDrag)return;recognitionRange=rangeEditDrag.before;if(history.at(-1)===rangeEditDrag.entry)history.pop();rangeEditDrag=null;rangeSync();render();
}
function rangeEditFinish(){
 if(rangeEditDrag)rangeEditStop();jointReset();rangeMode('seamPoint');jointMessage('范围修边已完成，已保留当前裁片像素；用「保留＋」点调整后的范围内部');
}
rangeEditButton.onclick=()=>tool==='rangeEdit'?rangeEditFinish():rangeEditStart();
function rangeEditHit(p){
 const nodes=rangeEditNodes(),radius=8/zoom;
 if(rangeEditActive!==null){const node=nodes[rangeEditActive];if(node?.length===6)for(const handle of [2,4])if(Math.hypot(node[handle]-node[0],node[handle+1]-node[1])>2/zoom&&Math.hypot(p[0]-node[handle],p[1]-node[handle+1])<radius)return{index:rangeEditActive,handle}}
 let hit=null,distance=radius;nodes.forEach((node,index)=>{const d=Math.hypot(p[0]-node[0],p[1]-node[1]);if(d<distance){hit={index};distance=d}});return hit;
}
const rangeEditDown=canvas.onpointerdown,rangeEditMove=canvas.onpointermove,rangeEditUp=canvas.onpointerup,rangeEditCancel=canvas.onpointercancel,rangeEditDouble=canvas.ondblclick;
canvas.onpointerdown=e=>{
 if(tool!=='rangeEdit'||space||e.button!==0)return rangeEditDown(e);if(!image||busy||!recognitionRange)return;
 e.preventDefault();const point=rangePoint(e),hit=rangeEditHit(point);rangeEditActive=hit?.index??null;
 if(hit){checkpoint();rangeEditDrag={hit,before:rangeClone(recognitionRange),entry:history.at(-1),alt:e.altKey};canvas.setPointerCapture(e.pointerId)}render();
};
canvas.onpointermove=e=>{
 if(tool!=='rangeEdit'||space&&!rangeEditDrag)return rangeEditMove(e);
 const point=rangePoint(e);if(!rangeEditDrag){canvas.style.cursor=rangeEditHit(point)?'pointer':'crosshair';return}
 const nodes=structuredClone(rangeEditDrag.before.nodes||rangeEditDrag.before.points),{index,handle}=rangeEditDrag.hit,node=nodes[index];
 if(handle){node[handle]=point[0];node[handle+1]=point[1];if(!e.altKey){const other=handle===2?4:2;node[other]=2*node[0]-point[0];node[other+1]=2*node[1]-point[1]}}
 else if(rangeEditDrag.alt){const dx=point[0]-node[0],dy=point[1]-node[1];nodes[index]=[node[0],node[1],node[0]-dx,node[1]-dy,node[0]+dx,node[1]+dy]}
 else moveNode(node,...point);
 recognitionRange={...recognitionRange,nodes,points:RangeEditGeometry.flatten(nodes)};rangeSync();render();
};
function rangeEditStop(){
 if(!rangeEditDrag)return;const operation=rangeEditDrag;
 if(!rangeEditValid(rangeEditNodes())){rangeEditCancelDrag();return jointMessage('范围越界或边线交叉，已恢复本次拖动前的边界')}
 rangeEditDrag=null;if(JSON.stringify(operation.before)===JSON.stringify(recognitionRange)&&history.at(-1)===operation.entry)history.pop();
 else rangeInvalidateChoices();rangeSync();render();status('范围已调整；双击边线加点，Delete删点，Enter完成后保留');
}
canvas.onpointerup=e=>{if(rangeEditDrag){rangeEditStop();return}return rangeEditUp(e)};
canvas.onpointercancel=e=>{rangeEditCancelDrag();return rangeEditCancel(e)};
window.addEventListener('blur',rangeEditCancelDrag);
canvas.ondblclick=e=>{
 if(tool!=='rangeEdit')return rangeEditDouble?.(e);if(!recognitionRange||busy)return;
 e.preventDefault();const point=rangePoint(e),nodes=structuredClone(rangeEditNodes());if(rangeEditHit(point))return;
 const edge=RangeEditGeometry.nearest(nodes,point);if(!edge||edge.distance>9/zoom||edge.t<.02||edge.t>.98)return jointMessage('请双击橙色边线以增加节点');
 if(nodes.length>=512)return jointMessage('范围节点已达上限，请先删除多余节点');
 splitSegment(nodes,edge.index,edge.t);if(rangeEditApply(nodes))rangeEditActive=edge.index+1;render();
};
const rangeEditKeys=document.onkeydown;document.onkeydown=e=>{
 if(tool==='rangeEdit'&&!e.target.isContentEditable&&!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)){
  if(e.key==='Enter'){e.preventDefault();return rangeEditFinish()}
  if(e.key==='Escape'){e.preventDefault();rangeEditCancelDrag();return rangeEditFinish()}
  if(['Delete','Backspace'].includes(e.key)){
   e.preventDefault();if(rangeEditActive===null)return jointMessage('请先选中一个范围锚点');
   const nodes=structuredClone(rangeEditNodes());if(nodes.length<=3)return jointMessage('闭合范围至少保留三个锚点');
   const index=rangeEditActive;nodes.splice(index,1);if(rangeEditApply(nodes))rangeEditActive=index%nodes.length;render();return;
  }
  if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();const n=rangeEditNodes().length;rangeEditActive=((rangeEditActive??0)+(e.key==='ArrowRight'?1:-1)+n)%n;render();return}
 }
 return rangeEditKeys(e);
};
const rangeEditLoad=loadImage;loadImage=async function(url){rangeEditDrag=null;rangeEditActive=null;return rangeEditLoad(url)};
const rangeEditUndo=$('undo').onclick;$('undo').onclick=async()=>{if(rangeEditDrag){rangeEditCancelDrag();return}await rangeEditUndo();if(tool==='rangeEdit'&&!recognitionRange)rangeMode('box')};
const rangeEditRemove=$('cancelBox').onclick;$('cancelBox').onclick=()=>{if(busy)return jointMessage('请等待识别完成');rangeEditCancelDrag();rangeEditRemove();if(tool==='rangeEdit')rangeMode('seamPoint')};
const rangeEditRender=render;render=function(){
 rangeEditRender();rangeEditButton.hidden=!recognitionRange;rangeEditButton.textContent=tool==='rangeEdit'?'完成范围修边 / Enter':'范围修边';
 if(tool!=='rangeEdit'||!recognitionRange)return;
 const nodes=rangeEditNodes();if(rangeEditActive!==null&&rangeEditActive>=nodes.length)rangeEditActive=nodes.length-1;
 $('toolCaption').textContent='范围描边修正';$('toolHint').textContent='拖锚点 · Alt拖点拉曲线 · 双击加点 · Delete删点 · Enter完成';ctx.save();ctx.lineWidth=1.5/zoom;
 nodes.forEach((node,index)=>{ctx.fillStyle=index===rangeEditActive?'#dd5c43':'#fff';ctx.strokeStyle='#c87722';ctx.fillRect(node[0]-4/zoom,node[1]-4/zoom,8/zoom,8/zoom);ctx.strokeRect(node[0]-4/zoom,node[1]-4/zoom,8/zoom,8/zoom)});
 const selected=nodes[rangeEditActive];if(selected?.length===6){ctx.strokeStyle='#1d9369';ctx.fillStyle='#fff';for(const k of [2,4]){ctx.beginPath();ctx.moveTo(selected[0],selected[1]);ctx.lineTo(selected[k],selected[k+1]);ctx.stroke();ctx.beginPath();ctx.arc(selected[k],selected[k+1],3/zoom,0,Math.PI*2);ctx.fill();ctx.stroke()}}ctx.restore();
};render();
