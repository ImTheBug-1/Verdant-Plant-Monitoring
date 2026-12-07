import os
import re
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from werkzeug.security import generate_password_hash

from app import app
from workspace import (ATTEMPTS, MAX_JOINS, MAX_ROWS, MAX_SQL, PENDING, PENDING_SECONDS,
                       QueryRejected, classify, connect_workspace, expire, verify_grants)


class WorkspaceTests(unittest.TestCase):
    def test_supported_structures(self):
        for sql, kind in [
            ('SHOW TABLES', 'SHOW'),
            ('DESCRIBE pengukuran', 'DESCRIBE'),
            ('EXPLAIN SELECT * FROM tanaman', 'EXPLAIN'),
            ('WITH p AS (SELECT * FROM tanaman) SELECT COUNT(*) FROM p', 'SELECT'),
            ('SELECT t.nama_tanaman FROM tanaman t JOIN sensor s ON t.id_tanaman=s.id_tanaman', 'SELECT'),
            ("INSERT INTO pengukuran (id_parameter, nilai) VALUES ('P001', 45)", 'INSERT'),
            ('UPDATE pengukuran SET nilai=45 WHERE id_pengukuran=1', 'UPDATE'),
            ('DELETE FROM pengukuran WHERE id_pengukuran=1', 'DELETE'),
            ('UPDATE pengukuran SET nilai=MOD(nilai, 2) WHERE id_pengukuran=1', 'UPDATE'),
            ('SELECT * FROM (pengukuran JOIN parameter USING (id_parameter))', 'SELECT'),
            ("SELECT '/*!', '/*M!', '/*+'", 'SELECT'),
        ]:
            with self.subTest(sql=sql):
                self.assertEqual(classify(sql).kind, kind)

    def test_restricted_structures(self):
        for sql in [
            'DROP TABLE tanaman', 'TRUNCATE tanaman', 'ALTER TABLE tanaman ADD x INT',
            'CREATE TABLE x (id INT)', 'GRANT SELECT ON *.* TO x', 'REVOKE SELECT ON *.* FROM x',
            'SET GLOBAL max_connections=10', 'USE mysql', 'CALL procedure_name()',
            "LOAD DATA INFILE 'data.csv' INTO TABLE tanaman",
            "SELECT * FROM tanaman INTO OUTFILE 'data.csv'", "SELECT LOAD_FILE('data.csv')",
            'SELECT * FROM tanaman; SELECT * FROM tangki',
            'SELECT * FROM mysql.user', 'SELECT SLEEP(1)',
            'WITH t AS (SELECT * FROM mysql.user) SELECT * FROM t',
            'SELECT * FROM tanaman FOR UPDATE', 'COMMIT',
            'DELETE FROM tanaman', 'UPDATE tanaman SET nama_tanaman=1',
            'DELETE a, b FROM tanaman a JOIN sensor b WHERE a.id_tanaman=b.id_tanaman',
            'EXPLAIN DELETE FROM tanaman WHERE id_tanaman=1',
        ]:
            with self.subTest(sql=sql), self.assertRaises(QueryRejected):
                classify(sql)

    def test_setup_auth_and_csrf(self):
        client = app.test_client()
        with patch.dict(os.environ, {'SQL_WORKSPACE_USER': 'root'}):
            self.assertFalse(client.get('/api/workspace/session').get_json()['configured'])
            self.assertEqual(client.post('/api/workspace/query', json={}).status_code, 503)
        settings = {
            'SQL_WORKSPACE_USER': 'workspace_test',
            'SQL_WORKSPACE_PASSWORD': 'fixture-db',
            'SQL_WORKSPACE_ADMIN_HASH': generate_password_hash('fixture-admin'),
        }
        with patch.dict(os.environ, settings), patch.dict(app.config, {'SECRET_KEY': 's' * 64}):
            ATTEMPTS.clear()
            csrf = client.get('/api/workspace/session').get_json()['csrf']
            body = {'sql': 'DELETE FROM tanaman WHERE id_tanaman=1'}
            headers = {'X-CSRF-Token': csrf}
            self.assertEqual(client.post('/api/workspace/query', json=body, headers=headers).status_code, 401)
            self.assertEqual(client.post('/api/workspace/login', json={'password': 'fixture-admin'}).status_code, 403)
            login = client.post('/api/workspace/login', json={'password': 'fixture-admin'}, headers=headers)
            self.assertEqual(login.status_code, 200)
            headers = {'X-CSRF-Token': login.get_json()['csrf']}
            response = client.post('/api/workspace/query', json=body, headers=headers)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json()['target'], 'tanaman')
            self.assertEqual(client.post('/api/workspace/query', json={**body, 'token': 'invalid'},
                                         headers=headers).status_code, 409)
            self.assertEqual(client.post('/api/workspace/logout', json={}, headers=headers).status_code, 200)



