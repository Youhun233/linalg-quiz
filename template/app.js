/* 线性代数判断题题库 · 前端逻辑（无依赖，离线可用） */
(function () {
  'use strict';

  const DATA = window.QB;
  if (!DATA) { document.body.innerHTML = '<p style="padding:2rem">数据未加载：缺少 data.js</p>'; return; }

  const Q = DATA.questions;
  const KB = DATA.knowledge;
  const byId = Object.fromEntries(Q.map(q => [q.id, q]));
  const kbByName = Object.fromEntries(KB.map(e => [e.name, e]));
  const STORE_KEY = 'linalg-qb-state-v1';

  /* ---------------------------------------------------------------- 状态 */
  const state = {
    get() { try { return JSON.parse(localStorage.getItem(STORE_KEY) || '{}'); } catch (e) { return {}; } },
    set(o) { try { localStorage.setItem(STORE_KEY, JSON.stringify(o)); } catch (e) { /* 隐私模式忽略 */ } },
  };
  let marks = state.get();

  /* ------------------------------------------------------------ 数学渲染 */
  function readBlock(s, i) {
    let depth = 0, j = i;
    for (; j < s.length; j++) {
      if (s[j] === '{') depth++;
      else if (s[j] === '}') { depth--; if (depth === 0) break; }
    }
    return { inner: s.slice(i + 1, j), next: j + 1 };
  }

  function matrixHTML(inner) {
    const rows = inner.split('|').map(r => r.split(','));
    let html = '<span class="mat"><table>';
    for (const row of rows) {
      html += '<tr>' + row.map(c => '<td>' + cellHTML(c.trim()) + '</td>').join('') + '</tr>';
    }
    return html + '</table></span>';
  }

  /** 单元格：把 a/b 这种分数排成上下结构，其余走普通渲染。 */
  function cellHTML(text) {
    const frac = text.match(/^(.*?)(?:^|[^\d])(\d+)\/(\d+)$/);
    if (frac && /^[\d\s+\-−·]*$/.test(text.replace(/\d+\/\d+$/, ''))) {
      const m = text.match(/^(.*?)(\d+)\/(\d+)$/);
      if (m) {
        return (m[1] ? render(m[1]) : '') +
          '<span class="frac"><i>' + m[2] + '</i><b>' + m[3] + '</b></span>';
      }
    }
    return render(text);
  }

  function render(text) {
    let out = '', i = 0, s = String(text);
    while (i < s.length) {
      if (s.startsWith('{M:', i)) {
        const { inner, next } = readBlock(s, i);
        out += matrixHTML(inner.slice(2));
        i = next;
      } else if ((s[i] === '^' || s[i] === '_') && s[i + 1] === '{') {
        const { inner, next } = readBlock(s, i + 1);
        const tag = s[i] === '^' ? 'sup' : 'sub';
        out += '<' + tag + '>' + render(inner) + '</' + tag + '>';
        i = next;
      } else if (s[i] === '&') { out += '&amp;'; i++; }
      else if (s[i] === '<') { out += '&lt;'; i++; }
      else if (s[i] === '>') { out += '&gt;'; i++; }
      else { out += s[i]; i++; }
    }
    return out;
  }

  /* ---------------------------------------------------------------- 工具 */
  const $ = sel => document.querySelector(sel);
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html != null) n.innerHTML = html;
    return n;
  };
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  /* ---------------------------------------------------------------- 站点配置 */
  function siteCfg() {
    return window.SITE || { title: '复习题库', subtitle: '复习', sources: [], kbTitle: '知识库' };
  }

  function sourceLabel(key) {
    const s = siteCfg().sources.find(x => x.key === key);
    return s ? s.label : key;
  }

  function applySiteConfig() {
    const cfg = siteCfg();
    if (cfg.title) document.title = cfg.title;
    const h1 = document.querySelector('.brand h1');
    if (h1 && cfg.title) h1.textContent = cfg.title;
    const sub = $('#subtitle');
    if (sub && cfg.subtitle) sub.textContent = cfg.subtitle;

    // 题库来源下拉
    const srcSel = $('#source');
    if (srcSel) {
      while (srcSel.options.length > 1) srcSel.remove(1);
      cfg.sources.forEach(s => {
        const o = document.createElement('option');
        o.value = s.key;
        o.textContent = s.label;
        srcSel.appendChild(o);
      });
    }

    // 刷题题库下拉（带题数）
    const psSel = $('#psSource');
    if (psSel) {
      psSel.innerHTML = '';
      const counts = {};
      if (window.QBANK) counts.judge = (window.QBANK.questions || []).length;
      if (window.SCAN) counts.scan = (window.SCAN.questions || []).length;
      const total = Object.values(counts).reduce((a, b) => a + b, 0);
      const oAll = document.createElement('option');
      oAll.value = 'all';
      oAll.textContent = '全部（' + total + '）';
      psSel.appendChild(oAll);
      cfg.sources.forEach(s => {
        if (!counts[s.key]) return;
        const o = document.createElement('option');
        o.value = s.key;
        o.textContent = s.label + '（' + counts[s.key] + '）';
        psSel.appendChild(o);
      });
    }
  }

  /* ---------------------------------------------------------------- 题库 */
  const filters = { text: '', source: '', scope: '', type: '', status: '' };

  /** 张宇题的「做没做」：选择题按对错，解答题看过答案记为已做（不计对错）。 */
  function scanStatus(q) {
    const m = scanMarks[q.id];
    if (!m) return '';
    if (m.seen) return 'right';
    return m.correct ? 'right' : 'wrong';
  }

  /** 把两套题库统一成一种条目，便于同一列表里筛选、排序、渲染。 */
  function bankItems() {
    const out = [];
    for (const q of Q) {
      out.push({
        src: 'judge', id: q.id, no: q.no, type: 'judge',
        chapters: q.chapters, status: marks[q.id] || '',
        hay: (q.stem + ' ' + q.topics.join(' ') + ' ' + q.chapters.join(' ')).toLowerCase(),
        ref: q,
      });
    }
    if (SCAN) {
      for (const q of SCAN.questions) {
        out.push({
          src: 'scan', id: q.id, no: q.no, type: q.type, lec: q.lec,
          chapters: [], status: scanStatus(q),
          hay: ('第' + q.lec + '讲 ' + q.no + ' ' + q.type + ' ' + (q.tags || []).join(' ')).toLowerCase(),
          ref: q,
        });
      }
    }
    return out;
  }

  function matchItem(it) {
    if (filters.source && it.src !== filters.source) return false;
    if (filters.type && it.type !== filters.type) return false;
    if (filters.scope) {
      if (filters.scope.startsWith('ch:')) {
        if (it.src !== 'judge' || !it.chapters.includes(filters.scope.slice(3))) return false;
      } else if (filters.scope.startsWith('lec:')) {
        if (it.src !== 'scan' || it.lec !== Number(filters.scope.slice(4))) return false;
      }
    }
    if (filters.status === 'todo' && it.status) return false;
    if (filters.status === 'right' && it.status !== 'right') return false;
    if (filters.status === 'wrong' && it.status !== 'wrong') return false;
    if (filters.text && !it.hay.includes(filters.text.toLowerCase())) return false;
    return true;
  }

  function questionCard(q, opts) {
    const card = el('article', 'q');
    card.dataset.id = q.id;

    const head = el('div', 'qhead');
    head.appendChild(el('span', 'qno', q.no));
    head.appendChild(el('div', 'qstem', render(q.stem)));
    card.appendChild(head);

    if (opts && opts.compact) {
      const meta = el('div', 'qmeta');
      meta.innerHTML = '答案：<b class="' + (q.answer ? 'ok' : 'bad') + '">' + q.answerText + '</b>';
      card.appendChild(meta);
      return card;
    }

    const actions = el('div', 'qactions');
    const bT = el('button', 'btn-judge ok', '√ 正确');
    const bF = el('button', 'btn-judge bad', '× 错误');
    bT.dataset.v = 'true';
    bF.dataset.v = 'false';
    actions.append(bT, bF);
    card.appendChild(actions);

    const panel = el('div', 'qanswer');
    panel.hidden = true;
    card.appendChild(panel);

    actions.addEventListener('click', ev => {
      const btn = ev.target.closest('button[data-v]');
      if (!btn) return;
      const picked = btn.dataset.v === 'true';
      marks[q.id] = picked === q.answer ? 'right' : 'wrong';
      state.set(marks);
      reveal(card, q, picked);
      updateProgress();
    });

    if (marks[q.id]) reveal(card, q, null);
    return card;
  }

  function reveal(card, q, picked) {
    const panel = card.querySelector('.qanswer');
    const actions = card.querySelector('.qactions');
    const st = marks[q.id];
    if (st) {
      actions.style.display = 'none';
    }
    let verdict = '';
    if (picked != null) {
      verdict = picked === q.answer
        ? '<span class="badge ok">答对了</span>'
        : '<span class="badge bad">答错了</span>';
    } else if (st) {
      verdict = st === 'right' ? '<span class="badge ok">已做·对</span>' : '<span class="badge bad">已做·错</span>';
    }

    let html = '<div class="ansrow">' + verdict +
      '<span class="ansline">本题答案：<b class="' + (q.answer ? 'ok' : 'bad') + '">' + q.answerText + '</b></span></div>';

    if (q.note) html += '<p class="note">' + esc(q.note) + '</p>';

    if (q.topics.length) {
      html += '<p class="tags">涉及知识点：' +
        q.topics.map(t => '<button class="tag" data-kb="' + esc(t) + '">' + esc(t) + '</button>').join('') +
        '</p>';
    }
    if (st === 'wrong') {
      html += '<p><button class="ghost small" data-forget="' + q.id + '">从错题本移出</button></p>';
    }
    panel.innerHTML = html;
    panel.hidden = false;
    panel.querySelectorAll('[data-kb]').forEach(b => {
      b.addEventListener('click', () => openKb(b.dataset.kb));
    });
    const forget = panel.querySelector('[data-forget]');
    if (forget) {
      forget.addEventListener('click', () => {
        delete marks[q.id];
        state.set(marks);
        renderAll();
      });
    }
  }

  function updateProgress() {
    const items = bankItems();
    const total = items.length;
    const done = items.filter(it => it.status).length;
    const right = items.filter(it => it.status === 'right').length;
    $('#bar').style.width = (total ? done / total * 100 : 0) + '%';
    $('#progtext').textContent = done + ' / ' + total + ' 已做' +
      (done ? '（正确 ' + right + '）' : '');
  }

  function renderBank() {
    const list = $('#qlist');
    list.innerHTML = '';
    const items = bankItems().filter(matchItem);
    $('#empty').hidden = items.length > 0;

    const grouped = !filters.source && !filters.type && !filters.scope;
    const groups = grouped
      ? siteCfg().sources.map(s => [s.key, s.label])
      : [[items.length ? items[0].src : 'judge', '']];

    const frag = document.createDocumentFragment();
    let rendered = 0;
    for (const [src, label] of groups) {
      const arr = items.filter(it => it.src === src);
      if (!arr.length) continue;
      if (grouped) {
        frag.appendChild(el('h3', 'group-h',
          esc(label) + ' <span class="group-n">' + arr.length + ' 题</span>'));
      }
      arr.forEach(it => {
        frag.appendChild(it.src === 'judge' ? questionCard(it.ref) : scanCard(it.ref));
        rendered++;
      });
    }
    list.appendChild(frag);
    if (!rendered) $('#empty').hidden = false;
    updateProgress();
  }

  /* -------------------------------------------------------------- 知识库 */
  function renderTree() {
    const tree = $('#kbtree');
    tree.innerHTML = '';
    const kw = $('#kbsearch').value.trim().toLowerCase();
    for (const ch of DATA.chapters) {
      const entries = KB.filter(e => e.chapter === ch &&
        (!kw || (e.name + e.oneliner).toLowerCase().includes(kw)));
      if (!entries.length) continue;
      const group = el('div', 'kbg');
      group.appendChild(el('h3', null, esc(ch)));
      entries.forEach(e => {
        const b = el('button', 'kbitem');
        b.innerHTML = esc(e.name) + '<span class="cnt">' + e.questionCount + '</span>';
        b.addEventListener('click', () => showEntry(e.name, b));
        if (kw) b.classList.add('hot');
        group.appendChild(b);
      });
      tree.appendChild(group);
    }
    if (!tree.children.length) tree.innerHTML = '<p class="empty">没有匹配的词条。</p>';
  }

  function showEntry(name, btn) {
    document.querySelectorAll('.kbitem.active').forEach(n => n.classList.remove('active'));
    if (btn) btn.classList.add('active');
    const e = kbByName[name];
    if (!e) return;
    const d = $('#kbdetail');
    let html = '<div class="kbhead"><span class="kbch">' + esc(e.chapter) + '</span><h2>' + esc(e.name) + '</h2></div>';
    html += '<p class="oneliner">' + render(e.oneliner) + '</p>';

    if (e.theorems && e.theorems.length) {
      html += '<h3>核心定理 / 公式</h3><ul class="thm">' +
        e.theorems.map(t => '<li>' + render(t) + '</li>').join('') + '</ul>';
    }
    if (e.pitfalls && e.pitfalls.length) {
      html += '<h3>易错点</h3><ul class="pit">' +
        e.pitfalls.map(t => '<li>' + render(t) + '</li>').join('') + '</ul>';
    }

    const rel = [];
    (e.prereq || []).forEach(n => rel.push(['前置', n]));
    (e.next || []).forEach(n => rel.push(['后续', n]));
    if (rel.length) {
      html += '<h3>关联词条</h3><p class="rels">' + rel.map(([kind, n]) =>
        '<button class="tag" data-kb="' + esc(n) + '">' + kind + '·' + esc(n) + '</button>').join(' ') + '</p>';
    }

    if (e.questionIds.length) {
      html += '<h3>涉及本知识点的题目（' + e.questionCount + '）</h3><div class="mini">';
      e.questionIds.forEach(id => {
        const q = byId[id];
        if (!q) return;
        html += '<button class="mini-q" data-go="' + q.id + '">第 ' + q.no + ' 题</button>';
      });
      html += '</div><p class="hint">点击题号跳到题库定位该题。</p>';
    }
    d.innerHTML = html;
    d.querySelectorAll('[data-kb]').forEach(b => b.addEventListener('click', () => showEntry(b.dataset.kb)));
    d.querySelectorAll('[data-go]').forEach(b => b.addEventListener('click', () => gotoBank(b.dataset.go)));
    d.scrollTop = 0;
  }

  function openKb(name) {
    switchView('kb');
    showEntry(name);
    document.querySelectorAll('.kbitem').forEach(n => {
      if (n.textContent.startsWith(name)) n.classList.add('active');
    });
  }

  /** 跳到题库并定位某题（判断题与张宇题通用）。 */
  function gotoBank(id) {
    switchView('bank');
    filters.text = '';
    filters.source = '';
    filters.scope = '';
    filters.type = '';
    filters.status = '';
    ['#search', '#source', '#scope', '#type', '#status'].forEach(s => {
      const n = $(s);
      if (n) n.value = '';
    });
    renderBank();
    const card = document.querySelector('[data-id="' + id + '"]');
    if (card) {
      card.classList.add('flash');
      card.scrollIntoView({ behavior: 'smooth', block: 'center' });
      setTimeout(() => card.classList.remove('flash'), 1600);
    }
  }

  /* ---------------------------------------------------- 张宇习题（图片卡） */
  const SCAN = window.SCAN;
  const SCAN_KEY = 'linalg-scan-state-v1';
  let scanMarks = (() => {
    try { return JSON.parse(localStorage.getItem(SCAN_KEY) || '{}'); } catch (e) { return {}; }
  })();
  const saveScan = () => {
    try { localStorage.setItem(SCAN_KEY, JSON.stringify(scanMarks)); } catch (e) { /* 忽略 */ }
  };

  function scanCard(q) {
    const card = el('article', 'scan-card');
    card.dataset.id = q.id;
    const head = el('div', 'scan-head');
    head.appendChild(el('span', 'scan-no', q.no));
    head.appendChild(el('span', 'scan-type', q.type));
    if (q.spans) head.appendChild(el('span', 'scan-span', '跨页拼接'));
    card.appendChild(head);

    const img = document.createElement('img');
    img.src = q.img;
    img.alt = '第 ' + q.no + ' 题（原书裁片）';
    img.loading = 'lazy';
    img.decoding = 'async';
    if (q.w && q.h) { img.width = q.w; img.height = q.h; }
    img.addEventListener('click', () => openLightbox(q.img, q.no));
    card.appendChild(img);

    const foot = el('div', 'scan-foot');
    const ans = q.answer || { kind: 'open', short: '' };

    if (ans.kind === 'choice') {
      const row = el('div', 'choice-row');
      ['A', 'B', 'C', 'D'].forEach(L => {
        const b = el('button', 'choice-btn', L);
        b.dataset.letter = L;
        b.addEventListener('click', () => pickChoice(q, L, card));
        row.appendChild(b);
      });
      const skip = el('button', 'ghost small', '跳过');
      skip.addEventListener('click', () => {
        revealScan(q, card, null);
        skip.disabled = true;
      });
      row.appendChild(skip);
      foot.appendChild(row);
    } else {
      const b = el('button', 'ghost small', '看答案');
      b.addEventListener('click', () => revealScan(q, card));
      foot.appendChild(b);
    }

    const expl = el('button', 'ghost small', '看解析');
    expl.addEventListener('click', () => openAnswers(q.lec, q.no));
    foot.appendChild(expl);
    card.appendChild(foot);

    const panel = el('div', 'scan-answer');
    panel.hidden = true;
    card.appendChild(panel);

    if (scanMarks[q.id]) revealScan(q, card, scanMarks[q.id].pick);
    return card;
  }

  function pickChoice(q, letter, card) {
    const right = letter === q.answer.letter;
    scanMarks[q.id] = { pick: letter, correct: right };
    saveScan();
    revealScan(q, card, letter);
    updateProgress();
  }

  function revealScan(q, card, picked) {
    const panel = card.querySelector('.scan-answer');
    if (!panel) return;
    const ans = q.answer || { kind: 'open', short: '' };
    const mark = scanMarks[q.id];
    let html = '';

    if (ans.kind === 'choice') {
      const ok = mark ? mark.correct : (picked ? picked === ans.letter : null);
      if (ok !== null) {
        html += '<div class="ansrow">' +
          (ok ? '<span class="badge ok">答对了</span>' : '<span class="badge bad">答错了</span>') +
          '</div>';
      }
      html += '<p class="ansline">本题答案：<b class="ok">' + ans.letter + '</b></p>';
      card.querySelectorAll('.choice-btn').forEach(b => {
        b.disabled = true;
        if (b.dataset.letter === ans.letter) b.classList.add('is-right');
        if (mark && mark.pick === b.dataset.letter && !mark.correct) b.classList.add('is-wrong');
      });
    } else {
      if (ans.short) {
        html += '<p class="ansline">答案：<b>' + esc(ans.short) + '</b></p>';
      }
      if (q.solution && q.solution.length) {
        // 解答题的解析直接展开在答案里，不用再点「看解析」
        html += '<div class="sol sol-inline">' +
          q.solution.map(line => '<div class="sol-line">' + render(line) + '</div>').join('') + '</div>';
      } else if (!ans.short) {
        html += '<p class="ansline">本题为' + esc(q.type) + '题，答案与过程见「看解析」。</p>';
      }
      // 解答题：看过答案即记为「已做」，但不计对错
      if (!mark) {
        scanMarks[q.id] = { seen: true };
        saveScan();
        updateProgress();
      }
    }
    panel.innerHTML = html;
    panel.hidden = false;
  }

  function openAnswers(lec, no) {
    const box = $('#ansbox');
    const scroll = $('#ansscroll');
    if (!box || !scroll) return;

    const q = SCAN && SCAN.questions.find(x => x.no === no);
    const single = q && q.answerImg;
    const sol = q && q.solution;

    if (sol && sol.length) {
      // 文字优先；原图作为对照（切得不准也不影响阅读）
      $('#anstitle').textContent = '第 ' + no + ' 题 · 解析';
      scroll.innerHTML = '';

      const bar = el('div', 'sol-bar');
      bar.appendChild(el('span', 'sol-hint', '文字版解析'));
      if (single) {
        const btn = el('button', 'ghost small', '对照原图');
        btn.addEventListener('click', () => openLightbox(single, no));
        bar.appendChild(btn);
      }
      scroll.appendChild(bar);

      const box2 = el('div', 'sol');
      sol.forEach(line => box2.appendChild(el('div', 'sol-line', render(line))));
      scroll.appendChild(box2);
    } else if (single) {
      $('#anstitle').textContent = '第 ' + no + ' 题 · 参考答案与解析';
      scroll.innerHTML = '';
      const fig = document.createElement('figure');
      const im = document.createElement('img');
      im.src = single;
      im.alt = '第 ' + no + ' 题解析';
      im.loading = 'eager';
      im.style.cursor = 'zoom-in';
      im.addEventListener('click', () => openLightbox(single, no));
      fig.appendChild(im);
      scroll.appendChild(fig);
    } else {
      const pages = (SCAN.answers && SCAN.answers[lec]) || [];
      $('#anstitle').textContent = '第 ' + no + ' 题 · 参考答案（第' + lec + '讲，整讲页）';
      scroll.innerHTML = '';
      if (!pages.length) {
        scroll.innerHTML = '<p class="empty">暂无解析图片。</p>';
      } else {
        pages.forEach(p => {
          const fig = document.createElement('figure');
          const im = document.createElement('img');
          im.src = p.img;
          im.loading = 'lazy';
          im.alt = '答案页 ' + p.page;
          fig.appendChild(im);
          const cap = document.createElement('figcaption');
          cap.textContent = '答案页 p' + p.page;
          fig.appendChild(cap);
          scroll.appendChild(fig);
        });
      }
    }
    box.hidden = false;
    document.body.style.overflow = 'hidden';
    scroll.scrollTop = 0;
  }

  function closeAnswers() {
    const box = $('#ansbox');
    if (!box || box.hidden) return;
    box.hidden = true;
    document.body.style.overflow = '';
  }

  function openLightbox(src, no) {
    const lb = $('#lightbox');
    if (!lb) return;
    const img = $('#lbimg');
    img.src = src;
    img.alt = '第 ' + (no || '') + ' 题';
    lb.hidden = false;
    document.body.style.overflow = 'hidden';
  }

  function closeLightbox() {
    const lb = $('#lightbox');
    if (!lb || lb.hidden) return;
    lb.hidden = true;
    $('#lbimg').src = '';
    document.body.style.overflow = '';
  }

  /* -------------------------------------------------------------- 错题本 */
  function renderWrong() {
    const list = $('#wronglist');
    list.innerHTML = '';
    const frag = document.createDocumentFragment();
    const judgeWrong = Q.filter(q => marks[q.id] === 'wrong');
    judgeWrong.forEach(q => frag.appendChild(questionCard(q)));
    if (SCAN) {
      SCAN.questions.filter(q => scanStatus(q) === 'wrong')
        .forEach(q => frag.appendChild(scanCard(q)));
    }
    if (!frag.childNodes.length) {
      list.innerHTML = '<p class="empty">还没有错题。做错自动收录。</p>';
      return;
    }
    list.appendChild(frag);
  }

  /* ---------------------------------------------------------------- 视图 */
  let currentView = 'bank';
  let exitResolver = null;

  function applyView(view) {
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    const target = document.getElementById('view-' + view);
    if (target) target.classList.add('active');
    document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t.dataset.view === view));
    if (view === 'wrong') renderWrong();
    if (view === 'key') renderKey();
    currentView = view;
  }

  function switchView(view) {
    if (view === currentView) return;
    applyView(view);
    try { history.pushState({ view }, ''); } catch (e) { /* 忽略 */ }
    window.scrollTo({ top: 0 });
  }

  /** 询问用户是否真的要离开本站（手机返回键会触发）。 */
  function askExit() {
    const box = $('#exitbox');
    if (!box) return Promise.resolve(true);
    box.hidden = false;
    return new Promise(resolve => { exitResolver = resolve; });
  }

  function settleExit(leave) {
    const box = $('#exitbox');
    if (box) box.hidden = true;
    const r = exitResolver;
    exitResolver = null;
    if (r) r(leave);
  }

  /** 拦截手机的返回手势：先退标签，退到第一个标签再问是否离开。 */
  function initHistoryGuard() {
    try {
      history.replaceState({ view: 'bank', base: true }, '');
      history.pushState({ view: 'bank' }, '');
    } catch (e) { return; }

    window.addEventListener('popstate', ev => {
      if (exitResolver) return;          // 确认框已经开着，忽略重复的返回
      const st = ev.state;
      if (st && st.view && st.view !== currentView) {
        applyView(st.view);
        return;
      }
      askExit().then(leave => {
        if (leave) {
          try { history.back(); } catch (e) { /* 忽略 */ }
        } else {
          try { history.pushState({ view: currentView }, ''); } catch (e) { /* 忽略 */ }
        }
      });
    });
  }

  function renderAll() {
    renderBank();
    updateProgress();
    if (document.getElementById('view-wrong').classList.contains('active')) renderWrong();
  }

  /* ---------------------------------------------------------------- 答案速查 */
  function renderKey() {
    const list = $('#keylist');
    if (!list || !SCAN) return;
    const lecFilter = $('#keyLec') ? $('#keyLec').value : '';
    const byLec = {};
    for (const q of SCAN.questions) {
      if (lecFilter && q.lec !== Number(lecFilter)) continue;
      (byLec[q.lec] = byLec[q.lec] || []).push(q);
    }
    list.innerHTML = '';
    for (const lec of Object.keys(byLec).sort((a, b) => a - b)) {
      const meta = SCAN.lectures.find(l => l.id === Number(lec));
      list.appendChild(el('h3', 'group-h', esc(meta ? meta.name : '第' + lec + '讲')));

      const table = el('div', 'keytable');
      for (const q of byLec[lec]) {
        const row = el('button', 'keyrow');
        const ans = q.answer || {};
        let val = '见解析';
        if (ans.kind === 'choice') val = ans.letter;
        else if (ans.short) val = ans.short;
        row.innerHTML =
          '<span class="keyno">' + esc(q.no) + '</span>' +
          '<span class="keytype">' + esc(q.type) + '</span>' +
          '<span class="keyval">' + esc(val) + '</span>';
        row.addEventListener('click', () => gotoBank(q.id));
        table.appendChild(row);
      }
      list.appendChild(table);
    }
    if (!list.children.length) list.innerHTML = '<p class="empty">暂无内容。</p>';
  }

  /* ---------------------------------------------------------------- 刷题 */
  const practice = { pool: [], i: 0, results: [], active: false, wrongPool: [] };
  let autoTimer = null;

  function itemDone(it) {
    return it.src === 'judge' ? !!marks[it.id] : !!scanMarks[it.id];
  }
  function itemWrong(it) {
    if (it.src === 'judge') return marks[it.id] === 'wrong';
    const m = scanMarks[it.id];
    return !!(m && m.correct === false);
  }

  function buildItems(opts) {
    const src = opts ? opts.source : $('#psSource').value;
    const scope = opts ? (opts.scope || '') : $('#psScope').value;
    const type = opts ? (opts.type || '') : $('#psType').value;
    const out = [];
    if (src !== 'scan') {
      for (const q of Q) {
        if (scope && !q.chapters.some(c => ('ch:' + c) === scope)) continue;
        if (type && type !== 'judge') continue;
        out.push({
          src: 'judge', id: q.id, no: q.no, tag: '判断题', kind: 'judge',
          type: 'judge', stem: q.stem, answer: q.answer, note: q.note, topics: q.topics,
        });
      }
    }
    if (src !== 'judge' && SCAN) {
      for (const q of SCAN.questions) {
        if (scope && ('lec:' + q.lec) !== scope) continue;
        if (type && type !== q.type) continue;
        out.push({
          src: 'scan', id: q.id, no: q.no, tag: '第' + q.lec + '讲', kind: q.answer.kind,
          type: q.type, img: q.img, w: q.w, h: q.h, answer: q.answer, lec: q.lec,
        });
      }
    }
    return out;
  }

  function filteredPool() {
    let pool = buildItems();
    if ($('#psOnlyNew') && $('#psOnlyNew').checked) pool = pool.filter(it => !itemDone(it));
    if ($('#psOnlyWrong') && $('#psOnlyWrong').checked) pool = pool.filter(itemWrong);
    return pool;
  }

  function updatePoolInfo() {
    const n = filteredPool().length;
    const el2 = $('#psPool');
    if (el2) el2.textContent = '本组可选 ' + n + ' 道';
    const btn = $('#psStart');
    if (btn) btn.disabled = n === 0;
  }

  function refreshScope() {
    const src = $('#psSource').value;
    const sel = $('#psScope');
    sel.innerHTML = '<option value="">全部范围</option>';
    const add = (v, t) => {
      const o = document.createElement('option');
      o.value = v; o.textContent = t; sel.appendChild(o);
    };
    if (src !== 'scan') DATA.chapters.forEach(c => add('ch:' + c, c));
    if (src !== 'judge' && SCAN) SCAN.lectures.forEach(l => add('lec:' + l.id, l.name));
    updatePoolInfo();
  }

  function shuffle(arr) {
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
    return arr;
  }

  function bigBtn(label, cls, fn) {
    const b = el('button', 'pbtn' + (cls ? ' ' + cls : ''), label);
    b.type = 'button';
    b.addEventListener('click', fn);
    return b;
  }

  function startPractice(given) {
    let pool = given || filteredPool();
    if (!pool.length) return;
    pool = pool.slice();
    if ($('#psOrder').value === 'random') shuffle(pool);
    const count = Number($('#psCount').value);
    if (count > 0) pool = pool.slice(0, count);
    practice.pool = pool;
    practice.i = 0;
    practice.results = [];
    practice.active = true;
    $('#practice-setup').hidden = true;
    $('#practice-summary').hidden = true;
    $('#practice-run').hidden = false;
    renderPracticeQuestion();
  }

  function renderPracticeQuestion() {
    const it = practice.pool[practice.i];
    if (!it) { finishPractice(); return; }
    $('#pTag').textContent = it.tag;
    $('#pNo').textContent = '第 ' + it.no + ' 题';
    const body = $('#pbody');
    body.innerHTML = '';
    if (it.src === 'judge') {
      body.innerHTML = '<div class="pstem">' + render(it.stem) + '</div>';
    } else {
      const im = document.createElement('img');
      im.src = it.img;
      im.alt = '第 ' + it.no + ' 题';
      im.loading = 'eager';
      im.addEventListener('click', () => openLightbox(it.img, it.no));
      body.appendChild(im);
    }

    const acts = $('#pactions');
    acts.innerHTML = '';
    if (it.kind === 'judge') {
      acts.appendChild(bigBtn('√ 正确', 'ok', () => answerPractice(true)));
      acts.appendChild(bigBtn('× 错误', 'bad', () => answerPractice(false)));
    } else if (it.kind === 'choice') {
      ['A', 'B', 'C', 'D'].forEach(L => acts.appendChild(bigBtn(L, 'letter', () => answerPractice(L))));
    } else {
      acts.appendChild(bigBtn('看答案', '', () => answerPractice(null)));
      acts.appendChild(bigBtn('跳过', 'ghost', () => nextPractice()));
    }

    const fb = $('#pfeedback');
    fb.hidden = true;
    fb.innerHTML = '';
    updatePBar();

    // 预取下一题的图片，翻页时不用等
    const nxt = practice.pool[practice.i + 1];
    if (nxt && nxt.src === 'scan' && nxt.img) {
      const pre = new Image();
      pre.src = nxt.img;
    }
    if (it.src === 'scan' && it.answerImg) {
      const preAns = new Image();
      preAns.src = it.answerImg;      // 顺手把解析图也拿到本地
    }
  }

  function answerPractice(picked) {
    const it = practice.pool[practice.i];
    if (!it) return;
    const acts = $('#pactions');
    let correct = null;
    let detail = '';

    if (it.kind === 'judge') {
      correct = picked === it.answer;
      marks[it.id] = correct ? 'right' : 'wrong';
      state.set(marks);
      acts.querySelectorAll('button').forEach(b => {
        b.disabled = true;
        const isRight = (b.textContent.indexOf('√') === 0) === it.answer;
        if (isRight) b.classList.add('is-right');
        if (!isRight && b.textContent.indexOf(picked ? '√' : '×') === 0) b.classList.add('is-wrong');
      });
      detail = '本题答案：<b>' + (it.answer ? '√ 正确' : '× 错误') + '</b>';
      if (it.note) detail += '<p class="pnote">' + esc(it.note) + '</p>';
    } else if (it.kind === 'choice') {
      correct = picked === it.answer.letter;
      scanMarks[it.id] = { pick: picked, correct };
      saveScan();
      acts.querySelectorAll('button').forEach(b => {
        b.disabled = true;
        if (b.textContent === it.answer.letter) b.classList.add('is-right');
        if (b.textContent === picked && !correct) b.classList.add('is-wrong');
      });
      detail = '本题答案：<b>' + it.answer.letter + '</b>';
    } else {
      acts.querySelectorAll('button').forEach(b => { b.disabled = true; });
      detail = it.answer.short
        ? '答案：<b>' + esc(it.answer.short) + '</b>'
        : '本题为' + esc(it.type) + '题，解答如下。';
      const q = SCAN && SCAN.questions.find(x => x.no === it.no);
      if (q && q.solution && q.solution.length) {
        detail += '<div class="pfb-sol">' +
          q.solution.map(line => '<div class="sol-line">' + render(line) + '</div>').join('') + '</div>';
      }
    }

    practice.results.push({ it, picked, correct });

    const fb = $('#pfeedback');
    let html = '';
    if (correct !== null) {
      html += '<div class="pverdict ' + (correct ? 'ok' : 'bad') + '">' +
        (correct ? '✓ 答对了' : '✗ 答错了') + '</div>';
    }
    html += '<div class="pdetail">' + detail + '</div>';
    html += '<div class="pfb-actions">';
    if (it.src === 'scan') {
      html += '<button class="ghost small" id="pExplain">看解析</button>';
    }
    html += '<button class="primary" id="pNext">' +
      (practice.i + 1 >= practice.pool.length ? '查看结果' : '下一题 →') + '</button>';
    html += '</div>';
    fb.innerHTML = html;
    fb.hidden = false;
    const ex = $('#pExplain');
    if (ex) ex.addEventListener('click', () => openAnswers(it.lec, it.no));
    $('#pNext').addEventListener('click', nextPractice);
    $('#pNext').focus();
    updatePBar();

    // 答对后自动进入下一题（1 秒延迟，点按钮可提前）
    if (autoTimer) clearTimeout(autoTimer);
    if (correct === true) {
      autoTimer = setTimeout(() => {
        autoTimer = null;
        if (!practice.active || $('#practice-run').hidden) return;
        if ($('#pfeedback').hidden) return;
        nextPractice();
      }, 1000);
    }
  }

  function nextPractice() {
    if (autoTimer) { clearTimeout(autoTimer); autoTimer = null; }
    practice.i += 1;
    if (practice.i >= practice.pool.length) finishPractice();
    else renderPracticeQuestion();
  }

  function updatePBar() {
    const total = practice.pool.length;
    const idx = Math.min(practice.i + 1, total);
    $('#pProgress').textContent = idx + ' / ' + total;
    $('#pBarFill').style.width = (total ? (practice.i / total) * 100 : 0) + '%';
    const ok = practice.results.filter(r => r.correct === true).length;
    const no = practice.results.filter(r => r.correct === false).length;
    $('#pScore').textContent = '✓ ' + ok + '　✗ ' + no;
  }

  function finishPractice() {
    practice.active = false;
    $('#practice-run').hidden = true;
    $('#practice-summary').hidden = false;

    const gradable = practice.results.filter(r => r.correct !== null);
    const ok = gradable.filter(r => r.correct).length;
    const rate = gradable.length ? Math.round(ok / gradable.length * 100) : 0;
    $('#psumText').innerHTML = '共 ' + practice.results.length + ' 题，' +
      (gradable.length ? '计分 ' + gradable.length + ' 题，答对 <b class="ok">' + ok +
        '</b> 题，正确率 <b>' + rate + '%</b>' : '本组为解答题，不计分。');

    const wrong = practice.results.filter(r => r.correct === false).map(r => r.it);
    practice.wrongPool = wrong;
    $('#psumWrong').hidden = wrong.length === 0;
    $('#psumWrong').textContent = '重做这组错题（' + wrong.length + '）';

    const list = $('#psumList');
    list.innerHTML = '';
    if (wrong.length) {
      const h = el('h3', 'psum-h', '本组错题');
      list.appendChild(h);
      wrong.forEach(it => {
        const row = el('button', 'psum-item');
        row.innerHTML = '<span class="psum-no">' + esc(it.no) + '</span>' +
          '<span class="psum-tag">' + esc(it.tag) + '</span>' +
          '<span class="psum-type">' + esc(it.type) + '</span>';
        row.addEventListener('click', () => gotoBank(it.id));
        list.appendChild(row);
      });
    }
  }

  function bindPractice() {
    if (!$('#psSource')) return;
    $('#psSource').addEventListener('change', refreshScope);
    ['#psType', '#psOrder', '#psCount', '#psOnlyNew', '#psOnlyWrong']
      .forEach(sel => $(sel).addEventListener('change', updatePoolInfo));
    $('#psStart').addEventListener('click', () => startPractice());
    $('#pExit').addEventListener('click', () => {
      practice.active = false;
      $('#practice-run').hidden = true;
      $('#practice-setup').hidden = false;
      updatePoolInfo();
    });
    $('#psumAgain').addEventListener('click', () => {
      $('#practice-summary').hidden = true;
      $('#practice-setup').hidden = false;
      updatePoolInfo();
    });
    $('#psumWrong').addEventListener('click', () => {
      startPractice(practice.wrongPool);
    });
    $('#psumClose').addEventListener('click', () => {
      $('#practice-summary').hidden = true;
      $('#practice-setup').hidden = false;
      updatePoolInfo();
    });

    document.addEventListener('keydown', ev => {
      if (!practice.active || $('#practice-run').hidden) return;
      const pv = document.getElementById('view-practice');
      if (!pv || !pv.classList.contains('active')) return;
      const fb = $('#pfeedback');
      if (!fb.hidden) {
        if (ev.key === ' ' || ev.key === 'Enter') { ev.preventDefault(); nextPractice(); }
        return;
      }
      const it = practice.pool[practice.i];
      if (!it) return;
      if (it.kind === 'judge') {
        if (ev.key === '1') { ev.preventDefault(); answerPractice(true); }
        if (ev.key === '2') { ev.preventDefault(); answerPractice(false); }
      } else if (it.kind === 'choice') {
        const k = ev.key.toUpperCase();
        if (['A', 'B', 'C', 'D'].includes(k)) { ev.preventDefault(); answerPractice(k); }
      } else if (ev.key === ' ' || ev.key === 'Enter') {
        ev.preventDefault(); answerPractice(null);
      }
    });

    refreshScope();
  }

  /* ---------------------------------------------------------------- 初始化 */
  function init() {
    applySiteConfig();
    const sub = $('#subtitle');
    if (sub) {
      const parts = [];
      if (typeof Q !== 'undefined' && Q && Q.length) parts.push(sourceLabel('judge') + ' ' + Q.length);
      if (typeof SCAN !== 'undefined' && SCAN) parts.push(sourceLabel('scan') + ' ' + SCAN.questions.length);
      if (typeof KB !== 'undefined' && KB) parts.push('知识点 ' + KB.length);
      if (parts.length) sub.textContent = parts.join(' · ');
    }

    // 范围下拉：判断题按章节、张宇按讲次，分组显示
    const scopeSel = $('#scope');
    if (scopeSel) {
      const g1 = document.createElement('optgroup');
      g1.label = '判断题 · 章节';
      DATA.chapters.forEach(c => {
        const o = document.createElement('option');
        o.value = 'ch:' + c;
        o.textContent = c;
        g1.appendChild(o);
      });
      scopeSel.appendChild(g1);
      if (SCAN) {
        const g2 = document.createElement('optgroup');
        g2.label = '张宇习题 · 讲次';
        SCAN.lectures.forEach(l => {
          const o = document.createElement('option');
          o.value = 'lec:' + l.id;
          o.textContent = l.name + '（' + l.count + ' 题）';
          g2.appendChild(o);
        });
        scopeSel.appendChild(g2);
      }
    }

    $('#search').addEventListener('input', e => { filters.text = e.target.value.trim(); renderBank(); });
    $('#source').addEventListener('change', e => { filters.source = e.target.value; renderBank(); });
    if (scopeSel) scopeSel.addEventListener('change', e => { filters.scope = e.target.value; renderBank(); });
    $('#type').addEventListener('change', e => { filters.type = e.target.value; renderBank(); });
    $('#status').addEventListener('change', e => { filters.status = e.target.value; renderBank(); });
    $('#reset').addEventListener('click', () => {
      if (!confirm('清空所有做题记录？此操作不可撤销。')) return;
      marks = {};
      state.set(marks);
      scanMarks = {};
      saveScan();
      renderAll();
    });

    document.querySelectorAll('.tab').forEach(t => {
      t.addEventListener('click', () => switchView(t.dataset.view));
    });

    $('#kbsearch').addEventListener('input', renderTree);

    $('#lightbox').addEventListener('click', ev => {
      if (ev.target.id !== 'lbimg') closeLightbox();
    });
    $('#ansbox').addEventListener('click', ev => {
      if (ev.target.id === 'ansbox' || ev.target.classList.contains('lb-close')) closeAnswers();
    });
    document.addEventListener('keydown', ev => {
      if (ev.key === 'Escape') { closeLightbox(); closeAnswers(); }
    });

    const stay = $('#exitStay');
    const leave = $('#exitLeave');
    if (stay) stay.addEventListener('click', () => settleExit(false));
    if (leave) leave.addEventListener('click', () => settleExit(true));

    const keySel = $('#keyLec');
    if (keySel && SCAN) {
      SCAN.lectures.forEach(l => {
        const o = document.createElement('option');
        o.value = l.id; o.textContent = l.name;
        keySel.appendChild(o);
      });
      keySel.addEventListener('change', renderKey);
      renderKey();
    }

    bindPractice();
    initHistoryGuard();

    renderTree();
    renderAll();
  }

  document.addEventListener('DOMContentLoaded', init);

  // 供离线自测使用；浏览器里无副作用
  if (typeof window !== 'undefined') {
    window.__QB_DEBUG = { render: render, buildItems: buildItems };
  }
})();