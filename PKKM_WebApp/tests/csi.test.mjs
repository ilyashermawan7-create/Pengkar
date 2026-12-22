import test from 'node:test';
import assert from 'node:assert/strict';
import {revisionCsi,calculateCsi,calculateCsiFromStats,csiCategory} from '../frontend/csi.mjs';
const row=answers=>({answers});
test('complete equal-weight CSI follows MSS, WF, WS and five-point scale',()=>{
  const csi=calculateCsi([row(Array(20).fill(3)),row(Array(20).fill(5))]);
  assert.ok(Math.abs(csi.percent-80)<1e-10);assert.equal(csi.status,'Puas');assert.equal(csi.provisional,false);
  assert.equal(csi.items[0].weight,.05);assert.equal(csi.items[0].weightedScore,.2);
  assert.ok(Math.abs(csi.items.reduce((sum,item)=>sum+item.contribution,0)-csi.percent)<1e-10);
});
test('each attribute has equal weight even when respondent completion differs',()=>{
  const csi=calculateCsi([row([1,...Array(19).fill(null)]),row(Array(20).fill(5))]);
  // First attribute MSS=3, nineteen other attributes MSS=5; not mean of respondent averages (3).
  assert.equal(csi.score,4.9);assert.ok(Math.abs(csi.percent-98)<1e-10);
  assert.equal(csi.items[0].count,2);assert.equal(csi.items[1].count,1);
});
test('unanswered attributes are reported explicitly as provisional, never zero-filled',()=>{
  const answers=[null,4,...Array(18).fill(null)];const csi=calculateCsi([row(answers)]);
  assert.equal(csi.percent,80);assert.equal(csi.coverage,1);assert.equal(csi.provisional,true);
  assert.equal(csi.items[0].weight,null);assert.equal(csi.items[1].weight,1);
  assert.deepEqual(answers,[null,4,...Array(18).fill(null)]);
});
test('legacy records, invalid scores and empty answers never create CSI scores',()=>{
  const csi=calculateCsi([{skorTotal:5},row(Array(20).fill(null)),row([0,6,'5',NaN,...Array(16).fill(null)])]);
  assert.equal(csi.percent,null);assert.equal(csi.coverage,0);assert.equal(csi.status,'Belum ada nilai');
});
test('category boundaries are explicit without premature rounding',()=>{
  for(const [score,label] of [[35,'Tidak puas'],[35.01,'Kurang puas'],[50,'Kurang puas'],[50.01,'Cukup puas'],[65,'Cukup puas'],[65.01,'Puas'],[80,'Puas'],[80.01,'Sangat puas']])assert.equal(csiCategory(score),label);
});

test('MSS 3.30 normalizes to 66 percent for all groups',()=>{
  const csi=calculateCsi(Array.from({length:10},(_,i)=>row(Array(20).fill(i<3?4:3))));
  assert.ok(Math.abs(csi.percent-66)<1e-10);
});

test('all 20 questions use divisor five',()=>{
  const csi=calculateCsi([row(Array(20).fill(4))]);
  assert.deepEqual(csi.groups.map(group=>group.divisor),[5,5,5,5,5]);
  assert.deepEqual(csi.groups.map(group=>group.percent),[80,80,80,80,80]);
  assert.deepEqual(csi.items.filter(item=>item.divisor===5).map(item=>item.index+1),Array.from({length:20},(_,i)=>i+1));
  assert.equal(calculateCsi([row(Array(20).fill(5))]).percent,100);
});

test('compact sums and counts produce the same CSI and group percentages as individual answers',()=>{
 const rows=[row(Array(20).fill(4)),row([1,null,2,...Array(17).fill(null)])];
 const stats={responses:2,items:Array.from({length:20},(_,index)=>{const values=rows.map(row=>row.answers[index]).filter(value=>value!==null);return {sum:values.reduce((sum,value)=>sum+value,0),count:values.length};})};
 assert.deepEqual(calculateCsiFromStats(stats),calculateCsi(rows));
});

test('Asrama revision filters activities and weights individual responses',()=>{
  const data=[{id:1,count:3,sums:Array(20).fill(12)},{id:2,count:1,sums:Array(20).fill(5)}];
  assert.equal(revisionCsi(data,new Set()).percent,null);
  assert.equal(revisionCsi(data,new Set([1])).percent,80);
  const both=revisionCsi(data,new Set([1,2,3]));
  assert.equal(both.responses,4);
  assert.equal(both.percent,85);
  assert.ok(both.groups.every(group=>group.percent===85));
});
