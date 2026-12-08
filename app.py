import os, sqlite3, time, json, hmac, hashlib, secrets, re, io, base64, datetime
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qsl
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
import qrcode

ROOT=Path(__file__).parent
DB=os.getenv('DB_PATH',str(ROOT/'data'/'oskolki.db'))
BOT_TOKEN=os.getenv('BOT_TOKEN',''); BOT_USERNAME=os.getenv('BOT_USERNAME',''); APP_SHORT=os.getenv('APP_SHORT','')
DEMO=os.getenv('DEMO','0')=='1'; OWNER_IDS={int(x) for x in os.getenv('OWNER_IDS','').split(',') if x.strip()};
POLICY=os.getenv('POLICY_VERSION','beta-1'); POLICY_URL=os.getenv('POLICY_URL',''); CONTACT=os.getenv('SUPPORT_CONTACT','')
if DEMO and BOT_TOKEN: raise RuntimeError('DEMO and BOT_TOKEN cannot coexist')
if not DEMO and (not BOT_TOKEN or not re.fullmatch(r'[A-Za-z0-9_]{5,32}',BOT_USERNAME) or not OWNER_IDS or not POLICY_URL or not CONTACT): raise RuntimeError('Configure BOT_TOKEN, BOT_USERNAME, OWNER_IDS, POLICY_URL, SUPPORT_CONTACT')
if POLICY_URL and not POLICY_URL.startswith('https://'): raise RuntimeError('POLICY_URL must be HTTPS')
if APP_SHORT and not re.fullmatch(r'[A-Za-z0-9_]{1,64}',APP_SHORT): raise RuntimeError('Invalid APP_SHORT')
Path(DB).parent.mkdir(parents=True,exist_ok=True)
@contextmanager
def db(write=False):
    c=sqlite3.connect(DB,timeout=10); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA busy_timeout=10000')
    try:
        if write: c.execute('BEGIN IMMEDIATE')
        yield c
        c.commit()
    except: c.rollback(); raise
    finally: c.close()
with db() as c:
    c.execute('PRAGMA journal_mode=WAL'); c.executescript((ROOT/'schema.sql').read_text())
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
def now(): return int(time.time())
def err(msg,status=400): raise HTTPException(status,msg)
def one(c,q,a=()): return c.execute(q,a).fetchone()
def allrows(c,q,a=()): return [dict(r) for r in c.execute(q,a)]
def txt(x,n,minimum=1):
    if not isinstance(x,str) or not minimum<=len(x.strip())<=n: err(f'Длина текста: {minimum}–{n} символов')
    return x.strip()
def num(x):
    if type(x) is not int or x<=0: err('Некорректный ID')
    return x
def xp(c,u,event,ref,amount): c.execute('INSERT OR IGNORE INTO xp(uid,event,ref,amount,created) VALUES(?,?,?,?,?)',(u,event,str(ref),amount,now()))
def event(c,u,e): c.execute('INSERT INTO events(uid,event,created) VALUES(?,?,?)',(u,e,now()))
def visit(c,u):
    day=now()-((now()+10800)%86400)
    if not one(c,"SELECT 1 FROM events WHERE uid=? AND event='visit' AND created>=?",(u,day)): event(c,u,'visit')
def week():
    d=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))); return int((d-datetime.timedelta(days=d.weekday(),hours=d.hour,minutes=d.minute,seconds=d.second,microseconds=d.microsecond)).timestamp())
