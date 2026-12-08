"""Exercise the built Pages preview under the repository subpath."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import threading
import platform
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
class Handler(SimpleHTTPRequestHandler):
    def translate_path(self,path):
        if path.startswith('/oskolki-app/'):
            path=path.removeprefix('/oskolki-app')
        return super().translate_path(path)
    def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT/'_site')))
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
try:
 with sync_playwright() as p:
    b=p.chromium.launch(**({'channel':'msedge','headless':True} if platform.system()=='Windows' else {'headless':True}))
    page=b.new_page(viewport={'width':390,'height':844});errors=[];failed=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda r:failed.append((r.status,r.url)) if r.status>=400 else None)
    page.goto(f'http://127.0.0.1:{server.server_port}/oskolki-app/',wait_until='networkidle')
    expect(page.locator('.pages-preview-label')).to_contain_text('Все анкеты, посты и мэтчи — примеры')
    page.locator('[name=adult]').check();page.locator('[name=agree]').check();page.get_by_role('button',name='Войти в приложение').click()
    for width in (320,390,768):
        page.set_viewport_size({'width':width,'height':844})
        for key,selector in [('home','.social-post'),('dating','.dating-card'),('inbox','.live-pinned'),('profile','.pilot-profile')]:
            page.locator(f'nav [data-arg="{key}"]').click();page.locator(selector).first.wait_for()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,key)
            assert page.locator('[data-action=appearance], [data-action=theme-pick]').count()==0
            if width==390:
                shots=ROOT/'docs/screenshots/reskin';shots.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(shots/(key+'.png')),full_page=True)
    page.locator('nav [data-arg="dating"]').click();page.locator('[data-action=dating-note]').click();page.locator('#datingNoteForm textarea').fill('Пример сообщения');page.locator('#datingNoteForm button').click()
    page.locator('#chatForm').wait_for();page.locator('#chatForm input').fill('Никому не отправляется');page.locator('#chatForm button').click()
    expect(page.locator('.stack')).to_contain_text('Никому не отправляется')
    page.reload();page.locator('#loginForm').wait_for()
    assert not errors,errors
    assert not failed,failed
    assert page.evaluate('localStorage.length')==0
    b.close();print('Pages OK: subpath assets/fonts, three widths, four tabs, simulated match/chat, reset on reload; no HTTP or JS errors')
finally:server.shutdown();server.server_close();thread.join()
