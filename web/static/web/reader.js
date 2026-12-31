// Page number, zoom, and no right-click, drag or copy on book pages.
(function () {
  const book = document.getElementById('book'), box = document.getElementById('book-page');
  const pages = [...book.children];
  let zoom = 1;

  for (const event of ['contextmenu', 'dragstart', 'copy']) {
    book.addEventListener(event, (e) => e.preventDefault());
  }
  const watch = new IntersectionObserver((seen) => {
    const now = seen.find((s) => s.isIntersecting);
    if (now && document.activeElement !== box) box.value = pages.indexOf(now.target) + 1;
  }, { rootMargin: '-49% 0px -49% 0px' });
  pages.forEach((p) => watch.observe(p));

  box.addEventListener('change', () => {
    const n = Math.min(Math.max(parseInt(box.value, 10) || 1, 1), pages.length);
    box.value = n;
    box.blur();
    pages[n - 1].scrollIntoView({ block: 'start' });
  });
  document.querySelectorAll('[data-zoom]').forEach((b) => b.addEventListener('click', () => {
    zoom = Math.min(Math.max(zoom + b.dataset.zoom * 0.25, 0.5), 2.5);
    book.style.setProperty('--zoom', zoom);
  }));
})();
