'use strict';
let socialTimer=null, cityMap=null, cityMarkers=null, socialEpoch=0, datingDeck=[];
function socialCleanup(){clearTimeout(socialTimer);socialTimer=null;socialEpoch++;if(cityMap){cityMap.remove();cityMap=null;cityMarkers=null}}
function livePinned(){return `<button class="live-pinned" data-action="go" data-arg="live"><span class="live-symbol">31</span><span><b>Осколки Live <i>ОБЩИЙ ЧАТ</i></b><small>Весь город в одном разговоре</small></span><span class="pin-label">⌑</span></button>`}
function pollSocial(fn,delay,epoch){socialTimer=setTimeout(async()=>{if(epoch!==socialEpoch)return;if(!document.hidden){try{await fn()}catch(e){const status=$('#social-status');if(status)status.textContent='Не удалось обновить. Повторим автоматически.'}}if(epoch===socialEpoch)pollSocial(fn,delay,epoch)},delay)}

async function renderCityMap(n){
  const data=await api('/map');if(n!==seq)return;
  show(header()+`<div class="screen-title"><div><span class="eyebrow">СТАРЫЙ ОСКОЛ</span><h1>Город на ладони</h1></div><span class="small-chip">${icon('map')} Карта</span></div><div class="map-frame"><div id="city-map" aria-label="Интерактивная карта Старого Оскола"></div><button class="map-reset" data-action="map-center" aria-label="Вернуться к городу">⌖</button><div id="map-error" class="map-error" hidden>Не удалось загрузить карту. Проверь интернет и попробуй снова.</div></div><div class="map-caption"><span><i class="legend-dot"></i> Друзья, которые поделились точкой</span><span>≈ 100 м</span></div><section class="location-panel"><div class="sectionhead"><h2>Кто рядом</h2>${button('Обновить','map-refresh','','text-button')}</div><div id="map-friends"></div><p id="social-status" class="muted"></p></section><details class="sharing-settings"><summary>Моё местоположение <span id="share-state"></span></summary><p>Покажи примерную точку выбранным друзьям. Никаких маршрутов и фонового слежения. Чтобы обновить точку, нажми кнопку ещё раз.</p><form id="locationForm" class="form"><fieldset><legend>Кому показать</legend>${data.friends.length?data.friends.map(p=>`<label class="check"><input type="checkbox" name="viewer" value="${p.id}" ${data.viewers.includes(p.id)?'checked':''}>${esc(p.nick)}</label>`).join(''):'<p class="muted">Сначала добавь контакт по взаимному согласию или познакомься через мэтч.</p>'}</fieldset><label>На сколько<select name="minutes"><option value="15">15 минут</option><option value="60" selected>1 час</option><option value="240">4 часа</option></select></label><label class="check"><input type="checkbox" name="consent" required>Разрешаю показать выбранным друзьям мою примерную точку до конца выбранного срока.</label><button class="green" ${data.friends.length?'':'disabled'}>Определить и показать</button></form><button class="stop-sharing" data-action="map-stop">Прекратить показ и удалить точку</button></details><p class="map-source">Картографическая основа OpenStreetMap. При просмотре карты загружаются изображения с сервера карт.</p>`,'map');
  const epoch=socialEpoch;
  cityMap=L.map('city-map',{zoomControl:false,minZoom:11,maxZoom:18,maxBounds:[[51.15,37.55],[51.45,38.15]],maxBoundsViscosity:.8}).setView([51.305,37.851],13);
  L.control.zoom({position:'topright'}).addTo(cityMap);
  const tiles=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>',referrerPolicy:'strict-origin-when-cross-origin'}).addTo(cityMap);
  tiles.on('tileerror',()=>{if(epoch===socialEpoch&&$('#map-error'))$('#map-error').hidden=false});
  tiles.on('tileload',()=>{if(epoch===socialEpoch&&$('#map-error'))$('#map-error').hidden=true});
  cityMarkers=L.layerGroup().addTo(cityMap);updateMapPoints(data);
  pollSocial(async()=>{const d=await api('/map');if(epoch===socialEpoch)updateMapPoints(d)},15000,epoch);
}
function updateMapPoints(data){
  if(!cityMarkers)return;cityMarkers.clearLayers();
  const points=[...data.points,...(data.mine?[{...data.mine,nick:'Ты',self:true}]:[])];
  for(const p of points){
    const marker=L.marker([p.lat,p.lon],{icon:L.divIcon({className:'friend-marker',html:`<span class="${p.self?'self':''}">${esc(p.nick.slice(0,2).toUpperCase())}</span>`,iconSize:[40,40],iconAnchor:[20,20]})}).addTo(cityMarkers);
    marker.bindPopup(`<b>${esc(p.nick)}</b><br>Обновлено ${date(p.updated)}<br>Примерная точка · до ${date(p.expires)}`);
    L.circle([p.lat,p.lon],{radius:100,color:p.self?'#ff2855':'#00d9a0',weight:1,fillOpacity:.08}).addTo(cityMarkers);
  }
  $('#map-friends').innerHTML=data.points.length?data.points.map(p=>`<button class="map-friend-row" data-action="map-friend" data-arg="${p.lat},${p.lon}"><span class="mini-avatar">${esc(p.nick.slice(0,2).toUpperCase())}</span><span><b>${esc(p.nick)}</b><small>${date(p.updated)} · точка по разрешению</small></span><span>↗</span></button>`).join(''):empty('Пока никто не поделился точкой. Здесь появятся только друзья, которые разрешили тебе видеть их местоположение.');
  $('#share-state').textContent=data.mine?'Включено до '+new Date(data.mine.expires*1000).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'}):'Выключено';
  $('#social-status').textContent='Точки обновляются каждые 15 секунд, пока открыт экран.';
}
function requestPosition(){return new Promise((resolve,reject)=>{
  const timeout=setTimeout(()=>reject(Error('Не удалось определить точку. Проверь разрешение геолокации.')),25000);
  const done=p=>{clearTimeout(timeout);p?resolve({lat:p.latitude,lon:p.longitude}):reject(Error('Доступ к местоположению не предоставлен'))};
  try{const lm=tg?.isVersionAtLeast?.('8.0')&&tg.LocationManager;if(lm){lm.init(()=>lm.getLocation(done));return}
  if(!navigator.geolocation){clearTimeout(timeout);reject(Error('Этот клиент не поддерживает геолокацию'));return}
  navigator.geolocation.getCurrentPosition(p=>done(p.coords),()=>done(null),{enableHighAccuracy:false,timeout:20000,maximumAge:60000});}catch(e){clearTimeout(timeout);reject(e)}
})}

