# Surat Pernyataan & Kesepahaman Penghuni Asrama

Modul terpadu FastAPI/SQLite + React/Tailwind. Tidak memakai aplikasi atau login terpisah. Menu: **Grup Asrama → Surat Pernyataan**. Role mahasiswa langsung membuka Surat Saya setelah login.

## Antrean persetujuan

Seluruh penghuni sekamar harus menyetujui surat masing-masing sebelum SR menandatangani. Tahap SR tetap wajib meskipun gedung belum memiliki penugasan SR. Admin dapat memeriksa penugasan di **Penugasan Gedung**.

Akun Pengelola Asrama langsung membuka **Surat Pernyataan** sebagai satu-satunya menu utama. Daftar hanya menampilkan surat yang sudah ditandatangani penghuni dan SR. Filter **Tanda tangan pengelola** membedakan surat yang sudah dan belum ditandatangani pengelola.

Di **Monitoring**, pilih **Menunggu TTD Pengelola** untuk Pengelola Asrama DIT ASUS. Setelah pengelola menandatangani, pilih **Persetujuan akhir PKKM DIT KKA** dari akun operator akhir yang ditugaskan. Persetujuan akhir memulai pembuatan PDF. Surat selesai tetap tersimpan.

Jumlah antrean mencakup semua periode aktif dalam penugasan. Daftar diperbarui setiap 30 detik saat halaman terlihat dan tidak sedang membuka surat. Untuk tanda tangan kolektif, pilih antrean, periode, dan filter yang sesuai. Sistem memeriksa ulang susunan penghuni dan tanda tangan saat memproses setiap surat.

### Jika akun DIT ASUS menampilkan nol surat dan tidak ada antrean

Masuk sebagai Super Admin dan buka **Surat Pernyataan → Penugasan Gedung**. Pilih username resmi unit pada **Akun pengelola**. Gunakan **Tetapkan DIT ASUS untuk semua gedung** dan konfirmasikan. Tindakan ini mengganti penugasan akun tersebut dan mencakup gedung baru secara otomatis. Jangan menekan tombol simpan penugasan manual setelahnya. Di akun unit, tekan **Periksa ulang penugasan** atau **Perbarui Status**, lalu buka **Menunggu TTD Pengelola**.

Penugasan pusat disimpan berdasarkan ID akun. Untuk mengganti cakupannya, simpan daftar gedung tertentu melalui formulir manual. Untuk mencabutnya, kosongkan daftar lalu simpan. Perubahan penugasan tidak mengubah tanda tangan yang sudah tersimpan.

## Panduan admin

