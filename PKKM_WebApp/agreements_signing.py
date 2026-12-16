"""Shared approval gates for individual and queued collective staff signatures."""
import json
from fastapi import HTTPException
from agreements_core import filtered,valid_content,period_active,room_members,room_hash,now,canonical,audit,enqueue

def candidates(user,stage,filters):
    where,args=filtered(user,filters)
    where+=" AND l.operator_at IS NULL AND l.status IN ('Disetujui Mahasiswa','Disetujui Pengelola')"
    if stage in ('manager','operator'):
        where += """ AND EXISTS (SELECT 1 FROM aa_periods p WHERE p.id=l.period_id AND p.active=1)
          AND NOT EXISTS (SELECT 1 FROM aa_period_buildings b WHERE b.period_id=l.period_id AND b.gedung=l.gedung AND b.active=0)
          AND l.senior_signature_id IS NOT NULL AND l.senior_at IS NOT NULL"""
        # Older versions allowed the manager to sign before the SR.
        approved = """(l.manager_at IS NOT NULL AND l.manager_at >= l.senior_at
            AND l.manager_signature_id IS NOT NULL AND EXISTS (
              SELECT 1 FROM aa_staff_signatures sr WHERE sr.id=l.senior_signature_id
              AND sr.roster_hash=json_extract(l.room_approval,'$.roster_hash')))"""
        if stage=='manager':
            where += f" AND NOT {approved}"
        else:
            where += f" AND l.status='Disetujui Pengelola' AND {approved}"
    if user['role']!='admin':
        where+=' AND l.gedung IN (SELECT gedung FROM aa_manager_buildings WHERE user_id=? AND signer=?)';args.extend([user['id'],{'operator':0,'manager':1,'senior':2}[stage]])
    return where,args

def sign(c,user,row,stage,evidence,meta=None,action='approve',reason='',job_id=None):
    if not valid_content(row) or not row['is_current']:raise HTTPException(409,'Versi/integritas surat tidak sesuai')
    if user['role'] not in ('admin','asrama'):raise HTTPException(403,'Akses petugas diperlukan')
    if user['role']!='admin' and not c.execute('SELECT 1 FROM aa_manager_buildings WHERE user_id=? AND gedung=? AND signer=?',(user['id'],row['gedung'],{'operator':0,'manager':1,'senior':2}[stage])).fetchone():raise HTTPException(403,'Penugasan gedung/tahap tidak sesuai')
    if not period_active(c,row):raise HTTPException(409,'Periode sedang nonaktif')
    if row['operator_at'] or row['status'] not in ('Disetujui Mahasiswa','Disetujui Pengelola'):raise HTTPException(409,'Surat sudah diproses atau belum disetujui mahasiswa')
    if action!='approve' and (stage!='operator' or len(reason.strip())<5):raise HTTPException(422,'Alasan minimal 5 karakter wajib diisi')
    members=[]
    if action=='approve':
        if c.execute("SELECT 1 FROM aa_jobs WHERE kind='import' AND state IN ('queued','running') AND json_extract(payload,'$.period_id')=?",(row['period_id'],)).fetchone():raise HTTPException(409,'Tunggu impor penghuni selesai')
        members=room_members(c,row)
        if not members or not all(m['signed'] for m in members):raise HTTPException(409,'Menunggu seluruh penghuni kamar menandatangani')
        if stage=='senior' and row['senior_signature_id']:
            old=c.execute('SELECT roster_hash FROM aa_staff_signatures WHERE id=?',(row['senior_signature_id'],)).fetchone()
            if old and old['roster_hash']==room_hash(members):raise HTTPException(409,'Senior Resident sudah menandatangani roster yang sama')
        if stage in ('manager','operator'):
            old=c.execute("SELECT roster_hash FROM aa_staff_signatures WHERE id=? AND stage='senior' AND letter_id=? AND content_hash=?",(row['senior_signature_id'],row['id'],row['content_hash'])).fetchone()
            if not row['senior_at'] or not old or old['roster_hash']!=room_hash(members):raise HTTPException(409,'Menunggu tanda tangan Senior Resident sesuai roster terkini')
        if stage=='manager' and row['manager_signature_id'] and (row['manager_at'] or '')>=row['senior_at'] and json.loads(row['room_approval'] or '{}').get('roster_hash')==room_hash(members):raise HTTPException(409,'Pengelola sudah menandatangani roster yang sama')
        if stage=='operator' and (row['status']!='Disetujui Pengelola' or not row['manager_signature_id'] or (row['manager_at'] or '')<row['senior_at'] or json.loads(row['room_approval'] or '{}').get('roster_hash')!=room_hash(members)):raise HTTPException(409,'Tanda tangan pengelola belum lengkap atau roster berubah')
    image,checksum,method=evidence;stamp=now();rh=room_hash(members) if members else ''
    sid=c.execute('INSERT INTO aa_staff_signatures(letter_id,stage,user_id,signer_name,method,image,sha256,content_hash,roster_hash,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)',(row['id'],stage if action=='approve' else stage+'_'+action,user['id'],user['full_name'],method,image,checksum,row['content_hash'],rh,stamp)).lastrowid
    pdf=None
    if action!='approve':c.execute('UPDATE aa_letters SET status=?,reason=? WHERE id=?',('Perlu Revisi' if action=='revision' else 'Ditolak',reason,row['id']))
    elif stage=='senior':c.execute('UPDATE aa_letters SET senior_at=?,senior_by=?,senior_name=?,senior_signature_id=? WHERE id=?',(stamp,user['id'],user['full_name'],sid,row['id']))
    elif stage=='manager':c.execute("UPDATE aa_letters SET status='Disetujui Pengelola',manager_at=?,manager_by=?,manager_name=?,room_approval=?,manager_signature_id=? WHERE id=?",(stamp,user['id'],user['full_name'],canonical({'members':members,'roster_hash':rh}),sid,row['id']))
    else:
        c.execute('UPDATE aa_letters SET operator_at=?,operator_by=?,operator_name=?,operator_signature_id=? WHERE id=?',(stamp,user['id'],user['full_name'],sid,row['id']))
        pdf=enqueue(c,'pdf',{'letter_id':row['id']},user['id'],1,dedupe='pdf:'+str(row['id']))
    audit(c,user,stage+'_'+('signed' if stage=='manager' and action=='approve' else action),row['id'],{'contentHash':row['content_hash'],'signatureHash':checksum,'signature_id':sid,'roster_hash':rh,'reason':reason,'bulk_job':job_id},meta)
    return pdf
