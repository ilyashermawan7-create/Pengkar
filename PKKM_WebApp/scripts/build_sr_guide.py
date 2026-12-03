"""Build the illustrated SR manual from synthetic application screenshots.
Run capture_sr_guide.py first, then this script (requires reportlab and python-docx).
"""
from pathlib import Path
import argparse, shutil, json
from xml.sax.saxutils import escape
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from docx import Document
from docx.shared import Inches, Pt, RGBColor

APP=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--screenshots',type=Path,default=Path('/workspace/outputs/panduan_sr/screenshots'));parser.add_argument('--content',type=Path);args=parser.parse_args()
# Each section occupies one page in both versions. All examples are synthetic.
sections=[
('Mulai di sini: tugas Senior Resident',None,[
'Panduan aktivasi, monitoring, dan tanda tangan surat penghuni asrama. Ditujukan kepada SR yang telah mendapat penugasan gedung dari Admin.',
'Alur singkat: terima undangan pribadi → aktivasi akun → login → pilih Asrama → Surat Pernyataan → cek penghuni sekamar → tanda tangan SR → pantau persetujuan unit → unduh PDF final.',
'SR menandatangani bagian Mengetahui untuk gedung penugasannya. TTD SR bukan persetujuan akhir unit KKA dan tidak langsung mengubah surat menjadi Selesai.',
'Persetujuan mahasiswa, SR, Bag. Pengelolaan Asrama Dit. ASUS, dan Bag. Pengembangan Karakter dan Kesejahteraan Mahasiswa Dit. KKA menggunakan akun masing-masing.',
'Semua nama, NIM, periode, tanda tangan, dan surat pada gambar adalah DATA SIMULASI. Kode aktivasi dan password sengaja disamarkan. QR contoh bukan untuk memverifikasi surat nyata.']),
('01 · Siapkan undangan dan aktivasi akun','01-aktivasi-sr.png',[
'Minta Admin memberikan username SR dan tautan/kode aktivasi pribadi. Satu undangan hanya untuk satu pemilik akun; jangan membagikan undangan kepada SR lain.',
'Buka https://pengkar-pkkm.onrender.com/asrama/aktivasi-sr. Isi nama lengkap, Username SR, dan Kode aktivasi pribadi. Kolom kode juga menerima tautan undangan lengkap.',
'Buat password minimal 12 karakter, ulangi pada Konfirmasi password, lalu klik Aktifkan Akun. Jika memakai tautan pribadi langsung, username/kode dapat sudah terikat sehingga tidak perlu diisi lagi.',
'Undangan berlaku 7 hari dan sekali pakai. Jika kedaluwarsa atau tidak valid, minta Admin memeriksa undangan; jangan menebak kode.']),
('02 · Pastikan aktivasi berhasil','02-aktivasi-berhasil.png',[
'Pastikan muncul pesan Akun aktif. Simpan username SR dan password yang baru dibuat secara pribadi.',
'Klik Buka Login. Jika akun sudah pernah aktif, langsung login menggunakan akun tersebut; tidak perlu mengaktifkan ulang.',
'Jika nama atau gedung penugasan salah, minta Admin memperbaiki akun/penugasan. Jangan memakai akun teman untuk melanjutkan.']),
('03 · Login sebagai SR','03-login.png',[
'Buka https://pengkar-pkkm.onrender.com/. Masukkan Username SR yang diberikan Admin dan password hasil aktivasi, lalu klik Login.',
'Contoh pada gambar adalah sr.gd06.01. Username asli mengikuti hasil impor Admin; jangan otomatis menggantinya dengan NIM mahasiswa.',
'Jika gagal, cek huruf, spasi, dan aktivasi akun. Minta bantuan Admin bila lupa password. Jangan mengirim password atau gambar tanda tangan melalui grup umum.']),
('04 · Buka modul surat Asrama','04-menu-monitoring.png',[
'Pada sidebar, ubah Grup Pengguna menjadi Asrama, lalu pilih Surat Pernyataan.',
'Modul menampilkan surat dalam lingkup gedung penugasan SR. Jika sidebar tersembunyi pada HP, buka lewat ikon menu terlebih dahulu.',
'Jika daftar kosong, minta Admin memastikan gedung SR sesuai data penghuni, periode sudah diterbitkan, dan surat sudah dibuat. SR tidak perlu membuat periode atau mengimpor penghuni.']),
('05 · Kenali tab kerja surat','05-tab-navigasi.png',[
'Gunakan Main info untuk informasi utama, Drafting untuk surat yang belum disetujui mahasiswa, Preview untuk peninjauan surat, dan Monitoring sirkulasi surat untuk memantau proses.',
'Untuk pemeriksaan rutin, gunakan Monitoring sirkulasi surat. Tombol Buka Surat pada baris mahasiswa membuka rincian surat.',
'Tab Pekerjaan digunakan untuk melihat hasil proses antrean seperti TTD kolektif dan ekspor ZIP. Letak menu dapat mengikuti lebar layar.']),
('06 · Cari surat dan periksa ruang lingkup','06-cari-surat.png',[
'Buka panel Pencarian dan ekspor surat. Cari berdasarkan nama atau NIM; gunakan filter gedung, blok, prodi, atau angkatan sesuai kebutuhan.',
'Klik Buka Surat pada mahasiswa yang ingin diperiksa. Periksa nama, NIM, gedung, kamar, dan periode sebelum memberi tanda tangan.',
'Gunakan halaman Sebelumnya/Berikutnya bila data lebih dari satu halaman. Klik Reset Filter Surat untuk mengembalikan pencarian, terutama sebelum TTD kolektif.',
'Untuk pengingat melalui aplikasi, klik Kirim Pengingat Massal dan konfirmasi lingkupnya. Pengingat masuk ke notifikasi dashboard mahasiswa yang belum menyetujui, bukan otomatis email/WhatsApp.']),
('07 · Jika teman sekamar belum lengkap TTD','07-menunggu-penghuni.png',[
'Di detail surat, periksa Status Tanda Tangan Teman Sekamar. Semua penghuni kamar wajib lebih dulu menandatangani surat masing-masing.',
'Jika belum lengkap, isian/tombol TTD SR dinonaktifkan. Pada surat yang belum disetujui mahasiswa, bagian TTD SR juga dapat belum muncul.',
'Ingatkan penghuni yang belum selesai melalui saluran resmi. Jangan menandatangani atas nama penghuni. Data penghuni yang salah harus diperbaiki Admin sebelum dilanjutkan.']),
('08 · Periksa surat yang siap ditandatangani','08-surat-siap-ttd.png',[
'Buka surat mahasiswa yang sudah menyetujui. Pastikan seluruh penghuni kamar sudah TTD dan bagian Tanda Tangan Senior Resident dapat digunakan.',
'Tinjau isi bagian A–F serta daftar penghuni. Pada bagian A, nama penghuni yang telah menyetujui ditampilkan menurut urutan persetujuannya.',
'Gunakan Review PDF Surat untuk meninjau susunan surat jika diperlukan. PDF sebelum persetujuan akhir adalah pratinjau, belum PDF final.']),
('09 · Pilihan A: gambar tanda tangan','09-ttd-manual.png',[
'Pada Tanda Tangan Senior Resident, pilih Gambar tanda tangan. Gunakan jari pada HP atau mouse pada komputer untuk menggambar di kanvas.',
'Jika hasil belum benar, klik Hapus Tanda Tangan lalu gambar ulang. Pastikan goresan terlihat dan bukan gambar kosong.',
'Setelah yakin, klik Tandatangani sebagai Senior Resident. Tanda tangan dihubungkan ke akun SR yang sedang login. Tidak perlu memasukkan ulang password pada bagian ini.']),
('10 · Pilihan B: unggah foto tanda tangan','10-upload-ttd.png',[
'Pilih Unggah foto tanda tangan, lalu pilih gambar milik Anda sendiri dalam format PNG, JPG, atau WebP, maksimal 2 MB.',
'Periksa pratinjau agar tanda tangan jelas dan tidak terpotong. Jika berkas ditolak, gunakan gambar yang lebih kecil dengan format yang didukung.',
'Klik Tandatangani sebagai Senior Resident setelah memeriksa surat dan pratinjau. Gambar dan unggah merupakan dua pilihan alternatif; tidak harus dilakukan keduanya.']),
('11 · Pastikan TTD SR tersimpan','11-bukti-ttd-sr.png',[
'Setelah submit, buka kembali surat. Periksa keterangan persetujuan Senior Resident: nama penyetuju serta tanggal/jam harus muncul.',
'Status umum surat dapat masih Disetujui Mahasiswa atau Disetujui Pengelola. Ini wajar jika tahapan unit lain belum lengkap; periksa bukti TTD SR secara khusus.',
'Jika daftar penghuni berubah, surat bisa memerlukan pemeriksaan dan tanda tangan ulang. Ikuti status terbaru dan koordinasikan dengan Admin.']),
('12 · Tanda tangan kolektif','12-ttd-kolektif.png',[
'Pastikan filter pencarian benar. Hapus filter NIM/nama jika ingin memproses seluruh surat yang memenuhi syarat pada lingkup penugasan.',
'Buka Tanda Tangan Kolektif & Generate PDF. Pilih tahap Senior Resident Gedung dan periode yang sesuai. Tahap unit lain bukan untuk akun SR.',
'Gambar atau unggah tanda tangan, baca dan centang pernyataan persetujuan, lalu klik Proses Tanda Tangan Kolektif.',
'Proses berjalan melalui antrean. Hanya surat yang memenuhi syarat diproses, termasuk kelengkapan persetujuan penghuni dan kesesuaian penugasan gedung.']),
('13 · Baca hasil pekerjaan kolektif','13-hasil-kolektif.png',[
'Buka Pekerjaan dan klik Perbarui Pekerjaan. Tunggu status selesai; jangan berulang kali mengirim proses yang sama saat masih mengantre/berjalan.',
'Periksa angka Ditandatangani dan Dilewati beserta Alasan surat dilewati. Status pekerjaan selesai tidak berarti semua surat berhasil ditandatangani.',
'Pada contoh, 2 surat ditandatangani dan 2 dilewati: satu sudah ditandatangani SR dan satu menunggu teman sekamar. Angka Anda mengikuti kondisi data.',
'Jika gagal, catat identitas pekerjaan dan pesan yang muncul, lalu hubungi Admin untuk pemeriksaan/percobaan ulang.']),
('14 · Pantau persetujuan akhir dan PDF','14-review-pdf.png',[
'Kembali ke Monitoring dan klik Perbarui Status. Setelah TTD SR, surat masih perlu persetujuan Bag. Pengelolaan Asrama Dit. ASUS dan persetujuan akhir unit KKA.',
'Setelah tahapan lengkap dan PDF selesai dibuat oleh antrean, status menjadi Selesai. Buka Surat → Review PDF Final untuk melihat dokumen.',
'Klik Unduh PDF Final untuk menyimpan. Periksa nama, penempatan, nomor surat, bagian Mengetahui, nama penyetuju, waktu, serta QR verifikasi.',
'Jika pratinjau tidak tampil di HP, gunakan tombol unduh. Jika belum final, tunggu persetujuan unit/pekerjaan PDF dan perbarui status.']),
('15 · Unduh PDF massal dan rekap','15-unduh-zip.png',[
'Di Monitoring, buka Pencarian dan ekspor surat. Tentukan filter lalu klik Unduh PDF Massal (ZIP). Hanya surat final yang sesuai lingkup akses dan filter yang disertakan.',
'Buka Pekerjaan, klik Perbarui Pekerjaan, dan tunggu proses selesai. Klik Unduh Surat_Asrama_Final.zip, lalu ekstrak berkas ZIP pada perangkat.',
'Jika tidak ada PDF final, selesaikan dahulu tahapan persetujuan unit dan tunggu pembuatan PDF. Tombol ekspor tidak menggantikan persetujuan akhir.',
'Gunakan ekspor Excel pada panel pencarian bila membutuhkan rekap. Simpan hasil unduhan di tempat yang aksesnya terbatas.']),
('16 · Arti status surat dan tindakan SR',None,[
'Draft: surat belum dikirim. Terkirim: surat sudah diterbitkan. Dibaca: mahasiswa sudah membuka surat. Pada ketiganya, tunggu mahasiswa menyelesaikan persetujuan.',
'Disetujui Mahasiswa: mahasiswa sudah menyetujui suratnya. Periksa seluruh teman sekamar sebelum TTD SR; satu mahasiswa selesai belum berarti satu kamar lengkap.',
'Disetujui Pengelola: persetujuan pengelola telah tercatat, tetapi tahapan lain dapat masih diperlukan. Periksa bukti TTD SR dan unit pada detail surat.',
'Selesai: persetujuan akhir dan dokumen final tersedia. Periksa PDF final. Ditolak/Perlu Revisi: baca alasan dan koordinasikan perbaikan dengan Admin/pengelola.',
'Status surat, kelengkapan TTD penghuni, bukti TTD SR, dan status pekerjaan adalah informasi berbeda. Periksa keempatnya agar tidak salah menyimpulkan.']),
('17 · Kendala umum dan solusinya',None,[
'Kode tidak valid/kedaluwarsa: pastikan undangan milik akun tersebut, salin tautan lengkap, dan minta Admin memeriksa atau memperbarui undangan yang belum digunakan. Akun aktif cukup login.',
'Gedung atau surat tidak muncul: periksa grup Asrama, filter, periode yang sudah diterbitkan, serta kecocokan gedung SR dengan penghuni. Perbaikan penugasan dilakukan Admin.',
'Tombol TTD tidak aktif: cek persetujuan seluruh penghuni kamar dan status periode. Jangan mencoba melewati syarat dengan akun orang lain.',
'Kolektif banyak dilewati: baca alasan pada Pekerjaan, periksa filter dan syarat masing-masing surat. Surat yang sudah TTD dapat dilewati tanpa menjadi kegagalan.',
'PDF belum ada: cek persetujuan ASUS, persetujuan akhir KKA, dan antrean PDF. Laporkan nama menu, waktu, identitas pekerjaan/surat, serta pesan kesalahan kepada Admin tanpa membagikan password.']),
('18 · Checklist harian dan bantuan Admin',None,[
'Sebelum TTD: pastikan akun/gedung benar; periode dan kamar sesuai; isi surat ditinjau; semua penghuni kamar sudah TTD; tanda tangan adalah milik sendiri.',
'Sesudah TTD: cek nama dan waktu SR; baca hasil pekerjaan kolektif; tindak lanjuti surat yang dilewati; pantau tahapan unit sampai Selesai; periksa PDF final.',
'Untuk Admin: impor data penghuni lebih dulu, impor akun SR dengan nama gedung yang cocok, lalu unduh undangan pribadi dari Pekerjaan dan bagikan satu undangan kepada pemiliknya. SR melakukan aktivasi sendiri.',
'Keamanan: jaga undangan, password, tanda tangan, serta PDF. Setelah selesai gunakan menu nama pengguna di kanan atas → Logout. Jangan menyebarkan dokumen penghuni ke pihak yang tidak berwenang.',
'Panduan dapat diunduh kembali melalui menu Dokumen setelah login: Panduan SR — Aktivasi, Monitoring, dan Tanda Tangan Surat. Pilih PDF untuk membaca atau Word untuk penyesuaian internal.'])]

