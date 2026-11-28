/* Imibare web app: plain JavaScript, no build step. Dashboard, tutor chat with voice, revision, class and admin views. */
(function () {
  'use strict';
  const $ = (s, r) => (r || document).querySelector(s);
  const store = (kind) => ({
    get(k) { try { return window[kind].getItem(k); } catch (e) { return null; } },
    set(k, v) { try { window[kind].setItem(k, v); } catch (e) { /* private mode */ } },
    del(k) { try { window[kind].removeItem(k); } catch (e) { /* ignore */ } },
  });
  const ss = store('sessionStorage'); const ls = store('localStorage');   // token only for the open tab (shared school phones)

  const state = {
    lang: ls.get('lang') || ((navigator.language || '').startsWith('rw') ? 'rw' : 'en'),
    theme: ls.get('theme') || 'auto', voiceReply: ls.get('voiceReply') === '1',
    token: null, user: null, view: 'home', messages: [], busy: false, draft: '', pending: null,
    online: navigator.onLine, pack: null, packError: false, chapter: null, guest: false, authTab: 'in', listening: false, speaking: null,
  };
  const T = (k) => (window.I18N[state.lang] && window.I18N[state.lang][k]) ?? window.I18N.en[k] ?? k;
  const L = (o) => (o && (o[state.lang] || o.en)) || '';

  // ---------------------------------------------------------------- helpers
  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k.startsWith('on')) el.addEventListener(k.slice(2).toLowerCase(), v);
      else if (v === true) el.setAttribute(k, '');
      else el.setAttribute(k, v);
    }
    add(el, kids);
    return el;
  }
  function put(el, ...kids) { el.replaceChildren(); return add(el, kids); }
  function add(el, kids) {
    for (const k of [].concat(kids).flat(Infinity)) if (k !== null && k !== undefined && k !== false) el.append(k.nodeType ? k : document.createTextNode(String(k)));
    return el;
  }
  const P = {
    home: '<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',
    chat: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',
    book: '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 21V5"/>',
    chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    mic: '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v4"/>',
    vol: '<path d="M11 5 6 9H2v6h4l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14"/>',
    volOff: '<path d="M11 5 6 9H2v6h4l5 4z"/><path d="m22 9-6 6M16 9l6 6"/>',
    send: '<path d="M22 2 11 13M22 2l-7 20-4-9-9-4z"/>',
    flame: '<path d="M12 2c1 4 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 1-9z"/>',
    out: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
    spark: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 17l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7z"/>',
    lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    eye: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    eyeOff: '<path d="M3 3l18 18M10.6 6.1A9.8 9.8 0 0 1 12 5c6 0 10 7 10 7a17 17 0 0 1-3.2 3.9M6.6 6.7A17 17 0 0 0 2 12s4 7 10 7a9.7 9.7 0 0 0 4.4-1"/>',
    check: '<path d="M20 6 9 17l-5-5"/>', info: '<circle cx="12" cy="12" r="9"/><path d="M12 8h.01M11 12h1v5h1"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    plus: '<path d="M12 5v14M5 12h14"/>', back: '<path d="M15 18l-6-6 6-6"/>', compass: '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  };
  const ic = (n) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', 'i'); s.setAttribute('aria-hidden', 'true'); s.innerHTML = P[n]; return s; };
  let toastT;
  function toast(msg) { let t = $('.toast'); if (!t) { t = h('div', { class: 'toast', role: 'status' }); document.body.append(t); } t.textContent = msg; t.classList.add('show'); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('show'), 3200); }

  async function api(path, opts) {
    opts = opts || {};
    const headers = { 'Content-Type': 'application/json' };
    if (state.token) headers.Authorization = 'Bearer ' + state.token;
    const r = await fetch('/api' + path, { method: opts.method || 'GET', headers, body: opts.body ? JSON.stringify(opts.body) : undefined });
    let data = null; try { data = await r.json(); } catch (e) { /* no body */ }
    if (r.status === 401 && state.token && !path.startsWith('/auth/')) logout(true);
    if (!r.ok) { const err = new Error(typeof (data && data.detail) === 'string' ? data.detail : 'HTTP ' + r.status); err.status = r.status; throw err; }
    return data;
  }
  function applyTheme() { document.documentElement.dataset.theme = state.theme; }

  // ---------------------------------------------------------------- safe rich text (markdown-lite + KaTeX)
  const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  function inline(s) {
    return s.replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/(^|[^*\w])\*([^*\s][^*]*)\*(?!\*)/g, '$1<em>$2</em>')
      .replace(/\[(LB|TG|SYL) p\.(\d+)\]/g, (m, c, n) => '<span class="cite">' + c + ' p.' + n + '</span>');
  }
  function renderRich(src) {
    const maths = [];
    const s = String(src).replace(/\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\$([^$\n]+?)\$|\\\(([\s\S]+?)\\\)/g, (m, a, b, c, d) => {
      maths.push({ tex: String(a ?? b ?? c ?? d).trim(), display: a !== undefined || b !== undefined }); return '\u0000' + (maths.length - 1) + '\u0000';
    });
    const lines = esc(s).split('\n'); const out = []; let list = null; let para = [];
    const fp = () => { if (para.length) { out.push('<p>' + inline(para.join('<br>')) + '</p>'); para = []; } };
    const fl = () => { if (list) { out.push('<' + list.t + '>' + list.items.map((i) => '<li>' + inline(i) + '</li>').join('') + '</' + list.t + '>'); list = null; } };
    const cells = (r) => r.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
    for (let i = 0; i < lines.length; i++) {
      const tl = lines[i].trim(); let m;
      if (!tl) { fp(); fl(); continue; }
      if ((m = tl.match(/^#{1,4}\s+(.*)$/))) { fp(); fl(); out.push('<h4>' + inline(m[1]) + '</h4>'); continue; }
      if ((m = tl.match(/^[-*•]\s+(.*)$/))) { fp(); if (!list || list.t !== 'ul') { fl(); list = { t: 'ul', items: [] }; } list.items.push(m[1]); continue; }
      if ((m = tl.match(/^\d+[.)]\s+(.*)$/))) { fp(); if (!list || list.t !== 'ol') { fl(); list = { t: 'ol', items: [] }; } list.items.push(m[1]); continue; }
      if (tl.startsWith('|') && i + 1 < lines.length && /^\|?\s*:?-{2,}/.test(lines[i + 1].trim())) {
        fp(); fl(); const head = cells(tl); const body = []; i += 2;
        while (i < lines.length && lines[i].trim().startsWith('|')) { body.push(cells(lines[i])); i++; }
        i--;
        out.push('<div class="tablewrap"><table><thead><tr>' + head.map((c) => '<th>' + inline(c) + '</th>').join('') + '</tr></thead><tbody>' + body.map((r) => '<tr>' + r.map((c) => '<td>' + inline(c) + '</td>').join('') + '</tr>').join('') + '</tbody></table></div>'); continue;
      }
      fl(); para.push(tl);
    }
    fp(); fl();
    return out.join('').replace(/\u0000(\d+)\u0000/g, (m, i) => {
      const x = maths[+i];
      try { return window.katex ? window.katex.renderToString(x.tex, { displayMode: x.display, throwOnError: false, trust: false, strict: 'ignore' }) : esc(x.tex); } catch (e) { return esc(x.tex); }
    });
  }
  const rich = (text, tag) => { const el = h(tag || 'div'); el.innerHTML = renderRich(text); return el; };

  // ---------------------------------------------------------------- voice (Web Speech API: free, no key, depends on the browser)
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let rec = null;
  function spoken(text) {   // turn an answer into something that sounds right when read aloud
    return String(text).replace(/\[(LB|TG|SYL) p\.\d+\]/g, '').replace(/\$\$?([^$]+)\$\$?/g, (m, t) => ' ' + t
      .replace(/\\frac\{([^}]*)\}\{([^}]*)\}/g, '$1 over $2').replace(/\\sqrt\{([^}]*)\}/g, 'square root of $1').replace(/\^2/g, ' squared').replace(/\^3/g, ' cubed').replace(/\^\{?([^}\s]+)\}?/g, ' to the power $1')
      .replace(/\\times|\\cdot/g, ' times ').replace(/\\div/g, ' divided by ').replace(/\\le(q)?\b/g, ' less than or equal to ').replace(/\\ge(q)?\b/g, ' greater than or equal to ')
      .replace(/\\Rightarrow|\\to/g, ' gives ').replace(/<=/g, ' less than or equal to ').replace(/>=/g, ' greater than or equal to ').replace(/[\\{}]/g, '') + ' ')
      .replace(/[*_`#|]/g, '').replace(/\s+/g, ' ').trim();
  }
  function voiceFor(lang) { const vs = (window.speechSynthesis && speechSynthesis.getVoices()) || []; return vs.find((v) => v.lang.toLowerCase().startsWith(lang)) || null; }
  function speak(text, onend) {
    if (!('speechSynthesis' in window)) { toast(T('tts_unsupported')); return false; }
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(spoken(text));
    const want = state.lang === 'rw' ? 'rw' : 'en'; const v = voiceFor(want);
    if (state.lang === 'rw' && !v) { toast(T('tts_unsupported')); return false; }
    u.lang = state.lang === 'rw' ? 'rw-RW' : 'en-GB'; if (v) u.voice = v; u.rate = 0.97;
    u.onend = u.onerror = () => { state.speaking = null; if (onend) onend(); };
    speechSynthesis.speak(u); return true;
  }
  function stopSpeaking() { if ('speechSynthesis' in window) speechSynthesis.cancel(); state.speaking = null; }
  function listen(ta, micBtn, status, done) {
    if (!SR) { toast(T('mic_unsupported')); return; }
    if (state.listening && rec) { rec.stop(); return; }
    rec = new SR(); rec.lang = state.lang === 'rw' ? 'rw-RW' : 'en-GB'; rec.interimResults = true; rec.maxAlternatives = 1; rec.continuous = false;
    let finalText = ''; let heard = false;
    const set = (on) => { state.listening = on; micBtn.classList.toggle('on', on); status.textContent = on ? T('mic_listening') : ''; };
    rec.onstart = () => set(true);
    rec.onresult = (e) => { heard = true; let t = ''; for (const r of e.results) { t += r[0].transcript; if (r.isFinal) finalText = t; } ta.value = t; ta.dispatchEvent(new Event('input')); };
    rec.onerror = (e) => { set(false); if (e.error === 'not-allowed' || e.error === 'service-not-allowed') toast(T('mic_denied')); else if (e.error === 'no-speech') toast(T('mic_nospeech')); else if (e.error === 'language-not-supported') toast(T('mic_unsupported')); };
    rec.onend = () => { set(false); if (heard && (finalText || ta.value.trim())) done(ta.value.trim()); };
    stopSpeaking(); try { rec.start(); } catch (e) { set(false); }
  }

  // ---------------------------------------------------------------- app shell
  const NAV = () => {
    const items = [['home', 'nav_home', 'home'], ['ask', 'tab_ask', 'chat'], ['revise', 'tab_revise', 'book']];
    if (state.user && ['teacher', 'admin'].includes(state.user.role)) items.push(['cls', 'tab_class', 'chart']);
    if (state.user && state.user.role === 'admin') items.push(['admin', 'tab_admin', 'shield']);
    items.push(['profile', 'nav_profile', 'user']);
    return items;
  };
  const initials = (n) => (n || '?').trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
  const go = (v) => { state.view = v; state.chapter = null; stopSpeaking(); render(); };
  const logoEl = () => h('div', { class: 'logo' }, h('span', { class: 'mark' }, '∑'), h('span', { class: 'name' }, T('app_name')));
  function langSwitch() {
    return h('div', { class: 'lang', role: 'group', 'aria-label': T('language') }, ['en', 'rw'].map((c) => h('button', { type: 'button', 'aria-pressed': String(state.lang === c), lang: c, onclick: () => { state.lang = c; ls.set('lang', c); render(); } }, c.toUpperCase())));
  }
  function titleFor(v) {
    const n = state.user ? state.user.name.split(' ')[0] : '';
    return { home: [T('nav_home'), ''], ask: [T('tab_ask'), T('tagline')], revise: [T('revise_title'), T('revise_intro')], cls: [T('class_title'), T('subtitle_class')], admin: [T('admin_title'), T('subtitle_admin')], profile: [T('profile_title'), T('profile_sub')] }[v] || ['', n];
  }
  function render() {
    applyTheme();
    const app = $('#app'); app.replaceChildren();
    document.documentElement.lang = state.lang === 'rw' ? 'rw' : 'en'; document.title = T('app_name');
    if (!state.user && !state.guest) { app.append(authView()); return; }
    const main = h('main', { class: 'content', id: 'content' });
    const [title, sub] = titleFor(state.user ? state.view : 'revise');
    const bar = h('header', { class: 'bar' }, logoEl(), h('div', { class: 'ttl' }, h('h1', null, state.view === 'home' && state.user ? greeting() : title), sub ? h('div', { class: 'muted' }, sub) : null),
      !state.online ? h('span', { class: 'pill amber' }, T('offline_short')) : null, langSwitch());
    const items = state.user ? NAV() : [['revise', 'tab_revise', 'book']];
    const nav = (cls) => items.map(([v, k, icon]) => h('button', { class: 'nav', type: 'button', 'aria-current': state.view === v ? 'page' : null, onclick: () => go(v) }, ic(icon), h('span', null, T(k))));
    const side = h('aside', { class: 'side' }, logoEl(), nav(), h('div', { class: 'grow' }),
      state.user ? h('button', { class: 'usercard', type: 'button', onclick: () => go('profile') }, h('span', { class: 'avatar' }, initials(state.user.name)), h('div', null, h('b', null, state.user.name), h('span', null, T('role_' + state.user.role)))) : h('button', { class: 'btn full', type: 'button', onclick: () => { state.guest = false; render(); } }, T('sign_in')));
    const parts = [side, h('div', { class: 'main' }, bar, !state.online ? h('div', { class: 'banner', role: 'status' }, T('offline_banner')) : null, main), h('nav', { class: 'bottom', 'aria-label': 'Main' }, nav())];
    const shell = h('div', { class: 'shell' }, parts[0], parts[1]); shell.append(parts[2]);
    app.append(shell);
    const v = state.user ? state.view : 'revise';
    ({ home: homeView, ask: askView, revise: reviseView, cls: classView, admin: adminView, profile: profileView }[v] || homeView)(main);
  }
  function greeting() {
    const hr = new Date().getHours(); const n = state.user.name.split(' ')[0];
    const g = state.lang === 'rw' ? (hr < 12 ? T('greet_rw_m') : T('greet_rw_a')) : (hr < 12 ? T('good_morning') : hr < 18 ? T('good_afternoon') : T('good_evening'));
    return g + ', ' + n;
  }
  function logout(expired) {
    stopSpeaking(); state.token = null; state.user = null; state.guest = false; state.messages = []; state.draft = ''; state.view = 'home'; state.chapter = null; ss.del('token');
    render(); if (expired) toast(T('session_expired'));
  }

  // ---------------------------------------------------------------- auth (sign in / create account)
  function pwField(id, auto, label) {
    const inp = h('input', { type: 'password', id, autocomplete: auto, required: true, placeholder: '••••••••' });
    const eye = h('button', { class: 'eye', type: 'button', 'aria-label': T('show'), onclick: () => { const on = inp.type === 'password'; inp.type = on ? 'text' : 'password'; eye.replaceChildren(ic(on ? 'eyeOff' : 'eye')); eye.setAttribute('aria-label', on ? T('hide') : T('show')); } }, ic('eye'));
    return [h('div', { class: 'field' }, h('label', { for: id }, label), h('div', { class: 'input' }, ic('lock'), inp, eye)), inp];
  }
  function authView() {
    const reg = state.authTab === 'up';
    const err = h('div', { class: 'error', role: 'alert' });
    const uI = h('input', { type: 'text', id: 'u', autocomplete: 'username', autocapitalize: 'none', spellcheck: 'false', required: true, placeholder: 'e.g. amina.k' });
    const nI = h('input', { type: 'text', id: 'n', autocomplete: 'name', required: true, maxlength: 80 });
    const [pField, pI] = pwField('p', reg ? 'new-password' : 'current-password', T('password'));
    const btn = h('button', { class: 'btn full', type: 'submit' }, reg ? T('create_account') : T('sign_in'));
    const form = h('form', { onsubmit: async (e) => {
      e.preventDefault(); err.textContent = ''; btn.disabled = true;
      try {
        const r = reg ? await api('/auth/register', { method: 'POST', body: { username: uI.value.trim(), name: nI.value.trim(), password: pI.value } }) : await api('/auth/login', { method: 'POST', body: { username: uI.value.trim(), password: pI.value } });
        state.token = r.token; state.user = r.user; ss.set('token', r.token); state.view = 'home'; render();
      } catch (ex) {
        err.textContent = reg ? (ex.status === 409 ? T('username_taken') : ex.status === 403 ? T('signup_closed') : ex.status === 422 ? T('signup_error') : T('error_generic'))
          : (ex.status === 401 ? T('login_error') : ex.status === 429 ? T('locked') : (state.online ? T('error_generic') : T('offline_banner')));
        btn.disabled = false;
      }
    } },
      reg ? h('div', { class: 'field' }, h('label', { for: 'n' }, T('full_name')), h('div', { class: 'input' }, ic('user'), nI)) : null,
      h('div', { class: 'field' }, h('label', { for: 'u' }, T('username')), h('div', { class: 'input' }, ic('user'), uI), reg ? h('div', { class: 'hint' }, T('username_hint')) : null),
      pField, reg ? h('div', { class: 'hint', style: 'margin:-8px 0 12px' }, T('pw_hint')) : null, err, btn);
    const hero = h('section', { class: 'hero' },
      ['∑', 'π', '√', 'x²', '≠', '∫'].map((s, i) => h('span', { class: 'floaty', 'aria-hidden': 'true', style: `font-size:${60 + i * 14}px;left:${8 + i * 15}%;top:${12 + (i % 3) * 28}%;animation-delay:${i * -1.4}s` }, s)),
      logoEl(), h('div', null, h('h1', null, T('hero_title')), h('p', { class: 'lead' }, T('hero_sub')),
        h('ul', { class: 'feats' }, ['feat_1', 'feat_2', 'feat_3', 'feat_4'].map((k, i) => h('li', null, h('span', { class: 'dot' }, ic(['book', 'target', 'home', 'mic'][i])), T(k))))),
      h('div', { class: 'small', style: 'opacity:.8' }, 'REB Senior 4 Mathematics · English + Kinyarwanda'));
    const side = h('section', { class: 'formside' }, h('div', { class: 'authcard' },
      h('div', { class: 'authtop' }, langSwitch()), h('h2', null, reg ? T('create_account') : T('welcome') + '!'), h('p', { class: 'muted' }, T('tagline')),
      h('div', { class: 'seg', role: 'tablist' }, [['in', 'sign_in'], ['up', 'create_account']].map(([k, l]) => h('button', { type: 'button', role: 'tab', 'aria-selected': String(state.authTab === k), onclick: () => { state.authTab = k; render(); } }, T(l)))),
      form, h('div', { class: 'divider' }, T('or')), h('button', { class: 'btn ghost full', type: 'button', onclick: () => { state.guest = true; state.view = 'revise'; render(); } }, ic('book'), T('revise_guest')),
      h('div', { class: 'notice', style: 'margin-top:18px' }, ic('info'), h('span', null, T('ai_notice')))));
    return h('div', { class: 'auth' }, hero, side);
  }

  // ---------------------------------------------------------------- home / dashboard
  const DAY = { en: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'], rw: ['Cyu', 'Mbe', 'Kab', 'Gtu', 'Kan', 'Gnu', 'Gnd'] };
  function ringSvg(frac) {
    const R = 46; const C = 2 * Math.PI * R; const n = (t, a) => { const e = document.createElementNS('http://www.w3.org/2000/svg', t); for (const k in a) e.setAttribute(k, a[k]); return e; };
    const s = n('svg', { viewBox: '0 0 112 112', width: 112, height: 112 });
    s.append(n('circle', { cx: 56, cy: 56, r: R, fill: 'none', stroke: 'rgba(255,255,255,.25)', 'stroke-width': 10 }), n('circle', { cx: 56, cy: 56, r: R, fill: 'none', stroke: '#ffd166', 'stroke-width': 10, 'stroke-linecap': 'round', 'stroke-dasharray': C, 'stroke-dashoffset': C * (1 - Math.min(1, frac)) }));
    return s;
  }
  function homeView(main) {
    const box = h('div', { class: 'wrap' }, h('div', { class: 'skeleton' }), h('div', { class: 'skeleton' }));
    main.append(box);
    api('/me/stats').then((s) => {
      if (!box.isConnected) return;
      const today = s.week[s.week.length - 1].n; const quote = T('quotes')[new Date().getDate() % T('quotes').length];
      const q = h('input', { type: 'text', id: 'qa', maxlength: 1000, placeholder: T('quick_ask'), 'aria-label': T('quick_ask'), enterkeyhint: 'send' });
      const sendQ = (v) => { v = (v || q.value).trim(); if (!v) return; state.pending = v; go('ask'); };
      q.addEventListener('keydown', (e) => { if (e.key === 'Enter') sendQ(); });
      const status = h('div', { class: 'listening', style: 'color:#fff' });
      const mic = h('button', { class: 'iconbtn mic', type: 'button', 'aria-label': T('mic'), title: T('mic'), onclick: () => listen(q, mic, status, sendQ) }, ic('mic'));
      const max = Math.max(1, ...s.week.map((d) => d.n)); const tmax = Math.max(1, ...s.topics.map((t) => t.n));
      put(box,
        h('section', { class: 'welcome' }, h('div', { style: 'position:relative;z-index:1' },
          h('div', { class: 'chips' }, h('span', { class: 'pill' }, ic('flame'), s.streak > 0 ? s.streak + ' ' + T('streak_days') : T('streak_start')), h('span', { class: 'pill' }, ic('spark'), T('tagline'))),
          h('h1', null, quote), h('p', null, T('focus_tip')),
          h('div', { class: 'askbox' }, q, mic, h('button', { class: 'btn', type: 'button', 'aria-label': T('send_aria'), onclick: () => sendQ() }, ic('send'), h('span', { class: 'hide-sm' }, T('send')))), status),
          h('div', { class: 'ring', title: T('goal_title') }, ringSvg(today / 3), h('div', { class: 'num' }, h('div', null, Math.min(today, 3) + '/3', h('small', null, T('goal_title')))))),
        h('div', { class: 'grid stats' }, [['chat', 'brand', s.total, 'stat_questions'], ['check', 'mint', s.answered, 'stat_answered'], ['flame', 'amber', s.streak, 'stat_streak'], ['compass', 'pink', s.topics_count, 'stat_topics']]
          .map(([i, c, v, k]) => h('div', { class: 'card stat' }, h('div', { class: 'ico ' + c }, ic(i)), h('div', null, h('b', null, v), h('span', null, T(k)))))),
        h('div', { class: 'grid two' },
          h('div', { class: 'card' }, h('h2', null, T('this_week')), h('div', { class: 'bars' }, s.week.map((d, i) => h('div', { class: 'col' }, h('em', null, d.n || ''), h('div', { class: 'b' + (i === 6 ? ' on' : ''), style: 'height:' + (d.n ? 12 + 78 * d.n / max : 4) + '%' }), h('span', null, DAY[state.lang][new Date(d.day + 'T12:00:00').getDay()]))))),
          h('div', { class: 'card' }, h('h2', null, T('my_topics')), s.topics.length ? s.topics.map((t) => h('div', { style: 'margin-bottom:12px' }, h('div', { class: 'small', style: 'display:flex;justify-content:space-between;gap:8px' }, h('b', null, t.topic), h('span', { class: 'muted' }, t.n)), h('div', { class: 'meter' }, h('i', { style: 'width:' + Math.round(100 * t.n / tmax) + '%' })))) : h('div', { class: 'empty' }, T('start_asking')))),
        h('div', { class: 'grid two' },
          h('div', { class: 'card' }, h('h2', null, T('recent')), s.recent.length ? s.recent.map((r) => h('div', { class: 'row' }, h('span', { class: 'q', title: r.question }, r.question), h('button', { class: 'btn ghost sm', type: 'button', onclick: () => sendQ(r.question) }, T('ask_again')))) : h('div', { class: 'empty' }, T('start_asking'))),
          h('button', { class: 'card promo', type: 'button', style: 'text-align:left;cursor:pointer', onclick: () => go('revise') }, h('div', { class: 'ico' }, ic('book')), h('div', null, h('h3', null, T('continue_title')), h('p', { class: 'muted', style: 'margin:4px 0 0' }, T('continue_text'))))));
    }).catch((e) => { console.error(e); if (box.isConnected) put(box, h('div', { class: 'card empty' }, state.online ? T('error_generic') : T('offline_banner'), h('div', { style: 'margin-top:14px' }, h('button', { class: 'btn', type: 'button', onclick: () => go('revise') }, T('tab_revise'))))); });
  }

  // ---------------------------------------------------------------- ask (chat with voice)
  const sourceName = (c) => T('src_' + c);
  function sourcesRow(m) {
    const used = [...new Set([...m.text.matchAll(/\[(LB|TG|SYL) p\.(\d+)\]/g)].map((x) => x[1] + ' p.' + x[2]))];
    if (!used.length) return null;
    return h('div', { class: 'sources' }, used.map((label) => { const c = (m.citations || []).find((x) => x.label === label); const [code, pg] = [label.split(' ')[0], label.split('p.')[1]];
      return h('span', { class: 'source' }, ic('book'), sourceName(code) + ', ' + T('page') + ' ' + pg + (c && c.topic ? ' · ' + c.topic : '')); }));
  }
  function actionsRow(m) {
    const row = h('div', { class: 'actions' });
    const spk = h('button', { type: 'button', 'aria-pressed': 'false', onclick: () => {
      if (state.speaking === m) { stopSpeaking(); spk.setAttribute('aria-pressed', 'false'); spk.replaceChildren(ic('vol'), T('speak')); return; }
      stopSpeaking(); if (speak(m.text, () => { spk.setAttribute('aria-pressed', 'false'); spk.replaceChildren(ic('vol'), T('speak')); })) { state.speaking = m; spk.setAttribute('aria-pressed', 'true'); spk.replaceChildren(ic('volOff'), T('stop')); } } }, ic('vol'), T('speak'));
    row.append(spk);
    if (m.history_id) {
      const done = (txt) => { row.querySelectorAll('.rate').forEach((b) => b.remove()); row.append(h('span', { class: 'small muted' }, txt)); };
      if (m.rated) done(m.rated === 'wrong' ? T('wrong_thanks') : T('thanks'));
      else {
        const rate = (rating) => async () => { try { await api('/feedback', { method: 'POST', body: { history_id: m.history_id, rating } }); m.rated = rating; done(rating === 'wrong' ? T('wrong_thanks') : T('thanks')); } catch (e) { /* offline */ } };
        row.append(h('button', { class: 'rate', type: 'button', onclick: rate('helpful') }, T('helpful')), h('button', { class: 'rate', type: 'button', onclick: rate('wrong') }, T('looks_wrong')));
      }
    }
    return row;
  }
  function bubble(m) {
    const declined = m.role === 'assistant' && m.grounded === false && !m.error;
    const body = h('div', { class: 'bubble' });
    if (m.role === 'user' || m.error) body.textContent = m.text;
    else { if (declined) body.append(h('div', { class: 'tag' }, 'ⓘ ' + T('not_in_book'))); body.append(rich(m.text)); }
    const col = h('div', { class: 'col' }, body);
    if (m.role === 'assistant' && !m.error) { if (m.grounded && m.citations) { const s = sourcesRow(m); if (s) col.append(s); } col.append(actionsRow(m)); }
    return h('div', { class: 'msg ' + m.role + (declined ? ' declined' : '') }, m.role === 'assistant' ? h('div', { class: 'av' }, ic('spark')) : null, col);
  }
  const scrollDown = () => { const el = $('#msgs'); if (el) el.scrollTop = el.scrollHeight; };
  function addMsg(m) { state.messages.push(m); const box = $('#msgs'); if (box && state.view === 'ask') { const e = $('#intro'); if (e) e.remove(); box.append(bubble(m)); scrollDown(); } }
  function setBusy(b) { state.busy = b; const s = $('#send'); if (s) s.disabled = b; }
  async function send(text) {
    text = (text || '').trim(); if (!text || state.busy) return;
    if (!state.online) { addMsg({ role: 'assistant', text: T('offline_ask'), error: true }); return; }
    const hist = state.messages.filter((m) => !m.error).slice(-6).map((m) => ({ role: m.role, content: m.text }));
    addMsg({ role: 'user', text }); setBusy(true);
    const th = h('div', { class: 'msg assistant', id: 'thinking' }, h('div', { class: 'av' }, ic('spark')), h('div', { class: 'col' }, h('div', { class: 'bubble', role: 'status' }, h('span', { class: 'dots', 'aria-hidden': 'true' }, h('i'), h('i'), h('i')), ' ', T('thinking'))));
    const box = $('#msgs'); if (box) { box.append(th); scrollDown(); }
    try {
      const r = await api('/ask', { method: 'POST', body: { question: text, lang: state.lang, history: hist } });
      th.remove(); const m = { role: 'assistant', text: r.answer, grounded: r.grounded, citations: r.citations, history_id: r.history_id }; addMsg(m);
      if (state.voiceReply) { if (speak(m.text)) state.speaking = m; }
    } catch (e) { th.remove(); if (e.status !== 401) addMsg({ role: 'assistant', text: e.status === 429 ? T('rate_limit') : T('error_generic'), error: true }); }
    finally { setBusy(false); }
  }
  function askView(main) {
    const msgs = h('div', { class: 'msgs', id: 'msgs', role: 'log', 'aria-label': T('tab_ask') });
    if (!state.messages.length) {
      msgs.append(h('div', { id: 'intro' }, h('div', { class: 'msg assistant' }, h('div', { class: 'av' }, ic('spark')), h('div', { class: 'col' }, h('div', { class: 'bubble' }, h('b', null, T('hello_name') + ' ' + state.user.name.split(' ')[0] + '! '), T('tutor_hi')))),
        h('div', { class: 'starters' }, window.I18N[state.lang].starters.map((q) => h('button', { class: 'chip', type: 'button', onclick: () => send(q) }, q))),
        h('div', { class: 'notice', style: 'margin:18px 0 0 48px' }, ic('info'), h('span', null, T('ai_notice')))));
    } else state.messages.forEach((m) => msgs.append(bubble(m)));
    const ta = h('textarea', { id: 'q', rows: 1, maxlength: 1000, enterkeyhint: 'send', placeholder: T('ask_placeholder'), 'aria-label': T('ask_placeholder') });
    ta.value = state.draft;
    const grow = () => { ta.style.height = 'auto'; ta.style.height = Math.min(ta.scrollHeight, 140) + 'px'; };
    ta.addEventListener('input', () => { state.draft = ta.value; grow(); });
    const fire = (v) => { ta.value = ''; state.draft = ''; grow(); send(v); };
    ta.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); fire(ta.value); } });
    const status = h('div', { class: 'listening', 'aria-live': 'polite' });
    const mic = h('button', { class: 'iconbtn mic', type: 'button', 'aria-label': T('mic'), title: T('mic'), onclick: () => listen(ta, mic, status, fire) }, ic('mic'));
    const sendBtn = h('button', { class: 'btn', id: 'send', type: 'button', 'aria-label': T('send_aria'), onclick: () => fire(ta.value) }, ic('send'), h('span', { class: 'hide-sm' }, T('send')));
    sendBtn.disabled = state.busy;
    const vr = h('button', { class: 'btn ghost sm', type: 'button', 'aria-pressed': String(state.voiceReply), title: T('read_answers'), onclick: () => { state.voiceReply = !state.voiceReply; ls.set('voiceReply', state.voiceReply ? '1' : '0'); if (!state.voiceReply) stopSpeaking(); vr.setAttribute('aria-pressed', String(state.voiceReply)); vr.style.borderColor = state.voiceReply ? 'var(--brand)' : ''; } }, ic('vol'), T('read_answers'));
    vr.style.borderColor = state.voiceReply ? 'var(--brand)' : '';
    main.append(h('div', { class: 'chat' }, h('div', { class: 'chat-tools' }, vr, h('button', { class: 'btn ghost sm', type: 'button', onclick: () => { stopSpeaking(); state.messages = []; render(); } }, ic('plus'), T('new_chat'))),
      msgs, status, h('div', { class: 'composer' }, ta, mic, sendBtn)));
    main.style.paddingBottom = '12px'; if (state.messages.length) scrollDown();
    if (state.pending) { const p = state.pending; state.pending = null; setTimeout(() => send(p), 150); }
  }

  // ---------------------------------------------------------------- revise (works offline)
  async function loadPack() { if (state.pack || state.packError) return; try { const r = await fetch('content/pack.json'); if (!r.ok) throw new Error(); state.pack = await r.json(); } catch (e) { state.packError = true; } }
  const sourceLine = (src) => { const m = /^(LB|TG|SYL) p\.(\d+)/.exec(src || ''); return m ? sourceName(m[1]) + ', ' + T('page') + ' ' + m[2] : (src || ''); };
  function reviseView(main) {
    const box = h('div', { class: 'wrap' }, h('div', { class: 'skeleton' })); main.append(box);
    loadPack().then(() => {
      if (!box.isConnected) return;
      const pack = state.pack;
      if (!pack || !pack.chapters || !pack.chapters.length) { put(box, h('p', null, T('chapters_none'))); return; }
      const notes = []; if (pack.demo) notes.push(T('demo_note')); if (state.lang === 'rw' && !pack.reviewed) notes.push(T('draft_note'));
      const noteEl = notes.length ? h('div', { class: 'notice', style: 'margin-bottom:16px' }, ic('info'), h('span', null, notes.join(' '))) : null;
      const ch = state.chapter !== null ? pack.chapters.find((c) => c.id === state.chapter) : null;
      if (!ch) { put(box, noteEl, h('div', { class: 'cards' }, pack.chapters.map((c) => h('button', { class: 'chapter', type: 'button', onclick: () => { state.chapter = c.id; render(); } }, h('span', { class: 'pill', style: 'align-self:flex-start' }, ic('book'), T('tab_revise')), h('b', null, L(c.title)), h('span', { class: 'muted small' }, sourceLine(c.source)))))); return; }
      put(box, h('button', { class: 'btn ghost sm', type: 'button', onclick: () => { state.chapter = null; render(); } }, ic('back'), T('back')),
        h('h1', { style: 'margin:16px 0 4px' }, L(ch.title)), h('div', { class: 'muted small', style: 'margin-bottom:16px' }, sourceLine(ch.source)), noteEl,
        h('div', { class: 'card' }, h('h2', null, T('key_points')), h('ul', null, (ch.points || []).map((p) => { const li = h('li'); li.innerHTML = renderRich(L(p)).replace(/^<p>|<\/p>$/g, ''); return li; }))),
        h('h2', { style: 'margin-top:22px' }, T('practice')), h('p', { class: 'muted small' }, T('try_first')),
        (ch.questions || []).map((q) => {
          const hint = h('div', { class: 'reveal', hidden: true }, rich(L(q.hint))); const ans = h('div', { class: 'reveal', hidden: true }, rich(L(q.answer)));
          return h('div', { class: 'qa' }, rich(L(q.q)), h('div', { style: 'display:flex;gap:8px;flex-wrap:wrap;margin-top:10px' },
            h('button', { class: 'btn ghost sm', type: 'button', onclick: () => { hint.hidden = !hint.hidden; } }, T('show_hint')), h('button', { class: 'btn ghost sm', type: 'button', onclick: () => { ans.hidden = !ans.hidden; } }, T('show_answer'))), hint, ans);
        }));
    });
  }

  // ---------------------------------------------------------------- teacher and admin
  const statCard = (i, c, v, k) => h('div', { class: 'card stat' }, h('div', { class: 'ico ' + c }, ic(i)), h('div', null, h('b', null, v), h('span', null, T(k))));
  function classView(main) {
    const box = h('div', { class: 'wrap' }, h('div', { class: 'skeleton' })); main.append(box);
    Promise.all([api('/teacher/summary'), api('/teacher/flagged'), api('/settings')]).then(([s, flagged, st]) => {
      if (!box.isConnected) return;
      const max = Math.max(1, ...s.topics.map((t) => t.n));
      const sw = h('input', { type: 'checkbox', id: 'ho', checked: st.hints_only, onchange: async (e) => { try { await api('/settings', { method: 'PUT', body: { hints_only: e.target.checked } }); } catch (x) { e.target.checked = !e.target.checked; } } });
      put(box, h('p', { class: 'muted small' }, T('privacy_note')), h('div', { class: 'grid stats', style: 'margin-top:0' }, statCard('chat', 'brand', s.total, 'total_q'), statCard('user', 'sky', s.learners, 'learners'), statCard('check', 'mint', s.answered, 'answered_q'), statCard('info', 'amber', s.declined, 'declined_q')),
        h('div', { class: 'grid two' },
          h('div', { class: 'card' }, h('h2', null, T('top_topics')), s.topics.length ? s.topics.map((t) => h('div', { style: 'margin-bottom:12px' }, h('div', { class: 'small', style: 'display:flex;justify-content:space-between' }, h('b', null, t.topic), h('span', { class: 'muted' }, t.n)), h('div', { class: 'meter' }, h('i', { style: 'width:' + Math.round(100 * t.n / max) + '%' })))) : h('div', { class: 'empty' }, T('nothing_yet'))),
          h('div', null, h('div', { class: 'card' }, h('div', { class: 'switch' }, h('label', { for: 'ho' }, T('hints_only')), sw), h('div', { class: 'hint' }, T('hints_help'))),
            h('h2', { style: 'margin:20px 0 12px' }, T('flagged')), flagged.length ? flagged.map((f) => h('div', { class: 'flag' }, h('b', null, f.question), rich(f.answer.slice(0, 400)), f.note ? h('div', { class: 'muted small' }, '“' + f.note + '”') : null)) : h('div', { class: 'card empty' }, T('nothing_yet')))));
    }).catch(() => { if (box.isConnected) put(box, h('div', { class: 'error' }, T('error_generic'))); });
  }
  function adminView(main) {
    const box = h('div', { class: 'wrap' }, h('div', { class: 'skeleton' })); main.append(box);
    const load = () => Promise.all([api('/admin/users'), api('/admin/stats')]).then(([users, stats]) => {
      if (!box.isConnected) return;
      const msg = h('div', { role: 'status' });
      const f = { username: h('input', { type: 'text', id: 'nu', autocapitalize: 'none', autocomplete: 'off' }), name: h('input', { type: 'text', id: 'nn', autocomplete: 'off' }), role: h('select', { id: 'nr' }, ['student', 'teacher', 'admin'].map((r) => h('option', { value: r }, T('role_' + r)))), pw: h('input', { type: 'password', id: 'np', autocomplete: 'new-password' }) };
      const form = h('form', { onsubmit: async (e) => { e.preventDefault(); msg.className = ''; msg.textContent = '';
        try { await api('/admin/users', { method: 'POST', body: { username: f.username.value, name: f.name.value, role: f.role.value, password: f.pw.value } }); toast(T('user_created')); await load(); }
        catch (x) { msg.className = 'error'; msg.textContent = x.status === 409 ? x.message : (x.status === 422 ? T('username_hint') + ' / ' + T('pw_hint') : T('error_generic')); } } },
        [['nu', 'username', f.username, 'username_hint'], ['nn', 'display_name', f.name], ['nr', 'role', f.role], ['np', 'password', f.pw, 'pw_hint']].map(([id, k, el, hint]) => h('div', { class: 'field' }, h('label', { for: id }, T(k)), el, hint ? h('div', { class: 'hint' }, T(hint)) : null)), msg, h('button', { class: 'btn', type: 'submit' }, ic('plus'), T('create')));
      const roles = Object.fromEntries(stats.users_by_role.map((r) => [r.role, r.n]));
      put(box, h('div', { class: 'grid stats', style: 'margin-top:0' }, statCard('user', 'brand', stats.users_by_role.reduce((a, r) => a + r.n, 0), 'accounts_total'), statCard('chat', 'mint', stats.questions, 'total_q'), statCard('book', 'sky', roles.student || 0, 'role_student'), statCard('shield', 'amber', (roles.teacher || 0) + (roles.admin || 0), 'role_teacher')),
        h('div', { class: 'notice', style: 'margin-top:16px' }, ic('info'), h('span', null, T('registration_note'))),
        h('div', { class: 'grid two' },
          h('div', { class: 'card' }, h('h2', null, T('users')), users.map((u) => h('div', { class: 'row' }, h('span', { style: 'display:flex;gap:12px;align-items:center;min-width:0' }, h('span', { class: 'avatar' }, initials(u.display_name)), h('span', null, h('b', null, u.display_name), h('div', { class: 'muted small' }, u.username + ' · ' + T('role_' + u.role)))),
            u.id === state.user.id ? null : h('button', { class: 'btn ghost sm', type: 'button', onclick: async () => { await api('/admin/users/' + u.id + '/active', { method: 'POST', body: { active: !u.active } }); load(); } }, u.active ? T('disable') : T('enable'))))),
          h('div', null, h('div', { class: 'card' }, h('h2', null, T('add_user')), form),
            h('div', { class: 'card', style: 'margin-top:16px' }, h('h2', null, T('by_model')), stats.by_provider.length ? stats.by_provider.map((p) => h('div', { class: 'row' }, h('span', null, p.provider + ' · ' + p.n + ' ' + T('questions_n')), h('span', { class: 'muted' }, T('avg_time') + ': ' + p.avg_latency + ' s'))) : h('div', { class: 'empty' }, T('nothing_yet'))))));
    }).catch(() => { if (box.isConnected) put(box, h('div', { class: 'error' }, T('error_generic'))); });
    load();
  }

  // ---------------------------------------------------------------- profile
  function profileView(main) {
    const u = state.user;
    const nameI = h('input', { type: 'text', id: 'pn', value: u.name, maxlength: 80 });
    const cur = pwField('cp', 'current-password', T('current_pw')); const nw = pwField('npw', 'new-password', T('new_pw'));
    const perr = h('div', { role: 'alert' });
    const themeBtn = (k, l) => h('button', { type: 'button', 'aria-pressed': String(state.theme === k), onclick: () => { state.theme = k; ls.set('theme', k); render(); } }, T(l));
    put(main, h('div', { class: 'wrap' },
      h('div', { class: 'heading' }, h('div', { class: 'avatar lg' }, initials(u.name)), h('div', null, h('h1', null, u.name), h('div', { style: 'margin-top:6px' }, h('span', { class: 'pill' }, T('role_' + u.role)), ' ', h('span', { class: 'muted small' }, '@' + u.username)))),
      h('div', { class: 'profile' },
        h('div', { class: 'card' }, h('h2', null, T('display_name')), h('div', { class: 'field' }, nameI),
          h('button', { class: 'btn', type: 'button', onclick: async () => { try { const r = await api('/me', { method: 'PUT', body: { name: nameI.value.trim() } }); state.user = Object.assign(state.user, r); toast(T('saved')); render(); } catch (e) { toast(T('error_generic')); } } }, ic('check'), T('save')),
          h('h2', { style: 'margin-top:26px' }, T('language')), h('div', { style: 'margin-bottom:22px' }, langSwitch()),
          h('h2', null, T('theme')), h('div', { class: 'seg3' }, themeBtn('auto', 'theme_auto'), themeBtn('light', 'theme_light'), themeBtn('dark', 'theme_dark')),
          h('h2', { style: 'margin-top:26px' }, T('voice')), h('div', { class: 'switch' }, h('label', { for: 'vr' }, T('voice_reply')), h('input', { type: 'checkbox', id: 'vr', checked: state.voiceReply, onchange: (e) => { state.voiceReply = e.target.checked; ls.set('voiceReply', e.target.checked ? '1' : '0'); } }))),
        h('div', { class: 'card' }, h('h2', null, T('security')), h('form', { onsubmit: async (e) => { e.preventDefault(); perr.className = ''; perr.textContent = '';
          try { await api('/me/password', { method: 'POST', body: { current: cur[1].value, new: nw[1].value } }); cur[1].value = ''; nw[1].value = ''; toast(T('pw_changed')); }
          catch (x) { perr.className = 'error'; perr.textContent = x.status === 400 ? T('pw_wrong') : x.status === 422 ? T('pw_hint') : x.status === 429 ? T('locked') : T('error_generic'); } } },
          cur[0], nw[0], h('div', { class: 'hint', style: 'margin:-8px 0 12px' }, T('pw_hint')), perr, h('button', { class: 'btn', type: 'submit' }, ic('lock'), T('change_pw'))),
          h('hr', { style: 'border:0;border-top:1px solid var(--line);margin:24px 0' }), h('button', { class: 'btn danger full', type: 'button', onclick: () => logout(false) }, ic('out'), T('sign_out'))))));
  }

  // ---------------------------------------------------------------- start
  async function init() {
    applyTheme();
    window.addEventListener('online', () => { state.online = true; render(); toast(T('online_again')); });
    window.addEventListener('offline', () => { state.online = false; render(); });
    if ('speechSynthesis' in window) speechSynthesis.getVoices();
    const tok = ss.get('token');
    if (tok) { state.token = tok; try { state.user = await api('/me'); } catch (e) { if (e.status === 401) state.token = null; } }
    render();
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => { /* offline mode unavailable */ });
  }
  init();
})();
