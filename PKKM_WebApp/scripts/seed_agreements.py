"""Build a NEW, isolated synthetic database; never run during deployment/startup."""
import argparse,json,os,sys,time,sqlite3,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--database',required=True,help='New test/demo SQLite path, outside /var/data')
 parser.add_argument('--students',type=int,default=6000)
 parser.add_argument('--run-jobs',action='store_true')
 args=parser.parse_args();path=Path(args.database).resolve()
 if path.exists() or str(path).startswith('/var/data/') or not any(word in path.name.lower() for word in ('test','demo','simulasi')):parser.error('Use a NEW test/demo/simulasi database, never a production path.')
 if not 1<=args.students<=10000:parser.error('students must be 1–10000')
 password=os.getenv('AA_DEMO_PASSWORD')
 if not password or len(password)<12:parser.error('Set AA_DEMO_PASSWORD (min 12 characters); only synthetic lab accounts will use it.')
 path.parent.mkdir(parents=True,exist_ok=True)
 os.environ.update(PKKM_DB_PATH=str(path),PKKM_ADMIN_USER='demo-admin',PKKM_ADMIN_PASSWORD=password,AA_WORKER_ENABLED='0',AA_NOTIFICATION_BATCH_DELAY='0')
 import server
 from agreements_core import now,enqueue,audit
 started=time.perf_counter();hashed=server.hash_password(password)
 with server.connect() as c:
  c.execute('BEGIN IMMEDIATE');admin=c.execute("SELECT * FROM users WHERE username='demo-admin'").fetchone()
  template=c.execute('SELECT id FROM aa_templates LIMIT 1').fetchone()['id']
  period=c.execute('INSERT INTO aa_periods(name,template_id,created_by,created_at) VALUES(?,?,?,?)',('SIMULASI 2026/2027',template,admin['id'],now())).lastrowid
  c.execute("INSERT INTO users(username,password_hash,full_name,role) VALUES('demo-manager',?,'Pengelola Simulasi A','asrama')",(hashed,))
  manager=c.execute("SELECT id FROM users WHERE username='demo-manager'").fetchone()['id'];c.execute('INSERT INTO aa_manager_buildings(user_id,gedung,signer) VALUES(?,?,1)',(manager,'Gedung A'))
  operator=c.execute("INSERT INTO users(username,password_hash,full_name,role) VALUES('demo-operator',?,'Operator Simulasi A','asrama')",(hashed,)).lastrowid
  c.execute('INSERT INTO aa_manager_buildings(user_id,gedung,signer) VALUES(?,?,0)',(operator,'Gedung A'))
  # Fixture-only shared hash/password keeps the seeder fast. Never reused for real accounts.
  c.executemany("INSERT INTO users(username,password_hash,full_name,role,dashboard_role) VALUES(?,?,?,'viewer','mahasiswa')",[(f'{990000000000+i}',hashed,f'Penghuni Simulasi {i:04d}') for i in range(1,args.students+1)])
  accounts={r['username']:r['id'] for r in c.execute("SELECT id,username FROM users WHERE dashboard_role='mahasiswa'")}
  rows=[]
  for i in range(1,args.students+1):
   nim=str(990000000000+i);building='Gedung '+chr(65+(i-1)%12)
   rows.append((nim,f'Penghuni Simulasi {i:04d}','Prodi Simulasi '+str((i-1)%6+1),building,'Blok '+str((i-1)%3+1),str(101+(i-1)//48),'2026',accounts[nim],now()))
  c.executemany('INSERT INTO aa_residents(nim,nama,prodi,gedung,blok,kamar,angkatan,user_id,updated_at) VALUES(?,?,?,?,?,?,?,?,?)',rows)
  c.execute('INSERT INTO aa_enrollments(period_id,resident_id) SELECT ?,id FROM aa_residents',(period,))
  audit(c,dict(admin),'synthetic_seed',details={'count':args.students})
 from fastapi.testclient import TestClient
 client=TestClient(server.app);token=client.post('/api/login',json={'username':'demo-admin','password':password}).json()['token'];headers={'Authorization':'Bearer '+token}
 request_start=time.perf_counter();response=client.post(f'/api/asrama-agreements/periods/{period}/publish',headers=headers)
 if response.status_code!=202:raise RuntimeError('Synthetic publish failed: '+response.text)
 publish_request=time.perf_counter()-request_start
 batches=0;queue_start=time.perf_counter()
 if args.run_jobs:
  queue=server.app.state.agreement_queue
  while queue.run_once():batches+=1
 timings=[]
 for _ in range(15):
  start=time.perf_counter();r=client.get('/api/asrama-agreements/letters?size=10',headers=headers);r.raise_for_status();timings.append(time.perf_counter()-start)
 with server.connect() as c:
  counts={r['status']:r['n'] for r in c.execute('SELECT status,count(*) AS n FROM aa_letters GROUP BY status')}
  jobs=[dict(r) for r in c.execute('SELECT kind,state,processed,total FROM aa_jobs')]
  plan=[r['detail'] for r in c.execute("EXPLAIN QUERY PLAN SELECT count(*) FROM aa_letters WHERE gedung='Gedung A' AND period_id=? AND is_current=1 AND status='Terkirim'",(period,))]
 report={'database':str(path),'synthetic_students':args.students,'publish_request_ms':round(publish_request*1000,2),'queue_batches':batches,'queue_seconds':round(time.perf_counter()-queue_start-sum(timings),3),'monitor_p50_ms':round(statistics.median(timings)*1000,2),'monitor_max_ms':round(max(timings)*1000,2),'counts':counts,'jobs':jobs,'query_plan':plan,'elapsed_seconds':round(time.perf_counter()-started,3),'credentials':'Passwords are supplied through AA_DEMO_PASSWORD; do not expose this lab to production.'}
 output=path.with_suffix('.benchmark.json');output.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));client.close()
if __name__=='__main__':main()
