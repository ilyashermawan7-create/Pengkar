"""Bounded queue handlers. No mail/WhatsApp is sent; notifications are in-dashboard."""
import hashlib
import json
import os
import secrets
import zipfile
from pathlib import Path
from agreements_core import (now,audit,enqueue,render_letter,valid_content,progress,filtered,effective,canonical,period_active,room_members,room_hash,enrolled_resident,same_resident,approved_identity)

BATCH=100

def actor(c,job):
    user=c.execute('SELECT * FROM users WHERE id=? AND active=1',(job['actor_id'],)).fetchone()
    if not user:raise ValueError('Job owner inactive')
    return {**dict(user),'role':effective(user)}

def job_filter(user,payload):
    where,args=filtered(user,payload.get('filters'))
    if payload.get('letter_id'):
        where+=' AND l.id=?';args.append(payload['letter_id'])
    buildings=payload.get('scope_buildings')
    if buildings is not None:
        where+=' AND l.gedung IN ('+','.join('?' for _ in buildings)+')' if buildings else ' AND 0=1'
        args.extend(buildings)
    return where,args

def attach_signatures(c,record):
    record['signature_images']={}
    record['staff_signature_images']={}
    for stage in ('senior','manager','operator'):
        ident=record.get(stage+'_signature_id')
        if not ident:continue
        evidence=c.execute('SELECT * FROM aa_staff_signatures WHERE id=? AND letter_id=? AND stage=?',(ident,record['id'],stage)).fetchone()
        if not evidence or evidence['content_hash']!=record['content_hash'] or hashlib.sha256(evidence['image']).hexdigest()!=evidence['sha256']:raise ValueError('Staff signature integrity mismatch')
        record['staff_signature_images'][stage]=evidence['image']

    for member in record.get('room_members',[]):
        if not member['signed']:continue
        signature=c.execute('SELECT * FROM aa_signatures WHERE letter_id=?',(member['letter_id'],)).fetchone()
        if not signature:
            consent=c.execute("SELECT details FROM aa_audit WHERE letter_id=? AND action='student_accepted' ORDER BY id DESC LIMIT 1",(member['letter_id'],)).fetchone()
            if consent and json.loads(consent['details']).get('confirmation')=='handwritten_signature':raise ValueError('Signature evidence missing')
            continue  # Historical password-only approvals retain their original evidence.
        if signature['content_hash']!=member['content_hash'] or hashlib.sha256(signature['image']).hexdigest()!=signature['sha256']:raise ValueError('Signature integrity mismatch')
        record['signature_images'][member['nim']]=signature['image']

def process(queue,job):
    payload=json.loads(job['payload'])
    if job['kind']=='account-recovery':
        from agreements_recovery import process as recovery
        return recovery(queue,job,payload)
    if job['kind']=='provision-staff':
        from agreements_provision import process as provision
        return provision(queue,job,payload)
    if job['kind']=='staff-sign':return staff_sign(queue,job,payload)
    if job['kind']=='import':return import_residents(queue,job,payload)
    if job['kind']=='publish':return publish(queue,job,payload)
    if job['kind']=='notify':return notify(queue,job,payload)
    if job['kind']=='preview':return preview(queue,job,payload)
    if job['kind']=='pdf':return pdf(queue,job,payload)
    if job['kind']=='xlsx':return excel(queue,job,payload)
    if job['kind']=='zip':return archive(queue,job,payload)
    if job['kind']=='invite':return invite(queue,job,payload)
    raise ValueError('Unknown job type')

