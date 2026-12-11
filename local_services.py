"""Loopback-only HTTP services backed by classroom data, not real bank records."""
from contextlib import contextmanager
from datetime import datetime, timezone
import secrets
import sqlite3
import time
from pathlib import Path
from flask import Flask, request, jsonify, g
from lab_time import taipei_time

RECEIPT_PATH='/api/receipts/RCPT-DEMO-001'
REPORT_PATH='/api/reports/daily'

def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')

@contextmanager
def connect(path):
    connection=sqlite3.connect(path,timeout=5)
    connection.row_factory=sqlite3.Row
    try:
        with connection:yield connection
    finally:connection.close()

def initialize(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    with connect(path) as c:
        c.executescript('''
CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY, payer TEXT, payee TEXT, amount INTEGER, purpose TEXT, issued_on TEXT);
CREATE TABLE IF NOT EXISTS demo_ledger(id INTEGER PRIMARY KEY, amount INTEGER NOT NULL, pending INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS service_log(id INTEGER PRIMARY KEY, request_id TEXT, actor TEXT, service TEXT, method TEXT, path TEXT, status INTEGER, elapsed_ms REAL, created_at TEXT);
CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT);
CREATE INDEX IF NOT EXISTS service_log_actor ON service_log(actor,id);
''')
        if not c.execute("SELECT 1 FROM metadata WHERE key='seeded'").fetchone():
            c.execute('INSERT INTO receipts VALUES (?,?,?,?,?,?)',('RCPT-DEMO-001','王小安','校園書店',100000,'教材費',taipei_time(utc_now())[:10]))
            c.executemany('INSERT INTO demo_ledger(amount,pending) VALUES (?,?)',[(100000,0),(250000,1),(80000,0)])
            c.execute("INSERT INTO metadata VALUES ('seeded','1')")

def records(path,actor):
    with connect(path) as c:
        return [dict(row) for row in c.execute('SELECT request_id,service,method,path,status,elapsed_ms,created_at FROM service_log WHERE actor=? ORDER BY id DESC LIMIT 20',(actor,))]

def create_service(kind,path,token):
    if kind not in ('receipt','report'):raise ValueError('Unknown local service')
    initialize(path)
    app=Flask('local-'+kind)
    app.config['MAX_CONTENT_LENGTH']=4096

    @app.before_request
    def authenticate():
        g.started=time.monotonic()
        if request.path=='/health':return None
        expected='Bearer '+token
        if not secrets.compare_digest(request.headers.get('Authorization',''),expected):
            return jsonify(error='This service accepts only the local lab dispatcher.'),401

    @app.after_request
    def log(response):
        response.headers['Cache-Control']='no-store'
        if request.path!='/health':
            with connect(path) as c:
                c.execute('INSERT INTO service_log(request_id,actor,service,method,path,status,elapsed_ms,created_at) VALUES (?,?,?,?,?,?,?,?)',
                          (request.headers.get('X-Lab-Request-Id','')[:64],request.headers.get('X-Lab-Actor','')[:128],kind,request.method,request.path,response.status_code,round((time.monotonic()-g.started)*1000,2),utc_now()))
        return response

    @app.get('/health')
    def health():return jsonify(service=kind,status='ready')

    @app.get(RECEIPT_PATH if kind=='receipt' else REPORT_PATH)
    def resource():
        with connect(path) as c:
            if kind=='receipt':
                row=c.execute('SELECT * FROM receipts WHERE id=?',('RCPT-DEMO-001',)).fetchone()
                if row is None:return jsonify(error='Receipt not found'),404
                data=dict(row)
                data.update(receipt_id=data.pop('id'),transaction_id='TX-DEMO-001',currency='TWD')
                data['amount']=data['amount']/100
            else:
                row=c.execute('SELECT count(*) AS n,coalesce(sum(amount),0) AS amount,coalesce(sum(pending),0) AS pending FROM demo_ledger').fetchone()
                data={'report_id':'RPT-DEMO-DAILY','report_title':'分行營運日結摘要','branch':'教學分行','business_date':taipei_time(utc_now())[:10],
                      'transaction_count':row['n'],'total_amount':row['amount']/100,'pending_review':row['pending']}
        data.update(service=kind,environment='classroom',generated_at=utc_now(),request_id=request.headers.get('X-Lab-Request-Id',''))
        return jsonify(data)
    return app
