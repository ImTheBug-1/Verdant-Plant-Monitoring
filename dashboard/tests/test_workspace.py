import os
import unittest
from unittest.mock import patch

from werkzeug.security import generate_password_hash

from app import app
from workspace import ATTEMPTS, QueryRejected, classify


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

