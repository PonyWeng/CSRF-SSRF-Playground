import os
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from test_bank import app
from bank.ssrf import targets

def test_ssrf_new_tab_and_mobile(app,local_http_services):
    with app.app_context():registry=targets()
    server=make_server('127.0.0.1',0,app,threaded=True)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin=f'http://localhost:{server.server_port}'
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(channel=os.getenv('BROWSER_CHANNEL') or None)
            page=browser.new_page();page.goto(origin+'/register')
            page.locator('[name=username]').fill('student')
            page.locator('[name=password]').fill('student-pass-123')
            page.get_by_role('button',name='建立帳戶',exact=True).click()
            with page.expect_popup() as popup:
                page.get_by_role('link',name='SSRF 練習').click()
            lab=popup.value;lab.wait_for_load_state()
            assert page.url.endswith('/bank') and lab.url.endswith('/ssrf/')
            errors=[];lab.on('pageerror',lambda e:errors.append(str(e)))
            def request(url,mode,status):
                lab.locator('#ssrf-teaching').evaluate("el => el.open = true")
                lab.locator('[name=mode]').select_option(mode)
                lab.locator('[name=target]').fill(url)
                with lab.expect_response(lambda r:r.url.endswith('/ssrf/') and r.request.method=='POST') as result:
                    lab.get_by_role('button',name='匯入並預覽憑證',exact=True).click()
                assert result.value.status==status
            request(registry['receipt'],'protected',200)
            assert '電子交易憑證' in lab.locator('.ssrf-result').inner_text()
            assert not lab.locator('#ssrf-teaching').get_attribute('open')
            lab.screenshot(path='test-results/ssrf-receipt.png',full_page=True)
            request(registry['report'],'vulnerable',200)
            assert '分行營運日結摘要' in lab.locator('.ssrf-result').inner_text()
            output=Path('test-results');output.mkdir(exist_ok=True)
            lab.screenshot(path=str(output/'ssrf-desktop.png'),full_page=True)
            lab.set_viewport_size({'width':390,'height':844})
            assert lab.evaluate('document.documentElement.scrollWidth <= innerWidth')
            lab.screenshot(path=str(output/'ssrf-mobile.png'),full_page=True)
            before=lab.request.get(origin+'/ssrf/requests').json()['requests']
            assert len(before)==2 and before[0]['service']=='report'
            assert lab.locator('#service-log tbody tr').count()==2
            request(registry['report'],'protected',403)
            assert '分行營運日結摘要' not in lab.locator('.ssrf-result').inner_text()
            assert lab.request.get(origin+'/ssrf/requests').json()['requests']==before
            assert not errors
            browser.close()
    finally:
        server.shutdown();server.server_close()