const datingOptions={gender:{unspecified:'Не указывать',woman:'Женщина',man:'Мужчина',nonbinary:'Небинарный'},seeking:{any:'Все',woman:'Женщины',man:'Мужчины',nonbinary:'Небинарные люди'},pace:{chat:'Сначала пообщаться',meet:'Готов к встрече'},activity:{walk:'Прогулка',coffee:'Кофе',culture:'Кино / выставка',games:'Игры',sport:'Спорт'},availability:{morning:'Утро',day:'День',evening:'Вечер',weekend:'Выходные'}};
const datingSelect=(key,label,value)=>`<label>${label}<select name="${key}">${Object.entries(datingOptions[key]).map(([v,t])=>`<option value="${v}" ${v===value?'selected':''}>${t}</option>`).join('')}</select></label>`;
async function renderDatingSettings(n){
  const s=await api('/dating/settings');if(n!==seq)return;
  show(header()+`<div class="screen-title"><div><span class="eyebrow">ТВОЙ РИТМ</span><h1>Как знакомимся?</h1></div></div><p class="muted">Подбираем по общим интересам и тому, как вы хотите проводить время. Без оценки внешности и выдуманных процентов совместимости.</p><form id="datingSettingsForm" class="form card"><label class="check"><input type="checkbox" name="enabled" ${s.enabled?'checked':''}>Участвовать в подборе знакомств</label>${datingSelect('gender','Я',s.gender)}${datingSelect('seeking','Хочу знакомиться',s.seeking)}<div class="form-pair"><label>Возраст от<input name="age_min" type="number" min="18" max="100" value="${s.age_min}" required></label><label>До<input name="age_max" type="number" min="18" max="100" value="${s.age_max}" required></label></div>${datingSelect('pace','Комфортный темп',s.pace)}${datingSelect('activity','Хорошая первая встреча',s.activity)}${datingSelect('availability','Обычно свободен',s.availability)}<p class="muted">Возраст и предпочтения учитываются с обеих сторон. Интересы берём из профиля — перечисли их через запятую.</p><button class="primary">Сохранить подбор</button></form><div class="cta-row">${button('Моя анкета','go','edit')}${button('К знакомствам','go','dating')}</div>`,'dating');
}
async function renderDating(n){
  const data=await api('/dating');if(n!==seq)return;datingDeck=data.people;
  show(header()+`<div class="screen-title"><div><h1>Знакомства</h1><p class="screen-subtitle">Анкеты из твоего города</p></div><button class="iconbtn" aria-label="Настроить подбор" data-action="go" data-arg="dating-settings">${icon('settings')}</button></div><div class="dating-intro"><span class="small-chip">${icon('bolt')} По общим интересам</span><p>Подбор учитывает интересы и предпочтения.</p></div><div id="dating-card">${!data.eligible?`<section class="dating-empty"><div class="dating-orb">♡</div><h2>Включи знакомства</h2><p>Нужен открытый одобренный профиль с целью «Знакомства» или «Всё». Затем включи подбор и выбери свой ритм.</p><div class="cta-row">${button('Настроить подбор','go','dating-settings','primary')}${button('Моя анкета','go','edit')}</div></section>`:''}</div><details class="match-explainer"><summary>Почему именно эти люди?</summary><p>Сначала проверяем взаимные предпочтения. Затем учитываем общие интересы, время, темп общения и идею встречи. Каждая четвёртая карточка знакомит с новым кругом интересов. Симпатии открывают чат только при взаимности.</p></details><div class="cta-row">${button('Мэтчи и чаты','go','inbox','wide')}${button('Все люди города','go','people','wide')}</div>`,'dating');
  if(data.eligible)paintDatingCard();
}
function paintDatingCard(){
  const p=datingDeck[0];
  $('#dating-card').innerHTML=p?`<article class="dating-card"><div class="dating-photo">${p.photo?`<img data-api="/photo/${p.id}" alt="Фото ${esc(p.nick)}">`:`<div class="dating-monogram">${esc(p.nick.slice(0,2).toUpperCase())}</div>`}<div class="dating-person"><span class="dating-place">Старый Оскол</span><h2>${esc(p.nick)}, ${p.age}</h2></div></div><div class="dating-content"><p>${esc(p.bio||'Начните знакомство с простого приветствия.')}</p><div class="interest-tags">${p.interests.split(/[,;]+/).filter(Boolean).slice(0,6).map(t=>`<span>${esc(t.trim())}</span>`).join('')}</div><div class="match-reasons"><span>ТОЧКИ СОПРИКОСНОВЕНИЯ</span>${p.reasons.map(t=>`<p>✦ ${esc(t)}</p>`).join('')}</div><div class="date-idea">Первая встреча? <b>${esc(datingOptions.activity[p.activity])}</b></div></div><div class="dating-controls"><button data-action="dating-pass" data-arg="${p.id}" aria-label="Пропустить анкету">× <span>Пропустить</span></button><button class="dating-like" data-action="dating-like" data-arg="${p.id}">${icon('heart')}<span>Нравится</span></button></div><div class="dating-safety">${button('Пожаловаться','report','user:'+p.id,'text-button')}${button('Заблокировать','block',p.id,'text-button')}</div></article>`:empty('На сегодня анкеты закончились. Новые участники появятся здесь после одобрения. Можно изменить предпочтения или вернуться позже.');
  refreshImages();
}

