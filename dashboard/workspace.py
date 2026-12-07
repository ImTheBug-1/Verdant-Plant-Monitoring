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
from sqlglot import exp, TokenType
from sqlglot.dialects.mysql import MySQL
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
READ_ONLY_VIEWS = frozenset({'v_laporan_pengukuran'})
MAX_DDL_BYTES = 65536
METADATA_SHOW = {
    ('CREATE', 'TABLE'): 'CREATE TABLE',
    ('CREATE', 'VIEW'): 'CREATE VIEW',
    ('INDEX', 'FROM'): 'INDEX FROM',
    ('KEYS', 'FROM'): 'INDEX FROM',
    ('FULL', 'COLUMNS', 'FROM'): 'FULL COLUMNS FROM',
    ('COLUMNS', 'FROM'): 'COLUMNS FROM',
}
MAX_AST_NODES = 1000
MAX_AST_DEPTH = 48
MAX_JOINS = 8
MAX_QUERY_BLOCKS = 24

FUNCTIONS = {
    'ABS': 'this', 'AVG': 'this', 'CAST': 'this to safe', 'CEIL': 'this',
    'COALESCE': 'this expressions', 'CONCAT': 'expressions coalesce safe',
    'COUNT': 'this expressions big_int', 'CURRENT_DATE': '',
    'AND': 'this expression', 'OR': 'this expression', 'EXISTS': 'this',
    'CURRENT_TIMESTAMP': 'this', 'DATE': 'this', 'FLOOR': 'this',
    'IF': 'this true false', 'LENGTH': 'this binary', 'LOWER': 'this',
    'MAX': 'this expressions', 'MIN': 'this expressions', 'NULLIF': 'this expression',
    'ROUND': 'this decimals', 'SUM': 'this', 'TRIM': 'this expression position',
    'UPPER': 'this', 'CASE': 'this ifs default',
}
READ_FUNCTIONS = {
    'TIMESTAMPDIFF': 'this expression unit',
    'TS_OR_DS_TO_DATE': 'this', 'YEAR': 'this', 'MONTH': 'this', 'DAY': 'this',
    'HOUR': 'this', 'MINUTE': 'this', 'SECOND': 'this',
    'STDDEV': 'this', 'STDDEV_POP': 'this', 'STDDEV_SAMP': 'this',
    'VARIANCE': 'this',
    'POWER': 'this expression', 'SQRT': 'this', 'EXP': 'this',
}
NATIVE_CALL_ARITIES = {
    'FROM_UNIXTIME': (1, 2), 'DATE_FORMAT': (2,), 'DATE_ADD': (2,), 'DATE_SUB': (2,),
    'UNIX_TIMESTAMP': (0, 1), 'NOW': (0, 1), 'TIMESTAMPADD': (3,),
    'MOD': (2,), 'LOG': (1, 2), 'LOG10': (1,), 'VAR_POP': (1,), 'VAR_SAMP': (1,),
}
SIMPLE_UNITS = frozenset('MICROSECOND SECOND MINUTE HOUR DAY WEEK MONTH QUARTER YEAR'.split())
DATE_INTERVAL_UNITS = SIMPLE_UNITS | frozenset("""
    SECOND_MICROSECOND MINUTE_MICROSECOND MINUTE_SECOND HOUR_MICROSECOND
    HOUR_SECOND HOUR_MINUTE DAY_MICROSECOND DAY_SECOND DAY_MINUTE DAY_HOUR YEAR_MONTH
""".split())


class WorkspaceMySQL(MySQL):
    class Parser(MySQL.Parser):
        # Preserve MariaDB calls whose generic SQLGlot forms change the
        # aggregate, numeric behavior, or operator precedence.
        FUNCTIONS = {
            name: builder for name, builder in MySQL.Parser.FUNCTIONS.items()
            if name not in NATIVE_CALL_ARITIES
        }

        def _parse_interval_span(self, value):
            # MariaDB rounds numeric intervals differently from text intervals.
            # Keep the input type and require a separate unit token.
            unit = None if self._match(TokenType.ALIAS, advance=False) else self._parse_var(
                any_token=True, upper=True
            )
            return self.expression(exp.Interval, this=value, unit=unit)


