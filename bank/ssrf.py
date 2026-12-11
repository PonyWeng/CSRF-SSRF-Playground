"""Bounded HTTP teaching harness: dispatch only to two registered loopback services."""
import hashlib
import http.client
import json
import time
import uuid
from urllib.parse import urlsplit
from flask import Blueprint, request, render_template, session, abort, current_app, jsonify
from .routes import login_required, account_data
from .security import verify_token
from local_services import RECEIPT_PATH,REPORT_PATH,records

bp = Blueprint('ssrf', __name__, url_prefix='/ssrf')
PUBLIC_URL = f'http://127.0.0.1:5202{RECEIPT_PATH}'
INTERNAL_URL = f'http://127.0.0.1:5203{REPORT_PATH}'

def targets():
    return {
        'receipt':f"http://127.0.0.1:{current_app.config['LOCAL_RECEIPT_PORT']}{RECEIPT_PATH}",
        'report':f"http://127.0.0.1:{current_app.config['LOCAL_REPORT_PORT']}{REPORT_PATH}",
    }

def actor_key():
    return hashlib.sha256(f"{session.get('uid')}:{session.get('generation')}".encode()).hexdigest()

def request_records():
    path=current_app.config['LOCAL_SERVICE_DATABASE']
    from pathlib import Path
    return records(path,actor_key()) if Path(path).is_file() else []

def preview(value, mode):
    """A real HTTP request to a registered service; never use input as a socket destination."""
    try:
        parts = urlsplit(value)
        port = parts.port
        host = (parts.hostname or '').lower()
    except ValueError:
        raise ValueError('網址格式或連接埠不正確')
    if parts.scheme not in ('http','https') or not host or parts.username is not None or parts.password is not None or parts.fragment or parts.query or any(c.isspace() for c in value):
        raise ValueError('請輸入不含帳密、參數或 fragment 的 HTTP(S) 網址')
    result = {'url':value, 'host':host, 'mode':mode, 'scope':'未辨識', 'body':'', 'data':{}, 'kind':'none', 'status':200, 'decision':'','sent':False,'request_id':'','elapsed_ms':0}
    registry=targets()
    kind=next((key for key,url in registry.items() if value==url),None)
    if kind is None:
        result.update(status=403,decision='未登記的實驗目的地：未發送任何 HTTP 請求。兩種模式都只支援列出的兩個本機服務。')
        return result
    if mode=='protected' and kind!='receipt':
        result.update(status=403,decision='已阻擋內部報表資源：防護模式只允許收據服務，未發送 HTTP 請求。')
        return result
    service_port=current_app.config['LOCAL_RECEIPT_PORT' if kind=='receipt' else 'LOCAL_REPORT_PORT']
    path=RECEIPT_PATH if kind=='receipt' else REPORT_PATH
    request_id=uuid.uuid4().hex
    started=time.monotonic()
    connection=http.client.HTTPConnection('127.0.0.1',service_port,timeout=3)
    try:
        result.update(sent=True,request_id=request_id)
        connection.request('GET',path,headers={'Authorization':'Bearer '+current_app.config['LOCAL_SERVICE_TOKEN'],'X-Lab-Request-Id':request_id,'X-Lab-Actor':actor_key()})
        response=connection.getresponse()
        body=response.read(65537)
        if response.status!=200 or len(body)>65536:raise ValueError(f'上游 HTTP {response.status} 或回應超過大小限制')
        data=json.loads(body)
        if not isinstance(data,dict) or data.get('service')!=kind or data.get('request_id')!=request_id:raise ValueError('上游服務身分或回應格式不正確')
        result.update(scope='公開收據服務' if kind=='receipt' else '內部分行報表',kind=kind,data=data,body=json.dumps(data,ensure_ascii=False,indent=2),decision='銀行已透過 HTTP 取得收據。' if kind=='receipt' else '銀行已透過 HTTP 取得模擬內部營運報表。')
    except (OSError,http.client.HTTPException,ValueError) as error:
        result.update(status=502,decision=f'本機服務請求失敗：{error}。請確認兩個實驗服務已啟動。')
    finally:
        connection.close()
        result['elapsed_ms']=round((time.monotonic()-started)*1000,2)
    return result

@bp.route('/', methods=['GET','POST'])
@login_required
def lab():
    result = None
    status = 200
    registry=targets()
    target = registry['receipt']
    account, history = account_data()
    transfer = None
    transfer_id = request.values.get('transfer','').strip()
    if transfer_id:
        if not transfer_id.isdigit():abort(400,'交易編號格式不正確')
        transfer = next((row for row in history if row['id']==int(transfer_id)),None)
        if transfer is None:abort(404)
    if request.method == 'POST':
        verify_token()
        mode = request.form.get('mode','protected')
        if mode not in ('vulnerable','protected'):abort(400,'無效模式')
        session['ssrf_mode'] = mode
        target = request.form.get('target','').strip()
        if len(target)>2048:abort(400,'網址過長')
        try:result = preview(target,mode)
        except ValueError as error:abort(400,str(error))
        status = result['status']
    return render_template('ssrf.html',result=result,target=target,account=account,transfer=transfer,service_records=request_records(),ssrf_mode=session.get('ssrf_mode','protected'),public_url=registry['receipt'],internal_url=registry['report']),status

@bp.get('/requests')
@login_required
def logs():
    return jsonify(requests=request_records())
