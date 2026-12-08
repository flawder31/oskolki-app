/* ES5 recovery: remains available if a newer script cannot parse. */
(function () {
  var done = false;
  var timer = window.setTimeout(function () { recover(); }, 18000);
  function recover() {
    if (done) return;
    var root = document.getElementById('app');
    if (!root) { document.addEventListener('DOMContentLoaded', recover); return; }
    root.textContent = '';
    var panel = document.createElement('section'); panel.className = 'card startup-recovery';
    var title = document.createElement('h1'); title.textContent = 'Не получилось открыть Осколки';
    var text = document.createElement('p'); text.textContent = 'Проверь интернет и попробуй загрузить страницу ещё раз. Если открываешь ссылку внутри мессенджера, попробуй открыть её в Safari.';
    var retry = document.createElement('button'); retry.type = 'button'; retry.className = 'primary'; retry.textContent = 'Перезагрузить страницу';
    retry.onclick = function () {
      var url = window.location.href.split('#')[0];
      url = url.replace(/([?&])reload=\d+(&|$)/, '$1').replace(/[?&]$/, '');
      window.location.replace(url + (url.indexOf('?') < 0 ? '?' : '&') + 'reload=' + new Date().getTime());
    };
    panel.appendChild(title); panel.appendChild(text); panel.appendChild(retry); root.appendChild(panel);
    root.setAttribute('aria-busy', 'false'); var nav = document.getElementById('nav'); if (nav) nav.hidden = true;
  }
  window.oskolkiStartup = {
    ready: function () { done = true; window.clearTimeout(timer); var root = document.getElementById('app'); if(root)root.setAttribute('aria-busy','false'); },
    failed: function () { window.clearTimeout(timer); recover(); }
  };
  window.addEventListener('error', function (event) {
    if (!done && (event.error || (event.target && event.target.tagName === 'SCRIPT'))) window.oskolkiStartup.failed();
  }, true);
  window.addEventListener('unhandledrejection', function () { if (!done) window.oskolkiStartup.failed(); });
})();
