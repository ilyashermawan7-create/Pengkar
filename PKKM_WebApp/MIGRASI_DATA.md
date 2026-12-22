# Migrasi kegiatan dan survei kepuasan

Setelah deployment terbaru Live, buka **Laporan → Impor / Migrasi Data Lama**.
Gunakan akun Super Admin atau Operator untuk kegiatan. Verifikator Survey
dapat mengimpor survei; Viewer hanya dapat membaca dan mengekspor.

## Database master mahasiswa (tanpa kegiatan)

Super Admin atau Operator KKA dapat membuka **Database Master Mahasiswa**
pada panel migrasi, mengunduh **Template Master Mahasiswa**, lalu mengimpor
Excel/CSV berisi NIM, Nama Mahasiswa, Program Studi, Fakultas, dan Kampus.
Nama, NIM, atau kolom lainnya boleh kosong. Baris yang seluruhnya kosong
dilewati; baris dengan sebagian data tetap disimpan.

Hasil muncul pada tabel **Database Master Mahasiswa** di menu Laporan,
termasuk data tanpa NIM atau nama dengan penanda Belum diisi. Master tidak
menambah jumlah peserta, kehadiran, atau kegiatan. Daftar peserta kegiatan
tetap memakai NIM untuk menghubungkan mahasiswa ke kegiatan.

NIM yang sama memperbarui master, tetapi kolom kosong tidak menghapus
informasi lama. Rekor tanpa NIM memakai identitas baris sumber, bukan NIM
buatan. Untuk melengkapi NIM rekor tersebut, gunakan **Ekspor Master
Mahasiswa**, pertahankan kolom **ID Master**, isi NIM/data yang diketahui,
lalu impor kembali. ID Master membantu memperbarui rekor yang sama tanpa
membuat salinan baru.

## 1. Impor kegiatan terlebih dahulu

1. Klik **Template Migrasi Kegiatan**.
2. Ganti baris contoh dengan data asli. Isi Nama Kegiatan, Tanggal Kegiatan,
   **Tahun**, Program, Kategori, dan field lain yang tersedia. Tanggal menerima
   `YYYY-MM-DD` atau `DD/MM/YYYY`. Program: Pengembangan Karakter atau Asrama.
3. Pilih file Excel/CSV pada **File migrasi kegiatan**, periksa pratinjau,
   lalu klik **Migrasikan … Kegiatan**.

Kegiatan dengan nama, tanggal, dan program yang sama dilewati, bukan ditimpa.
Impor tidak memperbarui kegiatan lama; gunakan Edit untuk koreksi. Spasi
berulang dan perbedaan huruf besar/kecil tidak membuat kegiatan baru.
Jumlah Peserta adalah jumlah kehadiran; daftar NIM/nama diimpor terpisah
dengan fitur peserta yang sudah ada.

Tanggal boleh kosong. Jika hanya Tahun yang diketahui, isi Tahun tanpa
membuat tanggal perkiraan: kegiatan tetap tersimpan dan dapat difilter
berdasarkan tahun tersebut, sedangkan tanggal/triwulan tetap kosong. Jika
tanggal dan Tahun sama-sama diisi, keduanya harus cocok. Nama dan jumlah
peserta yang belum diketahui juga tetap kosong; data tersebut tidak diubah
menjadi nama contoh atau jumlah peserta nol. Kegiatan belum lengkap dapat
dilengkapi melalui Edit.

## 2. Impor peserta kegiatan

Bagian **Import Peserta Kegiatan** tersedia untuk Super Admin, Operator KKA,
atau operator program terkait. Impor ini menghubungkan peserta ke kegiatan,
berbeda dengan impor Database Master Mahasiswa yang berdiri sendiri.

1. Klik **Template Migrasi Peserta Kegiatan**.
2. Isi ID/Nama Kegiatan, Tanggal Kegiatan bila diperlukan untuk membedakan
   nama yang sama, serta NIM, Nama Mahasiswa, Program Studi, Fakultas, Kampus.
3. Untuk daftar satu kegiatan yang tidak memiliki kolom kegiatan, pilih
   **Kegiatan tujuan peserta**. Untuk beberapa kegiatan sekaligus, biarkan
   pencocokan dari file dan isi metadata kegiatan pada setiap baris.
4. Pilih **File migrasi peserta kegiatan**, periksa pratinjau, lalu klik
   **Migrasikan … Peserta Kegiatan**.

