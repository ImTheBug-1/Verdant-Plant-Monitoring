import unittest
from unittest.mock import patch

import pymysql

from app import app
from database import TABLES, select


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_pages_and_assets(self):
        for url in ('/', '/analytics', '/explorer'):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertIn(b'MariaDB lokal', response.data)
            for link in (b'href="/"', b'href="/analytics"', b'href="/explorer"'):
                self.assertIn(link, response.data)
        with self.client.get('/static/vendor/chart.umd.js') as response:
            self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.post('/api/query', json={'query': 'DROP TABLE tanaman'}).status_code, 404)

    def test_overview_sections_are_independent_and_ordered(self):
        html = self.client.get('/').get_data(as_text=True)
        anchors = ['plants', 'tanks', 'environment']
        positions = [html.index(f'aria-labelledby="{key}-heading"') for key in anchors]
        self.assertEqual(positions, sorted(positions))
        for key in anchors:
            self.assertEqual(html.count(f'id="{key}"'), 1)
            self.assertIn(f'id="{key}-count"', html)

    def test_monitoring_matches_database(self):
        response = self.client.get('/api/monitoring')
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        with app.app_context():
            for key, table in [('plants', 'tanaman'), ('tanks', 'tangki'),
                               ('sensors', 'sensor'), ('metrics', 'parameter'),
                               ('readings', 'pengukuran')]:
                self.assertEqual(len(payload[key]), select(f'SELECT COUNT(*) AS n FROM {table}')[0]['n'])
            self.assertEqual(payload['readings'][-1], select("""
                SELECT id_parameter, nilai, waktu FROM pengukuran
                ORDER BY waktu DESC, id_pengukuran DESC LIMIT 1
            """)[0])
            for sensor in payload['sensors']:
                expected = select("""
                    SELECT status, waktu FROM status_sensor WHERE id_sensor = %s
                    ORDER BY waktu DESC, id_status DESC LIMIT 1
                """, (sensor['id_sensor'],))
                self.assertEqual(sensor['status'], expected[0]['status'] if expected else None)

    def test_explorer_tables_and_filters(self):
        for table in TABLES:
            response = self.client.get(f'/api/tables/{table}?size=10')
            self.assertEqual(response.status_code, 200)
            with app.app_context():
                primary = select("""
                    SELECT COLUMN_NAME FROM information_schema.KEY_COLUMN_USAGE
                    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND CONSTRAINT_NAME = 'PRIMARY'
                """, (table,))
            self.assertTrue(primary)
            self.assertLessEqual({row['COLUMN_NAME'] for row in primary},
                                 set(response.get_json()['columns']))
        first = self.client.get('/api/tables/pengukuran?size=10&sort=id_pengukuran&direction=asc').get_json()
        second = self.client.get('/api/tables/pengukuran?size=10&sort=id_pengukuran&direction=asc&page=2').get_json()
        self.assertLess(first['rows'][-1]['id_pengukuran'], second['rows'][0]['id_pengukuran'])
        self.assertEqual(self.client.get('/api/tables/tanaman', query_string={'search': "' OR 1=1 --"}).get_json()['total'], 0)
        self.assertEqual(self.client.get('/api/tables/pengukuran?sort=invalid').status_code, 400)
        self.assertEqual(self.client.get('/api/tables/invalid').status_code, 404)

    def test_database_error_returns_json(self):
        with patch('app.monitoring_data', side_effect=pymysql.OperationalError(2003, 'offline')):
            response = self.client.get('/api/monitoring')
        self.assertEqual(response.status_code, 503)
        self.assertIn('error', response.get_json())


if __name__ == '__main__':
    unittest.main()
