/* Find an editable recognition scope without changing the selection mask. */
const smartRangeTool=document.createElement('button');smartRangeTool.id='smartRangeTool';smartRangeTool.dataset.tool='smartRange';smartRangeTool.className='railTool';smartRangeTool.textContent='智能范围';smartRangeTool.title='当前部署入口已临时屏蔽，二期恢复';smartRangeTool.hidden=true;
document.querySelector('#toolRail [data-tool=box]').before(smartRangeTool);
let smartRangePointer=null,smartRangeReturn='seamPoint';
smartRangeTool.onclick=()=>{
 if(!image)return jointMessage('请先上传图片');if(busy)return jointMessage('正在处理，请完成后再锁定范围',true);
 if(editingBackground)return jointMessage('请先完成背景修正，再锁定衣片范围');
 if(seamAnchor||poly.length||rangeDrawing)return jointMessage('请先完成或取消当前描边，再智能锁定范围');
 if(tool!=='smartRange')smartRangeReturn=tool;smartRangePointer=null;rangeMode('smartRange');
 jointMessage('请单击衣片内部：先识别并锁定范围，再使用保留工具选择。Esc 返回。');
};
async function smartRangeLock(point){
 if(!image||busy)return;
 if(point[0]<0||point[1]<0||point[0]>=image.width||point[1]>=image.height)return jointMessage('请点击图片内部');
 const source=image;busy=true;render();jointMessage('正在识别衣片范围，当前选区保持不变…',true);
 try{
  await new Promise(resolve=>requestAnimationFrame(resolve));if(source!==image||tool!=='smartRange')return;
  const candidate=jointPanelCandidate({positive:[point],negative:[]},{ignoreRange:true});
  if(!candidate){jointMessage('未找到可靠的闭合范围，原范围和选区未改动。可换位置点击，或用「范围」手动框定。');return}
  const area=path=>Math.abs(path.reduce((sum,a,i)=>{const b=path[(i+1)%path.length];return sum+a[0]*b[1]-a[1]*b[0]},0));
  const outer=candidate.paths.filter(path=>RangeGeometry.contains(path,point)).sort((a,b)=>area(b)-area(a))[0];
  if(!outer)throw Error('没有找到包含点击位置的完整边界');
  let tolerance=Math.max(2,Math.max(image.width,image.height)/300),polygon;
  for(let i=0;i<8;i++){polygon=SeamGeometry.simplify([...outer,outer[0]],tolerance).slice(0,-1);if(polygon.length<=64)break;tolerance*=1.5}
  if(polygon.length>64||!RangeGeometry.valid(polygon)||!RangeGeometry.contains(polygon,point))throw Error('识别范围边界不完整，请用手动范围调整');
  checkpoint();jointReset();recognitionRange={type:'polygon',points:polygon};rangeDraft=[];rangeDrawing=false;
  rangeInvalidateChoices();rangeSync();document.querySelector('[data-tool=seamPoint]').click();
  jointMessage('已生成橙色范围，选区未改动。不贴边时点「范围修边」拖点、加删点或调曲线，完成后用「保留＋」点内部。');
 }catch(error){jointMessage('智能范围未完成：'+error.message+'；原范围和选区保留')}
 finally{if(source===image){busy=false;if(jointNotice.getAttribute('aria-busy')==='true'){jointNotice.hidden=true;jointNotice.setAttribute('aria-busy','false')}render()}}
}
const smartRangeDown=canvas.onpointerdown,smartRangeUp=canvas.onpointerup,smartRangeCancel=canvas.onpointercancel;
canvas.onpointerdown=e=>{
 if(tool!=='smartRange'||space||e.button!==0)return smartRangeDown(e);
 e.preventDefault();if(!image||busy)return jointMessage('请等待图片处理完成');
 smartRangePointer={point:pos(e),id:e.pointerId};canvas.setPointerCapture(e.pointerId);
};
canvas.onpointerup=async e=>{
 if(!smartRangePointer)return smartRangeUp(e);const start=smartRangePointer;smartRangePointer=null;
 if(start.id!==e.pointerId||tool!=='smartRange')return;
 const end=pos(e);if(Math.hypot(end[0]-start.point[0],end[1]-start.point[1])*zoom>8)return jointMessage('智能范围请单击衣片内部；拖动框定请使用「范围」');
 return smartRangeLock(start.point);
};
canvas.onpointercancel=e=>{smartRangePointer=null;return smartRangeCancel(e)};
window.addEventListener('blur',()=>{smartRangePointer=null});
const smartRangeKeys=document.onkeydown;document.onkeydown=e=>{
 if(tool==='smartRange'&&e.key==='Escape'&&!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)){
  e.preventDefault();smartRangePointer=null;rangeMode(smartRangeReturn);return jointMessage('已退出智能范围，原范围和选区保留');
 }
 return smartRangeKeys(e);
};
const smartRangeRender=render;render=function(){smartRangeRender();if(tool==='smartRange'){
 $('toolCaption').textContent='智能锁定范围';$('toolHint').textContent='单击衣片内部 → 橙色范围锁定 → 保留＋选择；Esc 返回';canvas.style.cursor='crosshair';
}};