def documented_queries():
    doc = Path(__file__).resolve().parents[2] / 'docs' / 'SQL_QUERY_EXAMPLES.md'
    return re.findall(r'^### ([^\n]+)\n[^#]*?```sql\n(.*?)\n```', doc.read_text(encoding='utf8'), re.M | re.S)


NESTED_QUERIES = (
    'WITH a AS (SELECT id_parameter FROM parameter), b AS (SELECT * FROM a) '
    'SELECT * FROM b UNION ALL SELECT * FROM a ORDER BY id_parameter',
    'SELECT * FROM (WITH a AS (SELECT id_parameter FROM parameter) SELECT * FROM a) q ORDER BY id_parameter',
    'SELECT id_parameter FROM parameter INTERSECT SELECT id_parameter FROM pengukuran ORDER BY id_parameter',
    'SELECT id_parameter FROM parameter EXCEPT SELECT id_parameter FROM pengukuran ORDER BY id_parameter',
    "SELECT DATE_FORMAT(DATE(waktu), '%H:%i'), DATE_FORMAT(waktu, CONCAT('%', 'Y')), "
    "DATE_ADD(DATE(waktu), INTERVAL 1 HOUR), DATE_SUB(waktu, INTERVAL 1.5 DAY), "
    "DATE_SUB(waktu, INTERVAL '1.5' DAY), DATE_ADD(waktu, INTERVAL '1:02' HOUR_MINUTE) "
    'FROM pengukuran ORDER BY id_pengukuran',
    'SELECT id_parameter FROM parameter p WHERE EXISTS '
    '(SELECT 1 FROM pengukuran pg WHERE pg.id_parameter = p.id_parameter) ORDER BY id_parameter',
)


