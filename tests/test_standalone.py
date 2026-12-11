from pathlib import Path
import sqlite3
from werkzeug.security import check_password_hash
from bank import create_app
from bank.db import connect
from test_bank import register, login, token
from scripts.tunnel_endpoints import apply_urls

def app_at(tmp_path):
    return create_app({'TESTING':True,'SECRET_KEY':'s'*40,'DATABASE':str(tmp_path/'bank.sqlite'),'TRUSTED_HOSTS':['localhost']})

def test_no_portal_or_course_code(tmp_path):
    app=app_at(tmp_path);c=app.test_client()
    assert c.get('/',follow_redirects=True).status_code==200
    assert '課程代碼' not in c.get('/login').text
    assert c.get('/access').status_code==404
    assert c.get('/labs/enter/sql').status_code==404
    assert register(c,'student').location=='/bank'
    assert 'Lab 總覽' not in c.get('/bank').text
    assert c.get('/labs').location=='/bank'
    with app.app_context(),connect() as db:
        assert not db.execute("SELECT 1 FROM sqlite_master WHERE name='portal_sessions'").fetchone()

def test_teacher_password_is_independent(tmp_path):
    app=app_at(tmp_path);a=app.test_client();other=app.test_client()
    register(a,'pony');login(other,'pony')
    with app.app_context(),connect() as db:
        db.execute("UPDATE users SET is_admin=1 WHERE username='pony'")
    response=a.post('/admin/password',data={'csrf_token':token(a,'/admin/password'),'old_password':'test-pass-123','new_password':'new-password-123','confirmation':'new-password-123'})
    assert response.status_code==302
    assert a.get('/admin/').status_code==200
    assert other.get('/bank').status_code==302
    with app.app_context(),connect() as db:
        assert check_password_hash(db.execute("SELECT password_hash FROM users WHERE username='pony'").fetchone()[0],'new-password-123')

def test_connections_close_after_repeated_requests(tmp_path,monkeypatch):
    app=app_at(tmp_path);c=app.test_client();register(c,'student')
    original=sqlite3.connect
    active=set()
    class Tracked(sqlite3.Connection):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs);active.add(id(self))
        def close(self):
            try:super().close()
            finally:active.discard(id(self))
    def tracked(*args,**kwargs):
        kwargs['factory']=Tracked
        return original(*args,**kwargs)
    monkeypatch.setattr(sqlite3,'connect',tracked)
    for _ in range(200):
        assert c.get('/bank').status_code==200
        assert c.get('/lab').status_code==200
        assert not active

def test_two_tunnels_only(tmp_path,monkeypatch):
    monkeypatch.delenv('DATABASE',raising=False)
    instance=tmp_path/'instance';instance.mkdir()
    app=create_app({'SECRET_KEY':'s'*40,'DATABASE':str(instance/'demobank.sqlite')})
    urls={5000:'https://bank-test.trycloudflare.com',5001:'https://reward-test.trycloudflare.com'}
    apply_urls(tmp_path,urls)
    with app.app_context():
        from bank.endpoints import endpoints
        assert endpoints()['bank']==urls[5000]
        assert endpoints()['playground']==urls[5001]+'/playground'
    assert not (tmp_path/'attacks').exists()
