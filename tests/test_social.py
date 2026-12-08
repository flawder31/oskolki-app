import os
import tempfile
import itertools
import sqlite3
from pathlib import Path
os.environ.setdefault('DEMO','1')
os.environ.pop('BOT_TOKEN',None)
os.environ.setdefault('DB_PATH',tempfile.mkdtemp()+'/test.db')
from fastapi.testclient import TestClient
from app import app, db, now, ROOT
from social import migrate

c=TestClient(app)
ids=itertools.count(2000)
def user(approved=True,**changes):
    i=next(ids)
    token=c.post('/api/login',json={'adult':True,'agree':True,'demo_id':i}).json()['token']
    h={'Authorization':'Bearer '+token}
    body=dict(nick=f'person{i}',age=25,goal='dating',public=True,interests='Кино, кофе',bio='Люблю прогулки и музыку')|changes
    assert c.post('/api/profile',headers=h,json=body).status_code==200
    me=c.get('/api/me',headers=h).json()
    if approved:
        with db(True) as conn:conn.execute('UPDATE users SET approved=1 WHERE id=?',(me['id'],))
    return h,me['id']
def pair(a,b):
    with db(True) as conn:conn.execute("INSERT INTO links(a,b,sender,state,created) VALUES(?,?,?,'accepted',?)",(*sorted((a,b)),a,now()))
def settings(h,**changes):
    d=dict(enabled=True,gender='woman',seeking='any',age_min=18,age_max=50,pace='chat',activity='coffee',availability='evening')|changes
    r=c.post('/api/dating/settings',headers=h,json=d)
    assert r.status_code==200,r.text

def test_location_grants_expiry_and_revocation():
    ha,a=user();hb,b=user();hc,third=user();pair(a,b)
    payload=dict(lat=51.30512345,lon=37.85123456,viewers=[b],minutes=15,consent=True)
    assert c.post('/api/map/share',headers=ha,json=payload|{'viewers':[third]}).status_code==403
    assert c.post('/api/map/share',headers=ha,json=payload|{'consent':False}).status_code==400
    assert c.post('/api/map/share',headers=ha,json=payload|{'lat':False}).status_code==400
    assert c.post('/api/map/share',headers=ha,json=payload|{'lat':90}).status_code==400
    assert c.post('/api/map/share',headers=ha,json=payload).status_code==200
    points=c.get('/api/map',headers=hb).json()['points'];assert len(points)==1
    assert points[0]['lat']==51.305 and points[0]['lon']==37.851
    assert c.get('/api/map',headers=hc).json()['points']==[]
    with db(True) as conn:conn.execute('UPDATE location_points SET expires=? WHERE uid=?',(now()-1,a))
    assert c.get('/api/map',headers=hb).json()['points']==[]
    assert c.get('/api/map',headers=ha).json()['viewers']==[]
    c.post('/api/map/share',headers=ha,json=payload)
    assert c.delete('/api/map/share',headers=ha).status_code==200
    assert not c.get('/api/map',headers=hb).json()['points']
    c.post('/api/map/share',headers=ha,json=payload)
    c.post(f'/api/block/{a}',headers=hb,json={})
    assert not c.get('/api/map',headers=hb).json()['points']
    assert c.get('/api/map',headers=ha).json()['viewers']==[]
    assert c.post('/api/map/share',headers=ha,json=payload).status_code==403

def test_dating_mutual_preferences_match_and_pass():
    ha,a=user();hb,b=user();hc,third=user(age=55)
    settings(ha,gender='woman',seeking='man',age_max=35)
    settings(hb,gender='man',seeking='woman')
    settings(hc,gender='man')
    found=c.get('/api/dating',headers=ha).json()['people']
    assert b in [p['id'] for p in found] and third not in [p['id'] for p in found]
    assert 'Общее: кино, кофе' in next(p for p in found if p['id']==b)['reasons']
    assert c.post(f'/api/dating/{b}/decision',headers=ha,json={'choice':'like'}).json()['mutual'] is False
    result=c.post(f'/api/dating/{a}/decision',headers=hb,json={'choice':'like'}).json()
    assert result['mutual'] and result['chat_id']
    assert c.get('/api/chat/'+str(result['chat_id']),headers=ha).status_code==200
    assert c.get('/api/chat/'+str(result['chat_id']),headers=hc).status_code==404
    assert c.post(f'/api/dating/{a}/decision',headers=hb,json={'choice':'like'}).json()['chat_id']==result['chat_id']
    c.post(f'/api/block/{b}',headers=ha,json={})
    assert c.post(f'/api/dating/{a}/decision',headers=hb,json={'choice':'like'}).status_code==404
    hd,d=user();he,e=user();settings(hd);settings(he)
    assert c.post(f'/api/dating/{e}/decision',headers=hd,json={'choice':'pass'}).status_code==200
    assert e not in [p['id'] for p in c.get('/api/dating',headers=hd).json()['people']]
    settings(he,enabled=False)
    assert c.post(f'/api/dating/{e}/decision',headers=hd,json={'choice':'like'}).status_code==404