class AdvancedValidationTests(unittest.TestCase):
    def test_documentation_and_nested_queries(self):
        examples = documented_queries()
        self.assertEqual(len(examples), 24)
        for name, sql in examples + list(enumerate(NESTED_QUERIES)):
            with self.subTest(example=name):
                statement = classify(sql)
                self.assertEqual(statement.kind, 'SELECT')
                self.assertEqual(classify(statement.sql), statement)

    def test_read_only_and_scope_rejections(self):
        for sql in (
            'WITH a AS (SELECT * FROM b), b AS (SELECT 1) SELECT * FROM a',
            'WITH a AS (SELECT * FROM a) SELECT * FROM a',
            'WITH RECURSIVE a AS (SELECT 1 UNION ALL SELECT * FROM a) SELECT * FROM a',
            'SELECT * FROM (WITH a AS (SELECT 1) SELECT * FROM a) q UNION SELECT * FROM a',
            'WITH a AS (SELECT 1) SELECT * FROM other.a',
            'WITH a AS (SELECT * FROM mysql.user) SELECT * FROM a',
            'SELECT 1 UNION SELECT table_name FROM information_schema.tables',
            'SELECT * FROM pengukuran FOR UPDATE',
            'SELECT * FROM pengukuran LOCK IN SHARE MODE',
            "SELECT nilai INTO OUTFILE 'fixture.txt' FROM pengukuran",
            "SELECT LOAD_FILE('fixture.txt')", "SELECT GET_LOCK('fixture', 0)",
            'SELECT @v := 1', 'SELECT @@session.time_zone', 'SELECT SLEEP(1)',
            'SELECT BENCHMARK(1, 1)', 'SELECT fixture_routine(1)', 'SELECT other.NOW()',
            'SELECT TIMESTAMPADD(unknown, 1, NOW())', 'SELECT TIMESTAMPDIFF(unknown, NOW(), NOW())',
            'SELECT NOW(7)', 'SELECT LOG10(1, 2)', 'SELECT VAR_SAMP()', 'SELECT UNIX_TIMESTAMP(1, 2)',
            'SELECT DATE_ADD(waktu, 3) FROM pengukuran',
            'SELECT DATE_ADD(waktu, INTERVAL 1 UNKNOWN) FROM pengukuran',
            'SELECT INTERVAL 3 DAY',
            'SELECT 1 /*! UNION SELECT 2 */', 'SELECT /*M! 1 + */ 1', 'SELECT /*+ hint */ 1',
            'SELECT 1; SELECT 2', 'CALL fixture_routine()', 'SET SESSION time_zone = "+00:00"',
            'CREATE VIEW v_laporan_pengukuran AS SELECT 1',
            'INSERT INTO v_laporan_pengukuran VALUES (1)',
            'UPDATE v_laporan_pengukuran SET nilai=0 WHERE id_pengukuran=1',
            'DELETE FROM v_laporan_pengukuran WHERE id_pengukuran=1',
            'UPDATE pengukuran SET waktu=NOW() WHERE id_pengukuran=1',
            'SELECT pengukuran.* FROM pengukuran PARTITION (fixture)',
        ):
            with self.subTest(sql=sql), self.assertRaises(QueryRejected):
                classify(sql)

    def test_complexity_and_limits(self):
        for sql in (
            'SELECT 1' + ' ' * MAX_SQL,
            'SELECT ' + ','.join('1' for _ in range(1000)),
            'SELECT ' + '(' * 50 + '1' + ')' * 50,
            ' UNION ALL '.join(['SELECT 1'] * 25),
            'SELECT * FROM pengukuran' + ' JOIN sensor' * (MAX_JOINS + 1),
            'SELECT * FROM pengukuran LIMIT -1',
        ):
            with self.subTest(sql=sql[:100]), self.assertRaises(QueryRejected):
                classify(sql)
        self.assertTrue(classify('SELECT 1 LIMIT 9999 OFFSET 1').sql.endswith('LIMIT 501 OFFSET 1'))
        self.assertTrue(classify('SELECT 1 LIMIT 0').sql.endswith('LIMIT 0'))

    @patch.dict(os.environ, DB_NAME='fixture')
    def test_view_grants_are_optional_and_select_only(self):
        base = 'GRANT SELECT, INSERT, UPDATE, DELETE ON `fixture`.`pengukuran` TO ws@localhost'
        view = '`fixture`.`v_laporan_pengukuran` TO ws@localhost'
        verify_grants([base])
        verify_grants([base, 'GRANT SELECT ON ' + view])
        for invalid in ('GRANT SELECT, UPDATE ON ' + view, 'GRANT CREATE VIEW ON ' + view,
                        'GRANT SELECT ON ' + view + ' WITH GRANT OPTION',
                        'GRANT SELECT ON ' + view.replace('`fixture`', '`other`'),
                        'GRANT SELECT ON ' + view.replace('v_laporan_pengukuran', 'other_view'),
                        'GRANT SELECT ON `fixture`.* TO ws@localhost', 'GRANT role_test TO ws@localhost'):
            with self.subTest(grant=invalid), self.assertRaises(QueryRejected):
                verify_grants([base, invalid])


