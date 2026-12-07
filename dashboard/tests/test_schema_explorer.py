import os
import re
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import pymysql
from sqlglot import __version__ as sqlglot_version
from werkzeug.security import generate_password_hash

from app import app
from schema_explorer import (
    COLUMN_QUERY, CONSTRAINT_QUERY, INDEX_QUERY, MAX_CATALOG_ROWS, OBJECT_QUERY, load_catalog,
)
from workspace import PENDING, QueryRejected, classify, safe_ddl, verify_grants


def object_row(name, kind='BASE TABLE'):
    return dict(TABLE_NAME=name, TABLE_TYPE=kind)


def column(table, name, ordinal, nullable=False, default=None):
    return dict(TABLE_NAME=table, COLUMN_NAME=name, ORDINAL_POSITION=ordinal,
                COLUMN_TYPE='varchar(10)', IS_NULLABLE='YES' if nullable else 'NO',
                COLUMN_DEFAULT=default, EXTRA='', CHARACTER_SET_NAME='utf8mb4',
                COLLATION_NAME='utf8mb4_general_ci')


def constraint(table, name, kind, field, target=None, target_field=None, schema='fixture'):
    return dict(TABLE_NAME=table, CONSTRAINT_NAME=name, CONSTRAINT_TYPE=kind,
                COLUMN_NAME=field, REFERENCED_TABLE_NAME=target,
                REFERENCED_TABLE_SCHEMA=schema, REFERENCED_COLUMN_NAME=target_field,
                UPDATE_RULE='CASCADE' if target else None, DELETE_RULE='RESTRICT' if target else None)


def index(table, name, field, ordinal, unique, prefix=None):
    return dict(TABLE_NAME=table, INDEX_NAME=name, COLUMN_NAME=field, SEQ_IN_INDEX=ordinal,
                INDEX_TYPE='BTREE', NON_UNIQUE=int(not unique), SUB_PART=prefix)