1. Buka **Template**. Template awal diambil dari `Kesepakatan_Penghuni_Asrama_Telkom_University.docx`. Baca semua klausul dan catatan adaptasi surat individual. Dokumen sumber berbentuk satu kamar/empat orang; modul menerbitkan satu surat untuk setiap mahasiswa. Isian otomatis: `{nama}`, `{NIM}`, `{prodi}`, `{gedung}`, `{kamar}`, `{periode}`, `{tanggal}`. Lampiran teknis harus dimasukkan ke isi template sebelum terbit. Simpan perubahan template.
2. Buka **Periode**, pilih template dan buat periode, misalnya 2026/2027 Semester Ganjil. Nama dan template periode dapat diedit selama Draft.
3. Buka **Penghuni**, pilih periode Draft, unduh Template Penghuni Excel. Isi NIM sebagai teks, Nama, Program Studi, Gedung, Blok, Kamar, Angkatan. NIM/nama/prodi/gedung/kamar wajib (nama/prodi boleh ditarik dari tabel mahasiswa/master bila opsi tersebut dipilih; identitas kosong atau bertentangan tidak ditebak). Maksimal 10 MB dan 10.000 baris. Pilih file, periksa jumlah dan contoh, lalu **Impor ... Penghuni ke Antrian**. Pantau Pekerjaan sampai selesai. Jika sumber salah dan job gagal, admin dapat membatalkan job impor, memperbaiki file lalu mengimpor lagi. Baris yang sudah diproses tidak dibatalkan otomatis; periksa roster dan gunakan Keluarkan dari Periode untuk penghuni yang tidak semestinya masuk, selama periode masih Draft. Impor memperbarui roster berdasarkan NIM dan memasukkannya ke periode; nama akun mahasiswa terhubung mengikuti koreksi nama oleh admin. Snapshot surat lama tidak berubah. Impor tidak menebak gedung atau kamar dari kegiatan.
4. Siapkan akun mahasiswa. Akun yang sudah memiliki role Mahasiswa Penghuni dengan username NIM otomatis dihubungkan saat impor. Untuk GD. SEBELAS (11), GD ENU (D), dan GD FANI (E), Super Admin dapat memilih periode di **Penghuni** lalu menekan **Buat akun & unduh Excel**. Setiap unduhan membuat maksimal 200 akun baru bagi penghuni aktif yang gedungnya cocok pada periode dan data terkini. Ulangi jika diperlukan. Akun yang sudah ada dilewati dan undangan lama untuk akun baru dibatalkan. File hanya tersedia saat pembuatan. Simpan secara aman, berikan masing-masing password hanya kepada pemilik NIM, lalu hapus file setelah distribusi. Jika unduhan hilang, gunakan reset individual. Penghuni masuk dengan NIM dan password awal, kemudian wajib membuat password pribadi minimal 12 karakter sebelum mendapat akses. Untuk akun lain, klik **Buat Undangan Aktivasi Massal**. Pada Pekerjaan, unduh CSV undangan privat. Bagikan setiap tautan hanya kepada pemilik NIM melalui saluran resmi. Jangan membagikan seluruh CSV kepada mahasiswa. Membuat undangan baru pada waktu berikutnya menggantikan tautan lama yang belum dipakai. Tautan berlaku 7 hari dan sekali pakai; mahasiswa memilih password sendiri. Tidak ada password bersama. Untuk penanganan individual tersedia **Aktifkan / Reset Akun**; reset mencabut sesi sebelumnya. Nonaktifkan Akun mencabut akses tanpa menghapus surat. Daftar akun petugas tidak memuat ribuan akun mahasiswa; kelola penghuni melalui tabel berhalaman pada modul ini. Akun mahasiswa juga dapat dibuat melalui Pengaturan Admin dengan role Mahasiswa Penghuni dan username NIM. Jika akun dibuat setelah impor, hubungan penghuni dilengkapi saat login pertama atau penyiapan undangan berikutnya.
5. Buka **Penugasan Gedung**, siapkan tiga akun terpisah dengan role Operator Asrama. Centang **Senior Resident Gedung (SR)** untuk akun SR. Untuk akun pengelola, centang **Penanda tangan Pengelola Asrama**; untuk operator akhir biarkan tidak dicentang. Masukkan nama gedung persis sesuai roster (pisahkan dengan koma). Akun pengelola menandatangani, akun operator memberi persetujuan akhir. Admin dapat menjalankan kedua tahap secara eksplisit dan tercatat. Pengelola tanpa gedung tidak dapat melihat surat apa pun. Kosongkan daftar untuk mencabut akses. Ini tidak mengubah izin kegiatan Asrama yang sudah ada.
6. Kembali ke **Periode**, klik **Terbitkan Surat**, lalu konfirmasi. Surat dapat disiapkan sebelum semua akun aktif; jumlah yang masih perlu aktivasi ditampilkan. Notifikasi dashboard tersedia setelah penghuni mengaktifkan akun. Undangan aktivasi dapat dibuat kembali dari periode terbit bila diperlukan. Impor yang belum selesai/gagal harus diselesaikan lebih dulu. Roster setiap periode menyimpan penempatan sendiri; impor semester lain tidak mengganti kamar pada periode yang sedang diterbitkan. Template dan identitas disalin sebagai snapshot; perubahan berikutnya tidak mengubah surat terbit.
7. Pantau **Monitoring** dan **Pekerjaan**. Penerbitan dan notifikasi berjalan bertahap. Status Draft baru menjadi Terkirim setelah notifikasi dashboard tercatat. Bukan email/WhatsApp.
8. Untuk surat Ditolak/Perlu Revisi, buka surat, isi perbaikan dan alasannya, lalu **Terbitkan Revisi Baru**. Versi lama, alasan, dan bukti persetujuan tetap tersimpan; gunakan Buka Versi Sebelumnya pada surat revisi untuk memeriksanya. Versi baru memerlukan pembacaan dan persetujuan baru. Surat Selesai tidak diedit atau diterbitkan ulang melalui alur ini.

## Panduan mahasiswa