async function renderLive(n){
  const data=await api('/live');if(n!==seq)return;
  show(header()+`<div class="screen-title"><div><span class="eyebrow">ГОРОДСКАЯ ГОСТИНАЯ</span><h1>Осколки Live</h1></div><span class="live-symbol small">31</span></div><div class="live-welcome"><b>Здесь встречается весь Оскол</b><p>Общий чат участников. Без спама и чужих личных данных. Сообщения хранятся 30 дней.</p>${data.group_url?`<a href="${esc(data.group_url)}" target="_blank" rel="noopener noreferrer" class="telegram-group-link">Беседа в Telegram ↗</a><small>Пока отдельная беседа: сообщения между ней и приложением не синхронизируются.</small>`:''}</div><div id="live-messages" class="live-messages" role="log" aria-label="Сообщения Осколки Live"></div><p id="social-status" class="muted"></p><form id="liveForm" class="live-compose"><label class="sr-only" for="live-text">Сообщение всему городу</label><textarea id="live-text" name="body" maxlength="600" placeholder="Напиши всему городу…" required ${data.can_send?'':'disabled'}></textarea><button class="green" aria-label="Отправить сообщение" ${data.can_send?'':'disabled'}>↑</button></form>${data.can_send?'':'<p class="notice">Читать можно уже сейчас. Писать — после одобрения профиля.</p>'}`,'inbox');
  paintLive(data);const epoch=socialEpoch;
  pollSocial(async()=>{const d=await api('/live');if(epoch===socialEpoch)paintLive(d)},5000,epoch);
}
function paintLive(data){
  const el=$('#live-messages');if(!el)return;const bottom=el.scrollHeight-el.scrollTop-el.clientHeight<70;
  const html=data.messages.map(m=>`<article class="live-message ${m.uid===me.id?'mine':''}"><span class="mini-avatar">${esc(m.nick.slice(0,1).toUpperCase())}</span><div class="live-message-content"><div class="live-byline"><b>${esc(m.nick)}</b><time>${new Date(m.created*1000).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'})}</time></div><p>${esc(m.body)}</p><details class="live-menu"><summary aria-label="Действия с сообщением">···</summary>${m.uid===me.id||me.admin?button('Удалить','live-delete',m.id,'text-button'):''}${m.uid!==me.id?button('Жалоба','live-report',m.id,'text-button')+button('Блокировать','block',m.uid,'text-button'):''}</details></div></article>`).join('')||'<div class="live-empty"><span>✦</span><h2>Разговор начинается с тебя</h2><p>Поздоровайся с городом или предложи тему.</p></div>';
  if(el.innerHTML!==html){el.innerHTML=html;if(bottom)el.scrollTop=el.scrollHeight}
  $('#social-status').textContent='Обновляется каждые 5 секунд · только пока открыт чат';
  const form=$('#liveForm');if(form){form.querySelector('textarea').disabled=!data.can_send;form.querySelector('button').disabled=!data.can_send}
}

