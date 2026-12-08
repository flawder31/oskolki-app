"""Render the three real HTML directions, not generated app screenshots."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT)))
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
out=ROOT/'docs/screenshots/variants';out.mkdir(exist_ok=True,parents=True)
try:
 with sync_playwright() as p:
    b=p.chromium.launch(channel='msedge',headless=True)
    page=b.new_page(viewport={'width':1440,'height':1110},device_scale_factor=1)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    url=f'http://127.0.0.1:{server.server_port}/static/design-variants.html'
    page.goto(url,wait_until='networkidle');page.evaluate('document.fonts.ready')
    assert page.locator('.phone').count()==3
    assert len(set(page.locator('.phone').evaluate_all('(ps)=>ps.map(p=>Array.from(p.querySelectorAll(".post h3")).map(x=>x.textContent).join("|"))')))==1
    page.screenshot(path=str(out/'comparison-hybrid.png'),full_page=True)
    for variant in ('a','b','c','d'):
        for width in (320,390,430):
            page.set_viewport_size({'width':width,'height':1000})
            page.goto(url+'?variant='+variant,wait_until='networkidle');page.evaluate('document.fonts.ready')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(variant,width)
            if width==390:page.screenshot(path=str(out/f'{variant}.png'),full_page=True)
        page.locator('[data-filter=search]').click()
        expect(page.locator('.post:visible')).to_have_count(1)
        vote=page.locator('.post:visible [data-like]');vote.click();expect(vote).to_have_attribute('aria-pressed','true')
        page.locator('[data-filter=all]').click()
        page.locator('nav [data-detail=dating]').click();expect(page.locator('#detail')).to_be_visible();page.get_by_role('button',name='Закрыть',exact=True).click()
    assert not errors,errors
    b.close();print('Three directions captured: same content, 320/390/430px, filters/reactions/details; no overflow or JS errors')
finally:server.shutdown();server.server_close();thread.join()