class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.addCleanup(app.config.update, SECRET_KEY=app.secret_key)
        app.secret_key = 'fixture-secret-for-schema-tests-0123456789'
        env = patch.dict(os.environ, DB_NAME='fixture', SQL_WORKSPACE_USER='workspace_fixture',
                         SQL_WORKSPACE_PASSWORD='fixture', SQL_WORKSPACE_ADMIN_HASH='scrypt:fixture')
        env.start()
        self.addCleanup(env.stop)

    def authenticate(self):
        with self.client.session_transaction() as state:
            state['workspace_owner'] = 'metadata-test'

    def test_expired_session_cannot_read_metadata(self):
        with patch('itsdangerous.timed.TimestampSigner.get_timestamp',
                   return_value=int(time.time()) - 7200):
            self.authenticate()
        with patch('schema_explorer.connect_workspace') as connect:
            response = self.client.get('/api/schema/erd')
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        connect.assert_not_called()

    def test_auth_scope_and_missing_view(self):
        with patch('schema_explorer.connect_workspace') as connect:
            for path in ('tables', 'tables/sensor', 'erd'):
                response = self.client.get('/api/schema/' + path)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.headers['Cache-Control'], 'no-store')
            self.authenticate()
            for name in ('Sensor', 'other.sensor', 'mysql', 'unlisted'):
                self.assertEqual(self.client.get('/api/schema/tables/' + name).status_code, 404)
            connect.assert_not_called()
            with patch('schema_explorer.catalog_rows', return_value=[object_row('sensor'), object_row('secret')]):
                result = self.client.get('/api/schema/tables').get_json()
                self.assertEqual(result['tables'], [{'kind': 'table', 'name': 'sensor'}])
                self.assertIn('v_laporan_pengukuran', result['unavailable'])
            with patch('schema_explorer.catalog_rows', return_value=[]):
                self.assertEqual(self.client.get('/api/schema/tables/v_laporan_pengukuran').status_code, 404)
                self.assertEqual(self.client.get('/api/schema/tables/tanaman').status_code, 404)
                result = self.client.get('/api/schema/erd').get_json()
                self.assertEqual(result['tables'], [])
                self.assertEqual(result['foreign_keys'], [])

    def test_timeout_and_cursor_connection_cleanup(self):
        self.authenticate()
        db = MagicMock()
        scope = db.cursor.return_value
        scope.__enter__.return_value.execute.side_effect = pymysql.OperationalError(1969, 'internal SQL')
        with patch('schema_explorer.connect_workspace', return_value=db):
            response = self.client.get('/api/schema/erd')
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(b'internal SQL', response.data)
        scope.__exit__.assert_called_once()
        db.close.assert_called_once()
        db.commit.assert_not_called()
        db.rollback.assert_not_called()

    def test_catalog_row_limit_returns_json_and_closes_connection(self):
        self.authenticate()
        db = MagicMock()
        cursor = db.cursor.return_value.__enter__.return_value
        cursor.fetchall.return_value = [object_row('sensor')] * (MAX_CATALOG_ROWS + 1)
        with patch('schema_explorer.connect_workspace', return_value=db):
            response = self.client.get('/api/schema/tables')
        self.assertEqual(response.status_code, 413)
        self.assertIn('error', response.get_json())
        query, args = cursor.execute.call_args.args
        self.assertIn('BINARY TABLE_SCHEMA = %s', query)
        self.assertEqual((args[0], args[-1]), ('fixture', MAX_CATALOG_ROWS + 1))
        db.close.assert_called_once()

    def test_pending_transaction_untouched_and_view_without_ddl(self):
        self.authenticate()
        pending = MagicMock()
        db = MagicMock()
        with patch.dict(PENDING, {'metadata-test': {'db': pending}}), \
             patch('schema_explorer.connect_workspace', return_value=db), \
             patch('schema_explorer.catalog_rows', side_effect=lambda _, query, __:
                   [object_row('v_laporan_pengukuran', 'VIEW')] if query == OBJECT_QUERY else []), \
             patch('schema_explorer.read_show_ddl', side_effect=pymysql.OperationalError(1142, 'privilege')):
            response = self.client.get('/api/schema/tables/v_laporan_pengukuran')
            self.assertIs(PENDING['metadata-test']['db'], pending)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.get_json()['ddl'])
        self.assertIn('SHOW VIEW', response.get_json()['ddl_error'])
        self.assertEqual(pending.mock_calls, [])
        db.close.assert_called_once()

    def test_composite_keys_indexes_and_relations(self):
        objects = [object_row('sensor'), object_row('tanaman'), object_row('tangki')]
        columns = [
            column('sensor', 'a', 1), column('sensor', 'b', 2, True, 'NULL'),
            column('sensor', 'c', 3, True, "'NULL'"),
            column('tanaman', 'x', 1), column('tanaman', 'y', 2),
        ]
        constraints = [
            constraint('sensor', 'PRIMARY', 'PRIMARY KEY', 'a'),
            constraint('sensor', 'PRIMARY', 'PRIMARY KEY', 'c'),
            constraint('sensor', 'fk_first', 'FOREIGN KEY', 'a', 'tanaman', 'x'),
            constraint('sensor', 'fk_first', 'FOREIGN KEY', 'b', 'tanaman', 'y'),
            constraint('sensor', 'fk_second', 'FOREIGN KEY', 'b', 'tanaman', 'x'),
            constraint('sensor', 'fk_second', 'FOREIGN KEY', 'c', 'tanaman', 'y'),
            constraint('sensor', 'fk_self', 'FOREIGN KEY', 'c', 'sensor', 'a'),
            constraint('sensor', 'fk_hidden', 'FOREIGN KEY', 'b', 'tanaman', 'y', 'other'),
            constraint('sensor', 'uq_ab', 'UNIQUE', 'a'),
            constraint('sensor', 'uq_ab', 'UNIQUE', 'b'),
        ]
        indexes = [
            index('sensor', 'PRIMARY', 'a', 1, True), index('sensor', 'PRIMARY', 'c', 2, True),
            index('sensor', 'uq_ab', 'a', 1, True), index('sensor', 'uq_ab', 'b', 2, True),
            index('sensor', 'prefix', 'c', 1, False, 5),
            index('tanaman', 'PRIMARY', 'x', 1, True), index('tanaman', 'PRIMARY', 'y', 2, True),
        ]
        rows = dict(zip((OBJECT_QUERY, COLUMN_QUERY, CONSTRAINT_QUERY, INDEX_QUERY),
                        (objects, columns, constraints, indexes)))

        def load():
            with patch('schema_explorer.catalog_rows', side_effect=lambda _, query, __: rows[query]), \
                 patch('schema_explorer.supplement_constraints'):
                return load_catalog(None, 'fixture', True)

        catalog, relations = load()
        self.assertEqual(catalog['tangki']['columns'], [])
        fields = catalog['sensor']['columns']
        self.assertEqual([item['default_kind'] for item in fields], ['absent', 'null', 'sql'])
        self.assertEqual(fields[2]['default'], "'NULL'")
        self.assertEqual(fields[0]['keys'], ['FK', 'PK', 'UNIQUE komposit'])
        self.assertEqual(catalog['sensor']['constraints'][0]['columns'], ['a', 'c'])
        self.assertEqual(catalog['sensor']['indexes'][2]['columns'][0]['prefix_length'], 5)
        first, second, loop = relations
        self.assertEqual(first['column_pairs'], [{'source': 'a', 'target': 'x'}, {'source': 'b', 'target': 'y'}])
        self.assertEqual((first['on_update'], first['on_delete']), ('CASCADE', 'RESTRICT'))
        self.assertEqual(first['cardinality'], dict(parent_min=0, parent_max=1, child_min=0, child_max=1))
        self.assertEqual(second['cardinality']['child_max'], 'N')
        self.assertEqual(loop['cardinality']['parent_max'], 'unknown')
        indexes.append(index('sensor', 'uq_b', 'b', 1, True))
        self.assertEqual(load()[1][1]['cardinality']['child_max'], 1)
        indexes.remove(index('sensor', 'uq_ab', 'b', 2, True))
        indexes.extend([index('sensor', 'uq_ab', 'b', 2, True), index('sensor', 'uq_ab', 'c', 3, True)])
        indexes.remove(index('sensor', 'uq_b', 'b', 1, True))
        self.assertEqual(load()[1][0]['cardinality']['child_max'], 'N')