async function socialAction(a,v,btn){
  switch(a){
    case'map-center':cityMap?.setView([51.305,37.851],13);return true;
    case'map-friend':cityMap?.setView(v.split(',').map(Number),16);return true;
    case'map-refresh':{const epoch=socialEpoch,d=await api('/map');if(epoch===socialEpoch)updateMapPoints(d);return true}
    case'map-stop':await api('/map/share','DELETE');await go('map');toast('Точка удалена. Никто её больше не видит.');return true;
    case'dating-like':case'dating-pass':{
      const result=await api('/dating/'+v+'/decision','POST',{choice:a==='dating-like'?'like':'pass'});
      datingDeck.shift();if(result.mutual){$('#dating-card').innerHTML=`<section class="match-success"><div>♡</div><span class="eyebrow">ЭТО ВЗАИМНО</span><h2>Вы нашли друг друга</h2><p>Начните с общей идеи для встречи. Чат уже открыт.</p>${button('Написать','chat',result.chat_id,'primary wide')}${button('Продолжить знакомства','go','dating','wide')}</section>`;tg?.HapticFeedback?.notificationOccurred('success')}else{paintDatingCard();if(a==='dating-like')toast('Симпатия отправлена. Ждём взаимности.')}return true;
    }
    case'live-delete':await api('/live/'+v,'DELETE');paintLive(await api('/live'));return true;
    case'live-report':promptForm('Жалоба на сообщение','liveReportForm',v,'Что нарушает правила?');return true;
    case'post-vote':{const d=await api('/posts/'+v+'/vote','POST',{liked:btn.getAttribute('aria-pressed')!=='true'});btn.setAttribute('aria-pressed',String(d.liked));btn.classList.toggle('is-liked',d.liked);btn.querySelector('span').textContent=d.likes;return true}
    default:return false;
  }
}
async function socialSubmit(f,d){
  switch(f.id){
    case'locationForm':{
      const viewers=new FormData(f).getAll('viewer').map(Number);if(!viewers.length)throw Error('Выбери, кому показать точку');
      const pos=await requestPosition();await api('/map/share','POST',{...pos,viewers,minutes:Number(d.minutes),consent:!!d.consent});await go('map');toast('Точка доступна только выбранным друзьям');return true;
    }
    case'datingSettingsForm':await api('/dating/settings','POST',{...d,enabled:!!d.enabled,age_min:Number(d.age_min),age_max:Number(d.age_max)});await go('dating');return true;
    case'liveForm':await api('/live','POST',{body:d.body});f.reset();paintLive(await api('/live'));return true;
    case'liveReportForm':await api('/live/'+f.dataset.arg+'/report','POST',{reason:d.text});await go('live');toast('Жалоба отправлена модератору');return true;
    default:return false;
  }
}
