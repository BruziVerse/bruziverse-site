/* BruziVerse site features: theme toggle, mobile menu, search palette (Ctrl+K), reading tools (listen, text size, share),
   table-of-contents highlight, reading progress, back to top, blog filters + infinite scroll, lazy giscus theme.
   v3 (20-12-2026): saved posts, reading history + continue reading, surprise me, carousel, topic tabs, video and picture
   lightboxes, quote sharing, focus mode, helpful votes, keyboard shortcuts, install as an app, scroll reveal. */
(() => {
  const d = document, root = d.documentElement;
  const store = { get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } },
                  set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} } };
  root.classList.add('js');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const jget = (k, def) => { try { return JSON.parse(store.get(k)) || def; } catch (e) { return def; } };
  const jset = (k, v) => store.set(k, JSON.stringify(v));
  const escA = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  /* toast messages (copied, saved, ...) */
  const toastBox = d.createElement('div'); toastBox.className = 'toasts'; toastBox.setAttribute('role', 'status'); toastBox.setAttribute('aria-live', 'polite');
  d.body.appendChild(toastBox);
  function toast(msg, action) {
    const t = d.createElement('div'); t.className = 'toast'; t.textContent = msg;
    if (action) { const b = d.createElement('button'); b.type = 'button'; b.textContent = action.label; b.onclick = () => { action.run(); t.remove(); }; t.appendChild(b); }
    toastBox.appendChild(t); requestAnimationFrame(() => t.classList.add('show'));
    setTimeout(() => { t.classList.remove('show'); setTimeout(() => t.remove(), 400); }, action ? 7000 : 2600);
  }
  /* the post index (titles, pictures, topics) is loaded once, when a feature first needs it */
  let indexP = null;
  const getIndex = () => indexP || (indexP = fetch('/search.json').then(r => r.json()).catch(() => []));

  /* ---------- theme */
  // user 20-12-2026: dark by default; once a reader picks a theme it stays, and nothing else may switch it
  const themeBtn = d.querySelector('.theme-btn');
  const label = t => themeBtn && themeBtn.setAttribute('aria-label', t === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
  let theme = store.get('bv-theme') === 'light' ? 'light' : 'dark';
  const tc = d.querySelector('meta[name=theme-color]');
  root.dataset.theme = theme; label(theme); if (tc) tc.content = theme === 'dark' ? '#0b0716' : '#faf8ff';
  new MutationObserver(() => { if (root.dataset.theme !== theme) root.dataset.theme = theme; })
    .observe(root, { attributes: true, attributeFilter: ['data-theme'] });
  themeBtn && themeBtn.addEventListener('click', () => {
    const t = theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    root.dataset.theme = t; store.set('bv-theme', t); label(t);
    d.querySelector('meta[name=theme-color]').content = t === 'dark' ? '#0b0716' : '#faf8ff';
    const f = d.querySelector('iframe.giscus-frame');
    f && f.contentWindow.postMessage({ giscus: { setConfig: { theme: t === 'dark' ? 'transparent_dark' : 'light' } } }, 'https://giscus.app');
  });

  /* ---------- mobile menu */
  const menuBtn = d.querySelector('.menu-btn'), nav = d.querySelector('.nav');
  menuBtn && menuBtn.addEventListener('click', () => menuBtn.setAttribute('aria-expanded', nav.classList.toggle('open')));

  /* ---------- back to top + reading progress */
  const top = d.querySelector('.to-top'), bar = d.getElementById('progress');
  addEventListener('scroll', () => {
    top && top.classList.toggle('show', scrollY > 700);
    if (bar) { const h = root; bar.style.transform = 'scaleX(' + (h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight)) + ')'; }
  }, { passive: true });
  top && top.addEventListener('click', () => scrollTo({ top: 0, behavior: 'smooth' }));

  /* ---------- search modal */
  const sbox = d.querySelector('.sbox'), sin = sbox && sbox.querySelector('input'), sres = sbox && sbox.querySelector('.res');
  let index = null, sel = 0, opener = null;
  const escH = s => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const mark = (s, words) => { let h = escH(s); words.forEach(w => { if (w.length > 1) h = h.replace(new RegExp('(' + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'ig'), '<mark>$1</mark>'); }); return h; };
  async function openSearch() {
    if (!sbox) return;
    opener = d.activeElement;
    sbox.classList.add('open'); d.body.style.overflow = 'hidden'; sin.value = ''; sin.focus(); render();
    if (!index) { index = await getIndex(); render(); }
  }
  function closeSearch() { sbox.classList.remove('open'); d.body.style.overflow = ''; opener && opener.focus && opener.focus(); }
  // keep keyboard focus inside the open search dialog
  sbox && sbox.addEventListener('keydown', e => {
    if (e.key !== 'Tab') return;
    const f = [...sbox.querySelectorAll('input, button, a[href]')].filter(x => x.offsetParent !== null);
    if (!f.length) return;
    if (e.shiftKey && d.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
    else if (!e.shiftKey && d.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
  });
  function render() {
    const q = sin.value.trim().toLowerCase();
    if (!index) { sres.innerHTML = '<div class="hint">Loading…</div>'; return; }
    if (!q) {
      const recent = jget('bv-recent', []);
      sres.innerHTML = '<div class="hint">Type to search ' + index.length + ' posts. Try “rice”, “Goa”, “AI” or “budget”.</div>' +
        (recent.length ? '<div class="qa"><span>Recent</span>' + recent.map(r => `<button type="button" data-q="${escA(r)}">${escA(r)}</button>`).join('') + '</div>' : '') +
        '<div class="qa"><span>Quick</span><button type="button" data-act="random">🎲 Surprise me</button><button type="button" data-act="saved">🔖 Saved posts</button><button type="button" data-act="theme">🌓 Switch theme</button><button type="button" data-act="keys">⌨ Shortcuts</button></div>';
      return;
    }
    const words = q.split(/\s+/);
    const hits = index.map(p => {
      const t = p.t.toLowerCase(), all = (p.t + ' ' + p.e + ' ' + p.c + ' ' + p.k).toLowerCase();
      if (!words.every(w => all.includes(w))) return null;
      return [p, words.reduce((s, w) => s + (t.includes(w) ? 3 : 0) + (p.k.toLowerCase().includes(w) ? 1 : 0), 0)];
    }).filter(Boolean).sort((a, b) => b[1] - a[1]).slice(0, 14);
    sel = 0;
    sres.innerHTML = hits.length ? hits.map(([p], i) => `<a href="${p.u}" class="${i ? '' : 'sel'}" style="--c:${p.col}"><span class="c">${escH(p.c)}</span><br>${mark(p.t, words)}<small>${mark(p.e, words)}</small></a>`).join('')
      : '<div class="hint">No posts found. Try a shorter word.</div>';
  }
  if (sbox) {
    sin.addEventListener('input', render);
    sbox.addEventListener('click', e => {
      if (e.target === sbox || e.target.closest('.close-s')) return closeSearch();
      const qb = e.target.closest('[data-q]'); if (qb) { sin.value = qb.dataset.q; sin.focus(); return render(); }
      const ab = e.target.closest('[data-act]'); if (ab) { closeSearch(); actions[ab.dataset.act] && actions[ab.dataset.act](); return; }
      if (e.target.closest('.res a')) rememberQuery();
    });
    sin.addEventListener('keydown', e => {
      const links = [...sres.querySelectorAll('a')];
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault(); if (!links.length) return;
        links[sel] && links[sel].classList.remove('sel');
        sel = (sel + (e.key === 'ArrowDown' ? 1 : -1) + links.length) % links.length;
        links[sel].classList.add('sel'); links[sel].scrollIntoView({ block: 'nearest' });
      } else if (e.key === 'Enter' && links[sel]) { rememberQuery(); location.href = links[sel].href; }
    });
  }
  function rememberQuery() { const q = sin.value.trim(); if (q.length < 2) return; jset('bv-recent', [q, ...jget('bv-recent', []).filter(x => x !== q)].slice(0, 5)); }
  d.querySelectorAll('.search-btn').forEach(b => b.addEventListener('click', openSearch));
  d.addEventListener('keydown', e => {
    if ((e.key === 'k' && (e.ctrlKey || e.metaKey)) || (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(d.activeElement.tagName))) { e.preventDefault(); openSearch(); }
    else if (e.key === 'Escape' && sbox && sbox.classList.contains('open')) closeSearch();
  });

  /* ---------- article tools */
  const prose = d.querySelector('.post-main .prose');
  if (prose) {
    // text size
    const sizes = [16, 17, 18, 19, 20, 22];
    let si = sizes.indexOf(+store.get('bv-size'));
    const apply = () => { if (si >= 0) root.style.setProperty('--prose-size', sizes[si] + 'px'); };
    apply();
    d.querySelectorAll('[data-size]').forEach(b => b.addEventListener('click', () => {
      const cur = si >= 0 ? si : sizes.indexOf(parseInt(getComputedStyle(root).getPropertyValue('--prose-size')) || 18);
      si = Math.max(0, Math.min(sizes.length - 1, (cur < 0 ? 2 : cur) + (+b.dataset.size)));
      store.set('bv-size', sizes[si]); apply();
    }));
    // listen (browser text-to-speech; nothing is sent anywhere)
    const lb = d.querySelector('.listen');
    if (lb && 'speechSynthesis' in window) {
      const synth = speechSynthesis; let speaking = false;
      const lbl = lb.querySelector('.lbl');
      lb.addEventListener('click', () => {
        if (speaking) { synth.cancel(); speaking = false; lb.setAttribute('aria-pressed', 'false'); lbl.textContent = 'Listen'; return; }
        const text = [...prose.querySelectorAll('h2,h3,p,li,summary')].map(n => n.innerText.trim()).filter(Boolean);
        const voices = synth.getVoices(); const v = voices.find(x => x.lang === 'en-IN') || voices.find(x => /^en/.test(x.lang));
        synth.cancel();
        text.forEach((t, i) => { const u = new SpeechSynthesisUtterance(t); if (v) u.voice = v; u.rate = 1;
          if (i === text.length - 1) u.onend = () => { speaking = false; lb.setAttribute('aria-pressed', 'false'); lbl.textContent = 'Listen'; };
          synth.speak(u); });
        speaking = true; lb.setAttribute('aria-pressed', 'true'); lbl.textContent = 'Stop';
      });
      addEventListener('pagehide', () => synth.cancel());
    } else if (lb) lb.remove();
    // native share sheet on phones
    d.querySelectorAll('.native-share').forEach(b => {
      if (navigator.share) b.addEventListener('click', () => navigator.share({ title: d.title, url: location.href }).catch(() => {}));
      else b.remove();
    });
    // table of contents: highlight the section being read
    const tocLinks = [...d.querySelectorAll('.post-side .toc a')];
    if (tocLinks.length && 'IntersectionObserver' in window) {
      const map = new Map(tocLinks.map(a => [a.getAttribute('href').slice(1), a]));
      const io = new IntersectionObserver(es => es.forEach(e => {
        if (e.isIntersecting) { tocLinks.forEach(a => a.classList.remove('on')); const a = map.get(e.target.id); a && a.classList.add('on'); }
      }), { rootMargin: '-15% 0px -70% 0px' });
      prose.querySelectorAll('h2[id]').forEach(h => io.observe(h));
    }
  }
  d.querySelectorAll('.print-btn').forEach(b => b.addEventListener('click', () => print()));
  d.querySelectorAll('.copy-link').forEach(b => b.addEventListener('click', () => {
    const done = () => toast('Link copied ✓');
    navigator.clipboard ? navigator.clipboard.writeText(location.href).then(done, done) : done();
  }));

  /* ---------- offline support + instant repeat visits (service worker) */
  if ('serviceWorker' in navigator && location.protocol === 'https:') {
    addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(() => {}));
  }

  /* ---------- comments: load giscus with the current theme only when the reader reaches them */
  const cm = d.getElementById('giscus');
  if (cm) {
    const load = () => { const s = d.createElement('script'); s.src = 'https://giscus.app/client.js'; s.async = true; s.crossOrigin = 'anonymous';
      Object.entries(cm.dataset).forEach(([k, v]) => s.setAttribute('data-' + k.replace(/[A-Z]/g, m => '-' + m.toLowerCase()), v));
      s.setAttribute('data-theme', root.dataset.theme === 'light' ? 'light' : 'transparent_dark'); cm.appendChild(s); };
    if ('IntersectionObserver' in window) { const io = new IntersectionObserver(es => { if (es[0].isIntersecting) { io.disconnect(); load(); } }, { rootMargin: '600px' }); io.observe(cm); }
    else load();
  }

  /* ---------- saved posts + reading history (this browser only) */
  const saved = () => jget('bv-saved', []);
  const hist = () => jget('bv-hist', []);
  const readSet = () => new Set(jget('bv-read', []));
  const badge = d.querySelector('.saved-btn .badge');
  function paintSaved() {
    const s = new Set(saved());
    d.querySelectorAll('[data-slug] > .save, .save-post').forEach(b => {
      const slug = b.classList.contains('save-post') ? (d.querySelector('article.post') || {}).dataset.slug : b.parentNode.dataset.slug;
      const on = s.has(slug); b.setAttribute('aria-pressed', on); b.classList.toggle('on', on);
      const l = b.querySelector('.lbl'); if (l) l.textContent = on ? 'Saved' : 'Save';
    });
    if (badge) { badge.textContent = s.size; badge.hidden = !s.size; }
    const r = readSet(); d.querySelectorAll('.card[data-slug]').forEach(c => c.classList.toggle('is-read', r.has(c.dataset.slug)));
  }
  function toggleSave(slug, title) {
    if (!slug) return;
    const s = saved(), i = s.indexOf(slug);
    if (i >= 0) { s.splice(i, 1); jset('bv-saved', s); paintSaved(); toast('Removed from saved', { label: 'Undo', run: () => toggleSave(slug, title) }); }
    else { s.unshift(slug); jset('bv-saved', s.slice(0, 300)); paintSaved(); toast('Saved for later 🔖', { label: 'View', run: () => openDrawer('saved') }); }
  }
  d.addEventListener('click', e => {
    const b = e.target.closest('[data-slug] > .save'); if (b) { e.preventDefault(); toggleSave(b.parentNode.dataset.slug); return; }
    const sp = e.target.closest('.save-post'); if (sp) { const a = d.querySelector('article.post'); a && toggleSave(a.dataset.slug, a.dataset.t); }
  });
  paintSaved();
  addEventListener('storage', e => { if (/^bv-(saved|read)$/.test(e.key)) paintSaved(); });

  /* drawer: saved posts and history */
  const drawer = d.createElement('div'); drawer.className = 'drawer'; drawer.setAttribute('role', 'dialog'); drawer.setAttribute('aria-modal', 'true'); drawer.setAttribute('aria-label', 'Your reading');
  drawer.innerHTML = '<div class="dpanel"><div class="dhead"><div class="dtabs" role="tablist"><button type="button" role="tab" data-t="saved">🔖 Saved</button><button type="button" role="tab" data-t="hist">🕘 History</button></div><button type="button" class="icon-btn dclose" aria-label="Close">✕</button></div><div class="dlist"></div><p class="dnote">Kept in this browser only. Nothing is sent anywhere.</p></div>';
  d.body.appendChild(drawer);
  let dTab = 'saved', dOpener = null;
  const row = (p, extra) => `<li><a href="${escA(p.u)}" style="--c:${escA(p.col)}"><span class="di">${p.i ? `<img src="${escA(p.i)}" alt="" loading="lazy">` : escA(p.ic)}</span><span class="dt"><small>${escA(p.ic)} ${escA(p.c)}</small>${escA(p.t)}${extra || ''}</span></a><button type="button" class="drm" data-s="${escA(p.s)}" aria-label="Remove">✕</button></li>`;
  async function paintDrawer() {
    d.querySelectorAll('.dtabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.t === dTab));
    const list = drawer.querySelector('.dlist'), idx = await getIndex(), by = new Map(idx.map(p => [p.s, p]));
    if (dTab === 'saved') {
      const items = saved().map(s => by.get(s)).filter(Boolean);
      list.innerHTML = items.length ? '<ul>' + items.map(p => row(p)).join('') + '</ul>'
        : '<div class="empty">No saved posts yet. Tap the 🔖 on any post to keep it here for later.</div>';
    } else {
      const items = hist().map(h => [by.get(h.s), h]).filter(x => x[0]);
      list.innerHTML = items.length ? '<ul>' + items.map(([p, h]) => row(p, `<i class="bar"><b style="width:${Math.round(h.p * 100)}%"></b></i>`)).join('') + '</ul><button type="button" class="link-btn dclear">Clear history</button>'
        : '<div class="empty">Posts you read will show up here, with how far you got.</div>';
    }
  }
  function openDrawer(tab) { dTab = tab || dTab; dOpener = d.activeElement; drawer.classList.add('open'); d.body.style.overflow = 'hidden'; paintDrawer(); drawer.querySelector('.dclose').focus(); }
  function closeDrawer() { drawer.classList.remove('open'); d.body.style.overflow = ''; dOpener && dOpener.focus && dOpener.focus(); }
  drawer.addEventListener('click', e => {
    if (e.target === drawer || e.target.closest('.dclose')) return closeDrawer();
    const t = e.target.closest('.dtabs button'); if (t) { dTab = t.dataset.t; return paintDrawer(); }
    const rm = e.target.closest('.drm');
    if (rm) { const k = dTab === 'saved' ? 'bv-saved' : 'bv-hist'; const v = jget(k, []);
      jset(k, dTab === 'saved' ? v.filter(x => x !== rm.dataset.s) : v.filter(x => x.s !== rm.dataset.s)); paintSaved(); paintDrawer(); }
    if (e.target.closest('.dclear')) { jset('bv-hist', []); paintDrawer(); renderResume(); }
  });
  d.querySelectorAll('.saved-btn').forEach(b => b.addEventListener('click', () => openDrawer(saved().length || !hist().length ? 'saved' : 'hist')));

  /* surprise me: a random post you haven't read yet */
  async function randomPost() {
    const idx = await getIndex(), r = readSet(), here = location.pathname;
    const pool = idx.filter(p => !r.has(p.s) && p.u !== here); const list = pool.length ? pool : idx;
    if (!list.length) return; toast('🎲 Opening a surprise…'); location.href = list[Math.floor(Math.random() * list.length)].u;
  }
  d.querySelectorAll('.random-btn').forEach(b => b.addEventListener('click', randomPost));

  /* ---------- post page: history, continue reading, time left, quote sharing, pictures, focus, helpful */
  const post = d.querySelector('article.post');
  if (post && prose) {
    const slug = post.dataset.slug, mins = +post.dataset.m || 1, pill = post.querySelector('.left-pill');
    const prev = hist().find(h => h.s === slug);
    let best = prev ? prev.p : 0, tmr = 0;
    const where = () => { const r = prose.getBoundingClientRect(); return Math.min(1, Math.max(0, (innerHeight * .6 - r.top) / r.height)); };
    function saveHist() {
      const p = where(); best = Math.max(best, p);
      const h = hist().filter(x => x.s !== slug); h.unshift({ s: slug, p: Math.round(p * 100) / 100, at: Date.now() }); jset('bv-hist', h.slice(0, 60));
      if (best > .8) { const r = readSet(); if (!r.has(slug)) { r.add(slug); jset('bv-read', [...r].slice(-1000)); } }
    }
    addEventListener('scroll', () => {
      const p = where(), left = Math.ceil(mins * (1 - p));
      if (pill) { pill.textContent = p > .98 ? 'Finished ✓' : left + ' min left'; pill.classList.toggle('show', p > .03 && scrollY > 300); }
      clearTimeout(tmr); tmr = setTimeout(saveHist, 400);
    }, { passive: true });
    setTimeout(saveHist, 3000);
    if (prev && prev.p > .1 && prev.p < .92 && !location.hash) {
      toast(`Continue where you left off (${Math.round(prev.p * 100)}%)`, { label: 'Jump there', run: () => {
        const r = prose.getBoundingClientRect(); scrollTo({ top: scrollY + r.top + r.height * prev.p - innerHeight * .6, behavior: reduce ? 'auto' : 'smooth' }); } });
    }
    // select text in the post to copy or share it as a quote
    const pop = d.createElement('div'); pop.className = 'qpop'; pop.hidden = true;
    pop.innerHTML = '<button type="button" data-q="copy">Copy quote</button><button type="button" data-q="x">Share on X</button><button type="button" data-q="wa">WhatsApp</button>';
    d.body.appendChild(pop);
    let qtext = '';
    d.addEventListener('selectionchange', () => {
      const sel = getSelection(), t = sel && sel.toString().trim();
      if (!t || t.length < 12 || !prose.contains(sel.anchorNode)) { pop.hidden = true; return; }
      qtext = t.length > 240 ? t.slice(0, 237) + '…' : t;
      const r = sel.getRangeAt(0).getBoundingClientRect();
      pop.hidden = false; pop.style.top = (scrollY + r.top - pop.offsetHeight - 10) + 'px';
      pop.style.left = Math.max(10, Math.min(innerWidth - pop.offsetWidth - 10, r.left + r.width / 2 - pop.offsetWidth / 2)) + 'px';
    });
    pop.addEventListener('mousedown', e => e.preventDefault());
    pop.addEventListener('click', e => {
      const k = (e.target.closest('[data-q]') || {}).dataset; if (!k) return;
      const text = `“${qtext}”`, url = location.origin + location.pathname;
      if (k.q === 'copy') { const ok = () => toast('Quote copied ✓'); navigator.clipboard ? navigator.clipboard.writeText(text + ' ' + url).then(ok, ok) : ok(); }
      else open(k.q === 'x' ? `https://x.com/intent/post?text=${encodeURIComponent(text)}&url=${encodeURIComponent(url)}&via=BruziVerse`
        : `https://wa.me/?text=${encodeURIComponent(text + ' ' + url)}`, '_blank', 'noopener');
      pop.hidden = true;
    });
    // pictures open full size
    prose.querySelectorAll('img').forEach(img => { if (!img.closest('a')) { img.classList.add('zoomable'); img.tabIndex = 0; img.setAttribute('role', 'button'); img.setAttribute('aria-label', 'View picture full size'); } });
    prose.addEventListener('click', e => { const img = e.target.closest('img.zoomable'); if (img) openBox(`<img src="${escA(img.currentSrc || img.src)}" alt="${escA(img.alt)}">`, 'pic'); });
    prose.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('img.zoomable')) e.target.click(); });
    // focus mode: just the words
    d.querySelectorAll('.focus-btn').forEach(b => b.addEventListener('click', toggleFocus));
    // was this helpful? (a GoatCounter event: counted, no cookies, nothing personal)
    const hp = d.querySelector('.helpful');
    if (hp) {
      const voted = jget('bv-votes', {});
      const done = () => { hp.querySelectorAll('button').forEach(b => b.hidden = true); hp.querySelector('.thanks').hidden = false; };
      if (voted[slug]) done();
      hp.addEventListener('click', e => {
        const b = e.target.closest('[data-v]'); if (!b) return;
        try { window.goatcounter && goatcounter.count && goatcounter.count({ path: `helpful-${b.dataset.v}/${slug}`, title: 'Helpful: ' + b.dataset.v, event: true }); } catch (x) {}
        voted[slug] = b.dataset.v; jset('bv-votes', voted); done();
      });
    }
  }
  function toggleFocus() {
    const on = d.body.classList.toggle('focus');
    d.querySelectorAll('.focus-btn').forEach(b => b.setAttribute('aria-pressed', on));
    toast(on ? 'Focus mode on. Press F or Esc to leave.' : 'Focus mode off');
  }

  /* ---------- lightbox (videos and pictures) */
  const box = d.createElement('div'); box.className = 'lbox'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', 'Viewer');
  box.innerHTML = '<div class="lin"></div><button type="button" class="icon-btn lclose" aria-label="Close">✕</button>';
  d.body.appendChild(box);
  let bOpener = null;
  function openBox(htmlStr, kind) { bOpener = d.activeElement; box.querySelector('.lin').innerHTML = htmlStr; box.dataset.k = kind; box.classList.add('open'); d.body.style.overflow = 'hidden'; box.querySelector('.lclose').focus(); }
  function closeBox() { box.classList.remove('open'); box.querySelector('.lin').innerHTML = ''; d.body.style.overflow = ''; bOpener && bOpener.focus && bOpener.focus(); }
  box.addEventListener('click', e => { if (e.target === box || e.target.closest('.lclose')) closeBox(); });
  d.querySelectorAll('.vid[data-yt]').forEach(v => v.addEventListener('click', e => {
    if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault();
    openBox(`<iframe src="https://www.youtube-nocookie.com/embed/${encodeURIComponent(v.dataset.yt)}?autoplay=1&rel=0&modestbranding=1" title="${escA(v.textContent.trim())}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe><a class="lyt" href="${escA(v.href)}" target="_blank" rel="noopener">Open on YouTube ↗</a>`, 'vid');
  }));

  /* ---------- home: rotating topic word, counters, carousel, topic tabs, continue reading */
  const rot = d.querySelector('.rotator');
  if (rot && !reduce) {
    const words = rot.dataset.words.split('|'); let wi = 0;
    setInterval(() => { rot.classList.add('out'); setTimeout(() => { wi = (wi + 1) % words.length; rot.textContent = words[wi]; rot.classList.remove('out'); }, 300); }, 2400);
  }
  const counters = d.querySelectorAll('[data-count]');
  if (counters.length && 'IntersectionObserver' in window && !reduce) {
    const cio = new IntersectionObserver(es => es.forEach(e => {
      if (!e.isIntersecting) return; cio.unobserve(e.target);
      const el = e.target, end = +el.dataset.count, start = end > 1900 ? end - 9 : 0, t0 = performance.now();
      const step = t => { const k = Math.min(1, (t - t0) / 1200), v = Math.round(start + (end - start) * (1 - Math.pow(1 - k, 3))); el.textContent = v; if (k < 1) requestAnimationFrame(step); };
      requestAnimationFrame(step);
    }), { threshold: .6 });
    counters.forEach(c => cio.observe(c));
  }
  const rail = d.querySelector('.rail');
  if (rail) {
    const slides = [...rail.children], dots = d.querySelector('.dots');
    dots.innerHTML = slides.map(() => '<i></i>').join('');
    const cur = () => Math.round(rail.scrollLeft / Math.max(1, slides[0].offsetWidth + 20));
    const go = i => { const s = slides[(i + slides.length) % slides.length]; rail.scrollTo({ left: s.offsetLeft - rail.offsetLeft, behavior: reduce ? 'auto' : 'smooth' }); };
    const mark = () => [...dots.children].forEach((x, i) => x.classList.toggle('on', i === Math.min(cur(), slides.length - 1)));
    rail.addEventListener('scroll', () => requestAnimationFrame(mark), { passive: true }); mark();
    d.querySelector('.rail-nav .prev').addEventListener('click', () => go(cur() - 1));
    d.querySelector('.rail-nav .next').addEventListener('click', () => go(cur() + 1));
    rail.addEventListener('keydown', e => { if (e.key === 'ArrowRight') { e.preventDefault(); go(cur() + 1); } else if (e.key === 'ArrowLeft') { e.preventDefault(); go(cur() - 1); } });
    let hold = false; ['pointerenter', 'focusin', 'touchstart'].forEach(ev => rail.addEventListener(ev, () => hold = true, { passive: true }));
    ['pointerleave', 'focusout'].forEach(ev => rail.addEventListener(ev, () => hold = false));
    if (!reduce) setInterval(() => { if (!hold && !d.hidden && rail.getBoundingClientRect().top < innerHeight) go(cur() + 1 >= slides.length ? 0 : cur() + 1); }, 6500);
  }
  const tabs = [...d.querySelectorAll('.tabs [role=tab]')];
  if (tabs.length) {
    const pick = (t, focus) => {
      tabs.forEach(x => { const on = x === t; x.setAttribute('aria-selected', on); x.tabIndex = on ? 0 : -1; d.getElementById(x.getAttribute('aria-controls')).hidden = !on; });
      if (focus) t.focus(); t.scrollIntoView({ block: 'nearest', inline: 'center', behavior: reduce ? 'auto' : 'smooth' });
    };
    tabs.forEach((t, i) => {
      t.addEventListener('click', () => pick(t));
      t.addEventListener('keydown', e => { const k = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (k) { e.preventDefault(); pick(tabs[(i + k + tabs.length) % tabs.length], true); }
        else if (e.key === 'Home') { e.preventDefault(); pick(tabs[0], true); } else if (e.key === 'End') { e.preventDefault(); pick(tabs[tabs.length - 1], true); } });
    });
  }
  const resume = d.getElementById('resume');
  async function renderResume() {
    if (!resume) return;
    const h = hist().filter(x => x.p < .92).slice(0, 4);
    if (!h.length) { resume.hidden = true; return; }
    const idx = await getIndex(), by = new Map(idx.map(p => [p.s, p])), items = h.map(x => [by.get(x.s), x]).filter(x => x[0]);
    if (!items.length) { resume.hidden = true; return; }
    resume.querySelector('.resume-row').innerHTML = items.map(([p, x]) => `<a class="resume" href="${escA(p.u)}" style="--c:${escA(p.col)}"><span class="di">${p.i ? `<img src="${escA(p.i)}" alt="" loading="lazy">` : escA(p.ic)}</span><span class="dt"><small>${escA(p.ic)} ${escA(p.c)} · ${Math.max(1, Math.ceil(p.m * (1 - x.p)))} min left</small>${escA(p.t)}<i class="bar"><b style="width:${Math.round(x.p * 100)}%"></b></i></span></a>`).join('');
    resume.hidden = false;
  }
  renderResume();

  /* ---------- reveal on scroll + spotlight on cards */
  if ('IntersectionObserver' in window && !reduce) {
    const rio = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); rio.unobserve(e.target); } }), { rootMargin: '0px 0px -8% 0px' });
    d.querySelectorAll('.reveal').forEach(el => rio.observe(el));
  } else d.querySelectorAll('.reveal').forEach(el => el.classList.add('in'));
  d.addEventListener('pointermove', e => {
    const c = e.target.closest && e.target.closest('.card, .slide'); if (!c) return;
    const r = c.getBoundingClientRect(); c.style.setProperty('--mx', (e.clientX - r.left) + 'px'); c.style.setProperty('--my', (e.clientY - r.top) + 'px');
  }, { passive: true });

  /* ---------- install as an app (Android Chrome / desktop) */
  let installEvt = null;
  addEventListener('beforeinstallprompt', e => { e.preventDefault(); installEvt = e; d.querySelectorAll('.install-btn').forEach(b => b.hidden = false); });
  d.querySelectorAll('.install-btn').forEach(b => b.addEventListener('click', async () => {
    if (!installEvt) return; installEvt.prompt(); const r = await installEvt.userChoice.catch(() => ({}));
    if (r.outcome === 'accepted') { toast('BruziVerse is on your home screen 🎉'); d.querySelectorAll('.install-btn').forEach(x => x.hidden = true); } installEvt = null;
  }));

  /* ---------- keyboard shortcuts */
  const keys = d.createElement('div'); keys.className = 'lbox keys'; keys.setAttribute('role', 'dialog'); keys.setAttribute('aria-modal', 'true'); keys.setAttribute('aria-label', 'Keyboard shortcuts');
  keys.innerHTML = '<div class="kpanel"><h2>Keyboard shortcuts</h2><dl>' + [['/ or Ctrl K', 'Search'], ['R', 'Surprise me (random post)'], ['B', 'Saved posts and history'], ['S', 'Save this post'], ['F', 'Focus mode'], ['J / K', 'Older / newer post'], ['G then H', 'Home'], ['?', 'This list'], ['Esc', 'Close']].map(([k, v]) => `<div><dt>${k.split(' ').map(x => /^(or|then|\/)$/.test(x) ? x : `<kbd>${x}</kbd>`).join(' ')}</dt><dd>${v}</dd></div>`).join('') +
    '</dl><button type="button" class="btn small kclose">Close</button></div>';
  d.body.appendChild(keys);
  const openKeys = () => { keys.classList.add('open'); keys.querySelector('.kclose').focus(); };
  keys.addEventListener('click', e => { if (e.target === keys || e.target.closest('.kclose')) keys.classList.remove('open'); });
  d.querySelectorAll('.keys-btn').forEach(b => b.addEventListener('click', openKeys));
  const actions = { random: randomPost, saved: () => openDrawer('saved'), theme: () => themeBtn && themeBtn.click(), keys: openKeys };
  let gPressed = 0;
  d.addEventListener('keydown', e => {
    if (e.key === 'Escape') { if (sbox && sbox.classList.contains('open')) return; if (box.classList.contains('open')) closeBox(); else if (drawer.classList.contains('open')) closeDrawer(); else if (keys.classList.contains('open')) keys.classList.remove('open'); else if (d.body.classList.contains('focus')) toggleFocus(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey || /INPUT|TEXTAREA|SELECT/.test(d.activeElement.tagName) || d.activeElement.isContentEditable) return;
    if ([sbox, drawer, box, keys].some(x => x && x.classList.contains('open'))) return;
    const k = e.key.toLowerCase();
    if (k === 'g') { gPressed = Date.now(); return; }
    if (k === 'h' && Date.now() - gPressed < 900) { location.href = '/'; return; }
    const pager = d.querySelector('.pager');
    const map = { r: randomPost, b: () => openDrawer(), '?': openKeys,
      s: () => { const sp = d.querySelector('.save-post'); sp && sp.click(); }, f: () => { post && toggleFocus(); },
      j: () => { const a = pager && pager.querySelector('a.next'); a && (location.href = a.href); },
      k: () => { const a = pager && pager.querySelector('a:not(.next)'); a && (location.href = a.href); } };
    const fn = map[e.key === '?' ? '?' : k]; if (fn) { e.preventDefault(); fn(); }
  });
  // keep keyboard focus inside whichever dialog is open
  [drawer, box, keys].forEach(dlg => dlg.addEventListener('keydown', e => {
    if (e.key !== 'Tab') return;
    const f = [...dlg.querySelectorAll('a[href], button, iframe, [tabindex]')].filter(x => x.offsetParent !== null);
    if (!f.length) return;
    if (e.shiftKey && d.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
    else if (!e.shiftKey && d.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
  }));

  /* ---------- shop: digital / merch filter, size picks, screenshots full size, notify me */
  const shopF = d.querySelectorAll('.shopf button');
  if (shopF.length) {
    shopF.forEach(b => b.addEventListener('click', () => {
      shopF.forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', x === b); });
      d.querySelectorAll('[data-k]').forEach(el => { if (el.closest('.shopf')) return; el.hidden = !!b.dataset.k && el.dataset.k !== b.dataset.k; });
      const g = d.querySelector('.grid.merch'); if (g) g.hidden = b.dataset.k === 'digital';
    }));
    d.querySelectorAll('.opts').forEach(g => g.addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b) return;
      g.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b));
      const n = g.closest('.mcard').querySelector('.notify');
      if (n) n.href = n.href.replace(/(subject=)[^&]*/, '$1' + encodeURIComponent('Notify me: ' + n.dataset.name + ' (' + b.textContent + ')'));
    }));
    d.querySelectorAll('.shot').forEach(s => s.addEventListener('click', () => { const i = s.querySelector('img'); openBox(`<img src="${escA(i.currentSrc || i.src)}" alt="${escA(i.alt)}">`, 'pic'); }));
  }

  /* ---------- blog list: filters, search, sort, saved / unread, grid or list, endless scroll, ?c= and ?q= */
  const list = d.getElementById('posts');
  if (list) {
    const cards = [...list.children], search = d.querySelector('.toolbar .search'), sortSel = d.querySelector('.sort');
    const more = d.getElementById('more'), none = d.getElementById('none'), note = d.getElementById('count');
    const onlySaved = d.getElementById('only-saved'), hideRead = d.getElementById('hide-read');
    const PAGE = 24; let cat = '', shown = PAGE;
    function run() {
      const q = search.value.trim().toLowerCase(), words = q ? q.split(/\s+/) : [];
      const sv = onlySaved && onlySaved.getAttribute('aria-pressed') === 'true' ? new Set(saved()) : null;
      const rd = hideRead && hideRead.getAttribute('aria-pressed') === 'true' ? readSet() : null;
      const order = sortSel.value === 'old' ? [...cards].reverse() : sortSel.value === 'az' ? [...cards].sort((a, b) => a.dataset.t.localeCompare(b.dataset.t))
        : sortSel.value === 'short' ? [...cards].sort((a, b) => (+a.dataset.m) - (+b.dataset.m)) : cards;
      order.forEach(c => list.appendChild(c));
      let n = 0, vis = 0;
      order.forEach(c => {
        const ok = (!cat || c.dataset.cat === cat) && words.every(w => c.dataset.q.includes(w)) && (!sv || sv.has(c.dataset.slug)) && (!rd || !rd.has(c.dataset.slug));
        if (ok) n++;
        const show = ok && (q || n <= shown);
        c.hidden = !show; if (show) vis++;
      });
      none.hidden = n > 0; more.hidden = !!q || vis >= n;
      note.textContent = n ? `Showing ${vis} of ${n} post${n === 1 ? '' : 's'}` : '';
      const u = new URL(location.href); cat ? u.searchParams.set('c', cat) : u.searchParams.delete('c'); q ? u.searchParams.set('q', q) : u.searchParams.delete('q');
      history.replaceState(null, '', u);
    }
    d.querySelectorAll('.filters:not(.mine) button').forEach(b => b.addEventListener('click', () => {
      d.querySelectorAll('.filters:not(.mine) button').forEach(x => { x.classList.remove('on'); x.setAttribute('aria-pressed', 'false'); });
      b.classList.add('on'); b.setAttribute('aria-pressed', 'true'); cat = b.dataset.c; shown = PAGE; run();
    }));
    [onlySaved, hideRead].forEach(b => b && b.addEventListener('click', () => { const on = b.getAttribute('aria-pressed') !== 'true'; b.setAttribute('aria-pressed', on); b.classList.toggle('on', on); shown = PAGE; run(); }));
    search.addEventListener('input', () => { shown = PAGE; run(); });
    sortSel.addEventListener('change', run);
    more.addEventListener('click', () => { shown += PAGE; run(); });
    if ('IntersectionObserver' in window) new IntersectionObserver(es => { if (es[0].isIntersecting && !more.hidden) { shown += PAGE; run(); } }, { rootMargin: '500px' }).observe(more);
    const setView = v => { list.classList.toggle('as-list', v === 'list'); d.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', b.dataset.view === v)); store.set('bv-view', v); };
    d.querySelectorAll('[data-view]').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));
    setView(store.get('bv-view') || 'grid');
    const p = new URLSearchParams(location.search);
    if (p.get('q')) search.value = p.get('q');
    const want = p.get('c');
    if (want) d.querySelectorAll('.filters:not(.mine) button').forEach(b => { if (b.dataset.c === want) b.click(); });
    if (p.get('saved') && onlySaved) onlySaved.click();
    run();
  }
})();
