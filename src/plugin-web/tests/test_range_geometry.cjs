const assert=require('node:assert/strict'),R=require('../app/range_geometry.js');
assert.deepEqual(R.resize([20,20,80,80],'n',[50,5],100,100),[20,5,80,80]);assert.deepEqual(R.resize([20,20,80,80],'se',[99,120],100,100),[20,20,99,100]);
assert.deepEqual(R.move(R.rectangle([20,20,80,80]),50,-50,100,100),R.rectangle([40,0,100,60]));
const triangle=[[10,10],[90,10],[10,90]];assert(R.contains(triangle,[20,20]));assert(!R.contains(triangle,[80,80]));assert(R.valid(triangle));assert(!R.valid([[10,10],[90,90],[90,10],[10,90]]));
console.log('PASS: rectangle sides/corners, bounded movement, polygon containment and invalid-shape rejection');
