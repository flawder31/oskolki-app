import os,tempfile
os.environ['DEMO']='1';os.environ.pop('BOT_TOKEN',None);os.environ['DB_PATH']=tempfile.mkdtemp()+'/pilot.db'
from pathlib import Path
from fastapi.testclient import TestClient
from app import app,db
from playwright.sync_api import sync_playwright,expect
client=TestClient(app)
def user(i,nick):
    h={'Authorization':'Bearer '+client.post('/api/login',json={'adult':True,'agree':True,'demo_id':i}).json()['token']}
    client.post('/api/profile',headers=h,json={'nick':nick,'age':24,'goal':'dating','public':True,'bio':'Музыка, кофе, прогулки. Со мной стоит открыть новый маршрут.','interests':'Музыка, кофе'})
    uid=client.get('/api/me',headers=h).json()['id']
    with db(True) as c:c.execute('UPDATE users SET approved=1 WHERE id=?',(uid,))
    client.post('/api/dating/settings',headers=h,json={'enabled':True})
    return h,uid
own,oid=user(1,'pilot_owner');peer,pid=user(2,'pilot_alina')
client.post('/api/posts',headers=peer,json={'kind':'talk','title':'Какой трек звучит как декабрь?','body':'Соберём плейлист города: по одному треку с человека.','area':'Старый Оскол'})
with db(True) as c:c.execute("UPDATE posts SET state='approved'")
def handle(route):
    r=route.request
    if not r.url.startswith('https://pilot.test/'):return route.abort()
    res=client.request(r.method,r.url.removeprefix('https://pilot.test'),headers={k:v for k,v in r.headers.items() if k not in ('host','content-length')},content=r.post_data_buffer)
    route.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in ('content-length','content-encoding')},body=res.content)
with sync_playwright() as p:
    b=p.chromium.launch(channel='msedge',headless=True);page=b.new_page(viewport={'width':390,'height':844});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',handle)
    out=Path('docs/screenshots');out.mkdir(exist_ok=True,parents=True)
    page.goto('https://pilot.test/');page.locator('[name=adult]').wait_for();page.evaluate('document.fonts.ready');page.screenshot(path=str(out/'redesign-login.png'),full_page=True);page.locator('[name=adult]').check();page.locator('[name=agree]').check();page.get_by_role('button',name='Войти в приложение').click()
    page.locator('.pilot-invite').wait_for()
    for width in (320,360,390,430,480,768,1024):
        page.set_viewport_size({'width':width,'height':844})
        for route,selector in [('home','.pilot-invite'),('dating','.dating-card'),('inbox','.live-pinned'),('profile','.pilot-profile')]:
            page.locator(f'nav [data-arg="{route}"]').click();page.locator(selector).wait_for()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,route)
            assert page.locator('nav button').count()==4
            assert all(box['height']>=44 for box in page.locator('nav button').evaluate_all('(els)=>els.map(e=>({height:e.getBoundingClientRect().height}))'))
            if width==390:
                page.evaluate('document.fonts.ready');page.screenshot(path=str(out/f'redesign-{route}.png'),full_page=True)
    page.set_viewport_size({'width':390,'height':844});page.locator('nav [data-arg="home"]').click()
    page.locator('[data-action=comments]').click();page.locator('#pilotCommentForm textarea').fill('Добавлю свой любимый трек!');page.locator('#pilotCommentForm button').click();expect(page.locator('.pilot-comments')).to_contain_text('На модерации')
    pending=client.get('/api/admin/comments',headers=own).json();assert len(pending)==1
    assert client.get('/api/posts/1/comments',headers=peer).json()==[]
    client.post('/api/admin/action',headers=own,json={'action':'approve_comment','target':pending[0]['id']})
    assert len(client.get('/api/posts/1/comments',headers=peer).json())==1
    page.locator('nav [data-arg="dating"]').click();page.locator('[data-action=dating-note]').click();page.locator('#datingNoteForm textarea').fill('Какой кофе возьмём на прогулку?');page.locator('#datingNoteForm button').click()
    expect(page.locator('#toast')).to_contain_text('Симпатия отправлена')
    result=client.post(f'/api/dating/{oid}/decision',headers=peer,json={'choice':'like','note':'Давай капучино!'}).json();assert result['mutual']
    messages=client.get('/api/chat/'+str(result['chat_id']),headers=own).json();assert len(messages)==2
    page.locator('nav [data-arg="inbox"]').click();page.get_by_role('button',name='Открыть чат').click();expect(page.locator('.stack')).to_contain_text('Давай капучино!')
    expect(page.locator('#toast')).not_to_be_visible()
    for route in ('home','profile','inbox'):
        page.locator(f'nav [data-arg="{route}"]').click();page.screenshot(path=str(out/f'pilot-{route}.png'),full_page=True)
    assert not errors,errors;b.close();print('Pilot OK: 7 widths, four tabs with 44px targets, real feed/comments/moderation, dating notes/match/chat, profile; no JS errors')
