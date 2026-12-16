from agreement_permissions import read_only_monitor,can_filter_letters
"""Residence hall agreements: additive SQLite schema, scoped queries and durable queue."""
import datetime as dt
import hashlib
import json
import re
import os
import secrets
import sqlite3
import threading
import time
from pathlib import Path

STATUSES=('Draft','Terkirim','Dibaca','Disetujui Mahasiswa','Disetujui Pengelola','Selesai','Ditolak','Perlu Revisi')
PLACEHOLDERS=('nama','NIM','prodi','gedung','kamar','periode','tanggal')
BASE=Path(__file__).resolve().parent

def now():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='microseconds')
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def digest(value):return hashlib.sha256(value.encode('utf-8')).hexdigest()
def effective(row):return row['dashboard_role'] or row['role']

def initialize(connect):
    with connect() as c:
        c.executescript('''
        CREATE INDEX IF NOT EXISTS aa_users_effective_role ON users(COALESCE(NULLIF(dashboard_role,''),role),active);
        CREATE TABLE IF NOT EXISTS aa_templates(
          id INTEGER PRIMARY KEY,title TEXT NOT NULL,body TEXT NOT NULL,version INTEGER NOT NULL DEFAULT 1,
          created_by INTEGER REFERENCES users(id),updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS aa_periods(
          id INTEGER PRIMARY KEY,name TEXT NOT NULL UNIQUE,template_id INTEGER NOT NULL REFERENCES aa_templates(id),
          state TEXT NOT NULL DEFAULT 'Draft',template_title TEXT NOT NULL DEFAULT '',template_body TEXT NOT NULL DEFAULT '',
          created_by INTEGER NOT NULL REFERENCES users(id),published_at TEXT,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS aa_residents(
          id INTEGER PRIMARY KEY,nim TEXT NOT NULL UNIQUE,nama TEXT NOT NULL,prodi TEXT NOT NULL,
          gedung TEXT NOT NULL,blok TEXT NOT NULL DEFAULT '',kamar TEXT NOT NULL,angkatan TEXT NOT NULL DEFAULT '',
          user_id INTEGER UNIQUE REFERENCES users(id),active INTEGER NOT NULL DEFAULT 1,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS aa_enrollments(
          period_id INTEGER NOT NULL REFERENCES aa_periods(id),resident_id INTEGER NOT NULL REFERENCES aa_residents(id),
          snapshot TEXT NOT NULL DEFAULT '{}',PRIMARY KEY(period_id,resident_id));
        CREATE TABLE IF NOT EXISTS aa_central_managers(
          user_id INTEGER PRIMARY KEY REFERENCES users(id),enabled INTEGER NOT NULL CHECK(enabled IN (0,1)));
        CREATE TABLE IF NOT EXISTS aa_manager_buildings(
          user_id INTEGER NOT NULL REFERENCES users(id),gedung TEXT NOT NULL,PRIMARY KEY(user_id,gedung));
        CREATE TABLE IF NOT EXISTS aa_letters(
          id INTEGER PRIMARY KEY,period_id INTEGER NOT NULL REFERENCES aa_periods(id),resident_id INTEGER NOT NULL REFERENCES aa_residents(id),
          revision INTEGER NOT NULL DEFAULT 1,replaces_id INTEGER REFERENCES aa_letters(id),is_current INTEGER NOT NULL DEFAULT 1,
          number TEXT UNIQUE,nim TEXT NOT NULL,nama TEXT NOT NULL,prodi TEXT NOT NULL,gedung TEXT NOT NULL,blok TEXT NOT NULL,kamar TEXT NOT NULL,angkatan TEXT NOT NULL,
          title TEXT NOT NULL,body TEXT NOT NULL,snapshot TEXT NOT NULL,content_hash TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'Draft',reason TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL,read_at TEXT,
          accepted_at TEXT,accepted_by INTEGER REFERENCES users(id),accepted_name TEXT,accepted_hash TEXT,
          manager_at TEXT,manager_by INTEGER REFERENCES users(id),manager_name TEXT,completed_at TEXT,
          verification_token TEXT UNIQUE,pdf_path TEXT,pdf_hash TEXT,
          UNIQUE(period_id,resident_id,revision));
        CREATE UNIQUE INDEX IF NOT EXISTS aa_one_current ON aa_letters(period_id,resident_id) WHERE is_current=1;
        CREATE INDEX IF NOT EXISTS aa_letters_nim ON aa_letters(nim);
        CREATE INDEX IF NOT EXISTS aa_letters_status_period ON aa_letters(period_id,status,is_current);
        CREATE INDEX IF NOT EXISTS aa_letters_building ON aa_letters(gedung,period_id,is_current,status);
        CREATE INDEX IF NOT EXISTS aa_letters_resident ON aa_letters(resident_id,is_current);
        CREATE INDEX IF NOT EXISTS aa_residents_building ON aa_residents(gedung,active);
        CREATE INDEX IF NOT EXISTS aa_letters_filter ON aa_letters(period_id,gedung,blok,prodi,angkatan);
        CREATE TABLE IF NOT EXISTS aa_jobs(
          id INTEGER PRIMARY KEY,kind TEXT NOT NULL,payload TEXT NOT NULL,actor_id INTEGER NOT NULL REFERENCES users(id),
          state TEXT NOT NULL DEFAULT 'queued',cursor INTEGER NOT NULL DEFAULT 0,processed INTEGER NOT NULL DEFAULT 0,
          total INTEGER NOT NULL DEFAULT 0,attempts INTEGER NOT NULL DEFAULT 0,available_at REAL NOT NULL DEFAULT 0,
          lease_until REAL NOT NULL DEFAULT 0,dedupe_key TEXT UNIQUE,error TEXT NOT NULL DEFAULT '',
          result_path TEXT,result_name TEXT,result_hash TEXT,created_at TEXT NOT NULL,finished_at TEXT);
        CREATE INDEX IF NOT EXISTS aa_jobs_poll ON aa_jobs(state,available_at,lease_until);
        CREATE TABLE IF NOT EXISTS aa_signatures(
          letter_id INTEGER PRIMARY KEY REFERENCES aa_letters(id),user_id INTEGER NOT NULL REFERENCES users(id),
          method TEXT NOT NULL,image BLOB NOT NULL,sha256 TEXT NOT NULL,content_hash TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS aa_signature_no_update BEFORE UPDATE ON aa_signatures BEGIN SELECT RAISE(ABORT,'Signature immutable'); END;
        CREATE TRIGGER IF NOT EXISTS aa_signature_no_delete BEFORE DELETE ON aa_signatures BEGIN SELECT RAISE(ABORT,'Signature immutable'); END;
        CREATE TABLE IF NOT EXISTS aa_staff_signatures(id INTEGER PRIMARY KEY,letter_id INTEGER NOT NULL REFERENCES aa_letters(id),stage TEXT NOT NULL,user_id INTEGER NOT NULL REFERENCES users(id),signer_name TEXT NOT NULL,method TEXT NOT NULL,image BLOB NOT NULL,sha256 TEXT NOT NULL,content_hash TEXT NOT NULL,roster_hash TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS aa_staff_no_update BEFORE UPDATE ON aa_staff_signatures BEGIN SELECT RAISE(ABORT,'Staff signature immutable'); END;
        CREATE TRIGGER IF NOT EXISTS aa_staff_no_delete BEFORE DELETE ON aa_staff_signatures BEGIN SELECT RAISE(ABORT,'Staff signature immutable'); END;
        CREATE TABLE IF NOT EXISTS aa_signing_batches(id INTEGER PRIMARY KEY,actor_id INTEGER NOT NULL REFERENCES users(id),signer_name TEXT NOT NULL,stage TEXT NOT NULL,method TEXT NOT NULL,image BLOB NOT NULL,sha256 TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS aa_signing_batch_no_update BEFORE UPDATE ON aa_signing_batches BEGIN SELECT RAISE(ABORT,'Signing batch immutable'); END;
        CREATE TRIGGER IF NOT EXISTS aa_signing_batch_no_delete BEFORE DELETE ON aa_signing_batches BEGIN SELECT RAISE(ABORT,'Signing batch immutable'); END;
        CREATE TABLE IF NOT EXISTS aa_signing_targets(batch_id INTEGER NOT NULL,letter_id INTEGER NOT NULL,content_hash TEXT NOT NULL,PRIMARY KEY(batch_id,letter_id));
        CREATE TABLE IF NOT EXISTS aa_signing_results(job_id INTEGER NOT NULL,letter_id INTEGER NOT NULL,outcome TEXT NOT NULL,reason TEXT NOT NULL,PRIMARY KEY(job_id,letter_id));
        CREATE TABLE IF NOT EXISTS aa_staff_invitations(user_id INTEGER PRIMARY KEY REFERENCES users(id),token_hash TEXT UNIQUE NOT NULL,expires_at REAL NOT NULL,used INTEGER NOT NULL DEFAULT 0,job_id INTEGER NOT NULL);
        CREATE TRIGGER IF NOT EXISTS aa_staff_invitation_account_state AFTER UPDATE OF active ON users BEGIN UPDATE aa_staff_invitations SET used=1 WHERE user_id=NEW.id; END;
        CREATE TABLE IF NOT EXISTS aa_sr_profiles(user_id INTEGER PRIMARY KEY REFERENCES users(id),nim TEXT NOT NULL DEFAULT '',gedung TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS aa_provisioned_staff(job_id INTEGER NOT NULL,ordinal INTEGER NOT NULL,user_id INTEGER NOT NULL,username TEXT NOT NULL,status TEXT NOT NULL,PRIMARY KEY(job_id,ordinal));
        CREATE TABLE IF NOT EXISTS aa_notifications(
          id INTEGER PRIMARY KEY,resident_id INTEGER NOT NULL REFERENCES aa_residents(id),letter_id INTEGER NOT NULL REFERENCES aa_letters(id),
          job_id INTEGER NOT NULL REFERENCES aa_jobs(id),message TEXT NOT NULL,created_at TEXT NOT NULL,seen_at TEXT,
          UNIQUE(letter_id,job_id));
        CREATE INDEX IF NOT EXISTS aa_notification_owner ON aa_notifications(resident_id,seen_at,id);
        CREATE TABLE IF NOT EXISTS aa_receipts(
          token_hash TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),letter_id INTEGER NOT NULL REFERENCES aa_letters(id),
          content_hash TEXT NOT NULL,expires_at REAL NOT NULL,used INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS aa_limits(key TEXT NOT NULL,window INTEGER NOT NULL,count INTEGER NOT NULL,PRIMARY KEY(key,window));
        CREATE TABLE IF NOT EXISTS aa_invitations(
          resident_id INTEGER PRIMARY KEY REFERENCES aa_residents(id),token_hash TEXT NOT NULL UNIQUE,expires_at REAL NOT NULL,used INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS aa_audit(
          id INTEGER PRIMARY KEY,letter_id INTEGER,actor_id INTEGER,actor_name TEXT NOT NULL,action TEXT NOT NULL,
          at TEXT NOT NULL,ip TEXT NOT NULL,user_agent TEXT NOT NULL,details TEXT NOT NULL,previous_hash TEXT NOT NULL,entry_hash TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS aa_assignment_events ON aa_audit(coalesce(json_extract(details,'$.user_id'),json_extract(details,'$.user')),id)
          WHERE action IN ('staff_account_created','manager_buildings_assigned','central_dorm_manager_buildings_synced');
        CREATE INDEX IF NOT EXISTS aa_audit_letter ON aa_audit(letter_id,id);
        CREATE TRIGGER IF NOT EXISTS aa_audit_no_update BEFORE UPDATE ON aa_audit BEGIN SELECT RAISE(ABORT,'Audit append-only'); END;
        CREATE TRIGGER IF NOT EXISTS aa_audit_no_delete BEFORE DELETE ON aa_audit BEGIN SELECT RAISE(ABORT,'Audit append-only'); END;
        CREATE TRIGGER IF NOT EXISTS aa_signed_content_immutable BEFORE UPDATE OF body,snapshot,content_hash,title,number,period_id,resident_id,nim,nama,prodi,gedung,blok,kamar,angkatan,revision ON aa_letters
          WHEN OLD.accepted_at IS NOT NULL BEGIN SELECT RAISE(ABORT,'Signed content is immutable'); END;
        CREATE TRIGGER IF NOT EXISTS aa_final_no_update BEFORE UPDATE ON aa_letters WHEN OLD.status='Selesai'
          BEGIN SELECT RAISE(ABORT,'Final letter is immutable'); END;
        CREATE TRIGGER IF NOT EXISTS aa_signed_no_delete BEFORE DELETE ON aa_letters WHEN OLD.accepted_at IS NOT NULL
          BEGIN SELECT RAISE(ABORT,'Signed letter cannot be deleted'); END;
        ''')
        if 'snapshot' not in {row['name'] for row in c.execute('PRAGMA table_info(aa_enrollments)')}:
            c.execute("ALTER TABLE aa_enrollments ADD COLUMN snapshot TEXT NOT NULL DEFAULT '{}'")
        for table,column,definition in [('aa_periods','active','INTEGER NOT NULL DEFAULT 1'),('aa_manager_buildings','signer','INTEGER NOT NULL DEFAULT 0'),('aa_letters','operator_at','TEXT'),('aa_letters','operator_by','INTEGER'),('aa_letters','operator_name','TEXT'),('aa_letters','room_approval','TEXT'),('aa_letters','manager_signature_id','INTEGER'),('aa_letters','operator_signature_id','INTEGER'),('aa_letters','senior_at','TEXT'),('aa_letters','senior_by','INTEGER'),('aa_letters','senior_name','TEXT'),('aa_letters','senior_signature_id','INTEGER')]:
            if column not in {r['name'] for r in c.execute('PRAGMA table_info('+table+')')}:
                c.execute('ALTER TABLE '+table+' ADD COLUMN '+column+' '+definition)
        # Legacy manager-only jobs must wait for the newly required operator approval.
        legacy=c.execute("SELECT id FROM aa_jobs WHERE kind='pdf' AND state IN ('queued','running','failed') AND json_extract(payload,'$.letter_id') IN (SELECT id FROM aa_letters WHERE status!='Selesai' AND operator_at IS NULL)").fetchall()
        for job in legacy:
            c.execute("UPDATE aa_jobs SET state='cancelled',dedupe_key=NULL,error='Menunggu tanda tangan kamar, pengelola, dan persetujuan akhir operator',lease_until=0 WHERE id=?",(job['id'],))
            audit(c,{'full_name':'System'},'legacy_pdf_waits_operator',details={'job':job['id']})
        c.execute('CREATE TABLE IF NOT EXISTS aa_period_buildings(period_id INTEGER NOT NULL,gedung TEXT NOT NULL,active INTEGER NOT NULL,PRIMARY KEY(period_id,gedung))')
        c.execute('CREATE INDEX IF NOT EXISTS aa_room_current ON aa_letters(period_id,gedung,blok,kamar,is_current)')
        template=json.loads((BASE/'agreement_templates/default.json').read_text())
        if not c.execute('SELECT 1 FROM aa_templates LIMIT 1').fetchone():
            c.execute('INSERT INTO aa_templates(title,body,updated_at) VALUES(?,?,?)',(template['title'],template['body'],now()))
        elif template.get('previous_default_body_sha256'):
            for row in c.execute('SELECT id,body FROM aa_templates WHERE title=?',(template['title'],)).fetchall():
                if digest(row['body'])==template['previous_default_body_sha256']:
                    c.execute('UPDATE aa_templates SET body=?,version=version+1,updated_at=? WHERE id=?',(template['body'],now(),row['id']))
                    audit(c,{'full_name':'System'},'default_template_sections_updated',details={'template':row['id'],'source_sha256':template.get('source_sha256')})