Daftar lama tidak dihapus. NIM yang sama pada kegiatan yang sama dilewati,
dan impor berulang tidak menggandakan kehadiran. Kolom kosong tidak
menghapus nama/prodi/fakultas/kampus yang sebelumnya sudah diketahui.
Jumlah peserta kegiatan diperbarui minimal sebesar daftar peserta tersimpan;
jika angka rekap sebelumnya lebih besar, angka itu tidak diturunkan hanya
karena daftar nama yang diimpor belum lengkap.

Peserta tanpa NIM tetap disimpan sebagai data belum teridentifikasi dengan
identitas baris sumber, bukan NIM buatan. Rekap dan PDF menampilkan semua
data tersebut, sedangkan hitungan NIM unik hanya memakai NIM yang terisi.
NIM yang kemudian dilengkapi melalui ekspor/impor Master (pertahankan ID
Master) juga dihubungkan kembali ke riwayat kegiatan terkait.

Baris yang belum cocok dengan kegiatan disimpan dalam **Peserta Perlu
Dicocokkan**. Pilih tujuan dan klik **Hubungkan Peserta** kemudian. Baris
yang seluruh kolom mahasiswanya kosong dilewati, tanpa membuat peserta
buatan. Salah ketik NIM atau pelanggaran hak akses tetap harus diperbaiki.

### Hubungkan peserta tertunda secara otomatis

Pada **Peserta Perlu Dicocokkan**, aplikasi memeriksa ulang peserta yang sudah
tersimpan. Tidak perlu mengunggah ulang file.

1. Klik **Periksa Kecocokan** untuk memperbarui pratinjau jumlah cocok unik,
   nama ambigu, tanggal berbeda, dan nama yang belum ditemukan.
2. Klik **Hubungkan Otomatis (… )**. Seluruh kecocokan unik diproses dalam
   batch maksimal 1.000 peserta, dengan progres hingga selesai. Batas
   10/50/Semua di layar tidak membatasi jumlah peserta yang diproses.
3. Untuk sisanya, cari kelompok nama kegiatan. Pilih kegiatan tujuan sekali,
   lalu klik **Hubungkan … Peserta Sekaligus**. Kelompok dibentuk menurut
   nama dan tanggal sumber yang sama. Nama kosong tidak digabung menjadi
   satu kelompok besar; contoh identitas peserta ditampilkan sebagai konteks.

Pencocokan otomatis menormalkan Unicode, huruf besar/kecil, spasi, tanda baca,
serta penulisan `&`/`and`/`dan`. Angka dan kata penting tetap dipertahankan.
Tidak digunakan pencocokan samar berbasis kemiripan sebagian nama atau tebakan
kata. Bila beberapa kegiatan memiliki nama yang sama, tanggal sumber harus
membedakan satu tujuan. Tanggal yang bertentangan tetap ditahan, walaupun
namanya mirip atau hanya ada satu calon kegiatan.

Pemetaan kelompok ke tujuan yang dipilih adalah keputusan manual: periksa
nama, tanggal, dan program pada pilihan tujuan. Server memeriksa hak akses
program dan hanya memproses data tertunda milik akun yang sedang digunakan.
Peserta duplikat dilewati, daftar lama tetap ada, dan baris tertunda dihapus
hanya setelah transaksi batch berhasil. Jika proses terputus, periksa ulang
dan lanjutkan; batch yang sudah selesai tidak perlu diulang.

## 3. Impor hasil survei kepuasan

1. Unduh **Template Survei Kepuasan 20 Pertanyaan**.
2. Isi Nama Kegiatan sama dengan daftar kegiatan. ID Kegiatan bersifat
   opsional dan harus merupakan ID di aplikasi tujuan ini, bukan ID dari
   sistem lain. Jika satu nama dipakai pada beberapa tanggal, isi Tanggal
   Kegiatan atau ID Kegiatan agar cocok dengan satu kegiatan.
3. Isi Tanggal Survey atau Timestamp/Stempel Waktu. Simpan Timestamp asli
   jika ada untuk membedakan beberapa pengisian pada hari yang sama.
4. Isi jawaban yang tersedia untuk 20 pertanyaan dan kolom
   **Saran Topik untuk Webinar selanjutnya**. Teks pertanyaan tidak perlu
   diubah: gunakan langsung judul kolom pada template atau ekspor Google Forms.
