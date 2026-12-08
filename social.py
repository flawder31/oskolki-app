"""City map sharing, explainable dating recommendations and the public room.

Registration receives existing auth/database helpers; no alternate authentication path.
"""
import math
import os
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from fastapi import Depends


def migrate(path, root):
    with closing(sqlite3.connect(path)) as source:
        if source.execute("SELECT 1 FROM sqlite_master WHERE name='feature_migrations'").fetchone():
            if source.execute('SELECT COALESCE(MAX(version),0) FROM feature_migrations').fetchone()[0]>=6:
                return
        # SQLite backup includes committed WAL data. Never copy a live .db file.
        if source.execute('SELECT COUNT(*) FROM users').fetchone()[0]:
            backup = Path(path).with_name(Path(path).name + f'.before-social-{time.time_ns()}.bak')
            with closing(sqlite3.connect(backup)) as target:
                source.backup(target)
        source.execute('PRAGMA foreign_keys=ON')
        source.executescript((root/'social_schema.sql').read_text(encoding='utf-8'))


def register(app, env):
    db, one, rows = (env[k] for k in ('db','one','allrows'))
    ready, err, now, txt, blocked = (env[k] for k in ('ready','err','now','txt','blocked'))
    migrate(env['DB'], env['ROOT'])

    def friends(c, a, b):
        return a != b and not blocked(c,a,b) and one(c,"SELECT 1 FROM links l JOIN users u ON u.id=? WHERE ((l.a=? AND l.b=?) OR (l.a=? AND l.b=?)) AND l.state='accepted' AND u.banned=0 AND u.approved=1",(b,a,b,b,a)) is not None

    def friend_list(c, uid):
        return rows(c,"SELECT u.id,u.nick FROM links l JOIN users u ON u.id=CASE WHEN l.a=? THEN l.b ELSE l.a END WHERE (l.a=? OR l.b=?) AND l.state='accepted' AND u.banned=0 AND u.approved=1 AND NOT EXISTS(SELECT 1 FROM blocks b WHERE (b.src=? AND b.dst=u.id) OR (b.dst=? AND b.src=u.id)) ORDER BY u.nick",(uid,uid,uid,uid,uid))

    @app.get('/api/map')
    def map_data(u=Depends(ready)):
        with db() as c:
            expired=one(c,'SELECT 1 FROM location_points WHERE expires<=? LIMIT 1',(now(),))
        if expired:
            with db(True) as c:
                c.execute('DELETE FROM location_grants WHERE owner IN (SELECT uid FROM location_points WHERE expires<=?)',(now(),))
                c.execute('DELETE FROM location_points WHERE expires<=?',(now(),))
        with db() as c:
            peers=friend_list(c,u['id'])
            peer_ids={p['id'] for p in peers}
            shared=[]
            if u['approved']:
                for p in rows(c,'SELECT p.*,u.nick FROM location_points p JOIN location_grants g ON g.owner=p.uid JOIN users u ON u.id=p.uid WHERE g.viewer=? AND p.expires>?',(u['id'],now())):
                    if p['uid'] in peer_ids: shared.append(p)
            mine=one(c,'SELECT * FROM location_points WHERE uid=?',(u['id'],))
            return {'friends':peers,'points':shared,'mine':dict(mine) if mine else None,'viewers':[r['viewer'] for r in rows(c,'SELECT viewer FROM location_grants WHERE owner=?',(u['id'],))]}

    @app.post('/api/map/share')
    def share_location(b:dict,u=Depends(ready)):
        if not u['approved']: err('Дождитесь одобрения профиля',403)
        lat,lon=b.get('lat'),b.get('lon')
        if any(type(x) not in (int,float) or not math.isfinite(x) for x in (lat,lon)): err('Некорректные координаты')
        if not (51.15<=lat<=51.45 and 37.55<=lon<=38.15): err('Показываем местоположение только в районе Старого Оскола')
        viewers=b.get('viewers'); duration=b.get('minutes',60)
        if not isinstance(viewers,list) or not 1<=len(viewers)<=100 or any(type(v) is not int or v<=0 for v in viewers): err('Выберите друзей')
        if type(duration) is not int or duration not in (15,60,240): err('Выберите срок показа')
        if b.get('consent') is not True: err('Подтвердите показ местоположения')
        with db(True) as c:
            if any(not friends(c,u['id'],v) for v in viewers): err('Доступ можно дать только подтверждённым контактам',403)
            # Approximate position only, no location history. ~70–110 m grid.
            c.execute('INSERT OR REPLACE INTO location_points VALUES(?,?,?,?,?)',(u['id'],round(lat,3),round(lon,3),now(),now()+duration*60))
            c.execute('DELETE FROM location_grants WHERE owner=?',(u['id'],))
            c.executemany('INSERT INTO location_grants VALUES(?,?)',[(u['id'],v) for v in set(viewers)])
        return {'ok':True}

    @app.delete('/api/map/share')
    def stop_location(u=Depends(ready)):
        with db(True) as c:
            c.execute('DELETE FROM location_grants WHERE owner=?',(u['id'],))
            c.execute('DELETE FROM location_points WHERE uid=?',(u['id'],))
        return {'ok':True}

    defaults={'enabled':0,'gender':'unspecified','seeking':'any','age_min':18,'age_max':100,'pace':'chat','activity':'walk','availability':'evening'}
    options={'gender':('unspecified','woman','man','nonbinary'),'seeking':('any','woman','man','nonbinary'),'pace':('chat','meet'),'activity':('walk','coffee','culture','games','sport'),'availability':('morning','day','evening','weekend')}

    def settings(c,uid):
        row=one(c,'SELECT * FROM dating_settings WHERE uid=?',(uid,))
        return dict(row) if row else dict(defaults,uid=uid)

    def eligible(user,s):
        return user['public'] and user['approved'] and not user['banned'] and user['goal'] in ('dating','all') and s['enabled']

    def compatible(a,sa,b,sb):
        return sa['age_min']<=b['age']<=sa['age_max'] and sb['age_min']<=a['age']<=sb['age_max'] and (sa['seeking']=='any' or sa['seeking']==sb['gender']) and (sb['seeking']=='any' or sb['seeking']==sa['gender'])

    def interests(user):
        return {v.strip().casefold() for v in re.split(r'[,;\n]+',user['interests']) if v.strip()}

    def pair_allowed(c,a,b,sa,sb):
        if a['id']==b['id'] or not eligible(a,sa) or not eligible(b,sb) or not compatible(a,sa,b,sb) or blocked(c,a['id'],b['id']): return False
        # A previous declined contact is never silently reopened by a match.
        return not one(c,"SELECT 1 FROM links WHERE a=? AND b=? AND state='declined'",tuple(sorted((a['id'],b['id']))))

    @app.get('/api/dating/settings')
    def dating_settings(u=Depends(ready)):
        with db() as c: return settings(c,u['id'])

    @app.post('/api/dating/settings')
    def save_dating(b:dict,u=Depends(ready)):
        vals={k:b.get(k,defaults[k]) for k in defaults}
        if type(vals['enabled']) is not bool: err('Укажите участие в знакомствах')
        if any(vals[k] not in choices for k,choices in options.items()): err('Проверьте параметры знакомств')
        if any(type(vals[k]) is not int for k in ('age_min','age_max')) or not 18<=vals['age_min']<=vals['age_max']<=100: err('Возрастной диапазон: 18–100')
        if vals['enabled'] and (not u['public'] or not u['approved'] or u['goal'] not in ('dating','all')): err('Для знакомств нужен одобренный открытый профиль с целью «Знакомства» или «Всё»',403)
        with db(True) as c:
            c.execute('INSERT OR REPLACE INTO dating_settings VALUES(?,?,?,?,?,?,?,?,?)',(u['id'],*(vals[k] for k in defaults)))
        return {'ok':True}

    @app.get('/api/dating')
    def recommendations(u=Depends(ready)):
        with db() as c:
            own=settings(c,u['id']); candidates=[]
            unavailable={r['peer'] for r in rows(c,'SELECT CASE WHEN src=? THEN dst ELSE src END peer FROM blocks WHERE src=? OR dst=?',(u['id'],u['id'],u['id']))}
            unavailable.update(r['peer'] for r in rows(c,"SELECT CASE WHEN a=? THEN b ELSE a END peer FROM links WHERE (a=? OR b=?) AND state IN ('declined','accepted')",(u['id'],u['id'],u['id'])))
            if eligible(u,own):
                for p in c.execute("SELECT u.id,u.nick,u.age,u.bio,u.interests,u.photo IS NOT NULL photo,s.enabled,s.gender,s.seeking,s.age_min,s.age_max,s.pace,s.activity,s.availability FROM users u JOIN dating_settings s ON s.uid=u.id WHERE s.enabled=1 AND u.public=1 AND u.approved=1 AND u.banned=0 AND u.goal IN ('all','dating') AND u.id<>? AND NOT EXISTS(SELECT 1 FROM dating_decisions d WHERE d.src=? AND d.dst=u.id AND (d.choice='like' OR d.created>?)) ORDER BY u.id LIMIT 1000",(u['id'],u['id'],now()-7*86400)):
                    other=p
                    if p['id'] in unavailable or not compatible(u,own,p,other): continue
                    common=sorted(interests(u)&interests(p));score=min(len(common),3)*12;reasons=[]
                    if common: reasons.append('Общее: '+', '.join(common[:3]))
                    for key,label,weight in [('activity','Одинаковая идея для встречи',22),('availability','Совпадает свободное время',18),('pace','Комфортен одинаковый темп',15)]:
                        if own[key]==other[key]: score+=weight;reasons.append(label)
                    # Daily rotation breaks ties without ranking attractiveness or popularity.
                    rotation=(p['id']*31+u['id']*17+now()//86400)%97
                    candidates.append(dict(id=p['id'],nick=p['nick'],age=p['age'],bio=p['bio'],interests=p['interests'],photo=bool(p['photo']),reasons=reasons or ['Другой круг интересов — новый разговор'],activity=other['activity'],score=score,rotation=rotation))
            candidates.sort(key=lambda p:(-p['score'],p['rotation']))
            # One exploration card in four, still obeying both users' hard preferences.
            chosen=[]
            while candidates and len(chosen)<20:
                chosen.append(candidates.pop(-1 if len(chosen)%4==3 else 0))
            for p in chosen: p.pop('score');p.pop('rotation')
            return {'enabled':bool(own['enabled']),'eligible':bool(eligible(u,own)),'people':chosen}

    @app.post('/api/dating/{target}/decision')
    def dating_decision(target:int,b:dict,u=Depends(ready)):
        choice=b.get('choice')
        note=txt(b.get('note',''),300,0)
        if choice not in ('like','pass'): err('Выберите действие')
        with db(True) as c:
            p=one(c,'SELECT * FROM users WHERE id=?',(target,))
            if not p or not pair_allowed(c,u,p,settings(c,u['id']),settings(c,target)): err('Анкета недоступна',404)
            previous=one(c,'SELECT * FROM dating_decisions WHERE src=? AND dst=?',(u['id'],target))
            if previous and previous['choice']=='like' and choice=='pass': err('Симпатия уже отправлена')
            if not previous or previous['choice']!=choice:
                if one(c,"SELECT COUNT(*) n FROM dating_decisions WHERE src=? AND created>?",(u['id'],now()-86400))['n']>=100: err('На сегодня достаточно новых знакомств',429)
                c.execute('INSERT OR REPLACE INTO dating_decisions VALUES(?,?,?,?)',(u['id'],target,choice,now()))
                if choice=='like' and note:c.execute('INSERT OR IGNORE INTO dating_notes VALUES(?,?,?,?)',(u['id'],target,note,now()))
            mutual=choice=='like' and bool(one(c,"SELECT 1 FROM dating_decisions WHERE src=? AND dst=? AND choice='like'",(target,u['id'])))
            lid=None
            if mutual:
                a,bid=sorted((u['id'],target))
                c.execute("INSERT OR IGNORE INTO links(a,b,sender,state,created,note) VALUES(?,?,?,'accepted',?,'Мэтч · общие интересы')",(a,bid,u['id'],now()))
                c.execute("UPDATE links SET state='accepted' WHERE a=? AND b=? AND state='pending'",(a,bid))
                lid=one(c,'SELECT id FROM links WHERE a=? AND b=?',(a,bid))['id']
                for n in rows(c,'SELECT * FROM dating_notes WHERE (src=? AND dst=?) OR (src=? AND dst=?)',(a,bid,bid,a)):
                    # A unique note is copied once when the pair first matches.
                    if not one(c,'SELECT 1 FROM messages WHERE link=? AND uid=? AND body=?',(lid,n['src'],n['body'])):
                        c.execute('INSERT INTO messages(link,uid,body,created) VALUES(?,?,?,?)',(lid,n['src'],n['body'],now()))
            return {'mutual':mutual,'chat_id':lid}

    @app.get('/api/live')
    def live(after:int=0,u=Depends(ready)):
        if after<0: err('Некорректный курсор')
        with db() as c:
            # Scan a bounded window, including hidden rows, to advance the cursor.
            if after:
                raw=rows(c,'SELECT m.*,u.nick,u.banned FROM live_messages m JOIN users u ON u.id=m.uid WHERE m.id>? AND m.created>? ORDER BY m.id LIMIT 100',(after,now()-30*86400))
            else:
                raw=list(reversed(rows(c,'SELECT m.*,u.nick,u.banned FROM live_messages m JOIN users u ON u.id=m.uid WHERE m.created>? ORDER BY m.id DESC LIMIT 100',(now()-30*86400,))))
            hidden={r['peer'] for r in rows(c,'SELECT CASE WHEN src=? THEN dst ELSE src END peer FROM blocks WHERE src=? OR dst=?',(u['id'],u['id'],u['id']))}
            data=[{k:r[k] for k in ('id','uid','nick','body','created')} for r in raw if not r['deleted'] and not r['banned'] and r['uid'] not in hidden]
            url=os.getenv('LIVE_GROUP_URL','https://t.me/+4aF0eaR8oSo1YmRi')
            return {'messages':data,'cursor':raw[-1]['id'] if raw else after,'can_send':bool(u['approved']),'group_url':url if re.fullmatch(r'https://t\.me/[A-Za-z0-9_+/-]+',url) else ''}

    @app.post('/api/live')
    def live_send(b:dict,u=Depends(ready)):
        if not u['approved']: err('Писать в Live можно после одобрения профиля',403)
        body=txt(b.get('body'),600)
        with db(True) as c:
            if one(c,'SELECT COUNT(*) n FROM live_messages WHERE uid=? AND created>?',(u['id'],now()-60))['n']>=5: err('Не больше 5 сообщений в минуту',429)
            c.execute('DELETE FROM live_messages WHERE created<?',(now()-30*86400,))
            mid=c.execute('INSERT INTO live_messages(uid,body,created) VALUES(?,?,?)',(u['id'],body,now())).lastrowid
        return {'id':mid}

    @app.delete('/api/live/{mid}')
    def live_delete(mid:int,u=Depends(ready)):
        with db(True) as c:
            isadmin=u['tg'] in env['OWNER_IDS'] or (env['DEMO'] and u['tg']==1)
            row=one(c,'SELECT * FROM live_messages WHERE id=?',(mid,))
            if not row or (row['uid']!=u['id'] and not isadmin): err('Нет доступа',404)
            c.execute("UPDATE live_messages SET deleted=1,body='' WHERE id=?",(mid,))
        return {'ok':True}

    @app.get('/api/pilot/profile')
    def pilot_profile(u=Depends(ready)):
        with db() as c:
            return {'created':u['created'],'days':max(1,(now()-u['created'])//86400+1),'posts':one(c,"SELECT COUNT(*) n FROM posts WHERE uid=? AND state='approved'",(u['id'],))['n']}

    def comment_post(c,pid,u):
        p=one(c,"SELECT p.* FROM posts p JOIN users u ON u.id=p.uid WHERE p.id=? AND p.state='approved' AND u.banned=0 AND p.created>?",(pid,now()-30*86400))
        if not p or blocked(c,u['id'],p['uid']):err('Пост недоступен',404)
        if p['kind']=='signal':err('В «Ищу тебя» ответы только приватные',403)
        return p

    @app.get('/api/posts/{pid}/comments')
    def comments(pid:int,u=Depends(ready)):
        with db() as c:
            comment_post(c,pid,u)
            return [r for r in rows(c,"SELECT m.id,m.uid,m.body,m.state,m.created,u.nick FROM post_comments m JOIN users u ON u.id=m.uid WHERE m.pid=? AND u.banned=0 AND (m.state='approved' OR m.uid=?) ORDER BY m.id DESC LIMIT 100",(pid,u['id'])) if not blocked(c,u['id'],r['uid'])]

    @app.post('/api/posts/{pid}/comments')
    def add_comment(pid:int,b:dict,u=Depends(ready)):
        text=txt(b.get('body'),600)
        if not u['approved']:err('Писать можно после одобрения профиля',403)
        with db(True) as c:
            p=comment_post(c,pid,u)
            if p['closed']:err('Пост закрыт')
            if one(c,'SELECT COUNT(*) n FROM post_comments WHERE uid=? AND created>?',(u['id'],now()-60))['n']>=5:err('Лимит: 5 ответов в минуту',429)
            c.execute('INSERT INTO post_comments(pid,uid,body,created) VALUES(?,?,?,?)',(pid,u['id'],text,now()))
        return {'ok':True}

    @app.get('/api/admin/comments')
    def pending_comments(u=Depends(env['admin'])):
        with db() as c:return rows(c,"SELECT m.*,u.nick FROM post_comments m JOIN users u ON u.id=m.uid WHERE m.state='pending' ORDER BY m.id LIMIT 100")

    @app.post('/api/live/{mid}/report')
    def live_report(mid:int,b:dict,u=Depends(ready)):
        reason=txt(b.get('reason'),300,3)
        with db(True) as c:
            row=one(c,'SELECT m.* FROM live_messages m JOIN users u ON u.id=m.uid WHERE m.id=? AND m.deleted=0 AND u.banned=0',(mid,))
            if not row or blocked(c,u['id'],row['uid']): err('Сообщение недоступно',404)
            if one(c,'SELECT COUNT(*) n FROM reports WHERE uid=? AND created>?',(u['id'],now()-86400))['n']>=10: err('Лимит жалоб',429)
            c.execute("INSERT INTO reports(uid,kind,target,reason,created) VALUES(?,'live',?,?,?)",(u['id'],mid,reason,now()))
        return {'ok':True}

    @app.post('/api/posts/{pid}/vote')
    def vote(pid:int,b:dict,u=Depends(ready)):
        if type(b.get('liked')) is not bool: err('Укажите реакцию')
        with db(True) as c:
            p=one(c,"SELECT p.* FROM posts p JOIN users u ON u.id=p.uid WHERE p.id=? AND p.state='approved' AND u.banned=0 AND p.created>?",(pid,now()-30*86400))
            if not p or blocked(c,u['id'],p['uid']): err('Публикация недоступна',404)
            if b['liked']: c.execute('INSERT OR IGNORE INTO post_votes VALUES(?,?,?)',(u['id'],pid,now()))
            else: c.execute('DELETE FROM post_votes WHERE uid=? AND pid=?',(u['id'],pid))
            return {'likes':one(c,'SELECT COUNT(*) n FROM post_votes WHERE pid=?',(pid,))['n'],'liked':b['liked']}
