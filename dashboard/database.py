import os
from datetime import date, datetime

import pymysql
from flask import g

TABLES = ('batas_parameter', 'parameter', 'pengukuran', 'sensor', 'status_sensor', 'tanaman', 'tangki')


def connection():
    if 'db' not in g:
        g.db = pymysql.connect(
            host=os.environ['DB_HOST'], port=int(os.environ['DB_PORT']),
            user=os.environ['DB_USER'], password=os.environ.get('DB_PASSWORD', ''),
            database=os.environ['DB_NAME'], charset='utf8mb4', autocommit=True,
            connect_timeout=3, read_timeout=10, write_timeout=10,
            cursorclass=pymysql.cursors.DictCursor,
        )
    return g.db


def close_connection(_error):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def select(sql, args=None):
    with connection().cursor() as cursor:
        cursor.execute(sql, args)
        return [
            {key: value.isoformat() if isinstance(value, (date, datetime)) else value
             for key, value in row.items()}
            for row in cursor.fetchall()
        ]


def monitoring_data():
    db = connection()
    with db.cursor() as cursor:
        cursor.execute('START TRANSACTION READ ONLY')
    try:
        return {
            'plants': select('SELECT * FROM tanaman ORDER BY id_tanaman'),
            'tanks': select('SELECT * FROM tangki ORDER BY id_tangki'),
            'sensors': select("""
                SELECT s.*, ss.status, ss.waktu AS waktu_status
                FROM sensor s
                LEFT JOIN status_sensor ss ON ss.id_status = (
                    SELECT id_status FROM status_sensor
                    WHERE id_sensor = s.id_sensor
                    ORDER BY waktu DESC, id_status DESC LIMIT 1
                )
                ORDER BY s.id_sensor
            """),
            'metrics': select("""
                SELECT p.*, b.batas_min, b.batas_max
                FROM parameter p
                LEFT JOIN batas_parameter b ON b.id_parameter = p.id_parameter
                ORDER BY p.id_parameter
            """),
            'readings': select("""
                SELECT id_parameter, nilai, waktu FROM pengukuran
                ORDER BY waktu, id_pengukuran
            """),
        }
    finally:
        db.rollback()


def catalog_identifier(name):
    # PyMySQL applies percent substitution even inside quoted identifiers.
    return '`' + name.replace('`', '``').replace('%', '%%') + '`'


def table_data(table, search, sort, descending, page, size):
    if table not in TABLES:
        return None
    columns = [row['COLUMN_NAME'] for row in select("""
        SELECT COLUMN_NAME FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND BINARY TABLE_SCHEMA = BINARY DATABASE()
          AND TABLE_NAME = %s AND BINARY TABLE_NAME = %s
        ORDER BY ORDINAL_POSITION
    """, (table, table))]
    if not columns:
        return None
    if sort and sort not in columns:
        raise ValueError('Kolom pengurutan tidak tersedia.')
    primary_key = [row['COLUMN_NAME'] for row in select("""
        SELECT COLUMN_NAME FROM information_schema.KEY_COLUMN_USAGE
        WHERE TABLE_SCHEMA = DATABASE() AND BINARY TABLE_SCHEMA = BINARY DATABASE()
          AND TABLE_NAME = %s AND BINARY TABLE_NAME = %s
          AND CONSTRAINT_NAME = 'PRIMARY'
        ORDER BY ORDINAL_POSITION
    """, (table, table)) if row['COLUMN_NAME'] in columns]
    order_columns = dict.fromkeys(([sort] if sort else []) + (primary_key or columns))
    direction = 'DESC' if descending else 'ASC'
    order = ', '.join(f'{catalog_identifier(column)} {direction}' for column in order_columns)
    where = ''
    args = ()
    if search:
        match = ' OR '.join(f'LOCATE(LOWER(%s), LOWER(CAST({catalog_identifier(col)} AS CHAR))) > 0'
                            for col in columns)
        where = f'WHERE ({match})'
        args = (search,) * len(columns)
    total = select(f'SELECT COUNT(*) AS total FROM `{table}` {where}', args)[0]['total']
    pages = max(1, (total + size - 1) // size)
    page = min(page, pages)
    rows = select(
        f'SELECT * FROM `{table}` {where} ORDER BY {order} LIMIT %s OFFSET %s',
        (*args, size, (page - 1) * size),
    )
    return dict(columns=columns, rows=rows, total=total, page=page, pages=pages)
