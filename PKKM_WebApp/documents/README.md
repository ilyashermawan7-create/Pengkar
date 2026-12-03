# Dokumen pengguna

Panduan edisi 2.0 (2 Desember 2026) dalam Bahasa Indonesia dan Inggris, beserta paket latihan berisi data simulasi. Tidak berisi data operasional atau kredensial.

Dokumen disertakan dalam deployment dan diunduh melalui menu **Dokumen** setelah login. Endpoint daftar: `GET /api/documents`; endpoint unduh: `GET /api/documents/{id}/download`, menggunakan sesi aplikasi pada header Authorization. Folder ini tidak dipasang sebagai static/public. ID katalog di `documents_api.py` menentukan file yang diizinkan.

Untuk mengganti edisi, ganti berkas yang sesuai dan perbarui metadata katalog. PDF, Word, dan ZIP pada bahasa yang sama harus diperbarui bersama. Template/header latihan mempertahankan bahasa aplikasi agar tetap dapat diimpor.

## Panduan Senior Resident

Edisi 1.0 (3 Desember 2026): `Panduan_SR_Aktivasi_Monitoring_dan_TTD_ID.pdf` dan `.docx`. Berisi 19 halaman dan 15 gambar alur nyata aplikasi dengan akun/data simulasi: aktivasi, login, monitoring, TTD satuan/kolektif, hasil pekerjaan, dan unduh PDF final/ZIP. TTD SR dibedakan dari persetujuan akhir KKA.

Sumber teks dan pembangun dokumen: `scripts/build_sr_guide.py`. Ambil ulang gambar melalui `scripts/capture_sr_guide.py` (Chromium, Playwright, basis data sementara; tidak mengakses data produksi), kemudian jalankan pembangun. Kode aktivasi dan password pada gambar disamarkan.

## Panduan Mahasiswa Penghuni Asrama

Edisi 1.0 (3 Desember 2026): `Panduan_Mahasiswa_Surat_Asrama_ID.pdf` dan `.docx`. PDF 16 halaman dengan 14 gambar aplikasi menggunakan data simulasi; aktivasi, login NIM, surat pribadi, checklist A–F, TTD manual/unggah, monitoring teman sekamar/petugas, serta pratinjau dan PDF final.

Pembangunan ulang: jalankan `python scripts/capture_student_guide.py`, lalu `python scripts/build_sr_guide.py --content documents/student_guide_content.json --screenshots /workspace/outputs/panduan_mahasiswa/screenshots`. Teks mahasiswa terpisah dari panduan SR.
