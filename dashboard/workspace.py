import logging
import os
import re
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass

import pymysql
import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError
from flask import Blueprint, current_app, jsonify, request, session
from werkzeug.security import check_password_hash

from database import TABLES, select

# SQLGlot's fallback warnings can include the original SQL text.
parser_log = logging.getLogger('sqlglot')
parser_log.addHandler(logging.NullHandler())
parser_log.propagate = False
parser_log.setLevel(logging.CRITICAL + 1)

workspace = Blueprint('workspace', __name__, url_prefix='/api/workspace')
MAX_ROWS = 500
MAX_SQL = 8000
PENDING_SECONDS = 45
GATE = threading.Lock()
ATTEMPTS = deque()
PENDING = {}
CONFIRMATIONS = {}
WRITES = (exp.Insert, exp.Update, exp.Delete)
READS = (exp.Select, exp.Union, exp.Intersect, exp.Except)
FUNCTIONS = {
    'ABS', 'AVG', 'CAST', 'CEIL', 'COALESCE', 'CONCAT', 'COUNT', 'CURRENT_DATE',
    'CURRENT_TIMESTAMP', 'DATE', 'FLOOR', 'IF', 'LENGTH', 'LOWER', 'MAX', 'MIN',
    'NULLIF', 'ROUND', 'SUM', 'TRIM', 'UPPER',
}
NODES = set("""
    Add Alias And Between Boolean Case Column DataType DataTypeParam Distinct Div
    EQ Except Exists From GT GTE Group Having Identifier In Insert Intersect
    Is Join Limit Literal LT LTE Mod Mul Neg NEQ Not Null Offset Or Order Ordered
    Paren Schema Select Star Sub Subquery Table TableAlias Tuple Union Update
    Delete Values Where With CTE Like
""".split())
DB_ERRORS = {
    1048: 'Kolom wajib tidak boleh NULL.',
    1052: 'Nama kolom ambigu.',
    1054: 'Kolom tidak dikenal. Periksa nama kolom dan alias.',
    1062: 'Nilai unik atau primary key sudah digunakan.',
    1064: 'Sintaks SQL ditolak MariaDB.',
    1142: 'Akun workspace tidak memiliki izin untuk statement ini.',
    1205: 'Waktu tunggu penguncian baris habis.',
    1213: 'Transaksi bertabrakan dengan transaksi lain. Coba lagi.',
    1264: 'Nilai berada di luar rentang tipe data.',
    1364: 'Kolom wajib memerlukan nilai.',
    1366: 'Nilai tidak cocok dengan tipe kolom.',
    1406: 'Nilai terlalu panjang untuk kolom.',
    1451: 'Baris masih direferensikan oleh tabel lain.',
    1452: 'Foreign key tidak menemukan baris yang dirujuk.',
    1969: 'Waktu eksekusi SQL habis.',
}


class QueryRejected(ValueError):
    pass


@dataclass(frozen=True)
class Statement:
    sql: str
    kind: str
    target: str = ''


