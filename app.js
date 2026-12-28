(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const root = document.documentElement, app = $('.app'), list = $('#list'), read = $('#read'), input = $('#q');
  const LEVEL = { B: 'Basic', I: 'Intermediate', A: 'Advanced' }, NAME = { react: 'React', js: 'JavaScript' };
  const wide = matchMedia('(min-width: 900px)');

  // Storage can throw (private mode, blocked cookies); the site must still work without it.
  const store = {
    get(k, d) { try { return JSON.parse(localStorage.getItem('rjq-' + k)) ?? d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem('rjq-' + k, JSON.stringify(v)); } catch {} },
    raw(k, v) { try { localStorage.setItem('rjq-' + k, v); } catch {} }
  };
  const strip = document.createElement('template');
  const text = html => { strip.innerHTML = html.replace(/<\/?(p|h3|ul|ol|li|td|th|pre)\b/g, ' $&'); return strip.content.textContent.replace(/\s+/g, ' ').trim(); };

  const all = [], byId = new Map();
  for (const track of ['react', 'js']) for (const q of QUESTIONS[track]) {
    q.track = track; q.id = `${track}-${q.n}`; q.title = text(q.q);
    all.push(q); byId.set(q.id, q);
  }
  const learned = new Set(store.get('learned', [])), saved = new Set(store.get('saved', []));
  let track = root.dataset.track === 'js' ? 'js' : 'react', current = null, order = [], listY = 0, quiz = store.get('quiz', false);

  const esc = s => s.replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  const say = s => { $('#live').textContent = s; };

  /* ---- list ---- */
  function row(q, extra = '') {
    const cls = (learned.has(q.id) ? 'done ' : '') + (saved.has(q.id) ? 'saved' : '');
    const state = (learned.has(q.id) ? ', learned' : '') + (saved.has(q.id) ? ', saved' : '');
    return `<li><a href="#${q.id}" class="${cls}"${q === current ? ' aria-current="true"' : ''}><span class="num">${q.n}</span><span class="t">${q.q}</span><span class="lv">${LEVEL[q.l]}<span class="sr">${state}</span></span>${extra}</a></li>`;
  }
  const group = (name, rows) => rows.length ? `<h2>${name}</h2><ul>${rows.join('')}</ul>` : '';

  function snippet(q, term) {
    const i = q.lower.indexOf(term);
    if (i < 0) return '';
    const a = Math.max(0, i - 40), b = i + term.length;
    return `<span class="snip">${a ? '…' : ''}${esc(q.text.slice(a, i))}<mark>${esc(q.text.slice(i, b))}</mark>${esc(q.text.slice(b, b + 70))}…</span>`;
  }

  function draw() {
    const term = input.value.trim().toLowerCase().replace(/\s+/g, ' '), level = $('#level').value, show = $('#show').value;
    const pass = q => (!level || q.l === level) && (!show || (show === 'saved' ? saved.has(q.id) : !learned.has(q.id)));
    let html = '';
    order = [];
    if (term) {                                  // search looks through both subjects
      const words = term.split(' ');
      for (const t of [track, track === 'js' ? 'react' : 'js']) {
        const hits = [];
        for (const q of all) {
          if (q.track !== t || !pass(q)) continue;
          q.text ??= text(q.a); q.lower ??= q.text.toLowerCase(); q.lt ??= q.title.toLowerCase();
          if (!words.every(w => q.lt.includes(w) || q.lower.includes(w))) continue;
          hits.push([q.lt.includes(term) ? 0 : words.every(w => q.lt.includes(w)) ? 1 : q.lower.includes(term) ? 2 : 3, q]);
        }
        hits.sort((a, b) => a[0] - b[0]);
        order.push(...hits.map(h => h[1]));
        html += group(`${NAME[t]}: ${hits.length} ${hits.length === 1 ? 'match' : 'matches'}`, hits.map(([r, q]) => row(q, r > 1 ? snippet(q, r === 2 ? term : words.find(w => q.lower.includes(w))) : '')));
      }
    } else {
      const groups = new Map();
      for (const q of QUESTIONS[track]) if (pass(q)) (groups.get(q.g) || groups.set(q.g, []).get(q.g)).push(q);
      for (const [name, qs] of groups) { html += group(name, qs.map(q => row(q))); order.push(...qs); }
    }
    list.innerHTML = html || `<div class="empty"><p>${term ? `Nothing matches “${esc(input.value.trim())}”.` : show === 'saved' ? 'No saved questions here yet. Tap the star on a question to save it.' : 'No questions match these filters.'}</p><button class="btn" id="clear">Clear search and filters</button></div>`;
    if (term) say(`${order.length} results`);
    const total = QUESTIONS[track].length, n = QUESTIONS[track].filter(q => learned.has(q.id)).length;
    $('#count').textContent = `${n} of ${total} ${NAME[track]} learned`;
    $('#fill').style.transform = `scaleX(${n / total})`;
    for (const b of document.querySelectorAll('.tracks button')) b.setAttribute('aria-pressed', b.dataset.track === track);
  }

  function setTrack(t) { track = t; root.dataset.track = t; store.raw('track', t); }

  /* ---- question ---- */
  const siblings = () => order.includes(current) ? order : QUESTIONS[current.track];

  function answerHtml(q) {
    const note = NOTES[q.id];
    return `<div class="ans">${q.a.replace(/<pre>/g, '<div class="codebox"><button class="copy">Copy</button><pre tabindex="0">').replace(/<\/pre>/g, '</pre></div>')}</div>` +
      (note ? `<aside class="note"><h2>Update, not in the original guide</h2><p>${note}</p></aside>` : '');
  }

  function open(q) {
    const sib = siblings(), i = sib.indexOf(q);
    read.innerHTML = `
      <div class="rtop">
        <button class="icon back" aria-label="Back to all questions"><svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg></button>
        <p>${NAME[q.track]} ${q.n} · ${q.g} · ${LEVEL[q.l]}</p>
        <button class="icon save" aria-label="Save question" title="Save" aria-pressed="${saved.has(q.id)}"><svg viewBox="0 0 24 24"><path d="M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.9L12 16.9l-5.2 2.8 1-5.9L3.5 9.7l5.9-.8z"/></svg></button>
      </div>
      <article><h1 tabindex="-1">${q.q}</h1><div id="body">${quiz ? '<div class="hidden-ans"><p>Say your answer out loud first, then check it.</p><button class="btn main" id="reveal">Show answer</button></div>' : answerHtml(q)}</div></article>
      <nav class="nav" aria-label="Question navigation">
        <button class="btn" data-go="${sib[i - 1]?.id || ''}" ${i > 0 ? '' : 'disabled'}>Previous</button>
        <button class="btn main learn" aria-pressed="${learned.has(q.id)}">${learned.has(q.id) ? 'Learned' : 'Mark as learned'}</button>
        <button class="btn" data-go="${sib[i + 1]?.id || ''}" ${i < sib.length - 1 ? '' : 'disabled'}>Next</button>
      </nav>`;
    document.title = `${q.title} | ${NAME[q.track]}`;
  }

  function welcome() {
    read.innerHTML = `<div class="welcome"><h1>Pick a question to start</h1><p>${all.length} React and JavaScript interview questions with their answers. Turn on “Quiz me” to hide each answer until you ask for it.</p><p><kbd>/</kbd> search &nbsp; <kbd>←</kbd> <kbd>→</kbd> move &nbsp; <kbd>space</kbd> show answer</p></div>`;
    document.title = 'React and JavaScript interview questions';
  }

  function route(first) {
    const q = byId.get(location.hash.slice(1)) || null, wasOpen = app.classList.contains('open');
    if (q && !wasOpen) listY = scrollY;
    current = q;
    if (q && q.track !== track && !input.value.trim()) setTrack(q.track);
    draw();
    app.classList.toggle('open', !!q);
    if (q) {
      open(q);
      if (wide.matches) { read.scrollTop = 0; $('[aria-current]', list)?.scrollIntoView({ block: 'nearest' }); }
      else scrollTo(0, 0);
      if (first !== true) $('h1', read).focus({ preventScroll: true });
    } else {
      welcome();
      if (wasOpen && !wide.matches) scrollTo(0, listY);
    }
  }
  const go = id => { if (id) location.replace('#' + id); };     // stepping through does not pile up history
  function reveal() { $('#body').innerHTML = answerHtml(current); $('h1', read).focus({ preventScroll: true }); }
  function home() { history.pushState(null, '', location.pathname + location.search); route(); }
  const toggle = (set, key) => { set.has(current.id) ? set.delete(current.id) : set.add(current.id); store.set(key, [...set]); return set.has(current.id); };

  /* ---- events ---- */
  read.addEventListener('click', async e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.go) go(b.dataset.go);
    else if (b.matches('.back')) home();
    else if (b.id === 'reveal') reveal();
    else if (b.matches('.save')) { const on = toggle(saved, 'saved'); b.setAttribute('aria-pressed', on); say(on ? 'Saved' : 'Removed from saved'); draw(); }
    else if (b.matches('.learn')) { const on = toggle(learned, 'learned'); b.setAttribute('aria-pressed', on); b.textContent = on ? 'Learned' : 'Mark as learned'; draw(); }
    else if (b.matches('.copy')) {
      try { await navigator.clipboard.writeText(b.nextElementSibling.textContent); b.textContent = 'Copied'; } catch { b.textContent = 'Copy failed'; }
      setTimeout(() => { b.textContent = 'Copy'; }, 1500);
    }
  });
  $('.tracks').addEventListener('click', e => { const t = e.target.dataset.track; if (t) { setTrack(t); draw(); wide.matches ? $('.browse').scrollTo(0, 0) : scrollTo(0, 0); } });
  list.addEventListener('click', e => { if (e.target.id === 'clear') { input.value = ''; $('#level').value = $('#show').value = ''; draw(); } });
  let timer;
  input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(draw, 90); });
  input.addEventListener('keydown', e => { if (e.key === 'Enter') input.blur(); });
  $('#level').onchange = $('#show').onchange = draw;
  $('#quiz').checked = quiz;
  $('#quiz').onchange = e => { quiz = e.target.checked; store.set('quiz', quiz); if (current) open(current); };
  $('#random').onclick = () => {
    const pool = (order.length ? order : QUESTIONS[track]).filter(q => q !== current);
    if (pool.length) location.hash = pool[Math.floor(Math.random() * pool.length)].id;
  };
  $('#theme').onclick = () => {
    const dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    root.dataset.theme = dark ? 'light' : 'dark'; store.raw('theme', root.dataset.theme);
  };
  addEventListener('keydown', e => {
    if (e.metaKey || e.ctrlKey || e.altKey || e.target.matches('input, select, pre')) return;
    if (e.key === '/') { e.preventDefault(); if (!wide.matches && current) home(); input.focus(); }
    else if (current && e.key === 'ArrowRight') go($('.nav [data-go]:last-child', read).dataset.go);
    else if (current && e.key === 'ArrowLeft') go($('.nav [data-go]', read).dataset.go);
    else if (e.key === ' ' && $('#reveal') && !e.target.matches('button, a')) { e.preventDefault(); reveal(); }
  });
  addEventListener('hashchange', route);
  addEventListener('popstate', () => { if (!location.hash && current) route(); });
  route(true);

  if ('serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js');
})();
