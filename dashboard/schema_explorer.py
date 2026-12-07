import os
from collections import defaultdict
from datetime import datetime, timezone

import pymysql
from flask import Blueprint, current_app, jsonify, session
from sqlglot import exp
from sqlglot.errors import SqlglotError

from database import TABLES
from workspace import (
    MAX_DDL_BYTES, READ_ONLY_VIEWS, QueryRejected, WorkspaceMySQL,
    classify_metadata_show, configured, connect_workspace, error_response,
    fetch_show_ddl, private, read_show_ddl,
)

schema_api = Blueprint('schema', __name__, url_prefix='/api/schema')
OBJECTS = {**dict.fromkeys(TABLES, 'BASE TABLE'), **dict.fromkeys(READ_ONLY_VIEWS, 'VIEW')}
SCOPE = ', '.join(['%s'] * len(OBJECTS))
MAX_CATALOG_ROWS = 4096
MAX_RESPONSE_BYTES = 1024 * 1024


def scope_clause(alias=''):
    # The regular predicates let MariaDB narrow catalog scans. Binary
    # comparisons enforce exact names independently of catalog collation.
    return f"""{alias}TABLE_SCHEMA = %s AND {alias}TABLE_NAME IN ({SCOPE})
          AND BINARY {alias}TABLE_SCHEMA = %s AND BINARY {alias}TABLE_NAME IN ({SCOPE})"""


OBJECT_QUERY = f"""
    SELECT TABLE_NAME, TABLE_TYPE FROM INFORMATION_SCHEMA.TABLES
    WHERE {scope_clause()}
    ORDER BY TABLE_NAME
"""
COLUMN_QUERY = f"""
    SELECT TABLE_NAME, COLUMN_NAME, ORDINAL_POSITION, COLUMN_TYPE, IS_NULLABLE,
           COLUMN_DEFAULT, EXTRA, CHARACTER_SET_NAME, COLLATION_NAME
    FROM INFORMATION_SCHEMA.COLUMNS
    WHERE {scope_clause()}
    ORDER BY TABLE_NAME, ORDINAL_POSITION
"""
CONSTRAINT_QUERY = f"""
    SELECT k.TABLE_NAME, k.CONSTRAINT_NAME, t.CONSTRAINT_TYPE, k.COLUMN_NAME,
           k.REFERENCED_TABLE_SCHEMA, k.REFERENCED_TABLE_NAME, k.REFERENCED_COLUMN_NAME,
           r.UPDATE_RULE, r.DELETE_RULE, k.ORDINAL_POSITION
    FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE k
    LEFT JOIN INFORMATION_SCHEMA.TABLE_CONSTRAINTS t
      ON t.TABLE_SCHEMA = k.TABLE_SCHEMA AND t.TABLE_NAME = k.TABLE_NAME
     AND BINARY k.CONSTRAINT_SCHEMA = BINARY t.CONSTRAINT_SCHEMA
     AND BINARY k.TABLE_SCHEMA = BINARY t.TABLE_SCHEMA
     AND BINARY k.TABLE_NAME = BINARY t.TABLE_NAME
     AND BINARY k.CONSTRAINT_NAME = BINARY t.CONSTRAINT_NAME
    LEFT JOIN INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS r
      ON r.CONSTRAINT_SCHEMA = k.CONSTRAINT_SCHEMA AND r.TABLE_NAME = k.TABLE_NAME
     AND BINARY r.CONSTRAINT_SCHEMA = BINARY k.CONSTRAINT_SCHEMA
     AND BINARY r.TABLE_NAME = BINARY k.TABLE_NAME
     AND BINARY r.CONSTRAINT_NAME = BINARY k.CONSTRAINT_NAME
     AND k.REFERENCED_TABLE_NAME IS NOT NULL
    WHERE {scope_clause('k.')}
    UNION ALL
    SELECT t.TABLE_NAME, t.CONSTRAINT_NAME, t.CONSTRAINT_TYPE, NULL,
           NULL, NULL, NULL, NULL, NULL, NULL
    FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS t
    WHERE {scope_clause('t.')} AND t.CONSTRAINT_TYPE = 'CHECK'
    ORDER BY TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION
"""
INDEX_QUERY = f"""
    SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, INDEX_TYPE, COLUMN_NAME, SEQ_IN_INDEX, SUB_PART
    FROM INFORMATION_SCHEMA.STATISTICS
    WHERE {scope_clause()}
    ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX
"""


