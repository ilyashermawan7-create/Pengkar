"""Final immutable letter rendering, with electronic approval receipt and verification QR."""
import html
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
    flow.extend(p(part) for part in letter['body'].split('\n\n'))
    flow.extend([PageBreak(),p('LEMBAR PENGESAHAN ELEKTRONIK',heading)])
    fields=[('Nomor surat',letter['number']),('Periode',letter['period_name']),('Nama penghuni',letter['nama']),('NIM',letter['nim']),('Gedung / Kamar',letter['gedung']+' / '+letter['kamar']),('Disetujui mahasiswa',letter['accepted_name']),('Waktu persetujuan mahasiswa (UTC)',letter['accepted_at']),('Disetujui pengelola',letter['manager_name']),('Waktu persetujuan pengelola (UTC)',letter['manager_at']),('PDF diselesaikan (UTC)',completed),('Metode konfirmasi','Password akun dan pernyataan telah membaca'),('SHA-256 isi surat',letter['content_hash'])]
    table=Table([[p(k,small),p(v,small)] for k,v in fields],colWidths=[175,320],hAlign='LEFT')
    table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('BACKGROUND',(0,0),(0,-1),colors.HexColor('#FFF1F2')),('BOX',(0,0),(-1,-1),.5,colors.HexColor('#E2E8F0')),('INNERGRID',(0,0),(-1,-1),.3,colors.HexColor('#E2E8F0')),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]));flow.extend([table,Spacer(1,18)])
    base=os.getenv('PKKM_PUBLIC_URL','https://pengkar-pkkm.onrender.com').rstrip('/')
    url=base+'/asrama/verify/'+token
    image=qrcode.make(url);buffer=BytesIO();image.save(buffer,format='PNG');buffer.seek(0)
    flow.extend([Image(buffer,width=110,height=110,hAlign='LEFT'),p('Pindai QR untuk memeriksa keaslian dokumen. Halaman verifikasi tidak menampilkan identitas pribadi.',small),p(url,small)])
    def footer(canvas,doc):
        canvas.saveState();canvas.setFont('AsramaGuide',8);canvas.drawString(42,28,letter['number']);canvas.drawRightString(A4[0]-42,28,'Halaman '+str(doc.page));canvas.restoreState()
    SimpleDocTemplate(str(path),pagesize=A4,leftMargin=42,rightMargin=42,topMargin=40,bottomMargin=48,title=letter['title'],author='Pengelola Asrama Telkom University').build(flow,onFirstPage=footer,onLaterPages=footer)
