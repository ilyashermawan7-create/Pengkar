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
        fields = ('skorMateri','skorNarasumber','skorFasilitas','skorDampakKarakter')
        scores = {k: [] for k in fields}
        for uid, obj in full:
            answers = obj['answers']
            for i in range(4, 19):
                if answers[i] is not None:
                    if not 1 <= answers[i] <= 4:
                        raise ValueError('Unexpected source score')
                    answers[i] += 1
            calculated = survey_model(answers=answers)
            for k in (*fields,'skorKepuasan','skorTotal'):
                obj[k] = getattr(calculated, k)
            for k in fields:
                if obj[k] is not None:
                    scores[k].append(obj[k])
            updates.append((json.dumps(obj,ensure_ascii=False),uid))
        if fingerprint(ident, (obj for _, obj in full)) != corrected:
            raise ValueError('Survey correction does not match the approved workbook')
        c.executemany('UPDATE survey_responses SET payload=? WHERE id=?',updates)
        means = [sum(values)/len(values) if values else None for values in scores.values()]
        c.execute("""INSERT INTO evaluations(activity_id,jumlah_responden,skor_materi,skor_narasumber,
                     skor_fasilitas,skor_dampak,updated_by) VALUES(?,?,?,?,?,?,?)
                     ON CONFLICT(activity_id) DO UPDATE SET jumlah_responden=excluded.jumlah_responden,
                     skor_materi=excluded.skor_materi,skor_narasumber=excluded.skor_narasumber,
                     skor_fasilitas=excluded.skor_fasilitas,skor_dampak=excluded.skor_dampak,
                     updated_at=CURRENT_TIMESTAMP,updated_by=excluded.updated_by""",
                  (ident,len(rows),*means,None))
        c.execute("INSERT INTO audit(user_id,action,entity,entity_id) VALUES(?,'correct_survey_5_19','activity',?)",
                  (None,ident))
    return result