def audit(c,user,action,letter_id=None,details=None,meta=None):
    meta=meta or {};stamp=now()
    previous=c.execute('SELECT entry_hash FROM aa_audit ORDER BY id DESC LIMIT 1').fetchone()
    previous=previous['entry_hash'] if previous else ''
    values={'letter_id':letter_id,'actor_id':user.get('id'),'actor_name':user.get('full_name','System'),
            'action':action,'at':stamp,'ip':meta.get('ip','')[:100],'user_agent':meta.get('ua','queue-worker')[:1000],
            'details':canonical(details or {}),'previous_hash':previous}
    entry_hash=digest(canonical(values))
    c.execute('INSERT INTO aa_audit(letter_id,actor_id,actor_name,action,at,ip,user_agent,details,previous_hash,entry_hash) VALUES(?,?,?,?,?,?,?,?,?,?)',tuple(values.values())+(entry_hash,))

def valid_content(letter):
    try:
        snap=json.loads(letter['snapshot'])
        return (digest(canonical(snap))==letter['content_hash'] and snap['body']==letter['body'] and snap['title']==letter['title'] and snap['number']==letter['number'] and snap['periodId']==letter['period_id'] and snap['revision']==letter['revision']
                and all(str(snap['identity'][k])==str(letter[k]) for k in ('nim','nama','prodi','gedung','blok','kamar','angkatan'))
                and (not letter['accepted_hash'] or letter['accepted_hash']==letter['content_hash']))
    except (ValueError,KeyError,TypeError):return False

