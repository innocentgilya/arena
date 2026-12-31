// StudyArena web app: small enhancements. Every page also works without JavaScript.
(function () {
  'use strict';

  // Maths: render $...$ with KaTeX.
  function renderMath(root) {
    if (window.renderMathInElement) {
      window.renderMathInElement(root || document.body, {
        delimiters: [{ left: '$$', right: '$$', display: true }, { left: '$', right: '$', display: false }],
        throwOnError: false,
        ignoredTags: ['script', 'noscript', 'style', 'textarea', 'pre', 'code', 'input'],
      });
    }
  }
  window.addEventListener('load', function () { renderMath(); });

  // Subtle motion: cards and sections fade up as they scroll into view.
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!reduce && 'IntersectionObserver' in window) {
    var targets = document.querySelectorAll(
      '.reveal, .page .trophy, .lp-points > div, .lp-three > li, .lp-devices > li, .lp-plan, .lp-faq > div');
    var seen = new Map();
    targets.forEach(function (el) {
      if (el.closest('.celebrate-layer')) return;
      el.classList.add('reveal');
      // a small stagger between siblings
      var n = seen.get(el.parentNode) || 0;
      seen.set(el.parentNode, n + 1);
      el.style.setProperty('--delay', Math.min(n, 6) * 0.06 + 's');
    });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        var el = e.target;
        el.classList.add('in');
        io.unobserve(el);
        // hand the element back to its normal hover/press styles once it has arrived
        setTimeout(function () { el.classList.remove('reveal', 'in'); el.style.removeProperty('--delay'); }, 1100);
      });
    }, { rootMargin: '0px 0px -6% 0px', threshold: 0.05 });
    document.querySelectorAll('.reveal').forEach(function (el) { io.observe(el); });
    document.documentElement.classList.add('motion');
  }

  // Account menu in the top bar.
  document.addEventListener('click', function (e) {
    var menu = document.querySelector('.menu');
    if (!menu) return;
    if (e.target.closest('.menu > button')) menu.classList.toggle('open');
    else if (!e.target.closest('.menu-panel')) menu.classList.remove('open');
  });

  // Flash messages fade away.
  document.querySelectorAll('.flash div').forEach(function (el) {
    setTimeout(function () { el.style.transition = 'opacity .4s'; el.style.opacity = '0'; }, 4500);
    setTimeout(function () { el.remove(); }, 5000);
  });

  // ---------------------------------------------------------- sounds
  var script = document.querySelector('script[data-sounds]');
  var soundBase = script ? script.dataset.sounds : '/static/web/sounds/';
  var soundOn = function () { return localStorage.getItem('sa-sound') !== 'off'; };
  // Sounds go through Web Audio once the visitor has tapped or pressed a key on
  // this page, so they play at once (Safari blocks sounds that start without a tap).
  // A sound that cannot play at its moment is skipped, never saved for later.
  var AC = window.AudioContext || window.webkitAudioContext;
  var ctx = null;
  var buffers = {};
  function unlock() {
    if (!AC) return;
    try {
      if (!ctx) ctx = new AC();
      if (ctx.state === 'suspended') ctx.resume();
    } catch (e) { ctx = null; }
  }
  function load(name) {
    if (!ctx) return Promise.reject(new Error('no audio'));
    if (!buffers[name]) {
      buffers[name] = fetch(soundBase + name + '.wav')
        .then(function (r) { return r.arrayBuffer(); })
        .then(function (b) { return new Promise(function (ok, fail) { ctx.decodeAudioData(b, ok, fail); }); });
      buffers[name].catch(function () { delete buffers[name]; });
    }
    return buffers[name];
  }
  function play(name) {
    if (!soundOn()) return;
    if (ctx && ctx.state === 'running') {
      var asked = performance.now();
      load(name).then(function (buffer) {
        if (performance.now() - asked > 1500) return; // too late to make sense
        var src = ctx.createBufferSource();
        var gain = ctx.createGain();
        gain.gain.value = 0.7;
        src.buffer = buffer;
        src.connect(gain);
        gain.connect(ctx.destination);
        src.start();
      }).catch(function () {});
      return;
    }
    try {
      var a = new Audio(soundBase + name + '.wav');
      a.volume = 0.7;
      var p = a.play();
      if (p && p.catch) p.catch(function () { /* blocked: skip it */ });
    } catch (e) { /* no sound support */ }
  }
  document.addEventListener('pointerdown', unlock, true);
  document.addEventListener('keydown', unlock, true);
  // The sound button is redrawn with the page on the practice screen, so look it up each time.
  function paintToggle() {
    var toggle = document.getElementById('sound-toggle');
    if (!toggle) return;
    var on = soundOn();
    toggle.innerHTML = '<i class="ph ' + (on ? 'ph-speaker-high' : 'ph-speaker-slash') + '"></i>';
    toggle.title = on ? 'Sounds on' : 'Sounds off';
    toggle.setAttribute('aria-label', on ? 'Turn sounds off' : 'Turn sounds on');
  }
  paintToggle();
  document.addEventListener('click', function (e) {
    if (!e.target.closest('#sound-toggle')) return;
    localStorage.setItem('sa-sound', soundOn() ? 'off' : 'on');
    paintToggle();
    play('correct');
  });
  var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---------------------------------------------------------- confetti
  function confetti(amount) {
    if (calm) return;
    var canvas = document.createElement('canvas');
    canvas.id = 'confetti';
    document.body.appendChild(canvas);
    var ctx = canvas.getContext('2d');
    var w = canvas.width = innerWidth, h = canvas.height = innerHeight;
    var colours = ['#1769e8', '#1f86ee', '#22a3e0', '#2bbcc0', '#55c98f', '#8ed468', '#b5da52', '#d2dd47'];
    var bits = [];
    for (var i = 0; i < (amount || 160); i++) {
      var fromLeft = i % 2 === 0;
      bits.push({
        x: fromLeft ? -10 : w + 10, y: h * (0.55 + Math.random() * 0.3),
        vx: (fromLeft ? 1 : -1) * (6 + Math.random() * 9), vy: -(10 + Math.random() * 12),
        r: 4 + Math.random() * 5, spin: Math.random() * 6, vs: (Math.random() - .5) * .3,
        c: colours[i % colours.length], shape: i % 3,
      });
    }
    var start = performance.now();
    (function frame(now) {
      var t = now - start;
      ctx.clearRect(0, 0, w, h);
      bits.forEach(function (b) {
        b.vy += 0.32; b.vx *= 0.99; b.x += b.vx; b.y += b.vy; b.spin += b.vs;
        ctx.save(); ctx.translate(b.x, b.y); ctx.rotate(b.spin); ctx.fillStyle = b.c;
        ctx.globalAlpha = Math.max(0, 1 - t / 3200);
        if (b.shape === 0) ctx.fillRect(-b.r, -b.r / 2, b.r * 2, b.r);
        else if (b.shape === 1) { ctx.beginPath(); ctx.arc(0, 0, b.r / 1.6, 0, 6.3); ctx.fill(); }
        else { ctx.beginPath(); ctx.moveTo(0, -b.r); ctx.lineTo(b.r, b.r); ctx.lineTo(-b.r, b.r); ctx.fill(); }
        ctx.restore();
      });
      if (t < 3200) requestAnimationFrame(frame); else canvas.remove();
    })(start);
  }

  // ---------------------------------------------------------- celebration cards
  var SOUND = { trophy: 'trophy', mastery: 'levelup', level: 'levelup', goal: 'celebrate', streak: 'celebrate', exam: 'celebrate' };
  function esc(s) { var d = document.createElement('div'); d.textContent = s || ''; return d.innerHTML; }
  function celebrate(items) {
    if (!items || !items.length) return;
    var i = 0;
    var layer = document.createElement('div');
    layer.className = 'celebrate-layer';
    layer.setAttribute('role', 'dialog');
    layer.setAttribute('aria-modal', 'true');
    document.body.appendChild(layer);
    function show() {
      var c = items[i];
      var tierColour = c.color || (c.kind === 'level' ? '#e0a100' : c.kind === 'streak' ? '#f97316' : c.kind === 'goal' ? '#16a34a' : '#1769e8');
      layer.innerHTML =
        '<div class="celebrate-card">' +
        '<div class="burst ' + esc(c.tier || '') + '" style="--tier:' + esc(tierColour) + '"><span class="medal"><i class="ph-fill ph-' + esc(c.icon || 'star') + '"></i></span></div>' +
        '<h2>' + esc(c.title) + '</h2><p>' + esc(c.message) + '</p>' +
        '<button type="button" class="btn lg">' + (i < items.length - 1 ? 'Next' : 'Awesome!') + '</button>' +
        (items.length > 1 ? '<div class="count">' + (i + 1) + ' of ' + items.length + '</div>' : '') +
        '</div>';
      play(SOUND[c.kind] || 'celebrate');
      confetti(c.kind === 'trophy' ? 220 : 140);
      var btn = layer.querySelector('button');
      btn.focus();
      btn.addEventListener('click', next);
    }
    function next() {
      i += 1;
      if (i < items.length) show();
      else { layer.remove(); document.removeEventListener('keydown', onKey); }
    }
    function onKey(e) { if (e.key === 'Escape') { i = items.length; next(); } }
    document.addEventListener('keydown', onKey);
    layer.addEventListener('click', function (e) { if (e.target === layer) next(); });
    show();
  }
  window.StudyArena = { play: play, confetti: confetti, celebrate: celebrate };

  // Practice feedback: a sound, a floating "+XP" and a pulse on the XP chip.
  function readCelebrations(doc) {
    try { return JSON.parse((doc.getElementById('celebrate-data') || {}).textContent || '[]') || []; } catch (e) { return []; }
  }
  function afterAnswer(queued) {
    var feedback = document.querySelector('.feedback[data-result]');
    if (feedback) {
      play(feedback.dataset.result);
      var chip = document.querySelector('.focus-top .tally');
      if (chip && feedback.dataset.xp && !calm) {
        var r = chip.getBoundingClientRect(), k = r.width / chip.offsetWidth || 1; // k: the site's scale (see --scale)
        var f = document.createElement('div');
        f.className = 'xp-float';
        f.textContent = '+' + feedback.dataset.xp + ' XP';
        f.style.left = (r.left + r.width / 2) / k + 'px';
        f.style.top = (r.bottom / k + 6) + 'px';
        document.body.appendChild(f);
        chip.classList.remove('pulse');
        void chip.offsetWidth;
        chip.classList.add('pulse');
        setTimeout(function () { f.remove(); }, 1200);
      }
    }
    if (queued.length) setTimeout(function () { celebrate(queued); }, feedback ? 650 : 250);
  }
  afterAnswer(readCelebrations(document));

  // Countdowns, e.g. "closes in 2d 5h".
  document.querySelectorAll('[data-countdown]').forEach(function (el) {
    var end = new Date(el.dataset.countdown).getTime();
    var out = el.querySelector('span') || el;
    function tick() {
      var s = Math.max(0, Math.floor((end - Date.now()) / 1000));
      var d = Math.floor(s / 86400), hh = Math.floor(s % 86400 / 3600), mm = Math.floor(s % 3600 / 60);
      out.textContent = s <= 0 ? 'Closed' : 'Closes in ' + (d ? d + 'd ' + hh + 'h' : hh ? hh + 'h ' + mm + 'm' : mm + 'm');
    }
    tick();
    setInterval(tick, 30000);
  });

  // Practice: enable "Check" once something is chosen or typed.
  function wirePractice() {
    var form = document.querySelector('form.practice-form');
    var check = form && form.querySelector('button[type=submit]');
    if (!check) return;
    var update = function () {
      var picked = form.querySelector('input[name=choice]:checked');
      var typed = form.querySelector('input[name=answer]');
      check.disabled = !(picked || (typed && typed.value.trim()));
    };
    form.addEventListener('input', update);
    form.addEventListener('change', update);
    update();
  }
  wirePractice();
  // Keyboard: 1-4 / A-D choose an option.
  document.addEventListener('keydown', function (e) {
    var form = document.querySelector('form.practice-form');
    if (!form || !form.querySelector('button[type=submit]')) return;
    if (e.target.tagName === 'INPUT' && e.target.type !== 'radio') return;
    var idx = '1234'.indexOf(e.key);
    if (idx < 0) idx = 'abcd'.indexOf((e.key || '').toLowerCase());
    var radios = form.querySelectorAll('input[name=choice]');
    if (idx >= 0 && radios[idx]) {
      radios[idx].checked = true;
      radios[idx].dispatchEvent(new Event('change', { bubbles: true }));
    }
  });
  // Check an answer without leaving the page, so its sound plays straight away.
  // If anything goes wrong, the form is simply posted the normal way.
  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (!form.matches || !form.matches('form.practice-form') || !window.fetch || !window.DOMParser) return;
    e.preventDefault();
    unlock();
    load('correct').catch(function () {});
    load('wrong').catch(function () {});
    var button = form.querySelector('button[type=submit]');
    if (button) button.disabled = true;
    fetch(form.action, { method: 'POST', body: new FormData(form), credentials: 'same-origin' })
      .then(function (r) {
        if (r.redirected) { window.location.href = r.url; throw 'moved'; }
        if (!r.ok) throw 'failed';
        return r.text();
      })
      .then(function (html) {
        var doc = new DOMParser().parseFromString(html, 'text/html');
        var fresh = doc.querySelector('main.page .wrap');
        var wrap = document.querySelector('main.page .wrap');
        if (!fresh || !wrap) throw 'unexpected';
        wrap.innerHTML = fresh.innerHTML;
        renderMath(wrap);
        paintToggle();
        wirePractice();
        var go = wrap.querySelector('[autofocus]');
        if (go) go.focus({ preventScroll: true });
        afterAnswer(readCelebrations(doc));
      })
      .catch(function (why) { if (why !== 'moved') form.submit(); });
  });

  // Exams: one question at a time, navigator, autosave, countdown.
  var exam = document.querySelector('form.exam-form');
  if (exam) {
    var qs = Array.prototype.slice.call(exam.querySelectorAll('.exam-q'));
    var navs = Array.prototype.slice.call(document.querySelectorAll('.navgrid button'));
    var prev = document.getElementById('prev');
    var next = document.getElementById('next');
    var finish = document.getElementById('finish');
    var current = 0;
    var csrf = exam.querySelector('input[name=csrfmiddlewaretoken]').value;
    var saveUrl = exam.dataset.saveUrl;

    var answered = function (q) {
      var r = q.querySelector('input[type=radio]:checked');
      var t = q.querySelector('input[type=text]');
      return !!(r || (t && t.value.trim()));
    };
    var show = function (i) {
      current = Math.max(0, Math.min(qs.length - 1, i));
      qs.forEach(function (q, k) { q.classList.toggle('show', k === current); });
      navs.forEach(function (b, k) {
        b.classList.toggle('here', k === current);
        b.classList.toggle('done', answered(qs[k]));
      });
      prev.disabled = current === 0;
      next.style.display = current === qs.length - 1 ? 'none' : '';
      finish.style.display = current === qs.length - 1 ? '' : 'none';
    };
    var save = function (q) {
      var r = q.querySelector('input[type=radio]:checked');
      var t = q.querySelector('input[type=text]');
      fetch(saveUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({ order: Number(q.dataset.order), selected_index: r ? Number(r.value) : null, answer: t ? t.value : '' }),
        credentials: 'same-origin',
      }).catch(function () { /* the form posts every answer again on submit */ });
    };
    var timers = {};
    exam.addEventListener('change', function (e) {
      var q = e.target.closest('.exam-q');
      if (q) { save(q); show(current); }
    });
    exam.addEventListener('input', function (e) {
      var q = e.target.closest('.exam-q');
      if (!q || e.target.type !== 'text') return;
      clearTimeout(timers[q.dataset.order]);
      timers[q.dataset.order] = setTimeout(function () { save(q); show(current); }, 600);
    });
    navs.forEach(function (b, k) { b.addEventListener('click', function () { show(k); }); });
    prev.addEventListener('click', function () { show(current - 1); });
    next.addEventListener('click', function () { show(current + 1); });
    exam.addEventListener('submit', function (e) {
      if (exam.dataset.auto) return;
      var blank = qs.filter(function (q) { return !answered(q); }).length;
      var msg = blank ? blank + ' question' + (blank === 1 ? ' is' : 's are') + ' still blank. Blank answers score zero. Submit anyway?'
                      : 'Submit your exam?';
      if (!window.confirm(msg)) e.preventDefault();
    });
    show(0);

    var deadline = Number(exam.dataset.deadline || 0);
    var clock = document.getElementById('clock');
    if (deadline && clock) {
      var tick = function () {
        var left = Math.max(0, deadline - Date.now());
        var m = Math.floor(left / 60000), s = Math.floor(left / 1000) % 60;
        clock.textContent = (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
        clock.parentElement.classList.toggle('low', left < 120000);
        if (left <= 0) { exam.dataset.auto = '1'; exam.submit(); return; }
        setTimeout(tick, 500);
      };
      tick();
    }
  }

  // Notes page: highlight the section you're reading in the "On this page" list.
  var toc = document.querySelector('.notes-toc');
  if (toc && 'IntersectionObserver' in window) {
    var links = {};
    toc.querySelectorAll('a[href^="#"]').forEach(function (a) { links[a.getAttribute('href').slice(1)] = a; });
    var spy = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting || !links[e.target.id]) return;
        Object.keys(links).forEach(function (k) { links[k].classList.toggle('on', k === e.target.id); });
      });
    }, { rootMargin: '-20% 0px -70% 0px' });
    Object.keys(links).forEach(function (id) { var s = document.getElementById(id); if (s) spy.observe(s); });
  }

  // Subject picker on Learn: close when you click elsewhere or press Escape.
  document.addEventListener('click', function (e) {
    document.querySelectorAll('details.subject-pick[open]').forEach(function (d) {
      if (!d.contains(e.target)) d.removeAttribute('open');
    });
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') document.querySelectorAll('details.subject-pick[open]').forEach(function (d) { d.removeAttribute('open'); });
  });

  // Exam builder form: presets, totals, class and topic filters, and a live count of matching questions.
  var builder = document.getElementById('builder');
  if (builder) {
    var cur = document.getElementById('b-cur'), grade = document.getElementById('b-grade');
    var earlier = document.getElementById('b-earlier'), poolNote = document.getElementById('b-pool');
    function sums() {
      builder.querySelectorAll('.mix').forEach(function (mix) {
        var total = 0;
        mix.querySelectorAll('input[type=number]').forEach(function (i) { total += Number(i.value) || 0; });
        var out = mix.querySelector('.mix-sum');
        var any = mix.dataset.mix === 't' && total === 0;
        out.textContent = any ? 'Any mix' : 'Total ' + total + '%' + (total === 100 ? '' : ' (scaled to 100%)');
        out.classList.toggle('bad', !any && total === 0);
      });
    }
    function filter() {
      var c = cur.value, g = grade.value, order = null;
      grade.querySelectorAll('option[data-cur]').forEach(function (o) {
        o.hidden = o.dataset.cur !== c;
        if (o.hidden && o.selected) grade.value = '';
      });
      g = grade.value;
      var sets = builder.querySelectorAll('#b-topics fieldset');
      sets.forEach(function (f) { if (f.dataset.grade === g && f.dataset.cur === c) order = Number(f.dataset.order); });
      sets.forEach(function (f) {
        var show = f.dataset.cur === c && (!g || f.dataset.grade === g ||
          (earlier.checked && order !== null && Number(f.dataset.order) < order));
        f.hidden = !show;
        if (!show) f.querySelectorAll('input').forEach(function (i) { i.checked = false; });
      });
      count();
    }
    var timer;
    function count() {
      clearTimeout(timer);
      timer = setTimeout(function () {
        var q = new URLSearchParams(new FormData(builder)); q.delete('csrfmiddlewaretoken');
        fetch(builder.dataset.countUrl + '?' + q.toString(), { credentials: 'same-origin' })
          .then(function (r) { return r.json(); })
          .then(function (d) {
            poolNote.textContent = d.pool + ' approved questions match across ' + d.topics + ' topics' +
              (d.fresh < d.pool ? ' (' + d.fresh + ' not used in a recent paper).' : '.');
          }).catch(function () {});
      }, 250);
    }
    builder.querySelectorAll('[data-preset]').forEach(function (b) {
      b.addEventListener('click', function () {
        var m = JSON.parse(b.dataset.preset), mix = b.closest('.mix');
        mix.querySelectorAll('input[type=number]').forEach(function (i) { i.value = m[i.dataset.key] || 0; });
        sums();
      });
    });
    builder.addEventListener('input', function (e) { if (e.target.type === 'number') sums(); });
    builder.addEventListener('change', function (e) {
      if (e.target === cur || e.target === grade || e.target === earlier) filter(); else count();
    });
    sums(); filter();
  }

  // Landing page: the bar turns navy once the page moves.
  var lpNav = document.getElementById('lp-nav');
  if (lpNav) {
    var lpStick = function () { lpNav.classList.toggle('on', window.scrollY > 24); };
    window.addEventListener('scroll', lpStick, { passive: true });
    lpStick();
  }

  // Upload questions: check the files, show every question, then send the same files again to save.
  var upload = document.getElementById('upload-questions');
  if (upload) {
    var upOut = document.getElementById('upload-result'), upUrls = [];
    var upFail = function (text) {
      upOut.innerHTML = '<p class="up-error" role="alert"></p>';
      upOut.firstChild.textContent = text;
      upOut.scrollIntoView({ block: 'nearest' });
    };
    var upSend = function (action, btn) {
      var body = new FormData(upload);
      body.append('action', action);
      btn.disabled = true;
      fetch(upload.action, { method: 'POST', body: body, credentials: 'same-origin' }).then(function (r) {
        if ((r.headers.get('Content-Type') || '').indexOf('json') > -1) return r.json().then(function (d) {
          if (d.next) { location.href = d.next; return; }
          btn.disabled = false; upFail(d.detail);
        });
        if (!r.ok || r.redirected) throw r;
        return r.text().then(function (html) {
          btn.disabled = false;
          upOut.innerHTML = html;
          upUrls.forEach(URL.revokeObjectURL); upUrls = [];
          var files = {};
          Array.from(upload.pictures.files).forEach(function (f) { files[f.name] = f; });
          upOut.querySelectorAll('img[data-file]').forEach(function (img) {
            if (files[img.dataset.file]) { img.src = URL.createObjectURL(files[img.dataset.file]); upUrls.push(img.src); }
          });
          renderMath(upOut);
          upOut.scrollIntoView({ block: 'start' });
          upOut.focus({ preventScroll: true });
        });
      }).catch(function () {
        btn.disabled = false;
        upFail('The upload did not go through. If you changed a file after choosing it, choose it again. Otherwise check your connection and refresh the page.');
      });
    };
    upload.addEventListener('submit', function (e) { e.preventDefault(); upSend('check', upload.querySelector('button')); });
    upload.addEventListener('change', function () { upOut.innerHTML = ''; });
    upOut.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-save]');
      if (btn) upSend('save', btn);
    });
  }

  // Review page: change a question's thinking level straight away.
  document.querySelectorAll('select.level-pick').forEach(function (sel) {
    sel.addEventListener('change', function () {
      var token = document.querySelector('input[name=csrfmiddlewaretoken]');
      var body = new FormData(); body.append('id', sel.dataset.id); body.append('level', sel.value);
      fetch('/review/level/', { method: 'POST', body: body, credentials: 'same-origin',
        headers: { 'X-CSRFToken': token ? token.value : '' } })
        .then(function (r) { sel.style.outline = r.ok ? '2px solid #22c55e' : '2px solid #dc2626'; })
        .catch(function () { sel.style.outline = '2px solid #dc2626'; });
    });
  });

  // Likes, "Report a problem" and "How was this paper?". All optional and quiet.
  function csrfToken() {
    var m = document.querySelector('meta[name=csrf-token]');
    return m ? m.content : '';
  }
  function postForm(url, data) {
    var body = new FormData();
    Object.keys(data).forEach(function (k) { body.append(k, data[k]); });
    return fetch(url, { method: 'POST', body: body, credentials: 'same-origin', headers: { 'X-CSRFToken': csrfToken() } })
      .then(function (r) { return r.json().then(function (d) { if (!r.ok) throw d; return d; }); });
  }
  function setLiked(btn, on) {
    btn.classList.toggle('on', on);
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    if (on) { btn.classList.remove('pop'); void btn.offsetWidth; btn.classList.add('pop'); }
  }
  document.addEventListener('click', function (e) {
    var like = e.target.closest('.q-react .react-like');
    if (like) {
      var want = !like.classList.contains('on');
      setLiked(like, want);
      postForm(like.dataset.url, { liked: want ? '1' : '0' }).catch(function () { setLiked(like, !want); });
      return;
    }
    var rep = e.target.closest('.react-report');
    if (rep) {
      var box = rep.parentNode.querySelector('.report-box');
      box.hidden = !box.hidden;
      rep.setAttribute('aria-expanded', box.hidden ? 'false' : 'true');
      return;
    }
    var cancel = e.target.closest('.report-cancel');
    if (cancel) {
      var b = cancel.closest('.report-box'); b.hidden = true;
      b.parentNode.querySelector('.react-report').setAttribute('aria-expanded', 'false');
      return;
    }
    var send = e.target.closest('.report-send');
    if (send) {
      var rbox = send.closest('.report-box'), msg = rbox.querySelector('.report-msg');
      var picked = rbox.querySelector('input[type=radio]:checked');
      if (!picked) { msg.textContent = 'Choose what is wrong.'; return; }
      send.disabled = true;
      postForm(rbox.dataset.url, { reason: picked.value, note: rbox.querySelector('textarea').value })
        .then(function () {
          var react = rbox.parentNode, btn = react.querySelector('.react-report');
          rbox.hidden = true;
          btn.classList.add('sent'); btn.disabled = true;
          btn.querySelector('span').textContent = 'Thanks, we will check it';
        })
        .catch(function (d) { msg.textContent = (d && d.detail) || 'Could not send. Try again.'; send.disabled = false; });
      return;
    }
    var paper = e.target.closest('.paper-feedback');
    if (paper) {
      var feel = e.target.closest('.feel'), pl = e.target.closest('.paper-like');
      if (feel) {
        var on = !feel.classList.contains('on');
        paper.querySelectorAll('.feel').forEach(function (f) { f.classList.remove('on'); f.setAttribute('aria-pressed', 'false'); });
        feel.classList.toggle('on', on); feel.setAttribute('aria-pressed', on ? 'true' : 'false');
        postForm(paper.dataset.url, { feel: on ? feel.dataset.feel : '' });
      } else if (pl) {
        var w = !pl.classList.contains('on');
        setLiked(pl, w);
        postForm(paper.dataset.url, { liked: w ? '1' : '0' }).catch(function () { setLiked(pl, !w); });
      }
    }
  });

  // Sign up: pick a class first, then the account details. Without JavaScript both show at once.
  var steps = document.querySelector('[data-signup]');
  if (steps) {
    var one = steps.querySelector('[data-step="1"]'), two = steps.querySelector('[data-step="2"]');
    var back = document.querySelector('[data-back]');
    var goTo = function (n, focus) {
      one.hidden = n !== 1; two.hidden = n !== 2; back.hidden = n !== 2;
      if (focus) (n === 2 ? two.querySelector('input') : one.querySelector('input:checked, input')).focus();
    };
    steps.querySelectorAll('[data-js]').forEach(function (el) { el.hidden = false; });
    steps.querySelector('[data-next]').addEventListener('click', function () { goTo(2, true); });
    back.addEventListener('click', function () { goTo(1, true); });
    var tell = function () {
      var parent = steps.querySelector('input[name=who]:checked').value === 'parent';
      var grade = steps.querySelector('input[name=grade]:checked');
      steps.querySelector('[data-ask]').textContent = parent ? 'Which class is your child in?' : 'Which class are you in?';
      steps.querySelectorAll('[data-child]').forEach(function (el) { el.hidden = !parent; });
      steps.querySelectorAll('[data-revise]').forEach(function (el) { el.hidden = !grade || grade.value !== el.dataset.revise; });
    };
    steps.querySelectorAll('input[name=who], input[name=grade]').forEach(function (r) { r.addEventListener('change', tell); });
    tell();
    goTo(steps.querySelector('.errorlist') ? 2 : 1, false);
  }

  // Dashboard filters apply as soon as they change.
  var dash = document.getElementById('dash-filters');
  if (dash) dash.addEventListener('change', function () { dash.submit(); });

  // Home billboard: one slide at a time, moves on every 7 seconds. Pauses on hover, focus or
  // the pause button, and never moves by itself when the learner prefers reduced motion.
  var bb = document.querySelector('[data-billboard]');
  if (bb) {
    var slidesEl = bb.querySelectorAll('.bb-slide'), pips = bb.querySelectorAll('.bb-pip');
    var at = 0, timer = null, held = false, stopped = false;
    var still = window.matchMedia('(prefers-reduced-motion: reduce)');
    function show(n) {
      at = (n + slidesEl.length) % slidesEl.length;
      slidesEl.forEach(function (s, i) { s.classList.toggle('on', i === at); s.setAttribute('aria-hidden', i === at ? 'false' : 'true'); });
      pips.forEach(function (p, i) { p.classList.toggle('on', i === at); });
    }
    function run() {
      clearInterval(timer); timer = null;
      if (slidesEl.length > 1 && !held && !stopped && !still.matches) timer = setInterval(function () { show(at + 1); }, 7000);
    }
    pips.forEach(function (p, i) { p.addEventListener('click', function () { show(i); run(); }); });
    var pause = bb.querySelector('.bb-pause');
    if (pause) {
      if (still.matches) { stopped = true; bb.classList.add('paused'); }
      pause.addEventListener('click', function () {
        stopped = !stopped; bb.classList.toggle('paused', stopped);
        pause.setAttribute('aria-label', stopped ? 'Play the billboard' : 'Pause the billboard'); run();
      });
    }
    bb.addEventListener('mouseenter', function () { held = true; run(); });
    bb.addEventListener('mouseleave', function () { held = false; run(); });
    bb.addEventListener('focusin', function () { held = true; run(); });
    bb.addEventListener('focusout', function () { held = false; run(); });
    var x0 = null;
    bb.addEventListener('touchstart', function (e) { x0 = e.touches[0].clientX; held = true; run(); }, { passive: true });
    bb.addEventListener('touchend', function (e) {
      var dx = e.changedTouches[0].clientX - (x0 === null ? 0 : x0);
      if (Math.abs(dx) > 40) show(at + (dx < 0 ? 1 : -1));
      x0 = null; held = false; run();
    });
    if (still.addEventListener) still.addEventListener('change', run);
    run();
    // reactions on the winners slide
    bb.querySelectorAll('.bb-reactions').forEach(function (box) {
      box.addEventListener('click', function (e) {
        var btn = e.target.closest('.react');
        if (!btn) return;
        postForm('/billboard/react/', { key: box.dataset.key, emoji: btn.dataset.emoji }).then(function (d) {
          d.reactions.forEach(function (r) {
            var b = box.querySelector('[data-emoji=' + r.emoji + ']');
            b.classList.toggle('on', r.on); b.setAttribute('aria-pressed', r.on ? 'true' : 'false');
            b.querySelector('span').textContent = r.n;
            if (r.on && b === btn) { b.classList.remove('pop'); void b.offsetWidth; b.classList.add('pop'); }
          });
        });
      });
    });
  }

  // Profile picture: drag and zoom the photo in the circle, or pick a colour instead.
  // The form sends which square was chosen ("x,y,size"); the server does the cropping.
  document.querySelectorAll('[data-photo]').forEach(function (box) {
    var MAX = 4;
    var stage = box.querySelector('[data-stage]'), img = box.querySelector('[data-img]');
    var file = box.querySelector('input[type=file]'), crop = box.querySelector('input[name=crop]');
    var zoomBox = box.querySelector('[data-zoom]'), slider = zoomBox.querySelector('input');
    var drop = box.querySelector('[data-drop]'), colours = box.querySelector('[data-colours]');
    var clear = box.querySelector('[data-clear]'), error = box.querySelector('[data-photo-error]');
    var name = box.closest('form').querySelector('input[name=name]');
    var zoom = 1, x = 0, y = 0, w = 0, h = 0, fingers = new Map(), blob = null;
    box.classList.add('js');
    if (clear) clear.hidden = true;

    function mode(m) { // 'move': a new photo, 'saved': the one they have, 'colour': no photo
      stage.classList.toggle('moving', m === 'move');
      if (m === 'move') { stage.tabIndex = 0; stage.setAttribute('role', 'group'); stage.setAttribute('aria-label', 'Your photo. Use the arrow keys to move it.'); }
      else { ['tabindex', 'role', 'aria-label'].forEach(function (a) { stage.removeAttribute(a); }); img.removeAttribute('style'); crop.value = ''; }
      zoomBox.hidden = m !== 'move';
      img.hidden = m === 'colour';
      drop.hidden = m === 'colour';
      colours.hidden = m !== 'colour';
      box.querySelector('[data-pick]').textContent = m === 'colour' ? 'Choose a photo' : 'Change photo';
      if (clear) clear.querySelector('input').checked = m === 'colour';
    }
    function side() { return stage.offsetWidth; }
    function place() {
      var s = side(), k = s / Math.min(w, h) * zoom, dw = w * k, dh = h * k;
      x = Math.min(0, Math.max(s - dw, x)); y = Math.min(0, Math.max(s - dh, y));
      img.style.width = dw + 'px'; img.style.height = dh + 'px';
      img.style.transform = 'translate(' + x + 'px,' + y + 'px)';
      crop.value = [-x / dw, -y / dh, 1 / zoom].map(function (n) { return Math.max(0, n).toFixed(5); }).join(',');
    }
    function zoomTo(z) { // keeps the middle of the circle where it is
      z = Math.min(MAX, Math.max(1, z));
      var c = side() / 2;
      x = c - (c - x) * z / zoom; y = c - (c - y) * z / zoom;
      zoom = z; slider.value = z; place();
    }
    function toColour() { file.value = ''; error.hidden = true; mode('colour'); }

    file.addEventListener('change', function () {
      var f = file.files[0];
      if (!f) { if (stage.classList.contains('moving')) toColour(); return; }
      if (blob) URL.revokeObjectURL(blob);
      blob = URL.createObjectURL(f);
      var probe = new Image();
      probe.onload = function () {
        w = probe.naturalWidth; h = probe.naturalHeight;
        error.hidden = true; img.src = blob; mode('move');
        zoom = 1; slider.value = 1;
        var k = side() / Math.min(w, h);
        x = (side() - w * k) / 2; y = (side() - h * k) / 2;
        place();
      };
      probe.onerror = function () {
        toColour();
        error.textContent = 'We could not open that photo. Try a JPG or PNG.'; error.hidden = false;
      };
      probe.src = blob;
    });
    slider.addEventListener('input', function () { zoomTo(+slider.value); });
    drop.addEventListener('click', function () { toColour(); colours.querySelector('input:checked').focus(); });
    colours.addEventListener('change', function (e) {
      stage.className = stage.className.replace(/\bc-\w+/, 'c-' + e.target.value);
    });
    if (name) name.addEventListener('input', function () {
      box.querySelector('[data-initial]').textContent = (name.value.trim().charAt(0) || 'A').toUpperCase();
    });

    // one finger or the mouse moves it, two fingers zoom
    function gap() { var p = Array.from(fingers.values()); return Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y); }
    stage.addEventListener('pointerdown', function (e) {
      if (!stage.classList.contains('moving')) return;
      fingers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      stage.setPointerCapture(e.pointerId);
    });
    stage.addEventListener('pointermove', function (e) {
      var from = fingers.get(e.pointerId);
      if (!from) return;
      var now = { x: e.clientX, y: e.clientY };
      if (fingers.size === 2) {
        var before = gap(); fingers.set(e.pointerId, now);
        if (before) zoomTo(zoom * gap() / before);
      } else {
        var k = stage.getBoundingClientRect().width / side() || 1; // the site's scale (see --scale)
        x += (now.x - from.x) / k; y += (now.y - from.y) / k;
        fingers.set(e.pointerId, now); place();
      }
    });
    ['pointerup', 'pointercancel'].forEach(function (n) { stage.addEventListener(n, function (e) { fingers.delete(e.pointerId); }); });
    stage.addEventListener('keydown', function (e) {
      var step = { ArrowLeft: [-8, 0], ArrowRight: [8, 0], ArrowUp: [0, -8], ArrowDown: [0, 8] }[e.key];
      if (!step || !stage.classList.contains('moving')) return;
      e.preventDefault(); x += step[0]; y += step[1]; place();
    });
    mode(box.dataset.saved ? 'saved' : 'colour');
  });
})();
