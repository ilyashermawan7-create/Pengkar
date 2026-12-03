import * as XLSX from 'xlsx';
const key=value=>String(value||'').toLowerCase().replace(/[^a-z0-9]/g,'');
export function srRows(rows){
 if(!rows.length||rows.length>10000)throw Error('File harus berisi 1–10.000 akun SR.');
 const seen=new Set();return rows.map((raw,index)=>{
  const data=Object.fromEntries(Object.entries(raw).map(([k,v])=>[key(k),String(v??'').trim()]));
  const nim=data.nim||'',nama=data.namalengkap||data.nama||data.namasr||'',gedung=data.gedung||data.namagedung||'';
  let username=(data.username||data.akun|| (nim?'sr.'+nim:'')).toLowerCase();
  if(/^\d+$/.test(username))username='sr.'+username;
  if(!/^[a-z0-9][a-z0-9._-]{2,63}$/.test(username))throw Error(`Baris ${index+2}: isi Username yang valid atau NIM (username otomatis sr.NIM).`);
  if(nim&&!/^\d{6,30}$/.test(nim))throw Error(`Baris ${index+2}: NIM harus 6–30 angka; simpan sebagai teks.`);
  if(nama.length<3||nama.length>200||!gedung||gedung.length>80)throw Error(`Baris ${index+2}: lengkapi Nama Lengkap dan Gedung.`);
  if(seen.has(username))throw Error(`Baris ${index+2}: username duplikat.`);seen.add(username);
  return {username,nim,nama,gedung};
 });
}
export async function readSrRoster(file){
 if(!file||file.size>10*1024*1024)throw Error('Gunakan Excel/CSV maksimal 10 MB.');
 const book=XLSX.read(await file.arrayBuffer(),{type:'array'});return srRows(XLSX.utils.sheet_to_json(book.Sheets[book.SheetNames[0]],{defval:'',raw:false,blankrows:false}));
}
export function downloadSrTemplate(buildings=[],accounts=[]){
 const book=XLSX.utils.book_new();XLSX.utils.book_append_sheet(book,XLSX.utils.aoa_to_sheet([['Username','NIM','Nama Lengkap','Gedung'],...accounts.map(a=>[a.username,a.nim||'',a.nama,a.gedung])]),'Akun SR');
 XLSX.utils.book_append_sheet(book,XLSX.utils.aoa_to_sheet([['Gedung pada data penghuni'],...buildings.map(name=>[name])]),'Referensi Gedung');XLSX.writeFile(book,'Template_Import_Akun_SR.xlsx');
}