def paragraph_checklist(body):
    """Stable paragraph IDs; never discard a short legal commitment."""
    points=[]
    for i,part in enumerate(re.split(r'\n\s*\n',body)):
        text=part.strip()
        if not text or text.startswith(('SURAT ','PENGHUNI ASRAMA','Periode:','A. Identitas','Catatan administrasi')):continue
        if re.match(r'^[A-F]\.\s+[^\n]+$',text):continue
        points.append({'id':digest(str(i)+'\n'+part),'text':part})
    return points

def letter_sections(body):
    matches=list(re.finditer(r'^([A-F])\.\s*([^\n]+)',body,re.MULTILINE))
    if [m.group(1) for m in matches]!=list('ABCDEF'):return []
    return [{'letter':m.group(1),'heading':'A. Identitas Para Penghuni' if m.group(1)=='A' else m.group(0).strip(),'body':body[m.end():matches[i+1].start() if i+1<len(matches) else len(body)].strip(),
             'id':digest('section-v1:'+body[m.start():matches[i+1].start() if i+1<len(matches) else len(body)].strip())} for i,m in enumerate(matches)]

def checklist(body):
    sections=letter_sections(body)
    return [{'id':section['id'],'letter':section['letter'],'text':section['heading'],'body':section['body']} for section in sections] if sections else paragraph_checklist(body)