class ShowTests(unittest.TestCase):
    def test_show_shapes(self):
        for sql, canonical in (
            ('SHOW CREATE TABLE sensor;', 'SHOW CREATE TABLE `sensor`'),
            ('SHOW CREATE VIEW v_laporan_pengukuran;', 'SHOW CREATE VIEW `v_laporan_pengukuran`'),
            ('show index from `sensor`', 'SHOW INDEX FROM `sensor`'),
            ('SHOW KEYS FROM sensor', 'SHOW INDEX FROM `sensor`'),
            ('SHOW FULL COLUMNS FROM sensor', 'SHOW FULL COLUMNS FROM `sensor`'),
            ('SHOW COLUMNS FROM sensor', 'SHOW COLUMNS FROM `sensor`'),
        ):
            with self.subTest(sql=sql, sqlglot=sqlglot_version):
                statement = classify(sql)
                self.assertEqual(statement.sql, canonical)
                self.assertFalse(statement.target)

    def test_show_and_ddl_bypasses_rejected(self):
        for sql in (
            'SHOW CREATE TABLE other.sensor', 'SHOW CREATE TABLE `other.sensor`',
            'SHOW CREATE TABLE unknown', 'SHOW INDEX FROM sensor FROM other',
            'SHOW INDEX FROM sensor WHERE 1=1', 'SHOW INDEX IN sensor',
            'SHOW INDEXES FROM sensor', 'SHOW COLUMNS FROM sensor LIKE "a%"',
            'SHOW CREATE TABLE sensor; SELECT 1', 'SHOW CREATE TABLE sensor; /*! SELECT 1 */',
            'SHOW CREATE TABLE sensor /*M!100000 SELECT 1 */', 'SHOW CREATE TABLE `sensor',
            'SHOW CREATE TABLE v_laporan_pengukuran', 'SHOW CREATE VIEW sensor',
            'SHOW DATABASES', 'SHOW GRANTS', 'SHOW PROCESSLIST',
            'CREATE VIEW v_laporan_pengukuran AS SELECT 1', 'CREATE OR REPLACE VIEW x AS SELECT 1',
            'DROP VIEW v_laporan_pengukuran', 'ALTER TABLE sensor ADD x INT', 'DROP TABLE sensor',
            'TRUNCATE TABLE sensor', 'DESC `sensor', 'DESCRIBE sensor`',
            'GRANT SELECT ON sensor TO x', 'REVOKE SELECT ON sensor FROM x',
            'SELECT * FROM information_schema.COLUMNS', 'USE other', 'SET @a=1',
            'PREPARE a FROM "SELECT 1"', 'SELECT * FROM sensor INTO OUTFILE "secret"',
            'INSERT INTO v_laporan_pengukuran VALUES (1)', 'DELETE FROM v_laporan_pengukuran WHERE 1',
            'UPDATE v_laporan_pengukuran SET nilai=0 WHERE id_pengukuran=1', 'COMMIT', 'ROLLBACK',
        ):
            with self.subTest(sql=sql), self.assertRaises(QueryRejected):
                classify(sql)

    @patch.dict(os.environ, DB_NAME='fixture')
    def test_view_grant_and_definition_scope(self):
        verify_grants(['GRANT SELECT, SHOW VIEW ON `fixture`.`v_laporan_pengukuran` TO w@localhost'])
        with self.assertRaises(QueryRejected):
            verify_grants(['GRANT SELECT, SHOW VIEW ON `fixture`.`sensor` TO w@localhost'])
        statement = classify('SHOW CREATE VIEW v_laporan_pengukuran')
        header = ('CREATE ALGORITHM=UNDEFINED DEFINER=`private`@`localhost` '
                  'SQL SECURITY INVOKER VIEW `v_laporan_pengukuran` AS ')
        db = MagicMock()
        db.cursor.return_value.__enter__.return_value.fetchall.return_value = [('sensor',)]
        self.assertEqual(safe_ddl(db, statement, header + 'SELECT id_sensor FROM sensor'),
                         'CREATE ALGORITHM=UNDEFINED SQL SECURITY INVOKER VIEW `v_laporan_pengukuran` AS SELECT id_sensor FROM sensor')
        for source in ('other.sensor', 'private_table', 'v_laporan_pengukuran'):
            with self.subTest(source=source), self.assertRaises(QueryRejected):
                safe_ddl(db, statement, header + 'SELECT id_sensor FROM ' + source)


