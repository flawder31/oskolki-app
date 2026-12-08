'use strict';
// Every deferred UI script must execute before the first render starts.
async function bootOskolki(){
  try{
    if(typeof startApp!=='function'||typeof socialCleanup!=='function'||typeof socialSubmit!=='function'||typeof baseGo!=='function')throw Error('UI dependency did not load');
    await startApp();window.OSKOLKITheme?.refresh();window.oskolkiStartup?.ready();
  }catch(error){console.error('OSKOLKI startup failed:',error);window.oskolkiStartup?.failed();}
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',bootOskolki,{once:true});
else bootOskolki();