def verify_init(raw,token,clock=None):
    if not isinstance(raw,str) or len(raw)>10000: err('Неверные данные Telegram',401)
    pairs=parse_qsl(raw,keep_blank_values=True); d=dict(pairs)
    if len(pairs)!=len(d): err('Повторяющиеся параметры',401)
    received=d.pop('hash',''); check='\n'.join(f'{k}={v}' for k,v in sorted(d.items()))
    key=hmac.new(b'WebAppData',token.encode(),hashlib.sha256).digest(); expected=hmac.new(key,check.encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(received,expected): err('Подпись Telegram неверна',401)
    try:
        t=int(d['auth_date']); u=json.loads(d['user']); tid=u['id']; assert type(tid) is int and tid>0
    except Exception: err('Нет данных пользователя',401)
    if not -30< (clock if clock is not None else now())-t <=600: err('Откройте приложение заново в Telegram',401)
    return tid,d.get('start_param','')
def auth(request:Request):
    bearer=request.headers.get('authorization',''); token=bearer.removeprefix('Bearer ')
    if not re.fullmatch('[a-f0-9]{64}',token): err('Войдите снова',401)
    with db() as c:
        u=one(c,'SELECT u.* FROM sessions s JOIN users u ON u.id=s.uid WHERE s.token=? AND s.expires>?',(hashlib.sha256(token.encode()).hexdigest(),now()))
        if not u or u['banned'] or u['consent']!=POLICY: err('Доступ закрыт или сессия истекла',401)
        return dict(u)
def ready(u=Depends(auth)):
    if not u['nick']: err('Заполните профиль',403)
    return u
def admin(u=Depends(auth)):
    if u['tg'] not in OWNER_IDS and not (DEMO and u['tg']==1): err('Нет доступа',403)
    return u
def blocked(c,a,b): return one(c,'SELECT 1 FROM blocks WHERE (src=? AND dst=?) OR (src=? AND dst=?)',(a,b,b,a)) is not None
def visible(c,u,target):
    p=one(c,'SELECT * FROM users WHERE id=? AND banned=0 AND nick IS NOT NULL',(target,))
    if not p or (target!=u and (not p['public'] or not p['approved'] or blocked(c,u,target))): err('Профиль недоступен',404)
    return p
def profile(c,p):
    return {k:p[k] for k in ('id','nick','age','bio','interests','goal','code','founder') if k!='code'} | {'photo':bool(p['photo']),'owner':p['tg'] in OWNER_IDS or (DEMO and p['tg']==1),'xp':one(c,'SELECT COALESCE(SUM(amount),0) n FROM xp WHERE uid=?',(p['id'],))['n'],'likes':one(c,'SELECT COUNT(*) n FROM likes WHERE dst=?',(p['id'],))['n']}
def linkurl(code):
    return f'https://t.me/{BOT_USERNAME}'+(f'/{APP_SHORT}' if APP_SHORT else '')+f'?startapp={code}' if not DEMO else f'http://127.0.0.1:8000/?start={code}'
@app.middleware('http')
async def safety_headers(request,call_next):
    if request.method in ('POST','PUT','PATCH','DELETE'):
        try: size=int(request.headers.get('content-length','0'))
        except ValueError: return JSONResponse({'detail':'Invalid length'},400)
        if size>4_500_000: return JSONResponse({'detail':'Слишком большой запрос'},413)
    r=await call_next(request); r.headers['X-Content-Type-Options']='nosniff'; r.headers['Referrer-Policy']='strict-origin-when-cross-origin'; r.headers['Cache-Control']='no-store'; r.headers['Content-Security-Policy']="default-src 'self'; script-src 'self' https://telegram.org; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data: https://tile.openstreetmap.org; connect-src 'self'; base-uri 'none'; form-action 'self'; object-src 'none'"; return r
@app.get('/')
def index(): return FileResponse(ROOT/'static/index.html')
@app.get('/health')
def health(): return {'ok':True}
@app.get('/api/config')
def config(): return {'demo':DEMO,'policy':POLICY,'policy_url':POLICY_URL,'contact':CONTACT,'city':'Старый Оскол'}
@app.post('/api/login')
def login(body:dict):
    if body.get('adult') is not True or body.get('agree') is not True: err('Требуется подтверждение 18+ и ознакомление с правилами')
    if DEMO:
        tid=body.get('demo_id',1); num(tid)
        if tid>9999: err('Demo ID 1–9999')
        start=body.get('start','')
    else: tid,start=verify_init(body.get('initData'),BOT_TOKEN)
    with db(True) as c:
        u=one(c,'SELECT * FROM users WHERE tg=?',(tid,))
        if u and u['banned']: err('Аккаунт заблокирован',403)
        if not u:
            match=re.fullmatch(r'[rip]_([a-f0-9]{12})(?:_\d+)?',start or '')
            ref=one(c,'SELECT id FROM users WHERE code=? AND banned=0',(match.group(1),)) if match else None
            c.execute('INSERT INTO users(tg,created,consent,ref,code,last_seen) VALUES(?,?,?,?,?,?)',(tid,now(),POLICY,ref['id'] if ref else None,secrets.token_hex(6),now()))
            u=one(c,'SELECT * FROM users WHERE tg=?',(tid,)); event(c,u['id'],'register');
            if re.fullmatch(r'c_[a-z0-9_]{1,32}',start or ''): event(c,u['id'],start)
            elif ref: event(c,u['id'],'source_referral')
            else: event(c,u['id'],'source_direct')
        c.execute('UPDATE users SET consent=?,last_seen=? WHERE id=?',(POLICY,now(),u['id'])); c.execute('DELETE FROM sessions WHERE expires<?',(now(),)); visit(c,u['id'])
        token=secrets.token_hex(32); c.execute('INSERT INTO sessions VALUES(?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),u['id'],now()+43200))
        return {'token':token,'start':start}
@app.get('/api/me')
def me(u=Depends(auth)):
    with db(True) as c:
        p=one(c,'SELECT * FROM users WHERE id=?',(u['id'],)); c.execute('UPDATE users SET last_seen=? WHERE id=?',(now(),u['id'])); visit(c,u['id'])
        if p['nick'] and p['approved'] and p['ref'] and not p['qualified'] and now()-p['created']>=86400 and one(c,'SELECT 1 FROM users WHERE id=? AND banned=0',(p['ref'],)):
            xp(c,p['ref'],'referral',p['id'],250); c.execute('UPDATE users SET qualified=1 WHERE id=?',(p['id'],)); event(c,p['id'],'referral_qualified')
        winner=one(c,"SELECT u.id FROM users u JOIN xp x ON x.uid=u.id WHERE u.public=1 AND u.approved=1 AND u.banned=0 AND x.created>=? GROUP BY u.id ORDER BY SUM(x.amount) DESC,u.id ASC LIMIT 1",(week(),))
        count=one(c,"SELECT COUNT(*) n FROM xp WHERE uid=? AND event='referral'",(u['id'],))['n']
        contacts=sum(1 for l in allrows(c,"SELECT CASE WHEN a=? THEN b ELSE a END peer FROM links WHERE (a=? OR b=?) AND state='accepted'",(u['id'],u['id'],u['id'])) if not blocked(c,u['id'],l['peer']) and one(c,'SELECT 1 FROM users WHERE id=? AND banned=0',(l['peer'],)))
        return profile(c,p)|{'public':bool(p['public']),'approved':bool(p['approved']),'code':p['code'],'share':linkurl('r_'+p['code']),'id_share':linkurl('i_'+p['code']),'referrals':count,'contacts':contacts,'top1':bool(winner and winner['id']==u['id']),'admin':p['tg'] in OWNER_IDS or (DEMO and p['tg']==1),'contact':CONTACT}
@app.post('/api/profile')
def save_profile(b:dict,u=Depends(auth)):
    nick=txt(b.get('nick'),24,3)
    if not re.fullmatch(r'[A-Za-z0-9_]{3,24}',nick): err('Ник: латиница, цифры и _')
    age=b.get('age'); goal=b.get('goal'); public=b.get('public') is True
    if type(age) is not int or not 18<=age<=100 or goal not in ('friends','dating','gaming','all'): err('Возраст 18+ и цель обязательны')
    bio=txt(b.get('bio',''),300,0); interests=txt(b.get('interests',''),120,0)
    with db(True) as c:
        if one(c,'SELECT id FROM users WHERE nick=? COLLATE NOCASE AND id<>?',(nick,u['id'])): err('Ник занят',409)
        old=one(c,'SELECT * FROM users WHERE id=?',(u['id'],)); changed=any(old[k]!=v for k,v in [('nick',nick),('age',age),('goal',goal),('bio',bio),('interests',interests)])
        founder=old['founder']
        if founder is None:
            c.execute("UPDATE counters SET value=value+1 WHERE name='founder'"); founder=one(c,"SELECT value n FROM counters WHERE name='founder'")['n']; event(c,u['id'],'profile_complete'); xp(c,u['id'],'profile','once',100)
        c.execute('UPDATE users SET nick=?,age=?,goal=?,bio=?,interests=?,public=?,approved=?,founder=? WHERE id=?',(nick,age,goal,bio,interests,int(public),0 if changed else old['approved'],founder,u['id']))
    return {'ok':True}
@app.post('/api/photo')
def upload(b:dict,u=Depends(ready)):
    try:
        raw=base64.b64decode(b['data'],validate=True)
        if len(raw)>3_000_000: raise ValueError()
        im=Image.open(io.BytesIO(raw)); assert im.width*im.height<=12_000_000 and im.format in ('JPEG','PNG','WEBP'); im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((720,720)); out=io.BytesIO(); im.save(out,'JPEG',quality=84)
    except Exception: err('Фото JPG/PNG/WebP до 3 МБ и 12 Мп')
    with db(True) as c: c.execute('UPDATE users SET photo=?,approved=0 WHERE id=?',(out.getvalue(),u['id']))
    return {'ok':True}
@app.get('/api/photo/{target}')
def photo(target:int,u=Depends(auth)):
    with db() as c:
        p=one(c,'SELECT * FROM users WHERE id=?',(target,)) if u['tg'] in OWNER_IDS or (DEMO and u['tg']==1) else visible(c,u['id'],target)
        if not p or not p['photo']: err('Нет фото',404)
        return Response(p['photo'],media_type='image/jpeg')
@app.get('/api/qr')
def qr(u=Depends(ready)):
    im=qrcode.make(linkurl('i_'+u['code'])); out=io.BytesIO(); im.save(out,format='PNG'); return Response(out.getvalue(),media_type='image/png')
@app.get('/api/people')
def people(goal:str='all',u=Depends(ready)):
    with db() as c:
        rows=c.execute("SELECT * FROM users WHERE id<>? AND public=1 AND approved=1 AND banned=0 AND (?='all' OR goal=? OR goal='all') ORDER BY id DESC LIMIT 100",(u['id'],goal,goal))
        return [profile(c,p) for p in rows if not blocked(c,u['id'],p['id'])][:50]
@app.get('/api/person/{code}')
def person(code:str,u=Depends(ready)):
    with db() as c:
        p=one(c,'SELECT id FROM users WHERE code=?',(code,));
        if not p: err('Профиль не найден',404)
        return profile(c,visible(c,u['id'],p['id']))
KINDS={'signal','lost','found','gaming','friends','news','talk','moment'}
@app.get('/api/posts')
def posts(kind:str='all',u=Depends(ready)):
    with db() as c:
        rows=allrows(c,"SELECT p.*,u.nick FROM posts p JOIN users u ON u.id=p.uid WHERE u.banned=0 AND (p.state='approved' OR p.uid=?) AND (?='all' OR p.kind=?) AND p.created>? ORDER BY p.created DESC LIMIT 100",(u['id'],kind,kind,now()-30*86400))
        out=[]
        for p in rows:
            if blocked(c,u['id'],p['uid']): continue
            mine=p['uid']==u['id']; p['mine']=mine
            p['likes']=one(c,'SELECT COUNT(*) n FROM post_votes WHERE pid=?',(p['id'],))['n']
            p['liked']=bool(one(c,'SELECT 1 FROM post_votes WHERE pid=? AND uid=?',(p['id'],u['id'])))
            if p['anonymous'] and not mine: p['uid']=None; p['nick']='Анонимно'
            out.append(p)
        return out
@app.post('/api/posts')
def create_post(b:dict,u=Depends(ready)):
    kind=b.get('kind'); title=txt(b.get('title'),80,3); body=txt(b.get('body'),700,5); area=txt(b.get('area',''),60,0)
    if kind not in KINDS: err('Категория')
    isadmin=u['tg'] in OWNER_IDS or (DEMO and u['tg']==1)
    if kind=='news' and not isadmin: err('Новости публикует редактор',403)
    if kind=='news' and not re.search(r'https://[^\s]+',body): err('Укажите ссылку на источник в тексте')
    with db(True) as c:
        if one(c,'SELECT COUNT(*) n FROM posts WHERE uid=? AND created>?',(u['id'],now()-86400))['n']>=5: err('Лимит 5 публикаций в сутки',429)
        c.execute('INSERT INTO posts(uid,kind,title,body,area,anonymous,state,created) VALUES(?,?,?,?,?,?,?,?)',(u['id'],kind,title,body,area,int(kind=='signal' or b.get('anonymous') is True),'pending',now())); event(c,u['id'],'post_created')
    return {'ok':True}
@app.post('/api/posts/{pid}/close')
def close_post(pid:int,u=Depends(ready)):
    with db(True) as c:
        if not one(c,'SELECT 1 FROM posts WHERE id=? AND uid=?',(pid,u['id'])): err('Нет доступа',404)
        c.execute('UPDATE posts SET closed=1 WHERE id=?',(pid,))
    return {'ok':True}
@app.post('/api/posts/{pid}/share')
def post_share(pid:int,u=Depends(ready)):
    with db() as c:
        p=one(c,"SELECT p.* FROM posts p JOIN users u ON u.id=p.uid WHERE p.id=? AND p.state='approved' AND p.closed=0 AND u.banned=0",(pid,))
        if not p or p['created']<now()-30*86400 or blocked(c,u['id'],p['uid']): err('Публикация недоступна',404)
    return {'url':linkurl(f'p_{u["code"]}_{pid}')}
def connect(c,a,b,note):
    if a==b or blocked(c,a,b): err('Контакт недоступен',404)
    pair=sorted([a,b]); existing=one(c,'SELECT * FROM links WHERE a=? AND b=?',pair)
    if existing: return existing['id']
    if one(c,'SELECT COUNT(*) n FROM links WHERE sender=? AND created>?',(a,now()-86400))['n']>=10: err('Лимит 10 запросов в сутки',429)
    return c.execute('INSERT INTO links(a,b,sender,created,note) VALUES(?,?,?,?,?)',(*pair,a,now(),note)).lastrowid
@app.post('/api/contact')
def contact(b:dict,u=Depends(ready)):
    with db(True) as c:
        target=num(b.get('target')); visible(c,u['id'],target); lid=connect(c,u['id'],target,txt(b.get('note','Привет!'),300)); return {'id':lid}
@app.post('/api/posts/{pid}/reply')
def reply(pid:int,b:dict,u=Depends(ready)):
    with db(True) as c:
        p=one(c,"SELECT p.* FROM posts p JOIN users u ON u.id=p.uid WHERE p.id=? AND p.state='approved' AND p.closed=0 AND u.banned=0",(pid,))
        if not p or p['kind']=='news' or p['created']<now()-30*86400: err('Отклик недоступен',404)
        lid=connect(c,u['id'],p['uid'],txt(b.get('note'),300)); return {'id':lid}
@app.post('/api/like/{target}')
def like(target:int,u=Depends(ready)):
    with db(True) as c:
        p=visible(c,u['id'],target)
        if target==u['id'] or not u['public'] or not u['approved'] or u['goal'] not in ('all','dating') or p['goal'] not in ('all','dating'): err('Лайки доступны участникам знакомств с одобренным открытым профилем')
        if one(c,'SELECT COUNT(*) n FROM likes WHERE src=? AND created>?',(u['id'],now()-86400))['n']>=50: err('Лимит 50 лайков в сутки',429)
        c.execute('INSERT OR IGNORE INTO likes VALUES(?,?,?)',(u['id'],target,now())); mutual=bool(one(c,'SELECT 1 FROM likes WHERE src=? AND dst=?',(target,u['id'])))
        if mutual:
            lid=connect(c,u['id'],target,'Взаимная симпатия'); c.execute("UPDATE links SET state='accepted' WHERE id=? AND state='pending'",(lid,))
        return {'mutual':mutual}
@app.get('/api/inbox')
def inbox(u=Depends(ready)):
    with db() as c:
        rows=allrows(c,"SELECT l.*,p.nick,p.banned, p.id peer FROM links l JOIN users p ON p.id=CASE WHEN l.a=? THEN l.b ELSE l.a END WHERE (l.a=? OR l.b=?) ORDER BY l.created DESC LIMIT 100",(u['id'],u['id'],u['id']))
        return [{'id':r['id'],'state':r['state'],'outgoing':r['sender']==u['id'],'note':r['note'],'peer':r['peer'] if r['state']=='accepted' or r['sender']!=u['id'] else None,'nick':r['nick'] if r['state']=='accepted' or r['sender']!=u['id'] else 'Получатель'} for r in rows if not r['banned'] and not blocked(c,u['id'],r['peer'])]
@app.post('/api/inbox/{lid}/decision')
def decision(lid:int,b:dict,u=Depends(ready)):
    with db(True) as c:
        l=one(c,'SELECT * FROM links WHERE id=? AND (a=? OR b=?)',(lid,u['id'],u['id']))
        if not l or l['sender']==u['id'] or l['state']!='pending': err('Запрос недоступен',404)
        peer=l['a'] if l['b']==u['id'] else l['b'];
        if blocked(c,u['id'],peer) or one(c,'SELECT banned FROM users WHERE id=?',(peer,))['banned']: err('Контакт недоступен',404)
        accept=b.get('accept') is True; c.execute('UPDATE links SET state=? WHERE id=?',('accepted' if accept else 'declined',lid))
        if accept:
            for i in [u['id'],peer]:
                if one(c,"SELECT COUNT(*) n FROM xp WHERE uid=? AND event='contact' AND created>?",(i,now()-86400))['n']<5: xp(c,i,'contact',lid,25)
    return {'ok':True}
def accepted(c,lid,u):
    l=one(c,"SELECT * FROM links WHERE id=? AND (a=? OR b=?) AND state='accepted'",(lid,u,u));
    if not l: err('Чат недоступен',404)
    peer=l['a'] if l['b']==u else l['b']
    if blocked(c,u,peer) or one(c,'SELECT banned FROM users WHERE id=?',(peer,))['banned']: err('Чат недоступен',404)
    return l
@app.get('/api/chat/{lid}')
def chat(lid:int,u=Depends(ready)):
    with db() as c:
        accepted(c,lid,u['id']); return allrows(c,'SELECT id,uid,body,created FROM (SELECT * FROM messages WHERE link=? ORDER BY id DESC LIMIT 100) ORDER BY id',(lid,))
@app.post('/api/chat/{lid}')
def message(lid:int,b:dict,u=Depends(ready)):
    with db(True) as c:
        accepted(c,lid,u['id']); text=txt(b.get('body'),600)
        if one(c,'SELECT COUNT(*) n FROM messages WHERE uid=? AND created>?',(u['id'],now()-60))['n']>=10: err('Лимит сообщений',429)
        c.execute('INSERT INTO messages(link,uid,body,created) VALUES(?,?,?,?)',(lid,u['id'],text,now()))
    return {'ok':True}
@app.post('/api/block/{target}')
def block(target:int,u=Depends(ready)):
    if target==u['id']: err('Нельзя блокировать себя')
    with db(True) as c:
        if not one(c,'SELECT 1 FROM users WHERE id=?',(target,)): err('Нет пользователя',404)
        c.execute('INSERT OR IGNORE INTO blocks VALUES(?,?)',(u['id'],target)); c.execute('DELETE FROM likes WHERE (src=? AND dst=?) OR (src=? AND dst=?)',(u['id'],target,target,u['id']))
        c.execute('DELETE FROM location_grants WHERE (owner=? AND viewer=?) OR (owner=? AND viewer=?)',(u['id'],target,target,u['id']))
    return {'ok':True}
@app.post('/api/report')
def report(b:dict,u=Depends(ready)):
    kind=b.get('kind'); target=num(b.get('target')); reason=txt(b.get('reason'),300,3)
    table={'post':'posts','user':'users','chat':'links'}.get(kind)
    if not table: err('Категория жалобы')
    with db(True) as c:
        if kind=='chat':
            if not one(c,'SELECT 1 FROM links WHERE id=? AND (a=? OR b=?)',(target,u['id'],u['id'])): err('Не найдено',404)
        elif kind=='user': visible(c,u['id'],target)
        else:
            p=one(c,"SELECT * FROM posts WHERE id=? AND state='approved'",(target,))
            if not p or blocked(c,u['id'],p['uid']): err('Не найдено',404)
        if one(c,'SELECT COUNT(*) n FROM reports WHERE uid=? AND created>?',(u['id'],now()-86400))['n']>=10: err('Лимит жалоб',429)
        c.execute('INSERT INTO reports(uid,kind,target,reason,created) VALUES(?,?,?,?,?)',(u['id'],kind,target,reason,now()))
    return {'ok':True}
@app.get('/api/top')
def top(u=Depends(ready)):
    with db() as c:
        result={}
        for label,table,key in [('likes','likes','dst'),('activity','xp','uid')]:
            agg='COUNT(*)' if label=='likes' else 'SUM(x.amount)'
            rows=allrows(c,f'SELECT u.id,u.nick,{agg} score FROM users u JOIN {table} x ON x.{key}=u.id WHERE u.public=1 AND u.approved=1 AND u.banned=0 AND x.created>=? GROUP BY u.id ORDER BY score DESC,u.id ASC LIMIT 100',(week(),)); result[label]=[r for r in rows if not blocked(c,u['id'],r['id'])][:50]
        return result
@app.get('/api/admin')
def moderation(u=Depends(admin)):
    with db() as c:
        return {'profiles':allrows(c,'SELECT id,nick,age,bio,interests,goal,photo IS NOT NULL photo FROM users WHERE nick IS NOT NULL AND approved=0 AND banned=0 LIMIT 100'),'posts':allrows(c,"SELECT p.*,u.nick FROM posts p JOIN users u ON u.id=p.uid WHERE state='pending' LIMIT 100"),'reports':allrows(c,"SELECT * FROM reports WHERE state='open' LIMIT 100"),'metrics':{'registered':one(c,'SELECT COUNT(*) n FROM users')['n'],'profiles':one(c,'SELECT COUNT(*) n FROM users WHERE nick IS NOT NULL')['n'],'active_24h':one(c,'SELECT COUNT(*) n FROM users WHERE last_seen>? AND nick IS NOT NULL',(now()-86400,))['n'],'approved_posts':one(c,"SELECT COUNT(*) n FROM posts WHERE state='approved'")['n']}}
@app.post('/api/admin/action')
def mod(b:dict,u=Depends(admin)):
    action=b.get('action'); target=num(b.get('target'))
    with db(True) as c:
        if action in ('approve_profile','ban','unban','hide_profile'):
            if action=='ban' and target==u['id']: err('Нельзя заблокировать себя')
            c.execute({'approve_profile':'UPDATE users SET approved=1 WHERE id=?','hide_profile':'UPDATE users SET approved=0,public=0 WHERE id=?','ban':'UPDATE users SET banned=1 WHERE id=?','unban':'UPDATE users SET banned=0 WHERE id=?'}[action],(target,))
        elif action in ('approve_post','reject_post'):
            c.execute('UPDATE posts SET state=? WHERE id=?',('approved' if action=='approve_post' else 'rejected',target))
        elif action in ('approve_comment','hide_comment'): c.execute('UPDATE post_comments SET state=? WHERE id=?',('approved' if action=='approve_comment' else 'rejected',target))
        elif action=='hide_live': c.execute("UPDATE live_messages SET deleted=1,body='' WHERE id=?",(target,))
        elif action=='close_report': c.execute("UPDATE reports SET state='closed' WHERE id=?",(target,))
        else: err('Неизвестное действие')
        event(c,u['id'],f'mod_{action}_{target}')
    return {'ok':True}
@app.delete('/api/account')
def delete(u=Depends(auth)):
    with db(True) as c: c.execute('DELETE FROM users WHERE id=?',(u['id'],))
    return {'ok':True}

@app.post('/api/logout')
def logout(request:Request,u=Depends(auth)):
    token=request.headers['authorization'].removeprefix('Bearer ')
    with db(True) as c: c.execute('DELETE FROM sessions WHERE token=?',(hashlib.sha256(token.encode()).hexdigest(),))
    return {'ok':True}
@app.get('/api/admin/report/{rid}')
def review_report(rid:int,u=Depends(admin)):
    with db(True) as c:
        r=one(c,"SELECT * FROM reports WHERE id=? AND state='open'",(rid,))
        if not r: err('Жалоба не найдена',404)
        if r['kind']=='post': target=one(c,'SELECT * FROM posts WHERE id=?',(r['target'],))
        elif r['kind']=='user': target=one(c,'SELECT id,nick,age,bio,interests,banned FROM users WHERE id=?',(r['target'],))
        elif r['kind']=='live': target=one(c,'SELECT * FROM live_messages WHERE id=?',(r['target'],))
        else: target=one(c,'SELECT * FROM links WHERE id=?',(r['target'],))
        data={'report':dict(r),'target':dict(target) if target else None}
        if r['kind']=='chat' and target: data['messages']=allrows(c,'SELECT uid,body,created FROM messages WHERE link=? ORDER BY id DESC LIMIT 50',(r['target'],))
        event(c,u['id'],f'review_report_{rid}')
        return data

@app.get('/api/posts/{pid}')
def get_post(pid:int,u=Depends(ready)):
    with db() as c:
        p=one(c,"SELECT p.*,u.nick FROM posts p JOIN users u ON u.id=p.uid WHERE p.id=? AND p.state='approved' AND u.banned=0 AND p.created>?",(pid,now()-30*86400))
        if not p or blocked(c,u['id'],p['uid']): err('Публикация недоступна или срок истёк',404)
        p=dict(p);p['mine']=p['uid']==u['id']
        if p['anonymous'] and not p['mine']: p['uid']=None;p['nick']='Анонимно'
        p['likes']=one(c,'SELECT COUNT(*) n FROM post_votes WHERE pid=?',(pid,))['n']
        p['liked']=bool(one(c,'SELECT 1 FROM post_votes WHERE pid=? AND uid=?',(pid,u['id'])))
        return p

from social import register as register_social
register_social(app, globals())