def staff_sign(queue,job,payload):
    from agreements_signing import sign
    from fastapi import HTTPException
    with queue.connect() as c:
        c.execute('BEGIN IMMEDIATE');user=actor(c,job)
        batch=c.execute('SELECT * FROM aa_signing_batches WHERE id=? AND actor_id=?',(payload['batch_id'],user['id'])).fetchone()
        if not batch or hashlib.sha256(batch['image']).hexdigest()!=batch['sha256']:raise ValueError('Batch signature integrity mismatch')
        user['full_name']=batch['signer_name']
        rows=c.execute('SELECT l.*,t.content_hash AS target_hash FROM aa_signing_targets t JOIN aa_letters l ON l.id=t.letter_id WHERE t.batch_id=? AND t.letter_id>? ORDER BY t.letter_id LIMIT 25',(batch['id'],job['cursor'])).fetchall()
        for row in rows:
            if c.execute('SELECT 1 FROM aa_signing_results WHERE job_id=? AND letter_id=?',(job['id'],row['id'])).fetchone():continue
            try:
                if row['content_hash']!=row['target_hash']:raise HTTPException(409,'Isi surat telah berubah')
                sign(c,user,row,batch['stage'],(batch['image'],batch['sha256'],batch['method']),job_id=job['id'])
                outcome,reason='signed',''
            except HTTPException as error:
                outcome,reason='skipped',str(error.detail)
                audit(c,user,'collective_signature_skipped',row['id'],{'job':job['id'],'reason':reason})
            c.execute('INSERT INTO aa_signing_results VALUES(?,?,?,?)',(job['id'],row['id'],outcome,reason))
        progress(c,job,rows[-1]['id'] if rows else job['cursor'],job['processed']+len(rows),len(rows)<25)

def import_residents(queue,job,payload):
    rows=payload['rows'];batch=rows[job['cursor']:job['cursor']+BATCH]
    with queue.connect() as c:
        c.execute('BEGIN IMMEDIATE');user=actor(c,job)
        if user['role'] not in ('admin','asrama'):raise ValueError('Import permission revoked')
        period=c.execute('SELECT * FROM aa_periods WHERE id=?',(payload['period_id'],)).fetchone()
        if period['state'] not in ('Draft','Published') or not period['active']:raise ValueError('Period inactive or publishing')
        skipped=0
        for item in batch:
            if not period_active(c,{'period_id':period['id'],'gedung':item['gedung']}):raise ValueError('Period building inactive')
            if user['role']!='admin' and not c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND gedung=? AND signer=0',(user['id'],item['gedung'])).fetchone():raise ValueError('Building permission revoked')
            existing=c.execute('SELECT gedung FROM aa_residents WHERE nim=?',(item['nim'],)).fetchone()
            if user['role']!='admin' and existing and not c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND gedung=? AND signer=0',(user['id'],existing['gedung'])).fetchone():raise ValueError('Resident building permission revoked')
            prior=enrolled_resident(c,period['id'],item['nim'])
            if prior and same_resident(prior,item,payload.get('from_master',False)) and not (period['state']=='Draft' and payload.get('from_master')):skipped+=1;continue
            if prior and period['state']!='Draft':raise ValueError('Resident already enrolled with different data')
            if c.execute("SELECT 1 FROM aa_letters WHERE period_id=? AND gedung=? AND blok=? AND kamar=? AND operator_at IS NOT NULL AND status!='Selesai'",(period['id'],item['gedung'],item['blok'],item['kamar'])).fetchone():raise ValueError('Room PDF in progress')
            if payload.get('from_master'):
                records=c.execute('SELECT nama,prodi FROM students WHERE nim=? UNION SELECT nama,prodi FROM student_directory WHERE nim=?',(item['nim'],item['nim'])).fetchall()
                if not records:raise ValueError('NIM belum ada pada master; periksa sumber impor')
                identities={(r['nama'].strip(),r['prodi'].strip()) for r in records if r['nama'].strip() and r['prodi'].strip()}
                if len(identities)!=1:raise ValueError('Identitas master kosong atau bertentangan; gunakan sumber nama/prodi yang sudah diverifikasi')
                nama,prodi=next(iter(identities));item={**item,'nama':nama,'prodi':prodi}
            match=c.execute('SELECT * FROM users WHERE username=?',(item['nim'],)).fetchone()
            account=match['id'] if match and effective(match)=='mahasiswa' else None
            c.execute('''INSERT INTO aa_residents(nim,nama,prodi,gedung,blok,kamar,angkatan,user_id,updated_at) VALUES(?,?,?,?,?,?,?,?,?)
              ON CONFLICT(nim) DO UPDATE SET nama=excluded.nama,prodi=excluded.prodi,gedung=excluded.gedung,blok=excluded.blok,kamar=excluded.kamar,angkatan=excluded.angkatan,
              user_id=COALESCE(aa_residents.user_id,excluded.user_id),active=1,updated_at=excluded.updated_at''',
              tuple(item[k] for k in ('nim','nama','prodi','gedung','blok','kamar','angkatan'))+(account,now()))
            resident=c.execute('SELECT id FROM aa_residents WHERE nim=?',(item['nim'],)).fetchone()['id']
            c.execute("UPDATE users SET full_name=? WHERE id=(SELECT user_id FROM aa_residents WHERE id=?) AND COALESCE(NULLIF(dashboard_role,''),role)='mahasiswa'",(item['nama'],resident))
            c.execute('INSERT INTO aa_enrollments(period_id,resident_id,snapshot) VALUES(?,?,?) ON CONFLICT(period_id,resident_id) DO UPDATE SET snapshot=excluded.snapshot',(payload['period_id'],resident,canonical(item)))
            if period['state']=='Published':
                ident=render_letter(c,period,{**item,'id':resident})
                enqueue(c,'notify',{'filters':{'period_id':period['id']},'initial':True,'letter_id':ident},user['id'],1,dedupe='late-notify:'+str(ident))
                audit(c,user,'late_resident_letter_created',ident,{'job':job['id']})
        cursor=job['cursor']+len(batch);finished=cursor>=len(rows)
        progress(c,job,cursor,cursor,finished)
        audit(c,user,'import_residents_batch',details={'job':job['id'],'count':len(batch),'skipped':skipped,'complete':finished})
        if finished:
            # The roster contains identities, not credentials. Release the import payload after processing.
            c.execute('UPDATE aa_jobs SET payload=? WHERE id=?',(json.dumps({'period_id':payload['period_id'],'rows':[]}),job['id']))

