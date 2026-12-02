"""Authenticated downloads of bundled user guides; no operational data."""
from pathlib import Path

from fastapi import Depends, HTTPException
from fastapi.responses import FileResponse

DOCUMENTS_DIR = Path(__file__).resolve().parent / 'documents'
DOCUMENTS = (
    ('guide-id-pdf', 'Panduan Lengkap Dashboard Pengkar', 'Bahasa Indonesia', 'PDF',
     'Panduan_Pengkar_ID.pdf', 'Panduan penggunaan lengkap, 20 bab dan ilustrasi.'),
    ('guide-id-word', 'Panduan Lengkap Dashboard Pengkar', 'Bahasa Indonesia', 'Word',
     'Panduan_Pengkar_ID.docx', 'Versi panduan yang dapat diedit.'),
    ('guide-id-package', 'Paket Panduan dan Latihan', 'Bahasa Indonesia', 'ZIP',
     'Paket_Panduan_Pengkar_ID.zip', 'PDF, Word, lima Excel latihan, dan petunjuk penggunaan.'),
    ('guide-en-pdf', 'Complete User Guide — Pengkar Dashboard', 'English', 'PDF',
     'Pengkar_Guide_EN.pdf', 'Complete illustrated user guide with 20 chapters.'),
    ('guide-en-word', 'Complete User Guide — Pengkar Dashboard', 'English', 'Word',
     'Pengkar_Guide_EN.docx', 'Editable version of the complete guide.'),
    ('guide-en-package', 'Complete Guide and Practice Package', 'English', 'ZIP',
     'Pengkar_Guide_EN_Package.zip', 'PDF, Word, five practice workbooks, and English instructions.'),
)
MEDIA_TYPES = {
    'PDF': 'application/pdf',
    'Word': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'ZIP': 'application/zip',
}


def register(app, auth):
    @app.get('/api/documents')
    def list_documents(user=Depends(auth)):
        return {'items': [
            {'id': ident, 'title': title, 'language': language, 'format': kind,
             'filename': filename, 'description': description,
             'size': (DOCUMENTS_DIR / filename).stat().st_size, 'edition': '2.0',
             'publishedAt': '2026-12-02'}
            for ident, title, language, kind, filename, description in DOCUMENTS
            if (DOCUMENTS_DIR / filename).is_file()
        ]}

    @app.get('/api/documents/{document_id}/download')
    def download_document(document_id: str, user=Depends(auth)):
        # Only catalog IDs resolve to files; never accept a user-supplied path.
        document = next((item for item in DOCUMENTS if item[0] == document_id), None)
        if not document or not (DOCUMENTS_DIR / document[4]).is_file():
            raise HTTPException(404, 'Dokumen tidak ditemukan')
        return FileResponse(
            DOCUMENTS_DIR / document[4], filename=document[4],
            media_type=MEDIA_TYPES[document[3]],
            headers={'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff'},
        )
