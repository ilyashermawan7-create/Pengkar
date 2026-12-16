"""Capture student flows using temporary, synthetic accounts only."""
import os,secrets,tempfile,socket,subprocess,time,signal,json,csv,io,base64
from pathlib import Path
import httpx
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright,expect
APP=Path(__file__).resolve().parents[1];OUT=Path('/workspace/outputs/panduan_mahasiswa/screenshots');OUT.mkdir(parents=True,exist_ok=True);P='/api/asrama-agreements'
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
    template=api('/templates',method='GET')['items'][0]['id'];period=api('/periods',{'name':'SIMULASI 2026/2027','template_id':template})['id']
    rows=[{'nim':f'99000000000{n}','nama':f'Mahasiswa Simulasi {n}','prodi':'Program Studi Simulasi','gedung':'6','blok':'A','kamar':'601','angkatan':'2026'} for n in (1,2)]
    api('/residents/import',{'period_id':period,'rows':rows});jobs()
    job=api(f'/periods/{period}/invitations')['job_id'];jobs();r=client.get(P+f'/jobs/{job}/download',headers=headers);r.raise_for_status();invites=list(csv.DictReader(io.StringIO(r.content.decode('utf-8-sig'))));inv=next(x for x in invites if x['NIM'].lstrip("'")=='990000000001');token=inv['Tautan Aktivasi Pribadi (7 hari)'].rsplit('/',1)[1]
    api(f'/periods/{period}/publish');jobs()
    letters=api('/letters',method='GET')['items'];by_nim={r['nim']:r['id'] for r in letters}
    with sync_playwright() as pw:
     browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);ctx=browser.new_context(viewport={'width':1100,'height':900},device_scale_factor=2,accept_downloads=True);page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
     def shot(name,locator=None):
      (locator or page).screenshot(path=str(OUT/name))
     page.goto(url+'/asrama/aktivasi');page.get_by_label('NIM',exact=True).fill('990000000001');code=page.get_by_label('Kode aktivasi pribadi',exact=True);code.fill(token);code.evaluate("el=>el.type='password'");page.get_by_label('Password baru',exact=True).fill(password);page.get_by_label('Konfirmasi password',exact=True).fill(password);shot('01-aktivasi.png',page.locator('main section'));page.get_by_role('button',name='Aktifkan Akun',exact=True).click();expect(page.get_by_text('Akun aktif.',exact=False)).to_be_visible();shot('02-akun-aktif.png',page.locator('main section'))
     page.get_by_role('link',name='Buka Login',exact=True).click();page.get_by_label('Username',exact=True).fill('990000000001');page.get_by_label('Password',exact=True).fill(password);shot('03-login.png',page.locator('form').first);page.get_by_role('button',name='Login',exact=True).click();expect(page.get_by_role('heading',name='Surat Saya',exact=True)).to_be_visible(timeout=15000);shot('04-surat-saya.png');page.get_by_role('button',name='Buka Surat',exact=True).click();dialog=page.get_by_role('dialog');expect(dialog).to_be_visible();content=page.get_by_role('region',name='Isi surat kesepahaman');content.scroll_into_view_if_needed();shot('05-baca-surat.png',dialog)
     content.evaluate('el=>{el.scrollTop=el.scrollHeight;el.dispatchEvent(new Event("scroll",{bubbles:true}))}');checklist=None
     checklist=page.locator('section[aria-label="Checklist poin kesepakatan"]');expect(checklist.get_by_role('checkbox')).to_have_count(6)
     for cb in checklist.get_by_role('checkbox').all():cb.check()
     checklist.scroll_into_view_if_needed();shot('06-checklist-af.png',checklist);ack=page.get_by_label('Saya telah membaca dan memahami isi surat ini',exact=True);expect(ack).to_be_enabled();ack.check()
     group=dialog.locator('fieldset').first;cv=group.get_by_label('Kanvas tanda tangan',exact=True);cv.scroll_into_view_if_needed();b=cv.bounding_box();page.mouse.move(b['x']+20,b['y']+100);page.mouse.down();page.mouse.move(b['x']+100,b['y']+25,steps=10);page.mouse.move(b['x']+210,b['y']+110,steps=10);page.mouse.move(b['x']+300,b['y']+40,steps=10);page.mouse.up();shot('07-ttd-manual.png',group)
     group.get_by_label('Unggah foto tanda tangan',exact=True).check();group.locator('input[type=file]').set_input_files(str(sigfile));expect(group.get_by_role('img')).to_be_visible();shot('08-upload-ttd.png',group);submit=page.get_by_role('button',name='Submit Persetujuan',exact=True);expect(submit).to_be_enabled();submit.scroll_into_view_if_needed();shot('09-submit.png',dialog);submit.click();expect(dialog).not_to_be_visible();expect(page.get_by_role('table').get_by_text('Disetujui Mahasiswa',exact=True)).to_be_visible();shot('10-status-persetujuan.png')
     page.get_by_role('button',name='Buka Surat',exact=True).click();mates=dialog.locator('section').filter(has=page.get_by_role('heading',name='Status Tanda Tangan Teman Sekamar',exact=True));mates.scroll_into_view_if_needed();shot('11-teman-sekamar.png',mates)
     page.get_by_role('button',name='Review PDF Surat',exact=True).click();expect(page.locator('iframe[title="Review PDF Surat Asrama"]')).to_be_visible(timeout=15000);page.locator('iframe[title="Review PDF Surat Asrama"]').scroll_into_view_if_needed();page.wait_for_timeout(1000);shot('12-preview.png',dialog);page.get_by_role('button',name='Tutup surat',exact=True).click()
     mate=next(x for x in invites if x['NIM'].lstrip("'")=='990000000002');api('/activate',{'token':mate['Tautan Aktivasi Pribadi (7 hari)'].rsplit('/',1)[1],'nim':'990000000002','password':password});h={'Authorization':'Bearer '+client.post('/api/login',json={'username':'990000000002','password':password}).json()['token']};ident=by_nim['990000000002'];opened=api(f'/letters/{ident}/open',auth=h);receipt=api(f'/letters/{ident}/reading-complete',{'content_hash':opened['content_hash'],'reached_end':True},auth=h)['receipt'];api(f'/letters/{ident}/accept',{'receipt':receipt,'acknowledged':True,'points':[p['id'] for p in opened['points']],'signature':signature},auth=h)
     ident=by_nim['990000000001'];api(f'/letters/{ident}/senior-sign',{'action':'approve','signature':signature});api(f'/letters/{ident}/manager-sign',{'action':'approve','signature':signature});api(f'/letters/{ident}/review',{'action':'approve','signature':signature});jobs();page.get_by_role('button',name='Perbarui Status',exact=True).click();expect(page.get_by_role('table').get_by_text('Selesai',exact=True)).to_be_visible();shot('13-selesai.png');page.get_by_role('button',name='Buka Surat',exact=True).click();page.get_by_role('button',name='Review PDF Final',exact=True).click();expect(page.locator('iframe[title="Review PDF Surat Asrama"]')).to_be_visible(timeout=15000);page.locator('iframe[title="Review PDF Surat Asrama"]').scroll_into_view_if_needed();page.wait_for_timeout(1000);shot('14-pdf-final.png',dialog)
     with page.expect_download() as event:page.get_by_role('button',name='Unduh PDF Final',exact=True).click()
     event.value.save_as(OUT/'Surat_Contoh_Simulasi.pdf');assert not errors,errors
     (OUT/'capture-results.json').write_text(json.dumps({'synthetic':True,'screenshots':sorted(p.name for p in OUT.glob('*.png')),'browserErrors':errors},indent=2));browser.close();print('Student guide capture passed: activation to final PDF download.')
  except Exception:
   print(Path(tmp,'server.log').read_text()[-2000:]);raise
  finally:os.killpg(process.pid,signal.SIGTERM);process.wait(timeout=15)