def publish(queue,job,payload):
    with queue.connect() as c:
        c.execute('BEGIN IMMEDIATE');user=actor(c,job)
        if user['role']!='admin':raise ValueError('Publish requires admin')
        period=c.execute('SELECT * FROM aa_periods WHERE id=?',(payload['period_id'],)).fetchone()
        rows=c.execute('''SELECT r.*,e.snapshot AS enrollment_snapshot FROM aa_residents r JOIN aa_enrollments e ON e.resident_id=r.id
          WHERE e.period_id=? AND r.active=1 AND r.id>? ORDER BY r.id LIMIT ?''',(period['id'],job['cursor'],BATCH)).fetchall()
        for resident in rows:
            if not c.execute('SELECT 1 FROM aa_letters WHERE period_id=? AND resident_id=?',(period['id'],resident['id'])).fetchone():
                enrollment={**dict(resident),**json.loads(resident['enrollment_snapshot'])}
                ident=render_letter(c,period,enrollment);audit(c,user,'letter_created',ident,{'job':job['id']})
        cursor=rows[-1]['id'] if rows else job['cursor'];count=job['processed']+len(rows)
        finished=len(rows)<BATCH
        progress(c,job,cursor,count,finished)
        if finished:
            c.execute("UPDATE aa_periods SET state='Published' WHERE id=?",(period['id'],))
            enqueue(c,'notify',{'filters':{'period_id':period['id']},'initial':True},user['id'],count,dedupe='initial-notify:'+str(period['id']))
            audit(c,user,'period_published',details={'period':period['id'],'count':count})

def notify(queue,job,payload):
    with queue.connect() as c:
        c.execute('BEGIN IMMEDIATE');user=actor(c,job)
        if user['role'] not in ('admin','asrama'):raise ValueError('Notification permission revoked')
        where,args=job_filter(user,payload)
        statuses="('Draft','Terkirim','Dibaca')" if payload.get('initial') else "('Terkirim','Dibaca')"
        rows=c.execute(f'SELECT l.id,l.resident_id FROM aa_letters l WHERE {where} AND l.status IN {statuses} AND l.id>? ORDER BY l.id LIMIT 50',args+[job['cursor']]).fetchall()
        for row in rows:
            c.execute("UPDATE aa_letters SET status='Terkirim' WHERE id=? AND status='Draft'",(row['id'],))
            message='Surat kesepahaman asrama tersedia. Silakan baca dan berikan persetujuan.' if payload.get('initial') else 'Pengingat: surat kesepahaman asrama Anda belum disetujui.'
            c.execute('INSERT OR IGNORE INTO aa_notifications(resident_id,letter_id,job_id,message,created_at) VALUES(?,?,?,?,?)',(row['resident_id'],row['id'],job['id'],message,now()))
            audit(c,user,'dashboard_notification',row['id'],{'job':job['id'],'reminder':not payload.get('initial')})
        progress(c,job,rows[-1]['id'] if rows else job['cursor'],job['processed']+len(rows),len(rows)<50)
        c.execute('UPDATE aa_jobs SET available_at=? WHERE id=?',( __import__('time').time()+float(os.getenv('AA_NOTIFICATION_BATCH_DELAY','1')),job['id']))

