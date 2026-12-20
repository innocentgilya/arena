// Landing page: the hero streak counts up once. Skipped when the visitor asks for reduced motion.
(function () {
  if (!window.matchMedia || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  document.querySelectorAll('[data-count]').forEach(function (el) {
    var end = parseInt(el.getAttribute('data-count'), 10);
    if (!end) return;
    var start = null, ms = 1200;
    el.textContent = '0';
    function step(t) {
      if (start === null) start = t;
      var k = Math.min((t - start) / ms, 1);
      el.textContent = String(Math.round(end * (1 - Math.pow(1 - k, 3))));
      if (k < 1) requestAnimationFrame(step);
    }
    setTimeout(function () { requestAnimationFrame(step); }, 600);
  });
})();
