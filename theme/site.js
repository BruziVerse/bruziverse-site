/* BruziVerse site features: theme toggle, mobile menu, search (Ctrl+K), reading tools (listen, text size, share),
   table-of-contents highlight, reading progress, back to top, blog filters + load more, lazy giscus theme. */
(() => {
  const d = document, root = d.documentElement;
  const store = { get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } },
                  set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} } };

  /* ---------- theme */
  const themeBtn = d.querySelector('.theme-btn');
  const label = t => themeBtn && themeBtn.setAttribute('aria-label', t === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
  label(root.dataset.theme);
  themeBtn && themeBtn.addEventListener('click', () => {
    const t = root.dataset.theme === 'dark' ? 'light' : 'dark';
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
    if (!index) { try { index = await (await fetch('/search.json')).json(); } catch (e) { index = []; } render(); }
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
    if (!q) { sres.innerHTML = '<div class="hint">Type to search ' + index.length + ' posts. Try “rice”, “Goa”, “AI” or “budget”.</div>'; return; }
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
    sbox.addEventListener('click', e => { if (e.target === sbox || e.target.closest('.close-s')) closeSearch(); });
    sin.addEventListener('keydown', e => {
      const links = [...sres.querySelectorAll('a')];
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault(); if (!links.length) return;
        links[sel] && links[sel].classList.remove('sel');
        sel = (sel + (e.key === 'ArrowDown' ? 1 : -1) + links.length) % links.length;
        links[sel].classList.add('sel'); links[sel].scrollIntoView({ block: 'nearest' });
      } else if (e.key === 'Enter' && links[sel]) { location.href = links[sel].href; }
    });
  }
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
    const done = () => { const t = b.innerHTML; b.textContent = 'Link copied ✓'; setTimeout(() => b.innerHTML = t, 2200); };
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

  /* ---------- blog list: filters, search, sort, load more, ?c= and ?q= */
  const list = d.getElementById('posts');
  if (list) {
    const cards = [...list.children], search = d.querySelector('.toolbar .search'), sortSel = d.querySelector('.sort');
    const more = d.getElementById('more'), none = d.getElementById('none'), note = d.getElementById('count');
    const PAGE = 24; let cat = '', shown = PAGE;
    function run() {
      const q = search.value.trim().toLowerCase(), words = q ? q.split(/\s+/) : [];
      const order = sortSel.value === 'old' ? [...cards].reverse() : sortSel.value === 'az' ? [...cards].sort((a, b) => a.dataset.t.localeCompare(b.dataset.t)) : cards;
      order.forEach(c => list.appendChild(c));
      let n = 0, vis = 0;
      order.forEach(c => {
        const ok = (!cat || c.dataset.cat === cat) && words.every(w => c.dataset.q.includes(w));
        if (ok) n++;
        const show = ok && (q || n <= shown);
        c.hidden = !show; if (show) vis++;
      });
      none.hidden = n > 0; more.hidden = !!q || vis >= n;
      note.textContent = n ? `Showing ${vis} of ${n} post${n === 1 ? '' : 's'}` : '';
      const u = new URL(location.href); cat ? u.searchParams.set('c', cat) : u.searchParams.delete('c'); q ? u.searchParams.set('q', q) : u.searchParams.delete('q');
      history.replaceState(null, '', u);
    }
    d.querySelectorAll('.filters button').forEach(b => b.addEventListener('click', () => {
      d.querySelectorAll('.filters button').forEach(x => { x.classList.remove('on'); x.setAttribute('aria-pressed', 'false'); });
      b.classList.add('on'); b.setAttribute('aria-pressed', 'true'); cat = b.dataset.c; shown = PAGE; run();
    }));
    search.addEventListener('input', () => { shown = PAGE; run(); });
    sortSel.addEventListener('change', run);
    more.addEventListener('click', () => { shown += PAGE; run(); });
    const p = new URLSearchParams(location.search);
    if (p.get('q')) search.value = p.get('q');
    const want = p.get('c');
    if (want) d.querySelectorAll('.filters button').forEach(b => { if (b.dataset.c === want) b.click(); });
    run();
  }
})();
