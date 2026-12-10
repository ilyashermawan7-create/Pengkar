"""Admin-only, identity-checked student account recovery. Never changes consent evidence."""
import hashlib,json,re,unicodedata
from fastapi import Depends,HTTPException,Request
from pydantic import BaseModel,Field,ConfigDict
from agreements_core import canonical,effective,audit,enqueue,now,valid_content,period_active,room_members,progress

def key(value):return ''.join(c for c in unicodedata.normalize('NFKC',str(value or '')).casefold() if c.isalnum())
def building_code(value):
    value=unicodedata.normalize('NFKC',str(value or '')).strip()
    match=re.search(r'\(\s*(\d+|[a-f])\s*\)\s*$',value,re.I) or re.fullmatch(r'(?:gd\.?\s*|gedung\s*)?(\d+|[a-f])',value,re.I)
    return match[1].upper().lstrip('0') if match else key(value)
class RecoveryRow(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra='forbid')
    nama:str=Field(min_length=2,max_length=200)
    nim:str=Field(default='',max_length=30)
    gedung:str=Field(min_length=1,max_length=100)
    kamar:str=Field(default='',max_length=30)
    kendala:str=Field(default='',max_length=1000)
class RecoveryRequest(BaseModel):
    rows:list[RecoveryRow]=Field(min_length=1,max_length=250)
class RecoveryApply(RecoveryRequest):
    password:str=Field(min_length=12,max_length=512)
    preview_hash:str=Field(min_length=64,max_length=64)
    acknowledged:bool

def diagnose(c,resident):
    letters=c.execute("SELECT * FROM aa_letters WHERE resident_id=? AND is_current=1 AND period_id IN (SELECT id FROM aa_periods WHERE state!='Archived') ORDER BY id DESC",(resident['id'],)).fetchall()
    if not letters:return ['Surat belum diterbitkan pada periode yang tersedia; pengelola perlu memeriksa roster/periode.']
    reasons=[]
    for l in letters:
        prefix=f"Surat #{l['id']}: "
        if not valid_content(l):reasons.append(prefix+'Integritas surat bermasalah; jangan lewati validasi. Hubungi Admin.');continue
        if l['status'] in ('Ditolak','Perlu Revisi'):reasons.append(prefix+'Perlu versi perbaikan dari Admin, bukan reset persetujuan lama.');continue
        if l['accepted_at']:
            if l['status']=='Selesai':reasons.append(prefix+'Sudah TTD dan PDF final tersedia; tidak perlu TTD ulang.')
            else:
                mates=room_members(c,l);pending=sum(not m['signed'] for m in mates)
                reasons.append(prefix+f"TTD mahasiswa sudah tersimpan; {pending} penghuni kamar belum menyetujui. Tunggu TTD petugas/PDF final.")
            continue
        if not period_active(c,l):reasons.append(prefix+'Periode/gedung nonaktif; Admin harus memeriksa periode sebelum mahasiswa dapat TTD.');continue
        if l['status']=='Draft':reasons.append(prefix+'Surat masih Draft; belum dapat disetujui mahasiswa.');continue
        reasons.append(prefix+'Belum TTD: buka surat, gulir DI DALAM kotak isi sampai akhir, centang A–F dan pernyataan membaca, gambar/unggah TTD, lalu Submit Persetujuan. Nama masuk bagian A/PDF setelah persetujuan tersimpan.')
    return reasons

def preview(c,rows):
    residents=[dict(r) for r in c.execute('SELECT * FROM aa_residents WHERE active=1')]
    results=[];seen=set()
    for i,raw in enumerate(rows,1):
        row=raw.model_dump() if hasattr(raw,'model_dump') else raw
        out={'row':i,**row,'ready':False,'reason':'','target':None,'diagnostics':[]}
        scope=[r for r in residents if building_code(r['gedung'])==building_code(row['gedung'])]
        matched=[r for r in scope if r['nim']==row['nim']] if row['nim'] else [r for r in scope if key(r['nama'])==key(row['nama'])]
        if len(matched)!=1:out['reason']='Tidak ditemukan/ambigu. Verifikasi NIM, nama, dan gedung pada roster; sistem tidak menebak NIM.'
        else:
            r=matched[0]
            if key(r['nama'])!=key(row['nama']):out['reason']='Nama pada NIM berbeda dari laporan; verifikasi identitas sebelum reset.'
            elif row['kamar'] and key(r['kamar'])!=key(row['kamar']):out['reason']='Kamar berbeda dari laporan; periksa data penghuni.'
            elif 'nimsalah' in key(row['kendala']):out['reason']='Dilaporkan NIM salah; koreksi identitas lebih dulu, tidak diubah otomatis.'
            elif r['id'] in seen:out['reason']='Duplikat penghuni dalam daftar; dilewati.'
            else:
                target=c.execute('SELECT * FROM users WHERE username=?',(r['nim'],)).fetchone()
                if (target and effective(target)!='mahasiswa') or (r['user_id'] and (not target or r['user_id']!=target['id'])):out['reason']='Akun tertaut konflik atau bukan mahasiswa; perlu pemeriksaan Admin.'
                else:
                    seen.add(r['id']);out.update(ready=True,target={'resident_id':r['id'],'nim':r['nim'],'nama':r['nama'],'gedung':r['gedung'],'kamar':r['kamar'],'user_id':target['id'] if target else None,'active':bool(target and target['active'])})
                    out['diagnostics']=diagnose(c,r)
        results.append(out)
    # No credentials in previews, fingerprints, or job result reports.
    fingerprint=hashlib.sha256(canonical(results).encode()).hexdigest()
    return {'items':results,'ready':sum(r['ready'] for r in results),'skipped':sum(not r['ready'] for r in results),'preview_hash':fingerprint}