def classify(sql):
    if not isinstance(sql, str) or not sql.strip() or len(sql) > MAX_SQL:
        raise QueryRejected(f'Isi satu statement SQL, maksimal {MAX_SQL} karakter.')
    sql = sql.strip()
    if re.fullmatch(r'SHOW\s+TABLES\s*;?', sql, re.I):
        return Statement('SHOW TABLES', 'SHOW')
    describe = re.fullmatch(r'(?:DESCRIBE|DESC)\s+`?([a-zA-Z_]+)`?\s*;?', sql, re.I)
    if describe and describe[1].lower() in TABLES:
        return Statement(f'DESCRIBE `{describe[1].lower()}`', 'DESCRIBE')
    explain = re.match(r'EXPLAIN\s+', sql, re.I)
    if explain:
        sql = sql[explain.end():]
    try:
        trees = sqlglot.parse(sql, read='mysql')
        if len(trees) != 1 or not isinstance(trees[0], (*READS, *WRITES)):
            raise QueryRejected('Gunakan satu SELECT, SHOW TABLES, DESCRIBE, EXPLAIN SELECT, INSERT, UPDATE, atau DELETE.')
        tree = trees[0]
        target = ''
        if isinstance(tree, WRITES):
            if explain:
                raise QueryRejected('EXPLAIN hanya mendukung query baca.')
            table = tree.this.this if isinstance(tree.this, exp.Schema) else tree.this
            if not isinstance(table, exp.Table) or table.name.lower() not in TABLES:
                raise QueryRejected('Perubahan harus menargetkan satu tabel aplikasi.')
            target = table.name.lower()
            if isinstance(tree, (exp.Update, exp.Delete)) and not tree.args.get('where'):
                raise QueryRejected('UPDATE dan DELETE wajib memiliki WHERE.')
            allowed_args = {'this', 'expression'} if isinstance(tree, exp.Insert) else {
                'this', 'expressions', 'where', 'limit', 'order'
            }
            if any(value and key not in allowed_args for key, value in tree.args.items()):
                raise QueryRejected('Gunakan bentuk perubahan satu tabel tanpa opsi tambahan.')
            if table.args.get('joins') or table.args.get('alias'):
                raise QueryRejected('Target perubahan harus satu tabel tanpa JOIN atau alias.')
            if isinstance(tree, exp.Insert) and not isinstance(tree.expression, (exp.Values, *READS)):
                raise QueryRejected('INSERT memerlukan VALUES atau SELECT.')
        cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
        for node in tree.walk():
            if isinstance(node, WRITES) and node is not tree:
                raise QueryRejected('Statement perubahan hanya boleh berada di tingkat utama.')
            if isinstance(node, exp.Table):
                if (node.db or node.catalog or not isinstance(node.this, exp.Identifier)
                        or node.name.lower() not in TABLES.keys() | cte_names):
                    raise QueryRejected('Akses dibatasi ke tabel aplikasi tanpa nama schema.')
            if isinstance(node, exp.Func):
                name = node.name if isinstance(node, exp.Anonymous) else node.sql_name()
                if name.upper() not in FUNCTIONS and type(node).__name__ != 'Case':
                    raise QueryRejected('Fungsi SQL tersebut tidak diizinkan.')
            elif type(node).__name__ not in NODES:
                raise QueryRejected('Sintaks atau opsi SQL tersebut tidak diizinkan.')
            if isinstance(node, exp.Identifier) and any(c in node.name for c in ('`', '\\', '\x00')):
                raise QueryRejected('Identifier SQL tidak didukung.')
        if not target and not explain:
            limit = tree.args.get('limit')
            if limit:
                number = limit.expression
                if not isinstance(number, exp.Literal) or not number.is_int or int(number.this) < 0:
                    raise QueryRejected('LIMIT harus berupa angka bulat non-negatif.')
                if int(number.this) > MAX_ROWS:
                    tree.limit(MAX_ROWS + 1, copy=False)
            else:
                tree.limit(MAX_ROWS + 1, copy=False)
        normalized = tree.sql(dialect='mysql', comments=False, unsupported_level=sqlglot.ErrorLevel.RAISE)
        kind = 'EXPLAIN' if explain else type(tree).__name__.upper() if target else 'SELECT'
        return Statement(('EXPLAIN ' if explain else '') + normalized, kind, target)
    except (SqlglotError, RecursionError):
        raise QueryRejected('SQL tidak dapat dipahami. Periksa sintaks MariaDB.') from None


def configured():
    user = os.getenv('SQL_WORKSPACE_USER', '')
    secret = current_app.secret_key or ''
    return (
        len(secret) >= 32 and os.getenv('SQL_WORKSPACE_ADMIN_HASH', '').startswith(('scrypt:', 'pbkdf2:'))
        and user and user.lower() != 'root' and bool(os.getenv('SQL_WORKSPACE_PASSWORD'))
    )


def connect_workspace():
    db = pymysql.connect(
        host='127.0.0.1', port=int(os.environ['DB_PORT']), database=os.environ['DB_NAME'],
        user=os.environ['SQL_WORKSPACE_USER'], password=os.environ['SQL_WORKSPACE_PASSWORD'],
        charset='utf8mb4', autocommit=False, client_flag=0,
        connect_timeout=3, read_timeout=8, write_timeout=5,
        sql_mode='STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION',
    )
    try:
        with db.cursor() as cursor:
            cursor.execute('SELECT CURRENT_USER()')
            actual = cursor.fetchone()[0].split('@', 1)[0]
            if actual != os.environ['SQL_WORKSPACE_USER'] or actual.lower() == 'root':
                raise QueryRejected('Akun MariaDB workspace tidak cocok dengan konfigurasi.')
            cursor.execute('SHOW GRANTS')
            grants = [row[0] for row in cursor.fetchall()]
            verify_grants(grants)
            cursor.execute('SET SESSION max_statement_time = 5')
            cursor.execute('SET SESSION innodb_lock_wait_timeout = 3')
        return db
    except Exception:
        db.close()
        raise