1. Jika menerima undangan, buka tautan pribadi dan buat password minimal 12 karakter. Setelah aktivasi, login pada aplikasi yang sama menggunakan NIM dan password tersebut.
2. Buka **Asrama → Surat Pernyataan → Surat Saya** (terbuka otomatis bagi role mahasiswa). Notifikasi dashboard menunjukkan surat yang tersedia/pengingat saat modul dibuka atau diperbarui. Halaman mahasiswa tidak melakukan polling terus-menerus; gunakan Perbarui Status jika diperlukan. Mahasiswa hanya dapat melihat suratnya sendiri, bukan data kegiatan atau kasus PPKPT.
3. Klik **Buka Surat**. Gulir **area isi surat**, bukan hanya halaman browser, sampai akhir. Centang **setiap poin kesepakatan**, lalu **Saya telah membaca dan memahami isi surat ini**. Semua poin divalidasi juga di server dan dicatat dalam audit; poin pendek tetap wajib dicentang.
4. Pilih **Gambar tanda tangan** (jari/mouse pada kanvas) atau **Unggah foto tanda tangan** (PNG/JPG/WebP maksimal 2 MB), lalu **Submit Persetujuan**. Mahasiswa tidak lagi memasukkan ulang password untuk persetujuan surat. Login tetap memakai akun masing-masing. Bukti baca berlaku 30 menit dan hanya bisa dipakai sekali untuk pengguna, surat, dan hash yang sama.
5. Jika ada kesalahan data atau isi surat, hubungi pengelola asrama sebelum menyetujui. Form alasan penolakan dan tombol Tolak / Ajukan Perbaikan tidak ditampilkan pada akun mahasiswa.
6. Pantau **Status Tanda Tangan Teman Sekamar**: hanya nama dan sudah/belum menandatangani, tanpa akses ke surat pribadi teman. Mahasiswa tidak melihat kartu statistik monitoring. Gunakan **Review PDF Surat** untuk memeriksa tata letak, lalu unduh pratinjau bila perlu. Pratinjau diberi label belum final dan tidak memiliki QR pengesahan. Setelah seluruh penghuni kamar menandatangani, pengelola menandatangani dan operator memberi persetujuan akhir; barulah PDF final dibuat oleh worker. PDF memuat posisi tanda tangan penghuni dalam grid dua kolom, area pengelola/operator, waktu WIB, dan QR. Tekan **Perbarui Status** bila perlu. Saat status **Selesai**, buka surat dan pilih **Unduh PDF Final**. Unduhan memakai file tersimpan, bukan membuat PDF ulang.
7. Ganti password melalui **Pengaturan** bila diperlukan. Logout setelah memakai perangkat bersama.

## Panduan pengelola

- Role: Operator Asrama, dengan penugasan gedung dari Super Admin.
- Monitoring hanya menampilkan surat pada gedung tugas. Tersedia filter periode, gedung, blok, prodi, angkatan, status, pencarian nama/NIM, dan paginasi 10/50/100.
- Ringkasan memakai agregasi SQL: total, mahasiswa yang menyetujui versi terkini, persentase, belum dibaca, ditolak/perlu revisi; jumlah Selesai ditampilkan terpisah. Persetujuan mahasiswa dapat masih menunggu tinjauan akhir. Semua angka mengikuti filter.
- Pengelola penanda tangan membuka surat **Disetujui Mahasiswa**, memeriksa status seluruh penghuni kamar, lalu gambar/unggah tanda tangan dan **Tandatangani sebagai Pengelola**. Operator hanya dapat **Setujui Akhir** setelah semua penghuni dan pengelola menandatangani. Operator dapat memilih **Perlu Revisi** atau **Tolak** dengan alasan. Penolakan/revisi wajib beralasan. Persetujuan akhir masuk antrian PDF; status menjadi Selesai setelah PDF tersimpan.
- **Kirim Pengingat Massal** menargetkan Terkirim/Dibaca sesuai filter, maksimal satu job per akun/filter/jam. Ditolak/Perlu Revisi tidak dikirimi pengingat persetujuan. Batch dashboard maksimal 50 penerima, jeda bawaan 1 detik. Tidak mengirim email/WhatsApp.
- **Ekspor Excel** dan **Unduh PDF Massal (ZIP)** membuat job. Ambil hasil pada **Pekerjaan**. ZIP hanya memuat surat Selesai dalam cakupan. Akses unduhan diperiksa ulang; jika penugasan gedung dicabut, ekspor lama tidak dapat diunduh pengelola tersebut.
- **Lihat Audit Trail** pada surat menampilkan aksi, aktor, waktu, IP, dan user agent. Tidak ada menu edit/hapus audit.

## Operator: periode dan penghuni tambahan

- **Periode → Nonaktifkan/Aktifkan Periode Gedung Tugas** hanya memengaruhi gedung penugasan operator tersebut. Admin mengontrol status global. Jika admin menonaktifkan global, operator perlu meminta admin mengaktifkan kembali. Periode nonaktif tetap bisa dibaca dan PDF tersimpan tetap bisa diunduh; persetujuan dan impor baru diblokir. Pekerjaan finalisasi yang sudah mendapat persetujuan operator boleh menyelesaikan PDF tersimpan.
- **Penghuni → Tambah Penghuni** atau impor Excel/CSV dapat digunakan pada periode **Draft** maupun **Published** yang aktif. Pada Published, hanya penghuni baru yang diizinkan; surat serta notifikasi dibuat otomatis lewat antrian. Identitas/penempatan surat terbit tidak ditimpa. Akun/undangan mahasiswa baru tetap disiapkan admin.
- Penghuni baru dalam kamar membuat SR dan pengelola perlu menandatangani ulang surat yang masih menunggu operator, setelah semua penghuni terbaru menyetujui. Surat yang sudah Selesai dan PDF lama tetap utuh. Saat impor masih antre, persetujuan pengelola/operator diblokir; saat PDF kamar sedang difinalisasi, penambahan penghuni kamar menunggu PDF selesai.
- Penugasan operator diperiksa di API dan diperiksa ulang oleh worker. Operator tidak dapat memasukkan NIM/gedung milik penugasan lain atau mengubah penghuni yang sudah terdaftar pada periode Published.

