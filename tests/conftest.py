from pathlib import Path
import threading
import pytest
from werkzeug.serving import make_server
from local_services import create_service

def pytest_sessionstart(session):
    Path('test-results').mkdir(exist_ok=True)

@pytest.fixture
def local_http_services(app):
    servers=[]
    services={}
    for kind,key in [('receipt','LOCAL_RECEIPT_PORT'),('report','LOCAL_REPORT_PORT')]:
        service=create_service(kind,app.config['LOCAL_SERVICE_DATABASE'],app.config['LOCAL_SERVICE_TOKEN'])
        server=make_server('127.0.0.1',0,service,threaded=True)
        app.config[key]=server.server_port
        services[kind]=service
        threading.Thread(target=server.serve_forever,daemon=True).start()
        servers.append(server)
    try:yield services
    finally:
        for server in servers:server.shutdown();server.server_close()
