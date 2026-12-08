"""Local synthetic read load against one real Uvicorn worker; never production DB."""
import asyncio
import json
import os
import socket
import sqlite3
import sys
import tempfile
import threading
import time
from pathlib import Path
import httpx
import uvicorn

root=Path(__file__).resolve().parents[1]
temp=tempfile.TemporaryDirectory()
env=dict(os.environ,DEMO='1',DB_PATH=str(Path(temp.name)/'load.db'))
env.pop('BOT_TOKEN',None)
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
url=f'http://127.0.0.1:{port}'
os.environ.update(env)
os.environ.pop('BOT_TOKEN',None)
sys.path.insert(0,str(root))
from app import app
server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,access_log=False,log_level='error'))
thread=threading.Thread(target=server.run,daemon=True)
thread.start()
try:
    for _ in range(100):
        try:
            if httpx.get(url+'/health',timeout=1).status_code==200:break
        except httpx.HTTPError:pass
        time.sleep(.1)
    else:raise RuntimeError('Test server did not start')
    token=httpx.post(url+'/api/login',json={'adult':True,'agree':True,'demo_id':1}).json()['token']
    headers={'Authorization':'Bearer '+token}
    httpx.post(url+'/api/profile',headers=headers,json={'nick':'load_owner','age':24,'goal':'dating','public':True,'bio':'test','interests':'кино, кофе'})
    with sqlite3.connect(env['DB_PATH']) as db:
        db.execute('UPDATE users SET approved=1')
        for i in range(2,102):
            db.execute("INSERT INTO users(id,tg,nick,age,goal,public,approved,created,consent,code,interests) VALUES(?,?,?,24,'dating',1,1,?,'test',?,'кино, кофе')",(i,i,f'load_{i}',int(time.time()),f'load{i}'))
        for i in range(1,102):db.execute("INSERT INTO dating_settings(uid,enabled) VALUES(?,1)",(i,))
        for i in range(100):db.execute('INSERT INTO live_messages(uid,body,created) VALUES(?,?,?)',(i%100+1,'Тестовое сообщение',int(time.time())))
    db.close()
    async def bench(concurrency,path):
        times=[];statuses=[]
        async with httpx.AsyncClient(base_url=url,headers=headers,timeout=30,limits=httpx.Limits(max_connections=concurrency)) as client:
            async def worker():
                for _ in range(3):
                    start=time.perf_counter();r=await client.get(path);times.append((time.perf_counter()-start)*1000);statuses.append(r.status_code)
            await asyncio.gather(*(worker() for _ in range(concurrency)))
        times.sort()
        return dict(clients=concurrency,path=path,requests=len(times),p50_ms=round(times[len(times)//2],1),p95_ms=round(times[int(len(times)*.95)-1],1),errors=sum(s!=200 for s in statuses))
    results=[]
    for concurrency in (10,30,50):
        for path in ('/api/live','/api/map','/api/dating'):
            result=asyncio.run(bench(concurrency,path));results.append(result);print(json.dumps(result),flush=True)
    (root/'docs/social-load.json').write_text(json.dumps({'environment':'Local Windows, one Uvicorn worker, 101 synthetic users, 100 Live messages; not a VPS capacity guarantee','results':results},indent=2),encoding='utf-8')
finally:
    server.should_exit=True
    thread.join(timeout=10)
    if thread.is_alive():raise RuntimeError('Test server did not stop')
    temp.cleanup()