## Struktur teknis dan migrasi

Penugasan lama menjadi operator akhir; admin perlu menetapkan akun pengelola penanda tangan. Job PDF lama yang belum final dan belum mendapat persetujuan operator dibatalkan dengan audit; surat harus melewati tanda tangan kamar/pengelola dan persetujuan operator dahulu. PDF final lama tidak diubah.

Migrasi additive/idempotent ada pada `agreements_core.initialize`, dipanggil saat aplikasi mulai. Tidak menghapus data lama. Model input Pydantic mengikuti pola API lama; query SQLite memakai parameter. Role mahasiswa disimpan sebagai `users.role=viewer` dan `dashboard_role=mahasiswa`, mengikuti pola role tambahan yang sudah ada tanpa mengubah CHECK legacy. Hanya Super Admin dapat membuat/menetapkan role ini. Guard sesi menutup endpoint bisnis lama dari akun mahasiswa; `/api/dashboard` untuk mahasiswa hanya berisi profil dan array bisnis kosong.

| Tabel | Fungsi |
| --- | --- |
| aa_templates | Template dan nomor versi; template awal dari dokumen sumber |
| aa_periods / aa_period_buildings | Status penerbitan, snapshot template, aktif global dan aktif per gedung |
| aa_residents / aa_enrollments | Identitas penghuni serta snapshot roster/penempatan khusus setiap periode |
| aa_manager_buildings | Batas gedung dan jenis tugas: signer=2 SR, signer=1 pengelola, signer=0 PKKM DIT KKA |
| aa_letters | Snapshot isi dan identitas, versi, status, nama/waktu persetujuan, SHA-256, lokasi/hash PDF dan token QR |
| aa_signatures | Gambar PNG privat yang telah dinormalisasi, metode draw/upload, hash gambar dan hash isi surat; append-only |
| aa_receipts | Bukti selesai membaca berumur pendek, terikat akun/surat/hash dan sekali pakai |
| aa_invitations | Hash token aktivasi, kedaluwarsa dan penanda pemakaian |
| aa_notifications | Notifikasi dashboard per penerima/surat/job |
| aa_jobs | Antrian persisten, lease, cursor batch, percobaan, progres, dan hasil ekspor |
| aa_limits | Batas konfirmasi password dan aktivasi/verifikasi publik |
| aa_audit | Log append-only berantai SHA-256, tanpa endpoint pengubahan/penghapusan |

Index mencakup NIM, periode/status, gedung/periode/status, penghuni, filter gabungan, antrian, notifikasi dan audit. Data surat/table dipaginasi di SQL; dashboard menghitung dengan COUNT/SUM, bukan memuat 6.000 surat ke browser.

### Route utama

Semua route di bawah berawalan `/api/asrama-agreements` dan memakai Bearer sesi login yang sama, kecuali aktivasi/verifikasi publik.

| Route | Akses / tujuan |
| --- | --- |
| GET /config, /letters | Admin semua; pengelola gedung tugas; mahasiswa surat sendiri |
| GET/POST /templates, PUT /templates/{id} | Admin |
| POST /periods, PUT /periods/{id} | Admin; edit hanya Draft |
| POST /residents/import | Admin/operator gedung; impor Draft atau penghuni baru Published aktif |
| PUT /periods/{id}/activity | Admin global; operator gedung penugasan |
| GET /residents | Admin/operator; roster paginasi sesuai gedung |
| POST /residents/{id}/account | Admin; aktivasi atau reset individual |
| GET/PUT /managers | Admin; penugasan gedung |
| POST /periods/{id}/invitations | Admin; antre undangan aktivasi |
| POST /activate | Publik bertoken sekali pakai; menetapkan password sendiri |
| POST /periods/{id}/publish | Admin; antre penerbitan |
| POST /letters/{id}/open | Pemilik/pengelola gedung/admin; mencatat akses baca |
| POST /letters/{id}/reading-complete, /accept, /reject | Mahasiswa pemilik; accept wajib receipt, seluruh checklist, serta signature berisi method draw/upload dan image data URL |
| POST /letters/{id}/manager-sign | Pengelola penanda tangan gedung/admin; gambar TTD wajib dan semua penghuni sudah menandatangani |
| POST /letters/{id}/review | Operator gedung/admin; gambar TTD wajib, persetujuan akhir menunggu tanda tangan lengkap dan roster tidak berubah |
| POST /letters/{id}/preview, GET /letters/{id}/preview/{job} | Pemilik/petugas berwenang; preview privat melalui antrian |
| POST /letters/{id}/reissue | Admin; versi baru untuk surat yang ditolak/perlu revisi |
| GET /letters/{id}/pdf, /audit | PDF untuk pemilik/pengelola/admin; audit untuk pengelola/admin |
| GET /notifications | Mahasiswa pemilik |
| POST /reminders, /exports; GET /jobs | Admin/pengelola; selalu dibatasi cakupan |
| POST /jobs/{id}/retry | Admin, hanya job gagal |
| POST /jobs/{id}/cancel | Admin; job impor/undangan/pengingat/ekspor yang masih antre atau gagal |
| DELETE /periods/{id}/residents/{resident_id} | Admin; keluarkan dari periode Draft tanpa menghapus akun/riwayat |
| GET /jobs/{id}/download | Admin atau pemilik job yang masih berwenang; undangan hanya admin |
| GET /verify/{token} | Publik; nomor, periode, waktu final, hash dan status integritas saja |

