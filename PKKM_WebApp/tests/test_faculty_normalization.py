import sqlite3,unittest
from faculty_normalization import normalize_faculty,correct_legacy_faculties
from dashboard_aggregate import dashboard_stats
class FacultyTests(unittest.TestCase):
 def test_historical_correction_preserves_programs_and_is_idempotent(self):
  c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
  for table,key in [('students','nim'),('student_directory','record_key')]:
   c.execute(f'CREATE TABLE {table}({key} TEXT PRIMARY KEY,fakultas TEXT,prodi TEXT)')
   c.execute(f'INSERT INTO {table} VALUES(?,?,?)',('1','S1 Sistem Informasi',''))
   c.execute(f'INSERT INTO {table} VALUES(?,?,?)',('2','Data Sciences','S1 Sains Data'))
   c.execute(f'INSERT INTO {table} VALUES(?,?,?)',('3','Unit Belum Dipetakan','Prodi Lain'))
  correct_legacy_faculties(c);correct_legacy_faculties(c)
  self.assertEqual(c.execute('SELECT count(*) FROM faculty_correction_history').fetchone()[0],4)
  for table in ('students','student_directory'):
   rows=c.execute(f'SELECT fakultas,prodi FROM {table}').fetchall()
   self.assertEqual(tuple(rows[0]),('Fakultas Rekayasa Industri','S1 Sistem Informasi'))
   self.assertEqual(tuple(rows[1]),('Fakultas Informatika','S1 Sains Data'))
   self.assertEqual(tuple(rows[2]),('Unit Belum Dipetakan','Prodi Lain'))
 def test_chart_merges_misplaced_programs_without_losing_people(self):
  c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
  c.executescript('CREATE TABLE students(nim TEXT,fakultas TEXT);CREATE TABLE activity_participants(activity_id INT,nim TEXT);CREATE TABLE student_directory(record_key TEXT,nim TEXT,fakultas TEXT);CREATE TABLE activity_unidentified_participants(activity_id INT,record_key TEXT);CREATE TABLE survey_responses(activity_id INT,payload TEXT);')
  c.executemany('INSERT INTO students VALUES(?,?)',[('1','S1 Sistem Informasi'),('2','Fakultas Rekayasa Industri'),('3','Sains Data'),('4','Data Sciences')]);c.executemany('INSERT INTO activity_participants VALUES(1,?)',[(str(i),) for i in range(1,5)])
  result=dashboard_stats(c,[1]);self.assertEqual(result['uniqueNim'],4);self.assertEqual(dict(result['faculties']),{'Fakultas Rekayasa Industri':2,'Fakultas Informatika':2})
 def test_explicit_aliases_only(self):
  self.assertEqual(normalize_faculty(' S1 MBTI/EKONOMI DAN BISNIS '),'Fakultas Ekonomi dan Bisnis')
  self.assertEqual(normalize_faculty('Bisnis Digital'),'Fakultas Ekonomi dan Bisnis')
  self.assertEqual(normalize_faculty('Prodi Tidak Dikenal'),'Prodi Tidak Dikenal')
