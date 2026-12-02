import test from 'node:test';
import assert from 'node:assert/strict';
import {rosterRows} from '../frontend/agreementRoster.mjs';
const row={NIM:'000000000001',Nama:'Penghuni Simulasi','Program Studi':'Prodi Simulasi',Gedung:'A',Kamar:'101'};
test('roster keeps leading zeroes and placement without guessing missing values',()=>{
 assert.deepEqual(rosterRows([row])[0],{nim:'000000000001',nama:'Penghuni Simulasi',prodi:'Prodi Simulasi',gedung:'A',blok:'',kamar:'101',angkatan:''});
 assert.throws(()=>rosterRows([{...row,Gedung:''}]),/lengkapi/);
});
test('roster rejects duplicate NIM, invalid identity and missing required fields',()=>{
 assert.throws(()=>rosterRows([row,row]),/duplikat/);
 assert.throws(()=>rosterRows([{...row,NIM:'123'}]),/6–30/);
 assert.throws(()=>rosterRows([{...row,Nama:''}]),/lengkapi/);
 assert.equal(rosterRows([{...row,Nama:'','Program Studi':''}],true)[0].nim,row.NIM);
});
