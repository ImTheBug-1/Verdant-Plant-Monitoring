import os
from pathlib import Path
from datetime import timedelta

import pymysql
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

load_dotenv(Path(__file__).with_name('.env'), override=True)

from database import TABLES, close_connection, monitoring_data, table_data
from schema_explorer import schema_api
from workspace import workspace

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv('SQL_WORKSPACE_SESSION_SECRET') or None,
    SESSION_COOKIE_NAME='verdant_workspace',
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Strict',
    SESSION_REFRESH_EACH_REQUEST=False,
    PERMANENT_SESSION_LIFETIME=timedelta(hours=1),
    TRUSTED_HOSTS=['127.0.0.1', 'localhost'],
)
app.register_blueprint(workspace)
app.register_blueprint(schema_api)
app.teardown_appcontext(close_connection)


@app.get('/')
def overview():
    return render_template('overview.html', page='overview', title='Overview')


@app.get('/analytics')
def analytics():
    return render_template('analytics.html', page='analytics', title='Trend Analytics')


@app.get('/explorer')
def explorer():
    return render_template('explorer.html', page='explorer', title='Database Explorer',
                           tables=TABLES)


@app.get('/api/monitoring')
def monitoring():
    return jsonify(monitoring_data())


@app.get('/api/tables/<table>')
def browse_table(table):
    if table not in TABLES:
        return jsonify(error='Tabel tidak tersedia.'), 404
    page = max(1, request.args.get('page', 1, type=int))
    size = request.args.get('size', 25, type=int)
    if size not in (10, 25, 50):
        return jsonify(error='Ukuran halaman tidak valid.'), 400
    try:
        result = table_data(
            table, request.args.get('search', '').strip(),
            request.args.get('sort'), request.args.get('direction', 'desc') == 'desc',
            page, size,
        )
        if result is None:
            return jsonify(error='Tabel tidak tersedia.'), 404
        return jsonify(result)
    except ValueError as error:
        return jsonify(error=str(error)), 400


@app.errorhandler(pymysql.MySQLError)
def database_error(error):
    app.logger.error('MariaDB request failed (%s)', error.args[0])
    return jsonify(error='Gagal membaca database. Periksa layanan MySQL di XAMPP.'), 503


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=int(os.environ.get('PORT', '5000')), debug=False)