@unittest.skipUnless(os.getenv('VERDANT_SQL_TEST_PORT'), 'Requires the disposable MariaDB fixture')
class LiveSchemaTests(unittest.TestCase):
    def test_catalog_and_show_on_mariadb(self):
        password = os.environ['VERDANT_SQL_TEST_PASSWORD']
        settings = dict(DB_PORT=os.environ['VERDANT_SQL_TEST_PORT'], DB_NAME='db_plant_monitoring',
                        SQL_WORKSPACE_USER='verdant_fixture_ws', SQL_WORKSPACE_PASSWORD=password,
                        SQL_WORKSPACE_ADMIN_HASH=generate_password_hash('fixture-schema-login'))
        with patch.dict(os.environ, settings), patch.dict(app.config, SECRET_KEY='fixture-schema-secret-0123456789'):
            client = app.test_client()
            session = client.get('/api/workspace/session').get_json()
            login = client.post('/api/workspace/login', json={'password': 'fixture-schema-login'},
                                headers={'X-CSRF-Token': session['csrf']})
            self.assertEqual(login.status_code, 200, login.get_json())
            headers = {'X-CSRF-Token': login.get_json()['csrf']}
            response = client.get('/api/schema/erd')
            self.assertEqual(response.status_code, 200, response.get_json())
            erd = response.get_json()
            self.assertEqual(len(erd['tables']), 8)
            self.assertEqual(len(erd['foreign_keys']), 6)
            response = client.get('/api/schema/tables/sensor')
            self.assertEqual(response.status_code, 200, response.get_json())
            sensor = response.get_json()
            self.assertTrue(sensor['ddl'].startswith('CREATE TABLE'))
            self.assertEqual(len(sensor['foreign_keys']), 4)
            relation = next(item for item in sensor['foreign_keys'] if item['target_table'] == 'tanaman')
            self.assertEqual(relation['cardinality'], dict(parent_min=0, parent_max=1, child_min=0, child_max='N'))
            batas = next(item for item in erd['foreign_keys'] if item['source_table'] == 'batas_parameter')
            self.assertEqual(batas['cardinality']['child_max'], 1)
            for sql in ('SHOW CREATE TABLE sensor', 'SHOW INDEX FROM sensor', 'SHOW KEYS FROM sensor',
                        'SHOW FULL COLUMNS FROM sensor', 'SHOW COLUMNS FROM sensor'):
                with self.subTest(sql=sql):
                    response = client.post('/api/workspace/query', json={'sql': sql}, headers=headers)
                    self.assertEqual(response.status_code, 200, response.get_json())
            view = client.get('/api/schema/tables/v_laporan_pengukuran').get_json()
            self.assertEqual(view['kind'], 'view')
            self.assertEqual(view['foreign_keys'], [])
            result = client.post('/api/workspace/query',
                                 json={'sql': 'SHOW CREATE VIEW v_laporan_pengukuran'}, headers=headers)
            # The V5 fixture instructions provision SELECT. V6 additionally
            # exercises the sanitized DDL when the optional SHOW VIEW is present.
            with pymysql.connect(host='127.0.0.1', port=int(settings['DB_PORT']),
                                 user=settings['SQL_WORKSPACE_USER'], password=password) as db, db.cursor() as cursor:
                cursor.execute('SHOW GRANTS')
                show_view = any('SHOW VIEW' in row[0] for row in cursor)
            if show_view:
                self.assertEqual(result.status_code, 200, result.get_json())
                self.assertIn('SQL SECURITY INVOKER VIEW', view['ddl'])
                self.assertNotIn('DEFINER=', view['ddl'])
                self.assertEqual(result.get_json()['rows'][0][1], view['ddl'])
            else:
                self.assertEqual(result.status_code, 400)
                self.assertIsNone(view['ddl'])

    def test_release_sql_smoke_queries(self):
        password = os.environ['VERDANT_SQL_TEST_PASSWORD']
        settings = dict(DB_PORT=os.environ['VERDANT_SQL_TEST_PORT'], DB_NAME='db_plant_monitoring',
                        SQL_WORKSPACE_USER='verdant_fixture_ws', SQL_WORKSPACE_PASSWORD=password,
                        SQL_WORKSPACE_ADMIN_HASH=generate_password_hash('fixture-schema-login'))
        path = Path(__file__).resolve().parents[2] / 'docs/V6_SQL_TESTS.md'
        statements = re.findall(r'```sql\n(.*?)\n```', path.read_text(encoding='utf-8'), re.S)
        self.assertGreaterEqual(len(statements), 14)
        with patch.dict(os.environ, settings), patch.dict(app.config, SECRET_KEY='fixture-schema-secret-0123456789'):
            client = app.test_client()
            with client.session_transaction() as session:
                session.update(workspace_owner='smoke-fixture', workspace_csrf='fixture-token')
            with pymysql.connect(host='127.0.0.1', port=int(settings['DB_PORT']),
                                 user=settings['SQL_WORKSPACE_USER'], password=password,
                                 database=settings['DB_NAME']) as db, db.cursor() as cursor:
                cursor.execute('SHOW GRANTS')
                show_view = any('SHOW VIEW' in row[0] for row in cursor)
                for sql in statements:
                    with self.subTest(sql=sql):
                        response = client.post('/api/workspace/query', json={'sql': sql},
                                               headers={'X-CSRF-Token': 'fixture-token'})
                        if sql.startswith('SHOW CREATE VIEW') and not show_view:
                            self.assertEqual(response.status_code, 400)
                            continue
                        self.assertEqual(response.status_code, 200, response.get_json())
                        cursor.execute(sql)
                        self.assertEqual(response.get_json()['columns'], [col[0] for col in cursor.description])
                        self.assertEqual(len(response.get_json()['rows']), len(cursor.fetchall()))