def register(app,connect,auth,hash_password):
    def admin(user):
        if user['role']!='admin':raise HTTPException(403,'Pemulihan akun hanya untuk Super Admin')
    @app.post('/api/asrama-agreements/account-recovery/preview')
    def recovery_preview(data:RecoveryRequest,user=Depends(auth)):
        admin(user)
        with connect() as c:return preview(c,data.rows)
    @app.post('/api/asrama-agreements/account-recovery',status_code=202)
    def recovery_apply(data:RecoveryApply,request:Request,user=Depends(auth)):
        admin(user)
        if not data.acknowledged:raise HTTPException(422,'Periksa identitas lalu centang konfirmasi pemulihan')
        hashed=hash_password(data.password)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');checked=preview(c,data.rows)
            if checked['preview_hash']!=data.preview_hash:raise HTTPException(409,'Data berubah sejak pratinjau. Periksa pratinjau ulang sebelum memproses.')
            if not checked['ready']:raise HTTPException(422,'Tidak ada akun yang cocok untuk diproses')
            targets=[r['target'] for r in checked['items'] if r['ready']]
            # Only password hash, never plaintext, is persisted to the private job.
            payload={'targets':targets,'password_hash':hashed,'ip':request.client.host if request.client else '', 'ua':request.headers.get('user-agent','')[:1000]}
            job=enqueue(c,'account-recovery',payload,user['id'],len(targets))
            audit(c,user,'student_recovery_queued',details={'job':job,'count':len(targets),'skipped':checked['skipped']},meta={'ip':payload['ip'],'ua':payload['ua']})
        return {'job_id':job,'total':len(targets),'skipped':checked['skipped']}

def process(queue,job,payload):
    from agreements_jobs import actor,artifact,safe_cell
    import csv,os
    with queue.connect() as c:
        c.execute('BEGIN IMMEDIATE');user=actor(c,job)
        if user['role']!='admin':raise ValueError('Administrator permission revoked')
        targets=payload['targets'];batch=targets[job['cursor']:job['cursor']+25];results=payload.get('results',[])
        for t in batch:
            r=c.execute('SELECT * FROM aa_residents WHERE id=? AND active=1',(t['resident_id'],)).fetchone()
            target=c.execute('SELECT * FROM users WHERE username=?',(t['nim'],)).fetchone()
            valid=bool(r and r['nim']==t['nim'] and r['nama']==t['nama'] and r['gedung']==t['gedung'] and r['kamar']==t['kamar'])
            if not valid or (target and (effective(target)!='mahasiswa' or target['id']!=t['user_id'])) or (not target and t['user_id']) or (r['user_id'] and (not target or r['user_id']!=target['id'])):
                results.append([t['nim'],t['nama'],'Dilewati: identitas/tautan akun berubah sejak pratinjau']);continue
            if target:
                uid=target['id'];c.execute('UPDATE users SET active=1,password_hash=? WHERE id=?',(payload['password_hash'],uid))
            else:uid=c.execute("INSERT INTO users(username,password_hash,full_name,role,dashboard_role,active) VALUES(?,?,?,'viewer','mahasiswa',1)",(r['nim'],payload['password_hash'],r['nama'])).lastrowid
            c.execute('UPDATE aa_residents SET user_id=?,updated_at=? WHERE id=?',(uid,now(),r['id']))
            c.execute('DELETE FROM sessions WHERE user_id=?',(uid,))
            c.execute('UPDATE aa_invitations SET used=1 WHERE resident_id=?',(r['id'],))
            audit(c,user,'student_account_recovered',details={'job':job['id'],'resident':r['id'],'user':uid},meta={'ip':payload['ip'],'ua':payload['ua']})
            results.append([r['nim'],r['nama'],'Aktif dan password baru tersimpan; login menggunakan NIM'])
        cursor=job['cursor']+len(batch);finished=cursor>=len(targets);result=None
        if finished:
            path,relative=artifact(queue,job,'csv');temporary=path.with_suffix('.csv.tmp')
            with open(temporary,'w',encoding='utf-8-sig',newline='') as stream:
                os.chmod(temporary,0o600);writer=csv.writer(stream);writer.writerow(['NIM','Nama','Hasil']);writer.writerows([[safe_cell(v) for v in row] for row in results])
            temporary.replace(path);result=(relative,'Hasil_Pemulihan_Akun.csv',hashlib.sha256(path.read_bytes()).hexdigest())
            c.execute('UPDATE aa_jobs SET payload=? WHERE id=?',(canonical({'targets':[],'results':[]}),job['id']))
        else:c.execute('UPDATE aa_jobs SET payload=? WHERE id=?',(canonical({**payload,'results':results}),job['id']))
        progress(c,job,cursor,cursor,finished,result)