Halaman QR: `/asrama/verify/{token}`. Halaman aktivasi: `/asrama/activate/{token}`; masih pada aplikasi/server yang sama. Tidak menampilkan NIM/nama/kamar pada verifikasi publik. Token undangan disamarkan pada access log Uvicorn; konfigurasikan pula log proxy/edge agar tidak menyimpan tautan aktivasi. Header cache pribadi/no-store dan no-referrer diterapkan pada alur surat/aktivasi. Token QR acak 192 bit, tidak memakai ID surat saja.

### Worker, storage, dan konfigurasi Render

Worker berjalan sebagai satu thread background pada lifecycle FastAPI yang sama; cocok dengan konfigurasi Render saat ini `--workers 1`. Tidak membutuhkan Redis/Celery. Queue memakai SQLite persisten dengan claim transaksi `BEGIN IMMEDIATE`, lease 300 detik, maksimal 5 percobaan per batch dengan backoff, cursor tersimpan, dan deduplikasi. Job running yang terputus dapat dilanjutkan setelah lease berakhir. Batch sukses mengatur ulang percobaan. Tidak menggunakan FastAPI BackgroundTasks yang hilang saat restart.

| Job | Pemrosesan |
| --- | --- |
| import | Maksimal 100 penghuni per batch; payload roster dilepas setelah berhasil |
| invite | Maksimal 50 penghuni per batch; token sekali pakai dan CSV privat |
| publish | Maksimal 100 surat per batch; satu versi terkini per penghuni/periode |
| notify | Maksimal 50 penerima per batch; idempotent per surat/job |
| preview | PDF pratinjau privat tanpa QR pengesahan; tidak mengubah status surat |
| pdf | Satu surat yang sudah disetujui seluruh penghuni, pengelola, dan operator; file atomic, hash disimpan, status final sesudahnya |
| xlsx | Background, write-only workbook; query cursor/fetchmany 100 |
| zip | Maksimal 25 PDF tersimpan per batch; tidak merender PDF ulang; resume tanpa duplikasi nama |

- `PKKM_DB_PATH`: tetap database aplikasi. Migrasi dijalankan otomatis saat startup.
- `AA_STORAGE_DIR`: opsional; bawaan direktori `asrama-agreements-storage` di sebelah SQLite. Dengan `PKKM_DB_PATH=/var/data/pkkm.sqlite3`, PDF/ekspor/undangan ikut disk persisten `/var/data/asrama-agreements-storage`. Tidak dipasang ke `/static`. Root storage diberi mode 0700. Lokasi di dalam static/public ditolak; direktori bawaan juga diabaikan Git agar data penghuni tidak ikut commit.
- `PKKM_PUBLIC_URL`: alamat HTTPS resmi untuk QR dan undangan; bawaan `https://pengkar-pkkm.onrender.com`. Jika domain diganti, atur nilai ini sebelum penerbitan. Link yang sudah masuk PDF tetap mengikuti alamat saat dibuat.
- `AA_WORKER_ENABLED=1`: bawaan; set 0 hanya untuk pengujian/worker manual.
- `AA_NOTIFICATION_BATCH_DELAY=1`: jeda detik per batch notifikasi; 0 dipakai hanya pada benchmark lokal.
- Instal dependensi `pip install -r requirements.txt`, frontend `npm ci && npm run build`. Bundle frontend terbaru disertakan dalam commit sesuai pola deployment proyek.
- Backup harus mencakup SQLite **dan seluruh storage**, dengan retensi dan pembatasan akses institusi. Siapkan kapasitas disk untuk 6.000 PDF final beserta ekspor; kapasitas disk persisten berbeda dari RAM paket compute. Tentukan kebijakan pembersihan ekspor/undangan lama; kedaluwarsa token tidak otomatis menghapus CSV yang telah diunduh. Hindari menyalin storage atau CSV undangan ke repository publik.

