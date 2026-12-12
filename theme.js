/* Theme toggle. Progressive enhancement: the button is hidden by CSS until
   the inline <head> script adds .has-js, so a control that cannot work is
   never shown. Without JS the OS preference still decides everything.

   Three states, not two: unset (follow the OS), "light", "dark". The toggle
   flips to the opposite of what is currently SHOWING, which is what people
   expect — not a cycle through all three. */
(function () {
  var root = document.documentElement;

  function isDark() {
    var set = root.getAttribute('data-theme');
    return set ? set === 'dark'
               : !!(window.matchMedia &&
                    matchMedia('(prefers-color-scheme: dark)').matches);
  }

  function label(btn) {
    var t = isDark() ? 'Switch to light theme' : 'Switch to dark theme';
    btn.setAttribute('aria-label', t);
    btn.setAttribute('title', t);
  }

  var buttons = document.querySelectorAll('.toggle');
  Array.prototype.forEach.call(buttons, function (btn) {
    label(btn);
    btn.addEventListener('click', function () {
      var next = isDark() ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem('theme', next); } catch (e) {}
      Array.prototype.forEach.call(buttons, label);
    });
  });

  /* If the visitor has never chosen, keep following the OS when it changes
     mid-session. Once they have chosen, their choice wins and this stops
     mattering — data-theme is set, so isDark() never consults the query. */
  if (window.matchMedia) {
    var mq = matchMedia('(prefers-color-scheme: dark)');
    var onChange = function () {
      if (!root.getAttribute('data-theme')) {
        Array.prototype.forEach.call(buttons, label);
      }
    };
    if (mq.addEventListener) mq.addEventListener('change', onChange);
    else if (mq.addListener) mq.addListener(onChange);
  }
})();
