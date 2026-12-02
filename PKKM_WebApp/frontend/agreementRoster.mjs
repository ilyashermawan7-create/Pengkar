import * as XLSX from 'xlsx';
const columns=['NIM','Nama','Program Studi','Gedung','Blok','Kamar','Angkatan'];
const key=value=>String(value||'').toLowerCase().replace(/[^a-z0-9]/g,'');
export function rosterRows(rows,fromMaster=false){
 if(!rows.length||rows.length>10000)throw Error('Berkas harus berisi 1–10.000 baris penghuni.');
 const seen=new Set();
 return rows.map((raw,index)=>{
  const data=Object.fromEntries(Object.entries(raw).map(([name,value])=>[key(name),String(value??'').trim()]));
  const row={nim:data.nim||'',nama:data.nama||data.namamahasiswa||data.namalengkap||'',prodi:data.programstudi||data.prodi||'',gedung:data.gedung||'',blok:data.blok||'',kamar:data.kamar||'',angkatan:data.angkatan||''};
  if(!/^\d{6,30}$/.test(row.nim))throw Error(`Baris ${index+2}: NIM harus 6–30 angka. Simpan sebagai teks agar nol awal tidak hilang.`);
  if(seen.has(row.nim))throw Error(`Baris ${index+2}: NIM duplikat dalam file.`);
  if(!row.gedung||!row.kamar||(!fromMaster&&(!row.nama||!row.prodi)))throw Error(`Baris ${index+2}: lengkapi nama, prodi, gedung, dan kamar (nama/prodi boleh ditarik dari master).`);
  seen.add(row.nim);return row;
 });
}
export async function readRoster(file,fromMaster=false){
 if(!file||file.size>10*1024*1024)throw Error('Gunakan Excel/CSV maksimal 10 MB.');
 const book=XLSX.read(await file.arrayBuffer(),{type:'array'});
 return rosterRows(XLSX.utils.sheet_to_json(book.Sheets[book.SheetNames[0]],{defval:'',raw:false,blankrows:false}),fromMaster);
}
export function downloadRosterTemplate(){
 const book=XLSX.utils.book_new(),sheet=XLSX.utils.aoa_to_sheet([columns]);
 XLSX.utils.book_append_sheet(book,sheet,'Penghuni');XLSX.writeFile(book,'Template_Penghuni_Surat_Asrama.xlsx');
}
