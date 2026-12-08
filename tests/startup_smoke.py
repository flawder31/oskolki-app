"""Regression: slow/failed deferred files must not leave the splash forever."""
import os
import platform
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
class Handler(SimpleHTTPRequestHandler):
    def translate_path(self,path):return super().translate_path(path.removeprefix('/oskolki-app'))
    def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT/'_site')))
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
url=os.getenv('PAGES_TEST_URL',f'http://127.0.0.1:{server.server_port}/oskolki-app/')
try:
 with sync_playwright() as p:
    for engine in ('chromium','webkit'):
        launch={'headless':True}
        if engine=='chromium' and platform.system()=='Windows':launch['channel']='msedge'
        b=getattr(p,engine).launch(**launch)
        for scenario in ('normal','slow','missing','older-safari'):
            context=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
            if scenario=='older-safari':
                context.add_init_script("Object.fromEntries=undefined;Object.defineProperty(window,'localStorage',{get:function(){throw new Error('Storage disabled')}})")
            page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            if scenario=='slow':
                def slow(route):time.sleep(2);route.continue_()
                page.route('**/preview-client.js*',slow)
            elif scenario=='missing':page.route('**/preview-client.js*',lambda route:route.abort())
            page.goto(url,wait_until='networkidle')
            if scenario=='missing':
                expect(page.locator('.startup-recovery')).to_be_visible()
                expect(page.get_by_role('button',name='Перезагрузить страницу')).to_be_visible()
            else:
                expect(page.locator('#loginForm')).to_be_visible()
                expect(page.locator('#app')).to_have_attribute('aria-busy','false')
                page.locator('[name=adult]').check();page.locator('[name=agree]').check()
                page.get_by_role('button',name='Войти в приложение').click()
                page.locator('.pilot-invite').wait_for()
                page.locator('nav [data-arg="dating"]').click();page.locator('.dating-card').wait_for()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                assert not errors,errors
            print(f'{engine}: {scenario} OK',flush=True)
            context.close()
        b.close()
finally:server.shutdown();server.server_close();thread.join()
