import React,{useEffect,useState} from 'react';

export default function DocumentLibrary({api}){
 const [items,setItems]=useState([]),[loading,setLoading]=useState(true),[error,setError]=useState(''),[downloading,setDownloading]=useState(''),[notice,setNotice]=useState(''),[retry,setRetry]=useState(0);
 useEffect(()=>{
  let active=true;setLoading(true);setError('');
  api('/documents').then(data=>{if(active)setItems(data.items);}).catch(error=>{if(active)setError(error.message);}).finally(()=>{if(active)setLoading(false);});
  return()=>{active=false;};
 },[retry]);
 const download=async item=>{
  if(downloading)return;
  setDownloading(item.id);setError('');setNotice('');
  try{
   const blob=await api('/documents/'+encodeURIComponent(item.id)+'/download',{download:true});
   const url=URL.createObjectURL(blob),link=document.createElement('a');
   link.href=url;link.download=item.filename;document.body.appendChild(link);link.click();link.remove();
   setTimeout(()=>URL.revokeObjectURL(url),30000);
   setNotice('Berkas '+item.filename+' siap diunduh. Periksa folder Unduhan / Downloads browser Anda.');
  }catch(error){setError(error.message);}
  finally{setDownloading('');}
 };
 return <main className="p-6 md:p-8 space-y-6 max-w-[1440px] mx-auto w-full" aria-labelledby="documents-title">
  <section className="bg-white border border-slate-200 rounded-2xl p-6 space-y-3">
   <p className="text-xs font-bold text-red-700 uppercase">Pusat Bantuan</p>
   <h1 id="documents-title" className="text-2xl font-extrabold text-slate-900">Dokumen &amp; Panduan</h1>
   <p className="text-sm text-slate-600">Unduh panduan penggunaan Dashboard Pengkar, Asrama, dan PPK Tel-U dalam Bahasa Indonesia atau bahasa Inggris langsung dari aplikasi.</p>
   <p className="text-xs text-slate-500">Pilih PDF untuk membaca, Word untuk menyesuaikan panduan, atau ZIP untuk panduan beserta berkas latihan. Semua contoh menggunakan data simulasi.</p>
  </section>
  {loading&&<p role="status" className="text-sm text-slate-600">Memuat daftar dokumen…</p>}
  {error&&<div role="alert" className="bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800"><p>{error}</p><button type="button" disabled={loading||!!downloading} onClick={()=>setRetry(value=>value+1)} className="mt-3 border border-red-200 rounded-lg px-3 py-2">Muat Ulang Dokumen</button></div>}
  {notice&&<p role="status" className="bg-green-50 border border-green-200 rounded-xl p-4 text-sm text-green-800">{notice}</p>}
  {!loading&&!error&&!items.length&&<p className="text-sm text-slate-600">Belum ada dokumen yang tersedia.</p>}
  {['Bahasa Indonesia','English'].map(language=>{
   const documents=items.filter(item=>item.language===language);
   return documents.length>0&&<section key={language} aria-label={'Dokumen '+language} className="space-y-3">
    <h2 className="font-bold text-lg">{language}</h2>
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">{documents.map(item=><article key={item.id} className="bg-white border border-slate-200 rounded-2xl p-5 flex flex-col gap-3">
     <span className="text-xs font-bold text-red-700">{item.format} · {(item.size/1000000).toLocaleString('id-ID',{maximumFractionDigits:1})} MB</span>
     <h3 className="font-bold text-slate-900">{item.title}</h3>
     <p className="text-sm text-slate-600 flex-1">{item.description}</p>
     <p className="text-xs text-slate-500">Edisi {item.edition} · {new Date(item.publishedAt+'T00:00:00').toLocaleDateString('id-ID',{day:'numeric',month:'long',year:'numeric'})}</p>
     <button type="button" disabled={!!downloading} onClick={()=>download(item)} aria-label={'Unduh '+item.format+' '+language} className="rounded-xl bg-red-700 hover:bg-red-800 disabled:opacity-50 text-white font-bold px-4 py-3 text-sm">{downloading===item.id?'Mengunduh…':'Unduh '+item.format}</button>
    </article>)}</div>
   </section>;
  })}
  <p className="text-xs text-slate-500">Menu dan header impor pada panduan Inggris tetap mengikuti label aplikasi. Gunakan berkas latihan pada lingkungan latihan yang ditetapkan administrator.</p>
 </main>;
}