def pdf(queue,job,payload):
    from agreements_pdf import build_pdf
    with queue.connect() as c:
        letter=c.execute('SELECT l.*,p.name AS period_name FROM aa_letters l JOIN aa_periods p ON p.id=l.period_id WHERE l.id=?',(payload['letter_id'],)).fetchone()
        if not letter or not valid_content(letter):raise ValueError('Letter integrity check failed')
        if letter['status']=='Selesai':
            progress(c,job,1,1,True);return
        if letter['status']!='Disetujui Pengelola' or not letter['operator_at']:raise ValueError('Letter not operator-approved')
        record=dict(letter)
        consent=c.execute("SELECT details FROM aa_audit WHERE letter_id=? AND action='student_accepted' ORDER BY id DESC LIMIT 1",(letter['id'],)).fetchone()
        record['accepted_points']=json.loads(consent['details']).get('points',[]) if consent else []
        record['room_members']=json.loads(letter['room_approval'] or '{}').get('members',[])
        record['approved_residents']=approved_identity(record['room_members'])
        for identity in record['approved_residents']:
            member=next(m for m in record['room_members'] if m['nim']==identity['nim'])
            evidence=c.execute('SELECT prodi FROM aa_letters WHERE id=?',(member['letter_id'],)).fetchone();identity['prodi']=evidence['prodi'] if evidence else ''
        attach_signatures(c,record)
    token=secrets.token_urlsafe(24);root=queue.storage()/'letters';root.mkdir(parents=True,exist_ok=True)
    filename=f'{record["id"]}-{record["content_hash"]}.pdf';path=root/filename;temporary=root/(filename+'.tmp-'+secrets.token_hex(6))
    completed=now()
    try:
        build_pdf(record,temporary,token,completed)
        with temporary.open('rb') as stream:checksum=hashlib.file_digest(stream,'sha256').hexdigest()
        os.replace(temporary,path)
        with queue.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            current=c.execute('SELECT * FROM aa_letters WHERE id=?',(record['id'],)).fetchone()
            if not valid_content(current) or current['status']!='Disetujui Pengelola':raise ValueError('Letter changed during PDF build')
            c.execute("UPDATE aa_letters SET status='Selesai',completed_at=?,verification_token=?,pdf_path=?,pdf_hash=? WHERE id=?",(completed,token,'letters/'+filename,checksum,record['id']))
            progress(c,job,1,1,True)
            audit(c,{'id':record.get('operator_by') or record['manager_by'],'full_name':record.get('operator_name') or record['manager_name']},'pdf_finalized',record['id'],{'sha256':checksum,'contentHash':record['content_hash']})
    finally:temporary.unlink(missing_ok=True)

def preview(queue,job,payload):
    from agreements_pdf import build_pdf
    from agreements_core import scope_sql
    with queue.connect() as c:
        user=actor(c,job);where,args=scope_sql(user)
        row=c.execute(f'SELECT l.*,p.name AS period_name FROM aa_letters l JOIN aa_periods p ON p.id=l.period_id WHERE l.id=? AND {where}',[payload['letter_id'],*args]).fetchone()
        if not row or not valid_content(row):raise ValueError('Preview access or integrity changed')
        record=dict(row);record['room_members']=room_members(c,row)
        record['approved_residents']=approved_identity(record['room_members'])
        for identity in record['approved_residents']:
            resident=enrolled_resident(c,row['period_id'],identity['nim']);identity['prodi']=resident['prodi'] if resident else ''
        consent=c.execute("SELECT details FROM aa_audit WHERE letter_id=? AND action='student_accepted' ORDER BY id DESC LIMIT 1",(row['id'],)).fetchone()
        record['accepted_points']=json.loads(consent['details']).get('points',[]) if consent else []
        attach_signatures(c,record)
    root=queue.storage()/'previews';root.mkdir(parents=True,exist_ok=True)
    path=root/(str(job['id'])+'.pdf');temporary=path.with_suffix('.tmp')
    try:
        build_pdf(record,temporary,None,None)
        checksum=hashlib.sha256(temporary.read_bytes()).hexdigest();os.replace(temporary,path)
        with queue.connect() as c:
            c.execute('BEGIN IMMEDIATE');progress(c,job,1,1,True,('previews/'+path.name,'Pratinjau_Surat.pdf',checksum))
            audit(c,user,'pdf_preview_created',record['id'],{'job':job['id']})
    finally:temporary.unlink(missing_ok=True)

