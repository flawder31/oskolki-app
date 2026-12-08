"""Standalone concept preview; no application database or external requests."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).resolve().parents[1]
def serve(route):
    rel=route.request.url.removeprefix('http://demo.local/')
    path=(root/rel).resolve()
    if not path.is_relative_to(root/'static') or not path.is_file():return route.abort()
    types={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'application/javascript; charset=utf-8','.webp':'image/webp'}
    route.fulfill(body=path.read_bytes(),content_type=types.get(path.suffix,'application/octet-stream'))
with sync_playwright() as p:
    b=p.chromium.launch(channel='msedge',headless=True)
    page=b.new_page(viewport={'width':1360,'height':1000})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    base=os.getenv('DEMO_PREVIEW_URL')
    if not base:page.route('**/*',serve)
    page.goto(base or 'http://demo.local/static/mvp-demo.html')
    out=root/'docs/screenshots';out.mkdir(exist_ok=True,parents=True)
    page.screenshot(path=str(out/'mvp-concept-desktop.png'),full_page=True)
    for w in (320,390,768,1360):
        page.set_viewport_size({'width':w,'height':950})
        for screen in ('feed','dating','chats','profile'):
            page.locator(f'nav [data-screen="{screen}"]').click()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,screen)
    page.set_viewport_size({'width':390,'height':950})
    page.locator('nav [data-screen="dating"]').click()
    page.screenshot(path=str(out/'mvp-concept-dating.png'),full_page=True)
    page.locator('[data-action="respond"]').click()
    page.locator('#match-form textarea').fill('Какой трек включим?')
    page.locator('#match-form button').click();page.locator('#open-match').click()
    page.locator('#message-form input').fill('<script>пример</script>')
    page.locator('#message-form button').click()
    expect(page.locator('#messages')).to_have_text('<script>пример</script>')
    page.locator('nav [data-screen="feed"]').click()
    page.locator('[data-action="compose"]').click()
    page.locator('#post-form input').fill('Тестовый пост')
    page.locator('#post-form textarea').fill('Кто со мной на прогулку?')
    page.locator('#post-form button').click()
    expect(page.locator('.post').first).to_contain_text('Тестовый пост')
    page.locator('[data-filter="search"]').click()
    assert page.locator('.post').count()==1
    assert not errors,errors
    b.close();print('Concept OK: 4 widths, 4 tabs, post creation, filters, match and chat; no JS errors')
