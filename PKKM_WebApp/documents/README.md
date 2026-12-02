# Dokumen pengguna

Panduan edisi 2.0 (2 Desember 2026) dalam Bahasa Indonesia dan Inggris, beserta paket latihan berisi data simulasi. Tidak berisi data operasional atau kredensial.

Dokumen disertakan dalam deployment dan diunduh melalui menu **Dokumen** setelah login. Endpoint daftar: `GET /api/documents`; endpoint unduh: `GET /api/documents/{id}/download`, menggunakan sesi aplikasi pada header Authorization. Folder ini tidak dipasang sebagai static/public. ID katalog di `documents_api.py` menentukan file yang diizinkan.

Untuk mengganti edisi, ganti berkas yang sesuai dan perbarui metadata katalog. PDF, Word, dan ZIP pada bahasa yang sama harus diperbarui bersama. Template/header latihan mempertahankan bahasa aplikasi agar tetap dapat diimpor.
