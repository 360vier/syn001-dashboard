(function () {
  /* Detailkarte: jede Zeile mit data-detail öffnet die passende Vorlage <template id="d-…"> */
  var panel = document.getElementById('detail'), body = document.getElementById('detailBody'), zuletzt = null;
  function schliessen() { panel.hidden = true; if (zuletzt) zuletzt.focus(); zuletzt = null; }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-detail]');
    if (!b) return;
    var t = document.getElementById('d-' + b.dataset.detail);
    if (!t) return;
    body.innerHTML = '';
    body.appendChild(t.content.cloneNode(true));
    body.scrollTop = 0;
    panel.hidden = false;
    zuletzt = b;
    panel.querySelector('.x').focus();
  });
  panel.querySelector('.x').addEventListener('click', schliessen);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !panel.hidden) schliessen(); });

  /* Verlauf nach Quelle filtern */
  document.querySelectorAll('[data-f]').forEach(function (f) {
    f.addEventListener('click', function () {
      var k = f.dataset.f;
      document.querySelectorAll('[data-f]').forEach(function (y) { y.setAttribute('aria-pressed', String(y === f)); });
      document.querySelectorAll('.vl li[data-typ]').forEach(function (li) { li.hidden = !(k === 'alle' || li.dataset.typ === k); });
    });
  });

  /* Sprungleiste: aktuellen Abschnitt markieren */
  var links = [].slice.call(document.querySelectorAll('.snav a'));
  if ('IntersectionObserver' in window && links.length) {
    var unten = Math.round(window.innerHeight * 0.6);
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (en) {
        if (!en.isIntersecting) return;
        links.forEach(function (a) {
          var an = a.getAttribute('href') === '#' + en.target.id;
          a.classList.toggle('on', an);
          var ul = a.parentNode.parentNode;
          if (an && ul.scrollWidth > ul.clientWidth) ul.scrollLeft = a.offsetLeft - ul.offsetLeft - 8;
        });
      });
    }, { rootMargin: '-90px 0px -' + unten + 'px 0px' });
    document.querySelectorAll('main section[id]').forEach(function (s) { io.observe(s); });
  }
})();
