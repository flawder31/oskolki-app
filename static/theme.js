/* Small synchronous preference loader: no network or tracking. */
(function () {
  var names = { oskolki: 'Осколки', graphite: 'Графит', light: 'Светлая' };
  var current = 'oskolki';
  try { var saved = window.localStorage.getItem('oskolki.theme'); if (typeof names[saved] === 'string') current = saved; } catch (e) {}
  function apply(name, persist) {
    if (typeof names[name] !== 'string') return;
    current = name;
    document.documentElement.setAttribute('data-theme', name);
    document.documentElement.style.colorScheme = name === 'light' ? 'light' : 'dark';
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', name === 'light' ? '#f5f5f7' : name === 'graphite' ? '#17191e' : '#070809');
    if (persist) { try { window.localStorage.setItem('oskolki.theme', name); } catch (e) {} }
    var buttons = document.querySelectorAll('[data-action="theme-pick"]');
    for (var i = 0; i < buttons.length; i++) { var selected = buttons[i].getAttribute('data-arg') === name; buttons[i].setAttribute('aria-checked', String(selected)); buttons[i].setAttribute('tabindex',selected?'0':'-1'); }
    try { var tg = window.Telegram && window.Telegram.WebApp; if(tg){var color=name==='light'?'#f5f5f7':name==='graphite'?'#17191e':'#070809';tg.setHeaderColor(color);tg.setBackgroundColor(color);} } catch (e) {}
  }
  window.OSKOLKITheme = { get: function () { return current; }, set: function (name) { apply(name, true); }, refresh: function () { apply(current, false); } };
  apply(current, false);
})();
