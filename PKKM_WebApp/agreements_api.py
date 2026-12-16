from agreement_permissions import can_filter_letters,read_only_monitor,can_manage_resident_accounts
"""Same-app APIs for paperless residence hall agreements."""
import hashlib
import html
import json
import re
import secrets
import time
import logging
from pathlib import Path
from typing import Literal
from fastapi import Depends,HTTPException,Request,Query
from fastapi.responses import FileResponse,HTMLResponse,JSONResponse,Response
from pydantic import BaseModel,ConfigDict,Field,model_validator,field_validator
from agreements_core import (initialize,Queue,STATUSES,PLACEHOLDERS,now,canonical,digest,audit,valid_content,scope_sql,filtered,enqueue,render_letter,effective,checklist,period_active,room_members,room_hash,enrolled_resident,same_resident,letter_sections,approved_identity,sync_central_dorm_manager)

class Input(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra='forbid')
class Template(Input):
    title:str=Field(min_length=3,max_length=200)
    body:str=Field(min_length=50,max_length=100000)
    @model_validator(mode='after')
    def placeholders(self):
        unknown=set(re.findall(r'\{([^{}]+)\}',self.body))-set(PLACEHOLDERS)
        if unknown:raise ValueError('Placeholder tidak dikenal: '+', '.join(sorted(unknown)))
        return self
class PeriodActivity(Input):
    active:bool
class Period(Input):
    name:str=Field(min_length=3,max_length=100)
    template_id:int=Field(gt=0)
class Resident(Input):
    nim:str=Field(pattern=r'^\d{6,30}$')
    nama:str=Field(default='',max_length=200)
    prodi:str=Field(default='',max_length=150)
    gedung:str=Field(min_length=1,max_length=80)
    blok:str=Field(default='',max_length=50)
    kamar:str=Field(min_length=1,max_length=50)
    angkatan:str=Field(default='',max_length=20)
class Import(Input):
    period_id:int=Field(gt=0)
    rows:list[Resident]=Field(min_length=1,max_length=10000)
    from_master:bool=False
    @model_validator(mode='after')
    def complete(self):
        if not self.from_master and any(not r.nama or not r.prodi for r in self.rows):raise ValueError('Nama dan prodi wajib diisi')
        if len({r.nim for r in self.rows})!=len(self.rows):raise ValueError('NIM duplikat dalam file')
        return self
class Assignment(Input):
    user_id:int=Field(gt=0)
    buildings:list[str]=Field(max_length=200)
    all_buildings:bool=False
    signer:bool=False
    signing_stage:Literal['manager','operator','senior']|None=None
    @model_validator(mode='after')
    def nonempty(self):
        if any(not x.strip() or len(x)>80 for x in self.buildings):raise ValueError('Nama gedung tidak valid')
        return self
class Account(Input):
    model_config=ConfigDict(str_strip_whitespace=False,extra='forbid')
    password:str=Field(min_length=12,max_length=512)
class ResidentAccountReset(Account):
    expected_nim:str|None=Field(default=None,max_length=30)
class StaffActivation(Account):
    @field_validator('username',mode='before')
    @classmethod
    def normalize_username(cls,value):
        return value.strip().lower() if isinstance(value,str) else value
    username:str|None=Field(default=None,pattern=r'^[a-z0-9][a-z0-9._-]{2,63}$')
    token:str=Field(pattern=r'^[A-Za-z0-9_-]{32}$')
    full_name:str=Field(min_length=3,max_length=200)
    @model_validator(mode='after')
    def valid_name(self):
        self.full_name=self.full_name.strip()
        if len(self.full_name)<3:raise ValueError('Nama lengkap minimal 3 karakter')
        return self
class Activation(Account):
    nim:str|None=Field(default=None,pattern=r'^\d{6,30}$')
    token:str=Field(pattern=r'^[A-Za-z0-9_-]{32}$')
class ReadComplete(Input):
    content_hash:str=Field(pattern=r'^[a-f0-9]{64}$')
    reached_end:Literal[True]
class ProvisionStaff(Input):
    buildings:list[str]=Field(min_length=18,max_length=18)
    per_building:int=Field(default=6,ge=1,le=10)
    renew_sr_invitations:bool=False
    acknowledged:Literal[True]
    @model_validator(mode='after')
    def valid_buildings(self):
        self.buildings=[b.strip() for b in self.buildings]
        if any(not b or len(b)>80 for b in self.buildings) or len(set(self.buildings))!=18:raise ValueError('Isi tepat 18 nama gedung yang unik')
        return self
class SRRow(Input):
    username:str=Field(pattern=r'^[a-z0-9][a-z0-9._-]{2,63}$')
    nim:str=Field(default='',pattern=r'^(?:\d{6,30})?$')
    nama:str=Field(min_length=3,max_length=200)
    gedung:str=Field(min_length=1,max_length=80)
class SRImport(Input):
    period_id:int=Field(gt=0)
    rows:list[SRRow]=Field(min_length=1,max_length=10000)
    @model_validator(mode='after')
    def unique(self):
        if len({r.username for r in self.rows})!=len(self.rows):raise ValueError('Username SR duplikat dalam file')
        return self
class ResetResidents(Input):
    confirmation:str=Field(min_length=1,max_length=100)
    password:str=Field(min_length=1,max_length=512)
class Signature(Input):
    method:Literal['draw','upload']
    image:str=Field(min_length=30,max_length=2800000)
class Acceptance(Input):
    receipt:str=Field(min_length=20,max_length=200)
    acknowledged:Literal[True]
    points:list[str]=Field(default_factory=list,max_length=1000)
    signature:Signature
class Decision(Input):
    action:Literal['approve','revision','reject']
    reason:str=Field(default='',max_length=2000)
    signature:Signature
class Reissue(Input):
    body:str=Field(min_length=50,max_length=100000)
    reason:str=Field(min_length=5,max_length=2000)
class Rejection(Input):
    reason:str=Field(min_length=5,max_length=2000)
class Filters(Input):
    completion:Literal['','filled','unfilled','manager_signed','manager_pending']=''
    period_id:int|None=Field(default=None,gt=0)
    gedung:str=Field(default='',max_length=80)
    blok:str=Field(default='',max_length=50)
    prodi:str=Field(default='',max_length=150)
    angkatan:str=Field(default='',max_length=20)
    status:str=Field(default='',max_length=80)
    search:str=Field(default='',max_length=200)
    @model_validator(mode='after')
    def status_valid(self):
        if self.status and self.status not in STATUSES:raise ValueError('Status tidak valid')
        return self
class CollectiveSignature(Input):
    stage:Literal['manager','operator','senior']
    filters:Filters
    signature:Signature
    acknowledged:Literal[True]
class Export(Input):
    format:Literal['xlsx','zip']
    filters:Filters=Field(default_factory=Filters)


class ActivationLogRedaction(logging.Filter):
    def filter(self,record):
        if isinstance(record.args,tuple) and len(record.args)>=3 and isinstance(record.args[2],str) and re.search(r'/asrama/(?:staff/)?activate/',record.args[2]):
            args=list(record.args);args[2]=re.sub(r'(/asrama/(?:staff/)?activate/)[^?\s]+', r'\1[REDACTED]', args[2]);record.args=tuple(args)
        return True

