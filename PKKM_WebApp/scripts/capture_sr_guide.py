"""Capture current SR flows using temporary, synthetic accounts only."""
import os,secrets,tempfile,socket,subprocess,time,signal,json,csv,io,base64
from pathlib import Path
import httpx
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright,expect
APP=Path(__file__).resolve().parents[1];OUT=Path('/workspace/outputs/panduan_sr/screenshots');OUT.mkdir(parents=True,exist_ok=True);P='/api/asrama-agreements'
with tempfile.TemporaryDirectory(prefix='sr-guide-demo-') as tmp:
 password=secrets.token_urlsafe(24)
 image=Image.new('RGB',(320,120),'white');ImageDraw.Draw(image).line([(15,90),(85,20),(140,100),(220,25),(305,75)],fill='black',width=4);buf=io.BytesIO();image.save(buf,format='PNG');signature={'method':'upload','image':'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()};sigfile=Path(tmp)/'contoh-ttd.png';sigfile.write_bytes(buf.getvalue())
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 assert port not in (22,8000,8001,8080,8081,8082,8083,8085,9222,31460,50002)
 url=f'http://127.0.0.1:{port}';env={**os.environ,'PKKM_DB_PATH':str(Path(tmp)/'demo.sqlite3'),'PKKM_ADMIN_USER':'admin-panduan','PKKM_ADMIN_PASSWORD':password,'AA_STORAGE_DIR':str(Path(tmp)/'storage'),'AA_NOTIFICATION_BATCH_DELAY':'0','AA_WORKER_ENABLED':'1','PKKM_PUBLIC_URL':url}
 with open(Path(tmp)/'server.log','w') as log:
  process=subprocess.Popen(['python','-m','uvicorn','server:app','--host','127.0.0.1','--port',str(port)],cwd=APP,env=env,stdout=log,stderr=log,start_new_session=True)
  try:
   with httpx.Client(base_url=url,trust_env=False,timeout=30) as client:
    for _ in range(120):
     try:
      if client.get('/').status_code==200:break
     except httpx.ConnectError:pass
     time.sleep(.1)
    headers={'Authorization':'Bearer '+client.post('/api/login',json={'username':'admin-panduan','password':password}).json()['token']}
    def api(path,data=None,method='POST',auth=headers):
     r=client.request(method,P+path,json=data,headers=auth);r.raise_for_status();return r.json()
    def jobs():
     for _ in range(300):
      items=api('/jobs',method='GET')['items']
      if any(j['state']=='failed' for j in items):raise RuntimeError('Demo job failed')
      if not any(j['state'] in ('queued','running') for j in items):return items
      time.sleep(.1)
     raise RuntimeError('Queue timed out')
    template=api('/templates',method='GET')['items'][0]['id'];period=api('/periods',{'name':'SIMULASI 2026/2027 - Gedung 6','template_id':template})['id']
    rows=[]
    for n in range(1,6):
     nim=f'9900000000{n:02d}';r=client.post('/api/dashboard/users',headers=headers,json={'username':nim,'nama':f'Mahasiswa Simulasi {n}','role':'mahasiswa','email':'','password':password});r.raise_for_status()
     rows.append({'nim':nim,'nama':f'Mahasiswa Simulasi {n}','prodi':'Program Studi Simulasi','gedung':'6','blok':'A','kamar':'601' if n<=2 else '602' if n==3 else '603','angkatan':'2026'})
    api('/residents/import',{'period_id':period,'rows':rows});jobs()
    job=api('/staff-accounts/import-sr',{'period_id':period,'rows':[{'username':'sr.gd06.01','nama':'Senior Resident Simulasi','gedung':'GD 06','nim':'990000000006'}]})['job_id'];jobs()
    data=client.get(P+f'/jobs/{job}/download',headers=headers);data.raise_for_status();invite=list(csv.DictReader(io.StringIO(data.content.decode('utf-8-sig'))))[0]
    api(f'/periods/{period}/publish');jobs()
    letters=api('/letters',method='GET')['items'];by_nim={r['nim']:r['id'] for r in letters}
    def accept(n):
     nim=f'9900000000{n:02d}';h={'Authorization':'Bearer '+client.post('/api/login',json={'username':nim,'password':password}).json()['token']};ident=by_nim[nim]
     opened=api(f'/letters/{ident}/open',auth=h);receipt=api(f'/letters/{ident}/reading-complete',{'content_hash':opened['content_hash'],'reached_end':True},auth=h)['receipt']
     api(f'/letters/{ident}/accept',{'receipt':receipt,'acknowledged':True,'points':[p['id'] for p in opened['points']],'signature':signature},auth=h)
    for n in [1,2,3,4]:accept(n)
    with sync_playwright() as pw:
     browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);ctx=browser.new_context(viewport={'width':1100,'height':900},device_scale_factor=2,accept_downloads=True);page=ctx.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
     def shot(name,locator=None):
      if locator is not None:locator.screenshot(path=str(OUT/name))
      else:page.screenshot(path=str(OUT/name),full_page=False)
     page.goto(url+'/asrama/aktivasi-sr');page.get_by_label('Username SR',exact=True).fill('sr.gd06.01');code=page.get_by_label('Kode aktivasi pribadi',exact=True);code.fill(invite['Tautan aktivasi SR (privat)']);code.evaluate("el=>el.type='password'");page.get_by_label('Nama lengkap Senior Resident',exact=True).fill('Senior Resident Simulasi Gedung 6');page.get_by_label('Password baru',exact=True).fill(password);page.get_by_label('Konfirmasi password',exact=True).fill(password);shot('01-aktivasi-sr.png',page.locator('main section'));page.get_by_role('button',name='Aktifkan Akun',exact=True).click();expect(page.get_by_text('Akun aktif.',exact=False)).to_be_visible();shot('02-aktivasi-berhasil.png',page.locator('main section'))
     page.get_by_role('link',name='Buka Login',exact=True).click();page.get_by_label('Username',exact=True).fill('sr.gd06.01');page.get_by_label('Password',exact=True).fill(password);shot('03-login.png',page.locator('form').first);page.get_by_role('button',name='Login',exact=True).click();expect(page.get_by_label('Grup Pengguna',exact=True)).to_be_attached();page.get_by_label('Grup Pengguna',exact=True).select_option('asrama');page.get_by_role('button',name='Surat Pernyataan',exact=False).click();expect(page.get_by_role('heading',name='Surat Pernyataan & Kesepahaman Penghuni Asrama',exact=True)).to_be_visible();shot('04-menu-monitoring.png')
     page.get_by_role('button',name='Main info',exact=True).click();shot('05-tab-navigasi.png',page.locator('main').last);page.get_by_role('button',name='Monitoring sirkulasi surat',exact=True).click()
     page.get_by_text('Pencarian dan ekspor surat',exact=True).click();page.get_by_label('Cari nama / NIM',exact=True).fill('990000000004');expect(page.get_by_role('button',name='Buka Surat',exact=True)).to_have_count(1);shot('06-cari-surat.png');page.get_by_role('button',name='Buka Surat',exact=True).click();expect(page.get_by_role('dialog')).to_be_visible();group=page.get_by_role('group',name='Tanda Tangan Senior Resident',exact=True);expect(group).to_have_attribute("disabled", "");group.scroll_into_view_if_needed();shot('07-menunggu-penghuni.png',page.get_by_role('dialog'));page.get_by_role('button',name='Tutup surat',exact=True).click()
     page.get_by_label('Cari nama / NIM',exact=True).fill('990000000001');expect(page.get_by_role('button',name='Buka Surat',exact=True)).to_have_count(1);page.get_by_role('button',name='Buka Surat',exact=True).click();group=page.get_by_role('group',name='Tanda Tangan Senior Resident',exact=True);expect(group).to_be_enabled();group.scroll_into_view_if_needed();shot('08-surat-siap-ttd.png',page.get_by_role('dialog'))
     canvas=group.get_by_label('Kanvas tanda tangan',exact=True);canvas.scroll_into_view_if_needed();bounds=canvas.bounding_box();page.mouse.move(bounds['x']+20,bounds['y']+110);page.mouse.down();page.mouse.move(bounds['x']+95,bounds['y']+25,steps=10);page.mouse.move(bounds['x']+190,bounds['y']+120,steps=10);page.mouse.move(bounds['x']+300,bounds['y']+45,steps=10);page.mouse.up();shot('09-ttd-manual.png',group)
     group.get_by_label('Unggah foto tanda tangan',exact=True).check();group.locator('input[type=file]').set_input_files(str(sigfile));expect(group.get_by_role('img')).to_be_visible();shot('10-upload-ttd.png',group);page.get_by_role('button',name='Tandatangani sebagai Senior Resident',exact=True).click();expect(page.get_by_role('dialog')).not_to_be_visible();page.get_by_role('button',name='Buka Surat',exact=True).click();expect(page.get_by_role('dialog').get_by_text('Senior Resident Simulasi Gedung 6',exact=False)).to_be_visible();group=page.get_by_role('group',name='Tanda Tangan Senior Resident',exact=True);group.scroll_into_view_if_needed();shot('11-bukti-ttd-sr.png',page.get_by_role('dialog'));page.get_by_role('button',name='Tutup surat',exact=True).click()
     page.get_by_label('Cari nama / NIM',exact=True).fill('');page.get_by_text('Pencarian dan ekspor surat',exact=True).click();page.get_by_text('Tanda Tangan Kolektif & Generate PDF',exact=True).click();page.get_by_label('Tahap tanda tangan kolektif',exact=True).select_option('senior');page.get_by_label('Periode tanda tangan kolektif',exact=True).select_option(str(period));bulk=page.get_by_role('group',name='Tanda Tangan Kolektif',exact=True);bulk.get_by_label('Unggah foto tanda tangan',exact=True).check();bulk.locator('input[type=file]').set_input_files(str(sigfile));page.get_by_label('Saya menyetujui pembubuhan tanda tangan saya',exact=False).check();parent=bulk.locator('xpath=..');shot('12-ttd-kolektif.png',parent);page.get_by_role('button',name='Proses Tanda Tangan Kolektif',exact=True).click();page.wait_for_timeout(1000);jobs();page.get_by_role('button',name='Pekerjaan',exact=True).click();page.get_by_role('button',name='Perbarui Pekerjaan',exact=True).click();expect(page.get_by_text('Ditandatangani: 2 · Dilewati: 2',exact=True)).to_be_visible();shot('13-hasil-kolektif.png',page.locator('main').last)
     ident=by_nim['990000000001'];api(f'/letters/{ident}/manager-sign',{'action':'approve','signature':signature});api(f'/letters/{ident}/review',{'action':'approve','signature':signature});jobs()
     page.get_by_role('button',name='Monitoring',exact=True).click();page.get_by_role('button',name='Perbarui Status',exact=True).click();page.get_by_text('Pencarian dan ekspor surat',exact=True).click();page.get_by_label('Cari nama / NIM',exact=True).fill('990000000001');expect(page.get_by_role('table').get_by_text('Selesai',exact=True)).to_be_visible();page.get_by_role('button',name='Buka Surat',exact=True).click();page.get_by_role('button',name='Review PDF Final',exact=True).click();expect(page.locator('iframe[title="Review PDF Surat Asrama"]')).to_be_visible(timeout=15000);shot('14-review-pdf.png',page.get_by_role('dialog'))
     with page.expect_download() as event:page.get_by_role('button',name='Unduh PDF Final',exact=True).click()
     event.value.save_as(OUT/'Surat_Contoh_Simulasi.pdf');page.get_by_role('button',name='Tutup surat',exact=True).click();page.get_by_role('button',name='Unduh PDF Massal (ZIP)',exact=True).click();page.wait_for_timeout(1000);jobs();page.get_by_role('button',name='Pekerjaan',exact=True).click();page.get_by_role('button',name='Perbarui Pekerjaan',exact=True).click();expect(page.get_by_role('button',name='Unduh Surat_Asrama_Final.zip',exact=True)).to_be_visible();shot('15-unduh-zip.png',page.locator('main').last)
     assert not errors,errors
     (OUT/'capture-results.json').write_text(json.dumps({'synthetic':True,'screenshots':sorted(p.name for p in OUT.glob('*.png')),'browserErrors':errors},indent=2));browser.close();print('Captured SR guide screenshots with synthetic accounts.')
  except Exception:
   print(Path(tmp,'server.log').read_text()[-2500:]);raise
  finally:os.killpg(process.pid,signal.SIGTERM);process.wait(timeout=15)