### Integritas dan audit

Snapshot canonical JSON berisi isi, judul, identitas, periode, nomor surat, versi, dan waktu terbit. SHA-256 dihitung saat penerbitan dan disalin menjadi accepted_hash saat persetujuan. Sebelum membaca/menyetujui/finalisasi/unduh, integritas diperiksa. Trigger database menolak pengubahan isi yang sudah disetujui dan menolak pengubahan surat final. Revisi membuat baris baru, bukan menimpa bukti lama.

Audit mencatat aksi bisnis serta akses endpoint modul yang terautentikasi (tanpa body password, token, atau query pencarian). Audit menyimpan aktor, aksi, waktu UTC, IP dari koneksi yang diproses Uvicorn, user agent, detail non-password, hash entri dan hash sebelumnya. Trigger menolak UPDATE/DELETE audit. Log aplikasi tidak dapat diedit/dihapus dari UI/API; pengamanan administrator database dan backup di luar aplikasi tetap menjadi tugas pengelola infrastruktur. Jangan mempercayai header IP buatan klien; atur trusted proxy Uvicorn sesuai deployment.

Ini mencatat persetujuan elektronik mahasiswa melalui akun login dan gambar tanda tangan; tidak menambahkan layanan tanda tangan elektronik tersertifikasi. Pengaturan dasar hukum pemrosesan, pemberitahuan privasi, masa simpan, akses petugas, dan respons insiden harus ditetapkan institusi sesuai UU PDP. Kontrol teknis modul tidak menggantikan kebijakan tersebut.

## Seeder dan pengujian

Seeder **tidak dijalankan pada startup atau deployment**. Skrip menolak database yang sudah ada, path `/var/data`, atau nama yang tidak mengandung test/demo/simulasi. Semua identitas simulasi; fixture memakai password/hash bersama hanya pada lab terpisah untuk mempercepat pengujian. Akun produksi memakai aktivasi privat atau password individual.

```sh
# Hanya lab lokal; pilih password demo sendiri. Jangan gunakan database produksi.
export AA_DEMO_PASSWORD='Ganti-dengan-password-lab-anda'
python scripts/seed_agreements.py --database /tmp/agreements-demo.sqlite3 --students 6000 --run-jobs
python -m unittest discover -s tests -v
# Opsional: Playwright + Chromium terpasang (hanya lab localhost)
python scripts/check_agreements_browser.py
npm run test:imports
npm run build
```

Seeder membuat Super Admin `demo-admin`, pengelola `demo-manager` dan operator `demo-operator` untuk Gedung A, dan 6.000 akun mahasiswa/NIM `990000000001` s.d. `990000006000`. Hasil benchmark ditulis di sebelah database sebagai `.benchmark.json`. Jangan memaparkan lab dengan kredensial demo ke internet.

Uji lokal 6.000 penghuni: penerbitan request 202 sekitar 7,1 ms, 182 batch penerbitan/notifikasi sekitar 1,39 detik (jeda notifikasi sengaja 0), monitoring 10 baris median sekitar 11,6 ms, maksimum sekitar 19,1 ms pada 15 permintaan. Query gedung menggunakan covering index. Ini pengujian dataset lokal, bukan uji 6.000 login serentak atau jaminan waktu pada Render. Lakukan uji beban lingkungan staging sebelum peluncuran penuh.

Test otomatis mencakup alur status, bukti baca/password, batas konfirmasi, replay, isolasi antarmahasiswa/gedung, endpoint lama, ekspor, pencabutan gedung, audit/hash, template baru, revisi, undangan sekali pakai, QR minimal, PDF rusak, unduh tanpa regenerasi, deduplikasi pengingat dan pemulihan job. Pemeriksaan browser memakai data simulasi pada database sementara.

Verifikasi penyesuaian 3 Desember 2026: 92 test backend dan 57 test frontend lulus; browser menguji checklist tiap poin, review/unduh PDF pratinjau, tanda tangan pengelola terpisah dari operator, unduh PDF/ZIP final, toggle periode per gedung, serta input penghuni baru saat Published. Dataset simulasi 6.000 penghuni menghasilkan 6.000 surat Terkirim dalam 182 batch; median monitoring 10 baris sekitar 13,86 ms pada lab lokal. Surat final legacy dan bukti lama tidak ditulis ulang.

Perbaikan impor: pemilih file Excel/CSV selalu bisa digunakan sebelum periode dipilih. File tetap divalidasi dan impor hanya dapat dikirim ke periode aktif Draft/Published. Panel menampilkan instruksi saat belum ada file, kesalahan file di dekat pemilih, dan nama/status periode tujuan. Impor ulang melewati data identik tanpa membuat akun/surat ganda; pada Published, data lama yang berbeda ditolak dengan baris/NIM yang perlu diperiksa. Draft dapat dikoreksi oleh operator sesuai gedung tugas. Worker menangani dua unggahan identik yang antre bersamaan secara idempotent.

