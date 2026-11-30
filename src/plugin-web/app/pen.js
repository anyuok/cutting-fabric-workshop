/* Node format: [x,y,inX,inY,outX,outY]. Two-value nodes remain corners. */
(function(root){
function smoothPaths(paths){return paths.map(c=>c.map((p,i)=>{if(p.length===6)return p.slice();let a=c[(i+c.length-1)%c.length],b=c[(i+1)%c.length];let dx=(b[0]-a[0])/8,dy=(b[1]-a[1])/8;return[p[0],p[1],p[0]-dx,p[1]-dy,p[0]+dx,p[1]+dy]}))}
function drawPath(ctx,c){if(!c.length)return;ctx.moveTo(c[0][0],c[0][1]);for(let j=1;j<=c.length;j++){let a=c[(j-1)%c.length],b=c[j%c.length];if(a.length===6||b.length===6)ctx.bezierCurveTo(a[4]??a[0],a[5]??a[1],b[2]??b[0],b[3]??b[1],b[0],b[1]);else ctx.lineTo(b[0],b[1])}ctx.closePath()}
function moveNode(node,x,y){let dx=x-node[0],dy=y-node[1];node[0]=x;node[1]=y;if(node.length===6){node[2]+=dx;node[3]+=dy;node[4]+=dx;node[5]+=dy}return node}
function splitSegment(c,i,t=.5){let a=c[i],b=c[(i+1)%c.length];let mix=(a,b)=>[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t];let p=[a[0],a[1]],q=[a[4]??a[0],a[5]??a[1]],r=[b[2]??b[0],b[3]??b[1]],s=[b[0],b[1]];let pq=mix(p,q),qr=mix(q,r),rs=mix(r,s),pqr=mix(pq,qr),qrs=mix(qr,rs),mid=mix(pqr,qrs);if(a.length<6)a.push(a[0],a[1],a[0],a[1]);if(b.length<6)b.push(b[0],b[1],b[0],b[1]);a[4]=pq[0];a[5]=pq[1];b[2]=rs[0];b[3]=rs[1];let n=[...mid,...pqr,...qrs];c.splice(i+1,0,n);return n}
function pointOnSegment(a,b,t){let u=1-t;return[0,1].map(k=>u*u*u*a[k]+3*u*u*t*(a[k+4]??a[k])+3*u*t*t*(b[k+2]??b[k])+t*t*t*b[k])}
const api={smoothPaths,drawPath,moveNode,splitSegment,pointOnSegment};if(typeof module!=='undefined')module.exports=api;else Object.assign(root,api);
})(globalThis);
