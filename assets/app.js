(function () {
  var root = document.documentElement;
  function current() {
    var m = (root.className.match(/mode-(en|zh|both)/) || [])[1];
    return m || 'both';
  }
  function mark(m) {
    var bs = document.querySelectorAll('[data-mode]');
    for (var i = 0; i < bs.length; i++) bs[i].setAttribute('aria-pressed', bs[i].getAttribute('data-mode') === m ? 'true' : 'false');
  }
  function set(m) {
    root.classList.remove('mode-en', 'mode-zh', 'mode-both');
    root.classList.add('mode-' + m);
    try { localStorage.setItem('st-lang', m); } catch (e) {}
    mark(m);
    var ev;
    try { ev = new Event('langchange'); } catch (e) { ev = document.createEvent('Event'); ev.initEvent('langchange', true, true); }
    document.dispatchEvent(ev);
  }
  mark(current());
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-mode]');
    if (b) set(b.getAttribute('data-mode'));
  });

  // filter for glossary / commands tables
  var q = document.getElementById('q');
  if (q) {
    var rows = Array.prototype.slice.call(document.querySelectorAll('table.filterable tbody tr'));
    var blocks = Array.prototype.slice.call(document.querySelectorAll('.cmdblock'));
    q.addEventListener('input', function () {
      var v = q.value.trim().toLowerCase();
      rows.forEach(function (r) { r.hidden = !!v && r.textContent.toLowerCase().indexOf(v) < 0; });
      blocks.forEach(function (b) { b.hidden = !!v && !b.querySelector('tbody tr:not([hidden])'); });
    });
  }

  // keep the current week visible in the sidebar
  var cur = document.querySelector('.sidebar [aria-current="page"]');
  if (cur && cur.scrollIntoView && window.innerWidth > 860) cur.scrollIntoView({ block: 'nearest' });
})();

