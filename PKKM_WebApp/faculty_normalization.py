"""Correct explicitly recognized study programs misplaced in the faculty field."""
import json
import unicodedata
from pathlib import Path
ALIASES=json.loads(Path(__file__).with_name('faculty_aliases.json').read_text())
def normalize_faculty(value):
    text=str(value or '').strip()
    key=' '.join(unicodedata.normalize('NFKC',text).lower().split())
    return ALIASES.get(key,text)
def correct_legacy_faculties(c):
    c.execute('CREATE TABLE IF NOT EXISTS faculty_correction_history (source_table TEXT, record_id TEXT, original_faculty TEXT, original_prodi TEXT, corrected_faculty TEXT, PRIMARY KEY(source_table,record_id))')
    for table,key in [('students','nim'),('student_directory','record_key')]:
        for row in c.execute(f'SELECT {key},fakultas,prodi FROM {table}').fetchall():
            fixed=normalize_faculty(row['fakultas'])
            if fixed==str(row['fakultas'] or '').strip():continue
            c.execute('INSERT OR IGNORE INTO faculty_correction_history VALUES(?,?,?,?,?)',(table,row[key],row['fakultas'],row['prodi'],fixed))
            c.execute(f'UPDATE {table} SET fakultas=?,prodi=? WHERE {key}=?',(fixed,row['prodi'] or row['fakultas'],row[key]))