NODES = {
    'Alias': 'this alias', 'Between': 'this low high', 'Boolean': 'this',
    'Column': 'this table', 'CTE': 'this alias', 'DataType': 'this expressions nested',
    'DataTypeParam': 'this', 'Distinct': 'expressions', 'Div': 'this expression safe typed',
    'From': 'this', 'Group': 'expressions', 'Having': 'this',
    'Identifier': 'this quoted', 'In': 'this expressions query',
    'Join': 'this on side kind using method', 'Like': 'this expression',
    'Limit': 'expression', 'Literal': 'this is_string', 'Neg': 'this', 'Not': 'this',
    'Null': '', 'Offset': 'expression', 'Order': 'expressions',
    'Ordered': 'this desc nulls_first', 'Paren': 'this', 'Schema': 'this expressions',
    'Select': 'with_ expressions distinct from_ joins where group having order limit offset',
    'Star': '', 'Subquery': 'this alias', 'Table': 'this alias joins', 'TableAlias': 'this columns',
    'Tuple': 'expressions', 'Values': 'expressions', 'Where': 'this', 'With': 'expressions',
    **dict.fromkeys('Add EQ GT GTE Is LT LTE Mod Mul NEQ Sub'.split(), 'this expression'),
    **dict.fromkeys(('Union', 'Intersect', 'Except'), 'with_ this expression distinct order limit offset'),
}
DB_ERRORS = {
    1048: 'Kolom wajib tidak boleh NULL.',
    1052: 'Nama kolom ambigu.',
    1054: 'Kolom tidak dikenal. Periksa nama kolom dan alias.',
    1062: 'Nilai unik atau primary key sudah digunakan.',
    1064: 'Sintaks SQL ditolak MariaDB.',
    1142: 'Akun workspace tidak memiliki izin untuk statement ini.',
    1146: 'Tabel atau view belum tersedia.',
    1205: 'Waktu tunggu penguncian baris habis.',
    1213: 'Transaksi bertabrakan dengan transaksi lain. Coba lagi.',
    1264: 'Nilai berada di luar rentang tipe data.',
    1347: 'Jenis objek tidak cocok dengan perintah SHOW.',
    1356: 'View atau dependensinya tidak tersedia untuk akun workspace.',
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
    metadata_object: str = ''


def classify_metadata_show(sql):
    # A complete grammar for these SHOW forms. SQLGlot can collapse
    # unsupported SHOW variants into Command nodes and discard arguments.
    match = re.fullmatch(
        r'SHOW[ \t\r\n]+([a-z]+(?:[ \t\r\n]+[a-z]+){1,2})[ \t\r\n]+'
        r'(`[a-z_]+`|[a-z_]+)[ \t\r\n]*;?', sql, re.I | re.ASCII,
    )
    if match:
        operation = METADATA_SHOW.get(tuple(match[1].upper().split()))
        name = match[2].strip('`').lower()
        allowed = READ_ONLY_VIEWS if operation == 'CREATE VIEW' else TABLES
        if operation and name in allowed:
            return Statement(f'SHOW {operation} `{name}`', operation, metadata_object=name)
    raise QueryRejected('SHOW tidak didukung. Gunakan SHOW TABLES atau bentuk metadata dengan satu nama objek aplikasi.')


def reject_extra_args(node, allowed):
    present = {key for key, value in node.args.items() if value is not None and value != []}
    if present.difference(allowed.split()):
        raise QueryRejected('Sintaks atau opsi SQL tersebut tidak diizinkan.')


def validate_function(node, read_only):
    if isinstance(node, exp.Anonymous):
        name = node.name.upper()
        if ((not read_only and name != 'MOD') or not isinstance(node.this, str)
                or len(node.expressions) not in NATIVE_CALL_ARITIES.get(name, ())):
            raise QueryRejected('Fungsi SQL tersebut tidak diizinkan.')
        reject_extra_args(node, 'this expressions')
        if name == 'TIMESTAMPADD':
            unit = node.expressions[0]
            if (not isinstance(unit, exp.Column) or unit.table or not isinstance(unit.this, exp.Identifier)
                    or unit.this.quoted or unit.name.upper() not in SIMPLE_UNITS):
                raise QueryRejected('Gunakan unit MariaDB yang didukung.')
        if name in {'DATE_ADD', 'DATE_SUB'} and not isinstance(node.expressions[1], exp.Interval):
            raise QueryRejected('DATE_ADD dan DATE_SUB memerlukan INTERVAL MariaDB.')
        if name == 'NOW' and node.expressions:
            precision = node.expressions[0]
            if (not isinstance(precision, exp.Literal) or not precision.is_int
                    or precision.this not in {'0', '1', '2', '3', '4', '5', '6'}):
                raise QueryRejected('Presisi NOW harus berupa bilangan bulat dari 0 hingga 6.')
        return
    name = node.sql_name()
    args = FUNCTIONS.get(name)
    if args is None and read_only:
        args = READ_FUNCTIONS.get(name)
    if args is None:
        raise QueryRejected('Fungsi SQL tersebut tidak diizinkan.')
    reject_extra_args(node, args)
    if isinstance(node, exp.TimestampDiff):
        validate_unit(node.args.get('unit'), SIMPLE_UNITS)


def validate_unit(unit, allowed):
    if not isinstance(unit, exp.Var) or unit.name.upper() not in allowed:
        raise QueryRejected('Gunakan unit MariaDB yang didukung.')


def validate_tree(tree, target=''):
    # Each CTE body sees inherited names and preceding siblings. The main
    # query sees the completed WITH list. Inner scopes never export names.
    pending = [(tree, frozenset(), 1)]
    nodes = joins = blocks = 0
    while pending:
        node, visible_ctes, depth = pending.pop()
        nodes += 1
        joins += isinstance(node, exp.Join)
        blocks += isinstance(node, (*READS, exp.CTE))
        if nodes > MAX_AST_NODES or depth > MAX_AST_DEPTH or joins > MAX_JOINS or blocks > MAX_QUERY_BLOCKS:
            raise QueryRejected('Query terlalu kompleks. Kurangi JOIN, subquery, atau ekspresi.')
        if isinstance(node, WRITES):
            if node is not tree:
                raise QueryRejected('Statement perubahan hanya boleh berada di tingkat utama.')
        elif isinstance(node, exp.Func):
            validate_function(node, read_only=not target)
        elif isinstance(node, exp.Interval):
            parent = node.parent
            if (not isinstance(parent, exp.Anonymous) or parent.name.upper() not in {'DATE_ADD', 'DATE_SUB'}
                    or node.index != 1):
                raise QueryRejected('INTERVAL hanya didukung pada DATE_ADD dan DATE_SUB.')
            reject_extra_args(node, 'this unit')
            validate_unit(node.args.get('unit'), DATE_INTERVAL_UNITS)
        elif (isinstance(node, exp.Var) and node.arg_key == 'unit'
              and isinstance(node.parent, (exp.Interval, exp.TimestampDiff))):
            reject_extra_args(node, 'this')
        else:
            args = NODES.get(type(node).__name__)
            if args is None:
                raise QueryRejected('Sintaks atau opsi SQL tersebut tidak diizinkan.')
            reject_extra_args(node, args)
        if isinstance(node, exp.Identifier) and any(c in node.name for c in ('`', '\\', '\x00')):
            raise QueryRejected('Identifier SQL tidak didukung.')
        if isinstance(node, exp.Table):
            if (not isinstance(node.this, exp.Identifier)
                    or (node.name.lower() not in TABLES and node.name.lower() not in READ_ONLY_VIEWS
                        and node.name not in visible_ctes)):
                raise QueryRejected('Akses dibatasi ke tabel aplikasi dan view laporan tanpa nama schema.')

        with_clause = node.args.get('with_')
        if with_clause is None:
            pending.extend((child, visible_ctes, depth + 1) for child in node.iter_expressions())
            continue
        reject_extra_args(with_clause, NODES['With'])
        local_names = set()
        for cte in with_clause.expressions:
            if not isinstance(cte, exp.CTE) or not isinstance(cte.this, (*READS, exp.Subquery)):
                raise QueryRejected('CTE harus berisi query baca.')
            name = cte.alias
            if not name or name in local_names:
                raise QueryRejected('Nama CTE harus unik dalam satu WITH.')
            pending.append((cte, visible_ctes | local_names, depth + 2))
            local_names.add(name)
        nodes += 1
        pending.extend((child, visible_ctes | local_names, depth + 1)
                       for child in node.iter_expressions() if child is not with_clause)


def parse_statement(sql):
    dialect = WorkspaceMySQL()
    tokens = dialect.tokenize(sql)
    if any(comment.upper().startswith(('!', 'M!'))
           for token in tokens for comment in token.comments):
        raise QueryRejected('Komentar SQL yang dapat dieksekusi tidak diizinkan.')
    trees = dialect.parser().parse(tokens, sql)
    if len(trees) != 1 or not isinstance(trees[0], (*READS, *WRITES)):
        raise QueryRejected('Gunakan satu SELECT, SHOW TABLES, DESCRIBE, EXPLAIN SELECT, INSERT, UPDATE, atau DELETE.')
    return trees[0]


def validate_write(tree):
    table = tree.this.this if isinstance(tree.this, exp.Schema) else tree.this
    if not isinstance(table, exp.Table) or table.name.lower() not in TABLES:
        raise QueryRejected('Perubahan harus menargetkan satu tabel aplikasi.')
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
    return table.name.lower()


def classify(sql):
    if not isinstance(sql, str) or not sql.strip() or len(sql) > MAX_SQL:
        raise QueryRejected(f'Isi satu statement SQL, maksimal {MAX_SQL} karakter.')
    sql = sql.strip()
    if re.fullmatch(r'SHOW\s+TABLES\s*;?', sql, re.I):
        return Statement('SHOW TABLES', 'SHOW')
    if re.match(r'SHOW\b', sql, re.I):
        return classify_metadata_show(sql)
    describe = re.fullmatch(r'(?:DESCRIBE|DESC)\s+(`[a-z_]+`|[a-z_]+)\s*;?', sql, re.I | re.ASCII)
    if describe and (name := describe[1].strip('`').lower()) in TABLES:
        return Statement(f'DESCRIBE `{name}`', 'DESCRIBE')
    explain = re.match(r'EXPLAIN\s+', sql, re.I)
    if explain:
        sql = sql[explain.end():]
    try:
        tree = parse_statement(sql)
        target = ''
        if isinstance(tree, WRITES):
            if explain:
                raise QueryRejected('EXPLAIN hanya mendukung query baca.')
            target = validate_write(tree)
        validate_tree(tree, target)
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
        rendered = parse_statement(normalized)
        if type(rendered) is not type(tree):
            raise QueryRejected('Normalisasi mengubah jenis statement.')
        if target and (validate_write(rendered) != target or rendered.this != tree.this):
            raise QueryRejected('Normalisasi mengubah target statement.')
        validate_tree(rendered, target)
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
        if not match or match[2] != os.environ['DB_NAME']:
            raise QueryRejected('Akun workspace harus memiliki izin terbatas per tabel sesuai README.')
        privileges = set(match[1].upper().split(', '))
        table = match[3]
        if not ((table in TABLES and privileges <= allowed)
                or (table in READ_ONLY_VIEWS and privileges in ({'SELECT'}, {'SELECT', 'SHOW VIEW'}))):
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


def safe_ddl(db, statement, raw):
    if not isinstance(raw, str) or len(raw.encode('utf-8')) > MAX_DDL_BYTES:
        raise QueryRejected('DDL tidak tersedia dalam batas ukuran.')
    name = statement.metadata_object
    if statement.kind == 'CREATE TABLE':
        if not raw.startswith(f'CREATE TABLE `{name}` ('):
            raise QueryRejected('Definisi tabel aplikasi tidak tersedia.')
        schema = os.environ['DB_NAME']
        with db.cursor() as cursor:
            cursor.execute("""
                SELECT DISTINCT REFERENCED_TABLE_SCHEMA, REFERENCED_TABLE_NAME
                FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                  AND BINARY TABLE_SCHEMA = %s AND BINARY TABLE_NAME = %s
                  AND REFERENCED_TABLE_NAME IS NOT NULL
            """, (schema, name, schema, name))
            if any(ref_schema != schema or target not in TABLES for ref_schema, target in cursor):
                raise QueryRejected('Definisi tabel merujuk objek di luar skema aplikasi.')
        return raw

    header = re.match(
        r'CREATE ALGORITHM=(UNDEFINED|MERGE|TEMPTABLE) '
        r'DEFINER=`(?:[^`]|\x60\x60)*?`@`(?:[^`]|\x60\x60)*?` '
        r'SQL SECURITY (INVOKER|DEFINER) VIEW `' + re.escape(name) + r'` AS ',
        raw,
    )
    if header:
        body = raw[header.end():]
        schema = os.environ['DB_NAME']
        try:
            tree = parse_statement(body)
            refs = set()
            for node in tree.find_all(exp.Table, exp.Column):
                if node.catalog or (node.db and node.db != schema):
                    raise QueryRejected('Referensi di luar skema.')
                node.set('db', None)
                if isinstance(node, exp.Table):
                    if node.name not in TABLES:
                        raise QueryRejected('Referensi di luar tabel aplikasi.')
                    refs.add(node.name)
            validate_tree(tree)
            with db.cursor() as cursor:
                placeholders = ', '.join(['%s'] * len(refs))
                if refs:
                    scope = (schema, *sorted(refs))
                    cursor.execute(
                        "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = %s "
                        f"AND TABLE_TYPE = 'BASE TABLE' AND TABLE_NAME IN ({placeholders}) "
                        f"AND BINARY TABLE_SCHEMA = %s AND BINARY TABLE_NAME IN ({placeholders})",
                        (*scope, *scope),
                    )
                    if {row[0] for row in cursor.fetchall()} != refs:
                        raise QueryRejected('Referensi bukan tabel aplikasi.')
            if isinstance(tree, READS):
                return f'CREATE ALGORITHM={header[1]} SQL SECURITY {header[2]} VIEW `{name}` AS {body}'
        except (QueryRejected, SqlglotError, RecursionError):
            pass
    raise QueryRejected('Definisi view tidak dapat ditampilkan dengan aman.')


def fetch_show_ddl(db, statement):
    with db.cursor() as cursor:
        cursor.execute(statement.sql)
        columns = [column[0] for column in cursor.description]
        row = cursor.fetchone()
    expected = 'Create View' if statement.kind == 'CREATE VIEW' else 'Create Table'
    if not row or expected not in columns:
        raise QueryRejected('Definisi objek tidak tersedia.')
    return columns, row, columns.index(expected)


def read_show_ddl(db, statement):
    columns, row, index = fetch_show_ddl(db, statement)
    result = list(row)
    result[index] = safe_ddl(db, statement, row[index])
    return columns, result, index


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
        if statement.kind in {'CREATE TABLE', 'CREATE VIEW'}:
            columns, row, ddl_index = read_show_ddl(db, statement)
            return jsonify(columns=columns,
                           rows=[[value if index == ddl_index else output_value(value)
                                  for index, value in enumerate(row)]],
                           truncated=False, duration_ms=elapsed(start))
        if statement.metadata_object:
            with db.cursor() as cursor:
                cursor.execute("""
                    SELECT 1 FROM INFORMATION_SCHEMA.TABLES
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                      AND BINARY TABLE_SCHEMA = %s AND BINARY TABLE_NAME = %s
                      AND TABLE_TYPE = 'BASE TABLE'
                """, (os.environ['DB_NAME'], statement.metadata_object) * 2)
                if not cursor.fetchone():
                    raise QueryRejected('Tabel aplikasi tidak tersedia.')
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

