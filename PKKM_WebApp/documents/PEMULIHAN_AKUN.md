# Pemulihan akun mahasiswa massal

Super Admin membuka **Asrama → Surat Pernyataan → Pemulihan Akun**. Unggah XLSX/CSV dengan kolom `nama,nim,gedung,kamar,kendala`, maksimal 250 baris dan 2 MB. Data laporan dan password tidak dibundel dalam repository.

1. Klik **Periksa Akun & Kendala TTD**. Periksa identitas target, kecocokan gedung/kamar, dan diagnostik surat. NIM yang salah, identitas konflik, dan data ambigu dilewati; tidak menebak atau mengubah roster. Jika NIM tidak tersedia, hanya kecocokan unik nama dan gedung yang diterima.
2. Isi password baru minimal 12 karakter. Centang konfirmasi setelah memeriksa pratinjau. Akun yang cocok saja yang akan diproses; pengajuan ditolak jika data berubah sejak pratinjau.
3. Klik **Aktifkan / Reset Akun yang Cocok**. Pemrosesan berjalan dalam antrean 25 akun per batch, dengan pemeriksaan identitas dan role ulang. Role petugas tidak diubah menjadi mahasiswa.
4. Buka **Pekerjaan**, perbarui sampai `done`, lalu unduh **Hasil_Pemulihan_Akun.csv**. Hanya laporan ini yang menyatakan hasil aktual. Baris tidak cocok perlu diverifikasi pengelola terlebih dahulu.
5. Pemilik login dengan NIM dan password baru yang disampaikan secara pribadi, kemudian mengganti password melalui profil. Sesi lama dicabut dan undangan aktivasi lama ditandai tidak berlaku. Aktivasi dan reset dicatat di audit.

Password plaintext tidak disimpan pada job, laporan, atau audit. Hash password pada payload job dihapus setelah selesai/dibatalkan. Persetujuan, tanda tangan, isi surat, nomor surat, dan PDF final tidak diubah. Pemulihan akun tidak otomatis menandatangani surat, mengaktifkan periode, atau menerbitkan surat yang belum ada.

## Pemeriksaan TTD

Pratinjau memeriksa surat terkini, integritas isi, status periode/gedung, dan persetujuan mahasiswa/teman sekamar. Tanpa status dari database produksi, laporan kendala saja belum membuktikan penyebab spesifik.

Mahasiswa membuka surat, menggulir **kotak isi surat** sampai akhir, mencentang A–F dan pernyataan membaca, lalu menggambar/mengunggah tanda tangan dan submit. Indikator syarat TTD menunjukkan bagian yang belum lengkap. Jika konfirmasi membaca gagal karena koneksi, tombol **Coba Ulang Konfirmasi Membaca** meminta bukti membaca baru tanpa melewati syarat. Nama pada bagian A/PDF berasal dari persetujuan yang sudah tersimpan; PDF pratinjau tidak menggantikan PDF final.
