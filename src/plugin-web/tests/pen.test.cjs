const test=require('node:test'),assert=require('node:assert/strict');
const {moveNode,splitSegment,pointOnSegment}=require('../app/pen.js');
test('moving anchor preserves both handle offsets',()=>{assert.deepEqual(moveNode([10,10,5,8,15,12],20,30),[20,30,15,28,25,32])});
test('inserting an anchor preserves the cubic curve',()=>{let c=[[0,0,0,0,20,70],[100,0,80,70,100,0],[100,100]];let old=pointOnSegment(c[0],c[1],.25);splitSegment(c,0,.5);let actual=pointOnSegment(c[0],c[1],.5);assert.ok(Math.hypot(actual[0]-old[0],actual[1]-old[1])<1e-8)});
