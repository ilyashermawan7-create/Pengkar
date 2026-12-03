"""Match SR building assignments against the selected resident period, without fuzzy guesses."""
import re,unicodedata

def building_key(value):
    value=unicodedata.normalize('NFKC',value).casefold().strip()
    value=re.sub(r'^(?:gedung|gd\.?|building)\s*[-_:]*\s*','',value)
    value=''.join(ch for ch in value if ch.isalnum())
    return str(int(value)) if value.isdecimal() else value

def buildings(c,period_id):
    return [r['gedung'] for r in c.execute("SELECT DISTINCT COALESCE(json_extract(e.snapshot,'$.gedung'),r.gedung) AS gedung FROM aa_enrollments e JOIN aa_residents r ON r.id=e.resident_id WHERE e.period_id=? ORDER BY gedung",(period_id,)) if str(r['gedung']).strip()]

def match_building(value,known):
    if value in known:return value,None
    matches=[name for name in known if building_key(name)==building_key(value)]
    if len(matches)==1:return matches[0],None
    return None,'Nama gedung ambigu; gunakan nama persis dari data penghuni' if matches else 'Gedung tidak ditemukan pada penghuni periode terpilih'

def preview(c,period_id,rows):
    known=buildings(c,period_id);result=[]
    for index,row in enumerate(rows,2):
        target,error=match_building(row['gedung'],known)
        existing=c.execute('SELECT * FROM users WHERE username=?',(row['username'],)).fetchone()
        operation='Buat akun dan undangan aktivasi'
        if existing:
            role=existing['dashboard_role'] or existing['role']
            assigned=c.execute('SELECT signer FROM aa_manager_buildings WHERE user_id=?',(existing['id'],)).fetchall()
            if role!='asrama' or not assigned or any(a['signer']!=2 for a in assigned):error='Username sudah dipakai akun non-SR; akun tidak diubah'
            else:operation='Perbarui data/gedung SR; password tetap'
        result.append({'row':index,**row,'matched_building':target,'operation':operation,'error':error})
    return {'items':result,'buildings':known,'matched':sum(not row['error'] for row in result),'issues':sum(bool(row['error']) for row in result),'ready':bool(result) and all(not row['error'] for row in result)}
