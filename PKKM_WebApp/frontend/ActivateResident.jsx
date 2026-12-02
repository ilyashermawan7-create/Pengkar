import React,{useState} from 'react';
import {requestData} from './requestData.mjs';
export default function ActivateResident({token}){
 const [password,setPassword]=useState(''),[confirm,setConfirm]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState(''),[username,setUsername]=useState('');
 const submit=async event=>{
  event.preventDefault();if(password!==confirm){setError('Konfirmasi password tidak sama.');return;}
  setBusy(true);setError('');
  try{
   const {response,data}=await requestData('/api/asrama-agreements/activate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token,password})});
   if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Aktivasi gagal. Periksa isian.');
   setUsername(data.username);window.history.replaceState({},'','/');
  }catch(error){setError(error.message);}finally{setPassword('');setConfirm('');setBusy(false);}
 };
 return <main className="min-h-screen bg-slate-50 p-6 flex items-center justify-center"><section className="w-full max-w-lg bg-white border rounded-2xl p-6 space-y-5"><img src="/static/images/logo-kka.png" className="w-64 max-w-full" alt="Direktorat KKA"/><h1 className="text-xl font-extrabold">Aktivasi Akun Penghuni Asrama</h1>{username?<><p>Akun aktif. Login menggunakan NIM <strong>{username}</strong> dan password yang baru Anda buat.</p><a href="/" className="block bg-red-700 text-white rounded-xl p-3 text-center font-bold">Buka Login</a></>:<><p className="text-sm text-slate-600">Tautan pribadi ini berlaku sekali. Buat password akun Anda; jangan bagikan tautan atau password kepada orang lain.</p><form onSubmit={submit} className="space-y-4"><label className="block text-sm">Password baru<input type="password" required minLength={12} maxLength={512} autoComplete="new-password" value={password} onChange={event=>setPassword(event.target.value)} className="block w-full border rounded-lg p-3 mt-1"/></label><label className="block text-sm">Konfirmasi password<input type="password" required minLength={12} maxLength={512} autoComplete="new-password" value={confirm} onChange={event=>setConfirm(event.target.value)} className="block w-full border rounded-lg p-3 mt-1"/></label><button disabled={busy} className="w-full bg-red-700 text-white font-bold p-3 rounded-xl">{busy?'Memproses…':'Aktifkan Akun'}</button></form></>}{error&&<p role="alert" className="text-red-700">{error}</p>}</section></main>;
}
