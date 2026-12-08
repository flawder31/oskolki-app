/* One fixed crystal identity; old preferences no longer affect rendering. */
(function(){
 function apply(){document.documentElement.setAttribute('data-theme','oskolki');document.documentElement.style.colorScheme='dark';var meta=document.querySelector('meta[name="theme-color"]');if(meta)meta.setAttribute('content','#080A09');try{var tg=window.Telegram&&window.Telegram.WebApp;if(tg){tg.setHeaderColor('#080A09');tg.setBackgroundColor('#080A09');}}catch(e){}}
 window.OSKOLKITheme={refresh:apply};apply();
})();
