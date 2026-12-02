import test from 'node:test';
import assert from 'node:assert/strict';
import {requestData} from '../frontend/requestData.mjs';
test('file downloads preserve binary bytes and still parse authentication errors',async()=>{
 const original=globalThis.fetch;
 try{
  const bytes=new Uint8Array([37,80,68,70,0,128,255]);
  globalThis.fetch=async()=>new Response(bytes,{headers:{'content-type':'application/pdf'}});
  const {data}=await requestData('/api/documents/guide-en-pdf/download',{},45000,'blob');
  assert.ok(data instanceof Blob);
  assert.deepEqual(new Uint8Array(await data.arrayBuffer()),bytes);
  globalThis.fetch=async()=>new Response(JSON.stringify({detail:'Sesi kedaluwarsa'}),{status:401,headers:{'content-type':'application/json'}});
  const result=await requestData('/api/documents/guide-en-pdf/download',{},45000,'blob');
  assert.equal(result.response.status,401);
  assert.deepEqual(result.data,{detail:'Sesi kedaluwarsa'});
 }finally{globalThis.fetch=original;}
});
test('request preserves parsed data and authentication options',async()=>{
 const original=globalThis.fetch;
 try{
  globalThis.fetch=async(url,options)=>{assert.equal(url,'/api/dashboard');assert.equal(options.headers.Authorization,'Bearer test');return new Response(JSON.stringify({activities:[]}),{headers:{'content-type':'application/json'}});};
  const {data}=await requestData('/api/dashboard',{headers:{Authorization:'Bearer test'}});
  assert.deepEqual(data,{activities:[]});
 }finally{globalThis.fetch=original;}
});
test('stalled login requests time out rather than keep the button busy forever',async()=>{
 const original=globalThis.fetch;
 try{
  globalThis.fetch=async(_,options)=>new Promise((resolve,reject)=>options.signal.addEventListener('abort',()=>reject(new DOMException('Aborted','AbortError'))));
  await assert.rejects(requestData('/api/login',{},10),/Server belum merespons/);
 }finally{globalThis.fetch=original;}
});
test('timeout covers stalled response body as well as initial connection',async()=>{
 const original=globalThis.fetch;
 try{
  globalThis.fetch=async(_,options)=>({headers:new Headers({'content-type':'application/json'}),json:()=>new Promise((resolve,reject)=>options.signal.addEventListener('abort',()=>reject(new DOMException('Aborted','AbortError'))))});
  await assert.rejects(requestData('/api/dashboard',{},10),/Server belum merespons/);
 }finally{globalThis.fetch=original;}
});
test('invalid JSON reports a recoverable loading error',async()=>{
 const original=globalThis.fetch;
 try{globalThis.fetch=async()=>new Response('{',{headers:{'content-type':'application/json'}});await assert.rejects(requestData('/api/dashboard'),/belum termuat lengkap/);}
 finally{globalThis.fetch=original;}
});