5. Pilih file pada **File migrasi hasil survei**. Periksa jumlah respons
   per kegiatan, lalu klik **Migrasikan … Respons Survei**.

Untuk file tanpa Nama Kegiatan/ID Kegiatan, pilih satu kegiatan tujuan pada
dropdown. Jika file sudah menyebut nama, tanggal, atau ID, informasi itu harus
sesuai pilihan; aplikasi tidak mengabaikan ketidakcocokan. File beberapa
kegiatan dapat diproses sekaligus menggunakan metadata masing-masing baris.

Nama kegiatan kosong, tidak ditemukan, atau ambigu tidak lagi membuat data
hilang: respons disimpan pada **Survei Perlu Dicocokkan**, terpisah dari
laporan kegiatan. Pilih kegiatan yang benar dan klik **Hubungkan Survei**
untuk menghubungkannya kemudian. Aplikasi tidak membuat kegiatan atau
menebak hubungan secara diam-diam. Tanggal survei boleh kosong. Nilai
terisi yang tidak valid (misalnya skor 9 atau tanggal 30 Februari) tetap
harus diperbaiki, agar tidak dianggap data yang sah.

## Penilaian dan pertanyaan asli

Seluruh teks pertanyaan disimpan di `survey_schema.json`, dipakai bersama
oleh template, API, tampilan, ekspor Excel, dan laporan PDF. Ada 20 pernyataan
yang dinilai dan satu pertanyaan saran bebas. Pertanyaan tidak diganti dengan
label ringkasan, dan nilai masing-masing pernyataan tetap tersimpan.

Skala yang diterima:

| Nilai | Label pernyataan |
| --- | --- |
| 1 | Sangat Tidak Setuju |
| 2 | Tidak Setuju |
| 3 | Netral / Ragu-ragu |
| 4 | Setuju |
| 5 | Sangat Setuju |

Angka 1–5, label di atas, atau bentuk `5 - Sangat Setuju` diterima. Label
kepuasan Sangat Tidak Puas sampai Sangat Puas juga dipetakan berurutan 1–5.
Jawaban, saran, atau kolom pertanyaan yang belum tersedia tetap kosong.
Template tidak berisi skor contoh. Seluruh pertanyaan asli tetap ada pada
laporan, termasuk pertanyaan yang belum memiliki jawaban.

- Indeks kepuasan: rerata jawaban yang terisi pada setiap respons, kemudian
  rerata antarrespons yang memiliki nilai. Kosong bukan nol dan bukan lima.
- Persentase: rerata dibagi 5, dikali 100 (persentase skor maksimum).
- Rerata tiap pertanyaan dan saran dapat dilihat di bagian
  **Survei Kepuasan Kegiatan — Pertanyaan Asli**.
- Jumlah jawaban terisi ditampilkan per pertanyaan. Bila seluruh jawaban
  kosong, skor ditampilkan sebagai belum ada nilai, bukan nol.
- Ringkasan dimensi memakai kelompok pertanyaan yang tercantum di
  `survey_schema.json`; pertanyaan dan jawaban mentah tetap tersedia.
- Label ringkasan aplikasi: rerata ≥4,5 Sangat Memuaskan; ≥3,5 Memuaskan;
  di bawahnya Perlu Perbaikan. Label ini bukan pengganti nilai per pertanyaan.

Format lama empat skor masih dapat diimpor agar data lama tetap tersedia,
tetapi tidak dianggap menjawab 20 pertanyaan. Bila respons 20 pertanyaan
tersedia, indeks dan dimensi memakai instrumen tersebut, tanpa mencampur
nilai format lama. Kedua format tetap disimpan.

## Duplikat dan data anonim

Impor survei menambah respons; tidak menghapus respons yang sudah ada.
Respons teridentifikasi dibandingkan menggunakan NIM, tanggal/Timestamp,
jawaban, dan saran. Nama dipakai jika NIM tidak tersedia. Respons dengan
Timestamp berbeda tetap dianggap pengisian berbeda.

Untuk respons tanpa NIM dan tanpa Timestamp, identitas sumber memakai hash
isi file dan nomor baris. Dua baris anonim dengan nilai sama tetap disimpan.
Mengimpor file yang sama kembali melewati baris yang sudah ada. Mengubah
susunan/isi file anonim mengubah identitas sumber; ekspor dari aplikasi
mempertahankan kolom ID Sumber untuk impor ulang yang konsisten.

