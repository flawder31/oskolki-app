/* GitHub Pages ONLY: isolated in-memory fixtures, injected by build_pages.py.
   This file is never loaded by the real FastAPI application. */
'use strict';
(()=>{
 const originalFetch=window.fetch.bind(window),now=Math.floor(Date.now()/1000),clone=x=>JSON.parse(JSON.stringify(x));
 const profile={id:1,nick:'demo_you',age:24,bio:'Это пример профиля. Можно изменить анкету и посмотреть, как она выглядит.',interests:'Музыка, кофе, прогулки',goal:'dating',public:true,approved:true,admin:false,photo:false,owner:false,founder:null,xp:0,likes:0,contacts:0,referrals:0,code:'preview00001',share:location.href,id_share:location.href};
 const settings={enabled:true,gender:'unspecified',seeking:'any',age_min:18,age_max:100,pace:'chat',activity:'walk',availability:'evening'};
 const people=[{id:2,nick:'demo_alina',age:23,bio:'Со мной стоит найти новый маршрут для прогулки и обменяться любимыми треками.',interests:'Музыка, прогулки, фото',photo:false,goal:'dating',reasons:['Общее: музыка, прогулки','Совпадает свободное время'],activity:'walk'},{id:3,nick:'demo_dan',age:25,bio:'Хороший вечер: кофе, настолки и разговор без спешки.',interests:'Кофе, настолки, кино',photo:false,goal:'dating',reasons:['Комфортен одинаковый темп','Другой круг интересов — новый разговор'],activity:'coffee'}];
 const posts=[{id:1,uid:2,nick:'demo_alina',kind:'friends',title:'Кто за прогулку без маршрута?',body:'Хочется выбраться из дома, взять кофе и познакомиться с людьми вне привычного круга. Какой маршрут предложишь?\n\nЭто вымышленный пост для демонстрации интерфейса.',area:'Старый Оскол',anonymous:false,created:now-1200,state:'approved',closed:false,mine:false,likes:0,liked:false},{id:2,uid:3,nick:'Анонимно',kind:'signal',title:'Обсудили музыку, но не обменялись контактами',body:'В очереди за кофе ты посоветовал альбом. Если узнал эту встречу — можно отправить приватный отклик.\n\nЭто пример, реального автора и встречи нет.',area:'Старый Оскол',anonymous:true,created:now-2400,state:'approved',closed:false,mine:false,likes:0,liked:false},{id:3,uid:3,nick:'demo_dan',kind:'talk',title:'Какой трек звучит как твой город?',body:'По одному треку с человека — соберём плейлист. Напиши свой вариант в ответах.\n\nОбсуждение показано для примера.',area:'Старый Оскол',anonymous:false,created:now-3600,state:'approved',closed:false,mine:false,likes:0,liked:false}];
 const comments={},messages={},decisions=new Set(),inbox=[];let serial=100;
 const response=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
 const fail=message=>response({detail:message},400);
 window.fetch=async(input,init={})=>{
  const url=new URL(typeof input==='string'?input:input.url,location.href);
  if(url.origin!==location.origin||!url.pathname.startsWith('/api/'))return originalFetch(input,init);
  const path=url.pathname.slice(4),method=init.method||'GET';let body={};try{body=init.body?JSON.parse(init.body):{}}catch{return fail('Некорректный запрос превью')}
  if(path==='/config')return response({demo:true,preview:true,policy:'preview-only',policy_url:'',contact:'',city:'Старый Оскол'});
  if(path==='/login')return response({token:'preview-memory-only',start:''});
  if(path==='/logout')return response({ok:true});
  if(path==='/account'&&method==='DELETE')return fail('Это превью. Для сброса всех изменений обнови страницу.');
  if(path==='/me')return response(profile);
  if(path==='/pilot/profile')return response({created:now,days:1,posts:posts.filter(p=>p.mine).length});
  if(path==='/profile'&&method==='POST'){Object.assign(profile,body);return response({ok:true})}
  if(path==='/photo')return fail('Загрузка личных фотографий отключена в публичном превью.');
  if(path==='/qr')return fail('Настоящий персональный QR будет доступен после подключения сервера.');
  if(path==='/posts'){
   if(method==='POST'){posts.unshift({id:++serial,uid:1,nick:profile.nick,kind:body.kind,title:body.title,body:body.body,area:body.area,anonymous:body.kind==='signal'||!!body.anonymous,created:Math.floor(Date.now()/1000),state:'pending',closed:false,mine:true,likes:0,liked:false});return response({ok:true})}
   const kind=url.searchParams.get('kind')||'all';return response(posts.filter(p=>kind==='all'||p.kind===kind));
  }
  let match=/^\/posts\/(\d+)(?:\/(vote|comments|share|close|reply))?$/.exec(path);
  if(match){const post=posts.find(p=>p.id===Number(match[1])),action=match[2];if(!post)return response({detail:'Пост не найден'},404);
   if(!action)return response(post);
   if(action==='vote'){post.likes+=Number(!!body.liked)-Number(!!post.liked);post.liked=!!body.liked;return response({liked:post.liked,likes:post.likes})}
   if(action==='share')return response({url:location.href});
   if(action==='close'){post.closed=true;return response({ok:true})}
   if(action==='comments'){const list=comments[post.id]||(comments[post.id]=[]);if(method==='POST'){list.push({id:++serial,uid:1,nick:profile.nick,body:body.body,state:'pending',created:Math.floor(Date.now()/1000)});return response({ok:true})}return response(list)}
   if(action==='reply'){inbox.push({id:++serial,state:'pending',outgoing:true,note:body.note,peer:null,nick:'Автор примера'});return response({id:serial})}
  }
  if(path==='/dating/settings'){if(method==='POST')Object.assign(settings,body);return response(method==='POST'?{ok:true}:settings)}
  if(path==='/dating')return response({enabled:!!settings.enabled,eligible:!!settings.enabled&&profile.public&&['all','dating'].includes(profile.goal),people:people.filter(p=>!decisions.has(p.id))});
  match=/^\/dating\/(\d+)\/decision$/.exec(path);
  if(match){const id=Number(match[1]),person=people.find(p=>p.id===id);if(!person)return fail('Анкета не найдена');decisions.add(id);if(body.choice!=='like')return response({mutual:false});
   // Explicitly illustrative mutual reply, not a real person's action.
   const lid=++serial;inbox.push({id:lid,state:'accepted',outgoing:true,note:'Пример взаимной симпатии · собеседник вымышленный',peer:id,nick:person.nick});messages[lid]=[{id:++serial,uid:id,body:'Это пример чата после взаимной симпатии. Сообщения здесь никому не отправляются.',created:now}];if(body.note)messages[lid].push({id:++serial,uid:1,body:body.note,created:now});profile.contacts++;return response({mutual:true,chat_id:lid});
  }
  if(path==='/inbox')return response(inbox);
  match=/^\/chat\/(\d+)$/.exec(path);
  if(match){const list=messages[match[1]]||(messages[match[1]]=[]);if(method==='POST'){list.push({id:++serial,uid:1,body:body.body,created:Math.floor(Date.now()/1000)});return response({ok:true})}return response(list)}
  if(path==='/live')return response({messages:[],cursor:0,can_send:false,group_url:'https://t.me/+4aF0eaR8oSo1YmRi'});
  if(path==='/people')return response(people);
  if(path==='/top')return response({likes:[],activity:[]});
  if(path==='/report')return fail('В превью жалобы не отправляются. После подключения сервера их получит модератор.');
  if(path.startsWith('/block/')){const id=Number(path.split('/').pop());decisions.add(id);for(let i=inbox.length-1;i>=0;i--)if(inbox[i].peer===id)inbox.splice(i,1);return response({ok:true})}
  return response({detail:'Для этой функции нужен подключённый сервер. Сейчас открыто превью.'},400);
 };
 document.addEventListener('DOMContentLoaded',()=>{
  const hint=document.createElement('aside');hint.className='pages-preview-label';hint.innerHTML='<b>Интерактивное превью · 18+</b><span>Все анкеты, посты и мэтчи — примеры. Изменения хранятся только в этой вкладке и исчезнут после обновления. Не вводи личные данные.</span>';
  document.body.prepend(hint);
  const style=document.createElement('style');style.textContent='.pages-preview-label{position:relative;max-width:560px;margin:12px auto 0;padding:14px 18px;background:#10231b;border:1px solid #335d47;border-radius:16px;color:#d3eadc;font:13px/1.6 Golos,system-ui,sans-serif}.pages-preview-label b{display:block;color:#9be9c2}.pages-preview-label span{display:block;margin-top:5px;font-size:12px}.banner{display:none!important}.qr{display:none}';document.head.appendChild(style);
 });
})();