Checklist template standar mengikuti enam bagian A–F (satu persetujuan per bagian, mencakup seluruh isi bagiannya). Bagian A menampilkan tabel Nama lengkap, NIM dan Program Studi/Fakultas hanya bagi penghuni sekamar yang sudah menyetujui, terurut waktu persetujuan server; nama pertama yang setuju menjadi nomor 1. Daftar merupakan data turunan bukti persetujuan, bukan pengubahan snapshot isi surat. PDF pratinjau memakai daftar berjalan; PDF final dan tabel A surat final memakai roster yang dibekukan saat pengelola menyetujui. Template standar yang belum dimodifikasi diperbarui dari DOCX; template kustom dan snapshot surat terbit tidak ditimpa. Template kustom tanpa struktur A–F tetap memakai checklist paragraf.

Tanda tangan mahasiswa disimpan di tabel privat aa_signatures, bukan static/public. API memvalidasi format sebenarnya, ukuran maksimal 2 MB, resolusi maksimal 4096 piksel/8 MP, serta gambar tidak kosong; gambar dinormalisasi menjadi PNG tanpa metadata EXIF. Audit mengikat hash gambar, hash isi surat, akun, metode, dan waktu. Gambar ditampilkan pada posisi penghuni dalam PDF; berkas final lama tidak dirender ulang. GET /letters/{id}/signature memerlukan sesi dan akses surat, dan tidak membuka akses unduh tanda tangan teman sekamar. Pengelola dan operator tetap memakai konfirmasi password pada tahap mereka.

Navigasi surat menggunakan tab Main info, Drafting, Preview, dan Monitoring sirkulasi surat. Drafting hanya memuat surat yang belum disetujui mahasiswa; Preview membuka review PDF. Pilihan Periode/Status/Baris per halaman pada area lama dihapus; staf tetap memiliki pencarian dan ekspor dalam panel lipat.

Untuk mengulang pengujian dummy, Admin membuka Penghuni → Reset Semua Data Penghuni, mengetik RESET SEMUA DATA PENGHUNI dan mengonfirmasi password Admin. Semua keanggotaan penghuni pada modul surat dikosongkan dan seluruh periode lama diarsipkan/dinonaktifkan. Akun login, template, penugasan gedung, dokumen, tanda tangan dan audit lama tetap tersimpan; reset tidak mengubah data kegiatan, survei, kasus PPKPT, atau data master mahasiswa. Buat periode dengan nama baru lalu impor ulang untuk memulai dari awal. Reset menunggu seluruh pekerjaan antrian selesai; pekerjaan gagal dibatalkan agar tidak menerbitkan ulang periode arsip.

Tautan aktivasi umum mahasiswa: /asrama/aktivasi. Admin dapat menyalinnya dari Penghuni → Salin Link Aktivasi NIM. Mahasiswa mengisi NIM dan kode aktivasi pribadi (bagian terakhir tautan undangan), lalu menetapkan password sendiri minimal 12 karakter. Admin membuat kode melalui Buat Undangan Aktivasi Massal dan membagikan setiap kode/tautan hanya kepada pemilik NIM. Kode wajib cocok dengan NIM, berlaku sekali selama 7 hari, dan tidak dapat dipakai mengambil alih akun aktif.

TTD pengelola dan Admin KKA kini menggunakan gambar melalui kanvas atau unggahan PNG/JPG/WebP (maksimal 2 MB), menggantikan konfirmasi password pada penandatanganan/review surat. Setiap gambar dinormalisasi dan disimpan sebagai bukti append-only pada aa_staff_signatures, terikat akun, isi surat, tahap, waktu dan hash roster. PDF menampilkan gambar sesuai posisi pengelola dan Admin KKA; surat final lama tidak diubah.

Monitoring → Tanda Tangan Kolektif & Generate PDF: pilih tahap dan periode, periksa pencarian yang sedang aktif, gambar/unggah tanda tangan, centang persetujuan kolektif, lalu Proses. Daftar target dan hash isi dibekukan saat enqueue; worker memeriksa ulang hak gedung, kelengkapan penghuni dan pengelola, periode, roster serta versi surat. Pemrosesan maksimal 25 surat per batch. Pekerjaan menampilkan jumlah ditandatangani/dilewati dan alasan (maksimal 20 contoh). Tahap Admin KKA otomatis mengantrekan PDF final per surat. Admin dapat membatalkan sisa job kolektif ketika queued; surat yang sudah disahkan tetap tersimpan. Penugasan/role yang dicabut sebelum batch berjalan menyebabkan surat dilewati. Bukti gambar batch dan hasil per surat disimpan terpisah dari payload antrian.

