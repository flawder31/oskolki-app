"""Theme selection, persistence, blocked storage and mobile rendering."""
import base64
import platform
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
class Handler(SimpleHTTPRequestHandler):
    def translate_path(self,path):return super().translate_path(path.removeprefix('/oskolki-app'))
    def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT/'_site')))
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
out=ROOT/'docs/screenshots/themes';out.mkdir(exist_ok=True,parents=True)
url=f'http://127.0.0.1:{server.server_port}/oskolki-app/'
try:
 with sync_playwright() as p:
    for engine in ('chromium','webkit'):
        args={'headless':True}
        if engine=='chromium' and platform.system()=='Windows':args['channel']='msedge'
        b=getattr(p,engine).launch(**args);context=b.new_context(viewport={'width':390,'height':844});page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        for theme in ('oskolki','graphite','light'):
            page.goto(url,wait_until='networkidle');page.get_by_role('button',name='Выбрать оформление',exact=True).click()
            expect(page.locator('.theme-option')).to_have_count(3)
            page.locator(f'[data-action=theme-pick][data-arg="{theme}"]').click()
            expect(page.locator('html')).to_have_attribute('data-theme',theme)
            expect(page.locator(f'[data-arg="{theme}"]')).to_have_attribute('aria-checked','true')
            page.reload();page.locator('#loginForm').wait_for();expect(page.locator('html')).to_have_attribute('data-theme',theme)
            assert page.evaluate('localStorage.getItem("oskolki.theme")')==theme
            page.locator('[name=adult]').check();page.locator('[name=agree]').check();page.get_by_role('button',name='Войти в приложение').click()
            page.locator('.pilot-invite').wait_for()
            page.evaluate('document.fonts.ready')
            if engine=='chromium':page.screenshot(path=str(out/f'{theme}.png'),full_page=False)
            for width in (320,390):
                page.set_viewport_size({'width':width,'height':844})
                for key,sel in [('home','.pilot-invite'),('dating','.dating-card'),('inbox','.live-pinned'),('profile','.pilot-profile')]:
                    page.locator(f'nav [data-arg="{key}"]').click();page.locator(sel).first.wait_for()
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(engine,theme,width,key)
            if engine=='chromium':page.locator('.theme-section').screenshot(path=str(out/'picker.png'))
        assert not errors,errors
        page.locator('[data-action=theme-pick][data-arg=light]').focus();page.keyboard.press('ArrowLeft');expect(page.locator('html')).to_have_attribute('data-theme','graphite');page.keyboard.press('End');expect(page.locator('html')).to_have_attribute('data-theme','light')
        # A browser that denies localStorage still loads and changes theme in memory.
        denied=b.new_context();denied.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new Error('Storage disabled')}})")
        denied_page=denied.new_page();denied_page.goto(url);denied_page.locator('#loginForm').wait_for();denied_page.get_by_role('button',name='Выбрать оформление',exact=True).click();denied_page.locator('[data-action=theme-pick][data-arg=light]').click();expect(denied_page.locator('html')).to_have_attribute('data-theme','light');denied.close()
        print(engine+': 3 themes, persistence, 4 screens, two widths, denied storage OK',flush=True)
        context.close();b.close()
    b=p.chromium.launch(**({'channel':'msedge','headless':True} if platform.system()=='Windows' else {'headless':True}));page=b.new_page(viewport={'width':1330,'height':1000})
    cards=''
    for theme,label in [('oskolki','Осколки'),('graphite','Графит'),('light','Светлая')]:
        src=base64.b64encode((out/f'{theme}.png').read_bytes()).decode();cards+=f'<section><h2>{label}</h2><img src="data:image/png;base64,{src}"></section>'
    page.set_content('<html><meta charset="utf-8"><style>body{margin:0;padding:24px 35px;background:#111214;color:#eee;font-family:Arial}h1{font-size:25px;margin:0 0 8px}p{color:#aaa;font-size:13px;margin:0 0 20px}main{display:flex;gap:30px}section{width:390px}h2{font-size:18px;margin:0 0 13px;font-weight:500}img{width:390px;border-radius:20px;display:block}</style><h1>Три темы Осколков</h1><p>Один интерфейс. Красный и зелёный — вместе. Данные демонстрационные.</p><main>'+cards+'</main></html>')
    page.screenshot(path=str(out/'comparison.png'),full_page=True);b.close()
finally:server.shutdown();server.server_close();thread.join()
