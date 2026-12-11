import http.client
import json
import pytest
from flask import request,redirect
from bank.ssrf import targets
from local_services import connect,RECEIPT_PATH
from test_bank import app, register, token

@pytest.fixture
def client(app,local_http_services):
    c=app.test_client();register(c,'student');return c

def urls(client):
    with client.application.app_context():return targets()

def submit(client,url,mode):
    return client.post('/ssrf/',data={'csrf_token':token(client,'/ssrf/'),'target':url,'mode':mode})

def logs(client):return client.get('/ssrf/requests').json['requests']

def test_real_http_data_and_matching_request_logs(client):
    registry=urls(client)
    for mode in ('protected','vulnerable'):
        response=submit(client,registry['receipt'],mode)
        assert response.status_code==200 and '校園書店' in response.text and '電子交易憑證' in response.text
    assert '分行營運日結摘要' in submit(client,registry['report'],'vulnerable').text
    before=logs(client)
    assert len(before)==3 and before[0]['service']=='report'
    assert all(row['method']=='GET' and row['status']==200 and len(row['request_id'])==32 for row in before)
    assert len({row['request_id'] for row in before})==3
    response=submit(client,registry['report'],'protected')
    assert response.status_code==403 and '分行營運日結摘要' not in response.text
    assert logs(client)==before

def test_response_changes_with_service_database(client):
    path=client.application.config['LOCAL_SERVICE_DATABASE']
    with connect(path) as c:
        c.execute('UPDATE receipts SET amount=32123')
        c.execute('INSERT INTO demo_ledger(amount,pending) VALUES (12345,1)')
    response=submit(client,urls(client)['receipt'],'protected')
    assert 'NT$321.23' in response.text
    with connect(path) as c:
        row=c.execute('SELECT count(*) FROM demo_ledger').fetchone()
    response=submit(client,urls(client)['report'],'vulnerable')
    assert f'{row[0]} 筆' in response.text

def test_login_tokens_and_mode_isolation(client):
    assert client.application.test_client().get('/ssrf/').status_code==302
    assert client.application.test_client().get('/ssrf/requests').status_code==302
    assert client.post('/ssrf/',data={'target':urls(client)['receipt'],'mode':'vulnerable'}).status_code==403
    with client.session_transaction() as state:state['csrf_mode']='protected'
    submit(client,urls(client)['report'],'vulnerable')
    with client.session_transaction() as state:assert state['csrf_mode']=='protected' and state['ssrf_mode']=='vulnerable'
    other=client.application.test_client();register(other,'other')
    assert 'value="protected" selected' in other.get('/ssrf/').text
    assert logs(other)==[]

@pytest.mark.parametrize('url',['file:///etc/passwd','http://name:pass@127.0.0.1/test','http://127.0.0.1:invalid/test','http://127.0.0.1/test#fragment'])
def test_invalid_url(client,url):
    assert submit(client,url,'protected').status_code==400

def test_unknown_targets_never_create_a_connection(client,monkeypatch):
    def forbidden(*args,**kwargs):raise AssertionError('Unregistered destination must not create a connection')
    monkeypatch.setattr(http.client,'HTTPConnection',forbidden)
    for mode in ('protected','vulnerable'):
        assert submit(client,'https://example.com/anything',mode).status_code==403
        assert submit(client,'http://127.0.0.1:1/anything',mode).status_code==403
    assert submit(client,urls(client)['report'],'protected').status_code==403
    assert logs(client)==[]

def test_no_bank_cookie_forwarding_and_no_redirect_following(client,local_http_services,monkeypatch):
    receipt=local_http_services['receipt']
    original=receipt.view_functions['resource']
    observed={}
    def capture():
        observed['cookie']=request.headers.get('Cookie')
        return original()
    monkeypatch.setitem(receipt.view_functions,'resource',capture)
    assert submit(client,urls(client)['receipt'],'protected').status_code==200
    assert observed['cookie'] is None
    monkeypatch.setitem(receipt.view_functions,'resource',lambda:redirect('https://example.com/should-not-connect'))
    assert submit(client,urls(client)['receipt'],'protected').status_code==502
    assert logs(client)[0]['status']==302

def test_auxiliary_service_requires_identity(client):
    connection=http.client.HTTPConnection('127.0.0.1',client.application.config['LOCAL_RECEIPT_PORT'],timeout=3)
    try:
        connection.request('GET',RECEIPT_PATH)
        response=connection.getresponse()
        assert response.status==401
        assert '王小安' not in response.read().decode()
    finally:connection.close()
    assert logs(client)==[]

def test_receipt_preview_keeps_balances_and_transaction_ownership(client):
    from test_bank import mode
    other=client.application.test_client();register(other,'other')
    recipient=other.get('/api/account').json['account']['number']
    mode(client,'protected')
    assert client.post('/transfer',data={'csrf_token':token(client),'recipient':recipient,'amount':'100'}).status_code==302
    data=client.get('/api/account').json
    transfer_id=data['transactions'][0]['id']
    assert '匯入憑證' in client.get('/bank').text
    assert f'正在核對交易 #{transfer_id}' in client.get(f'/ssrf/?transfer={transfer_id}').text
    third=client.application.test_client();register(third,'third')
    assert third.get(f'/ssrf/?transfer={transfer_id}').status_code==404
    assert third.post('/ssrf/',data={'csrf_token':token(third,'/ssrf/'),'mode':'protected','target':urls(client)['receipt'],'transfer':str(transfer_id)}).status_code==404
    assert submit(client,urls(client)['receipt'],'protected').status_code==200
    assert client.get('/api/account').json==data