def approved_identity(members):
    return [{'nama':m['nama'],'nim':m['nim'],'prodi':m.get('prodi',''),'accepted_at':m['accepted_at']}
            for m in sorted((m for m in members if m['signed']),key=lambda m:(m['accepted_at'],m['resident_id']))]

def period_active(c,row):
    period=c.execute('SELECT active FROM aa_periods WHERE id=?',(row['period_id'],)).fetchone()
    override=c.execute('SELECT active FROM aa_period_buildings WHERE period_id=? AND gedung=?',(row['period_id'],row['gedung'])).fetchone()
    return bool(period and period['active'] and (not override or override['active']))

def enrolled_resident(c,period_id,nim):
    row=c.execute('SELECT r.*,e.snapshot AS enrollment_snapshot FROM aa_enrollments e JOIN aa_residents r ON r.id=e.resident_id WHERE e.period_id=? AND r.nim=?',(period_id,nim)).fetchone()
    return {**dict(row),**json.loads(row['enrollment_snapshot'])} if row else None

def same_resident(existing,item,from_master=False):
    fields=('nim','gedung','blok','kamar','angkatan') if from_master else ('nim','nama','prodi','gedung','blok','kamar','angkatan')
    return all(str(existing.get(key,'')).strip()==str(item.get(key,'')).strip() for key in fields)

