"""Optional Playwright end-to-end check; temporary synthetic DB and loopback server only."""
import os,secrets,tempfile,socket,subprocess,time,signal,json,csv,hashlib
from pathlib import Path
import httpx
from openpyxl import Workbook
from playwright.sync_api import sync_playwright,expect
APP=Path(__file__).resolve().parents[1];OUT=Path(os.getenv('AA_TEST_OUTPUT',str(Path(tempfile.gettempdir())/'asrama-agreements-browser-results')));OUT.mkdir(parents=True,exist_ok=True)
P='/api/asrama-agreements'
with tempfile.TemporaryDirectory(prefix='agreement-browser-') as tmp:
 password=secrets.token_urlsafe(24)
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 assert port not in (22,8000,8001,8080,8081,8082,8083,8085,9222,31460,50002)
 env={**os.environ,'PKKM_DB_PATH':str(Path(tmp)/'demo.sqlite3'),'PKKM_ADMIN_USER':'demo-admin','PKKM_ADMIN_PASSWORD':password,'AA_NOTIFICATION_BATCH_DELAY':'0','AA_STORAGE_DIR':str(Path(tmp)/'storage'),'AA_WORKER_ENABLED':'1','PKKM_PUBLIC_URL':f'http://127.0.0.1:{port}'}
 with open(Path(tmp)/'server.log','w') as log:
  process=subprocess.Popen(['python','-m','uvicorn','server:app','--host','127.0.0.1','--port',str(port)],cwd=APP,env=env,stdout=log,stderr=log,start_new_session=True)
  try:
   url=f'http://127.0.0.1:{port}'
   with httpx.Client(base_url=url,trust_env=False,timeout=20) as client:
    for _ in range(100):
     try:
      if client.get('/').status_code==200:break
     except httpx.ConnectError:pass
     time.sleep(.1)
    response=client.post('/api/login',json={'username':'demo-admin','password':password});response.raise_for_status();headers={'Authorization':'Bearer '+response.json()['token']}
    for username,role in [('demo-manager','asrama'),('demo-signer','asrama'),('demo-senior','asrama'),('000000000001','mahasiswa'),('000000000002','mahasiswa')]:
     client.post('/api/dashboard/users',headers=headers,json={'username':username,'nama':'Petugas Simulasi' if role=='asrama' else 'Penghuni Simulasi '+username[-1],'role':role,'email':'','password':password}).raise_for_status()
    workbook=Workbook();sheet=workbook.active;sheet.append(['NIM','Nama','Program Studi','Gedung','Blok','Kamar','Angkatan'])
    for i in range(1,4):sheet.append([f'{i:012d}',f'Penghuni Simulasi {i}','Prodi Simulasi','Gedung A' if i!=2 else 'Gedung B','Blok 1',('101' if i==1 else '103') if i!=2 else '201','2026'])
    roster=Path(tmp)/'roster.xlsx';workbook.save(roster)
    sr_book=Workbook();sr_book.active.append(['Username','NIM','Nama Lengkap','Gedung']);sr_book.active.append(['sr.import.test','999000000001','Senior Impor UI','GD A']);sr_roster=Path(tmp)/'sr-roster.xlsx';sr_book.save(sr_roster)
    from PIL import Image,ImageDraw
    staff_image=Image.new('RGB',(300,100),'white');ImageDraw.Draw(staff_image).line([(10,80),(75,20),(145,85),(285,25)],fill='black',width=5);staff_image_path=Path(tmp)/'staff-signature.png';staff_image.save(staff_image_path)
    def wait_jobs(expected=None):
     for _ in range(150):
      jobs=client.get(P+'/jobs',headers=headers).json()['items']
      if any(j['state']=='failed' for j in jobs):raise AssertionError('Queue failed: '+str(jobs))
      if (expected is None or any(j['kind']==expected for j in jobs)) and not any(j['state'] in ('queued','running') for j in jobs):return jobs
      time.sleep(.1)
     raise AssertionError('Jobs timed out')
    with sync_playwright() as p:
     browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox'])
     errors=[]
     def login(context,username):
      page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url)
      page.get_by_label('Username',exact=True).fill(username);page.get_by_label('Password',exact=True).fill(password);page.get_by_role('button',name='Login',exact=True).click()
      if username in ('demo-admin','demo-manager'):page.get_by_label('Grup Pengguna',exact=True).select_option('asrama');page.get_by_role('button',name='Surat Pernyataan',exact=False).click()
      expect(page.get_by_role('heading',name='Surat Saya' if username.startswith('000') else 'Surat Pernyataan & Kesepahaman Penghuni Asrama',exact=True)).to_be_visible();return page
     def sign_staff(page,label):
      group=page.get_by_role('group',name=label,exact=True);group.get_by_label('Unggah foto tanda tangan',exact=True).check();group.locator('input[type=file]').set_input_files(str(staff_image_path))
     admin_ctx=browser.new_context(viewport={'width':1440,'height':1000},accept_downloads=True);admin=login(admin_ctx,'demo-admin')
     admin.get_by_role('button',name='Template',exact=True).click();admin.get_by_label('Pilih template surat',exact=True).select_option('')
     admin.get_by_label('Judul template',exact=True).fill('Template Baru Simulasi')
     admin.get_by_label('Isi template',exact=True).fill('Surat simulasi untuk {nama}, NIM {NIM}, prodi {prodi}, gedung {gedung}, kamar {kamar}, periode {periode}, tanggal {tanggal}. Ini merupakan data latihan dan bukan surat operasional.')
     admin.get_by_role('button',name='Simpan Template',exact=True).click();expect(admin.get_by_text('Perubahan tersimpan.',exact=True)).to_be_visible()
     editor=admin.get_by_label('Isi template',exact=True);editor.fill(editor.input_value()+' Perbaikan simulasi kedua.');admin.get_by_role('button',name='Simpan Template',exact=True).click();expect(admin.get_by_text('Perubahan tersimpan.',exact=True)).to_be_visible()
     created=[t for t in client.get(P+'/templates',headers=headers).json()['items'] if t['title']=='Template Baru Simulasi'];assert len(created)==1 and created[0]['version']==2

     admin.get_by_role('button',name='Penghuni',exact=True).click();expect(admin.get_by_label('File penghuni asrama',exact=True)).to_be_enabled();expect(admin.get_by_role('button',name='Impor 0 Penghuni ke Antrian',exact=True)).to_be_disabled();expect(admin.get_by_text('Belum ada file yang dipilih.',exact=False)).to_be_visible()
     admin.get_by_role('button',name='Periode',exact=True).click();admin.get_by_label('Nama periode',exact=True).fill('SIMULASI UI 2026/2027');admin.get_by_label('Template periode',exact=True).select_option(label='Surat Pernyataan & Kesepahaman Penghuni Asrama')
     admin.get_by_role('button',name='Buat Periode',exact=True).click();expect(admin.get_by_text('SIMULASI UI 2026/2027',exact=True).first).to_be_visible()
     admin.get_by_role('button',name='Penghuni',exact=True).click();admin.get_by_label('File penghuni asrama',exact=True).set_input_files(str(roster));expect(admin.get_by_text('Pratinjau: 3 penghuni.',exact=False)).to_be_visible();admin.get_by_role('button',name='Impor 3 Penghuni ke Antrian',exact=True).click();wait_jobs('import')
     admin.get_by_role('button',name='Penugasan Gedung',exact=True).click();admin.get_by_label('Akun pengelola',exact=True).select_option(label='Petugas Simulasi (demo-manager)');admin.get_by_label('Nama gedung, pisahkan dengan koma',exact=True).fill('Gedung A');admin.get_by_role('button',name='Simpan Penugasan Gedung',exact=True).click();expect(admin.get_by_text('Perubahan tersimpan.',exact=True)).to_be_visible()
     admin.get_by_label('Akun pengelola',exact=True).select_option(label='Petugas Simulasi (demo-signer)')
     admin.once('dialog',lambda dialog:dialog.accept())
     admin.get_by_role('button',name='Tetapkan DIT ASUS untuk semua gedung').click()
     expect(admin.get_by_label('Akun pengelola',exact=True)).to_have_value('')
     admin.get_by_label('Akun pengelola',exact=True).select_option(label='Petugas Simulasi (demo-senior)');admin.get_by_label('Nama gedung, pisahkan dengan koma',exact=True).fill('Gedung A');admin.get_by_label('Senior Resident Gedung (SR)',exact=True).check();admin.get_by_role('button',name='Simpan Penugasan Gedung',exact=True).click();expect(admin.get_by_text('Perubahan tersimpan.',exact=True)).to_be_visible()
     admin.get_by_role('button',name='Penghuni',exact=True).click();admin.get_by_role('button',name='Buat Undangan Aktivasi Massal',exact=True).click();jobs=wait_jobs('invite');invite=next(j for j in jobs if j['kind']=='invite')
     data=client.get(P+f'/jobs/{invite["id"]}/download',headers=headers);data.raise_for_status();entry=list(csv.DictReader(__import__('io').StringIO(data.content.decode('utf-8-sig'))))[0];link=entry['Tautan Aktivasi Pribadi (7 hari)']
     activation_ctx=browser.new_context();activate=activation_ctx.new_page();activate.goto(url+'/asrama/aktivasi');activate.get_by_label('NIM',exact=True).fill(entry['NIM']);activate.get_by_label('Kode aktivasi pribadi',exact=True).fill(link);expect(activate.get_by_role('heading',name='Aktivasi Akun Penghuni Asrama',exact=True)).to_be_visible();activate.get_by_label('Password baru',exact=True).fill(password);activate.get_by_label('Konfirmasi password',exact=True).fill(password);activate.get_by_role('button',name='Aktifkan Akun',exact=True).click();expect(activate.get_by_text('Akun aktif.',exact=False)).to_be_visible();activation_ctx.close()
     admin.get_by_role('button',name='Periode',exact=True).click();admin.once('dialog',lambda d:d.accept());admin.get_by_role('button',name='Terbitkan Surat',exact=True).click();wait_jobs('notify')
     admin.get_by_role('button',name='Monitoring',exact=True).click();admin.get_by_role('button',name='Perbarui Status',exact=True).click();expect(admin.get_by_text('3 surat ·',exact=False)).to_be_visible();admin.screenshot(path=str(OUT/'admin-monitoring.png'),full_page=True)
     expect(admin.get_by_role('navigation',name='Tahapan surat')).to_be_visible();admin.get_by_role('button',name='Main info',exact=True).click();expect(admin.get_by_role('heading',name='Main info',exact=True)).to_be_visible();admin.get_by_role('button',name='Drafting',exact=True).click();expect(admin.get_by_role('button',name='Buka Surat',exact=True)).to_have_count(3);admin.get_by_role('button',name='Preview',exact=True).click();expect(admin.get_by_text('Buka surat, lalu pilih Review PDF Surat atau Review PDF Final.',exact=True)).to_be_visible();admin.get_by_role('button',name='Monitoring sirkulasi surat',exact=True).click()
     mobile_ctx=browser.new_context(viewport={'width':390,'height':844},accept_downloads=True);student=login(mobile_ctx,'000000000001')
     groups=student.get_by_label('Grup Pengguna').locator('option').evaluate_all('(nodes)=>nodes.map(n=>n.value)');assert groups==['asrama']
     assert student.get_by_role('button',name='Laporan',exact=True).count()==0
     assert student.get_by_label('Ringkasan persetujuan',exact=True).count()==0
     student.get_by_role('button',name='Buka Surat',exact=True).click();dialog=student.get_by_role('dialog');expect(dialog).to_be_visible()
     expect(student.get_by_label('Checklist poin kesepakatan',exact=True).get_by_role('checkbox')).to_have_count(6);expect(student.get_by_role('table',name='A. Identitas Para Penghuni')).to_be_visible();agree=student.get_by_role('button',name='Submit Persetujuan',exact=True);expect(agree).to_be_disabled();checkbox=student.get_by_label('Saya telah membaca dan memahami isi surat ini',exact=True);expect(checkbox).to_be_disabled()
     box=student.get_by_role('region',name='Isi surat kesepahaman',exact=True);box.evaluate('(e)=>{e.scrollTop=e.scrollHeight;e.dispatchEvent(new Event("scroll",{bubbles:true}));}');
     for point in student.get_by_label('Checklist poin kesepakatan',exact=True).get_by_role('checkbox').all():point.check()
     expect(checkbox).to_be_enabled();checkbox.check();student.screenshot(path=str(OUT/'student-mobile-reading.png'),full_page=False)
     student.get_by_role('button',name='Review PDF Surat',exact=True).click();expect(student.locator('iframe[title="Review PDF Surat Asrama"]')).to_be_visible(timeout=20000)
     with student.expect_download() as preview_download:student.get_by_role('link',name='Unduh PDF Pratinjau',exact=True).click()
     assert preview_download.value.failure() is None
     assert student.get_by_label('Masukkan ulang password akun',exact=True).count()==0
     canvas=student.get_by_label('Kanvas tanda tangan',exact=True);canvas.scroll_into_view_if_needed();bounds=canvas.bounding_box();student.mouse.move(bounds['x']+20,bounds['y']+100);student.mouse.down();student.mouse.move(bounds['x']+80,bounds['y']+25,steps=8);student.mouse.move(bounds['x']+150,bounds['y']+110,steps=8);student.mouse.up();agree.click();expect(dialog).not_to_be_visible();expect(student.get_by_role('table').get_by_text('Disetujui Mahasiswa',exact=True)).to_be_visible()
     student.get_by_role('button',name='Buka Surat',exact=True).click();expect(student.get_by_role('table',name='A. Identitas Para Penghuni').get_by_text('Penghuni Simulasi 1',exact=True)).to_be_visible();student.get_by_role('button',name='Tutup surat',exact=True).click()
     manager_ctx=browser.new_context(viewport={'width':1366,'height':950});manager=login(manager_ctx,'demo-manager');expect(manager.get_by_text('2 surat ·',exact=False)).to_be_visible()
     senior_ctx=browser.new_context(viewport={'width':1366,'height':950});senior=login(senior_ctx,'demo-senior');senior.get_by_role('row').filter(has_text='Penghuni Simulasi 1').get_by_role('button',name='Buka Surat').click();sign_staff(senior,'Tanda Tangan Senior Resident');senior.get_by_role('button',name='Tandatangani sebagai Senior Resident',exact=True).click();expect(senior.get_by_role('dialog')).not_to_be_visible()
     signer_ctx=browser.new_context(viewport={'width':1366,'height':950});signer=login(signer_ctx,'demo-signer')
     expect(signer.get_by_label('Grup Pengguna',exact=True)).to_have_count(0)
     expect(signer.locator('nav[aria-label="Menu Asrama"] button')).to_have_count(1)
     expect(signer.get_by_role('row').filter(has_text='Penghuni Simulasi 1')).to_be_visible()
     expect(signer.get_by_role('row').filter(has_text='Penghuni Simulasi 3')).to_have_count(0)
     completion=signer.get_by_label('Filter pengisian surat',exact=True)
     signer.get_by_label('Gedung surat',exact=True).select_option(label='Gedung A')
     completion.select_option('manager_signed')
     expect(signer.get_by_text('0 surat ·',exact=False)).to_be_visible()
     completion.select_option('manager_pending')
     expect(signer.get_by_role('row').filter(has_text='Penghuni Simulasi 1')).to_be_visible()
     signer.get_by_text('Pencarian dan ekspor surat',exact=True).click()
     signer.get_by_label('Cari nama / NIM').fill('000000000003')
     expect(signer.get_by_text('0 surat ·',exact=False)).to_be_visible()
     signer.get_by_role('button',name='Reset Filter Surat').click()
     expect(completion).to_have_value('')
     expect(signer.get_by_text('1 surat ·',exact=False)).to_be_visible()
     signer.get_by_role('button',name='Menunggu TTD Pengelola').click()
     signer.get_by_role('row').filter(has_text='Penghuni Simulasi 1').get_by_role('button',name='Buka Surat').click();sign_staff(signer,'Bag. Pengelolaan Asrama Dit. ASUS');signer.get_by_role('button',name='Tandatangani sebagai Pengelola',exact=True).click();expect(signer.get_by_role('dialog')).not_to_be_visible()
     manager.get_by_role('button',name='Persetujuan akhir PKKM DIT KKA').click()
     manager.get_by_role('row').filter(has_text='Penghuni Simulasi 1').get_by_role('button',name='Buka Surat').click();sign_staff(manager,'Bag. Pengembangan Karakter dan Kesejahteraan Mahasiswa Dit. KKA');manager.get_by_role('button',name='Setujui Akhir PKKM DIT KKA',exact=True).click();expect(manager.get_by_role('dialog')).not_to_be_visible();wait_jobs('pdf')
     student.get_by_role('button',name='Perbarui Status',exact=True).click();expect(student.get_by_role('table').get_by_text('Selesai',exact=True)).to_be_visible();student.get_by_role('button',name='Buka Surat',exact=True).click()
     with student.expect_download() as event:student.get_by_role('button',name='Unduh PDF Final',exact=True).click()
     download=event.value;assert download.failure() is None;download.save_as(OUT/'Surat_Simulasi_Final.pdf');student.get_by_role('button',name='Tutup surat',exact=True).click()
     manager.get_by_role('button',name='Perbarui Status',exact=True).click();manager.get_by_text('Pencarian dan ekspor surat',exact=True).click();manager.get_by_role('button',name='Unduh PDF Massal (ZIP)',exact=True).click();wait_jobs('zip');manager.get_by_role('button',name='Pekerjaan',exact=True).click();manager.get_by_role('button',name='Perbarui Pekerjaan',exact=True).click()
     with manager.expect_download() as event:manager.get_by_role('button',name='Unduh Surat_Asrama_Final.zip',exact=True).click()
     assert event.value.failure() is None
     manager.get_by_role('button',name='Periode',exact=True).click();manager.get_by_role('button',name='Nonaktifkan Periode Gedung Tugas',exact=True).click();expect(manager.get_by_role('button',name='Aktifkan Periode Gedung Tugas',exact=True)).to_be_visible();manager.get_by_role('button',name='Aktifkan Periode Gedung Tugas',exact=True).click();expect(manager.get_by_role('button',name='Nonaktifkan Periode Gedung Tugas',exact=True)).to_be_visible()
     manager.get_by_role('button',name='Penghuni',exact=True).click()
     for label,value in [('NIM','000000000004'),('Nama lengkap','Penghuni Simulasi 4'),('Program studi','Prodi Simulasi'),('Gedung','Gedung A'),('Blok','Blok 1'),('Kamar','104'),('Angkatan','2026')]:manager.get_by_label(label,exact=True).fill(value)
     manager.get_by_role('button',name='Tambahkan Penghuni',exact=True).click();wait_jobs('import');wait_jobs('notify');expect(manager.get_by_role('row').filter(has_text='000000000004')).to_be_visible(timeout=15000)
     assert client.get(P+'/letters',headers=headers).json()['total']==4
     third_ctx=browser.new_context(viewport={'width':1200,'height':900});third=login(third_ctx,'000000000003')
     third.get_by_role('button',name='Buka Surat',exact=True).click()
     third.get_by_role('region',name='Isi surat kesepahaman',exact=True).evaluate('(e)=>{e.scrollTop=e.scrollHeight;e.dispatchEvent(new Event("scroll",{bubbles:true}));}')
     for point in third.get_by_label('Checklist poin kesepakatan',exact=True).get_by_role('checkbox').all():point.check()
     third.get_by_label('Saya telah membaca dan memahami isi surat ini',exact=True).check();third.get_by_label('Unggah foto tanda tangan',exact=True).check();
     from PIL import Image,ImageDraw
     image=Image.new('RGB',(300,100),'white');ImageDraw.Draw(image).line([(10,85),(60,20),(95,80),(200,25),(285,70)],fill='black',width=4);signature_path=Path(tmp)/'synthetic-signature.png';image.save(signature_path)
     third.get_by_label('Foto tanda tangan mahasiswa',exact=True).set_input_files(str(signature_path));third.get_by_role('button',name='Submit Persetujuan',exact=True).click();expect(third.get_by_role('dialog')).not_to_be_visible()
     senior.get_by_role('button',name='Perbarui Status',exact=True).click()
     senior.get_by_role('row').filter(has_text='Penghuni Simulasi 3').get_by_role('button',name='Buka Surat').click()
     sign_staff(senior,'Tanda Tangan Senior Resident')
     senior.get_by_role('button',name='Tandatangani sebagai Senior Resident',exact=True).click()
     expect(senior.get_by_role('dialog')).not_to_be_visible()
     admin.get_by_text('Tanda Tangan Kolektif & Generate PDF',exact=True).click();admin.get_by_label('Tahap tanda tangan kolektif',exact=True).select_option('manager');admin.get_by_label('Periode tanda tangan kolektif',exact=True).select_option(label='SIMULASI UI 2026/2027');sign_staff(admin,'Tanda Tangan Kolektif');admin.get_by_label('Saya menyetujui pembubuhan tanda tangan saya',exact=False).check();admin.get_by_role('button',name='Proses Tanda Tangan Kolektif',exact=True).click();wait_jobs('staff-sign')
     signed_third=next(row for row in client.get(P+'/letters',headers=headers).json()['items'] if row['nim']=='000000000003');assert signed_third['status']=='Disetujui Pengelola'
     manager.get_by_role('button',name='Monitoring',exact=True).click();manager.get_by_role('button',name='Perbarui Status',exact=True).click()
     manager.get_by_role('row').filter(has_text='Penghuni Simulasi 3').get_by_role('button',name='Buka Surat').click()
     manager.get_by_label('Alasan (wajib untuk penolakan/revisi)',exact=True).fill('Perbaikan lampiran simulasi');sign_staff(manager,'Bag. Pengembangan Karakter dan Kesejahteraan Mahasiswa Dit. KKA');manager.get_by_role('button',name='Perlu Revisi',exact=True).click();expect(manager.get_by_role('dialog')).not_to_be_visible()
     admin.get_by_role('button',name='Perbarui Status',exact=True).click();admin.get_by_role('row').filter(has_text='Penghuni Simulasi 3').get_by_role('button',name='Buka Surat').click()
     revise=admin.get_by_label('Isi surat revisi',exact=True);revise.fill(revise.input_value()+'\n\nPerbaikan lampiran simulasi.');admin.get_by_label('Alasan revisi',exact=True).fill('Lampiran simulasi diperbaiki');admin.get_by_role('button',name='Terbitkan Revisi Baru',exact=True).click();expect(admin.get_by_role('dialog')).not_to_be_visible();wait_jobs('notify')
     third.get_by_role('button',name='Perbarui Status',exact=True).click();expect(third.get_by_role('table').get_by_text('SIMULASI UI 2026/2027 · R2',exact=True)).to_be_visible();third.get_by_role('button',name='Buka Surat',exact=True).click();third.get_by_role('button',name='Buka Versi Sebelumnya',exact=True).click()
     expect(third.get_by_text('Versi terdahulu.',exact=False)).to_be_visible();assert third.get_by_role('button',name='Submit Persetujuan',exact=True).count()==0
     third.get_by_role('button',name='Tutup surat',exact=True).click()
     admin.get_by_role('button',name='Penghuni',exact=True).click();admin.get_by_role('button',name='Reset Semua Data Penghuni',exact=True).click();admin.get_by_label('Konfirmasi nama periode reset',exact=True).fill('RESET SEMUA DATA PENGHUNI');admin.get_by_label('Password Admin reset penghuni',exact=True).fill(password);admin.get_by_role('button',name='Konfirmasi Reset Semua Data Penghuni',exact=True).click();expect(admin.get_by_text('0 penghuni · Halaman 1',exact=True)).to_be_visible()
     assert client.get(P+'/letters',headers=headers).json()['total']==0
     admin.get_by_role('button',name='Periode',exact=True).click();admin.get_by_label('Nama periode',exact=True).fill('SIMULASI ULANG SETELAH RESET');admin.get_by_role('button',name='Buat Periode',exact=True).click();expect(admin.get_by_text('SIMULASI ULANG SETELAH RESET',exact=True).first).to_be_visible()
     admin.get_by_role('button',name='Penghuni',exact=True).click();admin.get_by_label('File penghuni asrama',exact=True).set_input_files(str(roster));admin.get_by_role('button',name='Impor 3 Penghuni ke Antrian',exact=True).click();wait_jobs('import');expect(admin.get_by_role('row').filter(has_text='000000000001')).to_be_visible(timeout=15000)
     admin.get_by_role('button',name='Penugasan Gedung',exact=True).click();admin.get_by_text('Impor Akun SR & Cocokkan Gedung Penghuni',exact=True).click();admin.get_by_label('Periode sumber impor SR',exact=True).select_option(label='SIMULASI ULANG SETELAH RESET')
     with admin.expect_download() as template_download:admin.get_by_role('button',name='Template Impor Akun SR',exact=True).click()
     assert template_download.value.failure() is None
     admin.get_by_label('File impor akun SR',exact=True).set_input_files(str(sr_roster));admin.get_by_role('button',name='Periksa Kecocokan Gedung SR',exact=True).click();expect(admin.get_by_text('1 cocok · 0 perlu diperbaiki',exact=True)).to_be_visible();expect(admin.get_by_role('table',name='Pratinjau impor akun SR').get_by_text('Gedung A',exact=True)).to_be_visible();admin.get_by_role('button',name='Impor 1 Akun SR',exact=True).click();wait_jobs('provision-staff')
     imported_job=next(job for job in client.get(P+'/jobs',headers=headers).json()['items'] if job['kind']=='provision-staff');response=client.get(P+f'/jobs/{imported_job["id"]}/download',headers=headers);imported_rows=list(csv.DictReader(__import__('io').StringIO(response.content.decode('utf-8-sig'))));assert imported_rows[0]['Gedung penugasan']=='Gedung A' and imported_rows[0]['Username']=='sr.import.test'
     imported_ctx=browser.new_context();imported_page=imported_ctx.new_page();imported_page.goto(url+'/asrama/aktivasi-sr');imported_page.get_by_label('Username SR',exact=True).fill('sr.import.test');imported_page.get_by_label('Kode aktivasi pribadi',exact=True).fill(imported_rows[0]['Tautan aktivasi SR (privat)']);imported_page.get_by_label('Nama lengkap Senior Resident',exact=True).fill('Senior Impor UI');imported_page.get_by_label('Password baru',exact=True).fill(password);imported_page.get_by_label('Konfirmasi password',exact=True).fill(password);imported_page.get_by_role('button',name='Aktifkan Akun',exact=True).click();expect(imported_page.get_by_text('Akun aktif.',exact=False)).to_be_visible();imported_ctx.close()
     admin.get_by_role('button',name='Penugasan Gedung',exact=True).click();admin.get_by_text('Buat Akun Pengelola & Aktivasi SR untuk 18 Gedung',exact=True).click();admin.get_by_label('Saya sudah memeriksa nama gedung',exact=False).check();admin.get_by_role('button',name='Buat 109 Akun Petugas',exact=True).click();wait_jobs('provision-staff');admin.get_by_role('button',name='Pekerjaan',exact=True).click();admin.get_by_role('button',name='Perbarui Pekerjaan',exact=True).click()
     with admin.expect_download() as event:admin.get_by_role('button',name='Unduh Akun_Pengelola_dan_Senior_Resident_PRIVAT.csv',exact=True).click()
     assert event.value.failure() is None
     provision_job=next(job for job in client.get(P+'/jobs',headers=headers).json()['items'] if job['kind']=='provision-staff')
     response=client.get(P+f'/jobs/{provision_job["id"]}/download',headers=headers);staff_rows=list(csv.DictReader(__import__('io').StringIO(response.content.decode('utf-8-sig'))));assert len(staff_rows)==109 and all(not row['Password awal (privat)'] for row in staff_rows[1:])
     sr_ctx=browser.new_context();sr_page=sr_ctx.new_page();sr_page.goto(url+'/asrama/aktivasi-sr');sr_page.get_by_label('Username SR',exact=True).fill(staff_rows[-1]['Username']);sr_page.get_by_label('Kode aktivasi pribadi',exact=True).fill(staff_rows[-1]['Tautan aktivasi SR (privat)']);expect(sr_page.get_by_role('heading',name='Aktivasi Akun Senior Resident',exact=True)).to_be_visible();sr_page.get_by_label('Nama lengkap Senior Resident',exact=True).fill('Senior Resident Simulasi Gedung 18');sr_page.get_by_label('Password baru',exact=True).fill(password);sr_page.get_by_label('Konfirmasi password',exact=True).fill(password);sr_page.get_by_role('button',name='Aktifkan Akun',exact=True).click();expect(sr_page.get_by_text('Akun aktif.',exact=False)).to_be_visible();sr_ctx.close()
     sr_logged=login(browser.new_context(viewport={'width':1280,'height':900}),staff_rows[-1]['Username']);assert sr_logged.get_by_role('button',name='Penghuni',exact=True).count()==0
     assert student.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
     assert not errors,errors
     browser.close();(OUT/'results.json').write_text(json.dumps({'syntheticDatabase':True,'uiFlows':['admin template creation','admin period creation','Excel roster queued import','building assignment','single-use invitation activation','publish and dashboard notification','student mobile read-to-bottom gate','drawn signature confirmation','uploaded signature confirmation','separate manager signature and operator final approval','per-point checklist enforcement','student queued PDF review and preview download','operator scoped period toggles','operator late resident input','cached final PDF browser download','scoped mass ZIP browser download','revision and read-only previous version'],'browserErrors':errors},indent=2))
     print('All agreement browser flows passed; final synthetic PDF captured.')
  except Exception:
   print('Server diagnostic tail:');print(Path(tmp,'server.log').read_text()[-4500:]);raise
  finally:os.killpg(process.pid,signal.SIGTERM);process.wait(timeout=15)
