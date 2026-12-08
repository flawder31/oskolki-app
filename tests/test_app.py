import os, tempfile, time, hashlib,hmac,json
from urllib.parse import urlencode
os.environ['DEMO']='1';os.environ.pop('BOT_TOKEN',None);os.environ['DB_PATH']=tempfile.mkdtemp()+'/test.db'
from fastapi.testclient import TestClient
from app import app,db,verify_init,now
c=TestClient(app)
def login(i,start=''):
    r=c.post('/api/login',json={'adult':True,'agree':True,'demo_id':i,'start':start}); assert r.status_code==200,r.text
    return {'Authorization':'Bearer '+r.json()['token']}
def req(h,path,body=None,method=None):
    r=c.request(method or ('POST' if body is not None else 'GET'),'/api'+path,headers=h,json=body);assert r.status_code==200,(path,r.status_code,r.text);return r.json()
def setup(h,n):
    req(h,'/profile',{'nick':n,'age':20,'bio':'CS2','interests':'music','goal':'all','public':True});return req(h,'/me')
def test_flow():
    assert c.get('/api/me').status_code==401
    assert c.post('/api/login',json={'adult':False,'agree':True,'demo_id':1}).status_code==400
    a=login(1);m=setup(a,'founder31');b=login(2,'i_'+m['code']);n=setup(b,'player31');d=login(3);z=setup(d,'reader31')
    assert c.get('/api/admin',headers=b).status_code==403
    assert req(b,'/people')==[]
    for p in (m,n,z):req(a,'/admin/action',{'action':'approve_profile','target':p['id']})
    assert len(req(b,'/people'))==2
    assert c.get('/api/qr',headers=a).content.startswith(b'\x89PNG')
    req(a,'/posts',{'kind':'signal','title':'Случайная встреча','body':'Видел человека, хотел познакомиться','area':'Центр'})
    p=req(a,'/posts')[0];assert req(b,'/posts')==[]
    req(a,'/admin/action',{'action':'approve_post','target':p['id']});assert req(b,'/posts')[0]['uid'] is None
    assert req(b,'/posts/'+str(p['id'])+'/share',{})['url'].endswith('_'+str(p['id']))
    lid=req(b,'/posts/'+str(p['id'])+'/reply',{'note':'Кажется, это я'})['id']
    assert req(b,'/inbox')[0]['peer'] is None
    assert c.get('/api/chat/'+str(lid),headers=b).status_code==404
    req(a,'/inbox/'+str(lid)+'/decision',{'accept':True});req(b,'/chat/'+str(lid),{'body':'Привет'})
    assert req(a,'/chat/'+str(lid))[0]['body']=='Привет';assert c.get('/api/chat/'+str(lid),headers=d).status_code==404
    req(b,'/report',{'kind':'chat','target':lid,'reason':'Проверка жалобы'});rid=req(a,'/admin')['reports'][0]['id'];assert req(a,'/admin/report/'+str(rid))['messages']
    assert c.post('/api/report',headers=d,json={'kind':'chat','target':lid,'reason':'Проверка'}).status_code==404
    req(a,'/like/'+str(n['id']),{});assert req(b,'/like/'+str(m['id']),{})['mutual'];assert req(a,'/top')['likes']
    with db(True) as conn:conn.execute('UPDATE users SET created=? WHERE id=?',(now()-86401,n['id']))
    req(b,'/me');req(b,'/me');assert req(a,'/me')['referrals']==1
    req(b,'/block/'+str(m['id']),{});assert c.get('/api/chat/'+str(lid),headers=a).status_code==404
    req(b,'/account',method='DELETE');assert c.get('/api/me',headers=b).status_code==401
    req(a,'/logout',{});assert c.get('/api/me',headers=a).status_code==401

def test_hmac():
    token='123:fake';t=int(time.time());fields={'auth_date':str(t),'user':json.dumps({'id':123}), 'start_param':'r_abcdef012345'}
    key=hmac.new(b'WebAppData',token.encode(),hashlib.sha256).digest();fields['hash']=hmac.new(key,'\n'.join(f'{k}={v}' for k,v in sorted(fields.items())).encode(),hashlib.sha256).hexdigest();raw=urlencode(fields)
    assert verify_init(raw,token,t)==(123,'r_abcdef012345')
    import pytest
    from fastapi import HTTPException
    with pytest.raises(HTTPException):verify_init(raw.replace('123','124'),token,t)
    with pytest.raises(HTTPException):verify_init(raw,token,t+601)

def test_validation_and_privacy():
    a=login(1); b=login(101); m=setup(b,'quality101'); d=login(102); z=setup(d,'quality102')
    assert c.post('/api/profile',headers=d,json={'nick':'QUALITY101','age':20,'goal':'all','public':True}).status_code==409
    assert c.post('/api/profile',headers=d,json={'nick':'quality102','age':17,'goal':'all','public':True}).status_code==400
    assert c.get('/api/person/'+m['code'],headers=d).status_code==404
    assert c.post('/api/photo',headers=b,json={'data':'not base64'}).status_code==400
    for p in (m,z):req(a,'/admin/action',{'action':'approve_profile','target':p['id']})
    assert c.post('/api/posts',headers=b,json={'kind':'news','title':'Новость','body':'https://example.org'}).status_code==403
    assert c.post('/api/like/'+str(m['id']),headers=b,json={}).status_code==400
    req(b,'/like/'+str(z['id']),{});req(b,'/like/'+str(z['id']),{});assert req(d,'/me')['likes']==1
    lid=req(b,'/contact',{'target':z['id'],'note':'Привет'})['id']
    assert c.post('/api/inbox/'+str(lid)+'/decision',headers=b,json={'accept':True}).status_code==404
    req(d,'/inbox/'+str(lid)+'/decision',{'accept':True});assert req(b,'/me')['contacts']==1
    req(d,'/block/'+str(m['id']),{});assert req(b,'/me')['contacts']==0
    assert c.get('/api/person/'+m['code'],headers=d).status_code==404
    assert c.get('/api/chat/'+str(lid),headers=b).status_code==404

def test_post_lifecycle():
    a=login(1); b=login(103); m=setup(b,'quality103'); d=login(104);setup(d,'quality104')
    req(b,'/posts',{'kind':'lost','title':'Потерял ключи','body':'Чёрный брелок','area':'Центр'})
    p=next(p for p in req(b,'/posts') if p['mine'] and p['title']=='Потерял ключи'); path='/posts/'+str(p['id'])
    assert c.get('/api'+path,headers=d).status_code==404
    assert c.post('/api'+path+'/close',headers=d,json={}).status_code==404
    req(a,'/admin/action',{'action':'approve_post','target':p['id']});assert req(d,path)['title']=='Потерял ключи'
    req(b,path+'/close',{});assert c.post('/api'+path+'/reply',headers=d,json={'note':'Нашёл'}).status_code==404
    assert c.post('/api'+path+'/share',headers=d,json={}).status_code==404
