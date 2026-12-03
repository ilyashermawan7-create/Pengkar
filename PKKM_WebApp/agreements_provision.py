"""Bounded staff account provisioning; credentials only in private storage/CSV."""
import csv,hashlib,json,os,secrets,time,datetime
from agreements_core import now,canonical,audit,progress,effective

def plan(buildings,per_building):
    result=[{'username':'pengelola.asrama','name':'Bag. Pengelolaan Asrama Dit. ASUS','buildings':buildings,'signer':1}]
    for index,building in enumerate(buildings,1):
        for number in range(1,per_building+1):
            result.append({'username':f'sr.gd{index:02d}.{number:02d}','name':f'Senior Resident {building if building.lower().startswith("gedung") else "Gedung "+building} - SR {number:02d}','buildings':[building],'signer':2})
    return result

def process(queue,job,payload):
    from agreements_jobs import actor,artifact,safe_cell
    activation_mode=payload.get('sr_activation',False)
    entries=payload['entries'] if payload.get('sr_import') else plan(payload['buildings'],payload['per_building']);batch=entries[job['cursor']:job['cursor']+5]
    root=queue.storage()/'staff-credentials'/str(job['id']);root.mkdir(parents=True,exist_ok=True);os.chmod(root,0o700)
    with queue.connect() as c:
        user=actor(c,job)
        if user['role']!='admin':raise ValueError('Provisioning permission revoked')
    secrets_by_username={}
    for entry in batch:
        path=root/(entry['username']+'.json')
        if path.exists():record=json.loads(path.read_text())
        else:
            if activation_mode and entry['signer']==2:
                record={'username':entry['username'],'token':secrets.token_urlsafe(24),'expires':time.time()+7*86400,'hash':queue.hash_password(secrets.token_urlsafe(32))}
            else:
                password='Aa!'+secrets.token_urlsafe(18)
                record={'username':entry['username'],'password':password,'hash':queue.hash_password(password)}
            temporary=path.with_suffix('.tmp-'+secrets.token_hex(6))
            with temporary.open('x') as stream:os.chmod(temporary,0o600);stream.write(canonical(record))
            os.replace(temporary,path)
        secrets_by_username[entry['username']]=record
    with queue.connect() as c:
        c.execute('BEGIN IMMEDIATE');user=actor(c,job)
        if user['role']!='admin':raise ValueError('Provisioning permission revoked')
        if payload.get('sr_import'):
            from agreements_sr_import import buildings,match_building
            if not c.execute("SELECT 1 FROM aa_periods WHERE id=? AND active=1 AND state IN ('Draft','Published')",(payload['period_id'],)).fetchone():raise ValueError('Resident period inactive')
            known=buildings(c,payload['period_id'])
            for entry in batch:
                matched,error=match_building(entry['buildings'][0],known)
                if error:raise ValueError('Resident building data changed; review SR import again')
                entry['buildings']=[matched]
        for offset,entry in enumerate(batch,job['cursor']):
            if c.execute('SELECT 1 FROM aa_provisioned_staff WHERE job_id=? AND ordinal=?',(job['id'],offset)).fetchone():continue
            existing=c.execute('SELECT * FROM users WHERE username=?',(entry['username'],)).fetchone()
            if existing:
                uid=existing['id'];status='existing' if effective(existing)=='asrama' else 'conflict'
                if payload.get('sr_import'):
                    assignments=c.execute('SELECT signer FROM aa_manager_buildings WHERE user_id=?',(uid,)).fetchall()
                    if effective(existing)!='asrama' or not assignments or any(a['signer']!=2 for a in assignments):raise ValueError('Username is no longer an SR account')
                    c.execute('UPDATE users SET full_name=? WHERE id=?',(entry['name'],uid))
                    c.execute('DELETE FROM aa_manager_buildings WHERE user_id=?',(uid,))
                    c.execute('INSERT INTO aa_manager_buildings(user_id,gedung,signer) VALUES(?,?,2)',(uid,entry['buildings'][0]));status='updated'
                    audit(c,user,'sr_assignment_imported',details={'job':job['id'],'user':uid,'buildings':entry['buildings']})
                pending=c.execute('SELECT 1 FROM aa_staff_invitations WHERE user_id=? AND used=0',(uid,)).fetchone()
                assigned=c.execute('SELECT signer,gedung FROM aa_manager_buildings WHERE user_id=?',(uid,)).fetchall()
                if activation_mode and entry['signer']==2 and payload.get('renew_sr_invitations') and pending and existing['active']==0 and effective(existing)=='asrama' and len(assigned)==1 and assigned[0]['signer']==2 and assigned[0]['gedung']==entry['buildings'][0]:
                    status='renewed'

            else:
                record=secrets_by_username[entry['username']]
                uid=c.execute("INSERT INTO users(username,password_hash,full_name,role,dashboard_role,active) VALUES(?,?,?,'asrama','asrama',?)",(entry['username'],record['hash'],entry['name'],0 if activation_mode and entry['signer']==2 else 1)).lastrowid
                c.executemany('INSERT INTO aa_manager_buildings(user_id,gedung,signer) VALUES(?,?,?)',[(uid,b,entry['signer']) for b in entry['buildings']]);status='created'
                audit(c,user,'staff_account_created',details={'job':job['id'],'user':uid,'username':entry['username'],'stage':'senior' if entry['signer']==2 else 'manager','buildings':entry['buildings']})
            if activation_mode and entry['signer']==2 and status in ('created','renewed'):
                record=secrets_by_username[entry['username']]
                c.execute('INSERT INTO aa_staff_invitations(user_id,token_hash,expires_at,used,job_id) VALUES(?,?,?,0,?) ON CONFLICT(user_id) DO UPDATE SET token_hash=excluded.token_hash,expires_at=excluded.expires_at,used=0,job_id=excluded.job_id',(uid,hashlib.sha256(record['token'].encode()).hexdigest(),record['expires'],job['id']))
                status='invited' if status=='created' else status
                audit(c,user,'senior_activation_invited',details={'job':job['id'],'user':uid,'username':entry['username']})
            if payload.get('sr_import'):
                c.execute("INSERT INTO aa_sr_profiles VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET nim=CASE WHEN excluded.nim!='' THEN excluded.nim ELSE aa_sr_profiles.nim END,gedung=excluded.gedung,updated_at=excluded.updated_at",(uid,entry.get('nim',''),entry['buildings'][0],now()))
            c.execute('INSERT INTO aa_provisioned_staff VALUES(?,?,?,?,?)',(job['id'],offset,uid,entry['username'],status))
        cursor=job['cursor']+len(batch);progress(c,job,cursor,cursor)
    if cursor<len(entries):return
    path,relative=artifact(queue,job,'csv');temporary=path.with_suffix('.csv.tmp')
    with queue.connect() as c:results={r['ordinal']:dict(r) for r in c.execute('SELECT * FROM aa_provisioned_staff WHERE job_id=?',(job['id'],))}
    with temporary.open('w',newline='',encoding='utf-8-sig') as stream:
        os.chmod(temporary,0o600);writer=csv.writer(stream);writer.writerow(['Username','Password awal (privat)','Nama akun','Penanda tangan','Gedung penugasan','Status','Tautan aktivasi SR (privat)','Berlaku sampai (UTC)','Kode aktivasi SR (privat)'])
        for index,entry in enumerate(entries):
            status=results[index]['status'];password=''
            if status=='created':password=json.loads((root/(entry['username']+'.json')).read_text())['password']
            link='';expires='';activation_code=''
            if status in ('invited','renewed'):
                record=json.loads((root/(entry['username']+'.json')).read_text())
                link=os.getenv('PKKM_PUBLIC_URL','https://pengkar-pkkm.onrender.com').rstrip('/')+'/asrama/staff/activate/'+record['token']
                activation_code=record['token']
                expires=datetime.datetime.fromtimestamp(record['expires'],datetime.timezone.utc).isoformat()
            writer.writerow([safe_cell(entry['username']),safe_cell(password),safe_cell(entry['name']),'Senior Resident' if entry['signer']==2 else 'Bag. Pengelolaan Asrama Dit. ASUS',safe_cell(' | '.join(entry['buildings'])),{'created':'Dibuat','existing':'Sudah ada; password dan penugasan tidak diubah','conflict':'Konflik username; akun tidak diubah','invited':'Menunggu aktivasi SR','renewed':'Tautan SR diperbarui','updated':'Data/gedung SR diperbarui; password tetap'}[status],link,expires,safe_cell(activation_code)])
    os.replace(temporary,path)
    with path.open('rb') as stream:checksum=hashlib.file_digest(stream,'sha256').hexdigest()
    with queue.connect() as c:
        c.execute('BEGIN IMMEDIATE');progress(c,job,len(entries),len(entries),True,(relative,'Impor_Akun_SR_dan_Aktivasi_PRIVAT.csv' if payload.get('sr_import') else 'Akun_Pengelola_dan_Senior_Resident_PRIVAT.csv',checksum))
        audit(c,user,'staff_credentials_ready',details={'job':job['id'],'total':len(entries)})
