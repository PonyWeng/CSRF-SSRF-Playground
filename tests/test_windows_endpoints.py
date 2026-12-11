import json
from contextlib import closing
import sqlite3
from bank import create_app
from scripts.windows_endpoints import configure,restore

def prepare(tmp_path,monkeypatch):
    monkeypatch.delenv('DATABASE',raising=False)
    path=tmp_path/'bank.sqlite'
    (tmp_path/'.env').write_text('DATABASE='+path.as_posix()+'\n',encoding='utf-8')
    create_app({'SECRET_KEY':'s'*40,'DATABASE':str(path)})
    state=tmp_path/'windows';state.mkdir()
    for port,host in [(5000,'bank-first'),(5001,'reward-first')]:
        (state/f'tunnel-{port}.log').write_text(f'https://{host}.trycloudflare.com',encoding='utf-8')
    return path,state

def test_three_entry_urls_and_restore(tmp_path,monkeypatch):
    path,state=prepare(tmp_path,monkeypatch)
    urls=configure(tmp_path,state)
    assert urls=={'bank':'https://bank-first.trycloudflare.com','reward':'https://reward-first.trycloudflare.com/playground','ssrf':'https://bank-first.trycloudflare.com/ssrf/'}
    configure(tmp_path,state)
    assert json.loads((state/'endpoint-backup.json').read_text())['previous'] is None
    assert 'restored' in restore(tmp_path,state)
    with closing(sqlite3.connect(path)) as c:
        assert not c.execute("SELECT 1 FROM metadata WHERE key='public_endpoints'").fetchone()

def test_do_not_overwrite_manual_endpoint_changes(tmp_path,monkeypatch):
    path,state=prepare(tmp_path,monkeypatch);configure(tmp_path,state)
    with closing(sqlite3.connect(path)) as c:
        with c:c.execute("UPDATE metadata SET value=? WHERE key='public_endpoints'",('manual-settings',))
    assert 'preserved' in restore(tmp_path,state)
    assert (state/'endpoint-backup.json').exists()
