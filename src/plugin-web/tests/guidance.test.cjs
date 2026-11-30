const test=require('node:test'),assert=require('node:assert/strict');
const {chooseLocalBox}=require('../app/guidance.js');
test('body click retains preferred local box after selecting uploaded pattern',()=>{const b={后背:[30,20,70,80],画面右袖:[65,20,95,80]};assert.deepEqual(chooseLocalBox(b,[50,50],'后背'),b.后背)});
test('sleeve click outside body uses sleeve rather than stale body scope',()=>{const b={后背:[30,20,70,80],画面右袖:[65,20,95,80]};assert.deepEqual(chooseLocalBox(b,[85,50],'后背'),b.画面右袖)});
test('outside known ranges does not invent a box',()=>assert.equal(chooseLocalBox({后背:[30,20,70,80]},[10,90],'后背'),null));

test('local exclusions never exclude positive points',()=>{const {suggestExclusions}=require('../app/guidance.js');const b={前片:[30,20,70,80],右袖:[65,20,95,80]};assert.deepEqual(suggestExclusions(b,[50,50],'前片',[[50,50],[80,50]]),[])});