def register(app,connect,auth,hash_password,check_password):
    initialize(connect);queue=Queue(connect);queue.hash_password=hash_password
    logging.getLogger('uvicorn.access').addFilter(ActivationLogRedaction())
    app.state.agreement_queue=queue
    from contextlib import asynccontextmanager
    original_lifespan=app.router.lifespan_context
    @asynccontextmanager
    async def lifespan(application):
        async with original_lifespan(application) as state:
            queue.start()
            try:yield state
            finally:queue.stop()
    app.router.lifespan_context=lifespan
    from agreements_recovery import register as register_recovery
    register_recovery(app,connect,auth,hash_password)
    prefix='/api/asrama-agreements'
    def meta(request):return {'ip':request.client.host if request.client else '', 'ua':request.headers.get('user-agent','')}
    def access(user):
        if user['role'] not in ('admin','asrama','mahasiswa') and not read_only_monitor(user):raise HTTPException(403,'Modul hanya untuk admin, pengelola Asrama, dan mahasiswa penghuni')
    def staff(user):
        if user['role'] not in ('admin','asrama'):raise HTTPException(403,'Akses pengelola diperlukan')
    def admin(user):
        if user['role']!='admin':raise HTTPException(403,'Hanya Super Admin')
    def student(user):
        if user['role']!='mahasiswa':raise HTTPException(403,'Persetujuan harus dilakukan mahasiswa yang bersangkutan')
    def letter(c,ident,user,monitoring=False):
        if user['role']=='asrama':sync_central_dorm_manager(c,user['id'])
        access(user);where,args=scope_sql(user,monitoring=monitoring)
        row=c.execute(f'SELECT l.*,p.name AS period_name FROM aa_letters l JOIN aa_periods p ON p.id=l.period_id WHERE l.id=? AND {where}',[ident,*args]).fetchone()
        if not row or (user['role']=='mahasiswa' and row['status']=='Draft'):raise HTTPException(404,'Surat tidak ditemukan')
        return row
    def integrity(row):
        if not valid_content(row):raise HTTPException(409,'Integritas isi surat tidak sesuai. Hubungi administrator; persetujuan diblokir.')
    def password(user,value,request,letter_id=None):
        # Persistent per-account and high per-IP limits avoid locking out a whole residence hall behind NAT.
        limited=False;stamp=time.time();window=int(stamp//900)*900;info=meta(request)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            for key,limit in [('confirm:user:'+str(user['id']),5),('confirm:ip:'+digest(info['ip']),300)]:
                c.execute('INSERT INTO aa_limits VALUES(?,?,1) ON CONFLICT(key,window) DO UPDATE SET count=count+1',(key,window))
                if c.execute('SELECT count FROM aa_limits WHERE key=? AND window=?',(key,window)).fetchone()['count']>limit:limited=True
            c.execute('DELETE FROM aa_limits WHERE window<?',(stamp-86400,))
            stored=c.execute('SELECT password_hash FROM users WHERE id=? AND active=1',(user['id'],)).fetchone()
            if limited:audit(c,user,'confirmation_rate_limited',letter_id,meta=info)
        if limited:raise HTTPException(429,'Terlalu banyak konfirmasi. Coba kembali setelah 15 menit.',headers={'Retry-After':'900'})
        if not stored or not check_password(value,stored['password_hash']):
            with connect() as c:
                c.execute('BEGIN IMMEDIATE');audit(c,user,'confirmation_failed',letter_id,meta=info)
            raise HTTPException(400,'Password tidak sesuai')
        with connect() as c:
            for key in ('confirm:user:'+str(user['id']),'confirm:ip:'+digest(info['ip'])):
                c.execute('UPDATE aa_limits SET count=MAX(0,count-1) WHERE key=? AND window=?',(key,window))
    def filter_values(period_id,gedung,blok,prodi,angkatan,status,search):
        try:return Filters(period_id=period_id,gedung=gedung,blok=blok,prodi=prodi,angkatan=angkatan,status=status,search=search).model_dump()
        except ValueError:raise HTTPException(422,'Filter tidak valid')
    def packed(row,full=False):
        keys=('id','number','period_id','resident_id','period_name','revision','nim','nama','prodi','gedung','blok','kamar','angkatan','status','reason','created_at','read_at','accepted_at','senior_at','manager_at','operator_at','completed_at','content_hash')
        result={k:row[k] for k in keys if k in row.keys()}
        result['pdf_ready']=row['status']=='Selesai' and bool(row['pdf_path'])
        if full:result.update(title=row['title'],body=row['body'],accepted_name=row['accepted_name'],manager_name=row['manager_name'],replaces_id=row['replaces_id'],is_current=bool(row['is_current']))
        return result
    def job_scope(c,user,payload):
        if user['role']=='admin':return
        assigned={r['gedung'] for r in c.execute('SELECT gedung FROM aa_manager_buildings WHERE user_id=?',(user['id'],))}
        if not set(payload.get('scope_buildings',[])).issubset(assigned):raise HTTPException(403,'Penugasan gedung berubah; buat ekspor baru sesuai akses saat ini')
    def file_ok(relative,checksum):
        path=(queue.storage()/relative).resolve()
        if not path.is_relative_to(queue.storage().resolve()) or not path.is_file():raise HTTPException(404,'Berkas belum tersedia')
        with path.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual!=checksum:raise HTTPException(409,'Integritas berkas tidak sesuai')
        return path

    @app.get(prefix+'/config')
    def config(user=Depends(auth)):
        access(user)
        if user['role']=='asrama':
            with connect() as c:sync_central_dorm_manager(c,user['id'])
        with connect() as c:
            if user['role']=='mahasiswa':
                periods=[dict(r) for r in c.execute('SELECT DISTINCT p.id,p.name,p.state,p.active FROM aa_periods p JOIN aa_letters l ON l.period_id=p.id JOIN aa_residents r ON r.id=l.resident_id WHERE r.user_id=? AND p.state!="Archived" ORDER BY p.id DESC',(user['id'],))]
            elif user['role']=='asrama':
                periods=[dict(r) for r in c.execute('SELECT id,name,state,active,template_id FROM aa_periods WHERE state!="Archived" ORDER BY id DESC LIMIT 100')]
            else:periods=[dict(r) for r in c.execute('SELECT id,name,state,active,template_id FROM aa_periods WHERE state!="Archived" ORDER BY id DESC LIMIT 100')]
            buildings=[] if user['role']=='mahasiswa' else [r['gedung'] for r in c.execute('SELECT gedung FROM aa_manager_buildings WHERE user_id=? ORDER BY gedung',(user['id'],))] if user['role']=='asrama' else [r['gedung'] for r in c.execute('SELECT gedung FROM aa_residents UNION SELECT gedung FROM aa_letters ORDER BY gedung')]
        if can_filter_letters(user):
            with connect() as c:
                buildings=[r['gedung'] for r in c.execute('SELECT gedung FROM aa_residents UNION SELECT gedung FROM aa_letters ORDER BY gedung')]
        with connect() as c:
            operator=bool(c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND signer=0',(user['id'],)).fetchone())
            senior=bool(c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND signer=2',(user['id'],)).fetchone())
            signer=bool(c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND signer=1',(user['id'],)).fetchone())
            for p in periods:
                p['building_activity']=[dict(r) for r in c.execute('SELECT gedung,active FROM aa_period_buildings WHERE period_id=?',(p['id'],)) if user['role']=='admin' or r['gedung'] in buildings]
        if read_only_monitor(user):senior=operator=signer=False
        return {'assignment_username':user['username'],'can_manage_resident_accounts':can_manage_resident_accounts(user),'can_filter_letters':can_filter_letters(user),'read_only':read_only_monitor(user),'can_sign_senior':senior or user['role']=='admin','can_operate':operator or user['role']=='admin','can_sign_manager':signer or user['role']=='admin','role':user['role'],'periods':periods,'buildings':buildings,'statuses':STATUSES,'placeholders':PLACEHOLDERS,'notificationChannel':'dashboard'}

    @app.get(prefix+'/templates')
    def templates(user=Depends(auth)):
        admin(user)
        with connect() as c:return {'items':[dict(r) for r in c.execute('SELECT * FROM aa_templates ORDER BY id DESC LIMIT 100')]}
    @app.post(prefix+'/templates',status_code=201)
    def create_template(data:Template,request:Request,user=Depends(auth)):
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');ident=c.execute('INSERT INTO aa_templates(title,body,created_by,updated_at) VALUES(?,?,?,?)',(data.title,data.body,user['id'],now())).lastrowid
            audit(c,user,'template_created',details={'template':ident},meta=meta(request))
        return {'id':ident}
    @app.put(prefix+'/templates/{ident}')
    def update_template(ident:int,data:Template,request:Request,user=Depends(auth)):
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('UPDATE aa_templates SET title=?,body=?,version=version+1,updated_at=? WHERE id=?',(data.title,data.body,now(),ident)).rowcount:raise HTTPException(404,'Template tidak ditemukan')
            audit(c,user,'template_updated',details={'template':ident,'bodyHash':digest(data.body)},meta=meta(request))
        return {'ok':True}
    @app.post(prefix+'/periods',status_code=201)
    def create_period(data:Period,request:Request,user=Depends(auth)):
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM aa_templates WHERE id=?',(data.template_id,)).fetchone():raise HTTPException(404,'Template tidak ditemukan')
            if c.execute('SELECT 1 FROM aa_periods WHERE name=?',(data.name,)).fetchone():raise HTTPException(409,'Nama periode sudah ada')
            ident=c.execute('INSERT INTO aa_periods(name,template_id,created_by,created_at) VALUES(?,?,?,?)',(data.name,data.template_id,user['id'],now())).lastrowid
            audit(c,user,'period_created',details={'period':ident},meta=meta(request))
        return {'id':ident}
    @app.put(prefix+'/periods/{ident}')
    def update_period(ident:int,data:Period,request:Request,user=Depends(auth)):
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM aa_templates WHERE id=?',(data.template_id,)).fetchone():raise HTTPException(404,'Template tidak ditemukan')
            if c.execute('SELECT 1 FROM aa_periods WHERE name=? AND id!=?',(data.name,ident)).fetchone():raise HTTPException(409,'Nama periode sudah ada')
            if not c.execute("UPDATE aa_periods SET name=?,template_id=? WHERE id=? AND state='Draft'",(data.name,data.template_id,ident)).rowcount:raise HTTPException(409,'Hanya periode Draft yang dapat diubah')
            audit(c,user,'period_updated',details={'period':ident},meta=meta(request))
        return {'ok':True}
    @app.put(prefix+'/periods/{ident}/activity')
    def period_activity(ident:int,data:PeriodActivity,request:Request,user=Depends(auth)):
        staff(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            period=c.execute('SELECT active FROM aa_periods WHERE id=?',(ident,)).fetchone()
            if not period or c.execute("SELECT 1 FROM aa_periods WHERE id=? AND state='Archived'",(ident,)).fetchone():raise HTTPException(404,'Periode tidak ditemukan atau telah diarsipkan')
            if user['role']!='admin' and data.active and not period['active']:raise HTTPException(409,'Periode dinonaktifkan secara global oleh admin. Hubungi admin untuk mengaktifkannya.')
            if user['role']=='admin':c.execute('UPDATE aa_periods SET active=? WHERE id=?',(int(data.active),ident))
            else:
                buildings=[r['gedung'] for r in c.execute('SELECT gedung FROM aa_manager_buildings WHERE user_id=? AND signer=0',(user['id'],))]
                if not buildings:raise HTTPException(403,'Penugasan operator gedung diperlukan')
                c.executemany('INSERT INTO aa_period_buildings VALUES(?,?,?) ON CONFLICT(period_id,gedung) DO UPDATE SET active=excluded.active',[(ident,b,int(data.active)) for b in buildings])
            audit(c,user,'period_activity_changed',details={'period':ident,'active':data.active,'scope':'all' if user['role']=='admin' else buildings},meta=meta(request))
        return {'ok':True}
    @app.post(prefix+'/residents/import',status_code=202)
    def import_roster(data:Import,request:Request,user=Depends(auth)):
        staff(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            p=c.execute('SELECT * FROM aa_periods WHERE id=?',(data.period_id,)).fetchone()
            if not p or p['state'] not in ('Draft','Published') or not p['active']:raise HTTPException(409,'Pilih periode aktif Draft atau Published')
            rows=[];skipped=0
            for index,r in enumerate(data.rows,2):
                if not period_active(c,{'period_id':data.period_id,'gedung':r.gedung}):raise HTTPException(409,f'Baris {index}: periode gedung {r.gedung} dinonaktifkan')
                if user['role']!='admin' and not c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND gedung=? AND signer=0',(user['id'],r.gedung)).fetchone():raise HTTPException(403,f'Baris {index}: gedung {r.gedung} belum ditugaskan ke akun operator Anda. Admin perlu mengatur Penugasan Gedung dengan nama gedung yang sama persis dengan file.')
                existing=c.execute('SELECT gedung FROM aa_residents WHERE nim=?',(r.nim,)).fetchone()
                if user['role']!='admin' and existing and not c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND gedung=? AND signer=0',(user['id'],existing['gedung'])).fetchone():raise HTTPException(403,f'Baris {index}: NIM {r.nim} dikelola gedung lain; hubungi admin untuk penempatan')
                old=enrolled_resident(c,data.period_id,r.nim)
                if old and same_resident(old,r.model_dump(),data.from_master) and not (p['state']=='Draft' and data.from_master):skipped+=1;continue
                if old and p['state']!='Draft':raise HTTPException(409,f'Baris {index}: NIM {r.nim} sudah terdaftar dengan data berbeda. Surat terbit tidak ditimpa; periksa data atau hubungi admin untuk revisi.')
                if c.execute("SELECT 1 FROM aa_letters WHERE period_id=? AND gedung=? AND blok=? AND kamar=? AND operator_at IS NOT NULL AND status!='Selesai'",(data.period_id,r.gedung,r.blok,r.kamar)).fetchone():raise HTTPException(409,'Tunggu PDF kamar selesai sebelum menambahkan penghuni')
                rows.append(r.model_dump())
            if not rows:
                audit(c,user,'import_unchanged',details={'period':data.period_id,'skipped':skipped},meta=meta(request))
                return JSONResponse({'ok':True,'skipped':skipped,'queued':0})
            payload={**data.model_dump(),'rows':rows}
            ident=enqueue(c,'import',payload,user['id'],len(rows))
            audit(c,user,'import_queued',details={'job':ident,'rows':len(rows),'skipped':skipped,'period':data.period_id},meta=meta(request))
        return {'job_id':ident,'queued':len(rows),'skipped':skipped}
    @app.post(prefix+'/periods/{ident}/invitations',status_code=202)
    def invitations(ident:int,request:Request,user=Depends(auth)):
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute("SELECT 1 FROM aa_periods WHERE id=?",(ident,)).fetchone():raise HTTPException(404,'Periode tidak ditemukan')
            if c.execute("SELECT 1 FROM aa_jobs WHERE kind='import' AND state IN ('queued','running','failed') AND json_extract(payload,'$.period_id')=?",(ident,)).fetchone():raise HTTPException(409,'Selesaikan impor sebelum membuat undangan')
            count=c.execute('SELECT count(*) AS n FROM aa_enrollments WHERE period_id=?',(ident,)).fetchone()['n']
            if not count:raise HTTPException(422,'Belum ada penghuni')
            job=enqueue(c,'invite',{'period_id':ident},user['id'],count,dedupe='invitations:'+str(ident)+':'+str(int(time.time()//3600)))
            audit(c,user,'activation_links_queued',details={'job':job,'period':ident},meta=meta(request))
        return {'job_id':job}

    @app.post(prefix+'/activate')
    def activate(data:Activation,request:Request):
        key='activate:'+digest(meta(request)['ip']);window=int(time.time()//60)*60
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');c.execute('INSERT INTO aa_limits VALUES(?,?,1) ON CONFLICT(key,window) DO UPDATE SET count=count+1',(key,window))
            limited=c.execute('SELECT count FROM aa_limits WHERE key=? AND window=?',(key,window)).fetchone()['count']>120
        if limited:raise HTTPException(429,'Terlalu banyak percobaan aktivasi',headers={'Retry-After':'60'})
        with connect() as c:
            invitation=c.execute('SELECT * FROM aa_invitations WHERE token_hash=? AND used=0 AND expires_at>?',(digest(data.token),time.time())).fetchone()
        if not invitation:raise HTTPException(400,'Undangan tidak berlaku, sudah dipakai, atau kedaluwarsa')
        hashed=hash_password(data.password)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');invitation=c.execute('SELECT * FROM aa_invitations WHERE token_hash=? AND used=0 AND expires_at>?',(digest(data.token),time.time())).fetchone()
            if not invitation:raise HTTPException(400,'Undangan tidak berlaku')
            resident=c.execute('SELECT * FROM aa_residents WHERE id=? AND active=1',(invitation['resident_id'],)).fetchone()
            if not resident or (data.nim is not None and resident['nim']!=data.nim):raise HTTPException(400,'NIM atau kode aktivasi tidak sesuai')
            existing=c.execute('SELECT * FROM users WHERE username=?',(resident['nim'],)).fetchone()
            if existing and (effective(existing)!='mahasiswa' or existing['active']):raise HTTPException(409,'Akun sudah tersedia; gunakan login atau hubungi admin')
            if resident['user_id'] and (not existing or existing['id']!=resident['user_id']):raise HTTPException(409,'Akun sudah terhubung; hubungi admin')
            if existing:
                uid=existing['id'];c.execute('UPDATE users SET active=1,password_hash=? WHERE id=?',(hashed,uid));c.execute('DELETE FROM sessions WHERE user_id=?',(uid,))
            else:uid=c.execute("INSERT INTO users(username,password_hash,full_name,role,dashboard_role) VALUES(?,?,?,'viewer','mahasiswa')",(resident['nim'],hashed,resident['nama'])).lastrowid
            c.execute('UPDATE aa_residents SET user_id=?,updated_at=? WHERE id=?',(uid,now(),resident['id']))
            c.execute('UPDATE aa_invitations SET used=1 WHERE resident_id=?',(resident['id'],))
            audit(c,{'id':uid,'full_name':resident['nama']},'student_account_self_activated',details={'resident':resident['id']},meta=meta(request))
        return {'ok':True,'username':resident['nim']}

    @app.post(prefix+'/staff-activate')
    def activate_staff(data:StaffActivation,request:Request):
        key='staff-activate:'+digest(meta(request)['ip']);window=int(time.time()//60)*60
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');c.execute('INSERT INTO aa_limits VALUES(?,?,1) ON CONFLICT(key,window) DO UPDATE SET count=count+1',(key,window))
            limited=c.execute('SELECT count FROM aa_limits WHERE key=? AND window=?',(key,window)).fetchone()['count']>120
        if limited:raise HTTPException(429,'Terlalu banyak percobaan aktivasi',headers={'Retry-After':'60'})
        with connect() as c:
            if not c.execute('SELECT 1 FROM aa_staff_invitations WHERE token_hash=? AND used=0 AND expires_at>?',(digest(data.token),time.time())).fetchone():raise HTTPException(400,'Tautan aktivasi tidak berlaku, kedaluwarsa, atau sudah digunakan')
        hashed=hash_password(data.password)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');invitation=c.execute('SELECT * FROM aa_staff_invitations WHERE token_hash=? AND used=0 AND expires_at>?',(digest(data.token),time.time())).fetchone()
            if not invitation:raise HTTPException(400,'Tautan aktivasi tidak berlaku')
            target=c.execute('SELECT * FROM users WHERE id=?',(invitation['user_id'],)).fetchone()
            assignments=c.execute('SELECT signer FROM aa_manager_buildings WHERE user_id=?',(invitation['user_id'],)).fetchall()
            if target and data.username is not None and target['username'].lower()!=data.username.strip().lower():raise HTTPException(400,'Username atau kode aktivasi SR tidak sesuai. Gunakan username SR dari undangan, bukan NIM saja.')
            if not target or target['active'] or effective(target)!='asrama' or not assignments or any(a['signer']!=2 for a in assignments):raise HTTPException(409,'Akun sudah aktif atau penugasan berubah. Hubungi admin.')
            c.execute('UPDATE users SET password_hash=?,full_name=?,active=1 WHERE id=?',(hashed,data.full_name.strip(),target['id']))
            c.execute('DELETE FROM sessions WHERE user_id=?',(target['id'],));c.execute('UPDATE aa_staff_invitations SET used=1 WHERE user_id=?',(target['id'],))
            audit(c,{'id':target['id'],'full_name':data.full_name.strip()},'senior_account_self_activated',details={'user':target['id']},meta=meta(request))
        return {'ok':True,'username':target['username']}
    @app.get(prefix+'/sr-activation-monitoring')
    def sr_activation_monitoring(page:int=Query(1,ge=1),size:int=Query(20,ge=1,le=100),search:str=Query('',max_length=200),gedung:str=Query('',max_length=200),status:Literal['all','active','pending']='all',user=Depends(auth)):
        staff(user)
        with connect() as c:
            scope="b.signer=2 AND b.user_id=u.id"
            args=[]
            if user['role']!='admin':
                scope+=' AND b.gedung IN (SELECT gedung FROM aa_manager_buildings WHERE user_id=?)';args.append(user['id'])
            available=[r[0] for r in c.execute(f"SELECT DISTINCT b.gedung FROM aa_manager_buildings b JOIN users u ON u.id=b.user_id WHERE COALESCE(NULLIF(u.dashboard_role,''),u.role)='asrama' AND {scope} ORDER BY b.gedung",args)]
            if gedung:scope+=' AND b.gedung=?';args.append(gedung)
            where="COALESCE(NULLIF(u.dashboard_role,''),u.role)='asrama' AND EXISTS(SELECT 1 FROM aa_manager_buildings b WHERE "+scope+") AND (u.full_name LIKE ? OR u.username LIKE ? OR COALESCE(p.nim,'') LIKE ?)"
            args+=['%'+search+'%']*3
            source='FROM users u LEFT JOIN aa_sr_profiles p ON p.user_id=u.id'
            summary=dict(c.execute(f'SELECT count(*) AS total,COALESCE(sum(u.active),0) AS activated {source} WHERE {where}',args).fetchone())
            summary['pending']=summary['total']-summary['activated'];summary['percent']=round(summary['activated']/summary['total']*100,1) if summary['total'] else 0
            if status!='all':where+=' AND u.active='+('1' if status=='active' else '0')
            total=c.execute(f'SELECT count(*) {source} WHERE {where}',args).fetchone()[0]
            rows=c.execute(f"SELECT u.id,u.username,u.full_name AS nama,COALESCE(p.nim,'') AS nim,u.active AS activated {source} WHERE {where} ORDER BY u.full_name,u.id LIMIT ? OFFSET ?",args+[size,(page-1)*size]).fetchall()
            items=[]
            for row in rows:
                buildings=[r[0] for r in c.execute('SELECT gedung FROM aa_manager_buildings WHERE user_id=? AND signer=2 ORDER BY gedung',(row['id'],)) if r[0] in available]
                items.append({'username':row['username'],'nama':row['nama'],'nim':row['nim'],'gedung':', '.join(buildings),'activated':bool(row['activated'])})
        return {'summary':summary,'items':items,'total':total,'buildings':available}
    @app.get(prefix+'/activation-monitoring')
    def activation_monitoring(period_id:int,page:int=Query(1,ge=1),size:int=Query(20,ge=1,le=100),search:str=Query('',max_length=200),status:Literal['all','active','pending']='all',user=Depends(auth)):
        staff(user)
        with connect() as c:
            where="e.period_id=? AND r.active=1 AND (r.nim LIKE ? OR r.nama LIKE ?)"
            args=[period_id,'%'+search+'%','%'+search+'%']
            if user['role']!='admin':
                where+=" AND COALESCE(json_extract(e.snapshot,'$.gedung'),r.gedung) IN (SELECT gedung FROM aa_manager_buildings WHERE user_id=?)"
                args.append(user['id'])
            source='FROM aa_residents r JOIN aa_enrollments e ON e.resident_id=r.id LEFT JOIN users u ON u.id=r.user_id'
            active="(u.id IS NOT NULL AND u.active=1 AND COALESCE(NULLIF(u.dashboard_role,''),u.role)='mahasiswa')"
            summary=dict(c.execute(f'SELECT count(*) AS total,COALESCE(sum(CASE WHEN {active} THEN 1 ELSE 0 END),0) AS activated {source} WHERE {where}',args).fetchone())
            summary['pending']=summary['total']-summary['activated']
            summary['percent']=round(summary['activated']/summary['total']*100,1) if summary['total'] else 0
            if status!='all':where+=' AND '+(active if status=='active' else 'NOT '+active)
            total=c.execute(f'SELECT count(*) {source} WHERE {where}',args).fetchone()[0]
            rows=c.execute(f"SELECT r.nim,r.nama,e.snapshot,CASE WHEN {active} THEN 1 ELSE 0 END AS activated {source} WHERE {where} ORDER BY r.nama,r.id LIMIT ? OFFSET ?",args+[size,(page-1)*size]).fetchall()
            items=[]
            for row in rows:
                snapshot=json.loads(row['snapshot'])
                items.append({'nim':row['nim'],'nama':snapshot.get('nama',row['nama']),'gedung':snapshot.get('gedung',''),'blok':snapshot.get('blok',''),'kamar':snapshot.get('kamar',''),'activated':bool(row['activated'])})
        return {'summary':summary,'items':items,'total':total}
    @app.get(prefix+'/residents')
    def residents(period_id:int,page:int=Query(1,ge=1),size:int=Query(20,ge=1,le=100),search:str=Query('',max_length=200),user=Depends(auth)):
        staff(user);value='%'+search+'%'
        with connect() as c:
            args=[period_id,value,value];where='e.period_id=? AND (r.nim LIKE ? OR r.nama LIKE ?)'
            if not can_manage_resident_accounts(user):
                where+=" AND COALESCE(json_extract(e.snapshot,'$.gedung'),r.gedung) IN (SELECT gedung FROM aa_manager_buildings WHERE user_id=? AND signer=0)";args.append(user['id'])
            total=c.execute(f'SELECT count(*) AS n FROM aa_residents r JOIN aa_enrollments e ON e.resident_id=r.id WHERE {where}',args).fetchone()['n']
            rows=c.execute(f'''SELECT r.*,e.snapshot AS enrollment_snapshot,u.username,u.active AS account_active FROM aa_residents r JOIN aa_enrollments e ON e.resident_id=r.id LEFT JOIN users u ON u.id=r.user_id WHERE {where} ORDER BY r.id LIMIT ? OFFSET ?''',args+[size,(page-1)*size]).fetchall()
        return {'items':[{**dict(r),**json.loads(r['enrollment_snapshot'])} for r in rows],'total':total}
    @app.delete(prefix+'/periods/{period_id}/residents/{resident_id}')
    def remove_enrollment(period_id:int,resident_id:int,request:Request,user=Depends(auth)):
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute("SELECT 1 FROM aa_periods WHERE id=? AND state='Draft'",(period_id,)).fetchone():raise HTTPException(409,'Keanggotaan hanya dapat diubah saat periode Draft')
            if c.execute("SELECT 1 FROM aa_jobs WHERE kind='import' AND state IN ('queued','running') AND json_extract(payload,'$.period_id')=?",(period_id,)).fetchone():raise HTTPException(409,'Tunggu impor selesai atau batalkan pekerjaan yang masih antre')
            if not c.execute('DELETE FROM aa_enrollments WHERE period_id=? AND resident_id=?',(period_id,resident_id)).rowcount:raise HTTPException(404,'Penghuni tidak ada pada periode ini')
            audit(c,user,'period_resident_removed',details={'period':period_id,'resident':resident_id},meta=meta(request))
        return {'ok':True}

    @app.post(prefix+'/residents/reset-all')
    def reset_residents(data:ResetResidents,request:Request,user=Depends(auth)):
        admin(user);password(user,data.password,request)
        if data.confirmation!='RESET SEMUA DATA PENGHUNI':raise HTTPException(422,'Ketik RESET SEMUA DATA PENGHUNI untuk konfirmasi')
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT 1 FROM aa_jobs WHERE state IN ('queued','running')").fetchone():raise HTTPException(409,'Tunggu seluruh pekerjaan modul surat selesai atau batalkan sebelum reset')
            count=c.execute('SELECT count(DISTINCT resident_id) AS n FROM aa_enrollments').fetchone()['n']
            periods=c.execute("SELECT count(*) AS n FROM aa_periods WHERE state!='Archived'").fetchone()['n']
            c.execute("UPDATE aa_periods SET state='Archived',active=0 WHERE state!='Archived'")
            c.execute("UPDATE aa_jobs SET state='cancelled',error='Dibatalkan saat reset data penghuni',dedupe_key=NULL WHERE state='failed'")
            c.execute('DELETE FROM aa_enrollments')
            c.execute('DELETE FROM aa_receipts')
            c.execute('UPDATE aa_invitations SET used=1')
            c.execute('UPDATE aa_notifications SET seen_at=COALESCE(seen_at,?)',(now(),))
            audit(c,user,'all_residents_reset',details={'residents':count,'periods_archived':periods,'signed_evidence_preserved':True},meta=meta(request))
        return {'ok':True,'reset_count':count,'periods_archived':periods}
    @app.post(prefix+'/residents/{ident}/account')
    def resident_account(ident:int,data:ResidentAccountReset,request:Request,user=Depends(auth)):
        if not can_manage_resident_accounts(user):raise HTTPException(403,'Akses pemulihan akun penghuni tidak diberikan')
        hashed=hash_password(data.password)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM aa_residents WHERE id=?',(ident,)).fetchone()
            if not r or not r['active']:raise HTTPException(404,'Penghuni aktif tidak ditemukan')
            if data.expected_nim is not None and data.expected_nim!=r['nim']:raise HTTPException(409,'Data NIM berubah; muat ulang daftar penghuni dahulu')
            if user['role']!='admin' and not c.execute("SELECT 1 FROM aa_enrollments e JOIN aa_periods p ON p.id=e.period_id WHERE e.resident_id=? AND p.state!='Archived'",(ident,)).fetchone():raise HTTPException(403,'Penghuni tidak terdaftar pada periode yang tersedia')
            existing=c.execute('SELECT * FROM users WHERE username=?',(r['nim'],)).fetchone()
            if existing and effective(existing)!='mahasiswa':raise HTTPException(409,'NIM dipakai akun nonmahasiswa; jangan mengubah role petugas')
            if r['user_id'] and (not existing or r['user_id']!=existing['id']):raise HTTPException(409,'Hubungan akun tidak sesuai')
            if existing:
                uid=existing['id'];c.execute('UPDATE users SET password_hash=?,active=1 WHERE id=?',(hashed,uid));c.execute('DELETE FROM sessions WHERE user_id=?',(uid,))
            else:uid=c.execute("INSERT INTO users(username,password_hash,full_name,role,dashboard_role) VALUES(?,?,?,'viewer','mahasiswa')",(r['nim'],hashed,r['nama'])).lastrowid
            c.execute('UPDATE aa_residents SET user_id=?,updated_at=? WHERE id=?',(uid,now(),ident))
            c.execute('UPDATE aa_invitations SET used=1 WHERE resident_id=?',(ident,))
            audit(c,user,'student_account_activated',details={'resident':ident,'user':uid},meta=meta(request))
        return {'ok':True,'username':r['nim']}
    @app.post(prefix+'/periods/{period_id}/resident-accounts')
    def resident_accounts(period_id:int,request:Request,user=Depends(auth)):
        from resident_accounts import provision
        admin(user)
        return provision(connect,period_id,user,meta(request),hash_password)

    @app.post(prefix+'/staff-accounts/provision',status_code=202)
    def provision_staff(data:ProvisionStaff,request:Request,user=Depends(auth)):
        from agreements_provision import plan
        admin(user);payload={**data.model_dump(),'sr_activation':True};total=len(plan(data.buildings,data.per_building))
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            job=enqueue(c,'provision-staff',payload,user['id'],total,dedupe='staff-provision:'+digest(canonical(payload))+(':'+str(int(time.time()//3600)) if data.renew_sr_invitations else ''))
            audit(c,user,'staff_provision_queued',details={'job':job,'buildings':data.buildings,'total':total},meta=meta(request))
        return {'job_id':job,'total':total}
    def valid_sr_period(c,ident):
        if not c.execute("SELECT 1 FROM aa_periods WHERE id=? AND active=1 AND state IN ('Draft','Published')",(ident,)).fetchone():raise HTTPException(409,'Pilih periode penghuni yang aktif')
    @app.get(prefix+'/staff-accounts/sr-buildings')
    def sr_buildings(period_id:int,user=Depends(auth)):
        from agreements_sr_import import buildings,match_building
        admin(user)
        with connect() as c:
            valid_sr_period(c,period_id);items=buildings(c,period_id);accounts=[]
            existing=c.execute("SELECT u.username,u.full_name AS nama,COALESCE(p.nim,'') AS nim,b.gedung FROM users u JOIN aa_manager_buildings b ON b.user_id=u.id LEFT JOIN aa_sr_profiles p ON p.user_id=u.id WHERE b.signer=2 AND COALESCE(NULLIF(u.dashboard_role,''),u.role)='asrama' AND (SELECT count(*) FROM aa_manager_buildings a WHERE a.user_id=u.id)=1 ORDER BY u.username").fetchall()
            for row in existing:
                target,error=match_building(row['gedung'],items)
                if not error:accounts.append({**dict(row),'gedung':target})
        return {'items':items,'accounts':accounts}
    @app.post(prefix+'/staff-accounts/import-sr/preview')
    def preview_sr(data:SRImport,user=Depends(auth)):
        from agreements_sr_import import preview
        admin(user)
        with connect() as c:
            valid_sr_period(c,data.period_id);return preview(c,data.period_id,[r.model_dump() for r in data.rows])
    @app.post(prefix+'/staff-accounts/import-sr',status_code=202)
    def import_sr(data:SRImport,request:Request,user=Depends(auth)):
        from agreements_sr_import import preview
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');valid_sr_period(c,data.period_id);checked=preview(c,data.period_id,[r.model_dump() for r in data.rows])
            if not checked['ready']:
                first=next(row for row in checked['items'] if row['error']);raise HTTPException(422,f"Baris {first['row']}: {first['error']}")
            entries=[{'username':r['username'],'name':r['nama'],'nim':r['nim'],'buildings':[r['matched_building']],'signer':2} for r in checked['items']]
            payload={'entries':entries,'period_id':data.period_id,'sr_activation':True,'sr_import':True,'renew_sr_invitations':True}
            job=enqueue(c,'provision-staff',payload,user['id'],len(entries),dedupe='sr-import:'+digest(canonical(payload))+':'+str(int(time.time()//3600)))
            audit(c,user,'sr_import_queued',details={'job':job,'period':data.period_id,'count':len(entries)},meta=meta(request))
        return {'job_id':job,'total':len(entries)}
    @app.get(prefix+'/managers')
    def managers(user=Depends(auth)):
        admin(user)
        with connect() as c:
            users=[dict(r) for r in c.execute("SELECT id,username,full_name FROM users WHERE active=1 AND COALESCE(NULLIF(dashboard_role,''),role)='asrama' ORDER BY username")]
            for u in users:
                u['all_buildings']=bool(c.execute('SELECT 1 FROM aa_central_managers WHERE user_id=? AND enabled=1',(u['id'],)).fetchone())
                u['senior']=bool(c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND signer=2',(u['id'],)).fetchone())
                u['signer']=bool(c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND signer=1',(u['id'],)).fetchone())
                u['buildings']=[r['gedung'] for r in c.execute('SELECT gedung FROM aa_manager_buildings WHERE user_id=? ORDER BY gedung',(u['id'],))]
        return {'items':users}
    @app.put(prefix+'/managers')
    def assign(data:Assignment,request:Request,user=Depends(auth)):
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');target=c.execute('SELECT * FROM users WHERE id=? AND active=1',(data.user_id,)).fetchone()
            if not target or effective(target)!='asrama':raise HTTPException(422,'Pilih akun Operator Asrama aktif')
            if data.all_buildings and (data.signing_stage!='manager' or data.buildings):
                raise HTTPException(422,'Semua gedung hanya untuk penanda tangan Pengelola Asrama DIT ASUS')
            c.execute('INSERT OR REPLACE INTO aa_central_managers VALUES(?,?)',(data.user_id,int(data.all_buildings)))
            c.execute('DELETE FROM aa_manager_buildings WHERE user_id=?',(data.user_id,))
            if data.all_buildings:sync_central_dorm_manager(c,data.user_id)
            c.executemany('INSERT INTO aa_manager_buildings(user_id,gedung,signer) VALUES(?,?,?)',[(data.user_id,b,({'operator':0,'manager':1,'senior':2}[data.signing_stage] if data.signing_stage else int(data.signer))) for b in sorted({x.strip() for x in data.buildings})])
            audit(c,user,'manager_buildings_assigned',details=data.model_dump(),meta=meta(request))
        return {'ok':True}
    @app.post(prefix+'/periods/{ident}/publish',status_code=202)
    def publish(ident:int,request:Request,user=Depends(auth)):
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');period=c.execute('SELECT * FROM aa_periods WHERE id=?',(ident,)).fetchone()
            if not period or period['state']!='Draft':raise HTTPException(409,'Periode tidak dalam status Draft')
            if c.execute("SELECT 1 FROM aa_jobs WHERE kind='import' AND state IN ('queued','running','failed') AND json_extract(payload,'$.period_id')=?",(ident,)).fetchone():raise HTTPException(409,'Selesaikan pekerjaan impor periode ini dahulu')
            count=c.execute('SELECT count(*) AS n FROM aa_enrollments e JOIN aa_residents r ON r.id=e.resident_id WHERE e.period_id=? AND r.active=1',(ident,)).fetchone()['n']
            if not count:raise HTTPException(422,'Belum ada penghuni pada periode ini')
            missing=c.execute("SELECT count(*) AS n FROM aa_enrollments e JOIN aa_residents r ON r.id=e.resident_id LEFT JOIN users u ON u.id=r.user_id WHERE e.period_id=? AND r.active=1 AND (u.id IS NULL OR u.active!=1 OR COALESCE(NULLIF(u.dashboard_role,''),u.role)!='mahasiswa')",(ident,)).fetchone()['n']
            # Letters can be prepared before activation; notifications attach to the resident
            # and become visible when that resident activates the linked student account.
            template=c.execute('SELECT * FROM aa_templates WHERE id=?',(period['template_id'],)).fetchone()
            c.execute("UPDATE aa_periods SET state='Publishing',template_title=?,template_body=?,published_at=? WHERE id=?",(template['title'],template['body'],now(),ident))
            job=enqueue(c,'publish',{'period_id':ident},user['id'],count,dedupe='publish:'+str(ident))
            audit(c,user,'publish_queued',details={'period':ident,'job':job,'templateHash':digest(template['body'])},meta=meta(request))
        return {'job_id':job,'awaiting_activation':missing}

    @app.get(prefix+'/letters')
    def letters(completion:Literal['','filled','unfilled','manager_signed','manager_pending']='',stage:Literal['','drafting','manager','operator']='',period_id:int|None=None,gedung:str=Query('',max_length=80),blok:str=Query('',max_length=50),prodi:str=Query('',max_length=150),angkatan:str=Query('',max_length=20),status:str=Query('',max_length=80),search:str=Query('',max_length=200),page:int=Query(1,ge=1),size:int=Query(10,ge=1,le=100),user=Depends(auth)):
        if user['role']=='asrama':
            with connect() as c:sync_central_dorm_manager(c,user['id'])
        access(user);filters=filter_values(period_id,gedung,blok,prodi,angkatan,status,search);filters['completion']=completion;where,args=filtered(user,filters,monitoring=True)
        if user['role']=='mahasiswa':where+=" AND l.status!='Draft'"
        if stage=='drafting':where+=" AND l.status IN ('Draft','Terkirim','Dibaca')"
        from agreements_signing import candidates
        inbox_counts={}
        if stage in ('manager','operator'):
            staff(user)
            if read_only_monitor(user):raise HTTPException(403,'Akses pemantauan saja')
            where,args=candidates(user,stage,filters)
        analysis=None
        with connect() as c:
            if user['role'] in ('admin','asrama') and not read_only_monitor(user):
                for target in ('manager','operator'):
                    clause,values=candidates(user,target,{})
                    inbox_counts[target]=c.execute(f'SELECT count(*) FROM aa_letters l WHERE {clause}',values).fetchone()[0]
            if user['role']!='mahasiswa' and stage not in ('manager','operator'):
                analysis_where,analysis_args=filtered(user,{**filters,'completion':''},monitoring=True)
                buildings=[dict(r) for r in c.execute(f'''SELECT l.gedung,count(*) AS total,
                  SUM(CASE WHEN l.accepted_at IS NOT NULL THEN 1 ELSE 0 END) AS filled,
                  SUM(CASE WHEN l.accepted_at IS NULL THEN 1 ELSE 0 END) AS unfilled
                  FROM aa_letters l WHERE {analysis_where} GROUP BY l.gedung ORDER BY l.gedung''',analysis_args)]
                analysis={'total':sum(r['total'] for r in buildings),'filled':sum(r['filled'] for r in buildings),'unfilled':sum(r['unfilled'] for r in buildings),'buildings':buildings}
                analysis['percent']=round(analysis['filled']/analysis['total']*100,1) if analysis['total'] else 0
            total=c.execute(f'SELECT count(*) AS n FROM aa_letters l WHERE {where}',args).fetchone()['n']
            rows=c.execute(f'SELECT l.*,p.name AS period_name FROM aa_letters l JOIN aa_periods p ON p.id=l.period_id WHERE {where} ORDER BY l.id DESC LIMIT ? OFFSET ?',args+[size,(page-1)*size]).fetchall()
            summary=dict(c.execute(f'''SELECT count(*) AS total,
              COALESCE(SUM(CASE WHEN l.accepted_at IS NOT NULL THEN 1 ELSE 0 END),0) AS student_approved,
              COALESCE(SUM(CASE WHEN l.status='Selesai' THEN 1 ELSE 0 END),0) AS completed,
              COALESCE(SUM(CASE WHEN l.status IN ('Draft','Terkirim') THEN 1 ELSE 0 END),0) AS unread,
              COALESCE(SUM(CASE WHEN l.status IN ('Ditolak','Perlu Revisi') THEN 1 ELSE 0 END),0) AS rejected
              FROM aa_letters l WHERE {where}''',args).fetchone())
        summary['approved_percent']=round(summary['student_approved']/summary['total']*100,1) if summary['total'] else 0
        return {'items':[packed(r) for r in rows],'total':total,'summary':summary,'analysis':analysis,'inbox_counts':inbox_counts}
    @app.post(prefix+'/letters/{ident}/open')
    def open_letter(ident:int,request:Request,user=Depends(auth)):
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');row=letter(c,ident,user,monitoring=True);integrity(row)
            if user['role']=='mahasiswa' and row['status']=='Terkirim':
                c.execute("UPDATE aa_letters SET status='Dibaca',read_at=? WHERE id=?",(now(),ident))
            audit(c,user,'letter_opened',ident,meta=meta(request))
            c.execute('UPDATE aa_notifications SET seen_at=COALESCE(seen_at,?) WHERE letter_id=? AND resident_id IN (SELECT id FROM aa_residents WHERE user_id=?)',(now(),ident,user['id']))
            row=letter(c,ident,user,monitoring=True)
            result=packed(row,True);members=room_members(c,row)
            result.update(points=checklist(row['body']),roommates=[{'nama':r['nama'],'signed':r['signed'],'accepted_at':r['accepted_at']} for r in members],room_ready=bool(members) and all(r['signed'] for r in members),manager_valid=bool(row['manager_at']) and json.loads(row['room_approval'] or '{}').get('roster_hash')==room_hash(members),period_active=period_active(c,row),operator_at=row['operator_at'],operator_name=row['operator_name'])
            consent=c.execute("SELECT details FROM aa_audit WHERE letter_id=? AND action='student_accepted' ORDER BY id DESC LIMIT 1",(ident,)).fetchone()
            result['accepted_points']=json.loads(consent['details']).get('points',[]) if consent else []
            identity_members=json.loads(row['room_approval']).get('members',members) if row['status']=='Selesai' and row['room_approval'] else members
            identities=approved_identity(identity_members)
            for identity in identities:
                evidence=next(m for m in identity_members if m['nim']==identity['nim'])
                resident=c.execute('SELECT prodi FROM aa_letters WHERE id=?',(evidence['letter_id'],)).fetchone();identity['prodi']=resident['prodi'] if resident else ''
            result.update(sections=letter_sections(row['body']),approved_residents=identities)
            result.update(senior_name=row['senior_name'],senior_at=row['senior_at'])
            result['can_senior_sign']=user['role']=='admin' or bool(c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND gedung=? AND signer=2',(user['id'],row['gedung'])).fetchone())
            senior_evidence=c.execute('SELECT roster_hash FROM aa_staff_signatures WHERE id=?',(row['senior_signature_id'],)).fetchone()
            result['senior_required']=True
            result['manager_valid']=bool(result['manager_valid'] and row['manager_signature_id'] and row['senior_at'] and row['manager_at']>=row['senior_at'])
            result['senior_valid']=bool(senior_evidence and senior_evidence['roster_hash']==room_hash(members))
            result['can_manager_sign']=user['role']=='admin' or bool(c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND gedung=? AND signer=1',(user['id'],row['gedung'])).fetchone())
            result['can_operator_approve']=user['role']=='admin' or bool(c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND gedung=? AND signer=0',(user['id'],row['gedung'])).fetchone())
            if read_only_monitor(user):
                for capability in ('can_senior_sign','can_manager_sign','can_operator_approve'):result[capability]=False
        return result
    @app.post(prefix+'/letters/{ident}/reading-complete')
    def read_complete(ident:int,data:ReadComplete,request:Request,user=Depends(auth)):
        student(user);token=secrets.token_urlsafe(32)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');row=letter(c,ident,user);integrity(row)
            if not period_active(c,row):raise HTTPException(409,'Periode sedang nonaktif')
            if row['status']!='Dibaca' or row['content_hash']!=data.content_hash:raise HTTPException(409,'Buka dan baca versi surat yang berlaku dahulu')
            c.execute('DELETE FROM aa_receipts WHERE expires_at<? OR (user_id=? AND letter_id=?)',(time.time(),user['id'],ident))
            c.execute('INSERT INTO aa_receipts VALUES(?,?,?,?,?,0)',(digest(token),user['id'],ident,row['content_hash'],time.time()+1800))
            audit(c,user,'reading_completed',ident,{'contentHash':row['content_hash']},meta(request))
        return {'receipt':token}
    @app.post(prefix+'/letters/{ident}/accept')
    def accept(ident:int,data:Acceptance,request:Request,user=Depends(auth)):
        student(user)
        with connect() as c:
            row=letter(c,ident,user);integrity(row)
            receipt=c.execute('SELECT content_hash FROM aa_receipts WHERE token_hash=? AND user_id=? AND letter_id=? AND used=0 AND expires_at>?',(digest(data.receipt),user['id'],ident,time.time())).fetchone()
            if not row['is_current'] or row['status']!='Dibaca' or not receipt or receipt['content_hash']!=row['content_hash']:raise HTTPException(409,'Bukti baca tidak berlaku. Buka ulang surat dan baca sampai akhir.')
        from signature_images import normalize_signature
        try:image,signature_hash=normalize_signature(data.signature.image)
        except ValueError as error:raise HTTPException(422,str(error))
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');row=letter(c,ident,user);integrity(row)
            if not period_active(c,row):raise HTTPException(409,'Periode sedang nonaktif')
            required={p['id'] for p in checklist(row['body'])}
            if set(data.points)!=required or len(data.points)!=len(required):raise HTTPException(422,'Centang seluruh poin surat sebelum menyetujui')
            receipt=c.execute('SELECT * FROM aa_receipts WHERE token_hash=? AND user_id=? AND letter_id=? AND used=0 AND expires_at>?',(digest(data.receipt),user['id'],ident,time.time())).fetchone()
            if not receipt or receipt['content_hash']!=row['content_hash'] or row['status']!='Dibaca':raise HTTPException(409,'Bukti baca tidak berlaku. Buka ulang surat dan baca sampai akhir.')
            c.execute('INSERT INTO aa_signatures VALUES(?,?,?,?,?,?,?)',(ident,user['id'],data.signature.method,image,signature_hash,row['content_hash'],now()))
            c.execute('UPDATE aa_receipts SET used=1 WHERE token_hash=?',(digest(data.receipt),))
            c.execute("UPDATE aa_letters SET status='Disetujui Mahasiswa',accepted_at=?,accepted_by=?,accepted_name=?,accepted_hash=? WHERE id=?",(now(),user['id'],user['full_name'],row['content_hash'],ident))
            audit(c,user,'student_accepted',ident,{'contentHash':row['content_hash'],'acknowledged':True,'confirmation':'handwritten_signature','signatureMethod':data.signature.method,'signatureHash':signature_hash,'points':data.points},meta(request))
        return {'ok':True}
    @app.post(prefix+'/letters/{ident}/reject')
    def reject(ident:int,data:Rejection,request:Request,user=Depends(auth)):
        student(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');row=letter(c,ident,user);integrity(row)
            if row['status'] not in ('Terkirim','Dibaca'):raise HTTPException(409,'Surat ini tidak dapat ditolak pada tahap sekarang')
            c.execute("UPDATE aa_letters SET status='Ditolak',reason=? WHERE id=?",(data.reason,ident));audit(c,user,'student_rejected',ident,{'reason':data.reason},meta(request))
        return {'ok':True}
    def staff_evidence(data):
        from signature_images import normalize_signature
        try:image,checksum=normalize_signature(data.image)
        except ValueError as error:raise HTTPException(422,str(error))
        return image,checksum,data.method
    @app.post(prefix+'/letters/{ident}/senior-sign',status_code=202)
    def senior_sign(ident:int,data:Decision,request:Request,user=Depends(auth)):
        from agreements_signing import sign
        staff(user)
        if data.action!='approve':raise HTTPException(422,'Tahap Senior Resident hanya untuk tanda tangan mengetahui')
        evidence=staff_evidence(data.signature)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');row=letter(c,ident,user);sign(c,user,row,'senior',evidence,meta(request))
        return {'ok':True}
    @app.post(prefix+'/letters/{ident}/manager-sign',status_code=202)
    def manager_sign(ident:int,data:Decision,request:Request,user=Depends(auth)):
        from agreements_signing import sign
        staff(user)
        if data.action!='approve':raise HTTPException(422,'Gunakan tinjauan untuk revisi/penolakan')
        evidence=staff_evidence(data.signature)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');row=letter(c,ident,user);sign(c,user,row,'manager',evidence,meta(request))
        return {'ok':True}
    @app.post(prefix+'/letters/{ident}/review',status_code=202)
    def review(ident:int,data:Decision,request:Request,user=Depends(auth)):
        from agreements_signing import sign
        staff(user);evidence=staff_evidence(data.signature)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');row=letter(c,ident,user);job=sign(c,user,row,'operator',evidence,meta(request),data.action,data.reason)
        return {'ok':True,'job_id':job}
    @app.post(prefix+'/signing/collective',status_code=202)
    def collective_sign(data:CollectiveSignature,request:Request,user=Depends(auth)):
        from agreements_signing import candidates
        staff(user)
        if not data.filters.period_id:raise HTTPException(422,'Pilih periode untuk tanda tangan kolektif')
        image,checksum,method=staff_evidence(data.signature);where,args=candidates(user,data.stage,data.filters.model_dump())
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if user['role']=='asrama':sync_central_dorm_manager(c,user['id'])
            period=c.execute("SELECT 1 FROM aa_periods WHERE id=? AND active=1 AND state!='Archived'",(data.filters.period_id,)).fetchone()
            if not period:raise HTTPException(409,'Pilih periode aktif untuk tanda tangan kolektif')
            count=c.execute(f'SELECT count(*) AS n FROM aa_letters l WHERE {where}',args).fetchone()['n']
            if not count:raise HTTPException(409,'Belum ada kandidat surat sesuai tahap dan penugasan')
            batch=c.execute('INSERT INTO aa_signing_batches(actor_id,signer_name,stage,method,image,sha256,created_at) VALUES(?,?,?,?,?,?,?)',(user['id'],user['full_name'],data.stage,method,image,checksum,now())).lastrowid
            c.execute(f'INSERT INTO aa_signing_targets SELECT ?,l.id,l.content_hash FROM aa_letters l WHERE {where}',[batch,*args])
            job=enqueue(c,'staff-sign',{'batch_id':batch,'period_id':data.filters.period_id},user['id'],count)
            audit(c,user,'collective_signature_queued',details={'job':job,'batch':batch,'stage':data.stage,'targets':count,'signatureHash':checksum},meta=meta(request))
        return {'job_id':job,'candidates':count}
    @app.post(prefix+'/letters/{ident}/reissue',status_code=202)
    def reissue(ident:int,data:Reissue,request:Request,user=Depends(auth)):
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');old=letter(c,ident,user);integrity(old)
            if old['status'] not in ('Ditolak','Perlu Revisi') or not old['is_current']:raise HTTPException(409,'Hanya surat ditolak/perlu revisi terkini yang dapat diterbitkan ulang')
            period=c.execute('SELECT * FROM aa_periods WHERE id=?',(old['period_id'],)).fetchone()
            # Preserve the original identity snapshot when issuing a revision.
            resident={k:old[k] for k in ('nim','nama','prodi','gedung','blok','kamar','angkatan')};resident['id']=old['resident_id']
            c.execute('UPDATE aa_letters SET is_current=0 WHERE id=?',(ident,))
            new=render_letter(c,period,resident,data.body,old['revision']+1,ident)
            job=enqueue(c,'notify',{'filters':{'period_id':old['period_id']},'initial':True,'letter_id':new},user['id'],1,dedupe='reissue-notify:'+str(new))
            audit(c,user,'letter_reissued',new,{'replaces':ident,'reason':data.reason},meta(request))
        return {'id':new,'job_id':job}
    @app.post(prefix+'/letters/{ident}/preview',status_code=202)
    def preview_pdf(ident:int,request:Request,user=Depends(auth)):
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');row=letter(c,ident,user,monitoring=True);integrity(row)
            state=digest(canonical(['three-officials-v1',row['senior_at'],row['status'],row['manager_at'],row['operator_at'],room_members(c,row)]))
            job=enqueue(c,'preview',{'letter_id':ident},user['id'],1,dedupe=f"preview:{user['id']}:{ident}:{state}")
            audit(c,user,'pdf_preview_queued',ident,{'job':job},meta(request))
        return {'job_id':job}
    @app.get(prefix+'/letters/{ident}/preview/{job_id}')
    def preview_result(ident:int,job_id:int,user=Depends(auth)):
        with connect() as c:
            row=letter(c,ident,user,monitoring=True);integrity(row)
            job=c.execute("SELECT * FROM aa_jobs WHERE id=? AND actor_id=? AND kind='preview'",(job_id,user['id'])).fetchone()
            if not job or json.loads(job['payload']).get('letter_id')!=ident:raise HTTPException(404,'Pratinjau tidak ditemukan')
            if job['state']!='done':return JSONResponse({'state':job['state']},status_code=202)
            path=file_ok(job['result_path'],job['result_hash'])
        return FileResponse(path,media_type='application/pdf',headers={'Content-Disposition':'inline; filename="Pratinjau_Surat.pdf"','Cache-Control':'private, no-store'})
    @app.get(prefix+'/letters/{ident}/signature')
    def signature_image(ident:int,user=Depends(auth)):
        with connect() as c:
            row=letter(c,ident,user,monitoring=True);integrity(row)
            signature=c.execute('SELECT * FROM aa_signatures WHERE letter_id=?',(ident,)).fetchone()
            if not signature:raise HTTPException(404,'Surat ini belum memiliki gambar tanda tangan')
            if hashlib.sha256(signature['image']).hexdigest()!=signature['sha256'] or signature['content_hash']!=row['content_hash']:raise HTTPException(409,'Integritas tanda tangan tidak sesuai')
        return Response(signature['image'],media_type='image/png',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})
    @app.get(prefix+'/letters/{ident}/pdf')
    def pdf(ident:int,request:Request,user=Depends(auth)):
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');row=letter(c,ident,user,monitoring=True);integrity(row)
            if row['status']!='Selesai':raise HTTPException(409,'PDF tersedia setelah persetujuan akhir dan pekerjaan PDF selesai')
            path=file_ok(row['pdf_path'],row['pdf_hash']);audit(c,user,'pdf_downloaded',ident,{'pdfHash':row['pdf_hash']},meta(request))
        return FileResponse(path,media_type='application/pdf',filename=f'Surat_Asrama_{ident}_R{row["revision"]}.pdf',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})
    @app.get(prefix+'/letters/{ident}/audit')
    def audit_log(ident:int,page:int=Query(1,ge=1),user=Depends(auth)):
        staff(user)
        with connect() as c:
            letter(c,ident,user)
            rows=c.execute('SELECT * FROM aa_audit WHERE letter_id=? ORDER BY id DESC LIMIT 50 OFFSET ?',(ident,(page-1)*50)).fetchall()
        return {'items':[dict(r) for r in rows]}
    @app.get(prefix+'/notifications')
    def notifications(user=Depends(auth)):
        student(user)
        with connect() as c:
            total=c.execute('SELECT count(*) AS n FROM aa_notifications n JOIN aa_residents r ON r.id=n.resident_id WHERE r.user_id=? AND n.letter_id IN (SELECT l.id FROM aa_letters l JOIN aa_periods p ON p.id=l.period_id WHERE p.state!="Archived") AND n.seen_at IS NULL',(user['id'],)).fetchone()['n']
            rows=c.execute('SELECT n.id,n.letter_id,n.message,n.created_at,n.seen_at FROM aa_notifications n JOIN aa_residents r ON r.id=n.resident_id WHERE r.user_id=? AND n.letter_id IN (SELECT l.id FROM aa_letters l JOIN aa_periods p ON p.id=l.period_id WHERE p.state!="Archived") ORDER BY n.id DESC LIMIT 20',(user['id'],)).fetchall()
        return {'items':[dict(r) for r in rows],'unread':total}
    @app.post(prefix+'/reminders',status_code=202)
    def reminders(data:Filters,request:Request,user=Depends(auth)):
        staff(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');payload={'filters':data.model_dump(),'initial':False}
            if user['role']=='asrama':payload['scope_buildings']=[r['gedung'] for r in c.execute('SELECT gedung FROM aa_manager_buildings WHERE user_id=?',(user['id'],))]
            where,args=filtered(user,data.model_dump());count=c.execute(f"SELECT count(*) AS n FROM aa_letters l WHERE {where} AND l.status IN ('Terkirim','Dibaca')",args).fetchone()['n']
            if not count:raise HTTPException(422,'Tidak ada mahasiswa yang belum menyetujui pada filter ini')
            # One reminder request per filter/account/hour, with an idempotent key.
            key='reminder:'+str(user['id'])+':'+digest(canonical(payload))+':'+str(int(time.time()//3600))
            ident=enqueue(c,'notify',payload,user['id'],count,dedupe=key)
            audit(c,user,'reminders_queued',details={'job':ident,'count':count},meta=meta(request))
        return {'job_id':ident,'count':count}
    @app.post(prefix+'/exports',status_code=202)
    def export(data:Export,request:Request,user=Depends(auth)):
        staff(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');payload={'filters':data.filters.model_dump()}
            if user['role']=='asrama':payload['scope_buildings']=[r['gedung'] for r in c.execute('SELECT gedung FROM aa_manager_buildings WHERE user_id=?',(user['id'],))]
            where,args=filtered(user,payload['filters'])
            if data.format=='zip':where+=" AND l.status='Selesai'"
            count=c.execute(f'SELECT count(*) AS n FROM aa_letters l WHERE {where}',args).fetchone()['n']
            if not count:raise HTTPException(422,'Tidak ada surat sesuai filter; ZIP hanya memuat surat Selesai')
            ident=enqueue(c,data.format,payload,user['id'],count)
            audit(c,user,'export_queued',details={'job':ident,'format':data.format,'count':count},meta=meta(request))
        return {'job_id':ident}
    @app.get(prefix+'/jobs')
    def jobs(user=Depends(auth)):
        staff(user)
        with connect() as c:
            where,args=('1=1',[]) if user['role']=='admin' else ('actor_id=?',[user['id']])
            rows=c.execute(f'SELECT id,kind,state,processed,total,error,created_at,finished_at,result_name FROM aa_jobs WHERE {where} ORDER BY id DESC LIMIT 30',args).fetchall()
            items=[dict(r) for r in rows]
            for item in items:
                if item['kind']=='staff-sign':
                    item['signing_results']={r['outcome']:r['n'] for r in c.execute('SELECT outcome,count(*) AS n FROM aa_signing_results WHERE job_id=? GROUP BY outcome',(item['id'],))}
                    item['skipped_details']=[dict(r) for r in c.execute("SELECT letter_id,reason FROM aa_signing_results WHERE job_id=? AND outcome='skipped' LIMIT 20",(item['id'],))]
        return {'items':items}
    @app.post(prefix+'/jobs/{ident}/cancel')
    def cancel(ident:int,request:Request,user=Depends(auth)):
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');job=c.execute('SELECT * FROM aa_jobs WHERE id=?',(ident,)).fetchone()
            if not job or job['state'] not in ('queued','failed') or job['kind'] not in ('import','invite','notify','xlsx','zip','staff-sign','account-recovery'):raise HTTPException(409,'Pekerjaan ini tidak dapat dibatalkan; tunggu batch berjalan atau gunakan Coba Ulang untuk PDF/penerbitan')
            c.execute("UPDATE aa_jobs SET state='cancelled',finished_at=?,error='' WHERE id=?",(now(),ident))
            if job['kind']=='import':
                payload=json.loads(job['payload']);c.execute('UPDATE aa_jobs SET payload=? WHERE id=?',(canonical({'period_id':payload['period_id'],'rows':[]}),ident))
            if job['kind']=='account-recovery':
                c.execute('UPDATE aa_jobs SET payload=? WHERE id=?',(canonical({'targets':[],'results':[]}),ident))
            audit(c,user,'job_cancelled',details={'job':ident,'processed':job['processed']},meta=meta(request))
        return {'ok':True}

    @app.post(prefix+'/jobs/{ident}/retry',status_code=202)
    def retry(ident:int,request:Request,user=Depends(auth)):
        admin(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute("UPDATE aa_jobs SET state='queued',attempts=0,available_at=0,error='',lease_until=0 WHERE id=? AND state='failed'",(ident,)).rowcount:raise HTTPException(409,'Pekerjaan tidak dalam status gagal')
            audit(c,user,'job_retried',details={'job':ident},meta=meta(request))
        return {'ok':True}
    @app.get(prefix+'/jobs/{ident}/download')
    def export_download(ident:int,request:Request,user=Depends(auth)):
        staff(user)
        with connect() as c:
            c.execute('BEGIN IMMEDIATE');job=c.execute('SELECT * FROM aa_jobs WHERE id=?',(ident,)).fetchone()
            if not job or (user['role']!='admin' and job['actor_id']!=user['id']):raise HTTPException(404,'Pekerjaan tidak ditemukan')
            if job['state']!='done' or not job['result_path']:raise HTTPException(409,'Berkas ekspor belum siap')
            if job['kind'] in ('invite','provision-staff') and user['role']!='admin':raise HTTPException(403,'Undangan hanya untuk Super Admin')
            job_scope(c,user,json.loads(job['payload']));path=file_ok(job['result_path'],job['result_hash'])
            audit(c,user,'export_downloaded',details={'job':ident},meta=meta(request))
        return FileResponse(path,filename=job['result_name'],media_type={'zip':'application/zip','invite':'text/csv; charset=utf-8','provision-staff':'text/csv; charset=utf-8'}.get(job['kind'],'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})

    def verification(token,request):
        if not re.fullmatch(r'[A-Za-z0-9_-]{32}',token):raise HTTPException(404,'Dokumen tidak ditemukan')
        key='verify:'+digest(meta(request)['ip']);window=int(time.time()//60)*60
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('INSERT INTO aa_limits VALUES(?,?,1) ON CONFLICT(key,window) DO UPDATE SET count=count+1',(key,window))
            limited=c.execute('SELECT count FROM aa_limits WHERE key=? AND window=?',(key,window)).fetchone()['count']>60
            c.execute('DELETE FROM aa_limits WHERE window<?',(time.time()-86400,))
            row=c.execute("SELECT l.*,p.name AS period_name FROM aa_letters l JOIN aa_periods p ON p.id=l.period_id WHERE verification_token=? AND l.status='Selesai'",(token,)).fetchone()
        if limited:raise HTTPException(429,'Terlalu banyak permintaan verifikasi',headers={'Retry-After':'60'})
        if not row:raise HTTPException(404,'Dokumen tidak ditemukan')
        valid=valid_content(row)
        try:file_ok(row['pdf_path'],row['pdf_hash'])
        except HTTPException:valid=False
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            audit(c,{'full_name':'Publik'},'public_verification',row['id'],{'valid':valid},meta(request))
        return {'valid':valid,'number':row['number'],'period':row['period_name'],'completed_at':row['completed_at'],'content_sha256':row['content_hash'],'pdf_sha256':row['pdf_hash']}
    @app.get(prefix+'/verify/{token}')
    def verify(token:str,request:Request):return JSONResponse(verification(token,request),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
    @app.get('/asrama/verify/{token}',response_class=HTMLResponse)
    def verify_page(token:str,request:Request):
        data=verification(token,request)
        values=''.join('<dt>'+html.escape(k)+'</dt><dd>'+html.escape(str(data[v]))+'</dd>' for k,v in [('Nomor surat','number'),('Periode','period'),('Selesai (UTC)','completed_at'),('SHA-256 isi','content_sha256'),('SHA-256 PDF','pdf_sha256')])
        body='''<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Verifikasi Surat Asrama</title><style>body{font:16px system-ui;background:#f8f9fa;color:#17233a;margin:0;padding:24px}main{max-width:700px;margin:auto;background:white;border:1px solid #e2e8f0;border-radius:16px;padding:24px}img{max-width:250px}h1{color:#b21835}dd{margin:6px 0 20px;overflow-wrap:anywhere}dt{font-weight:700}</style><main><img src="/static/images/logo-kka.png" alt="Direktorat KKA"><h1>Verifikasi Surat Asrama</h1>'''
        body+='<p>'+('Dokumen terverifikasi.' if data['valid'] else 'Integritas dokumen tidak sesuai. Hubungi pengelola.')+'</p><dl>'+values+'</dl><p>Identitas pribadi penghuni tidak ditampilkan pada halaman publik ini.</p></main></html>'
        return HTMLResponse(body,headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'"})
