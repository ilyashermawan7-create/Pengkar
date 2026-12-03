"""Final immutable letter rendering, with electronic approval receipt and verification QR."""
import html
import json
import datetime as dt
import os
from pathlib import Path
from io import BytesIO
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Image,Table,TableStyle,PageBreak
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import qrcode
from agreements_core import checklist,letter_sections,approved_identity

BASE=Path(__file__).resolve().parent

def build_pdf(letter,path,token,completed):
    if 'AsramaGuide' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont('AsramaGuide',str(BASE/'agreement_templates/DejaVuSans.ttf')))
    style=ParagraphStyle('Letter',fontName='AsramaGuide',fontSize=10,leading=15,spaceAfter=9)
    heading=ParagraphStyle('Heading',parent=style,fontSize=14,leading=19,textColor=colors.HexColor('#B21835'),spaceAfter=14)
    small=ParagraphStyle('Small',parent=style,fontSize=8,leading=12,wordWrap='CJK')
    p=lambda value,st=style:Paragraph(html.escape(str(value)).replace('\n','<br/>'),st)
    logo=BASE/'static/images/logo-kka.png'
    flow=[]
    if logo.is_file():
        from PIL import Image as PILImage
        with PILImage.open(logo) as im:w,h=im.size
        flow.extend([Image(str(logo),width=205,height=205*h/w,hAlign='LEFT'),Spacer(1,18)])
    flow.extend([p(letter['title'],heading),p('Nomor surat: '+letter['number'],small)])
    sections=letter_sections(letter['body']);accepted=set(letter.get('accepted_points',[]))
    if sections:
        flow.append(p(letter['body'].split('A. ',1)[0]))
        for section in sections:
            flow.append(p(('☑' if section['id'] in accepted else '☐')+' '+section['heading']))
            if section['letter']=='A':
                flow.append(p('Kami yang bertanda tangan di bawah ini adalah penghuni kamar tersebut, selanjutnya disebut sebagai Para Penghuni:'))
                residents=letter.get('approved_residents',[])
                rows=[[p(v,small) for v in ('No.','Nama lengkap','NIM','Program Studi / Fakultas')]]
                rows.extend([[p(i+1,small),p(m['nama'],small),p(m['nim'],small),p(m.get('prodi',''),small)] for i,m in enumerate(residents)])
                identities=Table(rows,colWidths=[28,177,110,180],repeatRows=1)
                identities.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.lightgrey),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
                flow.extend([identities,Spacer(1,12)])
                if not residents:flow.append(p('Belum ada persetujuan. Nama akan terisi sesuai urutan penghuni yang menyetujui.',small))
            else:flow.extend(p(part) for part in section['body'].split('\n\n'))
    else:
        points={point['text']:(i+1,point['id']) for i,point in enumerate(checklist(letter['body']))}
        for part in letter['body'].split('\n\n'):
            if part in points:
                index,ident=points[part];flow.append(p(('☑' if ident in accepted else '☐')+' '+str(index)+'. '+part))
            else:flow.append(p(part))
    # Preserve the source letter's resident grid and institutional signature area.
    members=letter.get('room_members') or [{'nama':letter['nama'],'nim':letter['nim'],'signed':bool(letter['accepted_at']),'accepted_at':letter['accepted_at']}]
    members=sorted(members,key=lambda m:(not m['signed'],m.get('accepted_at') or '',m.get('resident_id',0)))
    def stamp(value):
        return dt.datetime.fromisoformat(value).astimezone(dt.timezone(dt.timedelta(hours=7))).strftime('%d/%m/%Y %H:%M WIB') if value else 'Belum ditandatangani'
    flow.extend([PageBreak(),p('Penandatanganan Elektronik',heading)])
    cells=[]
    for i,m in enumerate(members):
        cell=[p('Penghuni '+str(i+1),small)]
        signature=letter.get('signature_images',{}).get(m['nim'])
        if signature:
            image=Image(BytesIO(signature));scale=min(180/image.imageWidth,64/image.imageHeight)
            image.drawWidth=image.imageWidth*scale;image.drawHeight=image.imageHeight*scale;image.hAlign='LEFT';cell.append(image)
        cell.append(p(m['nama']+'\n'+('Disetujui secara elektronik' if m['signed'] else 'Belum menandatangani')+'\n'+stamp(m['accepted_at']),small))
        cells.append(cell)
    if len(cells)%2:cells.append(p(''))
    signatures=Table([cells[i:i+2] for i in range(0,len(cells),2)],colWidths=[247.5,247.5])
    signatures.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),12),('BOTTOMPADDING',(0,0),(-1,-1),18)]))
    flow.extend([signatures,p('Mengetahui',heading)])
    def official(stage,label,name,at):
        cell=[p(label,small)]
        signature=letter.get('staff_signature_images',{}).get(stage)
        if signature:
            image=Image(BytesIO(signature));scale=min(180/image.imageWidth,64/image.imageHeight)
            image.drawWidth=image.imageWidth*scale;image.drawHeight=image.imageHeight*scale;image.hAlign='LEFT';cell.append(image)
        cell.append(p((name or 'Belum ditandatangani')+'\n'+stamp(at),small));return cell
    building=letter['gedung']
    senior_label='Senior Resident '+(building if building.lower().startswith('gedung') else 'Gedung '+building)
    officials=Table([[official('senior',senior_label,letter.get('senior_name'),letter.get('senior_at')), ''],[official('operator','Bag. Pengembangan Karakter dan Kesejahteraan Mahasiswa Dit. KKA',letter.get('operator_name'),letter.get('operator_at')),official('manager','Bag. Pengelolaan Asrama Dit. ASUS',letter['manager_name'],letter['manager_at'])]],colWidths=[247.5,247.5])
    officials.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),18)]));flow.extend([officials,Spacer(1,12)])
    flow.extend([p('SHA-256 isi surat: '+letter['content_hash'],small),p('Persetujuan dibubuhkan melalui akun penghuni yang bersangkutan. Gambar tanda tangan, nama, dan waktu berasal dari bukti persetujuan sistem; bukti persetujuan versi terdahulu tetap dipertahankan.',small)])
    if token:
        base=os.getenv('PKKM_PUBLIC_URL','https://pengkar-pkkm.onrender.com').rstrip('/')
        url=base+'/asrama/verify/'+token
        image=qrcode.make(url);buffer=BytesIO();image.save(buffer,format='PNG');buffer.seek(0)
        flow.extend([Image(buffer,width=90,height=90,hAlign='LEFT'),p('Pindai QR untuk memeriksa keaslian dokumen. Halaman verifikasi tidak menampilkan identitas pribadi.',small),p(url,small)])
    else:flow.append(p('PRATINJAU — BELUM MERUPAKAN PDF FINAL. Status tanda tangan dapat berubah sampai disahkan.',heading))
    def footer(canvas,doc):
        canvas.saveState();canvas.setFont('AsramaGuide',8);canvas.drawString(42,28,letter['number']);canvas.drawRightString(A4[0]-42,28,'Halaman '+str(doc.page));canvas.restoreState()
    SimpleDocTemplate(str(path),pagesize=A4,leftMargin=42,rightMargin=42,topMargin=40,bottomMargin=48,title=letter['title'],author='Pengelola Asrama Telkom University').build(flow,onFirstPage=footer,onLaterPages=footer)
