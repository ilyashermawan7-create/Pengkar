import test from 'node:test';
import assert from 'node:assert/strict';
import {srRows} from '../frontend/srRoster.mjs';
test('SR roster keeps real names and NIM and generates a separate staff username',()=>{
 assert.deepEqual(srRows([{NIM:'000000123456','Nama Lengkap':'Senior Simulasi',Gedung:'GD 06'}])[0],{username:'sr.000000123456',nim:'000000123456',nama:'Senior Simulasi',gedung:'GD 06'});
 assert.equal(srRows([{Username:'SR.GD06.01',Nama:'Senior Simulasi',Gedung:'6'}])[0].username,'sr.gd06.01');
});
test('SR roster refuses missing identity, placement and duplicate usernames',()=>{
 const row={Username:'sr.gd01.01',Nama:'Senior Simulasi',Gedung:'1'};
 assert.throws(()=>srRows([{...row,Nama:''}]),/Nama Lengkap/);
 assert.throws(()=>srRows([{...row,Gedung:''}]),/Gedung/);
 assert.throws(()=>srRows([row,row]),/duplikat/);
 assert.throws(()=>srRows([{...row,Username:''}]),/Username/);
});