## Memeriksa hasil

Tabel **Daftar Kegiatan Terpublikasi** menyediakan **Tampilkan kegiatan**
dengan pilihan 10, 50, dan Semua (All), serta tombol Sebelumnya/Berikutnya.
Pencarian atau perubahan filter mengembalikan tampilan ke halaman pertama.
Pagination hanya membatasi baris di layar; Excel dan PDF tetap mencakup
seluruh hasil filter, bukan hanya halaman yang sedang terlihat.

Atur filter tahun/triwulan sesuai tahun data lama, bukan hanya tahun berjalan.
Periksa tabel kegiatan, jumlah respons, nama kegiatan, dan ringkasan pertanyaan.
**Ekspor Jawaban Survei Kepuasan** mengunduh jawaban individual dengan judul
pertanyaan asli. **Unduh PDF** memuat ringkasan per pertanyaan bersama data
laporan sesuai filter.

Batas file: 10 MB, maksimal 10.000 baris per impor. Header dicari pada 30 baris
awal; sheet petunjuk dilewati. Impor berlangsung sebagai satu transaksi per
permintaan, dan hak akses program tetap diperiksa server.

## Menghubungkan survei tertunda secara otomatis

Pada Laporan → Survei Perlu Dicocokkan, tekan **Periksa Kecocokan**, lalu
**Hubungkan Otomatis**. Tidak perlu mengunggah ulang berkas. Nama kegiatan
harus cocok unik; perbedaan huruf, spasi, dan tanda baca diabaikan. Tanggal
kegiatan yang bertentangan tetap menunggu pencocokan. Tanggal pengisian
survei tidak digunakan sebagai tanggal kegiatan.

Proses berjalan per 1.000 respons dengan progres. Jawaban asli, kolom kosong,
dan saran tetap dipertahankan; respons duplikat dilewati. Jika nama ambigu,
pilih kegiatan tujuan sekali pada kelompok lalu tekan **Hubungkan Survei
Sekaligus**. Pilihan tampilan kelompok tersedia 10, 50, dan Semua.

Pada setiap kelompok peserta maupun survei, kolom **Cari kegiatan tujuan**
menyaring pilihan berdasarkan nama, tanggal (YYYY-MM-DD), tahun, program,
atau ID. Beberapa kata pencarian dapat digabungkan, misalnya nama dan tahun.
Pilihan tujuan yang sudah dipilih tetap dipertahankan saat pencarian berubah.

## Perhitungan CSI kepuasan

Dashboard, Excel, dan PDF menggunakan bobot setara per pertanyaan.
MSS dihitung dari jawaban valid; WF = 1/k; WS = WF × MSS.
CSI = Σ(WF × MSS / pembagi pertanyaan) × 100%.

Semua pertanyaan 1–20 menggunakan skala 1–5 dan pembagi 5.
Dashboard, Excel dan PDF mengabaikan jawaban kosong dan instrumen lama.
Hasil sementara bila ada pertanyaan tanpa jawaban. Bobot dibagi rata di
antara pertanyaan yang terwakili karena nilai kepentingan MIS belum tersedia.
Kategori operasional: ≤35% tidak puas; >35–50% kurang puas; >50–65% cukup puas;
>65–80% puas; >80% sangat puas (konvensi pelaporan, bukan standar universal).

### Koreksi satu kali untuk dua ekspor survei PKKM

Saat server dimulai, `survey_correction.py` membandingkan setiap kegiatan dengan
`survey_export_fingerprints.json`. Setiap entri memuat jumlah respons dan dua
sidik SHA-256 untuk kumpulan jawaban sebelum dan sesudah koreksi. Pencocokan
memakai ID kegiatan, tanggal, NIM, nama, waktu, ID sumber dan 20 jawaban.
Urutan baris bebas, jumlah duplikat harus sama. File Excel tetap di luar Git.

Dari 30.308 respons pada 31 kegiatan, ekspor acuan menaikkan nilai terisi
nomor 5–19 tepat satu poin. Nomor 1–4 dan 20 tidak berubah. Koreksi ini
hanya berlaku bagi ekspor tersebut. Impor berikutnya menggunakan nilai asli.
Jika ada respons berbeda atau tambahan pada kegiatan, sistem melewati kegiatan
itu. Log startup mencatat ID kegiatan yang dilewati di bagian `skipped`.
Jangan mengimpor ulang jawaban untuk memaksakan kecocokan.