class CatalogLimit(ValueError):
    pass


def catalog_rows(db, query, database):
    with db.cursor(pymysql.cursors.DictCursor) as cursor:
        scope = (database, *OBJECTS)
        args = scope * (4 if query == CONSTRAINT_QUERY else 2)
        cursor.execute(query + ' LIMIT %s', (*args, MAX_CATALOG_ROWS + 1))
        rows = cursor.fetchall()
    if len(rows) > MAX_CATALOG_ROWS:
        raise CatalogLimit
    return rows


def default_kind(value):
    if value is None:
        return 'absent'
    if value == 'NULL':
        return 'null'
    return 'sql'


def guarantees_unique(indexes, names):
    for index in indexes:
        indexed = {column['name'] for column in index['columns']}
        if index['unique'] and indexed and None not in indexed and indexed <= names:
            return True
    return False


def cardinality(relation, objects):
    source = objects[relation['source_table']]
    target = objects[relation['target_table']]
    source_names = {pair['source'] for pair in relation['column_pairs']}
    target_names = {pair['target'] for pair in relation['column_pairs']}
    nullable = {column['name']: column['nullable'] for column in source['columns']}
    source_known = bool(source_names) and source_names <= nullable.keys()
    optional = any(nullable[name] for name in source_names) if source_known else None
    return {
        'parent_min': None if optional is None else int(not optional),
        'parent_max': 1 if guarantees_unique(target['indexes'], target_names) else 'unknown',
        'child_min': 0,
        'child_max': (1 if guarantees_unique(source['indexes'], source_names)
                      else 'N' if source_known and source['indexes'] else 'unknown'),
    }


def supplement_constraints(db, database, item, relations):
    # MariaDB 10.4 can expose the ordered key columns to SELECT-only accounts
    # while withholding constraint types and referential actions. Inspect the
    # approved table's server-generated DDL internally in this case.
    statement = classify_metadata_show(f"SHOW CREATE TABLE `{item['name']}`")
    try:
        _, row, index = fetch_show_ddl(db, statement)
        ddl = row[index]
        if len(ddl.encode('utf-8')) > MAX_DDL_BYTES:
            return
        trees = WorkspaceMySQL().parse(ddl)
    except (QueryRejected, SqlglotError, RecursionError):
        return
    except pymysql.MySQLError as error:
        if error.args[0] in {1142, 1143, 1146}:
            return
        raise
    if len(trees) != 1 or not isinstance(trees[0], exp.Create) or not isinstance(trees[0].this, exp.Schema):
        return
    by_name = {relation['name']: relation for relation in relations
               if relation['source_table'] == item['name']}
    checks = {constraint['name'] for constraint in item['constraints'] if constraint['type'] == 'CHECK'}
    for definition in trees[0].this.expressions:
        if isinstance(definition, exp.ColumnDef):
            for option in definition.args.get('constraints', []):
                if (isinstance(option.kind, exp.CheckColumnConstraint)
                        and option.name and option.name not in checks):
                    item['constraints'].append(dict(name=option.name, type='CHECK', columns=[definition.name]))
                    checks.add(option.name)
            continue
        if not isinstance(definition, exp.Constraint):
            continue
        for key in definition.expressions:
            if isinstance(key, exp.CheckColumnConstraint) and definition.name not in checks:
                item['constraints'].append(dict(name=definition.name, type='CHECK', columns=[]))
                checks.add(definition.name)
            if not isinstance(key, exp.ForeignKey) or definition.name not in by_name:
                continue
            relation = by_name[definition.name]
            reference = key.args.get('reference')
            if not isinstance(reference, exp.Reference) or not isinstance(reference.this, exp.Schema):
                continue
            target = reference.this.this
            columns = list(zip((col.name for col in key.expressions),
                               (col.name for col in reference.this.expressions), strict=False))
            pairs = [(pair['source'], pair['target']) for pair in relation['column_pairs']]
            if (not isinstance(target, exp.Table) or target.catalog or target.db not in ('', database)
                    or target.name != relation['target_table'] or columns != pairs):
                continue
            rules = {'on_update': 'RESTRICT', 'on_delete': 'RESTRICT'}
            for option in reference.args.get('options', []):
                for prefix, rule in (('ON UPDATE ', 'on_update'), ('ON DELETE ', 'on_delete')):
                    if option.startswith(prefix):
                        rules[rule] = option[len(prefix):]
            for rule, value in rules.items():
                if relation[rule] is None:
                    relation[rule] = value


