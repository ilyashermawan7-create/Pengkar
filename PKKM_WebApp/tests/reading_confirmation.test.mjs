import test from 'node:test';
import assert from 'node:assert/strict';
import {confirmReading} from '../frontend/readingConfirmation.mjs';
const status=n=>Object.assign(new Error('HTTP '+n),{status:n});
test('reading confirmation recovers from temporary 502 without retrying signature submission',async()=>{
 let attempts=0;const paths=[];const retries=[];
 const result=await confirmReading(async(path)=>{paths.push(path);if(++attempts<3)throw status(502);return {receipt:'synthetic'};},'/letters/1/reading-complete',{}, {onRetry:n=>retries.push(n),pause:async()=>{}});
 assert.equal(result.receipt,'synthetic');assert.deepEqual(retries,[1,2]);assert.equal(paths.length,3);assert.ok(paths.every(p=>p.endsWith('/reading-complete')));
});
test('permission, expired session and changed letter errors are never retried',async()=>{
 for(const code of [401,403,409,422]){let calls=0;await assert.rejects(confirmReading(async()=>{calls++;throw status(code);},'/reading-complete',{}, {pause:async()=>{}}),e=>e.status===code);assert.equal(calls,1);}
});
test('persistent gateway failure stops and provides a specific retry instruction',async()=>{
 let calls=0;await assert.rejects(confirmReading(async()=>{calls++;throw status(503);},'/reading-complete',{}, {pause:async()=>{}}),/Coba Ulang Konfirmasi Membaca/);assert.equal(calls,3);
});
test('closing the letter cancels pending retries',async()=>{
 const controller=new AbortController();let calls=0;
 await assert.rejects(confirmReading(async()=>{calls++;throw status(504);},'/reading-complete',{}, {signal:controller.signal,onRetry:()=>controller.abort()}),e=>e.name==='AbortError');assert.equal(calls,1);
});
