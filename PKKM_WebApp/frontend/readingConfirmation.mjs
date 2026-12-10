// Only the reading receipt may be retried. Never resubmit a signature automatically.
function wait(ms,signal){
 return new Promise((resolve,reject)=>{
  if(signal?.aborted){reject(new DOMException('Cancelled','AbortError'));return;}
  const cancel=()=>{clearTimeout(timer);reject(new DOMException('Cancelled','AbortError'));};
  const timer=setTimeout(()=>{signal?.removeEventListener('abort',cancel);resolve();},ms);
  signal?.addEventListener('abort',cancel,{once:true});
 });
}
export async function confirmReading(api,path,body,{signal,onRetry=()=>{},pause=wait}={}){
 for(let attempt=0;attempt<3;attempt++){
  if(signal?.aborted)throw new DOMException('Cancelled','AbortError');
  try{return await api(path,{method:'POST',body:JSON.stringify(body)});}
  catch(error){
   const transient=[502,503,504].includes(error.status)||error instanceof TypeError||/batas waktu|belum termuat lengkap/i.test(error.message);
   if(signal?.aborted)throw new DOMException('Cancelled','AbortError');
   if(!transient)throw error;
   if(attempt===2){const failure=new Error('Konfirmasi membaca belum tersimpan karena koneksi ke server terganggu'+(error.status?' ('+error.status+')':'')+'. Klik Coba Ulang Konfirmasi Membaca. Checklist dan gambar TTD tidak perlu dihapus.');failure.status=error.status;throw failure;}
   onRetry(attempt+1);await pause(1000*(attempt+1),signal);
  }
 }
}