config=json.loads(args.content.read_text()) if args.content else {}
if config: sections=config['sections']
guide_title=config.get('title','Panduan SR — Aktivasi, Monitoring, dan Tanda Tangan Surat')
guide_header=config.get('header','PANDUAN SENIOR RESIDENT  |  ASRAMA TELKOM UNIVERSITY')
guide_role=config.get('role','SR')
out=APP/'documents';out.mkdir(exist_ok=True);stem=config.get('stem','Panduan_SR_Aktivasi_Monitoring_dan_TTD_ID');pdf=out/(stem+'.pdf');word=out/(stem+'.docx')
font=APP/'agreement_templates'/'DejaVuSans.ttf'
if not font.exists():font=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
pdfmetrics.registerFont(TTFont('Guide',str(font)))
W,H=595.28,841.89;red=HexColor('#bc1530');ink=HexColor('#14243a');gray=HexColor('#55657a')
style=ParagraphStyle('body',fontName='Guide',fontSize=10.5,leading=15,textColor=ink,spaceAfter=9)
c=canvas.Canvas(str(pdf),pagesize=(W,H));c.setTitle(guide_title);c.setAuthor('Dashboard Pengkar · Panduan Pengguna')
doc=Document();sec=doc.sections[0];sec.page_width=Inches(8.27);sec.page_height=Inches(11.69);sec.top_margin=sec.bottom_margin=Inches(.65);sec.left_margin=sec.right_margin=Inches(.65)
doc.styles['Normal'].font.name='Calibri';doc.styles['Normal'].font.size=Pt(11)
doc.styles['Normal'].paragraph_format.space_after=Pt(8)
header=sec.header.paragraphs[0];header.text=guide_header;header.runs[0].font.size=Pt(9);header.runs[0].font.color.rgb=RGBColor.from_string('BC1530')
sec.footer.paragraphs[0].text='Edisi 1.0 · 3 Desember 2026 · Gambar menggunakan data simulasi'
for n,(title,img,paras) in enumerate(sections,1):
 c.setFillColor(red);c.rect(0,H-10,W,10,fill=1,stroke=0);c.setFont('Guide',8);c.drawString(40,H-32,guide_header)
 y=H-65
 heading=Paragraph(escape(title),ParagraphStyle('title',fontName='Guide',fontSize=18,leading=23,textColor=ink));_,h=heading.wrap(W-80,100);heading.drawOn(c,40,y-h);y-=h+17
 doc.add_heading(title,level=1)
 for i,text in enumerate(paras,1):
  line=f'{i}. {text}';p=Paragraph(escape(line),style);_,h=p.wrap(W-80,H);p.drawOn(c,40,y-h);y-=h+9;doc.add_paragraph(line)
 if img:
  path=args.screenshots/img
  if not path.is_file():raise FileNotFoundError(path)
  iw,ih=Image.open(path).size;avail=y-74;scale=min((W-80)/iw,avail/ih);dw,dh=iw*scale,ih*scale
  if avail<100:raise RuntimeError(f'Not enough room: {title}')
  c.drawImage(str(path),(W-dw)/2,y-dh,width=dw,height=dh,mask='auto');y-=dh+15
  c.setFont('Guide',8);c.setFillColor(gray);c.drawString(40,y,'Gambar aplikasi · Data simulasi · Tampilan mengikuti hak akses '+guide_role)
  # Reserve space for text and caption; avoid tall images spilling to an extra page.
  maxh=4.4 if len(paras)>=4 else 5.1
  width=min(6.9,maxh*iw/ih);doc.add_picture(str(path),width=Inches(width));cap=doc.add_paragraph('Gambar aplikasi — data simulasi.');cap.runs[0].italic=True;cap.runs[0].font.size=Pt(9)
 c.setStrokeColor(HexColor('#dbe2ea'));c.line(40,48,W-40,48);c.setFont('Guide',8);c.setFillColor(gray);c.drawString(40,33,'Edisi 1.0 · 3 Desember 2026 · Data simulasi');c.drawRightString(W-40,33,f'{n} / {len(sections)}');c.showPage()
 if n<len(sections):doc.add_page_break()
c.save();doc.save(word)
export=Path('/workspace/outputs')/config.get('output_dir','panduan_sr');export.mkdir(parents=True,exist_ok=True)
for p in [pdf,word]:shutil.copy2(p,export/p.name);print(f'{p.name}: {p.stat().st_size:,} bytes')
