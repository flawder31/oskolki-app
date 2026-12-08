"""Minimal long-polling bot: /start and /help. No broadcast or personal data store."""
import os,time,json,urllib.request,urllib.error
TOKEN=os.environ['BOT_TOKEN']; USERNAME=os.environ['BOT_USERNAME']; SHORT=os.getenv('APP_SHORT',''); CONTACT=os.environ['SUPPORT_CONTACT']; DOMAIN=os.environ['DOMAIN']
URL='https://'+DOMAIN
BASE='https://api.telegram.org/bot'+TOKEN+'/'
def call(method,body):
    req=urllib.request.Request(BASE+method,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=40) as res:
        d=json.load(res)
        if not d.get('ok'): raise RuntimeError('Telegram API error')
        return d['result']
if __name__=='__main__':
    offset=0
    while True:
        try:
            for upd in call('getUpdates',{'offset':offset,'timeout':25,'allowed_updates':['message']}):
                offset=upd['update_id']+1
                m=upd.get('message',{});chat=m.get('chat',{});text=m.get('text','');command=text.split(' ')[0].split('@')[0]
                if chat.get('type')!='private' or command not in ('/start','/help'): continue
                link='https://t.me/'+USERNAME+('/'+SHORT if SHORT else '')+'?startapp=home'
                call('sendMessage',{'chat_id':chat['id'],'text':'OSKOLKI APP — твой город, твои люди. Закрытая бета 18+. Поддержка: '+CONTACT,'reply_markup':{'inline_keyboard':[[{'text':'Открыть OSKOLKI','url':link}]]}})
        except Exception as e:
            print('Telegram polling failed:',type(e).__name__,flush=True);time.sleep(5)