def test_dating_opt_in_and_declined_contact():
    ha,a=user(approved=False);hb,b=user();settings(hb)
    assert c.post('/api/dating/settings',headers=ha,json={'enabled':True}).status_code==403
    assert a not in [p['id'] for p in c.get('/api/dating',headers=hb).json()['people']]
    hc,third=user();settings(hc)
    with db(True) as conn:conn.execute("INSERT INTO links(a,b,sender,state,created) VALUES(?,?,?,'declined',?)",(*sorted((b,third)),b,now()))
    assert c.post(f'/api/dating/{third}/decision',headers=hb,json={'choice':'like'}).status_code==404

def test_live_moderation_rate_limits_and_privacy():
    ha,a=user();hb,b=user();hp,p=user(approved=False)
    assert c.get('/api/live').status_code==401
    assert c.post('/api/live',headers=hp,json={'body':'Привет'}).status_code==403
    mid=c.post('/api/live',headers=ha,json={'body':'<script>test</script>'}).json()['id']
    data=c.get('/api/live',headers=hb).json();assert mid in [m['id'] for m in data['messages']]
    assert data['group_url']=='https://t.me/+4aF0eaR8oSo1YmRi'
    assert c.delete(f'/api/live/{mid}',headers=hb).status_code==404
    assert c.post(f'/api/live/{mid}/report',headers=hb,json={'reason':'Проверка жалобы'}).status_code==200
    assert c.delete(f'/api/live/{mid}',headers=ha).status_code==200
    assert mid not in [m['id'] for m in c.get('/api/live',headers=hb).json()['messages']]
    for _ in range(4):assert c.post('/api/live',headers=ha,json={'body':'Привет'}).status_code==200
    assert c.post('/api/live',headers=ha,json={'body':'Привет'}).status_code==429
    c.post(f'/api/block/{a}',headers=hb,json={})
    assert a not in [m['uid'] for m in c.get('/api/live',headers=hb).json()['messages']]
    assert c.get('/api/live?after=-1',headers=hb).status_code==400

def test_post_reactions_are_idempotent():
    ha,a=user();hb,b=user()
    c.post('/api/posts',headers=ha,json={'kind':'friends','title':'Кто гулять?','body':'Собираемся вечером у парка','area':'Центр'})
    # Other tests may create posts within the same second. Select our own pending post.
    post=next(p for p in c.get('/api/posts',headers=ha).json() if p['mine'] and p['title']=='Кто гулять?');pid=post['id']
    assert c.post(f'/api/posts/{pid}/vote',headers=hb,json={'liked':True}).status_code==404
    with db(True) as conn:conn.execute("UPDATE posts SET state='approved' WHERE id=?",(pid,))
    for _ in range(2):assert c.post(f'/api/posts/{pid}/vote',headers=hb,json={'liked':True}).json()['likes']==1
    assert c.get(f'/api/posts/{pid}',headers=hb).json()['liked'] is True
    assert c.post(f'/api/posts/{pid}/vote',headers=hb,json={'liked':False}).json()['likes']==0

def test_migration_backs_up_once(tmp_path):
    path=tmp_path/'legacy.db'
    with sqlite3.connect(path) as conn:
        conn.executescript((ROOT/'schema.sql').read_text())
        conn.execute("INSERT INTO users(tg,created,consent,code) VALUES(999,0,'test','test')")
    migrate(str(path),ROOT);migrate(str(path),ROOT)
    backups=list(tmp_path.glob('*.bak'));assert len(backups)==1
    with sqlite3.connect(backups[0]) as conn:
        assert conn.execute('SELECT tg FROM users').fetchone()[0]==999
        assert conn.execute("SELECT 1 FROM sqlite_master WHERE name='dating_settings'").fetchone() is None