def room_members(c,row):
    # Enrollment, rather than letters alone, includes residents whose letter job is still queued.
    rows=c.execute("""SELECT r.id,r.nim,r.nama,e.snapshot,l.id AS letter_id,l.accepted_at,l.content_hash,l.status,l.accepted_hash
      FROM aa_enrollments e JOIN aa_residents r ON r.id=e.resident_id
      LEFT JOIN aa_letters l ON l.period_id=e.period_id AND l.resident_id=r.id AND l.is_current=1
      WHERE e.period_id=? AND COALESCE(json_extract(e.snapshot,'$.gedung'),r.gedung)=?
      AND COALESCE(json_extract(e.snapshot,'$.blok'),r.blok)=? AND COALESCE(json_extract(e.snapshot,'$.kamar'),r.kamar)=? ORDER BY r.id""",
      (row['period_id'],row['gedung'],row['blok'],row['kamar'])).fetchall()
    members=[]
    for r in rows:
        identity=json.loads(r['snapshot'])
        evidence=c.execute('SELECT * FROM aa_letters WHERE id=?',(r['letter_id'],)).fetchone() if r['letter_id'] else None
        members.append({'resident_id':r['id'],'nama':identity.get('nama',r['nama']),'nim':identity.get('nim',r['nim']),
            'letter_id':r['letter_id'],'accepted_at':r['accepted_at'],'content_hash':r['content_hash'],
            'signed':bool(evidence and valid_content(evidence) and r['accepted_at'] and r['accepted_hash']==r['content_hash'] and r['status'] in ('Disetujui Mahasiswa','Disetujui Pengelola','Selesai'))})
    return members