def artifact(queue,job,suffix):
    root=queue.storage()/'exports';root.mkdir(parents=True,exist_ok=True)
    # Unpredictable storage names; access still requires an authorized session.
    path=root/f'job-{job["id"]}.{suffix}'
    return path,'exports/'+path.name

def safe_cell(value):
    value='' if value is None else str(value)
    return "'"+value if value.lstrip().startswith(('=','+','-','@')) else value

def excel(queue,job,payload):
    from openpyxl import Workbook
    path,relative=artifact(queue,job,'xlsx');temporary=path.with_suffix('.xlsx.tmp')
    book=Workbook(write_only=True);sheet=book.create_sheet('Surat Asrama')
    keys=('number','nim','nama','prodi','gedung','blok','kamar','angkatan','status','reason','accepted_at','manager_at','completed_at','content_hash')
    sheet.append(['Nomor Surat','NIM','Nama','Prodi','Gedung','Blok','Kamar','Angkatan','Status','Alasan','Persetujuan Mahasiswa UTC','Persetujuan Pengelola UTC','Selesai UTC','SHA-256 Isi'])
    with queue.connect() as c:
        user=actor(c,job)
        if user['role'] not in ('admin','asrama'):raise ValueError('Export permission revoked')
        where,args=job_filter(user,payload)
        rows=c.execute(f'SELECT l.* FROM aa_letters l WHERE {where} ORDER BY l.id',args)
        count=0
        while True:
            batch=rows.fetchmany(BATCH)
            if not batch:break
            for row in batch:sheet.append([safe_cell(row[key]) for key in keys]);count+=1
    try:
        book.save(temporary);os.replace(temporary,path)
        with path.open('rb') as stream:checksum=hashlib.file_digest(stream,'sha256').hexdigest()
        with queue.connect() as c:
            c.execute('BEGIN IMMEDIATE');progress(c,job,count,count,True,(relative,'Rekap_Surat_Asrama.xlsx',checksum));audit(c,user,'export_excel_ready',details={'job':job['id'],'count':count})
    finally:temporary.unlink(missing_ok=True)

def archive(queue,job,payload):
    path,relative=artifact(queue,job,'zip')
    # A process can stop halfway through writing a ZIP central directory. Rebuild
    # from cached PDFs if the archive is invalid or behind the DB checkpoint.
    if path.exists():
        valid=zipfile.is_zipfile(path)
        if valid:
            try:
                with zipfile.ZipFile(path) as existing:
                    names=existing.namelist();valid=len(set(names))==len(names) and len(names)>=job['processed']
            except zipfile.BadZipFile:valid=False
        if not valid:
            path.unlink();job={**job,'cursor':0,'processed':0}
    with queue.connect() as c:
        user=actor(c,job)
        if user['role'] not in ('admin','asrama'):raise ValueError('Export permission revoked')
        where,args=job_filter(user,payload)
        rows=c.execute(f"SELECT l.* FROM aa_letters l WHERE {where} AND l.status='Selesai' AND l.id>? ORDER BY l.id LIMIT 25",args+[job['cursor']]).fetchall()
    with zipfile.ZipFile(path,'a',zipfile.ZIP_DEFLATED) as archive:
        existing=set(archive.namelist())
        for row in rows:
            if not valid_content(row):raise ValueError('Invalid signed content')
            source=queue.storage()/row['pdf_path']
            with source.open('rb') as stream:checksum=hashlib.file_digest(stream,'sha256').hexdigest()
            if checksum!=row['pdf_hash']:raise ValueError('PDF integrity failed')
            name=f'Surat-{row["id"]:08d}-R{row["revision"]}.pdf'
            if name not in existing:archive.write(source,name)
    finished=len(rows)<25;result=None
    if finished:
        with zipfile.ZipFile(path) as completed:
            if completed.testzip() is not None:
                path.unlink();raise ValueError('Incomplete ZIP; will rebuild cached PDFs on retry')
        with path.open('rb') as stream:checksum=hashlib.file_digest(stream,'sha256').hexdigest()
        result=(relative,'Surat_Asrama_Final.zip',checksum)
    with queue.connect() as c:
        c.execute('BEGIN IMMEDIATE');progress(c,job,rows[-1]['id'] if rows else job['cursor'],job['processed']+len(rows),finished,result)
        if finished:audit(c,user,'export_zip_ready',details={'job':job['id'],'count':job['processed']+len(rows)})