Sistem menyimpan cadangan respons lama dan evaluasi per kegiatan di tabel
`survey_correction_5_19` dalam transaksi yang sama dengan pembaruan.
Tabel ini berisi data pribadi dan hanya boleh diakses oleh pengelola database.
Setiap ID yang sudah dicatat tidak diproses ulang. Riwayat jumlah koreksi
tersedia di analisis CSI Super Admin, terlepas dari filter dashboard.

### Pembaruan Hasil_Survei_Kepuasan_PKKM (2).xlsx

Setelah koreksi pertama, server mencocokkan seluruh 1.499 respons instrumen
20 butir kegiatan ID 50 dengan ekspor (1). Hanya jika hasilnya sama persis,
server memperbarui 243 jawaban dari 42 respons sesuai ekspor (2).
Perubahan 2 menjadi 4 hanya berlaku pada kumpulan ini. Skor 2 pada survei
lain tetap valid. Server memeriksa sidik hasil terhadap ekspor (2) sebelum
menyimpan perubahan, menghitung ulang nilai evaluasi dan menyimpan cadangan
di tabel privat `survey_correction_v2`. Status saat startup dapat dilihat di
bagian analisis CSI Super Admin. Data yang berbeda dilewati tanpa ditimpa.

### Survei Asrama (3) revisi 2

Ekspor terbaru (SHA-256 a118fad5e52b6105e4d730ff993b85625ddde8404501facd4f8e44fe51070196)
menggantikan berkas bernama sama. Pada 22 kegiatan, 51.930 nilai 3 berubah
menjadi 4 dan 71 sel kosong terisi 5. CSI 4.394 respons lengkap sebesar 81,25%.
Server mencocokkan identitas seluruh respons per kegiatan dan sidik hasil
sebelum memperbarui data. Kegiatan program Asrama tanpa penanda grup juga
diperiksa. PPK Tel-U dikecualikan. ID yang dilewati terlihat oleh Super Admin.
Tabel privat survey_asrama_v4 mencadangkan respons dan evaluasi sebelum
revisi serta mencegah penerapan ulang. Cadangan survey_asrama_v3 tetap utuh.

Untuk ID 189, 214, 171, 152, 216 dan 167, judul persis dari Excel juga
diterima bila grup lama berbeda, kecuali PPK Tel-U. Jika ada respons
tambahan, server memilih kandidat lewat sidik identitas respons ekspor,
lalu tetap memeriksa jumlah dan sidik hasil lengkap. Respons di luar
ekspor tetap utuh dan ikut dihitung dalam evaluasi serta CSI dashboard.

### Survei Asrama (3) revisi 3

File terbaru mengubah 367 jawaban pada 31 respons kegiatan 150. CSI file
4.394 respons menjadi 81,33%. Revisi memerlukan verifikasi kegiatan 150
pada tahap sebelumnya. Setiap identitas harus unik dan setiap jawaban
harus cocok dengan versi sebelumnya atau revisi terbaru. Jika tidak,
seluruh revisi dilewati. Tabel privat survey_asrama_r3 mencadangkan
respons yang diubah dan evaluasi sebelumnya dalam satu transaksi.
Dashboard tetap menghitung seluruh respons yang memenuhi filter.

### Survei Asrama (3) revisi 4

File SHA-256 b59939140f5da147e50fcd863f43088f2b8dc527ca59cdf14ff788b90af37bc6
disimpan sebagai pembanding di tabel privat survey_asrama_r4. Baris per
kegiatan menyimpan pasangan ID respons saat impor dan jawaban revisi, sidik
sebelum dan sesudah, jumlah respons dan waktu impor. ID adalah referensi
historis karena impor ulang survei dapat mengganti ID. Server mencocokkan
identitas dan nilai revisi 3 sebelum impor. Dashboard menampilkan CSI file
hanya jika semua kegiatan cocok, tanpa mengubah survey_responses dan evaluations.

Kartu CSI Asrama menggunakan sumber Revisi Excel 4 secara default.
Jumlah dan total skor setiap pertanyaan dihitung dari file per kegiatan,
termasuk ketika pencocokan database belum lengkap. UI menandai perbedaan
dan hanya menjumlahkan kegiatan dalam filter yang terlihat oleh pengguna.
Pilihan Respons database menampilkan data operasional. Laporan dan ekspor
tetap menggunakan data operasional.