def sync_central_dorm_manager(c, user_id):
    """Bind central access to an account ID and respect explicit reassignment."""
    user=c.execute("SELECT * FROM users WHERE id=? AND active=1",(user_id,)).fetchone()
    if not user or effective(user)!='asrama':return
    grant=c.execute('SELECT enabled FROM aa_central_managers WHERE user_id=?',(user_id,)).fetchone()
    if grant and not grant['enabled']:return
    assignments=c.execute('SELECT signer FROM aa_manager_buildings WHERE user_id=?',(user_id,)).fetchall()
    if any(r['signer']!=1 for r in assignments):return
    if not grant:
        # A profile name can be edited. Recover only a recorded provisioning grant
        # or the existing legacy central signer, never a self-selected username.
        if not assignments or user['username'].casefold()!='pengelola.asrama':
            event=c.execute("""SELECT action,details FROM aa_audit
                WHERE action IN ('staff_account_created','manager_buildings_assigned','central_dorm_manager_buildings_synced')
                AND coalesce(json_extract(details,'$.user_id'),json_extract(details,'$.user'))=?
                ORDER BY id DESC LIMIT 1""",(user_id,)).fetchone()
            if not event or event['action']=='manager_buildings_assigned':return
            if event['action']=='staff_account_created':
                data=json.loads(event['details'])
                if data.get('stage')!='manager' or data.get('username')!='pengelola.asrama':return
        c.execute('INSERT OR IGNORE INTO aa_central_managers VALUES(?,1)',(user_id,))
        if not c.execute('SELECT 1 FROM aa_central_managers WHERE user_id=? AND enabled=1',(user_id,)).fetchone():return
    known=c.execute("""SELECT DISTINCT COALESCE(json_extract(e.snapshot,'$.gedung'),r.gedung) AS gedung
        FROM aa_enrollments e JOIN aa_residents r ON r.id=e.resident_id JOIN aa_periods p ON p.id=e.period_id
        WHERE r.active=1 AND p.state!='Archived'
        UNION SELECT gedung FROM aa_letters WHERE is_current=1 AND period_id IN (SELECT id FROM aa_periods WHERE state!='Archived')""").fetchall()
    added=[]
    assigned={r[0] for r in c.execute('SELECT gedung FROM aa_manager_buildings WHERE user_id=?',(user_id,))}
    for row in known:
        if row['gedung'] in assigned:continue
        if not str(row['gedung'] or '').strip():continue
        if c.execute('INSERT OR IGNORE INTO aa_manager_buildings(user_id,gedung,signer) VALUES(?,?,1)',(user['id'],row['gedung'])).rowcount:added.append(row['gedung'])
    if added:audit(c,{'full_name':'System'},'central_dorm_manager_buildings_synced',details={'user':user['id'],'buildings':sorted(added)})

def room_hash(members):return digest(canonical(members))