@unittest.skipUnless(os.getenv('VERDANT_SQL_TEST_PORT'), 'Requires the disposable MariaDB fixture')
class AdvancedMariaDBTests(unittest.TestCase):
    def setUp(self):
        password = os.environ['VERDANT_SQL_TEST_PASSWORD']
        env = patch.dict(os.environ, {
            'DB_HOST': '127.0.0.1', 'DB_PORT': os.environ['VERDANT_SQL_TEST_PORT'],
            'DB_NAME': 'db_plant_monitoring', 'DB_USER': 'verdant_fixture_read', 'DB_PASSWORD': password,
            'SQL_WORKSPACE_USER': 'verdant_fixture_ws', 'SQL_WORKSPACE_PASSWORD': password,
            'SQL_WORKSPACE_ADMIN_HASH': generate_password_hash('fixture-login'),
            'SQL_WORKSPACE_MAX_AFFECTED': '1',
        })
        env.start()
        self.addCleanup(env.stop)
        config = patch.dict(app.config, SECRET_KEY='fixture-key-which-is-at-least-32-characters')
        config.start()
        self.addCleanup(config.stop)

    def test_original_and_normalized_results_in_two_timezones(self):
        expected = {}
        with connect_workspace() as db, db.cursor() as cursor:
            cursor.execute('START TRANSACTION READ ONLY')
            cursor.execute('SET SESSION timestamp = 1796263200.123456')
            for zone in ('+00:00', '+07:00'):
                cursor.execute('SET SESSION time_zone = %s', (zone,))
                for name, sql in documented_queries() + list(enumerate(NESTED_QUERIES)):
                    with self.subTest(example=name, zone=zone):
                        cursor.execute(sql)
                        original = cursor.fetchall()
                        types = [column[1] for column in cursor.description]
                        cursor.execute(classify(sql).sql)
                        rows = cursor.fetchall()
                        self.assertEqual(types, [column[1] for column in cursor.description])
                        if name in {'JOIN 1', 'VIEW laporan'}:
                            self.assertCountEqual(rows, original)
                        else:
                            self.assertEqual(rows, original)
                        expected[name, zone] = rows
        for zone in ('+00:00', '+07:00'):
            buckets = {row[1]: row[2] for row in expected['DQL 3 - P002', zone]}
            self.assertEqual(buckets[datetime(2026, 12, 3, 8)], Decimal('10.0'))
            self.assertEqual(buckets[datetime(2026, 12, 3, 8, 30)], Decimal('70.0'))
            statuses = {row[2]: row[-1] for row in expected['DQL 4 - termasuk parameter tanpa batas', zone]}
            self.assertEqual([statuses[n] for n in (40, 80, 300)], ['Normal', 'Normal', 'Batas Belum Diatur'])
            self.assertEqual(len(expected['DQL 5', zone]), 10)
            self.assertEqual(expected['Rentang kosong', zone], ())
            self.assertEqual(expected['Denominator nol', zone], ((0, None),))
            self.assertEqual([row[0] for row in expected['JOIN 4', zone]], ['S004', 'S005'])
            stats = expected['Fungsi statistik', zone][0]
            self.assertAlmostEqual(stats[4], stats[5])
            self.assertGreater(stats[6], stats[5])
            self.assertEqual(expected['Fungsi matematika', zone][0][2], 5)
            self.assertEqual(expected['DQL 7 - persentase di luar batas', zone][0],
                             ('P002', 7, 3, 4, Decimal('42.86'), Decimal('57.14')))
        utc = expected['Fungsi waktu', '+00:00'][0]
        jakarta = expected['Fungsi waktu', '+07:00'][0]
        self.assertEqual(jakarta[1], utc[1])
        self.assertEqual(jakarta[-1], utc[-1])
        self.assertEqual((jakarta[-3] - utc[-3]).total_seconds(), 7 * 3600)

    def login(self):
        client = app.test_client()
        csrf = client.get('/api/workspace/session').get_json()['csrf']
        response = client.post('/api/workspace/login', json={'password': 'fixture-login'},
                               headers={'X-CSRF-Token': csrf})
        self.assertEqual(response.status_code, 200)
        return client, {'X-CSRF-Token': response.get_json()['csrf']}

    def test_api_read_cap_and_statement_timeout(self):
        client, headers = self.login()
        sql = ('SELECT a.id_pengukuran FROM pengukuran a CROSS JOIN pengukuran b '
               'CROSS JOIN pengukuran c ORDER BY a.id_pengukuran')
        response = client.post('/api/workspace/query', json={'sql': sql}, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.get_json()['rows']), MAX_ROWS)
        self.assertTrue(response.get_json()['truncated'])

        def short_timeout():
            db = connect_workspace()
            with db.cursor() as cursor:
                cursor.execute('SELECT @@max_statement_time')
                self.assertEqual(cursor.fetchone()[0], 5)
                cursor.execute('SET SESSION max_statement_time = 0.01')
            return db

        sql = 'SELECT SUM(p0.nilai * p1.nilai) FROM pengukuran p0' + ''.join(
            f' CROSS JOIN pengukuran p{i}' for i in range(1, MAX_JOINS + 1)
        )
        with patch('workspace.connect_workspace', side_effect=short_timeout):
            response = client.post('/api/workspace/query', json={'sql': sql}, headers=headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()['error'], 'Waktu eksekusi SQL habis.')

    def test_transactions_and_dashboard_refresh(self):
        client, headers = self.login()

        def submit(sql, token=None):
            body = {'sql': sql}
            if token is not None:
                body['token'] = token
            return client.post('/api/workspace/query', json=body, headers=headers)

        def stage(sql, expected=200):
            confirmation = submit(sql)
            self.assertTrue(confirmation.get_json()['confirm'])
            response = submit(sql, confirmation.get_json()['token'])
            self.assertEqual(response.status_code, expected, response.get_json())
            return response.get_json()

        def reading():
            payload = client.get('/api/monitoring').get_json()
            return next(row['nilai'] for row in payload['readings'] if row['waktu'] == '2026-12-03T08:29:59')

        def finish(action, pending):
            return client.post('/api/workspace/finish', headers=headers,
                               json={'action': action, 'token': pending['token']})

        sql = 'UPDATE pengukuran SET nilai = 12 WHERE id_pengukuran = 1'
        with client.session_transaction() as session:
            owner = session['workspace_owner']
        try:
            self.assertEqual(reading(), 10)
            self.assertEqual(submit(sql, 'invalid').status_code, 409)
            stage('UPDATE pengukuran SET nilai = 12 WHERE id_parameter = "P002"', expected=400)
            pending = stage(sql)
            self.assertEqual(pending['timeout'], PENDING_SECONDS)
            self.assertEqual(reading(), 10)
            pending_connection = PENDING[owner]['db']
            metadata = client.get('/api/schema/tables/pengukuran')
            self.assertEqual(metadata.status_code, 200, metadata.get_json())
            self.assertIs(PENDING[owner]['db'], pending_connection)
            self.assertEqual(reading(), 10)
            self.assertEqual(finish('rollback', pending).status_code, 200)
            self.assertEqual(reading(), 10)
            pending = stage(sql)
            expire(owner, pending['token'])
            self.assertEqual(finish('commit', pending).status_code, 409)
            self.assertEqual(reading(), 10)
            self.assertTrue(finish('commit', stage(sql)).get_json()['committed'])
            self.assertEqual(reading(), 12)
            payload = client.get('/api/tables/pengukuran?sort=id_pengukuran&direction=asc').get_json()
            self.assertEqual(payload['rows'][0]['nilai'], 12)
        finally:
            if owner in PENDING:
                expire(owner, PENDING[owner]['token'])
            finish('commit', stage('UPDATE pengukuran SET nilai = 10 WHERE id_pengukuran = 1'))
