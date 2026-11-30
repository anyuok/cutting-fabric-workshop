(function(root){
function chooseLocalBox(boxes,point,preferred){
 const contains=b=>Array.isArray(b)&&b.length===4&&point[0]>=b[0]&&point[0]<=b[2]&&point[1]>=b[1]&&point[1]<=b[3];
 if(contains(boxes[preferred]))return boxes[preferred].slice();
 const candidates=Object.values(boxes).filter(contains).sort((a,b)=>(a[2]-a[0])*(a[3]-a[1])-(b[2]-b[0])*(b[3]-b[1]));
 return candidates.length?candidates[0].slice():null;
}
function suggestExclusions(boxes,point,preferred,positive){
 const target=chooseLocalBox(boxes,point,preferred);if(!target)return [];
 const result=[];for(const b of Object.values(boxes)){const p=[(b[0]+b[2])/2,(b[1]+b[3])/2];if(p[0]>=target[0]&&p[0]<=target[2]&&p[1]>=target[1]&&p[1]<=target[3])continue;if(positive.some(q=>Math.hypot(q[0]-p[0],q[1]-p[1])<Math.max(12,(b[2]-b[0])*.2)))continue;if(!result.some(q=>Math.hypot(q[0]-p[0],q[1]-p[1])<3))result.push(p)}return result;
}
if(typeof module!=='undefined')module.exports={chooseLocalBox,suggestExclusions};else{root.chooseLocalBox=chooseLocalBox;root.suggestExclusions=suggestExclusions;}
})(globalThis);
