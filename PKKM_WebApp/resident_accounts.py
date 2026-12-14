"""Provision initial student credentials without retaining the plaintext export."""
import io
import json
import re
import secrets

from fastapi import HTTPException, Response
from openpyxl import Workbook
from agreements_core import audit, now

INITIAL = 'initial:'
BATCH = 200


def building(value):
    key = re.sub(r'[.()\s]', '', value.upper())
    return {'GDSEBELAS11': '11', 'GDENUD': 'D', 'GDFANIE': 'E'}.get(key)


def candidates(c, period):
    rows = c.execute("""
        SELECT r.id,r.nim,r.nama,r.gedung,e.snapshot
        FROM aa_enrollments e JOIN aa_residents r ON r.id=e.resident_id
        JOIN aa_periods p ON p.id=e.period_id
        WHERE p.id=? AND p.state!='Archived' AND r.active=1 AND r.user_id IS NULL
          AND NOT EXISTS (SELECT 1 FROM users WHERE username=r.nim)
        ORDER BY r.id
    """, (period,))
    for row in rows:
        current = building(row['gedung'])
        if current and current == building(json.loads(row['snapshot']).get('gedung', row['gedung'])):
            yield tuple(row)


def provision(connect, period, user, meta, hash_password):
    from itertools import islice
    with connect() as c:
        batch = list(islice(candidates(c, period), BATCH))
    if not batch:
        raise HTTPException(409, 'Tidak ada akun baru untuk tiga gedung pada periode ini.')

    # Do the expensive work before taking the SQLite write lock.
    prepared = {}
    for row in batch:
        password = 'Aa1!' + secrets.token_urlsafe(15)
        prepared[row] = (password, INITIAL + hash_password(password))

    book = Workbook()
    sheet = book.active
    sheet.append(['NIM / Username', 'Nama', 'Gedung', 'Password awal'])
    for column, width in zip('ABCD', (22, 40, 26, 36)):
        sheet.column_dimensions[column].width = width
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        if batch != list(islice(candidates(c, period), BATCH)):
            raise HTTPException(409, 'Data berubah. Muat ulang daftar penghuni.')
        for number, (row, (password, hashed)) in enumerate(prepared.items(), 2):
            ident, nim, name, gedung, _ = row
            uid = c.execute("""INSERT INTO users(username,password_hash,full_name,role,dashboard_role)
                               VALUES(?,?,?,'viewer','mahasiswa')""", (nim, hashed, name)).lastrowid
            c.execute('UPDATE aa_residents SET user_id=?,updated_at=? WHERE id=?', (uid, now(), ident))
            c.execute('UPDATE aa_invitations SET used=1 WHERE resident_id=?', (ident,))
            for index, value in enumerate((nim, name, gedung, password), 1):
                cell = sheet.cell(number, index, value)
                cell.data_type = 's'
        audit(c, user, 'student_accounts_created', details={'period': period, 'count': len(batch)}, meta=meta)
        output = io.BytesIO()
        book.save(output)
    return Response(output.getvalue(), media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    headers={'Cache-Control': 'no-store', 'Content-Disposition': 'attachment; filename="Akun-Penghuni.xlsx"'})
