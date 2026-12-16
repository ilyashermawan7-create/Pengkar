"""Workflow, authorization, queue, PDF and audit tests; temporary databases only."""
import base64,csv,hashlib,io,json,os,sqlite3,sys,tempfile,unittest,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
_boot=tempfile.TemporaryDirectory(prefix='agreement-tests-bootstrap-')
if 'server' not in sys.modules:
 os.environ['PKKM_DB_PATH']=str(Path(_boot.name)/'bootstrap.sqlite3')
 os.environ.pop('PKKM_ADMIN_USER',None);os.environ.pop('PKKM_ADMIN_PASSWORD',None)
import server
from fastapi.testclient import TestClient
from agreements_core import initialize,canonical,digest,valid_content,checklist
P='/api/asrama-agreements';PASSWORD='Synthetic-test-password-2026'
def synthetic_signature(method='draw'):
 from PIL import Image,ImageDraw
 image=Image.new('RGB',(300,100),'white');ImageDraw.Draw(image).line([(12,80),(70,20),(95,75),(155,30),(210,65),(280,15)],fill='black',width=4)
 buffer=io.BytesIO();image.save(buffer,format='PNG')
 return {'method':method,'image':'data:image/png;base64,'+base64.b64encode(buffer.getvalue()).decode()}
class AgreementTests(unittest.TestCase):
 def test_central_assignment_recovery_and_revocation(self):
  from agreements_core import audit
  account=self.user('pengelola.asrama','asrama')
  uid=self.uid('pengelola.asrama')
  ident=self.accept_a()
  self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,202)
  self.assertFalse(self.get('/config',account)['can_sign_manager'])
  self.assertEqual(self.get('/letters',account)['total'],0)
  with server.connect() as c:
   audit(c,{'id':self.uid('admin')},'staff_account_created',details={'user':uid,'username':'pengelola.asrama','stage':'manager'})
  self.assertEqual(self.get('/letters?stage=manager',account)['total'],1)
  self.assertTrue(self.get('/config',account)['can_sign_manager'])
  self.assign('pengelola.asrama',[])
  self.assertEqual(self.get('/letters',account)['total'],0)
  self.assertFalse(self.get('/config',account)['can_sign_manager'])

 def test_admin_all_buildings_manager(self):
  account=self.user('unit.asus','asrama')
  uid=self.uid('unit.asus')
  data={'user_id':uid,'all_buildings':True,'buildings':[],'signing_stage':'manager'}
  self.assertEqual(self.client.put(P+'/managers',headers=account,json=data).status_code,403)
  self.assertEqual(self.client.put(P+'/managers',headers=self.admin,json={**data,'signing_stage':'operator'}).status_code,422)
  self.client.put(P+'/managers',headers=self.admin,json=data).raise_for_status()
  ident=self.accept_a()
  self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,202)
  self.assertEqual(self.get('/config',account)['buildings'],['A','B'])
  self.assertEqual(self.get('/letters?stage=manager',account)['total'],1)
  self.post(f'/letters/{ident}/manager-sign',{'action':'approve'},account,202)
  self.assertEqual(self.get('/letters?stage=operator',self.manager)['total'],1)
  self.assign('unit.asus',[])
  self.assertEqual(self.get('/letters',account)['total'],0)
 def test_initial_resident_accounts(self):
  from openpyxl import load_workbook
  buildings=['GD. SEBELAS (11)','GD ENU (D)','GD FANI (E)','GD LAIN (F)']
  rows=[dict(nim=f'00000000001{i}',nama='=test',prodi='Test',gedung=b,kamar='101') for i,b in enumerate(buildings)]
  self.post('/residents/import',{'period_id':self.period,'rows':rows},self.admin,202)
  self.drain()
  url=P+f'/periods/{self.period}/resident-accounts'
  self.assertEqual(self.client.post(url,headers=self.manager).status_code,403)
  response=self.client.post(url,headers=self.admin)
  self.assertEqual(response.status_code,200)
  sheet=load_workbook(io.BytesIO(response.content)).active
  accounts=list(sheet.values)[1:]
  self.assertEqual([a[0] for a in accounts],[r['nim'] for r in rows[:3]])
  self.assertEqual(sheet['B2'].data_type,'s')
  self.assertEqual(len(set(a[3] for a in accounts)),3)
  self.assertEqual(self.client.post(url,headers=self.admin).status_code,409)
  credentials=dict(username=accounts[0][0],password=accounts[0][3])
  def login(**extra):
   return self.client.post('/api/login',json={**credentials,**extra})
  self.assertEqual(login().json(),{'must_change_password':True})
  self.assertEqual(login(new_password=credentials['password']).status_code,400)
  self.assertEqual(login(new_password='short').status_code,400)
  self.assertIn('token',login(new_password=PASSWORD).json())
  self.assertEqual(login().status_code,401)
  self.assertIn('token',login(password=PASSWORD).json())
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='agreements-unit-');self.old_db=server.DB
  self.old_env={k:os.environ.get(k) for k in ('AA_STORAGE_DIR','AA_NOTIFICATION_BATCH_DELAY')}
  with server.connect() as c:
   schema=[r['sql'] for r in c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND sql IS NOT NULL")]
   extra=[r['sql'] for r in c.execute("SELECT sql FROM sqlite_master WHERE type IN ('index','trigger') AND sql IS NOT NULL")]
  server.DB=Path(self.temp.name)/'db.sqlite3';os.environ['AA_STORAGE_DIR']=str(Path(self.temp.name)/'storage');os.environ['AA_NOTIFICATION_BATCH_DELAY']='0'
  with server.connect() as c:c.executescript(';\n'.join(schema+extra)+';')
  initialize(server.connect);self.client=TestClient(server.app);self.queue=server.app.state.agreement_queue
  self.admin=self.user('admin','admin');self.manager=self.user('manager-a','asrama');self.other=self.user('manager-b','asrama')
  self.a=self.user('000000000001','mahasiswa');self.b=self.user('000000000002','mahasiswa');self.viewer=self.user('reader','viewer')
  self.template=self.get('/templates',self.admin)['items'][0]
  self.period=self.post('/periods',{'name':'Periode Simulasi 2026','template_id':self.template['id']},self.admin,201)['id']
  self.post('/residents/import',{'period_id':self.period,'rows':[{'nim':'000000000001','nama':'Mahasiswa Simulasi A','prodi':'Prodi Simulasi','gedung':'A','blok':'A1','kamar':'101','angkatan':'2026'},{'nim':'000000000002','nama':'Mahasiswa Simulasi B','prodi':'Prodi Simulasi','gedung':'B','blok':'B1','kamar':'201','angkatan':'2026'}]},self.admin,202);self.drain()
  self.assign('manager-a',['A']);self.assign('manager-b',['B'])
 def test_activation_monitoring_counts_scope_filters_and_student_denial(self):
  result=self.get(f'/activation-monitoring?period_id={self.period}',self.admin)
  self.assertEqual(result['summary'],{'total':2,'activated':2,'pending':0,'percent':100.0})
  scoped=self.get(f'/activation-monitoring?period_id={self.period}',self.manager)
  self.assertEqual(scoped['summary']['total'],1);self.assertEqual(scoped['items'][0]['gedung'],'A')
  uid=self.uid('000000000002')
  with server.connect() as c:c.execute('UPDATE users SET active=0 WHERE id=?',(uid,))
  pending=self.get(f'/activation-monitoring?period_id={self.period}&status=pending',self.admin)
  self.assertEqual(pending['summary'],{'total':2,'activated':1,'pending':1,'percent':50.0})
  self.assertEqual(pending['total'],1);self.assertEqual(pending['items'][0]['nim'],'000000000002')
  self.assertNotIn('password',str(pending));self.assertNotIn('token',str(pending))
  empty=self.get(f'/activation-monitoring?period_id={self.period}&search=tidakada',self.admin)
  self.assertEqual(empty['summary']['percent'],0)
  self.assertEqual(self.client.get(P+f'/activation-monitoring?period_id={self.period}',headers=self.a).status_code,403)
  self.assertEqual(self.client.get(P+f'/activation-monitoring?period_id={self.period}',headers=self.viewer).status_code,403)
 def test_sr_activation_monitoring_unique_accounts_building_scope_and_filters(self):
  self.user('sr-simulasi-a','asrama');self.user('sr-simulasi-b','asrama')
  aid=self.uid('sr-simulasi-a');bid=self.uid('sr-simulasi-b')
  with server.connect() as c:
   c.executemany('INSERT INTO aa_manager_buildings(user_id,gedung,signer) VALUES(?,?,2)',[(aid,'A'),(aid,'B'),(bid,'B')])
   c.execute('UPDATE users SET active=0 WHERE id=?',(bid,))
  result=self.get('/sr-activation-monitoring',self.admin)
  self.assertEqual(result['summary'],{'total':2,'activated':1,'pending':1,'percent':50.0})
  self.assertEqual(result['total'],2)
  scoped=self.get('/sr-activation-monitoring',self.manager)
  self.assertEqual(scoped['summary']['total'],1);self.assertEqual(scoped['buildings'],['A'])
  self.assertEqual(scoped['items'][0]['gedung'],'A')
  self.assertEqual(self.get('/sr-activation-monitoring?gedung=B',self.manager)['total'],0)
  pending=self.get('/sr-activation-monitoring?status=pending&gedung=B',self.admin)
  self.assertEqual(pending['total'],1);self.assertEqual(pending['items'][0]['username'],'sr-simulasi-b')
  self.assertEqual(self.get('/sr-activation-monitoring?search=sr-simulasi-a',self.admin)['total'],1)
  self.assertEqual(self.client.get(P+'/sr-activation-monitoring',headers=self.a).status_code,403)
  self.assertEqual(self.client.get(P+'/sr-activation-monitoring',headers=self.viewer).status_code,403)
  for item in result['items']:self.assertEqual(set(item),{'username','nama','nim','gedung','activated'})
 def test_letter_completion_filter_tracks_submit_not_reading_and_preserves_scope(self):
  ident=self.accept_a()
  other=self.own(self.b)['id'];self.post(f'/letters/{other}/open',None,self.b)
  filled=self.get('/letters?completion=filled',self.admin)
  self.assertEqual(filled['total'],1);self.assertEqual(filled['items'][0]['id'],ident)
  self.assertEqual(filled['summary']['student_approved'],1)
  unfilled=self.get('/letters?completion=unfilled',self.admin)
  self.assertEqual(unfilled['total'],1);self.assertEqual(unfilled['items'][0]['id'],other)
  self.assertEqual(unfilled['items'][0]['status'],'Dibaca')
  self.assertEqual(self.get('/letters?completion=filled',self.other)['total'],0)
  self.assertEqual(self.get('/letters',self.admin)['total'],2)
  self.assertEqual(self.client.get(P+'/letters?completion=invalid',headers=self.admin).status_code,422)
 def test_requested_account_filter_access(self):
  self.accept_a()
  for name in ('OP_Asrama','OP_Asrama1'):
   headers=self.user(name,'asrama')
   if name=='OP_Asrama':self.assign(name,['A'])
   self.assertTrue(self.get('/config',headers)['can_filter_letters'])
   self.assertEqual(set(self.get('/config',headers)['buildings']),{'A','B'})
   self.assertEqual(self.get('/letters?gedung=A&completion=filled',headers)['total'],1)
   self.assertEqual(self.get('/letters?gedung=B&completion=unfilled',headers)['total'],1)
   other_letter=self.own(self.b)['id']
   opened=self.post(f'/letters/{other_letter}/open',None,headers)
   self.assertFalse(opened['can_manager_sign'])
   self.post(f'/letters/{other_letter}/manager-sign',{'action':'approve'},headers,404)
  monitor=self.user('OP_PPKPT','viewer')
  with server.connect() as c:c.execute("UPDATE users SET dashboard_role='ppkpt' WHERE username='OP_PPKPT'")
  config=self.get('/config',monitor)
  self.assertTrue(config['can_filter_letters']);self.assertTrue(config['read_only'])
  self.assertFalse(config['can_operate'])
  self.assertEqual(self.get('/letters?gedung=A&completion=filled',monitor)['total'],1)
  self.assertEqual(self.get('/letters?gedung=B&completion=unfilled',monitor)['total'],1)
  self.assertEqual(self.client.post(P+'/exports',headers=monitor,json={'format':'xlsx','filters':{}}).status_code,403)
  other=self.user('ppkpt-lain','viewer')
  with server.connect() as c:c.execute("UPDATE users SET dashboard_role='ppkpt' WHERE username='ppkpt-lain'")
  self.assertEqual(self.client.get(P+'/config',headers=other).status_code,403)
  self.assertFalse(self.get('/config',self.manager)['can_filter_letters'])
 def test_completion_analysis_totals_scope_and_filter_independence(self):
  self.accept_a()
  result=self.get('/letters?completion=filled&size=1',self.admin)
  self.assertEqual(result['total'],1)
  analysis=result['analysis']
  self.assertEqual((analysis['total'],analysis['filled'],analysis['unfilled'],analysis['percent']),(2,1,1,50.0))
  self.assertEqual({r['gedung']:r['filled'] for r in analysis['buildings']},{'A':1,'B':0})
  scoped=self.get('/letters',self.manager)['analysis']
  self.assertEqual((scoped['total'],scoped['filled'],scoped['unfilled']),(1,1,0))
  filtered=self.get('/letters?gedung=B',self.admin)['analysis']
  self.assertEqual((filtered['total'],filtered['filled'],filtered['unfilled']),(1,0,1))
  empty=self.get('/letters?gedung=absent',self.admin)['analysis']
  self.assertEqual(empty['percent'],0);self.assertEqual(empty['buildings'],[])
  self.assertIsNone(self.get('/letters',self.a)['analysis'])
 def test_manager_handoff_waits_for_current_room_signatures(self):
  unit=self.user('unit-late','asrama')
  self.client.put(P+'/managers',headers=self.admin,json={'user_id':self.uid('unit-late'),'buildings':['A'],'signing_stage':'manager'}).raise_for_status()
  ident=self.accept_a()
  self.post('/exports',{'format':'xlsx','filters':{}},unit,422)
  self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,202)
  self.assertEqual(self.get('/letters',unit)['summary']['total'],1)
  late={'nim':'000000000003','nama':'Baru','prodi':'Simulasi','gedung':'A','blok':'A1','kamar':'101'}
  self.post('/residents/import',{'period_id':self.period,'rows':[late]},self.admin,202)
  self.drain()
  self.assertEqual(self.get('/letters',unit)['total'],0)
  self.assertEqual(self.get('/letters?stage=manager',unit)['total'],0)
  self.post(f'/letters/{ident}/open',None,unit,404)

 def test_central_dorm_manager_sees_named_buildings_and_signs_after_sr(self):
  unit=self.user('pengelola.asrama','asrama');uid=self.uid('pengelola.asrama')
  senior=self.user('sr.named-building','asrama');sid=self.uid('sr.named-building')
  with server.connect() as c:
   c.execute("INSERT INTO aa_manager_buildings(user_id,gedung,signer) VALUES(?,'1',1)",(uid,))
   c.execute("INSERT INTO aa_manager_buildings(user_id,gedung,signer) VALUES(?,'GD. LAAG (1)',2)",(sid,))
   for old,new in [('A','GD. LAAG (1)'),('B','GD. DANA (A)')]:
    c.execute('UPDATE aa_residents SET gedung=? WHERE gedung=?',(new,old))
    c.execute("UPDATE aa_enrollments SET snapshot=json_set(snapshot,'$.gedung',?) WHERE json_extract(snapshot,'$.gedung')=?",(new,old))
  ident=self.accept_a()
  self.assertTrue(self.client.get('/api/dashboard',headers=unit).json()['profile']['isDormManager'])
  self.assertEqual(self.get('/letters',unit)['total'],0)
  self.post(f'/letters/{ident}/open',None,unit,404)
  self.assertEqual(self.get('/letters',senior)['total'],1)
  self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},senior,202)
  self.assertEqual(self.get('/letters',unit)['total'],1)
  self.assertEqual(self.get('/letters',unit)['inbox_counts']['manager'],1)
  self.assertEqual(self.get('/letters?completion=manager_pending',unit)['total'],1)
  self.assertEqual(self.get('/letters?completion=manager_signed',unit)['total'],0)
  self.assertEqual(self.get('/letters?stage=manager',unit)['items'][0]['id'],ident)
  self.assertEqual(self.get('/letters?stage=manager',senior)['total'],0)
  config=self.get('/config',unit)
  self.assertTrue(config['can_sign_manager']);self.assertFalse(config['can_operate'])
  self.assertIn('GD. LAAG (1)',config['buildings'])
  opened=self.post(f'/letters/{ident}/open',None,unit)
  self.assertTrue(opened['can_manager_sign']);self.assertTrue(opened['senior_valid'])
  self.post(f'/letters/{ident}/manager-sign',{'action':'approve'},unit,202)
  self.assertEqual(self.get('/letters?completion=manager_pending',unit)['total'],0)
  self.assertEqual(self.get('/letters?completion=manager_signed',unit)['total'],1)
  self.assertEqual(self.own(self.a)['status'],'Disetujui Pengelola')
  self.assertEqual(self.get('/letters',self.manager)['total'],0)
  with server.connect() as c:
   self.assertEqual(c.execute("SELECT count(*) FROM aa_audit WHERE action='central_dorm_manager_buildings_synced'").fetchone()[0],1)
 def test_bulk_recovery_activates_resets_and_preserves_signed_letters(self):
  ident=self.accept_a()
  before=self.post(f'/letters/{ident}/open',None,self.a)
  rows=[{'nama':'Mahasiswa Simulasi A','nim':'000000000001','gedung':'A','kamar':'101','kendala':'reset password'},
        {'nama':'Mahasiswa Simulasi B','nim':'000000000002','gedung':'B','kamar':'201','kendala':'link kedaluwarsa'},
        {'nama':'Nama Berbeda','nim':'000000000001','gedung':'A','kamar':'101','kendala':'NIM salah'}]
  uid=self.uid('000000000002')
  with server.connect() as c:c.execute('UPDATE users SET active=0 WHERE id=?',(uid,))
  self.post('/account-recovery/preview',{'rows':rows},self.manager,403)
  checked=self.post('/account-recovery/preview',{'rows':rows},self.admin)
  self.assertEqual((checked['ready'],checked['skipped']),(2,1))
  self.assertIn('TTD mahasiswa sudah tersimpan',' '.join(checked['items'][0]['diagnostics']))
  password='Recovery-test-password-2026!'
  job=self.post('/account-recovery',{'rows':rows,'password':password,'preview_hash':checked['preview_hash'],'acknowledged':True},self.admin,202)['job_id']
  with server.connect() as c:
   payload=c.execute('SELECT payload FROM aa_jobs WHERE id=?',(job,)).fetchone()[0]
   self.assertNotIn(password,payload)
  self.drain()
  self.assertEqual(self.client.get(P+'/letters',headers=self.a).status_code,401)
  for name in ('000000000001','000000000002'):
   response=self.client.post('/api/login',json={'username':name,'password':password})
   self.assertEqual(response.status_code,200,response.text)
  after=self.post(f'/letters/{ident}/open',None,self.admin)
  self.assertEqual(before['content_hash'],after['content_hash'])
  self.assertEqual(before['accepted_at'],after['accepted_at'])
  with server.connect() as c:
   payload=c.execute('SELECT payload FROM aa_jobs WHERE id=?',(job,)).fetchone()[0]
   self.assertNotIn('password_hash',payload)
  result=self.client.get(P+f'/jobs/{job}/download',headers=self.admin)
  self.assertEqual(result.status_code,200);self.assertNotIn(password,result.text)
  self.assertEqual(self.client.get(P+f'/jobs/{job}/download',headers=self.other).status_code,404)
 def test_bulk_recovery_blocks_drift(self):
  rows=[{'nama':'Mahasiswa Simulasi A','nim':'000000000001','gedung':'A','kamar':'101'}]
  checked=self.post('/account-recovery/preview',{'rows':rows},self.admin)
  with server.connect() as c:c.execute("UPDATE aa_residents SET kamar='999' WHERE nim='000000000001'")
  self.post('/account-recovery',{'rows':rows,'password':'Recovery-test-password-2026!','preview_hash':checked['preview_hash'],'acknowledged':True},self.admin,409)
 def test_bulk_recovery_creates_missing_account_and_skips_changes_after_queue(self):
  self.post('/residents/import',{'period_id':self.period,'rows':[{'nim':'000000000003','nama':'Simulasi Baru','prodi':'Prodi Simulasi','gedung':'A','kamar':'102'}]},self.admin,202);self.drain()
  rows=[{'nama':'Simulasi Baru','nim':'','gedung':'A','kamar':'102'}, {'nama':'Mahasiswa Simulasi B','nim':'000000000002','gedung':'B','kamar':'201'}]
  checked=self.post('/account-recovery/preview',{'rows':rows},self.admin)
  self.assertEqual(checked['ready'],2)
  password='Recovery-test-password-2026!'
  self.post('/account-recovery',{'rows':rows,'password':password,'preview_hash':checked['preview_hash'],'acknowledged':True},self.admin,202)
  with server.connect() as c:c.execute("UPDATE aa_residents SET kamar='999' WHERE nim='000000000002'")
  self.drain()
  self.assertEqual(self.client.post('/api/login',json={'username':'000000000003','password':password}).status_code,200)
  self.assertEqual(self.client.post('/api/login',json={'username':'000000000002','password':password}).status_code,401)
 def test_requested_asrama_operators_can_manage_resident_accounts_only(self):
  ident=self.accept_a();before=self.post(f'/letters/{ident}/open',None,self.admin)
  uid=self.uid('000000000002')
  with server.connect() as c:c.execute('UPDATE users SET active=0 WHERE id=?',(uid,))
  for name,nim in [('OP_Asrama','000000000001'),('OP_Asrama1','000000000002')]:
   headers=self.user(name,'asrama')
   self.assertTrue(self.get('/config',headers)['can_manage_resident_accounts'])
   residents=self.get(f'/residents?period_id={self.period}',headers)
   self.assertEqual(residents['total'],2)
   target=next(r for r in residents['items'] if r['nim']==nim)
   path=f'/residents/{target["id"]}/account'
   self.post(path,{'password':'Synthetic-student-reset-2026','expected_nim':'incorrect'},headers,409)
   self.post(path,{'password':'Synthetic-student-reset-2026','expected_nim':nim},headers)
   response=self.client.post('/api/login',json={'username':nim,'password':'Synthetic-student-reset-2026'})
   self.assertEqual(response.status_code,200,response.text)
  self.assertEqual(self.client.get(P+'/letters',headers=self.a).status_code,401)
  after=self.post(f'/letters/{ident}/open',None,self.admin)
  self.assertEqual(before['accepted_at'],after['accepted_at']);self.assertEqual(before['content_hash'],after['content_hash'])
  self.assertFalse(self.get('/config',self.manager)['can_manage_resident_accounts'])
  target=self.get(f'/residents?period_id={self.period}',self.admin)['items'][0]
  for headers in (self.manager,self.other,self.viewer):
   self.post(f'/residents/{target["id"]}/account',{'password':'Synthetic-student-reset-2026'},headers,403)
 def tearDown(self):
  self.client.close();server.DB=self.old_db
  for k,v in self.old_env.items():
   if v is None:os.environ.pop(k,None)
   else:os.environ[k]=v
  self.temp.cleanup()
 def uid(self,name):
  with server.connect() as c:return c.execute('SELECT id FROM users WHERE username=?',(name,)).fetchone()['id']
 def user(self,name,role):
  with server.connect() as c:c.execute('INSERT INTO users(username,password_hash,full_name,role,dashboard_role) VALUES(?,?,?,?,?)',(name,server.hash_password(PASSWORD),'Simulasi '+name,'viewer' if role=='mahasiswa' else role,role if role=='mahasiswa' else ''))
  r=self.client.post('/api/login',json={'username':name,'password':PASSWORD});self.assertEqual(r.status_code,200,r.text)
  return {'Authorization':'Bearer '+r.json()['token'],'User-Agent':'Synthetic-Agreement-Test'}
 def post(self,path,data,headers,status=200):
  if (path.endswith('/manager-sign') or path.endswith('/senior-sign') or path.endswith('/review')) and data is not None:
   data={k:v for k,v in data.items() if k!='password'}
   data.setdefault('signature',synthetic_signature())
  if path.endswith('/accept') and data is not None:
   data={k:v for k,v in data.items() if k!='password'}
   if 'signature' not in data:data['signature']=synthetic_signature()
  if path.endswith('/accept') and data is not None and 'points' not in data:
   with server.connect() as c:body=c.execute('SELECT body FROM aa_letters WHERE id=?',(int(path.split('/')[2]),)).fetchone()['body']
   data={**data,'points':[p['id'] for p in checklist(body)]}
  r=self.client.post(P+path,json=data,headers=headers);self.assertEqual(r.status_code,status,r.text);return r.json()
 def get(self,path,headers,status=200):
  r=self.client.get(P+path,headers=headers);self.assertEqual(r.status_code,status,r.text);return r.json()
 def assign(self,username,buildings):
  r=self.client.put(P+'/managers',headers=self.admin,json={'user_id':self.uid(username),'buildings':buildings});self.assertEqual(r.status_code,200,r.text)
 def drain(self):
  for _ in range(200):
   if not self.queue.run_once():break
  with server.connect() as c:bad=c.execute("SELECT id,kind,error FROM aa_jobs WHERE state IN ('failed','queued','running')").fetchall()
  self.assertEqual([dict(r) for r in bad],[])
 def publish(self):
  self.post(f'/periods/{self.period}/publish',None,self.admin,202)
  self.assertEqual(self.get('/letters',self.a)['total'],0);self.drain()
 def own(self,user):return self.get('/letters',user)['items'][0]
 def receipt(self,ident):
  opened=self.post(f'/letters/{ident}/open',None,self.a)
  return self.post(f'/letters/{ident}/reading-complete',{'content_hash':opened['content_hash'],'reached_end':True},self.a)['receipt']
 def accept_a(self):
  self.publish();ident=self.own(self.a)['id'];receipt=self.receipt(ident)
  self.post(f'/letters/{ident}/accept',{'password':PASSWORD,'receipt':receipt,'acknowledged':True},self.a);return ident
 def finalize_a(self):
  ident=self.accept_a();self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,202);self.post(f'/letters/{ident}/manager-sign',{'action':'approve','password':PASSWORD},self.admin,202);self.post(f'/letters/{ident}/review',{'action':'approve','password':PASSWORD},self.manager,202)
  self.assertEqual(self.own(self.a)['status'],'Disetujui Pengelola');self.drain();self.assertEqual(self.own(self.a)['status'],'Selesai');return ident
 def test_final_pdf_and_minimal_qr_verification_with_cached_download(self):
  ident=self.finalize_a()
  with server.connect() as c:row=c.execute('SELECT * FROM aa_letters WHERE id=?',(ident,)).fetchone()
  self.assertTrue(valid_content(row));self.assertEqual(row['content_hash'],row['accepted_hash'])
  response=self.client.get(P+f'/letters/{ident}/pdf',headers=self.a);self.assertEqual(response.status_code,200);self.assertTrue(response.content.startswith(b'%PDF'))
  self.assertEqual(hashlib.sha256(response.content).hexdigest(),row['pdf_hash'])
  from pypdf import PdfReader
  text=' '.join(page.extract_text() for page in PdfReader(io.BytesIO(response.content)).pages)
  text=' '.join(text.split())
  self.assertIn('☑ A.',text);self.assertIn('Bag. Pengembangan Karakter dan Kesejahteraan Mahasiswa Dit. KKA',text)
  path=self.queue.storage()/row['pdf_path'];mtime=path.stat().st_mtime_ns;self.client.get(P+f'/letters/{ident}/pdf',headers=self.a);self.assertEqual(path.stat().st_mtime_ns,mtime)
  public=self.get('/verify/'+row['verification_token'],None);self.assertTrue(public['valid'])
  self.assertEqual(set(public),{'valid','number','period','completed_at','content_sha256','pdf_sha256'})
  for value in (row['nim'],row['nama']):self.assertNotIn(value,str(public))
  page=self.client.get('/asrama/verify/'+row['verification_token']);self.assertEqual(page.status_code,200);self.assertIn('frame-ancestors',page.headers['content-security-policy'])
 def test_student_building_and_legacy_api_isolation(self):
  self.publish();a=self.own(self.a);b=self.own(self.b);self.assertNotEqual(a['id'],b['id'])
  self.assertEqual(self.get('/letters',self.manager)['total'],1);self.assertEqual(self.get('/letters',self.other)['summary']['total'],1)
  for user in (self.a,self.manager):self.post(f'/letters/{b["id"]}/open',None,user,404)
  self.get('/templates',self.manager,403);self.get('/letters',self.viewer,403);self.get('/letters',None,401)
  for path in ('/api/activities','/api/summary','/api/report.csv','/api/users','/api/ppkt/cases'):
   self.assertEqual(self.client.get(path,headers=self.a).status_code,403,path)
  self.assertEqual(self.client.post('/api/dashboard/users',headers=self.a,json={'username':'unauthorized','nama':'Synthetic','email':'','role':'admin','password':PASSWORD}).status_code,403)
  self.assertEqual(self.client.post('/api/dashboard/stats',headers=self.a,json={'activityIds':[]}).status_code,403)
  data=self.client.get('/api/dashboard',headers=self.a).json()
  for key in ('activities','students','surveys','masterStudents','adminList'):self.assertEqual(data[key],[])
 def test_scoped_excel_export_and_access_revocation(self):
  self.publish();job=self.post('/exports',{'format':'xlsx','filters':{}},self.manager,202)['job_id'];self.drain()
  result=self.client.get(P+f'/jobs/{job}/download',headers=self.manager);self.assertEqual(result.status_code,200)
  from openpyxl import load_workbook
  book=load_workbook(io.BytesIO(result.content));rows=list(book.active.values);self.assertEqual(len(rows),2);self.assertIn('000000000001',rows[1]);self.assertNotIn('000000000002',str(rows))
  self.get(f'/jobs/{job}/download',self.other,404);self.assign('manager-a',[]);self.get(f'/jobs/{job}/download',self.manager,403)
 def test_read_receipt_confirmation_rate_limit_and_replay(self):
  self.publish();ident=self.own(self.a)['id']
  self.post(f'/letters/{ident}/accept',{'password':PASSWORD,'receipt':'x'*32,'acknowledged':True},self.a,409)
  receipt=self.receipt(ident)
  self.post(f'/letters/{ident}/reading-complete',{'content_hash':'0'*64,'reached_end':True},self.a,409)
  for _ in range(5):self.post('/residents/reset-all',{'confirmation':'RESET SEMUA DATA PENGHUNI','password':'incorrect'},self.admin,400)
  self.post('/residents/reset-all',{'confirmation':'RESET SEMUA DATA PENGHUNI','password':PASSWORD},self.admin,429)
  with server.connect() as c:
   self.assertEqual(c.execute("SELECT count(*) AS n FROM aa_audit WHERE action='confirmation_failed'").fetchone()['n'],5);c.execute('DELETE FROM aa_limits')
  self.post(f'/letters/{ident}/accept',{'password':PASSWORD,'receipt':receipt,'acknowledged':True},self.a)
  self.post(f'/letters/{ident}/accept',{'password':PASSWORD,'receipt':receipt,'acknowledged':True},self.a,409)
 def test_audit_chain_and_signed_content_immutability(self):
  ident=self.accept_a()
  with server.connect() as c:
   with self.assertRaises(sqlite3.IntegrityError):c.execute('UPDATE aa_letters SET body=? WHERE id=?',('tampered',ident))
   with self.assertRaises(sqlite3.IntegrityError):c.execute('DELETE FROM aa_letters WHERE id=?',(ident,))
   with self.assertRaises(sqlite3.IntegrityError):c.execute("UPDATE aa_audit SET action='tampered'")
   with self.assertRaises(sqlite3.IntegrityError):c.execute('DELETE FROM aa_audit')
   previous=''
   for row in c.execute('SELECT * FROM aa_audit ORDER BY id'):
    values={key:row[key] for key in ('letter_id','actor_id','actor_name','action','at','ip','user_agent','details','previous_hash')};self.assertEqual(row['previous_hash'],previous);self.assertEqual(row['entry_hash'],digest(canonical(values)));previous=row['entry_hash']
   entry=c.execute("SELECT * FROM aa_audit WHERE action='student_accepted'").fetchone();self.assertTrue(entry['ip']);self.assertEqual(entry['user_agent'],'Synthetic-Agreement-Test')
  newbody=self.template['body']+'\nTemplate baru.'
  r=self.client.put(P+'/templates/'+str(self.template['id']),headers=self.admin,json={'title':self.template['title'],'body':newbody});self.assertEqual(r.status_code,200)
  with server.connect() as c:self.assertNotIn('Template baru.',c.execute('SELECT body FROM aa_letters WHERE id=?',(ident,)).fetchone()['body'])
 def test_revision_retains_old_signature_and_notifies_only_correct_student(self):
  ident=self.accept_a();self.post(f'/letters/{ident}/review',{'action':'revision','reason':'Perbaiki lampiran','password':PASSWORD},self.manager,202)
  original=self.post(f'/letters/{ident}/open',None,self.a)
  self.post(f'/letters/{ident}/reissue',{'body':original['body']+'\n\nPerbaikan simulasi.','reason':'Lampiran diperbaiki'},self.admin,202);self.drain()
  current=self.own(self.a);self.assertEqual(current['revision'],2);self.assertEqual(current['status'],'Terkirim')
  with server.connect() as c:
   old=c.execute('SELECT * FROM aa_letters WHERE id=?',(ident,)).fetchone();self.assertTrue(old['accepted_at']);self.assertEqual(old['is_current'],0)
   other=c.execute('SELECT count(*) AS n FROM aa_notifications WHERE letter_id=?',(self.own(self.b)['id'],)).fetchone()['n'];self.assertEqual(other,1)
  self.get(f'/letters/{current["id"]}/pdf',self.a,409)
 def test_queue_resume_zip_and_reminder_idempotency(self):
  self.finalize_a();self.post('/reminders',{},self.manager,422)
  a=self.post('/reminders',{},self.other,202);b=self.post('/reminders',{},self.other,202);self.assertEqual(a['job_id'],b['job_id']);self.drain()
  job=self.post('/exports',{'format':'zip','filters':{}},self.manager,202)['job_id']
  with server.connect() as c:c.execute('UPDATE aa_jobs SET cursor=99999,processed=1 WHERE id=?',(job,))
  exports=self.queue.storage()/'exports';exports.mkdir(exist_ok=True)
  (exports/f'job-{job}.zip').write_bytes(b'incomplete-central-directory-simulation')
  self.drain()
  response=self.client.get(P+f'/jobs/{job}/download',headers=self.manager);self.assertEqual(response.status_code,200)
  with zipfile.ZipFile(io.BytesIO(response.content)) as z:self.assertEqual(len(z.namelist()),1);self.assertTrue(z.read(z.namelist()[0]).startswith(b'%PDF'))
  self.post(f'/periods/{self.period}/publish',None,self.admin,409)
  with server.connect() as c:c.execute("UPDATE aa_jobs SET state='running',lease_until=0 WHERE kind='publish'")
  self.drain();self.assertEqual(self.get('/letters',self.admin)['total'],2)
 def test_pdf_tampering_blocks_download_and_invalidates_public_check(self):
  ident=self.finalize_a()
  with server.connect() as c:row=c.execute('SELECT * FROM aa_letters WHERE id=?',(ident,)).fetchone()
  (self.queue.storage()/row['pdf_path']).write_bytes(b'%PDF-corrupt-test');self.get(f'/letters/{ident}/pdf',self.a,409)
  self.assertFalse(self.get('/verify/'+row['verification_token'],None)['valid'])
 def test_single_use_invitation_and_publish_waits_for_roster_import(self):
  self.post('/residents/import',{'period_id':self.period,'rows':[{'nim':'000000000003','nama':'Penghuni Simulasi C','prodi':'Prodi Simulasi','gedung':'A','kamar':'102'}]},self.admin,202)
  self.post(f'/periods/{self.period}/publish',None,self.admin,409);self.drain()
  job=self.post(f'/periods/{self.period}/invitations',None,self.admin,202)['job_id'];self.drain()
  response=self.client.get(P+f'/jobs/{job}/download',headers=self.admin);self.assertEqual(response.status_code,200)
  rows=list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'))));self.assertEqual(len(rows),1);token=rows[0]['Tautan Aktivasi Pribadi (7 hari)'].rsplit('/',1)[1]
  wrong=self.client.post(P+'/activate',json={'token':token,'nim':'999999999999','password':PASSWORD});self.assertEqual(wrong.status_code,400)
  self.assertEqual(self.client.get('/asrama/aktivasi').status_code,200)
  r=self.client.post(P+'/activate',json={'token':token,'nim':'000000000003','password':PASSWORD});self.assertEqual(r.status_code,200,r.text)
  self.assertEqual(self.client.post(P+'/activate',json={'token':token,'password':PASSWORD}).status_code,400)
  self.get(f'/jobs/{job}/download',self.manager,404);self.publish();self.assertEqual(self.get('/letters',self.admin)['total'],3)
 def test_invalid_roster_placeholders_and_filters(self):
  self.post('/templates',{'title':'Unsafe','body':'isi '*20+'{rahasia}'},self.admin,422)
  self.get('/letters?status=invalid',self.admin,422)
  self.post('/residents/import',{'period_id':self.period,'rows':[{'nim':'invalid','nama':'Simulasi','prodi':'Simulasi','gedung':'A','kamar':'1'}]},self.admin,422)
  r=self.client.put(P+'/managers',headers=self.admin,json={'user_id':self.uid('reader'),'buildings':['A']});self.assertEqual(r.status_code,422)

 def test_student_identity_cannot_be_changed_and_activation_token_is_redacted(self):
  result=self.client.put('/api/profile',headers=self.a,json={'username':'000000000001','nama':'Different identity','email':'','instansi':'','kampus':'Telkom University'})
  self.assertEqual(result.status_code,403)
  import logging
  from agreements_api import ActivationLogRedaction
  token='a'*32
  record=logging.LogRecord('uvicorn.access',logging.INFO,'',0,'%s - "%s %s HTTP/%s" %d',('127.0.0.1','GET','/asrama/activate/'+token,'1.1',200),None)
  ActivationLogRedaction().filter(record)
  self.assertNotIn(token,record.getMessage());self.assertIn('[REDACTED]',record.getMessage())
 def test_failed_import_can_be_cancelled_and_draft_membership_corrected(self):
  job=self.post('/residents/import',{'period_id':self.period,'from_master':True,'rows':[{'nim':'000000000099','gedung':'A','kamar':'999'}]},self.admin,202)['job_id']
  self.queue.run_once()
  self.post(f'/periods/{self.period}/publish',None,self.admin,409)
  self.post(f'/jobs/{job}/cancel',None,self.admin)
  self.post(f'/jobs/{job}/retry',None,self.admin,409)
  resident=self.get(f'/residents?period_id={self.period}',self.admin)['items'][1]
  r=self.client.delete(P+f'/periods/{self.period}/residents/{resident["id"]}',headers=self.admin);self.assertEqual(r.status_code,200)
  self.publish();self.assertEqual(self.get('/letters',self.admin)['total'],1)
  r=self.client.delete(P+f'/periods/{self.period}/residents/{resident["id"]}',headers=self.admin);self.assertEqual(r.status_code,409)
 def test_delegated_operator_cannot_create_student_accounts(self):
  r=self.client.post('/api/dashboard/users',headers=self.admin,json={'username':'delegated','nama':'Operator Simulasi','email':'','role':'operator','password':PASSWORD});self.assertEqual(r.status_code,201)
  login=self.client.post('/api/login',json={'username':'delegated','password':PASSWORD});self.assertEqual(login.status_code,200)
  headers={'Authorization':'Bearer '+login.json()['token']}
  r=self.client.post('/api/dashboard/users',headers=headers,json={'username':'000000000003','nama':'Simulasi','email':'','role':'mahasiswa','password':PASSWORD});self.assertEqual(r.status_code,403)
 def test_account_created_after_roster_links_at_first_student_login(self):
  self.post('/residents/import',{'period_id':self.period,'rows':[{'nim':'000000000003','nama':'Penghuni Simulasi C','prodi':'Prodi Simulasi','gedung':'A','kamar':'102'}]},self.admin,202);self.drain()
  response=self.client.post('/api/dashboard/users',headers=self.admin,json={'username':'000000000003','nama':'Penghuni Simulasi C','email':'','role':'mahasiswa','password':PASSWORD});self.assertEqual(response.status_code,201)
  self.publish()
  response=self.client.post('/api/login',json={'username':'000000000003','password':PASSWORD});self.assertEqual(response.status_code,200)
  own={'Authorization':'Bearer '+response.json()['token']}
  rows=self.get('/letters',own);self.assertEqual(rows['total'],1);self.assertEqual(rows['items'][0]['nim'],'000000000003')
 def test_staff_login_payload_excludes_bulk_student_accounts(self):
  response=self.client.get('/api/dashboard?compact=true',headers=self.admin);self.assertEqual(response.status_code,200)
  rows=response.json()['adminList'];self.assertTrue(rows);self.assertNotIn('mahasiswa',{row['role'] for row in rows})
  self.assertNotIn('000000000001',{row['username'] for row in rows})
 def test_admin_roster_name_correction_does_not_change_signed_letters(self):
  ident=self.finalize_a()
  with server.connect() as c:before=dict(c.execute('SELECT * FROM aa_letters WHERE id=?',(ident,)).fetchone())
  period=self.post('/periods',{'name':'Periode Simulasi Berikutnya','template_id':self.template['id']},self.admin,201)['id']
  self.post('/residents/import',{'period_id':period,'rows':[{'nim':'000000000001','nama':'Nama Simulasi Dikoreksi','prodi':'Prodi Simulasi','gedung':'A','kamar':'101'}]},self.admin,202);self.drain()
  self.assertEqual(self.client.get('/api/me',headers=self.a).json()['full_name'],'Nama Simulasi Dikoreksi')
  with server.connect() as c:after=dict(c.execute('SELECT * FROM aa_letters WHERE id=?',(ident,)).fetchone())
  self.assertEqual(before['accepted_name'],after['accepted_name']);self.assertEqual(before['content_hash'],after['content_hash']);self.assertEqual(before['pdf_hash'],after['pdf_hash']);self.assertTrue(valid_content(after))
 def test_master_import_does_not_create_letters_with_incomplete_identity(self):
  with server.connect() as c:c.execute("INSERT INTO students(nim,nama,prodi,fakultas,kampus) VALUES('000000000099','','','','')")
  job=self.post('/residents/import',{'period_id':self.period,'from_master':True,'rows':[{'nim':'000000000099','gedung':'A','kamar':'999'}]},self.admin,202)['job_id']
  self.queue.run_once()
  with server.connect() as c:self.assertIsNone(c.execute("SELECT 1 FROM aa_residents WHERE nim='000000000099'").fetchone())
  self.post(f'/jobs/{job}/cancel',None,self.admin)
 def test_each_period_uses_its_own_roster_placement_when_published_later(self):
  later=self.post('/periods',{'name':'Semester Berikutnya','template_id':self.template['id']},self.admin,201)['id']
  self.post('/residents/import',{'period_id':later,'rows':[{'nim':'000000000001','nama':'Mahasiswa Simulasi A','prodi':'Prodi Simulasi','gedung':'Gedung Baru','kamar':'909'}]},self.admin,202);self.drain()
  roster=self.get(f'/residents?period_id={self.period}',self.admin)['items'];original=next(r for r in roster if r['nim']=='000000000001')
  self.assertEqual(original['gedung'],'A');self.assertEqual(original['kamar'],'101')
  self.publish();old=self.own(self.a);self.assertEqual(old['gedung'],'A');self.assertEqual(old['kamar'],'101')
  self.post(f'/periods/{later}/publish',None,self.admin,202);self.drain()
  rows=self.get('/letters',self.a)['items'];new=next(r for r in rows if r['period_id']==later)
  self.assertEqual(new['gedung'],'Gedung Baru');self.assertEqual(new['kamar'],'909');self.assertEqual(self.get(f'/letters?period_id={self.period}',self.a)['items'][0]['kamar'],'101')
 def test_private_storage_cannot_be_configured_inside_public_static(self):
  previous=os.environ['AA_STORAGE_DIR']
  try:
   os.environ['AA_STORAGE_DIR']=str(Path(server.__file__).parent/'static'/'not-a-private-directory')
   with self.assertRaises(RuntimeError):self.queue.storage()
  finally:os.environ['AA_STORAGE_DIR']=previous
 def test_master_pull_uses_directory_and_rejects_conflicting_identities(self):
  with server.connect() as c:c.execute("INSERT INTO student_directory(record_key,nim,nama,prodi,fakultas,kampus) VALUES('nim:000000000099','000000000099','Mahasiswa Simulasi Master','Prodi Master','','')")
  self.post('/residents/import',{'period_id':self.period,'from_master':True,'rows':[{'nim':'000000000099','gedung':'A','kamar':'999'}]},self.admin,202);self.drain()
  with server.connect() as c:
   self.assertEqual(c.execute("SELECT nama FROM aa_residents WHERE nim='000000000099'").fetchone()['nama'],'Mahasiswa Simulasi Master')
   c.execute("INSERT INTO students(nim,nama,prodi,fakultas,kampus) VALUES('000000000099','Identitas Berbeda','Prodi Lain','','')")
  job=self.post('/residents/import',{'period_id':self.period,'from_master':True,'rows':[{'nim':'000000000099','gedung':'B','kamar':'111'}]},self.admin,202)['job_id'];self.queue.run_once()
  with server.connect() as c:self.assertEqual(c.execute("SELECT gedung FROM aa_residents WHERE nim='000000000099'").fetchone()['gedung'],'A')
  self.post(f'/jobs/{job}/cancel',None,self.admin)

 def test_room_checklist_and_separate_manager_operator_gate(self):
  self.post('/residents/import',{'period_id':self.period,'rows':[{'nim':'000000000002','nama':'Mahasiswa Simulasi B','prodi':'Prodi Simulasi','gedung':'A','blok':'A1','kamar':'101','angkatan':'2026'}]},self.admin,202);self.drain()
  ident=self.accept_a()
  opened=self.post(f'/letters/{ident}/open',None,self.a)
  self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,409)
  self.assertEqual([r['signed'] for r in opened['roommates']],[True,False])
  self.assertEqual(set(opened['roommates'][0]),{'nama','signed','accepted_at'})
  self.post(f'/letters/{ident}/review',{'action':'approve','password':PASSWORD},self.manager,409)
  self.post(f'/letters/{ident}/manager-sign',{'action':'approve','password':PASSWORD},self.admin,409)
  other=self.own(self.b)['id'];letter=self.post(f'/letters/{other}/open',None,self.b)
  receipt=self.post(f'/letters/{other}/reading-complete',{'content_hash':letter['content_hash'],'reached_end':True},self.b)['receipt']
  self.post(f'/letters/{other}/accept',{'password':PASSWORD,'receipt':receipt,'acknowledged':True,'points':[]},self.b,422)
  self.post(f'/letters/{other}/accept',{'password':PASSWORD,'receipt':receipt,'acknowledged':True,'points':[p['id'] for p in letter['points']]},self.b)
  self.post(f'/letters/{ident}/manager-sign',{'action':'approve','password':PASSWORD},self.manager,403)
  self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,202)
  signer=self.user('signed-manager','asrama')
  response=self.client.put(P+'/managers',headers=self.admin,json={'user_id':self.uid('signed-manager'),'buildings':['A'],'signer':True});self.assertEqual(response.status_code,200)
  self.post(f'/letters/{ident}/manager-sign',{'action':'approve','password':PASSWORD},signer,202)
  self.post(f'/letters/{ident}/review',{'action':'approve','password':PASSWORD},signer,403)
  self.post(f'/letters/{ident}/review',{'action':'approve','password':PASSWORD},self.manager,202);self.drain()
  self.assertEqual(self.own(self.a)['status'],'Selesai')
  with server.connect() as c:
   row=c.execute('SELECT * FROM aa_letters WHERE id=?',(ident,)).fetchone();self.assertNotEqual(row['operator_by'],row['manager_by'])

 def test_period_activity_scope_and_late_residents_invalidate_manager_signature(self):
  ident=self.accept_a();self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,202);self.post(f'/letters/{ident}/manager-sign',{'action':'approve','password':PASSWORD},self.admin,202)
  response=self.client.put(P+f'/periods/{self.period}/activity',headers=self.manager,json={'active':False});self.assertEqual(response.status_code,200)
  self.post(f'/letters/{ident}/review',{'action':'approve','password':PASSWORD},self.manager,409)
  b=self.own(self.b)['id'];self.assertTrue(self.post(f'/letters/{b}/open',None,self.b)['period_active'])
  self.assertFalse(self.post(f'/letters/{ident}/open',None,self.a)['period_active'])
  late={'nim':'000000000003','nama':'Penghuni Baru','prodi':'Prodi Simulasi','gedung':'A','blok':'A1','kamar':'101','angkatan':'2026'}
  self.post('/residents/import',{'period_id':self.period,'rows':[late]},self.manager,409)
  self.client.put(P+f'/periods/{self.period}/activity',headers=self.manager,json={'active':True}).raise_for_status()
  self.post('/residents/import',{'period_id':self.period,'rows':[{**late,'gedung':'B'}]},self.manager,403)
  self.post('/residents/import',{'period_id':self.period,'rows':[late]},self.manager,202);self.drain()
  opened=self.post(f'/letters/{ident}/open',None,self.a);self.assertFalse(opened['manager_valid']);self.assertFalse(opened['room_ready']);self.assertEqual(len(opened['roommates']),2)
  self.post(f'/letters/{ident}/review',{'action':'approve','password':PASSWORD},self.manager,409)
  self.assertEqual(self.get(f'/residents?period_id={self.period}',self.manager)['total'],2)
  result=self.post('/residents/import',{'period_id':self.period,'rows':[late]},self.manager);self.assertEqual(result['skipped'],1);self.assertEqual(result['queued'],0)

 def test_pdf_preview_is_private_queued_and_does_not_finalize(self):
  self.publish();ident=self.own(self.a)['id']
  job=self.post(f'/letters/{ident}/preview',None,self.a,202)['job_id']
  self.get(f'/letters/{ident}/preview/{job}',self.a,202);self.drain()
  result=self.client.get(P+f'/letters/{ident}/preview/{job}',headers=self.a)
  self.assertEqual(result.status_code,200);self.assertTrue(result.content.startswith(b'%PDF'))
  self.get(f'/letters/{ident}/preview/{job}',self.b,404)
  from pypdf import PdfReader
  text=' '.join(page.extract_text() for page in PdfReader(io.BytesIO(result.content)).pages)
  self.assertIn('PRATINJAU',text);self.assertIn('Mengetahui',text)
  with server.connect() as c:
   row=c.execute('SELECT * FROM aa_letters WHERE id=?',(ident,)).fetchone();self.assertIsNone(row['pdf_path']);self.assertIsNone(row['verification_token'])

 def test_short_commitments_are_required_points(self):
  points=checklist('C. Komitmen\n\nTidak merokok.\n\nMenjaga kebersihan.')
  self.assertEqual([p['text'] for p in points],['Tidak merokok.','Menjaga kebersihan.'])

 def test_legacy_pending_pdf_requires_new_operator_approval(self):
  from agreements_core import enqueue,now
  ident=self.accept_a()
  with server.connect() as c:
   c.execute("UPDATE aa_letters SET status='Disetujui Pengelola',manager_at=?,manager_by=?,manager_name='Pengelola Lama' WHERE id=?",(now(),self.uid('manager-a'),ident))
   old=enqueue(c,'pdf',{'letter_id':ident},self.uid('manager-a'),1,dedupe='pdf:'+str(ident))
  initialize(server.connect)
  with server.connect() as c:
   job=c.execute('SELECT * FROM aa_jobs WHERE id=?',(old,)).fetchone();self.assertEqual(job['state'],'cancelled');self.assertIsNone(job['dedupe_key'])
   letter=c.execute('SELECT * FROM aa_letters WHERE id=?',(ident,)).fetchone();self.assertTrue(letter['accepted_at']);self.assertTrue(valid_content(letter))
  self.post(f'/letters/{ident}/review',{'action':'approve','password':PASSWORD},self.manager,409)
  self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,202)
  self.post(f'/letters/{ident}/manager-sign',{'action':'approve','password':PASSWORD},self.admin,202)
  new=self.post(f'/letters/{ident}/review',{'action':'approve','password':PASSWORD},self.manager,202)['job_id'];self.assertNotEqual(new,old)
  self.drain();self.assertEqual(self.own(self.a)['status'],'Selesai')

 def test_repeat_import_skips_existing_and_queues_only_new_residents(self):
  self.publish()
  original={'nim':'000000000001','nama':'Mahasiswa Simulasi A','prodi':'Prodi Simulasi','gedung':'A','blok':'A1','kamar':'101','angkatan':'2026'}
  late={**original,'nim':'000000000003','nama':'Penghuni Baru','kamar':'102'}
  first=self.post('/residents/import',{'period_id':self.period,'rows':[original,late]},self.manager,202)
  self.assertEqual(first['skipped'],1);self.assertEqual(first['queued'],1);self.drain()
  result=self.post('/residents/import',{'period_id':self.period,'rows':[original,late]},self.manager)
  self.assertEqual(result['queued'],0);self.assertEqual(result['skipped'],2)
  self.assertEqual(self.get('/letters',self.manager)['total'],2)
  self.post('/residents/import',{'period_id':self.period,'rows':[{**original,'kamar':'999'}]},self.manager,409)

 def test_operator_can_correct_unpublished_roster_and_concurrent_retry_is_idempotent(self):
  row={'nim':'000000000001','nama':'Nama Diperbaiki','prodi':'Prodi Simulasi','gedung':'A','blok':'A1','kamar':'101','angkatan':'2026'}
  self.post('/residents/import',{'period_id':self.period,'rows':[row]},self.manager,202);self.drain()
  self.assertEqual(self.get(f'/residents?period_id={self.period}',self.manager)['items'][0]['nama'],'Nama Diperbaiki')
  self.publish()
  late={**row,'nim':'000000000003','nama':'Penghuni Baru','kamar':'103'}
  self.post('/residents/import',{'period_id':self.period,'rows':[late]},self.manager,202)
  self.post('/residents/import',{'period_id':self.period,'rows':[late]},self.manager,202)
  self.drain()
  self.assertEqual(self.get('/letters',self.manager)['total'],2)

 def test_template_checklist_has_six_sections_and_identity_follows_approval_order(self):
  self.post('/residents/import',{'period_id':self.period,'rows':[{'nim':'000000000002','nama':'Mahasiswa Simulasi B','prodi':'Prodi Simulasi','gedung':'A','blok':'A1','kamar':'101','angkatan':'2026'}]},self.admin,202);self.drain();self.publish()
  aid=self.own(self.a)['id'];bid=self.own(self.b)['id']
  opened=self.post(f'/letters/{bid}/open',None,self.b)
  self.assertEqual([p['letter'] for p in opened['points']],list('ABCDEF'));self.assertEqual(opened['approved_residents'],[])
  receipt=self.post(f'/letters/{bid}/reading-complete',{'content_hash':opened['content_hash'],'reached_end':True},self.b)['receipt']
  self.post(f'/letters/{bid}/accept',{'receipt':receipt,'password':PASSWORD,'acknowledged':True,'points':[p['id'] for p in opened['points']][1:]},self.b,422)
  self.post(f'/letters/{bid}/accept',{'receipt':receipt,'password':PASSWORD,'acknowledged':True,'points':[p['id'] for p in opened['points']]},self.b)
  first=self.post(f'/letters/{aid}/open',None,self.a)
  self.assertEqual([r['nim'] for r in first['approved_residents']],['000000000002']);self.assertEqual(first['approved_residents'][0]['prodi'],'Prodi Simulasi')
  receipt=self.receipt(aid);self.post(f'/letters/{aid}/accept',{'receipt':receipt,'password':PASSWORD,'acknowledged':True},self.a)
  both=self.post(f'/letters/{aid}/open',None,self.a)
  self.assertEqual([r['nim'] for r in both['approved_residents']],['000000000002','000000000001'])
  self.assertEqual(first['content_hash'],both['content_hash'])
  job=self.post(f'/letters/{aid}/preview',None,self.a,202)['job_id'];self.drain()
  response=self.client.get(P+f'/letters/{aid}/preview/{job}',headers=self.a)
  from pypdf import PdfReader
  text=' '.join(p.extract_text() for p in PdfReader(io.BytesIO(response.content)).pages)
  section=text[text.index('A. Identitas Para Penghuni'):text.index('B. Pernyataan')]
  self.assertLess(section.index('Mahasiswa Simulasi B'),section.index('Mahasiswa Simulasi A'))

 def test_final_section_a_preserves_approved_roster_after_late_resident_signs(self):
  ident=self.finalize_a()
  before=self.post(f'/letters/{ident}/open',None,self.a)
  row={'nim':'000000000003','nama':'Penghuni Baru','prodi':'Prodi Simulasi','gedung':'A','blok':'A1','kamar':'101','angkatan':'2026'}
  self.post('/residents/import',{'period_id':self.period,'rows':[row]},self.manager,202);self.drain();third=self.user(row['nim'],'mahasiswa')
  letter=self.own(third);opened=self.post(f"/letters/{letter['id']}/open",None,third)
  receipt=self.post(f"/letters/{letter['id']}/reading-complete",{'content_hash':opened['content_hash'],'reached_end':True},third)['receipt']
  self.post(f"/letters/{letter['id']}/accept",{'receipt':receipt,'password':PASSWORD,'acknowledged':True},third)
  after=self.post(f'/letters/{ident}/open',None,self.a)
  self.assertEqual(before['approved_residents'],after['approved_residents']);self.assertEqual(len(after['approved_residents']),1)

 def test_student_signature_required_blank_rejected_and_evidence_immutable(self):
  self.publish();ident=self.own(self.a)['id'];receipt=self.receipt(ident)
  payload={'receipt':receipt,'acknowledged':True}
  with server.connect() as c:payload['points']=[p['id'] for p in checklist(c.execute('SELECT body FROM aa_letters WHERE id=?',(ident,)).fetchone()['body'])]
  self.assertEqual(self.client.post(P+f'/letters/{ident}/accept',headers=self.a,json=payload).status_code,422)
  from PIL import Image
  blank=io.BytesIO();Image.new('RGB',(300,100),'white').save(blank,format='PNG')
  payload['signature']={'method':'upload','image':'data:image/png;base64,'+base64.b64encode(blank.getvalue()).decode()}
  self.assertEqual(self.client.post(P+f'/letters/{ident}/accept',headers=self.a,json=payload).status_code,422)
  payload['signature']=synthetic_signature('upload')
  response=self.client.post(P+f'/letters/{ident}/accept',headers=self.a,json=payload);self.assertEqual(response.status_code,200,response.text)
  image=self.client.get(P+f'/letters/{ident}/signature',headers=self.a);self.assertEqual(image.status_code,200);self.assertTrue(image.content.startswith(b'\x89PNG'))
  self.assertEqual(self.client.get(P+f'/letters/{ident}/signature',headers=self.b).status_code,404)
  with server.connect() as c:
   signature=c.execute('SELECT * FROM aa_signatures WHERE letter_id=?',(ident,)).fetchone();self.assertEqual(signature['sha256'],hashlib.sha256(image.content).hexdigest())
   self.assertEqual(signature['method'],'upload')
   with self.assertRaises(sqlite3.IntegrityError):c.execute('DELETE FROM aa_signatures WHERE letter_id=?',(ident,))
   with self.assertRaises(sqlite3.IntegrityError):c.execute("UPDATE aa_signatures SET sha256='bad' WHERE letter_id=?",(ident,))
  self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,202)
  self.post(f'/letters/{ident}/manager-sign',{'action':'approve','password':PASSWORD},self.admin,202)
  self.post(f'/letters/{ident}/review',{'action':'approve','password':PASSWORD},self.manager,202);self.drain()
  pdf=self.client.get(P+f'/letters/{ident}/pdf',headers=self.a)
  from pypdf import PdfReader
  reader=PdfReader(io.BytesIO(pdf.content));self.assertGreaterEqual(sum(len(list(page.images)) for page in reader.pages),3)

 def test_reset_all_archives_signed_and_unsigned_data_without_deleting_accounts(self):
  ident=self.finalize_a()
  with server.connect() as c:
   before=dict(c.execute('SELECT * FROM aa_letters WHERE id=?',(ident,)).fetchone());accounts=c.execute('SELECT count(*) AS n FROM users').fetchone()['n']
  payload={'confirmation':'RESET SEMUA DATA PENGHUNI','password':PASSWORD}
  self.post('/residents/reset-all',payload,self.a,403);self.post('/residents/reset-all',payload,self.manager,403)
  self.post('/residents/reset-all',{**payload,'confirmation':'wrong'},self.admin,422)
  result=self.post('/residents/reset-all',payload,self.admin);self.assertEqual(result['reset_count'],2)
  self.assertEqual(self.get('/letters',self.admin)['total'],0);self.assertEqual(self.get('/config',self.admin)['periods'],[])
  self.assertEqual(self.get('/notifications',self.a)['items'],[])
  self.assertEqual(self.get(f'/residents?period_id={self.period}',self.admin)['total'],0)
  with server.connect() as c:
   after=dict(c.execute('SELECT * FROM aa_letters WHERE id=?',(ident,)).fetchone());self.assertEqual(before,after);self.assertEqual(c.execute('SELECT count(*) AS n FROM users').fetchone()['n'],accounts)
  self.assertTrue(self.get('/verify/'+before['verification_token'],None)['valid'])
  response=self.client.put(P+f'/periods/{self.period}/activity',headers=self.admin,json={'active':True});self.assertEqual(response.status_code,404)
  fresh=self.post('/periods',{'name':'Periode Uji Ulang','template_id':self.template['id']},self.admin,201)['id']
  self.post('/residents/import',{'period_id':fresh,'rows':[{'nim':'000000000001','nama':'Penghuni Uji Ulang','prodi':'Prodi','gedung':'A','kamar':'101'}]},self.admin,202);self.drain()
  self.assertEqual(self.get(f'/residents?period_id={fresh}',self.admin)['total'],1)

 def test_reset_blocks_running_jobs_and_drafting_stage_filters_unsigned_only(self):
  self.publish();self.assertEqual(self.get('/letters?stage=drafting',self.admin)['total'],2)
  ident=self.own(self.a)['id'];receipt=self.receipt(ident);self.post(f'/letters/{ident}/accept',{'receipt':receipt,'acknowledged':True},self.a)
  self.assertEqual(self.get('/letters?stage=drafting',self.admin)['total'],1)
  self.post('/exports',{'format':'xlsx','filters':{}},self.admin,202)
  self.post('/residents/reset-all',{'confirmation':'RESET SEMUA DATA PENGHUNI','password':PASSWORD},self.admin,409)

 def test_collective_staff_signatures_check_permissions_and_generate_pdfs(self):
  ident=self.accept_a()
  self.post(f'/letters/{ident}/manager-sign',{'action':'approve'},self.admin,409)
  self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,202)
  payload={'stage':'manager','filters':{'period_id':self.period},'signature':synthetic_signature(),'acknowledged':True}
  self.post('/signing/collective',payload,self.a,403)
  self.post('/signing/collective',payload,self.other,409)
  first=self.post('/signing/collective',payload,self.admin,202)['job_id'];self.drain()
  self.assertEqual(self.own(self.a)['status'],'Disetujui Pengelola')
  with server.connect() as c:
   evidence=c.execute('SELECT * FROM aa_staff_signatures WHERE letter_id=? AND stage="manager"',(ident,)).fetchone();self.assertEqual(evidence['stage'],'manager')
   self.assertEqual(c.execute('SELECT outcome FROM aa_signing_results WHERE job_id=?',(first,)).fetchone()['outcome'],'signed')
  final=self.post('/signing/collective',{**payload,'stage':'operator'},self.manager,202)['job_id'];self.drain()
  self.assertEqual(self.own(self.a)['status'],'Selesai')
  with server.connect() as c:
   self.assertEqual(c.execute('SELECT outcome FROM aa_signing_results WHERE job_id=?',(final,)).fetchone()['outcome'],'signed')
   self.assertEqual(c.execute('SELECT count(*) AS n FROM aa_staff_signatures WHERE letter_id=?',(ident,)).fetchone()['n'],3)
   with self.assertRaises(sqlite3.IntegrityError):c.execute('DELETE FROM aa_staff_signatures WHERE letter_id=?',(ident,))
  response=self.client.get(P+f'/letters/{ident}/pdf',headers=self.a)
  from pypdf import PdfReader
  reader=PdfReader(io.BytesIO(response.content))
  from pypdf.generic import ContentStream
  draws=sum(1 for args,op in ContentStream(reader.pages[-1].get_contents(),reader).operations if op==b'Do')
  self.assertGreaterEqual(draws,4)

 def test_collective_job_skips_if_permissions_or_room_roster_change(self):
  ident=self.accept_a()
  self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,202)
  signer=self.user('bulk-manager','asrama')
  self.client.put(P+'/managers',headers=self.admin,json={'user_id':self.uid('bulk-manager'),'buildings':['A'],'signer':True}).raise_for_status()
  job=self.post('/signing/collective',{'stage':'manager','filters':{'period_id':self.period},'signature':synthetic_signature(),'acknowledged':True},signer,202)['job_id']
  self.assign('bulk-manager',[]);self.drain()
  self.assertEqual(self.own(self.a)['status'],'Disetujui Mahasiswa')
  with server.connect() as c:
   self.assertEqual(c.execute('SELECT outcome FROM aa_signing_results WHERE job_id=?',(job,)).fetchone()['outcome'],'skipped')

 def test_collective_batch_records_partial_success_when_room_not_complete(self):
  self.publish()
  for owner in (self.a,self.b):
   ident=self.own(owner)['id'];opened=self.post(f'/letters/{ident}/open',None,owner)
   receipt=self.post(f'/letters/{ident}/reading-complete',{'content_hash':opened['content_hash'],'reached_end':True},owner)['receipt']
   self.post(f'/letters/{ident}/accept',{'receipt':receipt,'acknowledged':True},owner)
   self.post(f'/letters/{ident}/senior-sign',{'action':'approve'},self.admin,202)
  self.post('/residents/import',{'period_id':self.period,'rows':[{'nim':'000000000003','nama':'Penghuni Baru','prodi':'Prodi','gedung':'B','blok':'B1','kamar':'201'}]},self.admin,202);self.drain()
  job=self.post('/signing/collective',{'stage':'manager','filters':{'period_id':self.period},'signature':synthetic_signature(),'acknowledged':True},self.admin,202)['job_id'];self.drain()
  self.assertEqual(self.own(self.a)['status'],'Disetujui Pengelola');self.assertEqual(self.own(self.b)['status'],'Disetujui Mahasiswa')
  details=next(item for item in self.get('/jobs',self.admin)['items'] if item['id']==job)
  self.assertEqual(details['signing_results'],{'signed':1,'skipped':1});self.assertTrue(details['skipped_details'])

 def test_senior_resident_signature_assignment_gate_and_pdf_labels(self):
  ident=self.accept_a();sr=self.user('senior-a','asrama')
  self.client.put(P+'/managers',headers=self.admin,json={'user_id':self.uid('senior-a'),'buildings':['A'],'signing_stage':'senior'}).raise_for_status()
  self.post(f'/letters/{ident}/manager-sign',{'action':'approve','signature':synthetic_signature()},self.admin,409)
  self.assertEqual(self.get('/letters?stage=manager',self.admin)['total'],0)
  self.post(f'/letters/{ident}/review',{'action':'approve','signature':synthetic_signature()},self.manager,409)
  self.post(f'/letters/{ident}/senior-sign',{'action':'approve','signature':synthetic_signature()},self.manager,403)
  job=self.post('/signing/collective',{'stage':'senior','filters':{'period_id':self.period},'signature':synthetic_signature(),'acknowledged':True},sr,202)['job_id'];self.drain()
  opened=self.post(f'/letters/{ident}/open',None,self.a);self.assertTrue(opened['senior_required']);self.assertTrue(opened['senior_valid'])
  self.assertEqual(self.get('/letters?stage=manager',self.admin)['total'],1)
  self.assertEqual(self.get('/letters?stage=operator',self.manager)['total'],0)
  self.post('/signing/collective',{'stage':'manager','filters':{'period_id':self.period},'signature':synthetic_signature(),'acknowledged':True},self.admin,202)
  self.drain()
  self.assertEqual(self.get('/letters?stage=manager',self.admin)['total'],0)
  self.assertEqual(self.get('/letters?stage=operator',self.other)['total'],0)
  self.assertEqual(self.get('/letters?stage=operator',self.manager)['items'][0]['id'],ident)
  self.assertFalse(self.own(self.a)['pdf_ready'])
  self.post(f'/letters/{ident}/review',{'action':'approve','signature':synthetic_signature()},self.manager,202);self.drain()
  self.assertEqual(self.get('/letters?stage=operator',self.manager)['total'],0)
  from pypdf import PdfReader
  response=self.client.get(P+f'/letters/{ident}/pdf',headers=self.a);reader=PdfReader(io.BytesIO(response.content));text=' '.join(page.extract_text() for page in reader.pages)
  text=' '.join(text.split())
  self.assertIn('Senior Resident Gedung A',text);self.assertIn('Bag. Pengelolaan Asrama Dit. ASUS',text)
  self.assertIn('Bag. Pengembangan Karakter dan Kesejahteraan Mahasiswa Dit. KKA',text);self.assertNotIn('Mengetahui dan Mengesahkan',text)

 def test_provision_109_staff_accounts_private_credentials_and_duplicate_safety(self):
  payload={'buildings':[str(i) for i in range(1,19)],'per_building':6,'acknowledged':True}
  self.post('/staff-accounts/provision',payload,self.manager,403);self.post('/staff-accounts/provision',payload,self.a,403)
  self.post('/staff-accounts/provision',{**payload,'buildings':['1']*18},self.admin,422)
  job=self.post('/staff-accounts/provision',payload,self.admin,202);self.assertEqual(job['total'],109)
  self.assertEqual(self.post('/staff-accounts/provision',payload,self.admin,202)['job_id'],job['job_id']);self.drain()
  response=self.client.get(P+f'/jobs/{job["job_id"]}/download',headers=self.admin);self.assertEqual(response.status_code,200);self.assertIn('text/csv',response.headers['content-type'])
  rows=list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'))));self.assertEqual(len(rows),109)
  self.assertGreaterEqual(len(rows[0]['Password awal (privat)']),12);self.assertTrue(all(not r['Password awal (privat)'] for r in rows[1:]));self.assertEqual(len({r['Tautan aktivasi SR (privat)'] for r in rows[1:]}),108)
  for row in rows[1:]:self.assertEqual(row['Kode aktivasi SR (privat)'].lstrip("'"),row['Tautan aktivasi SR (privat)'].rsplit('/',1)[1])
  self.assertEqual(rows[0]['Username'],'pengelola.asrama');self.assertEqual(rows[-1]['Username'],'sr.gd18.06')
  with server.connect() as c:
   for name,buildings,signer in [('pengelola.asrama',18,1),('sr.gd18.06',1,2)]:
    user=c.execute('SELECT * FROM users WHERE username=?',(name,)).fetchone();assigned=c.execute('SELECT * FROM aa_manager_buildings WHERE user_id=?',(user['id'],)).fetchall()
    self.assertEqual(len(assigned),buildings);self.assertTrue(all(r['signer']==signer for r in assigned));self.assertEqual(user['role'],'asrama')
   before=c.execute("SELECT password_hash FROM users WHERE username='pengelola.asrama'").fetchone()['password_hash']
  for row in [rows[0]]:
   login=self.client.post('/api/login',json={'username':row['Username'],'password':row['Password awal (privat)']});self.assertEqual(login.status_code,200,login.text)
  senior=rows[-1];token=senior['Tautan aktivasi SR (privat)'].rsplit('/',1)[1]
  self.assertEqual(self.client.post('/api/login',json={'username':senior['Username'],'password':PASSWORD}).status_code,401)
  self.assertEqual(self.client.get('/asrama/aktivasi-sr').status_code,200)
  wrong=self.client.post(P+'/staff-activate',json={'token':token,'username':'sr.gd01.01','password':PASSWORD,'full_name':'Senior Simulasi'});self.assertEqual(wrong.status_code,400)
  activated=self.client.post(P+'/staff-activate',json={'token':token,'username':' '+senior['Username'].upper()+' ','password':PASSWORD,'full_name':'Senior Simulasi Gedung 18'});self.assertEqual(activated.status_code,200,activated.text)
  self.assertEqual(self.client.post(P+'/staff-activate',json={'token':token,'password':PASSWORD,'full_name':'Senior Simulasi'}).status_code,400)
  self.assertEqual(self.client.post('/api/login',json={'username':senior['Username'],'password':PASSWORD}).status_code,200)
  self.get(f'/jobs/{job["job_id"]}/download',self.manager,404);self.get(f'/jobs/{job["job_id"]}/download',None,401)
  second=self.post('/staff-accounts/provision',{**payload,'per_building':1},self.admin,202)['job_id'];self.drain()
  with server.connect() as c:self.assertEqual(before,c.execute("SELECT password_hash FROM users WHERE username='pengelola.asrama'").fetchone()['password_hash'])
  result=self.client.get(P+f'/jobs/{second}/download',headers=self.admin)
  repeated=list(csv.DictReader(io.StringIO(result.content.decode('utf-8-sig'))));self.assertTrue(all(not r['Password awal (privat)'] for r in repeated))

 def test_staff_invitation_expiry_and_changed_assignment_block_activation(self):
  payload={'buildings':[str(i) for i in range(1,19)],'per_building':1,'acknowledged':True}
  job=self.post('/staff-accounts/provision',payload,self.admin,202)['job_id'];self.drain()
  response=self.client.get(P+f'/jobs/{job}/download',headers=self.admin)
  rows=list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'))));token=rows[1]['Tautan aktivasi SR (privat)'].rsplit('/',1)[1]
  with server.connect() as c:c.execute('UPDATE aa_staff_invitations SET expires_at=0 WHERE user_id=?',(self.uid(rows[1]['Username']),))
  self.assertEqual(self.client.post(P+'/staff-activate',json={'token':token,'password':PASSWORD,'full_name':'Nama Senior Simulasi'}).status_code,400)
  renewed=self.post('/staff-accounts/provision',{**payload,'renew_sr_invitations':True},self.admin,202)['job_id'];self.drain()
  response=self.client.get(P+f'/jobs/{renewed}/download',headers=self.admin);newrows=list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'))));newtoken=newrows[1]['Tautan aktivasi SR (privat)'].rsplit('/',1)[1];self.assertNotEqual(token,newtoken)
  self.assertEqual(self.client.post(P+'/staff-activate',json={'token':token,'password':PASSWORD,'full_name':'Nama Senior Simulasi'}).status_code,400)
  with server.connect() as c:c.execute('UPDATE aa_manager_buildings SET signer=0 WHERE user_id=?',(self.uid(rows[1]['Username']),))
  self.assertEqual(self.client.post(P+'/staff-activate',json={'token':newtoken,'password':PASSWORD,'full_name':'Nama Senior Simulasi'}).status_code,409)

 def test_sr_import_matches_resident_buildings_and_creates_activation_only(self):
  row={'username':'sr.import.01','nim':'000000000003','nama':'Senior Impor Simulasi','gedung':'GD A'}
  payload={'period_id':self.period,'rows':[row]}
  self.post('/staff-accounts/import-sr/preview',payload,self.manager,403)
  bad={**payload,'rows':[{**row,'gedung':'GD 99'}]}
  preview=self.post('/staff-accounts/import-sr/preview',bad,self.admin);self.assertFalse(preview['ready']);self.assertEqual(preview['issues'],1)
  self.post('/staff-accounts/import-sr',bad,self.admin,422)
  preview=self.post('/staff-accounts/import-sr/preview',payload,self.admin);self.assertTrue(preview['ready']);self.assertEqual(preview['items'][0]['matched_building'],'A')
  job=self.post('/staff-accounts/import-sr',payload,self.admin,202)['job_id'];self.drain()
  with server.connect() as c:
   user=c.execute('SELECT * FROM users WHERE username=?',(row['username'],)).fetchone();self.assertEqual(user['active'],0);self.assertEqual(user['full_name'],row['nama'])
   assigned=c.execute('SELECT * FROM aa_manager_buildings WHERE user_id=?',(user['id'],)).fetchone();self.assertEqual(assigned['gedung'],'A');self.assertEqual(assigned['signer'],2)
   self.assertEqual(c.execute('SELECT nim FROM aa_sr_profiles WHERE user_id=?',(user['id'],)).fetchone()['nim'],row['nim'])
  response=self.client.get(P+f'/jobs/{job}/download',headers=self.admin);records=list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'))))
  self.assertEqual(len(records),1);self.assertEqual(records[0]['Password awal (privat)'],'');token=records[0]['Tautan aktivasi SR (privat)'].rsplit('/',1)[1]
  self.assertEqual(self.client.post(P+'/staff-activate',json={'username':row['username'],'token':token,'full_name':row['nama'],'password':PASSWORD}).status_code,200)
  login=self.client.post('/api/login',json={'username':row['username'],'password':PASSWORD});self.assertEqual(login.status_code,200)
  headers={'Authorization':'Bearer '+login.json()['token']};self.publish();self.assertEqual(self.get('/letters',headers)['total'],1)

 def test_sr_import_updates_existing_sr_and_rejects_account_role_collision(self):
  sr=self.user('existing-sr','asrama')
  self.client.put(P+'/managers',headers=self.admin,json={'user_id':self.uid('existing-sr'),'buildings':['A'],'signing_stage':'senior'}).raise_for_status()
  payload={'period_id':self.period,'rows':[{'username':'existing-sr','nama':'Senior Nama Diperbarui','gedung':'gedung B','nim':'000000000009'}]}
  job=self.post('/staff-accounts/import-sr',payload,self.admin,202)['job_id'];self.drain()
  with server.connect() as c:
   user=c.execute("SELECT * FROM users WHERE username='existing-sr'").fetchone();self.assertEqual(user['full_name'],'Senior Nama Diperbarui');self.assertTrue(server.check_password(PASSWORD,user['password_hash']));self.assertEqual(user['active'],1)
   self.assertEqual(c.execute('SELECT gedung FROM aa_manager_buildings WHERE user_id=?',(user['id'],)).fetchone()['gedung'],'B')
  accounts=self.get(f'/staff-accounts/sr-buildings?period_id={self.period}',self.admin)['accounts'];self.assertEqual(accounts[0]['username'],'existing-sr');self.assertEqual(accounts[0]['gedung'],'B')
  collision={**payload,'rows':[{**payload['rows'][0],'username':'admin'}]}
  self.assertFalse(self.post('/staff-accounts/import-sr/preview',collision,self.admin)['ready']);self.post('/staff-accounts/import-sr',collision,self.admin,422)

 def test_sr_import_does_not_guess_ambiguous_building_names(self):
  self.post('/residents/import',{'period_id':self.period,'rows':[{'nim':'000000000003','nama':'Penghuni Lain','prodi':'Prodi','gedung':'Gedung A','kamar':'103'}]},self.admin,202);self.drain()
  payload={'period_id':self.period,'rows':[{'username':'sr.abc','nama':'Senior Simulasi','gedung':'GD A'}]}
  preview=self.post('/staff-accounts/import-sr/preview',payload,self.admin);self.assertFalse(preview['ready']);self.assertIn('ambigu',preview['items'][0]['error'])
  payload['rows'][0]['gedung']='A';self.assertTrue(self.post('/staff-accounts/import-sr/preview',payload,self.admin)['ready'])
  from agreements_sr_import import match_building
  self.assertEqual(match_building('GD 06',['6']),('6',None))