def scope_sql(user,alias='l',monitoring=False):
    if user['role']=='admin' or read_only_monitor(user):return '1=1',[]
    if user['role']=='asrama':
        # A manager may see a handoff only with evidence for this exact version.
        # A later room change requires a fresh SR signature on pending letters.
        scope=f"""EXISTS (SELECT 1 FROM aa_manager_buildings mb
            WHERE mb.user_id=? AND mb.gedung={alias}.gedung AND (mb.signer!=1 OR (
              {alias}.accepted_at IS NOT NULL AND {alias}.accepted_hash={alias}.content_hash
              AND EXISTS (SELECT 1 FROM aa_signatures s WHERE s.letter_id={alias}.id
                          AND s.content_hash={alias}.content_hash AND s.user_id={alias}.accepted_by)
              AND {alias}.senior_at IS NOT NULL
              AND EXISTS (SELECT 1 FROM aa_staff_signatures sr WHERE sr.id={alias}.senior_signature_id
                          AND sr.stage='senior' AND sr.letter_id={alias}.id AND sr.content_hash={alias}.content_hash)
              AND ({alias}.status='Selesai' OR NOT EXISTS (
                SELECT 1 FROM aa_letters mate WHERE mate.period_id={alias}.period_id
                  AND mate.gedung={alias}.gedung AND mate.blok={alias}.blok AND mate.kamar={alias}.kamar
                  AND mate.is_current=1 AND (mate.accepted_at IS NULL OR mate.accepted_at>{alias}.senior_at
                    OR mate.accepted_hash IS NOT mate.content_hash
                    OR mate.status NOT IN ('Disetujui Mahasiswa','Disetujui Pengelola','Selesai'))))
            )))"""
        if monitoring and can_filter_letters(user):
            return f"(NOT EXISTS (SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND signer=1) OR {scope})",[user['id'],user['id']]
        return scope,[user['id']]
    if user['role']=='mahasiswa':return f'{alias}.resident_id IN (SELECT id FROM aa_residents WHERE user_id=?)',[user['id']]
    return '0=1',[]

def filtered(user,filters=None,alias='l',monitoring=False):
    clause,args=scope_sql(user,alias,monitoring=monitoring);clauses=[clause,f'{alias}.is_current=1',f"{alias}.period_id IN (SELECT id FROM aa_periods WHERE state!='Archived')"]
    filters=filters or {}
    for key,column in [('period_id','period_id'),('gedung','gedung'),('blok','blok'),('prodi','prodi'),('angkatan','angkatan'),('status','status')]:
        if filters.get(key) not in (None,''):
            clauses.append(f'{alias}.{column}=?');args.append(filters[key])
    if filters.get('completion') in ('filled','unfilled'):
        clauses.append(f"{alias}.accepted_at IS "+('NOT NULL' if filters['completion']=='filled' else 'NULL'))
    if filters.get('completion') in ('manager_signed','manager_pending'):
        signed=f"({alias}.manager_signature_id IS NOT NULL AND {alias}.manager_at IS NOT NULL AND {alias}.manager_at>={alias}.senior_at)"
        clauses.append(signed if filters['completion']=='manager_signed' else 'NOT '+signed)
    if filters.get('search'):
        value='%'+filters['search'].replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
        clauses.append(f"({alias}.nim LIKE ? ESCAPE '\\' OR {alias}.nama LIKE ? ESCAPE '\\')");args.extend([value,value])
    return ' AND '.join(clauses),args

def enqueue(c,kind,payload,actor_id,total=0,dedupe=None):
    stamp=now()
    cur=c.execute('INSERT OR IGNORE INTO aa_jobs(kind,payload,actor_id,total,dedupe_key,created_at) VALUES(?,?,?,?,?,?)',
                  (kind,canonical(payload),actor_id,total,dedupe,stamp))
    if cur.rowcount:return cur.lastrowid
    return c.execute('SELECT id FROM aa_jobs WHERE dedupe_key=?',(dedupe,)).fetchone()['id']

