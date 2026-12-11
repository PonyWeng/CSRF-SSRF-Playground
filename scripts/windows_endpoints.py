"""Apply two Windows tunnels and report three entry URLs; restore local settings on stop."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from dotenv import dotenv_values, load_dotenv

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.tunnel_endpoints import apply_urls, read_urls

def database(root):
    value=Path(dotenv_values(root/'.env').get('DATABASE') or 'instance/demobank.sqlite')
    path=value if value.is_absolute() else root/value
    if not path.is_file():raise ValueError('Database missing. Run setup.ps1 first.')
    return path

def current(path):
    with closing(sqlite3.connect(path,timeout=10)) as c:
        row=c.execute("SELECT value FROM metadata WHERE key='public_endpoints'").fetchone()
        return row[0] if row else None

def configure(root,state):
    load_dotenv(root/'.env',override=True)
    urls=read_urls(state)
    if set(urls)!={5000,5001}:raise ValueError('Both Quick Tunnel URLs must be ready.')
    path=database(root);before=current(path)
    backup=state/'endpoint-backup.json'
    previous=json.loads(backup.read_text(encoding='utf-8')) if backup.exists() else {}
    original=previous.get('previous') if previous.get('applied')==before else before
    apply_urls(root,urls)
    state.mkdir(parents=True,exist_ok=True)
    pending=backup.with_suffix('.tmp')
    pending.write_text(json.dumps({'previous':original,'applied':current(path)}),encoding='utf-8')
    pending.replace(backup)
    return {'bank':urls[5000],'reward':urls[5001]+'/playground','ssrf':urls[5000]+'/ssrf/'}

def restore(root,state):
    backup=state/'endpoint-backup.json'
    if not backup.exists():return 'No tunnel endpoint changes to restore.'
    saved=json.loads(backup.read_text(encoding='utf-8'))
    path=database(root)
    with closing(sqlite3.connect(path,timeout=10)) as c:
        with c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute("SELECT value FROM metadata WHERE key='public_endpoints'").fetchone()
            if (row[0] if row else None)!=saved['applied']:
                return 'Endpoint settings changed elsewhere; preserved. Backup retained.'
            if saved['previous'] is None:
                c.execute("DELETE FROM metadata WHERE key='public_endpoints'")
            else:
                c.execute("UPDATE metadata SET value=? WHERE key='public_endpoints'",(saved['previous'],))
    backup.unlink()
    return 'Endpoint settings restored to their pre-tunnel values.'

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['apply','restore'])
    parser.add_argument('--state-dir',type=Path,required=True)
    args=parser.parse_args()
    load_dotenv(ROOT/'.env',override=True)
    if args.action=='apply':print(json.dumps(configure(ROOT,args.state_dir)))
    else:print(restore(ROOT,args.state_dir))