def invite(queue,job,payload):
    """Create private, single-use activation links in batches; never shared passwords."""
    import csv
    import time
    from agreements_core import digest,canonical
    root=queue.storage()/'invitations'/str(job['id']);root.mkdir(parents=True,exist_ok=True)
    os.chmod(root,0o700)
    with queue.connect() as c:
        c.execute('BEGIN IMMEDIATE');user=actor(c,job)
        if user['role']!='admin':raise ValueError('Invitation permission revoked')
        rows=c.execute('''SELECT r.* FROM aa_residents r JOIN aa_enrollments e ON e.resident_id=r.id
           WHERE e.period_id=? AND r.active=1 AND r.id>? ORDER BY r.id LIMIT 50''',(payload['period_id'],job['cursor'])).fetchall()
        for row in rows:
            # Existing active student accounts do not need an invitation.
            if row['user_id']:
                existing=c.execute('SELECT * FROM users WHERE id=? AND active=1',(row['user_id'],)).fetchone()
                if existing and effective(existing)=='mahasiswa':continue
            existing=c.execute('SELECT * FROM users WHERE username=? AND active=1',(row['nim'],)).fetchone()
            if existing and effective(existing)=='mahasiswa':
                c.execute('UPDATE aa_residents SET user_id=? WHERE id=? AND user_id IS NULL',(existing['id'],row['id']))
                (root/(str(row['id'])+'.json')).unlink(missing_ok=True)
                continue
            secret=root/(str(row['id'])+'.json')
            record=None
            if secret.exists():
                try:record=json.loads(secret.read_text())
                except (ValueError,OSError):record=None
            if not record or record['expires']<=time.time():
                record={'resident':row['id'],'nim':row['nim'],'nama':row['nama'],'token':secrets.token_urlsafe(24),'expires':time.time()+7*86400}
                temporary=secret.with_suffix('.tmp-'+secrets.token_hex(6))
                with temporary.open('x') as stream:
                    os.chmod(temporary,0o600);stream.write(canonical(record))
                os.replace(temporary,secret)
            c.execute('INSERT INTO aa_invitations(resident_id,token_hash,expires_at,used) VALUES(?,?,?,0) ON CONFLICT(resident_id) DO UPDATE SET token_hash=excluded.token_hash,expires_at=excluded.expires_at,used=0',(row['id'],digest(record['token']),record['expires']))
        finished=len(rows)<50
        if not finished:
            progress(c,job,rows[-1]['id'],job['processed']+len(rows));return
    path,relative=artifact(queue,job,'csv');temporary=path.with_suffix('.csv.tmp')
    base=os.getenv('PKKM_PUBLIC_URL','https://pengkar-pkkm.onrender.com').rstrip('/')
    with temporary.open('w',newline='',encoding='utf-8-sig') as stream:
        os.chmod(temporary,0o600);writer=csv.writer(stream);writer.writerow(['NIM','Nama','Tautan Aktivasi Pribadi (7 hari)'])
        for secret in sorted(root.glob('*.json')):
            record=json.loads(secret.read_text());writer.writerow([safe_cell(record['nim']),safe_cell(record['nama']),base+'/asrama/activate/'+record['token']])
    os.replace(temporary,path)
    with path.open('rb') as stream:checksum=hashlib.file_digest(stream,'sha256').hexdigest()
    with queue.connect() as c:
        c.execute('BEGIN IMMEDIATE');progress(c,job,rows[-1]['id'] if rows else job['cursor'],job['processed']+len(rows),True,(relative,'Undangan_Aktivasi_Pribadi.csv',checksum))
        audit(c,user,'activation_links_ready',details={'job':job['id']})
