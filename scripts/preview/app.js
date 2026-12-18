'use strict';
(() => {
  const data = JSON.parse(document.getElementById('snapshot').textContent);
  const $ = (id) => document.getElementById(id),
    D = document,
    side = $('sidebar'),
    nav = $('navigator'),
    main = $('main'),
    sheet = $('sheet'),
    finder = $('finder');
  const paths = {
    grid: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
    folder: 'M3 6a2 2 0 012-2h5l2 3h7a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2z M3 10h18',
    patch:
      'M6 3a2.5 2.5 0 1 1-.1 0M6 8v8M6 16a2.5 2.5 0 1 1-.1 0M18 16a2.5 2.5 0 1 1-.1 0M18 16v-5a5 5 0 00-5-5h-1M15 3l-3 3 3 3',
    book: 'M12 6C8 4 5 4 2 5v14c3-1 6-1 10 1 4-2 7-2 10-1V5c-3-1-6-1-10 1v14',
    note: 'M6 3h11a2 2 0 012 2v14a2 2 0 01-2 2H6a2 2 0 01-2-2V5a2 2 0 012-2M8 3v18M11 8h5m-5 4h5',
    file: 'M6 3h8l5 5v13H5V3h1M14 3v6h5M8 13h8m-8 4h6',
    copy: 'M8 8h12v13H8zM5 16H3V3h12v2',
    search: 'M17 10.5a6.8 6.8 0 11-13.6 0 6.8 6.8 0 0113.6 0z M15.5 15.5L21 21',
    info: 'M21 12a9 9 0 11-18 0 9 9 0 0118 0zM12 11v5m0-9v.7',
    chev: 'M9 6l6 6-6 6',
    down: 'M6 9l6 6 6-6',
    switch: 'M8 9l4-4 4 4M8 15l4 4 4-4',
    back: 'M15 6l-6 6 6 6',
    close: 'M6 6l12 12M18 6 6 18',
    tasks: 'M10 5h11m-11 7h11m-11 7h11M2 5l2 2 3-4M2 12l2 2 3-4M2 19l2 2 3-4',
    check: 'M21 12a9 9 0 11-18 0 9 9 0 0118 0zM8 12l3 3 5-6',
    graph: 'M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4',
    lines: 'M4 6h16M4 12h16M4 18h16',
    clock: 'M21 12a9 9 0 11-18 0 9 9 0 0118 0zM12 7v5l3 2',
    filter: 'M4 6h16M7 12h10m-7 6h4',
    next: 'M4 12h16m-6-6 6 6-6 6',
    box: 'M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5m-9 5v10',
    target: 'M21 12a9 9 0 11-18 0 9 9 0 0118 0z M16 12a4 4 0 11-8 0 4 4 0 018 0z',
    list: 'M3 5h4v14H3zM11 6h10M11 12h10M11 18h10',
    pin: 'M8 4h8v5l3 4v2H5v-2l3-4zM12 15v6',
  };
  function ic(key, cls = '') {
    return `<svg aria-hidden="true" viewBox="0 0 24 24" class="ic ${cls}"><path d="${paths[key] || paths.file}"/></svg>`;
  }
  const esc = (v) =>
    String(v ?? '').replace(
      /[&<>"']/g,
      (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
    );
  const rich = (x) =>
    esc(x)
      .replace(/\x60([^\x60\n]+)\x60/g, '<code>$1</code>')
      .replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
  const txt = (v) =>
    String(v || '')
      .replace(/[\x60*]/g, '')
      .replace(/\s+/g, ' ')
      .trim();
  const clip = (s, n) => (txt(s).length > n ? txt(s).slice(0, n) + '…' : txt(s));
  const button = (act, v, html, cls = '', title = '', attr = '') =>
    `<button type="button" class="${cls}" data-act="${act}" data-v="${esc(v)}" ${title ? 'title="' + esc(title) + '" aria-label="' + esc(title) + '"' : ''} ${attr}>${html}</button>`;
  const ib = (a, i, t, cls = '') => button(a, '', ic(i), 'ico ' + cls, t);
  const badge = (t, cls = '', ico = '') =>
    `<span class="badge ${cls}">${ico ? ic(ico) : ''}${esc(t)}</span>`;
  const empty = (t, s = '', extra = '') =>
    `<div class="empty">${ic('folder')}<b>${esc(t)}</b>${esc(s)}${extra}</div>`;
  const section = (t, body) => `<section class="section"><h2>${esc(t)}</h2>${body}</section>`;
  const src = (x, full = false) => {
    const v = x.path + (x.line ? '#L' + x.line : '');
    return button(
      'copy',
      v,
      ic('file') +
        '<span class="clip">' +
        esc(full ? x.path : x.path.split('/').pop()) +
        '</span>' +
        (x.line ? '<span style="white-space:nowrap">· L' + x.line + '</span>' : '') +
        ic('copy'),
      'sourcebtn',
      '复制来源 ' + v,
    );
  };
  const dot = (c) => `<i class="dot" style="color:${c}"></i>`;
  const viewNames = { patch: '变更与任务', module: '现行规格', book: '项目经验' };
  const stateNames = {
    draft: '草案',
    ready: '就绪',
    implemented: '已实施',
    accepted: '已验收',
    absorbed: '已吸收',
    retired: '已退役',
    completed: '已完成',
    pending: '待办',
    in_progress: '进行中',
    blocked: '受阻',
    reopened: '待重核',
    needs_recheck: '待重核',
    cancelled: '已取消',
    recheck: '待重核',
  };
  const tone = {
    draft: '',
    ready: 'blue',
    implemented: 'blue',
    accepted: 'good',
    absorbed: 'good',
    retired: '',
    completed: 'good',
    pending: '',
    in_progress: 'blue',
    blocked: 'warn',
    reopened: 'warn',
  };
  const stateBadge = (s) =>
    badge(
      stateNames[s] || s || '未声明',
      tone[s] || '',
      s === 'completed' ? 'check' : s === 'in_progress' ? 'clock' : '',
    );

  let mods,
    doms,
    patches,
    byPatch,
    index,
    S,
    stack = [],
    shown = [],
    found = [],
    curEntries = [],
    copyFail = '';

  const historyP = (x) => ['absorbed', 'retired'].includes(x.status);
  function dom(id) {
    const name = doms.get(id)?.title || id || '';
    const prefix = id + ' · ';
    return name.startsWith(prefix) ? name.slice(prefix.length) : name;
  }
  const mod = (id) => mods.get(id)?.title || id || '';
  function patchName(p) {
    if (!p) return '';
    // When a module has one English-titled Patch, its Chinese map label
    // can serve as the short name. The full title stays in the header.
    const name = mod(p.module_id);
    if (
      /[\u3400-\u9fff]/.test(name) &&
      !/[\u3400-\u9fff]/.test(p.title) &&
      data.patch.filter((other) => other.module_id === p.module_id).length === 1
    )
      return name;
    return p.title || p.id;
  }
  const taskName = (t) => t?.title || t?.id || '';
  const cells = (s) =>
    s
      .trim()
      .replace(/^\||\|$/g, '')
      .split(/(?<!\\)\|/)
      .map((x) => x.trim().replace(/\\\|/g, '|'));
  const acName = (x) => clip(cells(x.body).slice(1).find(Boolean) || x.id, 42);
  const items = (p, k) => byPatch.get(p?.patch)?.[k] || [];
  const stat = (t) => {
    let n = t.length,
      done = t.filter((x) => x.state === 'completed').length,
      active = t.filter((x) => x.state === 'in_progress').length;
    return { n, done, active, other: n - done - active, pct: n ? Math.round((100 * done) / n) : 0 };
  };
  function init() {
    mods = new Map(data.module.map((v) => [v.id, v]));
    doms = new Map(data.domain.map((v) => [v.id, v]));
    patches = new Map(data.patch.map((p) => [p.patch, p]));
    byPatch = new Map();
    data.patch.forEach((p) => byPatch.set(p.patch, { task: [], ac: [] }));
    for (const kind of ['task', 'ac']) data[kind].forEach((v) => byPatch.get(v.patch)?.[kind].push(v));
    // Put ongoing changes first without depending on a project's names or IDs.
    const progress = new Map(data.patch.map((p) => [p.patch, stat(items(p, 'task'))]));
    data.patch.sort(
      (a, b) =>
        Number(historyP(a)) - Number(historyP(b)) ||
        progress.get(b.patch).active - progress.get(a.patch).active ||
        Number(!a.task_count) - Number(!b.task_count),
    );
    const primary = data.patch[0];
    S = {
      view: primary ? 'patch' : data.module.some((m) => m.spec) || !data.book.length ? 'module' : 'book',
      dom: '',
      moduleFilter: '',
      phase: 'all',
      listQ: '',
      focus: '',
      tab: 'task',
      needsReview: false,
      taskState: '',
      q: '',
    };
    D.title = 'Ming Index · ' + data.project;
    index = [];
    for (const k of ['patch', 'task', 'ac', 'rule', 'module', 'book'])
      data[k].forEach((x, i) => {
        const title =
          k === 'patch' ? patchName(x) : k === 'task' ? taskName(x) : k === 'ac' ? acName(x) : x.title;
        const owner = patches.get(x.patch);
        const subtitle =
          k === 'book' ? x.path : (x.module_id || '') + (owner ? ' / ' + owner.id : '') + ' · L' + x.line;
        const terms = [
          title,
          x.id,
          x.title,
          x.path,
          ...(x.aliases || []),
          x.module_id,
          mod(x.module_id),
          x.domain_id,
          dom(x.domain_id),
          owner?.id,
          owner && patchName(owner),
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        index.push({ k, i, x, title, subtitle, terms, body: txt(x.body || x.overview).toLowerCase() });
      });
    resetLayout();
  }

  function options(opts, value) {
    return opts
      .map(
        ([key, n]) => `<option value="${esc(key)}" ${value === key ? 'selected' : ''}>${esc(n)}</option>`,
      )
      .join('');
  }
  function segment(opts, active, a) {
    return (
      '<div class="segment">' +
      opts
        .map(([k, n]) =>
          button(a, k, esc(n), active === k ? 'on' : '', '', `aria-pressed="${active === k}"`),
        )
        .join('') +
      '</div>'
    );
  }
  const field = (id, placeholder, val = '') =>
    `<label class="searchbox">${ic('search')}<input type="search" id="${id}" aria-label="${placeholder}" placeholder="${placeholder}" value="${esc(val)}" autocomplete="off"></label>`;
  const mark = `<svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true"><path d="m2 7 7-3 7 6 7-6 7 3-14 12z" fill="#7ee5d1"/><path d="M2 11l6 5v12l-6-4z" fill="#32bda3"/><path d="m30 11-6 5v12l6-4z" fill="#94f0db"/><path d="m10 18 6 5 6-5v6l-6 5-6-5z" fill="#64d3bf"/></svg>`;

  function left() {
    const scroll = $('navBody')?.scrollTop || 0;
    const links = Object.keys(viewNames)
      .map((k) =>
        button(
          'view',
          k,
          ic({ patch: 'patch', module: 'book', book: 'note' }[k]) +
            `<span>${viewNames[k]}</span><span class="num">${k === 'module' ? data.rule.length : data[k].length}</span>`,
          'navitem ' + (S.view === k ? 'on' : ''),
          '',
          S.view === k ? 'aria-current="page"' : '',
        ),
      )
      .join('');
    const domains = [
      ['', '全部业务域', data.module.length],
      ...data.domain.map((d) => [d.id, dom(d.id), data.module.filter((m) => m.domain_id === d.id).length]),
    ]
      .map(([id, name, n]) =>
        button(
          'domain',
          id,
          ic(id ? 'folder' : 'grid') +
            `<span class="clip">${esc(name)}</span><span class="num">${n}</span>`,
          'navitem sub ' + (S.dom === id ? 'selected' : ''),
          name + ' · ' + n + ' 个模块',
        ),
      )
      .join('');
    const project = ic('box') + `<span class="clip">${esc(data.project)}</span>`;
    side.innerHTML =
      `<div class="brand">${mark}<span class="grow">Ming Index</span>${ib('hideNav', 'close', '关闭', 'mobile')}</div>` +
      `<div class="project">${project}</div>` +
      `<div class="sidebarBody" id="navBody"><h2 class="navcap">项目索引</h2>${links}<h2 class="navcap"><span>业务域</span><span>模块</span></h2>${domains}</div>` +
      button(
        'about',
        '',
        `<span class="dot"></span><span class="grow">本地快照<small>${esc(data.when.slice(0, 16).replace('T', ' '))}</small></span>${ic('info')}`,
        'foot',
        '查看快照信息',
      );
    $('navBody').scrollTop = scroll;
    let sub =
      S.view === 'patch'
        ? data.patch.length + ' 个 Patch · ' + data.task.length + ' 项任务'
        : S.view === 'module'
          ? data.module.filter((m) => m.spec).length + ' 份主规格 · ' + data.rule.length + ' 条规则'
          : data.book.length + ' 条经验';
    $('bar').innerHTML =
      ib('sidebar', 'lines', '打开项目导航', 'mobile') +
      `<div class="crumb"><div class="miniProject">${esc(data.project)}</div><b class="clip">${viewNames[S.view]}</b><span class="sep">/</span><span class="mute crumbEnd clip">${sub}</span></div>` +
      button('mobileList', '', ic('list') + '目录', 'btn onlySub mNav', '打开目录') +
      button(
        'search',
        '',
        ic('search') + '<span class="grow">搜索标题、编号、摘录</span><kbd>/</kbd>',
        'findbtn',
        '搜索当前项目',
      ) +
      button('about', '', ic('clock') + '离线快照', 'snapshotBadge', '快照详情');
  }
  function listBase() {
    if (S.view === 'patch')
      return data.patch.filter(
        (p) =>
          (!S.dom || p.domain_id === S.dom) &&
          (!S.moduleFilter || p.module_id === S.moduleFilter) &&
          (S.phase === 'all' || (S.phase === 'past') === historyP(p)),
      );
    if (S.view === 'module') return data.module.filter((m) => m.spec && (!S.dom || m.domain_id === S.dom));
    return data.book;
  }
  function renderNav() {
    const patch = S.view === 'patch',
      m = S.view === 'module';
    const opts = data.module.filter(
      (x) => (!S.dom || S.dom === x.domain_id) && data.patch.some((p) => p.module_id === x.id),
    );
    nav.innerHTML =
      `<div class="navTop"><div class="spread"><div class="row grow"><h2 class="title clip">${patch ? 'Patch 目录' : m ? '主规格目录' : '经验目录'}</h2><span class="count" id="total"></span></div>${button('all', '', '重置', 'textbtn')}${ib('hideNav', 'close', '关闭目录', 'onlySub')}</div>` +
      (patch
        ? segment(
            [
              ['all', '全部'],
              ['active', '在途'],
              ['past', '历史'],
            ],
            S.phase,
            'phase',
          ) +
          `<div class="tools"><select id="moduleFilter" aria-label="按模块筛选">${options([['', '全部模块'], ...opts.map((x) => [x.id, x.title + ' · ' + x.id])], S.moduleFilter)}</select></div>`
        : '') +
      `<div style="margin-top:10px">${field('filter', patch ? '筛选 Patch' : m ? '筛选模块或规则' : '筛选经验', S.listQ)}</div></div><div id="catalog"></div>`;
    refreshCatalog(true);
  }
  function entryKey(x) {
    return S.view === 'patch' ? x.patch : S.view === 'module' ? x.id : x.path + '#' + x.line;
  }
  function refreshCatalog(selectFirst = false) {
    const cat = $('catalog'),
      prev = cat.scrollTop;
    let q = S.listQ.trim().toLowerCase();
    curEntries = listBase().filter(
      (x) =>
        !q ||
        [
          x.id,
          x.title,
          x.path,
          x.module_id,
          x.domain_id,
          mod(x.module_id),
          S.view === 'patch' ? patchName(x) : '',
          S.view === 'module'
            ? data.rule
                .filter((z) => z.module_id === x.id)
                .map((z) => z.id + ' ' + (z.aliases || []).join(' ') + ' ' + z.title + ' ' + (z.body || ''))
                .join(' ')
            : '',
        ]
          .join(' ')
          .toLowerCase()
          .includes(q),
    );
    $('total').textContent = curEntries.length;
    if (selectFirst && !curEntries.some((x) => entryKey(x) === S.focus)) {
      S.focus = curEntries.length ? entryKey(curEntries[0]) : '';
      resetPanel();
    }
    const isPatch = S.view === 'patch';
    cat.innerHTML =
      curEntries
        .map((x, i) => {
          const sel = entryKey(x) === S.focus;
          const n = isPatch ? stat(items(x, 'task')) : null;
          let line = isPatch
            ? stateBadge(x.status)
            : S.view === 'module'
              ? `<span class="small mute">${data.rule.filter((y) => y.module_id === x.id).length} 条</span>`
              : '';
          let foot = isPatch
            ? x.task_count === null
              ? `<div class="step">未建任务清单</div>`
              : `<div class="step"><span class="micro"><span class="barDone" style="width:${n.pct}%"></span></span>${n.done} / ${n.n} 项<span class="state clip">${esc(x.revision || '')}</span></div>`
            : '';
          const title = isPatch ? patchName(x) : x.title;
          const path = isPatch
            ? x.id
            : S.view === 'module'
              ? x.id
              : x.path.split('/').pop() + ' · L' + x.line;
          return button(
            'entry',
            i,
            `<div class="spread"><b class="entryTitle clip">${esc(title)}</b>${line}</div><div class="pathHint clip">${esc(path)}</div>${foot}`,
            'entry ' + (sel ? 'on' : ''),
            title + ' · ' + (x.module_id || x.path) + ' · ' + path,
            sel ? 'aria-current="true"' : '',
          );
        })
        .join('') ||
      empty(
        isPatch && !data.patch.length ? '暂无 Patch' : '未找到条目',
        isPatch && !data.patch.length ? '当前项目还没有登记变更。' : '试试其他业务域或关键词。',
        button(
          isPatch && !data.patch.length ? 'view' : 'all',
          'module',
          isPatch && !data.patch.length ? '查看现行规格' : '清除筛选',
          'btn',
        ),
      );
    cat.scrollTop = selectFirst ? 0 : prev;
  }
  function closeNav() {
    nav.classList.remove('open');
    side.classList.remove('open');
    $('shade').hidden = true;
  }
  function resetPanel() {
    S.tab = 'task';
    S.taskState = '';
    S.needsReview = false;
    S.q = '';
  }
  function resetLayout() {
    closeNav();
    left();
    renderNav();
    drawMain();
  }
  function goView(k, domain = '') {
    S.view = k;
    S.dom = domain;
    S.listQ = '';
    S.phase = 'all';
    S.moduleFilter = '';
    S.focus = '';
    resetPanel();
    resetLayout();
  }
  function activateEntry(x, kind, tab = '') {
    if (!x) return;
    if (kind === 'book') {
      S.view = 'book';
      S.focus = x.path + '#' + x.line;
    } else if (kind === 'rule' || kind === 'module') {
      S.view = 'module';
      S.focus = kind === 'rule' ? x.module_id : x.id;
    } else {
      S.view = 'patch';
      S.focus = x.patch;
    }
    S.dom = S.moduleFilter = S.listQ = '';
    S.phase = 'all';
    resetPanel();
    S.tab = tab || (kind === 'ac' ? 'ac' : 'task');
    resetLayout();
    const a = $('catalog').querySelector('.entry.on');
    if (a) a.scrollIntoView({ block: 'nearest' });
  }
  function frame(x, title, secondary, chips = '') {
    const d = x.domain_id ? dom(x.domain_id) : '经验目录',
      m = x.module_id ? x.module_id : x.path.split('/').pop();
    return `<div class="spread"><div class="detailway">${ic('folder', 'folder')}<span class="clip">${esc(d)}</span>${ic('chev', 'chev')}<span class="clip mono dompath">${esc(m)}</span></div>${src(x)}</div><div class="titleRow"><h1>${esc(title)}</h1>${chips}</div><div class="subtitle">${esc(secondary)}</div>`;
  }
  function drawMain() {
    main.scrollTop = 0;
    let x =
      S.view === 'patch'
        ? patches.get(S.focus)
        : S.view === 'module'
          ? mods.get(S.focus)
          : data.book.find((v) => v.path + '#' + v.line === S.focus);
    if (!x || !curEntries.length) {
      const noPatch = S.view === 'patch' && !data.patch.length;
      const noSpec = S.view === 'module' && !data.module.some((m) => m.spec),
        noBook = S.view === 'book' && !data.book.length;
      let message = '切换业务域或清除筛选后重新查看。',
        title = '当前筛选下没有条目';
      let action = button('all', '', '重置筛选', 'btn');
      if (noPatch || noSpec || noBook) {
        message = noPatch
          ? '尚无已登记的 Patch 和任务清单。'
          : noBook
            ? '经验目录沿 Runbook 首页登记的资料列出二级标题。'
            : '可查看项目业务地图中的主规格登记。';
        title = noPatch ? '暂无 Patch' : noBook ? '暂无经验条目' : '暂无已登记的主规格';
        action = data.module.some((m) => m.spec)
          ? button('view', 'module', '浏览现行规格', 'btn')
          : data.patch.length
            ? button('view', 'patch', '浏览变更与任务', 'btn')
            : '';
      }
      main.innerHTML = empty(title, message, action);
      return;
    }
    main.innerHTML = `<div class="inside" id="inside"></div>`;
    const root = $('inside');
    if (S.view === 'patch') {
      const t = items(x, 'task'),
        a = items(x, 'ac'),
        z = stat(t);
      if (!t.length && a.length && S.tab === 'task') S.tab = 'ac';
      const header = frame(
        x,
        patchName(x),
        [patchName(x) !== x.title ? x.title : '', x.id].filter(Boolean).join('  ·  '),
        stateBadge(x.status) + (x.revision ? `<span class="rev">${esc(x.revision)}</span>` : ''),
      );
      const metrics =
        x.task_count === null || !z.n
          ? `<div class="notice">${ic('info')}${x.task_count === null ? '尚未建立任务清单。' : '清单中未找到可索引任务。'}可查阅目标与验收条件。</div>`
          : `<div class="summary"><div class="left"><div class="metric"><b>${z.done}</b><span>/ ${z.n} 项已完成</span><strong>${z.pct}%</strong></div><div class="track"><span class="barDone" style="width:${(100 * z.done) / z.n}%"></span><span class="barActive" style="width:${(100 * z.active) / z.n}%"></span><span class="barOther" style="width:${(100 * z.other) / z.n}%"></span></div></div><div class="legends">${[
              ['已完成', z.done, '#229d85'],
              ['进行中', z.active, '#5793d6'],
              [
                t.some((y) => !['pending', 'in_progress', 'completed'].includes(y.state)) ? '其他' : '待办',
                z.other,
                '#a8b8c2',
              ],
            ]
              .map(([s, n, c]) => `<div class="stat"><label>${dot(c)}${s}</label><b>${n}</b></div>`)
              .join('')}</div></div>`;
      const tabs = [
        ['task', '任务清单', 'tasks', t.length],
        ['ac', '验收与影响', 'target', a.length],
        ['graph', '依赖图', 'graph'],
        ['overview', '说明', 'file'],
      ];
      root.innerHTML =
        header +
        metrics +
        (x.review_lines.length
          ? '<div class="notice amber break">验收表中有格式异常或重复的条目，请回读 ' +
            x.review_lines.map((line) => src({ path: x.path, line })).join(' ') +
            '</div>'
          : '') +
        `<div class="tabs" id="tabs">${tabs.map(([v, n, g, c]) => button('tab', v, ic(g) + n + (c != null ? '<span class="total">' + c + '</span>' : ''), v === S.tab ? 'on' : '', '', `aria-pressed="${v === S.tab}"`)).join('')}</div><div id="panel"></div>`;
      drawTab(x);
    } else if (S.view === 'module') {
      drawRules(root, x);
    } else {
      root.innerHTML =
        frame(x, x.title, x.path) +
        section(
          '原文位置',
          src(x, true) +
            `<p class="lower">经验按二级标题列出。可复制路径和行号，回到项目查看完整条目。</p>`,
        ) +
        section(
          '同一文件中的条目',
          data.book
            .map((v, i) =>
              v.path === x.path
                ? button(
                    'bookLink',
                    i,
                    `<span class="mono mute">L${v.line}</span><span class="label">${esc(v.title)}</span>${ic('chev')}`,
                    'oneLine ' + (x === v ? 'em' : ''),
                  )
                : '',
            )
            .join(''),
        );
    }
  }

  const statusMark = (info) =>
    info.complete ? badge('完整', 'good', 'check') : badge('待复核', 'warn', 'info');
  function drawTab(p) {
    const panel = $('panel'),
      isAC = S.tab === 'ac',
      ts = items(p, 'task'),
      acs = items(p, 'ac');
    if (S.tab === 'overview') {
      panel.innerHTML =
        section('目标与范围', `<p class="para">${rich(p.body || '请沿下方来源回读原文。')}</p>`) +
        section(
          '索引位置',
          `<div class="row wrap">${src(p, true)}${ts.length ? src(ts[0], true) : ''}</div><p class="lower">${esc(p.title)} · ${esc(p.module_id)} · ${p.legacy ? '历史来源' : 'Patch 规格'}</p>`,
        ) +
        section(
          '当前快照',
          `<p class="para">已索引 ${ts.length} 项任务、${acs.length} 条验收条件。任务进度取自清单声明，实际验收以原记录为准。</p>`,
        ) +
        button('about', '', '查看快照信息 ' + ic('chev'), 'textbtn');
      return;
    }
    if (S.tab === 'graph') {
      drawGraph(panel, p);
      return;
    }
    const list = isAC ? acs : ts;
    if (!list.length) {
      panel.innerHTML = empty(
        isAC ? '没有已定位的验收条目' : p.task_count === null ? '尚未建立任务清单' : '当前清单无任务',
        '请沿来源回读 Patch 原文。',
        src(p, true),
      );
      return;
    }
    const gaps = acs.filter((a) => !a.info.complete).length;
    const filters = isAC
      ? gaps
        ? segment(
            [
              ['all', '全部 ' + acs.length],
              ['review', '待复核 ' + gaps],
            ],
            S.needsReview ? 'review' : 'all',
            'review',
          )
        : ''
      : `<select id="taskFilter" aria-label="任务状态">${options([['', '全部状态'], ...Array.from(new Set(ts.map((t) => t.state))).map((z) => [z, stateNames[z] || z])], S.taskState)}</select>`;
    panel.innerHTML = `<div class="subhead"><div class="row wrap grow">${filters}<span id="filteredCount" class="small mute"></span></div>${field('innerFilter', isAC ? '搜索 AC 或条件' : '搜索任务或编号', S.q)}</div><div id="rows"></div>`;
    drawRows(p);
  }
  // Match text without case, but preserve case when choosing a definition.
  const idRank = (id, query, folded) => (id === query ? 0 : id?.toLowerCase() === folded ? 1 : 2);
  function fileSummary(info) {
    if (!info.resolved) return '未知';
    if (info.files.length === 1) return 'L' + info.files[0].line;
    if (info.files.length) return info.files.length + ' 行';
    return info.fileTable === 'needs_review' ? '待核' : '—';
  }
  function drawRows(p) {
    const isAC = S.tab === 'ac',
      query = S.q.trim(),
      q = query.toLowerCase();
    shown = items(p, S.tab).filter(
      (x) =>
        (!isAC || !S.needsReview || !x.info.complete) &&
        (isAC || !S.taskState || x.state === S.taskState) &&
        (!q ||
          [x.title, x.id, x.body, isAC ? acName(x) : taskName(x), ...(x.info.refs || []).map((u) => u.v)]
            .join(' ')
            .toLowerCase()
            .includes(q)),
    );
    // Keep mentions searchable, but open the requested definition first.
    if (q) shown.sort((a, b) => idRank(a.id, query, q) - idRank(b.id, query, q));
    const count = shown.filter((x) => x.info.complete).length;
    $('filteredCount').textContent = S.q || S.taskState ? shown.length + (isAC ? ' 条' : ' 项') : '';
    if (!shown.length) {
      $('rows').innerHTML = empty(
        '没有匹配项',
        '可更换关键词或切换筛选。',
        button('clearRows', '', '重置筛选', 'btn'),
      );
      return;
    }
    const columns = isAC
      ? ['编号', '验收条件', '直引任务', '文件行', '定位', '']
      : ['编号', '任务名称', '前置', 'AC', '状态', ''];
    const head = `<div class="dataRow head ${S.tab}">${columns.map((x) => '<span>' + x + '</span>').join('')}</div>`;
    const rows = shown
      .map((x, i) => {
        const a = x.info,
          ds = [...new Set((a.direct || []).map((d) => d.key))]
            .map((k) => data.task[+k]?.id)
            .filter(Boolean);
        const title = isAC ? acName(x) : taskName(x);
        const direct = !a.resolved ? '未知' : ds.length === 1 ? ds[0] : ds.length ? ds.length + ' 项' : '—';
        const fileText = isAC ? fileSummary(a) : '';
        const nameLine =
          esc(x.path.split('/').pop()) + ' · L' + x.line + (!isAC && !x.info.complete ? ' · 需复核' : '');
        const meta = isAC
          ? `<span class="ref" data-prefix="直引 ">${esc(direct)}</span><span class="minor">${fileText}</span>`
          : `<span class="minor">${a.blockers?.length || '—'}</span><span class="ref" data-prefix="AC ">${(a.refs || []).filter((t) => t.field === 'acs').length || '—'}</span>`;
        return button(
          'detail',
          i,
          `<span class="mono em dID">${esc(x.id)}${isAC && fileText !== '—' ? '<span class="mobileFile"> · ' + esc(fileText) + '</span>' : ''}</span><span class="dataName">${esc(title)}<small>${nameLine}</small></span>${meta}<span class="bmark">${isAC ? statusMark(a) : stateBadge(x.state)}</span><span class="more">${ic('chev')}</span>`,
          'dataRow ' + S.tab,
          x.id + ' ' + title + ' · 查看详情',
        );
      })
      .join('');
    const tail = isAC
      ? `<div class="lower">${ic('info')}<span>${count} / ${shown.length} 条定位完整。文件行只列明确登记的关联。</span></div>`
      : `<div class="lower">${ic('info')}<span>任务状态来自原清单，点击可查看依据与上下游。</span></div>`;
    $('rows').innerHTML = '<div class="results">' + head + rows + '</div>' + tail;
  }
  function drawRules(root, m) {
    const rules = data.rule.filter((x) => x.module_id === m.id),
      needs = data.reviews.includes(m.spec);
    const intro = m.body || m.overview || '';
    root.innerHTML =
      frame({ ...m, path: m.spec, line: m.spec_line }, m.title, m.id, badge(m.version || '现行', 'good')) +
      (intro ? `<p class="para" style="margin-top:17px">${rich(clip(intro, 255))}</p>` : '') +
      (needs
        ? `<div class="notice amber">${ic('info')}这份主规格有待回读内容，以下只列能定位的规则。</div>`
        : '') +
      `<div class="subhead" style="margin-top:24px"><h2>现行规则 <span class="mute small">${rules.length} 条</span></h2>${field('ruleQ', '搜索规则或编号', S.q)}</div><div id="rules"></div>`;
    drawRuleItems(m);
  }
  function drawRuleItems(m) {
    const q = S.q.toLowerCase().trim();
    $('rules').innerHTML =
      data.rule
        .map((x, i) => {
          if (
            x.module_id !== m.id ||
            (q && ![x.title, x.id, ...(x.aliases || []), x.body].join(' ').toLowerCase().includes(q))
          )
            return '';
          const impact = x.info.resolved
            ? `${new Set(x.info.direct.map((d) => d.key)).size} 项直引 · ${x.info.downstream.length} 项下游`
            : '影响未知，请回读';
          return `<article class="rule" id="rule${i}"><div class="spread"><h3>${esc(x.title)}</h3>${src(x)}</div><div class="keyline mono break">${esc(x.id)}</div><p class="para">${rich(shorten(x.body, 320) || '沿来源查看原文。')}</p><div class="footer spread"><span class="note">${impact}</span>${button('rule', i, '查看影响 ' + ic('chev'), 'textbtn')}</div></article>`;
        })
        .join('') ||
      empty('此处没有可定位的规则', '可沿目录或主规格回读条款。', src({ path: m.spec, line: m.spec_line }, true));
  }
  function shorten(x, n) {
    return x && x.length > n ? x.slice(0, n) + '…' : x;
  }
  function drawGraph(panel, p) {
    const ts = items(p, 'task');
    if (!ts.length) {
      panel.innerHTML = empty('没有任务依赖图', '此 Patch 未登记可绘制的任务。');
      return;
    }
    const keys = new Set(ts.map((t) => t.key)),
      rel = new Map(),
      levels = new Map();
    let ext = 0,
      missing = 0,
      cycle = false;
    for (const t of ts) {
      let a = [];
      for (const b of t.info.blockers || []) {
        if (b.key == null) missing++;
        else if (!keys.has(b.key)) ext++;
        else if (!a.includes(b.key)) a.push(b.key);
      }
      rel.set(t.key, a);
    }
    function depth(key, vis = new Set()) {
      if (levels.has(key)) return levels.get(key);
      if (vis.has(key)) {
        cycle = true;
        return 0;
      }
      vis.add(key);
      const v = Math.max(0, ...rel.get(key).map((k) => 1 + depth(k, vis)));
      vis.delete(key);
      levels.set(key, v);
      return v;
    }
    ts.forEach((t) => depth(t.key));
    const cols = new Map();
    ts.forEach((t) => {
      const i = cycle ? 0 : levels.get(t.key);
      if (!cols.has(i)) cols.set(i, []);
      cols.get(i).push(t);
    });
    const h = 78,
      w = 166,
      dx = 211,
      dy = 106,
      max = Math.max(...Array.from(cols.values()).map((a) => a.length)),
      width = cols.size * dx - 15,
      height = max * dy + 14,
      pos = {};
    cols.forEach((list, i) =>
      list.forEach((t, j) => {
        pos[t.key] = { x: 15 + i * dx, y: 20 + j * dy + ((max - list.length) * dy) / 2 };
      }),
    );
    let lines = [],
      nodes = [];
    for (const t of ts) {
      const a = pos[t.key];
      if (!cycle)
        for (const id of rel.get(t.key)) {
          const b = pos[id],
            y1 = b.y + h / 2,
            y2 = a.y + h / 2;
          lines.push(
            `<path d="M${b.x + w} ${y1} C ${b.x + w + 28} ${y1}, ${a.x - 28} ${y2}, ${a.x - 4} ${y2}" fill="none" stroke="#7caaa7" stroke-width="1.5" marker-end="url(#arr)"/>`,
          );
        }
      nodes.push(
        button(
          'task',
          t.key,
          `<div class="spread"><b class="mono clip">${esc(t.id)}</b>${stateBadge(t.state)}</div><span class="clip">${esc(taskName(t))}</span>`,
          'gNode',
          t.id + ' ' + taskName(t),
          `style="left:${a.x}px;top:${a.y}px;width:${w}px;height:${h}px"`,
        ),
      );
    }
    panel.innerHTML =
      `<div class="subhead"><h2>前置 → 下游</h2><span class="note">${ts.length} 项任务 · ${lines.length} 条本组依赖</span></div>` +
      (ext || missing || cycle
        ? `<div class="notice amber">${cycle ? '有环路，已停止连线。' : ''}另有 ${ext} 项跨 Patch 前置、${missing} 项待核对，请查看任务详情。</div>`
        : '') +
      `<div class="graph" tabindex="0"><div class="canvas" style="width:${width}px;height:${height}px"><svg width="${width}" height="${height}" aria-hidden="true"><defs><marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10" fill="#7caaa7"/></marker></defs>${lines.join('')}</svg>${nodes.join('')}</div></div><p class="lower">按清单的 blocked_by 声明连线，可左右滚动并点选任务。</p>`;
  }

  function taskLink(key, hint = '') {
    const t = data.task[+key];
    if (key == null || !t) return '<span class="mute">未定位</span>';
    return button(
      'task',
      t.key,
      `<b class="mono em">${esc(t.id)}</b><span class="label">${esc(taskName(t))}<small>${esc(t.module_id)} / ${esc(patches.get(t.patch)?.id)} · L${t.line}${hint ? ' · ' + esc(hint) : ''}</small></span>${stateBadge(t.state)}${ic('chev')}`,
      'oneLine',
    );
  }
  function dependencyEnd(key) {
    const task = data.task[+key];
    const owner = task.module_id + ' / ' + patches.get(task.patch).id;
    return button(
      'task',
      key,
      `<b class="em">${esc(task.id)}</b><small>${esc(owner)}</small>`,
      'chip',
      `${owner} · ${task.id} · ${task.path}#L${task.line}`,
    );
  }
  function refLink(ref, x, source = '声明') {
    const t = ref.target;
    let dest = null;
    if (t?.kind === 'ac') {
      let j = data.ac.findIndex(
        (q) => q.path === t.path && q.line === t.line && q.id === t.id && q.patch === (t.patch || x.patch),
      );
      if (j !== -1) dest = ['ac', j];
    }
    if (t?.kind === 'rule') {
      let j = data.rule.findIndex((q) => q.path === t.path && q.line === t.line);
      if (j !== -1) dest = ['rule', j];
    }
    const role = ref.role === 'question' ? '问题 ' : ref.role === 'criterion' ? '判据 ' : '';
    const msg = `<span class="label break">${role}${esc(ref.v)}<small>${source} L${ref.line} · ${t ? esc(t.path) + '#L' + t.line : '待复核'}</small></span>`;
    if (dest) return button(dest[0], dest[1], msg + ic('chev'), 'oneLine');
    return `<div class="oneLine">${msg}${t ? src(t) : badge('待复核', 'warn')}</div>`;
  }
  function historyRow(row, x) {
    const rules = row.rules.map((rule) => {
      const target = rule.current;
      let text = rule.label || target?.id || '规则';
      if (!target) {
        text += ` · ${rule.link} · 现行规则无法定位`;
      } else {
        if (txt(text) !== target.id) text += ' · ' + target.id;
        text += ' · 现行 ' + (target.version || '版本未知');
        if (!row.version || !target.version) text += ' · 版本待复核';
        else if (rule.version_changed) text += ' · 版本有变化，需复核';
      }
      return refLink({ v: text, target, line: row.line }, x, '收尾');
    });
    const scope = row.association === 'grouped' ? '分组关联' : '单项关联';
    return `<div class="box"><div class="spread"><b class="break">${esc(row.module)} · ${esc(row.version || '历史版本未知')}</b>${src(row)}</div>
      <div class="small mute break">${scope} ${esc(row.ac_cell)} · 命中 ${esc(row.acs.join('、'))}</div>
      ${rules.join('') || '<p class="notice amber">缺少现行规则链接，请回读。</p>'}</div>`;
  }
  function questionGroups(refs, x) {
    // Context emits each declaration as a question followed by its criterion.
    // Start a fresh group even when the same pair was declared twice.
    const groups = [];
    for (const ref of refs) {
      if (ref.field !== 'questions') continue;
      if (ref.role === 'question') groups.push([]);
      groups[groups.length - 1].push(refLink(ref, x));
    }
    if (!groups.length) return '';
    return section(
      '问题与判据 · ' + groups.length + ' 组',
      groups.map((pair) => `<div class="box">${pair.join('')}</div>`).join(''),
    );
  }
  function getDrawer(kind, i) {
    const x = data[kind][i],
      a = x.info,
      isA = kind === 'ac',
      isT = kind === 'task',
      p = patches.get(x.patch);
    const title = isA ? acName(x) : isT ? taskName(x) : x.title;
    let html = `<div class="small mute break">${esc(mod(x.module_id))} · ${esc(p?.id || x.module_id)}${x.revision ? ' · ' + esc(x.revision) : ''}</div><h1 id="sheetTitle">${esc(x.id)}　${esc(title)}</h1><div class="row wrap">${isT ? stateBadge(x.state) : ''}${statusMark(a)}<span class="small mute">${isA ? 'AC 影响分析' : isT ? '任务上下文' : '现行规则影响'}</span></div>${src(x, true)}`;
    if (!isA && x.body)
      html += section(isT ? '任务摘录' : '规则摘录', `<p class="para">${rich(x.body)}</p>`);
    if (!a.resolved) {
      const locations = a.lines.map((line) => src({ path: x.path, line }));
      html += `<div class="notice amber">影响未知。无法唯一定位，请回读原文核对引用、下游及文件关联。<div class="row wrap">${locations.join('')}</div></div>`;
    } else if (isA) {
      let lines = a.direct || [],
        file = a.files || [],
        ds = a.downstream || [];
      let dsIds = [...new Set(lines.map((v) => v.key))];
      html += section(
        '直接引用 · ' + dsIds.length,
        dsIds.map((k) => taskLink(k, '声明 L' + lines.find((v) => v.key === k).line)).join('') ||
          '<p class="mute small">未找到明确的任务声明。</p>',
      );
      html += section(
        '下游任务 · ' + ds.length,
        ds.map((d) => taskLink(d.key, '距离 ' + d.distance)).join('') ||
          '<p class="mute small">没有可达的下游任务。</p>',
      );
      const hint = {
        recognized: '文件表可识别，没有登记此 AC 的文件行。',
        absent: '没有文件影响表。',
        needs_review: '此表还有缺口，需回读原文。',
      };
      html += section(
        '文件记录 · ' + file.length,
        file
          .map(
            (f) =>
              `<div class="file"><div class="spread">${badge(f.association === 'grouped' ? '分组关联' : '单项关联', 'blue')}${src({ path: x.path, line: f.line })}</div><p class="para">${rich(f.file)}</p><p class="mono em">${esc(f.ac_cell)}</p>${f.sync ? `<details><summary class="textbtn">同步说明</summary><p class="para">${rich(f.sync)}</p></details>` : ''}</div>`,
          )
          .join('') ||
          `<p class="notice">${esc(hint[a.fileTable] || '文件信息无法确定。')}空结果不能排除实际代码影响。</p>`,
      );
    } else {
      if (isT) {
        html += section(
          '前置任务 · ' + (a.blockers?.length || 0),
          (a.blockers || [])
            .map((v) =>
              v.key != null
                ? taskLink(v.key, '声明 L' + v.line)
                : `<div class="oneLine">${esc(v.name)} ${badge('未定位', 'warn')}</div>`,
            )
            .join('') || '<p class="small mute">未声明前置任务。</p>',
        );
      } else
        html += section(
          '直接引用',
          (a.direct || []).map((d) => taskLink(d.key, '声明 L' + d.line)).join('') ||
            '<p class="small mute">没有找到明确的任务声明。</p>',
        );
      html += section(
        '下游任务 · ' + (a.downstream?.length || 0),
        (a.downstream || []).map((d) => taskLink(d.key, '距离 ' + d.distance)).join('') ||
          '<p class="small mute">没有可达的下游任务。</p>',
      );
      if (isT) {
        for (const [f, n] of [
          ['acs', '验收引用'],
          ['rules', '规则引用'],
        ]) {
          const refs = a.refs.filter((u) => u.field === f);
          if (refs.length)
            html += section(n + ' · ' + refs.length, refs.map((z) => refLink(z, x)).join(''));
        }
        html += questionGroups(a.refs, x);
      }
      if (a.evidence?.length)
        html += section(
          '证据位置 · ' + a.evidence.length,
          a.evidence
            .map(
              (e) =>
                `<div class="oneLine"><span class="label">${esc(e.text || '证据')}<small>声明 L${e.line} · ${esc(e.status)}</small></span>${e.target ? src(e.target) : ''}</div>`,
            )
            .join(''),
        );
    }
    if (isA) {
      const heads = cells(x.headers),
        vs = cells(x.body),
        start = heads[0] === 'ID / 状态' ? 0 : 1;
      html += section(
        '验收条件 · L' + x.line,
        heads.length === vs.length
          ? vs
              .slice(start)
              .map(
                (v, k) =>
                  `<div class="box"><b class="small em">${esc(heads[k + start])}</b><p class="para">${rich(v)}</p></div>`,
              )
              .join('')
          : `<p class="para">${rich(x.body)}</p>`,
      );
    }
    if (a.edges?.length)
      html += section(
        '依赖路径',
        a.edges
          .map(
            (e) =>
              `<div class="oneLine">${dependencyEnd(e.a)}${ic('next')}${dependencyEnd(e.b)}<span class="mono mute" title="下游任务的前置声明">L${e.line}</span></div>`,
          )
          .join(''),
      );
    if (a.mentions?.length)
      html += section(
        '正文提及 · ' + a.mentions.length,
        `<p class="note">仅供回读，未用来推断依赖。</p>` +
          a.mentions.map((m) => taskLink(m.key, '提及 L' + m.line)).join(''),
      );
    if (a.history?.length)
      html += section(
        '收尾记录',
        a.history.map((row) => historyRow(row, x)).join(''),
      );
    if (a.gaps?.length)
      html += section(
        '待复核 · ' + a.gaps.length,
        a.gaps
          .map(
            (g) =>
              `<div class="notice amber">${esc(g.message)}<div class="break small">${esc(g.code)} · ${esc(g.path || x.path)} #L${g.line || x.line}</div></div>`,
          )
          .join(''),
      );
    if (a.review?.length)
      html += section(
        '回读原文',
        `<p class="note">含超出摘录长度或待核实的来源，点击可复制路径。</p>` +
          a.review.map((path) => `<div>${src({ path }, true)}</div>`).join(''),
      );
    if (a.sid)
      html += `<div class="metaLine"><span>查询快照</span>${button('copy', a.sid, esc(a.sid.slice(0, 14)) + '… ' + ic('copy'), 'sourcebtn', '复制查询快照 ID')}</div>`;
    html += `<p class="lower">完整性仅说明可机械定位的引用与记录。请以项目原文和实际验收为准。</p>`;
    return html;
  }
  function show(kind, i, push = true) {
    if (finder.open) finder.close();
    if (push) stack.push([kind, i]);
    let name = {
      about: '快照信息',
      ac: '验收与影响',
      task: '任务详情',
      rule: '规则详情',
      copyFail: '复制来源',
    }[kind];
    let html = '';
    if (kind === 'about') {
      const rows = [
        ['项目', data.project],
        ['生成时间', data.when.replace('T', ' ')],
        ['业务域 / 模块', data.domain.length + ' / ' + data.module.length],
        ['现行规则', data.rule.length],
        ['Patch / 任务', data.patch.length + ' / ' + data.task.length],
        ['验收条目', data.ac.length],
        ['经验条目', data.book.length],
      ];
      html =
        `<h1 id="sheetTitle">${esc(data.project)}</h1><div class="notice">这是生成时的离线快照。修改 Markdown 后重新生成，再刷新浏览器。</div>` +
        (data.regenerate
          ? section(
              '在项目根目录重新生成',
              `<div class="box"><code class="break">${esc(data.regenerate)}</code></div>` +
                button('copy', data.regenerate, ic('copy') + '复制命令', 'btn', '复制重新生成命令'),
            )
          : '') +
        rows.map(([a, b]) => `<div class="metaLine"><span>${a}</span><b>${esc(b)}</b></div>`).join('') +
        section(
          '索引快照',
          Object.entries({ preview: data.snapshot_id, context: data.base, runbook: data.runbook })
            .filter(([, value]) => value)
            .map(
              ([a, b]) =>
                `<div class="metaLine"><span class="mono">${a}</span>${button('copy', b, esc(b.slice(0, 16)) + '…' + ic('copy'), 'sourcebtn', '复制完整快照 ID')}</div>`,
            )
            .join(''),
        ) +
        section(
          '阅读说明',
          `<p class="para">内容来自项目的 Ming Index 和已登记的 Markdown。来源栏保留原始编号、路径和行号。任务进度按清单声明计数，业务验收另行核对。\n\n正文为节选，部分地址、本机路径和凭据值已省略，仍可能含有敏感资料。仅在具备访问权限的范围内使用。</p>`,
        );
      if (data.reviews.length)
        html += section('主规格待回读', data.reviews.map((path) => src({ path }, true)).join(''));
    } else if (kind === 'copyFail')
      html = `<h1 id="sheetTitle">手动复制</h1><textarea class="pathbox" readonly>${esc(copyFail)}</textarea>`;
    else html = getDrawer(kind, i);
    sheet.innerHTML = `<div class="sheetTop"><div class="row">${stack.length > 1 ? ib('back', 'back', '返回') : ic(kind === 'task' ? 'tasks' : kind === 'ac' ? 'target' : 'file')}<b>${name}</b></div>${ib('close', 'close', '关闭详情')}</div><div class="sheetBody">${html}</div>`;
    if (!sheet.open) sheet.showModal();
    sheet.scrollTop = 0;
    sheet.querySelector('[data-act="close"]').focus({ preventScroll: true });
  }
  function openSearch(q = '') {
    finder.innerHTML = `<div class="findhead row">${ic('search')}<input type="search" id="global" placeholder="搜索当前项目的标题、编号或摘录" aria-label="搜索" autocomplete="off" class="grow" value="${esc(q)}">${ib('closeSearch', 'close', '关闭搜索')}</div><div id="findBody"></div>`;
    finder.showModal();
    $('global').focus();
    updateSearch(q);
  }
  function updateSearch(input) {
    const query = input.trim(),
      q = query.toLowerCase(),
      tokens = query.split(/\s+/),
      words = q.split(/\s+/);
    const list = q
      ? index
          .filter((o) => words.every((w) => o.terms.includes(w) || o.body.includes(w)))
          .sort((a, b) => score(a) - score(b))
      : index
          .filter((o) => o.k === (S.view === 'patch' ? 'patch' : S.view === 'book' ? 'book' : 'rule'))
          .slice(0, 14);
    function rank(o) {
      const id = o.x.id;
      const match = idRank(id, query, q);
      if (match < 2) return match;
      if (id && tokens.includes(id)) return 2;
      if (id && words.includes(id.toLowerCase())) return 3;
      if (o.title.toLowerCase() === q) return 4;
      if (words.every((w) => o.terms.includes(w))) return 5;
      return o.terms.includes(q) ? 6 : 7;
    }
    function score(o) {
      return rank(o) + (o.x.patch === S.focus || o.x.module_id === S.focus ? 0 : 0.2);
    }
    found = list;
    $('findBody').innerHTML =
      `<div class="findsection">${q ? '找到 ' + list.length + ' 项' : '快速打开'} · ${esc(data.project)}</div>` +
      list
        .map((o, j) =>
          button(
            'found',
            j,
            `<span class="tag">${{ patch: 'Patch', task: '任务', ac: 'AC', rule: '规则', module: '模块', book: '经验' }[o.k]}</span><span class="grow"><b class="clip">${o.k !== 'patch' && o.x.id ? esc(o.x.id) + '　' : ''}${esc(o.title)}</b><small class="clip" style="display:block">${esc(o.subtitle)}</small></span>${ic('chev')}`,
            'found',
          ),
        )
        .join('') +
      (list.length ? '' : empty('没有匹配结果', '换个编号或关键词再试。'));
    $('findBody').scrollTop = 0;
  }

  async function copy(s, b) {
    let ok = false;
    if (navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(s);
        ok = true;
      } catch {}
    }
    if (!ok) {
      const t = D.createElement('textarea');
      t.value = s;
      t.style.cssText = 'position:fixed;opacity:0;top:0;left:0';
      (sheet.open ? sheet : D.body).append(t);
      t.select();
      try {
        ok = D.execCommand('copy');
      } catch {}
      t.remove();
      b.focus({ preventScroll: true });
    }
    if (!ok) {
      copyFail = s;
      show('copyFail');
      sheet.querySelector('textarea').select();
      return;
    }
    const old = b.innerHTML;
    b.textContent = '已复制';
    setTimeout(() => {
      if (b.isConnected) b.innerHTML = old;
    }, 1350);
  }
  function openResult(v) {
    const f = found[+v];
    if (!f) return;
    finder.close();
    if (f.k === 'module' && !f.x.spec) {
      goView('patch', f.x.domain_id);
      S.moduleFilter = f.x.id;
      resetLayout();
      return;
    }
    activateEntry(f.x, f.k);
    if (['ac', 'rule', 'task'].includes(f.k)) show(f.k, f.i);
  }
  function handleAction(a, v, b) {
    switch (a) {
      case 'copy':
        copy(v, b);
        break;
      case 'sidebar':
        side.classList.add('open');
        $('shade').hidden = false;
        break;
      case 'mobileList':
        nav.classList.add('open');
        $('catalog').querySelector('.entry.on')?.scrollIntoView({ block: 'nearest' });
        break;
      case 'hideNav':
        closeNav();
        break;
      case 'view':
        goView(v);
        break;
      case 'domain': {
        let k = S.view;
        if (k === 'book') k = data.patch.length ? 'patch' : 'module';
        if (
          v &&
          k === 'module' &&
          !data.module.some((m) => m.spec && m.domain_id === v) &&
          data.patch.some((p) => p.domain_id === v)
        )
          k = 'patch';
        else if (
          v &&
          k === 'patch' &&
          !data.patch.some((p) => p.domain_id === v) &&
          data.module.some((m) => m.spec && m.domain_id === v)
        )
          k = 'module';
        goView(k, v);
        if (matchMedia('(max-width:780px)').matches) nav.classList.add('open');
        break;
      }
      case 'all':
        goView(S.view);
        if (matchMedia('(max-width:780px)').matches) nav.classList.add('open');
        break;
      case 'entry': {
        S.focus = entryKey(curEntries[+v]);
        resetPanel();
        closeNav();
        refreshCatalog();
        drawMain();
        break;
      }
      case 'phase':
        S.phase = v;
        resetPanel();
        renderNav();
        drawMain();
        break;
      case 'tab':
        S.tab = v;
        S.q = '';
        S.needsReview = false;
        S.taskState = '';
        for (const btn of $('tabs').querySelectorAll('button')) {
          btn.classList.toggle('on', btn === b);
          btn.setAttribute('aria-pressed', btn === b ? 'true' : 'false');
        }
        drawTab(patches.get(S.focus));
        break;
      case 'clearRows':
      case 'review':
        S.q = '';
        S.needsReview = v === 'review';
        S.taskState = '';
        drawTab(patches.get(S.focus));
        break;
      case 'detail':
        show(S.tab, data[S.tab].indexOf(shown[+v]));
        break;
      case 'bookLink':
        activateEntry(data.book[+v], 'book');
        break;
      case 'task':
      case 'ac':
      case 'rule':
        show(a, +v);
        break;
      case 'back':
        stack.pop();
        show(...stack[stack.length - 1], false);
        break;
      case 'about':
        closeNav();
        show(a);
        break;
      case 'close':
        sheet.close();
        break;

      case 'search':
        closeNav();
        openSearch();
        break;
      case 'found':
        openResult(v);
        break;
      case 'closeSearch':
        finder.close();
        break;
    }
  }
  sheet.addEventListener('close', () => {
    if (!sheet.open) stack = [];
  });
  D.addEventListener('click', (e) => {
    if (e.target === $('shade')) {
      closeNav();
      return;
    }
    if ([sheet, finder].includes(e.target)) {
      const rect = e.target.getBoundingClientRect();
      if (
        e.clientX < rect.left ||
        e.clientX > rect.right ||
        e.clientY < rect.top ||
        e.clientY > rect.bottom
      )
        e.target.close();
      return;
    }
    const b = e.target.closest('[data-act]');
    if (b) handleAction(b.dataset.act, b.dataset.v, b);
  });
  D.addEventListener('input', (e) => {
    const t = e.target;
    if (t.id === 'filter') {
      S.listQ = t.value;
      refreshCatalog(true);
      drawMain();
    }
    if (t.id === 'innerFilter') {
      S.q = t.value;
      drawRows(patches.get(S.focus));
    }
    if (t.id === 'ruleQ') {
      S.q = t.value;
      drawRuleItems(mods.get(S.focus));
    }
    if (t.id === 'global') updateSearch(t.value);
  });
  D.addEventListener('change', (e) => {
    if (e.target.id === 'moduleFilter') {
      S.moduleFilter = e.target.value;
      resetPanel();
      refreshCatalog(true);
      drawMain();
    }
    if (e.target.id === 'taskFilter') {
      S.taskState = e.target.value;
      drawRows(patches.get(S.focus));
    }
  });
  D.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !sheet.open && !finder.open) closeNav();
    if (e.target.id === 'global' && e.key === 'Enter') {
      e.preventDefault();
      openResult(0);
    }
    if (e.target.id === 'global' && e.key === 'ArrowDown') {
      e.preventDefault();
      finder.querySelector('.found')?.focus();
    }
    if (
      (e.key === '/' || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k')) &&
      !['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName) &&
      !sheet.open &&
      !finder.open
    ) {
      e.preventDefault();
      closeNav();
      openSearch();
    }
  });
  init();
})();