@unittest.skipUnless(os.getenv('VERDANT_SQL_TEST_PORT') and os.getenv('VERDANT_COMPOSITE_FIXTURE') == '1',
                     'Requires the disposable composite-key schema fixture')
class CompositeMariaDBTests(unittest.TestCase):
    def test_composite_catalog_and_data_sorting(self):
        password = os.environ['VERDANT_SQL_TEST_PASSWORD']
        settings = dict(DB_HOST='127.0.0.1', DB_PORT=os.environ['VERDANT_SQL_TEST_PORT'],
                        DB_NAME='verdant_v6_fixture', DB_USER='verdant_composite_read', DB_PASSWORD=password,
                        SQL_WORKSPACE_USER='verdant_composite_ws', SQL_WORKSPACE_PASSWORD=password,
                        SQL_WORKSPACE_ADMIN_HASH='scrypt:fixture')
        with patch.dict(os.environ, settings), patch.dict(app.config, SECRET_KEY='fixture-schema-secret-0123456789'):
            client = app.test_client()
            with client.session_transaction() as session:
                session['workspace_owner'] = 'fixture-composite'
            response = client.get('/api/schema/erd')
            self.assertEqual(response.status_code, 200, response.get_json())
            diagram = response.get_json()
            self.assertEqual({item['name'] for item in diagram['tables']},
                             {'sensor', 'tanaman', 'parameter', 'tangki', 'status_sensor'})
            self.assertIn('v_laporan_pengukuran', diagram['unavailable'])
            self.assertEqual(client.get('/api/schema/tables/v_laporan_pengukuran').status_code, 404)
            self.assertEqual(client.get('/api/tables/pengukuran').status_code, 404)
            edges = {item['name']: item for item in diagram['foreign_keys']}
            self.assertEqual(set(edges), {'fk_a_sensor_plant', 'fk_b_sensor_backup',
                                          'fk_self_sensor', 'fk_parameter_plant'})
            unique = edges['fk_a_sensor_plant']
            self.assertEqual(unique['column_pairs'],
                             [{'source': 'region', 'target': 'region'}, {'source': 'plant', 'target': 'plant'}])
            self.assertEqual((unique['on_update'], unique['on_delete']), ('CASCADE', 'RESTRICT'))
            self.assertEqual(unique['cardinality'], dict(parent_min=0, parent_max=1, child_min=0, child_max=1))
            self.assertEqual(edges['fk_b_sensor_backup']['cardinality']['child_max'], 'N')
            self.assertEqual(edges['fk_parameter_plant']['cardinality']['child_max'], 1)
            self.assertEqual(edges['fk_self_sensor']['target_table'], 'sensor')
            sensor = client.get('/api/schema/tables/sensor').get_json()
            primary = next(item for item in sensor['constraints'] if item['type'] == 'PRIMARY KEY')
            self.assertEqual(primary['columns'], ['serial', 'revision'])
            self.assertIn(('check_revision_positive', 'CHECK'),
                          {(item['name'], item['type']) for item in sensor['constraints']})
            fields = {item['name']: item for item in sensor['columns']}
            self.assertEqual(fields['region']['default_kind'], 'null')
            self.assertEqual(fields['label']['default'], "'NULL'")
            self.assertIn('UNIQUE komposit', fields['region']['keys'])
            self.assertNotIn('FK', fields['label']['keys'])
            prefix = next(item for item in sensor['indexes'] if item['name'] == 'idx_label')
            self.assertEqual(prefix['columns'][0]['prefix_length'], 5)
            hidden = client.get('/api/schema/tables/status_sensor').get_json()
            self.assertIsNone(hidden['ddl'])
            self.assertNotIn('fixture_private', str(hidden))

            data = client.get('/api/tables/sensor?direction=asc').get_json()
            self.assertEqual([(row['serial'], row['revision']) for row in data['rows']], [(1, 2), (1, 3), (2, 1)])
            response = client.get('/api/tables/tangki', query_string=dict(search='second', sort='kode`%'))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json()['rows'], [{'kode`%': 'text second'}])
