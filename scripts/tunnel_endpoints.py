"""Configure only this standalone bank and reward site."""
import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from dotenv import dotenv_values

PORTS=(5000,5001)

def read_urls(state):
    result={}
    for port in PORTS:
        path=Path(state)/f'tunnel-{port}.log'
        if path.exists():
            found=re.findall(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com',path.read_text(errors='replace'))
            if found:result[port]=found[0]
    return result

def apply_urls(root,urls):
    root=Path(root).resolve()
    if set(urls)!=set(PORTS) or len(set(urls.values()))!=2:
        raise ValueError('Need two distinct Quick Tunnel URLs.')
    if any(not re.fullmatch(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com',u) for u in urls.values()):
        raise ValueError('Invalid Quick Tunnel URL.')
    database=Path(os.getenv('DATABASE') or dotenv_values(root/'.env').get('DATABASE') or 'instance/demobank.sqlite')
    if not database.is_absolute():database=root/database
    if not database.is_file():raise ValueError('Run setup first. Database not found.')
    with closing(sqlite3.connect(database,timeout=10)) as connection:
        with connection:
            connection.execute("INSERT INTO metadata(key,value) VALUES ('public_endpoints',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps({'bank':urls[5000],'playground':urls[5001]+'/playground','cross_site':True}),))