def render_letter(c,period,resident,body=None,revision=1,replaces=None):
    stamp=now();identity={k:resident[k] for k in ('nim','nama','prodi','gedung','blok','kamar','angkatan')}
    values={**identity,'NIM':identity['nim'],'periode':period['name'],'tanggal':dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime('%d/%m/%Y')}
    text=body if body is not None else period['template_body']
    for key in PLACEHOLDERS:text=text.replace('{'+key+'}',values[key])
    snapshot={'identity':identity,'period':period['name'],'periodId':period['id'],'revision':revision,'title':period['template_title'],'body':text,'issuedAt':stamp}
    columns=('period_id','resident_id','revision','replaces_id',*identity.keys(),'title','body','snapshot','content_hash','created_at')
    vals=(period['id'],resident['id'],revision,replaces,*identity.values(),period['template_title'],text,canonical(snapshot),digest(canonical(snapshot)),stamp)
    ident=c.execute('INSERT INTO aa_letters('+','.join(columns)+') VALUES('+','.join('?' for _ in columns)+')',vals).lastrowid
    number=f'ASR/{period["id"]}/{ident:08d}/R{revision}'
    snapshot['number']=number
    c.execute('UPDATE aa_letters SET number=?,snapshot=?,content_hash=? WHERE id=?',(number,canonical(snapshot),digest(canonical(snapshot)),ident))
    return ident

class Queue:
    """One bounded batch per claim. Durable leases, idempotent records, retry/backoff."""
    def __init__(self,connect):self.connect=connect;self.stop_event=threading.Event();self.thread=None
    def storage(self):
        if os.getenv('AA_STORAGE_DIR'):root=Path(os.environ['AA_STORAGE_DIR']).resolve()
        else:
            with self.connect() as c:path=c.execute('PRAGMA database_list').fetchone()['file']
            root=Path(path).parent/'asrama-agreements-storage'
        root=root.resolve()
        if root==Path(root.anchor) or root.is_relative_to((BASE/'static').resolve()):
            raise RuntimeError('Agreement storage must be a private directory outside static files')
        root.mkdir(parents=True,exist_ok=True,mode=0o700);root.chmod(0o700)
        return root
    def start(self):
        if os.getenv('AA_WORKER_ENABLED','1')!='1':return
        self.stop_event.clear();self.thread=threading.Thread(target=self.loop,name='asrama-agreement-queue',daemon=True);self.thread.start()
    def stop(self):
        self.stop_event.set()
        if self.thread:self.thread.join(timeout=10)
    def loop(self):
        while not self.stop_event.is_set():
            try:worked=self.run_once()
            except Exception:
                # Do not log resident data or request payloads.
                import logging;logging.exception('Agreement queue polling failed')
                worked=False
            if not worked:self.stop_event.wait(1)
    def run_once(self):
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            job=c.execute("SELECT * FROM aa_jobs WHERE (state='queued' AND available_at<=?) OR (state='running' AND lease_until<?) ORDER BY id LIMIT 1",(time.time(),time.time())).fetchone()
            if not job:return False
            if job['attempts']>=5:
                c.execute("UPDATE aa_jobs SET state='failed',error='Batas percobaan tercapai',finished_at=? WHERE id=?",(now(),job['id']));return True
            c.execute("UPDATE aa_jobs SET state='running',attempts=attempts+1,lease_until=? WHERE id=?",(time.time()+300,job['id']))
        try:
            from agreements_jobs import process
            process(self,dict(job))
        except Exception as error:
            import logging;logging.error('Agreement job %s failed (%s)',job['id'],type(error).__name__)
            with self.connect() as c:
                c.execute("UPDATE aa_jobs SET state=CASE WHEN attempts>=5 THEN 'failed' ELSE 'queued' END,error='Pekerjaan gagal; periksa log teknis, lalu coba ulang.',available_at=?,lease_until=0 WHERE id=?",(time.time()+min(60,2**(job['attempts']+1)),job['id']))
        return True

def progress(c,job,cursor,processed,finished=False,result=None):
    # A successful batch resets retry count; large jobs must not fail after five batches.
    c.execute('''UPDATE aa_jobs SET cursor=?,processed=?,state=?,attempts=0,lease_until=0,error='',finished_at=?,result_path=?,result_name=?,result_hash=? WHERE id=?''',
      (cursor,processed,'done' if finished else 'queued',now() if finished else None,*(result or (None,None,None)),job['id']))