def verify_grants(grants):
    allowed = {'SELECT', 'INSERT', 'UPDATE', 'DELETE'}
    for grant in grants:
        if re.fullmatch(r'GRANT USAGE ON \*\.\* TO .+?(?: IDENTIFIED BY PASSWORD [^ ]+)?', grant, re.I):
            if 'WITH GRANT OPTION' not in grant.upper():
                continue
        match = re.fullmatch(
            r'GRANT ([A-Z, ]+) ON `([^`]+)`\.`([^`]+)` TO \S+', grant, re.I
        )
        if (not match or match[2] != os.environ['DB_NAME'] or match[3] not in TABLES
                or not set(match[1].upper().split(', ')) <= allowed):
            raise QueryRejected('Akun workspace harus memiliki izin terbatas per tabel sesuai README.')


def verify_transaction_scope():
    tables = select("""
        SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE()
    """)
    engines = {row['TABLE_NAME']: row['ENGINE'] for row in tables}
    if any(engines.get(table) != 'InnoDB' for table in TABLES):
        raise QueryRejected('Perubahan memerlukan tabel aplikasi InnoDB.')
    if select('SELECT 1 FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE() LIMIT 1'):
        raise QueryRejected('Perubahan dinonaktifkan karena schema memiliki trigger.')
    if select("""
        SELECT 1 FROM information_schema.REFERENTIAL_CONSTRAINTS
        WHERE (CONSTRAINT_SCHEMA = DATABASE() OR UNIQUE_CONSTRAINT_SCHEMA = DATABASE())
          AND (UPDATE_RULE NOT IN ('RESTRICT', 'NO ACTION') OR DELETE_RULE NOT IN ('RESTRICT', 'NO ACTION'))
        LIMIT 1
    """):
        raise QueryRejected('Perubahan dinonaktifkan karena schema memiliki aksi foreign key otomatis.')


def discard(tx):
    tx['timer'].cancel()
    try:
        tx['db'].rollback()
    except (pymysql.MySQLError, OSError):
        pass
    finally:
        tx['db'].close()


def expire(owner, token):
    with GATE:
        tx = PENDING.get(owner)
        if tx and tx['token'] == token:
            discard(PENDING.pop(owner))


def error_response(message, status):
    return jsonify(error=message), status


def json_body():
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


@workspace.get('/session')
def workspace_session():
    if not configured():
        return jsonify(configured=False, authenticated=False)
    session.setdefault('workspace_csrf', secrets.token_urlsafe(32))
    return jsonify(configured=True, authenticated=bool(session.get('workspace_owner')),
                   csrf=session['workspace_csrf'])


@workspace.before_request
def authorize():
    if request.method == 'GET':
        return
    if not configured():
        return error_response('Setup akun SQL Workspace diperlukan.', 503)
    if request.content_length is None or request.content_length > 65536:
        return error_response('Ukuran request tidak valid.', 413)
    if not request.is_json:
        return error_response('Request harus berupa JSON.', 415)
    csrf = session.get('workspace_csrf')
    if not csrf or not secrets.compare_digest(csrf.encode(), request.headers.get('X-CSRF-Token', '').encode('utf-8')):
        return error_response('Token CSRF tidak valid. Muat ulang halaman.', 403)
    if request.endpoint != 'workspace.login' and not session.get('workspace_owner'):
        return error_response('Login admin diperlukan.', 401)