Area PDF kini berjudul Mengetahui. Posisi tanda tangan: Senior Resident Gedung sesuai penempatan, Bag. Pengembangan Karakter dan Kesejahteraan Mahasiswa Dit. KKA (tahap operator), dan Bag. Pengelolaan Asrama Dit. ASUS (tahap manager). Admin menugaskan akun Operator Asrama sebagai Senior Resident melalui checkbox Senior Resident Gedung (SR) pada Penugasan Gedung; penugasan SR dan pengelola saling eksklusif per akun. SR dapat TTD manual/upload satuan atau kolektif. Untuk gedung yang memiliki penugasan SR, persetujuan akhir mensyaratkan TTD SR untuk roster terkini. Gedung lama tanpa penugasan SR tetap mengikuti alur sebelumnya; posisi SR tidak diisi dengan TTD pihak lain. PDF final lama tetap tidak ditulis ulang.

Pembuatan petugas massal: Admin → Penugasan Gedung → Buat Akun Pengelola & SR untuk 18 Gedung. Periksa 18 nama gedung satu per baris (harus sama dengan roster), jumlah SR default 6 per gedung, centang persetujuan lalu Buat 109 Akun Petugas. Job membuat pengelola.asrama dengan penugasan seluruh 18 gedung sebagai Bag. Pengelolaan Asrama Dit. ASUS; sr.gd01.01 hingga sr.gd18.06 ditugaskan sebagai SR untuk gedung pada urutan baris masing-masing. Password awal acak hanya untuk akun pengelola; SR menerima tautan aktivasi pribadi untuk membuat password sendiri. Pemrosesan 5 akun per batch; hash dihitung sebelum transaksi tulis agar tidak menahan login. Pekerjaan → unduh CSV privat setelah selesai, lalu bagikan hanya baris akun pemiliknya. Username yang sudah ada dilewati tanpa reset password/perubahan role atau penugasan. Mengirim permintaan sama mengembalikan job yang sama. Akun/data pada workspace uji bukan akun produksi; pembuatan pada Render harus dijalankan Admin pada aplikasi aktif. Password hanya tersimpan sebagai hash pada users dan salinan penyerahan privat pada storage/job CSV, bukan log atau repository.

Penyesuaian aktivasi SR: pembuatan baru menghasilkan 1 akun pengelola aktif dengan password awal dan 108 akun SR nonaktif tanpa password awal yang dibagikan. CSV privat menyertakan tautan aktivasi unik SR, berlaku 7 hari dan sekali pakai. SR membuka tautan, mengisi nama lengkap serta password sendiri, lalu login menggunakan username sr.gdXX.YY. Token hanya disimpan sebagai hash pada aa_staff_invitations; tautan disamarkan dari access log dan halaman memakai no-referrer/no-store. Akun hanya dapat diaktifkan jika masih nonaktif, role Asrama dan seluruh penugasannya SR. Pilihan Perbarui tautan SR hanya mengganti undangan akun yang belum pernah diaktifkan; akun aktif atau akun yang dinonaktifkan setelah aktivasi tidak ditimpa. Password dan sesi lama tidak dapat direset lewat tautan yang telah dipakai. Job lama sebelum perubahan tetap dapat selesai dengan perilaku versi payload lamanya.

Link umum aktivasi SR: /asrama/aktivasi-sr. Admin dapat menyalinnya melalui Penugasan Gedung → Salin Link Aktivasi SR. SR mengisi username (contoh sr.gd01.01), kode aktivasi pribadi atau tautan undangan, nama lengkap, serta password baru. CSV baru juga memuat kolom Kode aktivasi SR (privat). Username wajib cocok dengan pemilik kode; tautan pribadi /asrama/staff/activate/{token} tetap berfungsi.

Impor data SR: Admin → Penugasan Gedung → Impor Akun SR & Cocokkan Gedung Penghuni. Pilih periode yang sudah memiliki penghuni, unduh Template Impor Akun SR, isi Nama Lengkap/Gedung serta Username atau NIM. Template memuat akun SR satu-gedung yang sudah ada dan cocok dengan gedung penghuni, termasuk akun menunggu aktivasi; lembar Referensi Gedung memuat nama gedung sumber. Jika hanya NIM tersedia, username dibuat sr.NIM agar tidak mengubah akun mahasiswa. Username SR lama bisa dipakai untuk koreksi nama dan gedung tanpa mengubah password/keaktifan. Pratinjau menampilkan pemetaan setiap baris; perbedaan awalan GD/Gedung, kapital, spasi, dan nol awal numerik dicocokkan hanya bila unik. Gedung tidak ditemukan/ambigu dan username non-SR ditolak sebelum antrian. Worker memeriksa ulang gedung pada transaksi penugasan. Akun baru nonaktif dan menerima tautan aktivasi privat melalui CSV Pekerjaan; akun aktif tetap memakai passwordnya. Data NIM SR disimpan pada aa_sr_profiles.