def load_catalog(db, database, detailed):
    objects = {}
    for row in catalog_rows(db, OBJECT_QUERY, database):
        name, kind = row['TABLE_NAME'], row['TABLE_TYPE']
        if OBJECTS.get(name) == kind:
            objects[name] = dict(name=name, kind='view' if kind == 'VIEW' else 'table')
    if not detailed or not objects:
        return objects, []
    for item in objects.values():
        item.update(columns=[], constraints=[], indexes=[])
    for row in catalog_rows(db, COLUMN_QUERY, database):
        if row['TABLE_NAME'] not in objects:
            continue
        value = row['COLUMN_DEFAULT']
        objects[row['TABLE_NAME']]['columns'].append(dict(
            name=row['COLUMN_NAME'], ordinal=row['ORDINAL_POSITION'], type=row['COLUMN_TYPE'],
            nullable=row['IS_NULLABLE'] == 'YES', default=value, default_kind=default_kind(value),
            extra=row['EXTRA'], charset=row['CHARACTER_SET_NAME'], collation=row['COLLATION_NAME'],
            keys=[], indexes=[],
        ))
    constraint_groups = defaultdict(list)
    index_groups = defaultdict(list)
    for row in catalog_rows(db, CONSTRAINT_QUERY, database):
        constraint_groups[row['TABLE_NAME'], row['CONSTRAINT_NAME']].append(row)
    for row in catalog_rows(db, INDEX_QUERY, database):
        index_groups[row['TABLE_NAME'], row['INDEX_NAME']].append(row)
    relations = []
    supplement = set()
    for (table, name), rows in constraint_groups.items():
        if objects.get(table, {}).get('kind') != 'table':
            continue
        first = rows[0]
        kind = first['CONSTRAINT_TYPE']
        if kind is None:
            supplement.add(table)
            if first['REFERENCED_TABLE_NAME'] is not None:
                kind = 'FOREIGN KEY'
            elif name == 'PRIMARY':
                kind = 'PRIMARY KEY'
            elif (table, name) in index_groups and index_groups[table, name][0]['NON_UNIQUE'] == 0:
                kind = 'UNIQUE'
            else:
                continue
        columns = [row['COLUMN_NAME'] for row in rows if row['COLUMN_NAME'] is not None]
        if kind == 'FOREIGN KEY':
            target = first['REFERENCED_TABLE_NAME']
            if objects.get(target, {}).get('kind') != 'table' or not all(
                row['REFERENCED_TABLE_SCHEMA'] == database and row['REFERENCED_TABLE_NAME'] == target
                and row['COLUMN_NAME'] is not None and row['REFERENCED_COLUMN_NAME'] is not None
                for row in rows
            ):
                continue
            relations.append(dict(
                name=name, source_table=table, target_table=target,
                column_pairs=[dict(source=row['COLUMN_NAME'], target=row['REFERENCED_COLUMN_NAME'])
                              for row in rows],
                on_delete=first['DELETE_RULE'], on_update=first['UPDATE_RULE'],
            ))
        objects[table]['constraints'].append(dict(name=name, type=kind, columns=columns))

    for (table, name), rows in index_groups.items():
        if objects.get(table, {}).get('kind') != 'table':
            continue
        objects[table]['indexes'].append(dict(
            name=name, unique=rows[0]['NON_UNIQUE'] == 0, type=rows[0]['INDEX_TYPE'],
            columns=[dict(name=row['COLUMN_NAME'], ordinal=row['SEQ_IN_INDEX'],
                          prefix_length=row['SUB_PART']) for row in rows],
        ))
    for item in objects.values():
        if item['kind'] == 'table' and (item['name'] in supplement or not item['constraints']):
            supplement_constraints(db, database, item, relations)
        for column in item['columns']:
            for constraint in item['constraints']:
                if column['name'] in constraint['columns']:
                    column['keys'].append({
                        'PRIMARY KEY': 'PK', 'FOREIGN KEY': 'FK', 'UNIQUE': (
                            'UNIQUE' if len(constraint['columns']) == 1 else 'UNIQUE komposit'
                        )
                    }.get(constraint['type'], constraint['type']))
            column['keys'] = sorted(set(column['keys']))
            column['indexes'] = [
                index['name'] for index in item['indexes']
                if any(part['name'] == column['name'] for part in index['columns'])
            ]
    for relation in relations:
        relation['cardinality'] = cardinality(relation, objects)
    return objects, relations