/* ---------- Ctrl+K search palette ---------- */
(function () {
  var KINDS = {
    all: ['All', '全部'], concept: ['Notes', '知识点'], cmd: ['Commands', '命令'],
    lab: ['Labs', '实验'], quiz: ['Quiz', '自测题'], week: ['Lectures', '讲'], sec: ['Sections', '小节'], page: ['Pages', '页面']
  };
  var TABS = ['all', 'concept', 'cmd', 'lab', 'quiz'];
  var RKEY = 'st-recent';
  var box, input, list, tabsEl, countEl, items = [], sel = 0, kind = 'all', loaded = false, prepared = null;

  function lang() { var m = (document.documentElement.className.match(/mode-(en|zh|both)/) || [])[1]; return m || 'both'; }
  function L(pair) { var m = lang(); return m === 'en' ? pair[0] : m === 'zh' ? pair[1] : pair[1] + ' ' + pair[0]; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function reEsc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

  function load(cb) {
    if (window.ST_INDEX) { prep(); cb(); return; }
    if (loaded) { setTimeout(function () { load(cb); }, 50); return; }
    loaded = true;
    var s = document.createElement('script');
    s.src = 'assets/search-index.js';
    s.onload = function () { prep(); cb(); };
    s.onerror = function () { list.innerHTML = '<div class="sk-empty">Could not load the search index · 搜索索引加载失败</div>'; };
    document.head.appendChild(s);
  }
  function prep() {
    if (prepared) return;
    prepared = window.ST_INDEX.map(function (e, i) {
      return { e: e, i: i, t: (e.e + ' ' + e.z).toLowerCase(), te: e.e.toLowerCase(), c: (e.c || '').toLowerCase(),
               b: (e.b || '').toLowerCase() };
    });
  }

  function build() {
    box = document.createElement('div');
    box.className = 'sk';
    box.hidden = true;
    box.innerHTML =
      '<div class="sk-back" data-sk-close></div>' +
      '<div class="sk-panel" role="dialog" aria-modal="true" aria-label="Search">' +
      '<div class="sk-top"><svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M13 13l4 4" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>' +
      '<input class="sk-in" type="search" autocomplete="off" spellcheck="false" placeholder="搜索知识点、命令、实验、题目…  e.g. rebase · 外键 · chmod · w6 hook">' +
      '<kbd class="sk-esc" data-sk-close>Esc</kbd></div>' +
      '<div class="sk-tabs" role="tablist"></div>' +
      '<div class="sk-list" role="listbox"></div>' +
      '<div class="sk-foot"><span><kbd>↑</kbd><kbd>↓</kbd> 选择 select</span><span><kbd>Enter</kbd> 打开 open</span>' +
      '<span><kbd>Ctrl</kbd><kbd>Enter</kbd> 新标签 new tab</span><span><kbd>Tab</kbd> 切换类别 filter</span>' +
      '<span><code>w6</code> 只搜第 6 讲 week filter</span><span class="sk-count"></span></div></div>';
    document.body.appendChild(box);
    input = box.querySelector('.sk-in');
    list = box.querySelector('.sk-list');
    tabsEl = box.querySelector('.sk-tabs');
    countEl = box.querySelector('.sk-count');
    tabsEl.innerHTML = TABS.map(function (k) { return '<button type="button" data-k="' + k + '">' + L(KINDS[k]) + '</button>'; }).join('');
    box.addEventListener('click', function (e) {
      if (e.target.closest('[data-sk-close]')) { close(); return; }
      var t = e.target.closest('.sk-tabs button');
      if (t) { setKind(t.getAttribute('data-k')); input.focus(); return; }
      var a = e.target.closest('.sk-item');
      if (a) { remember(+a.getAttribute('data-i')); }
    });
    list.addEventListener('mousemove', function (e) {
      var a = e.target.closest('.sk-item');
      if (a) mark(+a.getAttribute('data-n'), false);
    });
    input.addEventListener('input', run);
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); mark(sel + 1, true); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); mark(sel - 1, true); }
      else if (e.key === 'Enter') { e.preventDefault(); go(sel, e.ctrlKey || e.metaKey || e.shiftKey); }
      else if (e.key === 'Tab') { e.preventDefault(); var j = TABS.indexOf(kind); setKind(TABS[(j + (e.shiftKey ? TABS.length - 1 : 1)) % TABS.length]); }
      else if (e.key === 'Escape') { e.preventDefault(); close(); }
    });
    document.addEventListener('langchange', function () {
      tabsEl.innerHTML = TABS.map(function (k) { return '<button type="button" data-k="' + k + '">' + L(KINDS[k]) + '</button>'; }).join('');
      setKind(kind);
    });
  }
  function setKind(k) {
    kind = k;
    var bs = tabsEl.querySelectorAll('button');
    for (var i = 0; i < bs.length; i++) bs[i].setAttribute('aria-selected', bs[i].getAttribute('data-k') === k ? 'true' : 'false');
    run();
  }

  function open() {
    if (!box) build();
    box.hidden = false;
    document.documentElement.classList.add('sk-on');
    setKind(kind);
    input.select();
    input.focus();
    load(run);
  }
  function close() {
    if (!box || box.hidden) return;
    box.hidden = true;
    document.documentElement.classList.remove('sk-on');
  }

  function score(p, toks, phrase) {
    var total = 0;
    for (var i = 0; i < toks.length; i++) {
      var t = toks[i], s = 0, k = p.t.indexOf(t);
      var bnd = /[\s\-_.:/(`$'"=]/;
      if (k === 0) s = 60;
      else if (k > 0) s = bnd.test(p.t.charAt(k - 1)) ? 42 : 30;
      if (k >= 0) {
        // whole-word hit (e.g. "ll" in "why ll is" but not in "shell") ranks higher
        var after = p.t.charAt(k + t.length), before = k ? p.t.charAt(k - 1) : ' ';
        if ((!after || bnd.test(after) || /[^\x00-\x7f]/.test(after)) && (k === 0 || bnd.test(before))) s += 25;
        else if (/^[a-z0-9]+$/.test(t) && t.length <= 3 && /[a-z0-9]/.test(after) && k > 0 && /[a-z0-9]/.test(before)) s -= 12;
      }
      if (p.c && (p.c === t || p.c.indexOf(t) === 0)) s = Math.max(s, 50);
      if (!s) {
        var b = p.b.indexOf(t);
        if (b < 0) return 0;
        s = 9 + Math.min(6, p.b.split(t).length - 2);
      }
      total += s;
    }
    if (phrase && p.te === phrase) total += 120;
    else if (phrase && p.t.indexOf(phrase) === 0) total += 50;
    else if (toks.length > 1 && phrase && p.t.indexOf(phrase) >= 0) total += 30;
    var e = p.e;
    total += { concept: 12, cmd: 8, week: 7, sec: 3, page: 4, lab: 2, quiz: -6 }[e.k] || 0;
    if (e.s) total += 3;
    return total;
  }

  function snippet(text, toks) {
    if (!text) return '';
    var low = text.toLowerCase(), at = -1;
    for (var i = 0; i < toks.length && at < 0; i++) at = low.indexOf(toks[i]);
    var start = at < 0 ? 0 : Math.max(0, at - 50);
    var s = (start > 0 ? '…' : '') + text.substr(start, 150) + (start + 150 < text.length ? '…' : '');
    return hl(s, toks);
  }
  function hl(s, toks) {
    s = esc(s);
    var ts = toks.filter(function (t) { return t; }).map(function (t) { return reEsc(esc(t)); });
    if (!ts.length) return s;
    return s.replace(new RegExp('(' + ts.join('|') + ')', 'gi'), '<mark>$1</mark>');
  }

  function recent() { try { return JSON.parse(localStorage.getItem(RKEY) || '[]'); } catch (e) { return []; } }
  function remember(i) {
    var e = window.ST_INDEX && window.ST_INDEX[i];
    if (!e) return;
    var r = recent().filter(function (h) { return h !== e.h; });
    r.unshift(e.h);
    try { localStorage.setItem(RKEY, JSON.stringify(r.slice(0, 8))); } catch (x) {}
  }

  function run() {
    if (!prepared) { list.innerHTML = '<div class="sk-empty">Loading… 加载中</div>'; return; }
    var raw = input.value.trim().toLowerCase(), week = null;
    var toks = raw.split(/\s+/).filter(function (t) {
      var m = /^(?:w|第)(\d{1,2})(?:讲)?$/.exec(t);
      if (m) { week = +m[1]; return false; }
      return !!t;
    });
    var phrase = toks.join(' ');
    var res = [];
    if (!toks.length) {
      if (week === null) {
        var hs = recent();
        hs.forEach(function (h) {
          for (var i = 0; i < prepared.length; i++) if (prepared[i].e.h === h) { res.push({ p: prepared[i], s: 0, r: 1 }); break; }
        });
        prepared.forEach(function (p) { if (p.e.k === 'week' && !p.e.s && (kind === 'all')) res.push({ p: p, s: 0 }); });
        if (kind !== 'all') prepared.forEach(function (p) { if (p.e.k === kind) res.push({ p: p, s: 0 }); });
      } else {
        prepared.forEach(function (p) {
          if (p.e.w === week && (kind === 'all' ? p.e.k !== 'quiz' : p.e.k === kind)) res.push({ p: p, s: 0 });
        });
      }
    } else {
      prepared.forEach(function (p) {
        if (kind !== 'all' && p.e.k !== kind) return;
        if (week !== null && p.e.w !== week) return;
        var s = score(p, toks, phrase);
        if (s > 0) res.push({ p: p, s: s });
      });
      res.sort(function (a, b) { return b.s - a.s || a.p.i - b.p.i; });
    }
    var total = res.length;
    res = res.slice(0, 60);
    items = res;
    countEl.textContent = toks.length || week !== null ? total + ' 条结果 results' : '';
    if (!res.length) {
      list.innerHTML = '<div class="sk-empty">没有找到 “' + esc(input.value) + '”。试试英文术语、命令名或换个关键词。<br>No match — try the English term or a command name.</div>';
      return;
    }
    var html = '', lastRecent = null;
    res.forEach(function (r, n) {
      var e = r.p.e;
      if (!toks.length && week === null) {
        var hd = r.r ? '最近打开 · Recent' : (kind === 'all' ? '按讲浏览 · Lectures' : L(KINDS[kind]));
        if (hd !== lastRecent) { html += '<div class="sk-h">' + hd + '</div>'; lastRecent = hd; }
      }
      var title = e.k === 'cmd' ? '<code>' + hl(e.e, toks) + '</code>' : hl(e.e, toks);
      var zh = e.z && e.z !== e.e ? '<span class="sk-z l-zh">' + hl(e.z, toks) + '</span>' : '';
      var meta = (e.w !== undefined ? '<span class="cw">W' + e.w + '</span>' : '') +
                 (e.t ? '<span class="cw">' + esc(e.t) + '</span>' : '') +
                 (e.c && e.k !== 'cmd' ? '<span class="sk-code">' + esc(e.c) + '</span>' : '') +
                 (e.s ? '<span class="sk-star" title="exam focus">★</span>' : '');
      var sn = toks.length && e.b ? '<div class="sk-sn">' + snippet(e.b, toks) + '</div>' : '';
      html += '<a class="sk-item' + (e.m ? ' m-' + e.m : '') + '" role="option" href="' + esc(e.h) + '" data-i="' + r.p.i + '" data-n="' + n + '">' +
        '<span class="sk-k sk-k-' + e.k + '">' + (KINDS[e.k] || ['', ''])[lang() === 'en' ? 0 : 1] + '</span>' +
        '<span class="sk-main"><span class="sk-t">' + title + zh + '</span>' + sn + '</span><span class="sk-meta">' + meta + '</span></a>';
    });
    list.innerHTML = html;
    list.scrollTop = 0;
    mark(0, false);
  }

  function mark(n, scroll) {
    var els = list.querySelectorAll('.sk-item');
    if (!els.length) return;
    sel = (n + els.length) % els.length;
    for (var i = 0; i < els.length; i++) els[i].setAttribute('aria-selected', i === sel ? 'true' : 'false');
    if (scroll) els[sel].scrollIntoView({ block: 'nearest' });
  }
  function go(n, newTab) {
    var el = list.querySelectorAll('.sk-item')[n];
    if (!el) return;
    remember(+el.getAttribute('data-i'));
    var h = el.getAttribute('href');
    if (newTab) { window.open(h, '_blank'); return; }
    close();
    var here = location.pathname.split('/').pop() || 'index.html';
    var parts = h.split('#');
    if (parts[0] === here && parts[1]) {
      if (location.hash === '#' + parts[1]) {
        var t = document.getElementById(parts[1]);
        if (t) { t.scrollIntoView(); t.classList.remove('flash'); void t.offsetWidth; t.classList.add('flash'); }
      } else location.hash = parts[1];
    } else location.href = h;
  }

  document.addEventListener('keydown', function (e) {
    var k = e.key && e.key.toLowerCase();
    if ((e.ctrlKey || e.metaKey) && k === 'k') { e.preventDefault(); if (box && !box.hidden) close(); else open(); return; }
    if (k === '/' && !e.ctrlKey && !e.metaKey && !e.altKey) {
      var t = e.target, tag = t && t.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (t && t.isContentEditable)) return;
      e.preventDefault(); open();
    }
  });
  document.addEventListener('click', function (e) { if (e.target.closest && e.target.closest('[data-sk-open]')) open(); });
  var mac = /Mac|iPhone|iPad/.test(navigator.platform || '');
  if (mac) { var ks = document.querySelectorAll('.sk-kbd'); for (var i = 0; i < ks.length; i++) ks[i].textContent = '⌘K'; }
})();
