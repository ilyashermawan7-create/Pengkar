"""One-time correction of the 20-item survey export. Never match by score alone."""
import hashlib
import json
from pathlib import Path


def fingerprint(activity, rows):
    # Sort for stable matching across exports, retaining duplicate responses.
    keys = []
    for row in rows:
        answers = [float(x) if x is not None else None for x in row['answers']]
        keys.append(json.dumps([activity, row.get('tanggalSurvey'), row.get('nim'), row.get('nama'),
                                row.get('submittedAt') or '', row.get('sourceKey') or '', answers],
                               separators=(',', ':')))
    return hashlib.sha256('\n'.join(sorted(keys)).encode()).hexdigest()


def correct_export(c, survey_model, *, manifest=None):
    """Run inside a dedicated connection context. Store backups in the same transaction."""
    if manifest is None:
        manifest = json.loads(Path(__file__).with_name('survey_export_fingerprints.json').read_text())
    c.execute('BEGIN IMMEDIATE')
    c.execute("""CREATE TABLE IF NOT EXISTS survey_correction_5_19 (
        activity_id INTEGER PRIMARY KEY, original TEXT NOT NULL, previous_evaluation TEXT,
        response_count INTEGER NOT NULL, corrected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    saved = {r[0] for r in c.execute('SELECT activity_id FROM survey_correction_5_19')}
    result = {'responses': 0, 'activities': [], 'skipped': [], 'previous': len(saved)}
    for key, (count, expected, corrected) in manifest.items():
        ident = int(key)
        if ident in saved:
            continue
        rows = [(r['id'], json.loads(r['payload'])) for r in c.execute(
            'SELECT id,payload FROM survey_responses WHERE activity_id=? ORDER BY id', (ident,))]
        full = [(uid, obj) for uid, obj in rows if len(obj.get('answers') or []) == 20]
        if len(full) != count or fingerprint(ident, (r for _,r in full)) != expected:
            result['skipped'].append(ident)
            continue
        result['activities'].append(ident)
        result['responses'] += count
        previous = c.execute('SELECT * FROM evaluations WHERE activity_id=?', (ident,)).fetchone()
        c.execute('INSERT INTO survey_correction_5_19(activity_id,original,previous_evaluation,response_count) VALUES(?,?,?,?)',
                  (ident, json.dumps(full), json.dumps(dict(previous)) if previous else None, count))
        updates = []
        for uid, obj in full:
            answers = obj['answers']
            for i in range(4, 19):
                if answers[i] is not None:
                    if not 1 <= answers[i] <= 4:
                        raise ValueError('Unexpected source score')
                    answers[i] += 1
            recalculate(obj, survey_model)
            updates.append((json.dumps(obj,ensure_ascii=False),uid))
        if fingerprint(ident, (obj for _, obj in full)) != corrected:
            raise ValueError('Survey correction does not match the approved workbook')
        c.executemany('UPDATE survey_responses SET payload=? WHERE id=?',updates)
        update_evaluation(c, ident, len(rows), full)
        c.execute("INSERT INTO audit(user_id,action,entity,entity_id) VALUES(?,'correct_survey_5_19','activity',?)",
                  (None,ident))
    return result


FIELDS = ('skorMateri','skorNarasumber','skorFasilitas','skorDampakKarakter')


def recalculate(obj, survey_model):
    calculated = survey_model(answers=obj['answers'])
    for key in (*FIELDS, 'skorKepuasan', 'skorTotal'):
        obj[key] = getattr(calculated, key)


def update_evaluation(c, ident, total, full):
    scores = {k: [obj[k] for _, obj in full if obj[k] is not None] for k in FIELDS}
    means = [sum(values)/len(values) if values else None for values in scores.values()]
    c.execute("""INSERT INTO evaluations(activity_id,jumlah_responden,skor_materi,skor_narasumber,
                 skor_fasilitas,skor_dampak,updated_by) VALUES(?,?,?,?,?,?,?)
                 ON CONFLICT(activity_id) DO UPDATE SET jumlah_responden=excluded.jumlah_responden,
                 skor_materi=excluded.skor_materi,skor_narasumber=excluded.skor_narasumber,
                 skor_fasilitas=excluded.skor_fasilitas,skor_dampak=excluded.skor_dampak,
                 updated_at=CURRENT_TIMESTAMP,updated_by=excluded.updated_by""",
              (ident,total,*means,None))


def apply_export_v2(c, survey_model):
    """Only the verified 1,499-response batch of activity 50 differs in export (2)."""
    ident = 50
    manifest = json.loads(Path(__file__).with_name('survey_export_fingerprints.json').read_text())
    count, _, before = manifest[str(ident)]
    target = 'c91729dc33b1c7b7692d61f8998d2968afdba02e5f53e3a396aaa0c74e312e1a'
    c.execute('BEGIN IMMEDIATE')
    c.execute("""CREATE TABLE IF NOT EXISTS survey_correction_v2 (
        activity_id INTEGER PRIMARY KEY, original TEXT NOT NULL, previous_evaluation TEXT,
        corrected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    if c.execute('SELECT 1 FROM survey_correction_v2 WHERE activity_id=?', (ident,)).fetchone():
        return 'already applied'
    rows = [(r['id'], json.loads(r['payload'])) for r in c.execute(
        'SELECT id,payload FROM survey_responses WHERE activity_id=?', (ident,))]
    full = [(uid, obj) for uid, obj in rows if len(obj.get('answers') or []) == 20]
    current = fingerprint(ident, (obj for _, obj in full))
    if current == target:
        return 'already matches'
    if len(full) != count or current != before:
        return 'skipped: source mismatch'
    backup, updates = [], []
    changes = 0
    for uid, obj in full:
        answers = obj['answers']
        if 2 in answers:
            backup.append((uid, obj.copy()))
            changes += answers.count(2)
            obj['answers'] = [4 if value == 2 else value for value in answers]
        recalculate(obj, survey_model)
        if 2 in answers:
            updates.append((json.dumps(obj, ensure_ascii=False), uid))
    if (len(updates), changes) != (42, 243) or fingerprint(ident, (obj for _, obj in full)) != target:
        raise ValueError('Correction does not match export (2)')
    previous = c.execute('SELECT * FROM evaluations WHERE activity_id=?', (ident,)).fetchone()
    c.execute('INSERT INTO survey_correction_v2(activity_id,original,previous_evaluation) VALUES(?,?,?)',
              (ident, json.dumps(backup), json.dumps(dict(previous)) if previous else None))
    c.executemany('UPDATE survey_responses SET payload=? WHERE id=?', updates)
    update_evaluation(c, ident, len(rows), full)
    c.execute("INSERT INTO audit(action,entity,entity_id) VALUES('correct_survey_export_v2','activity',?)", (ident,))
    return 'applied'


def export_order(row):
    return tuple(row.get(k) or '' for k in ('tanggalSurvey', 'nim', 'nama', 'submittedAt', 'sourceKey'))


def apply_asrama_export(c, survey_model):
    """Match the complete exported identities and target answers before writing each batch."""
    manifest = json.loads(Path(__file__).with_name('asrama_export_v4.json').read_text())
    c.execute('BEGIN IMMEDIATE')
    c.execute("""CREATE TABLE IF NOT EXISTS survey_asrama_v4 (
        activity_id INTEGER PRIMARY KEY, original TEXT NOT NULL, previous_evaluation TEXT,
        corrected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    saved = {r[0] for r in c.execute('SELECT activity_id FROM survey_asrama_v4')}
    result = {'matched': 0, 'skipped': [], 'details': []}
    for key, batch in manifest.items():
        ident = int(key)
        if ident in saved:
            result['matched'] += 1
            continue
        # Older Asrama activities can lack activity_details or use the default group.
        # Match the explicit dashboard groups, keeping PPK Tel-U separate.
        scope = c.execute("""SELECT 1 FROM activities a LEFT JOIN activity_details d ON a.id=d.activity_id
            WHERE a.id=? AND COALESCE(json_extract(d.payload,'$.navigationGroup'),'') <> 'ppk-telu'
              AND (a.program='Asrama' OR json_extract(d.payload,'$.navigationGroup')='asrama'
                   OR a.nama_kegiatan=?)""", (ident, batch.get('title'))).fetchone()
        if not scope:
            result['details'].append(f'{ident} (grup atau kegiatan tidak cocok)')
            result['skipped'].append(ident)
            continue
        rows = [(r['id'], json.loads(r['payload'])) for r in c.execute(
            'SELECT id,payload FROM survey_responses WHERE activity_id=?', (ident,))]
        full = sorted(((uid, obj) for uid, obj in rows if len(obj.get('answers') or []) == 20),
                      key=lambda pair: export_order(pair[1]))
        targets = [pattern for count, pattern in batch['runs'] for _ in range(count)]
        # Only select exported respondents. A repeated identity is ambiguous.
        selected = full
        if batch.get('members') and len(full) > len(targets):
            members = set(batch['members'])
            selected = [(uid, obj) for uid, obj in full
                        if fingerprint(ident, [dict(obj, answers=[])]) in members]
        if len(selected) != len(targets):
            result['details'].append(f'{ident} ({len(selected)}/{len(targets)} respons kandidat)')
            result['skipped'].append(ident)
            continue
        revised = []
        for (uid, obj), pattern in zip(selected, targets):
            answers = [None if x == '-' else int(x) for x in pattern]
            revised.append((uid, dict(obj, answers=answers)))
        if fingerprint(ident, (obj for _, obj in revised)) != batch['target']:
            result['details'].append(f'{ident} (identitas atau tanggal berbeda)')
            result['skipped'].append(ident)
            continue
        for _, obj in revised:
            recalculate(obj, survey_model)
        previous = c.execute('SELECT * FROM evaluations WHERE activity_id=?', (ident,)).fetchone()
        c.execute('INSERT INTO survey_asrama_v4(activity_id,original,previous_evaluation) VALUES(?,?,?)',
                  (ident, json.dumps(full), json.dumps(dict(previous)) if previous else None))
        c.executemany('UPDATE survey_responses SET payload=? WHERE id=?',
                      [(json.dumps(obj, ensure_ascii=False), uid) for uid, obj in revised])
        combined = dict(full)
        combined.update(revised)
        # Calculate the evaluation over all responses, without writing extra rows.
        for uid, obj in combined.items():
            if any(field not in obj for field in FIELDS):
                recalculate(obj, survey_model)
        update_evaluation(c, ident, len(rows), list(combined.items()))
        c.execute("INSERT INTO audit(action,entity,entity_id) VALUES('correct_asrama_v4','activity',?)", (ident,))
        result['matched'] += 1
    return result


def revise_asrama_150(c, survey_model):
    """Apply only the 31 matching revisions from the third Asrama workbook."""
    patch = json.loads(Path(__file__).with_name('asrama_revision_150.json').read_text())
    c.execute('BEGIN IMMEDIATE')
    c.execute("""CREATE TABLE IF NOT EXISTS survey_asrama_r3 (
        activity_id INTEGER PRIMARY KEY, original TEXT NOT NULL, previous_evaluation TEXT,
        corrected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    if c.execute('SELECT 1 FROM survey_asrama_r3 WHERE activity_id=150').fetchone():
        return 'Sudah diterapkan'
    if not c.execute('SELECT 1 FROM survey_asrama_v4 WHERE activity_id=150').fetchone():
        return 'Menunggu verifikasi kegiatan 150'
    rows = c.execute('SELECT id,payload FROM survey_responses WHERE activity_id=150').fetchall()
    full = []
    seen = set()
    backup, changes = [], []
    for row in rows:
        obj = json.loads(row['payload'])
        if len(obj.get('answers') or []) != 20:
            continue
        uid = row['id']
        full.append((uid, obj))
        key = fingerprint(150, [dict(obj, answers=[])])
        if key not in patch:
            continue
        before, after = patch[key]
        if key in seen or obj['answers'] not in (before, after):
            return 'Dilewati karena identitas ganda atau jawaban berbeda'
        seen.add(key)
        if obj['answers'] == before:
            backup.append((uid, row['payload']))
            obj['answers'] = after
            recalculate(obj, survey_model)
            changes.append((json.dumps(obj, ensure_ascii=False), uid))
    if len(seen) != 31:
        return 'Dilewati karena respons tidak lengkap'
    previous = c.execute('SELECT * FROM evaluations WHERE activity_id=150').fetchone()
    c.execute('INSERT INTO survey_asrama_r3(activity_id,original,previous_evaluation) VALUES(150,?,?)',
              (json.dumps(backup), json.dumps(dict(previous)) if previous else None))
    c.executemany('UPDATE survey_responses SET payload=? WHERE id=?', changes)
    update_evaluation(c, 150, len(rows), full)
    c.execute("INSERT INTO audit(action,entity,entity_id) VALUES('revise_asrama_r3','activity',150)")
    return '31 respons terverifikasi'


def store_asrama_revision4(c):
    """Keep the uploaded revision distinct from respondent submissions."""
    batches = json.loads(Path(__file__).with_name('asrama_revision4.json').read_text())
    prior = json.loads(Path(__file__).with_name('asrama_export_v4.json').read_text())
    c.execute('BEGIN IMMEDIATE')
    c.execute("""CREATE TABLE IF NOT EXISTS survey_asrama_r4 (
        activity_id INTEGER PRIMARY KEY, source_digest TEXT NOT NULL, target_digest TEXT NOT NULL,
        response_count INTEGER NOT NULL, revised_answers TEXT NOT NULL,
        imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    skipped = []
    for key, batch in batches.items():
        ident = int(key)
        if c.execute('SELECT 1 FROM survey_asrama_r4 WHERE activity_id=?', (ident,)).fetchone():
            continue
        members = set(prior[key].get('members', []))
        rows = []
        for row in c.execute('SELECT id,payload FROM survey_responses WHERE activity_id=?', (ident,)):
            obj = json.loads(row['payload'])
            if len(obj.get('answers') or []) != 20:
                continue
            if members and fingerprint(ident, [dict(obj, answers=[])]) not in members:
                continue
            rows.append((row['id'], obj))
        rows.sort(key=lambda pair: export_order(pair[1]))
        if fingerprint(ident, (obj for _, obj in rows)) != batch['before']:
            skipped.append(ident)
            continue
        values = [list(map(int, pattern)) for count, pattern in batch['runs'] for _ in range(count)]
        revised = [(uid, dict(obj, answers=answers))
                   for (uid, obj), answers in zip(rows, values, strict=True)]
        if fingerprint(ident, (obj for _, obj in revised)) != batch['after']:
            raise ValueError('Asrama revision 4 does not match workbook')
        payload = [(uid, obj['answers']) for uid, obj in revised]
        c.execute("""INSERT INTO survey_asrama_r4
            (activity_id,source_digest,target_digest,response_count,revised_answers)
            VALUES(?,?,?,?,?)""", (ident, batch['before'], batch['after'], len(rows), json.dumps(payload)))
        c.execute("INSERT INTO audit(action,entity,entity_id) VALUES('import_asrama_r4','activity',?)", (ident,))
    samples = [answers for row in c.execute('SELECT revised_answers FROM survey_asrama_r4')
               for _, answers in json.loads(row[0])]
    percent = None
    if samples and not skipped:
        means = [sum(column) / len(column) for column in zip(*samples, strict=True)]
        percent = sum(means) / len(means) / 5 * 100
    # File statistics remain available even when an identity mismatch prevents linking.
    activities = []
    for key, batch in batches.items():
        runs = batch['runs']
        sums = [sum(n * int(pattern[i]) for n, pattern in runs) for i in range(20)]
        activities.append(dict(id=int(key), count=sum(n for n, _ in runs), sums=sums))
    return dict(responses=len(samples), skipped=skipped, percent=percent, activities=activities)