@schema_api.before_request
def authorize_schema():
    if not configured():
        return error_response('Setup akun SQL Workspace diperlukan.', 503)
    if not session.get('workspace_owner'):
        return error_response('Login admin SQL Workspace diperlukan.', 401)


schema_api.after_request(private)


@schema_api.get('/tables')
@schema_api.get('/tables/<name>')
@schema_api.get('/erd', defaults={'erd': True})
def schema_metadata(name=None, erd=False):
    if name is not None and name not in OBJECTS:
        return error_response('Objek skema tidak tersedia.', 404)
    try:
        db = connect_workspace()
        try:
            db.query('START TRANSACTION READ ONLY')
            objects, relations = load_catalog(db, os.environ['DB_NAME'], erd or name is not None)
            payload = dict(refreshed_at=datetime.now(timezone.utc).isoformat())
            if name is not None:
                if name not in objects:
                    return error_response('Objek skema belum tersedia untuk akun workspace.', 404)
                payload.update(objects[name])
                payload['foreign_keys'] = [
                    relation for relation in relations
                    if name in (relation['source_table'], relation['target_table'])
                ]
                kind = 'VIEW' if objects[name]['kind'] == 'view' else 'TABLE'
                statement = classify_metadata_show(f'SHOW CREATE {kind} `{name}`')
                try:
                    _, row, index = read_show_ddl(db, statement)
                    payload['ddl'] = row[index]
                except QueryRejected:
                    payload.update(ddl=None, ddl_error='Definisi objek tidak dapat ditampilkan.')
                except pymysql.MySQLError as error:
                    if error.args[0] not in {1142, 1143, 1146, 1356}:
                        raise
                    payload.update(ddl=None, ddl_error='Definisi tidak tersedia. Periksa objek dan izin SHOW VIEW.')
            else:
                payload.update(tables=list(objects.values()), unavailable=sorted(OBJECTS.keys() - objects.keys()))
                if erd:
                    payload['foreign_keys'] = relations
        finally:
            db.close()
        response = jsonify(payload)
        if response.calculate_content_length() > MAX_RESPONSE_BYTES:
            raise CatalogLimit
        return response
    except CatalogLimit:
        return error_response('Metadata skema melampaui batas ukuran.', 413)
    except (pymysql.MySQLError, OSError, QueryRejected) as error:
        code = error.args[0] if error.args and isinstance(error.args[0], int) else None
        current_app.logger.error('Schema metadata request failed (%s, %s)', type(error).__name__, code)
        return error_response('Gagal membaca skema. Periksa layanan dan izin SQL Workspace.', 503)