@workspace.after_request
def private(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


@workspace.post('/login')
def login():
    password = json_body().get('password')
    if not isinstance(password, str) or len(password) > 256:
        return error_response('Password tidak valid.', 400)
    with GATE:
        now = time.monotonic()
        while ATTEMPTS and now - ATTEMPTS[0] > 60:
            ATTEMPTS.popleft()
        if len(ATTEMPTS) >= 5:
            return error_response('Terlalu banyak percobaan. Coba lagi dalam satu menit.', 429)
        ATTEMPTS.append(now)
        if not check_password_hash(os.environ['SQL_WORKSPACE_ADMIN_HASH'], password):
            return error_response('Password admin salah.', 401)
        ATTEMPTS.clear()
        owner = session.get('workspace_owner')
        CONFIRMATIONS.pop(owner, None)
        if owner in PENDING:
            discard(PENDING.pop(owner))
    session.clear()
    session.permanent = True
    session['workspace_owner'] = secrets.token_urlsafe(32)
    session['workspace_csrf'] = secrets.token_urlsafe(32)
    return jsonify(authenticated=True, csrf=session['workspace_csrf'])


@workspace.post('/logout')
def logout():
    with GATE:
        CONFIRMATIONS.pop(session['workspace_owner'], None)
        tx = PENDING.pop(session['workspace_owner'], None)
        if tx:
            discard(tx)
    session.clear()
    return jsonify(ok=True)


def output_value(value):
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    if isinstance(value, (bytes, str)):
        return value[:256].decode('utf-8', 'replace') if isinstance(value, bytes) else value[:256]
    return value


def database_failure(error):
    code = error.args[0] if error.args else None
    if code in {1044, 1045, 2003}:
        return error_response('Akun atau koneksi MariaDB workspace belum siap. Periksa setup.', 503)
    return error_response(DB_ERRORS.get(code, 'MariaDB menolak eksekusi SQL.'), 400)


@workspace.post('/query')
def run_query():
    body = json_body()
    try:
        statement = classify(body.get('sql'))
        owner = session['workspace_owner']
        if not GATE.acquire(blocking=False):
            return error_response('SQL Workspace sedang sibuk. Coba lagi.', 409)
        try:
            if statement.target and 'token' not in body:
                now = time.monotonic()
                for key, confirmation in list(CONFIRMATIONS.items()):
                    if confirmation[2] < now:
                        del CONFIRMATIONS[key]
                token = secrets.token_urlsafe(24)
                CONFIRMATIONS[owner] = (token, statement.sql, now + 60)
                return jsonify(confirm=True, token=token, kind=statement.kind, target=statement.target,
                               statement=statement.sql, limit=max_affected())
            return execute(statement, owner, body.get('token'))
        finally:
            GATE.release()
    except QueryRejected as error:
        return error_response(str(error), 400)
    except (pymysql.MySQLError, OSError) as error:
        return database_failure(error)


def max_affected():
    try:
        limit = int(os.getenv('SQL_WORKSPACE_MAX_AFFECTED', '100'))
    except ValueError:
        raise QueryRejected('Batas baris terdampak di .env harus berupa bilangan bulat.') from None
    if limit < 1:
        raise QueryRejected('Batas baris terdampak di .env harus lebih besar dari nol.')
    return limit


def execute(statement, owner, token):
    if statement.target:
        confirmation = CONFIRMATIONS.get(owner)
        if (not confirmation or not isinstance(token, str) or token != confirmation[0]
                or confirmation[1] != statement.sql or confirmation[2] < time.monotonic()):
            return error_response('Konfirmasi sudah kedaluwarsa atau tidak cocok.', 409)
        del CONFIRMATIONS[owner]
        if PENDING:
            return error_response('Selesaikan transaksi yang masih menunggu Commit atau Rollback.', 409)
        limit = max_affected()
        verify_transaction_scope()
    start = time.perf_counter()
    db = connect_workspace()
    keep = False
    try:
        db.query('START TRANSACTION ' + ('READ WRITE' if statement.target else 'READ ONLY'))
        if statement.target:
            with db.cursor() as cursor:
                affected = cursor.execute(statement.sql)
            if affected > limit:
                db.rollback()
                raise QueryRejected(f'{affected} baris terpengaruh. Transaksi dibatalkan karena melampaui batas.')
            pending_token = secrets.token_urlsafe(32)
            timer = threading.Timer(PENDING_SECONDS, expire, args=(owner, pending_token))
            timer.daemon = True
            PENDING[owner] = dict(db=db, token=pending_token, timer=timer,
                                  deadline=time.monotonic() + PENDING_SECONDS)
            timer.start()
            keep = True
            return jsonify(pending=True, token=pending_token, affected=affected,
                           timeout=PENDING_SECONDS, duration_ms=elapsed(start))
        with db.cursor(pymysql.cursors.SSCursor) as cursor:
            cursor.execute(statement.sql)
            columns = [column[0] for column in cursor.description]
            if len(columns) > 64:
                raise QueryRejected('Hasil melebihi batas 64 kolom.')
            rows = cursor.fetchmany(MAX_ROWS + 1)
        return jsonify(columns=columns, rows=[[output_value(value) for value in row] for row in rows[:MAX_ROWS]],
                       truncated=len(rows) > MAX_ROWS, duration_ms=elapsed(start))
    finally:
        if not keep:
            db.close()


def elapsed(start):
    return round((time.perf_counter() - start) * 1000)


@workspace.post('/finish')
def finish():
    body = json_body()
    if body.get('action') not in ('commit', 'rollback'):
        return error_response('Pilih Commit atau Rollback.', 400)
    owner = session['workspace_owner']
    with GATE:
        tx = PENDING.get(owner)
        if not tx or tx['token'] != body.get('token'):
            return error_response('Transaksi tidak ditemukan atau sudah kedaluwarsa.', 409)
        PENDING.pop(owner)
        if tx['deadline'] <= time.monotonic():
            discard(tx)
            return error_response('Transaksi sudah kedaluwarsa dan dibatalkan.', 409)
        tx['timer'].cancel()
        try:
            if body['action'] == 'commit':
                tx['db'].commit()
            else:
                tx['db'].rollback()
        except (pymysql.MySQLError, OSError) as error:
            return database_failure(error)
        finally:
            tx['db'].close()
    return jsonify(committed=body['action'] == 'commit')

