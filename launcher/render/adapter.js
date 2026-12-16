;(() => {
  // 头像首屏注入：把 localStorage 里的 base64 直接写成 CSS，避免刷新时先空一块再闪出来
  let uid = ''
  try { uid = localStorage.getItem('osl.uid') || '' } catch (_) {}
  let url = ''
  try { url = (uid && localStorage.getItem('osl.avatar.' + uid)) || '' } catch (_) {}
  if (!url) return
  const st = document.createElement('style')
  st.id = 'oslAvatarEarly'
  st.textContent = '.bigav{background-image:url(' + JSON.stringify(url) + ')!important;'
    + 'background-size:cover!important;background-position:center!important;color:transparent!important}'
  document.head.appendChild(st)
  const ph = document.createElement('style'); ph.id = 'oslBootHide'
  ph.textContent = 'body:not(.osl-ready) .bigav,body:not(.osl-ready) .acname,body:not(.osl-ready) .acmeta{visibility:hidden}'
  document.head.appendChild(ph)
  setTimeout(function(){ document.body.classList.add('osl-ready') }, 4000)  // 兜底：后端不通也别一直空着
  const img = new Image(); img.src = url        // 预热解码
})();
/* OSL Electron 适配层：把静态设计稿接到 window.osl */
(() => {
  const api = window.osl
  if (!api) return

  // 账号列表在启动、账号页、切换账号、模板页会各取一次；共用在途请求和短缓存，
  // 避免同一秒里后端被同一份 14 行数据打多次。增删改后显式 invalidate。
  const accCache = { at: 0, list: null, p: null }
  const accFetch = (opt) => {
    const fresh = !!(opt && opt.fresh)
    if (!fresh && accCache.list && Date.now() - accCache.at < 1500) {
      return Promise.resolve({ ok: true, data: { list: accCache.list } })
    }
    if (!fresh && accCache.p) return accCache.p
    const p = api.call('accounts', { limit: 200 }).then((r) => {
      if (r && r.ok && r.data) {
        accCache.list = r.data.list || []
        accCache.at = Date.now()
      }
      return r
    }).catch((e) => ({ ok: false, error: (e && e.message) || 'accounts failed' }))
      .finally(() => { if (accCache.p === p) accCache.p = null })
    accCache.p = p
    return p
  }
  window.__oslAccounts = {
    fetch: accFetch,
    peek: () => accCache.list,
    invalidate: () => { accCache.list = null; accCache.at = 0 }
  }

  const call = async (cmd, args) => {
    try {
      const r = await api.call(cmd, args)
      if (r && r.ok) return r.data
      window.__oslErr = cmd + ': ' + (r && r.error)
    } catch (e) {
      window.__oslErr = cmd + ': ' + e.message
    }
    return null
  }

  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
  const fmtTime = (ms) => {
    if (!ms) return '—'
    const d = new Date(ms < 1e12 ? ms * 1000 : ms)
    const p = (n) => String(n).padStart(2, '0')
    return (d.getMonth() + 1) + '-' + p(d.getDate()) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes())
  }

  const setStat = (dotId, textId, on, text) => {
    const dot = document.getElementById(dotId)
    const el = document.getElementById(textId)
    if (dot) dot.className = on ? 'ok' : ''
    if (el) {
      el.textContent = text
      el.style.color = on ? '#2fa36b' : 'var(--ink-3)'
    }
  }

  const cardByTitle = (title) =>
    [...document.querySelectorAll('.card')].find((c) => {
      const h = c.querySelector('h4')
      return h && h.textContent.trim().startsWith(title)
    })



  // ---- 账号页：用真库数据重画列表 + 详情 ----
  const CHEV = '<svg class="chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m9.6 5.6 6.4 6.4-6.4 6.4"/></svg>'

  function acctDetailHtml(a) {
    return '<dl class="kv">' +
      '<dt>uid</dt><dd>' + a.uid + '</dd>' +
      '<dt>用户名</dt><dd>' + esc(a.name || '—') + '</dd>' +
      '<dt>等级</dt><dd>' + a.level + '</dd>' +
      '<dt>存档内容</dt><dd>—</dd>' +
      '<dt>创建时间</dt><dd>—</dd>' +
      '<dt>最近登录</dt><dd>' + fmtTime(a.last) + '</dd>' +
      '</dl>' +
      '<div class="acts">' +
      '<button class="btn">导出存档…</button>' +
      '<button class="btn">导入存档…</button>' +
      '<button class="btn" style="margin-left:auto">编辑</button>' +
      '<button class="btn" style="color:#c04b4b;border-color:#efcaca;background:#fff6f6">删除</button>' +
      '</div>'
  }

  const acctState = { openUid: null }

  function renderAccounts(list) {
    const box = document.querySelector('.arlist')
    if (!box || !list || !list.length) return

    // 数据没变就别重画：保住展开态、选中和滚动位置（每 3s 刷新一次）
    const sig = list.map((a) => [a.uid, a.name, a.level, a.online ? 1 : 0].join(',')).join('|')
    if (box.dataset.sig === sig) return
    box.dataset.sig = sig

    if (acctState.openUid && !list.some((a) => String(a.uid) === String(acctState.openUid))) {
      acctState.openUid = null
    }

    box.innerHTML = list.map((a) => {
      const open = String(a.uid) === String(acctState.openUid)
      return '<div class="acct' + (open ? ' open' : '') + '" data-uid="' + a.uid + '">' +
        '<div class="ar">' +
        '<span class="dot' + (a.online ? ' ok' : '') + '"></span>' +
        '<b>' + esc(a.name || ('uid ' + a.uid)) + '</b>' +
        '<span class="au">' + a.uid + '</span>' +
        '<span class="al">等级 ' + a.level + '</span>' + CHEV +
        '</div><div class="ar-detail">' + (open ? acctDetailHtml(a) : '') + '</div></div>'
    }).join('')

    const h4 = document.querySelector('.page[data-page="account"] h4 .hint')
    if (h4) h4.textContent = list.length + ' 个账号'
    const foot = document.getElementById('sideFoot')
    const accPage0 = document.querySelector('.page[data-page="account"]')
    const tplOn0 = document.querySelector('.page[data-page="account"] .subv[data-subv="tpl"]')
    if (foot && accPage0 && accPage0.classList.contains('on') && !(tplOn0 && tplOn0.classList.contains('on'))) foot.textContent = list.length + ' 个账号'

    // 收起时把内容量出来的高度动画到 0，避免「啪」一下消失；展开由 CSS 的 acOpen 负责
    const closeDetail = (x) => {
      const d = x.querySelector('.ar-detail')
      if (!d) return
      if (!x.classList.contains('open') || !d.children.length || window.__oslAnim === false) {
        x.classList.remove('open')
        d.innerHTML = ''
        return
      }
      const h = d.offsetHeight
      if (!h) { x.classList.remove('open'); d.innerHTML = ''; return }
      const a = d.animate([{ height: h + 'px', opacity: 1 }, { height: '0px', opacity: 0 }],
        { duration: 150, easing: 'cubic-bezier(.5,.06,.7,.5)' })
      a.onfinish = () => { x.classList.remove('open'); d.innerHTML = '' }
    }

    box.querySelectorAll('.acct .ar').forEach((row) => {
      row.addEventListener('click', () => {
        const acct = row.parentElement
        const uid = acct.dataset.uid
        const wasOpen = acct.classList.contains('open')
        box.querySelectorAll('.acct').forEach((x) => { if (x !== acct) closeDetail(x) })
        if (wasOpen) { acctState.openUid = null; closeDetail(acct); return }
        acctState.openUid = uid
        acct.classList.add('open')
        const a = list.find((x) => String(x.uid) === String(uid))
        const d = acct.querySelector('.ar-detail')
        if (a && d) d.innerHTML = acctDetailHtml(a)
      })
    })
  }

  let probed = false
  async function fillProbe() {
    const r = await window.osl.call('probe')
    if (!r || !r.ok) { setTimeout(fillProbe, 800); return }
    const d = r.data
    const inp = document.querySelector('.page[data-page="settings"] .target input')
    if (inp && d.gameExe) inp.value = d.gameExe
    const dds = document.querySelectorAll('.page[data-page="settings"] .subv[data-subv="general"] .kv dd')
    if (dds.length) {
      dds[0].textContent = d.gameExeExists
        ? '已找到 · 修改 ' + d.gameMtime
        : '未找到，请点「浏览」重新选客户端'
      if (dds.length > 1) dds[1].textContent = d.dbExists ? '已就绪' : '缺少 player.db'
    }
    probed = true
  }

  // 状态卡：主进程每 2 秒推一次 status，这里只负责画，不自己轮询
  function applyStatus (st) {
    if (!st || typeof st !== 'object') return
    window.__oslLastStatus = st
    // 联机模式下前两张卡被换成了「主机 / 本机代理」，这里别抢
    if (!window.__joinShown) {
      setStat('stSrvDot', 'stSrv', !!st.server, st.server ? '运行中' : '未启动')
      setStat('stPrxDot', 'stPrx', !!st.proxy, st.proxy ? '运行中' : '未启动')
    }
    setStat('stGmDot', 'stGm', !!st.game, st.game ? '运行中' : '未启动')
    const gh = document.getElementById('stGmHint')
    if (gh && st.gate != null) gh.textContent = st.gate ? 'gate 已通' : 'gate 不通'
    const big = document.querySelector('.bigdate')
    const line = document.getElementById('clockLine')
    const season = document.getElementById('clockSeason')
    const clk = st.clock == null ? '' : String(st.clock).trim()
    if (clk && clk !== '0') {
      // 自己设过日期：直接显示游戏内日期
      if (big) big.textContent = clk
      if (line) line.textContent = '游戏时间 ' + clk
      if (season) season.textContent = '已设置'
    } else if (clk === '0') {
      // 服务端 clock.txt 里是 0，表示跟随现实时间、没偏移
      if (big) big.textContent = '真实时间'
      if (line) line.textContent = '游戏时间 未偏移，跟随现实日期'
      if (season) season.textContent = '未偏移'
    } else {
      // 读不到文件：服务端从没起来过，或者还没写
      if (big) big.textContent = '—'
      if (line) line.textContent = st.server ? '游戏时间 读取中…' : '游戏时间 未知（服务端未启动）'
      if (season) season.textContent = '未设置'
    }
    const ago = document.getElementById('updAgo')
    if (ago) {
      const d = new Date(); const p2 = (n) => String(n).padStart(2, '0')
      ago.textContent = '更新于 ' + p2(d.getHours()) + ':' + p2(d.getMinutes()) + ':' + p2(d.getSeconds())
    }
  }

  window.__oslApplyStatus = applyStatus

  async function refresh() {
    const st = await call('status')
    applyStatus(st)

    const meta = await call('meta')
    if (meta) {
      const ipb = document.querySelector('.ipstrip b')
      if (ipb && meta.ip) ipb.textContent = meta.ip
      if (meta.version) {
        const av = document.getElementById('aboutVer')
        const dv = (av && av.getAttribute('data-date')) || ''
        if (av) av.textContent = 'OSL ' + meta.version + (dv ? ' · ' + dv : '')
        const fv = document.getElementById('footVer')
        const df = (fv && fv.getAttribute('data-date')) || ''
        if (fv) fv.textContent = 'v' + meta.version + (df ? ' · ' + df : '')
      }
      if (meta.clock) {
        const big = document.querySelector('.bigdate')
        if (big) big.textContent = meta.clock
      }
    }

    const accR = await window.__oslAccounts.fetch()
    const acc = accR && accR.ok ? accR.data : null
    if (acc && acc.list && acc.list.length) {
      document.body.classList.add('osl-ready')
      // 尊重用户在“切换账号”里选的那个（'0' = 留空自动新建），别再被列表第一个覆盖
      let pref = null
      try { pref = String(window.__oslUid || localStorage.getItem('osl.uid') || '') } catch (_) {}
      // 默认不选“留空”：只有用户明确把 boot_auto 存成 true 时，‘0’ 才生效
      let cfg0 = {}
      try { const r0 = await call('cfg_get'); cfg0 = (r0 && r0.data && r0.data.cfg) || {} } catch (_) {}
      if (pref === '0' && !cfg0.boot_auto) pref = null
      const picked = (pref && pref !== '0') ? acc.list.find(a => String(a.uid) === String(pref)) : null
      const autoNew = pref === '0'
      const a0 = picked || (autoNew ? null : acc.list[0])
      if (!picked && !autoNew) window.__oslUid = Number(acc.list[0].uid) || 0
      try { if (window.__oslUid) localStorage.setItem('osl.uid', String(window.__oslUid)) } catch (_) {}
      const cur = cardByTitle('当前账号')
      if (cur) {
        const b = cur.querySelector('.brow b')
        const h = cur.querySelector('.brow .hint')
        const nm = document.querySelector('.acname')
        const ud = document.querySelector('.acmeta')
        const av = document.querySelector('.bigav')
        if (autoNew) {
          if (b) b.textContent = '留空（自动新建）'
          if (h) h.textContent = '启动时自动新建一个全新号'
          if (nm) nm.textContent = '留空（自动新建）'
          if (ud) ud.textContent = '启动时自动建号'
          if (av) av.textContent = '新'
          window.__oslUid = 0
        } else if (a0) {
          if (b) b.textContent = a0.name || ('uid ' + a0.uid)
          if (h) h.textContent = 'uid ' + a0.uid + ' · 等级 ' + a0.level + ' · 存档 ' + fmtTime(a0.last)
          if (nm) nm.textContent = a0.name || ('uid ' + a0.uid)
          if (ud) ud.textContent = 'uid ' + a0.uid + ' · 等级 ' + a0.level
          if (av) av.textContent = (a0.name || '星').slice(0, 1)
          window.__oslUid = Number(a0.uid) || 0
          try { applyAvatar(String(a0.uid)) } catch (_) {}
          // 兜底：直接按 uid 从缓存把图刷上去，别依赖异步回流
          try {
            const _u = String(a0.uid)
            const _url = localStorage.getItem('osl.avatar.' + _u) || ''
            if (av && _url) {
              av.style.backgroundImage = 'url(' + JSON.stringify(_url) + ')'
              av.style.backgroundSize = 'cover'
              av.style.backgroundPosition = 'center'
              av.style.color = 'transparent'
              av.textContent = ''
            }
          } catch (_) {}
        }
      }

    } else {
      // 一个账号都没有（全新机器 / 空库）：别把示例号留在卡上
      const cur = cardByTitle('当前账号')
      if (cur) {
        const b = cur.querySelector('.brow b')
        const h = cur.querySelector('.brow .hint')
        if (b) b.textContent = '还没有账号'
        if (h) h.textContent = '启动后进游戏会自动建一个'
      }
    }

    // 在线列表跟着服务端走，不管本机有没有账号都要刷（以前整块包在 if 里，空库就永远显示占位）
    {
      const onl = cardByTitle('在线账号')
      if (onl) {
        const box = onl.querySelector('.onl')
        if (box) {
          let live = []
          try {
            const rr = await window.osl.call('online')
            const dd = rr && rr.data ? rr.data : {}
            live = Array.isArray(dd.list) ? dd.list : []
          } catch (_) {}

          if (!document.getElementById('oslKickStyle')) {
            const st = document.createElement('style')
            st.id = 'oslKickStyle'
            st.textContent = [
              '.onl .o{display:flex;align-items:center;gap:8px;padding:6px 0}',
              '.onl .o .kick{margin-left:auto;opacity:0;transition:opacity .15s;font-size:12px;line-height:18px;padding:1px 9px;border-radius:6px;border:1px solid #e3b6b6;background:#fff;color:#c0392b;cursor:pointer}',
              '.onl .o:hover .kick{opacity:1}',
              '.onl .o .kick.ok{border-color:#c0392b;background:#c0392b;color:#fff}',
              '.onl .o .kick.no{border-color:#cfd8dc;color:#546e7a}'
            ].join('')
            document.head.appendChild(st)
          }

          box.innerHTML = live.length
            ? live.map((x) => '<div class="o" data-uid="' + x.uid + '"><i class="ok"></i><span class="nm2">' + esc(x.name || String(x.uid)) + '</span><span class="uid">' + x.uid + '</span><button class="kick" data-kick="' + x.uid + '">踢下线</button></div>').join('')
            : '<div class="hint" style="padding:8px 0">无人在线</div>'

          box.onclick = async (ev) => {
            const b = ev.target.closest('.kick'); if (!b) return
            ev.stopPropagation(); ev.preventDefault()
            const uid = b.dataset.kick
            const nmEl = b.parentElement.querySelector('.nm2')
            const nm = nmEl ? nmEl.textContent : uid
            const ok = await UI.confirm(b, {
              title: '踢下线', message: '把「' + nm + '」踢下线？他会掉线，存档不受影响。', okText: '踢下线', tone: 'danger'
            })
            if (!ok) return
            b.disabled = true; b.textContent = '踢…'
            try {
              const r = await window.osl.call('online_kick', { uid: Number(uid) })
              const d = (r && r.data) || {}
              if (d.ok) {
                UI.toast('已踢下线', { type: 'ok', detail: nm })
                setTimeout(() => { try { refresh() } catch (_) {} }, 700)
              } else {
                UI.toast('没踢掉', { type: 'err', detail: d.error || (r && r.error) || '未知原因' })
                setTimeout(() => { try { refresh() } catch (_) {} }, 2200)
              }
            } catch (e) {
              UI.toast('没踢掉', { type: 'err', detail: String(e) })
              setTimeout(() => { try { refresh() } catch (_) {} }, 2200)
            }
          }
        }
      }
    }
  }

  window.__oslStartRefresh = refresh

  const boot = () => {
    refresh()
    if (!probed) fillProbe().catch(() => {})
    // 状态卡吃主进程推送；账号/在线这些重查询改成 15 秒一次（原来 3 秒全量刷，账号查询本身要 2–4 秒）
    try { window.osl.onStatus((r) => applyStatus((r && r.data) || r)) } catch (_) {}
    setInterval(refresh, 15000)
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot)
  else boot()
})()

// ---- 道具列表：接后端 items / give（T2 第二部分）----
; (function oslItemsModule () {
  const tbl = document.getElementById('itemTbl')
  if (!tbl || !window.osl) return
  const tbody = tbl.querySelector('tbody')
  const q = document.getElementById('itemQ')
  const cat = document.getElementById('catSel')
  const sum = document.getElementById('pickSum')
  const chkAll = document.getElementById('chkAll')
  const btnFav = document.getElementById('favPick')
  const selAll = document.getElementById('selAll')
  const selNone = document.getElementById('selNone')
  const itemH4 = document.querySelector('.subv[data-subv="items"] h4')
  let mode = 'all'
  const btnMail = document.getElementById('toMail')
  const btnGive = document.getElementById('givePick')
  const head = document.querySelector('.subv[data-subv="items"] h4 .hint')
  const picked = new Map()
  const fav = { set: new Set() }
  const st = { rows: [], page: 1, size: 30, total: 0, pages: 1, owned: false }
  window.__oslItems = { attached: true, loads: 0, lastErr: null, rows: 0, page: 1, pages: 1 }

  const fmt = n => (Number(n) || 0).toLocaleString('en-US')
  const itemsSub = document.querySelector('.subv[data-subv="items"]')
  const curUid = () => {
    const p = itemsSub ? itemsSub.querySelector('.pick[data-pick]') : null
    const s = p ? String(p.dataset.pick || '').trim() : ''
    return /^\d+$/.test(s) ? Number(s) : 0
  }
  function updSum () { if (sum) sum.textContent = picked.size ? ('已选 ' + picked.size + ' 件') : '还没选' }
  function render () {
    tbody.innerHTML = ''
    if (!st.rows.length) {
      const tip = mode === 'fav'
        ? '还没有收藏——回「全部道具」勾选后点「收藏」'
        : '没有匹配的道具，换个关键词或分类试试'
      tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:#8a9aa8;padding:30px 0;font-size:13px">' + tip + '</td></tr>'
      return
    }
    for (const r of st.rows) {
      const tr = document.createElement('tr')
      tr.innerHTML = '<td class="chk"><input type="checkbox"></td>' +
        '<td class="nm"></td><td class="id"></td><td class="cat"></td>' +
        '<td class="num" style="text-align:right"></td>' +
        '<td class="qtyc"><input class="field qty" value="1"></td>'
      tr.querySelector('.nm').textContent = r.name
      tr.querySelector('.id').textContent = r.id
      tr.querySelector('.cat').textContent = r.cat || r.grp || ''
      tr.querySelector('.num').textContent = fmt(r.own)
      const cb = tr.querySelector('input[type=checkbox]')
      const qty = tr.querySelector('.qty')
      cb.checked = picked.has(r.id)
      if (cb.checked) qty.value = picked.get(r.id).num
      cb.addEventListener('change', () => {
        if (cb.checked) picked.set(r.id, { name: r.name, num: Math.max(1, Number(qty.value) || 1) })
        else picked.delete(r.id)
        updSum()
      })
      qty.addEventListener('input', () => {
        if (picked.has(r.id)) picked.get(r.id).num = Math.max(1, Number(qty.value) || 1)
      })
      tbody.appendChild(tr)
    }
    updSum()
    if (head) head.textContent = fmt(st.total) + ' 件'
    if (pageInput && document.activeElement !== pageInput) pageInput.value = st.page
    if (pageTotal) pageTotal.textContent = '/ ' + st.pages + ' 页'
    if (btnPrev) btnPrev.disabled = st.page <= 1
    if (btnNext) btnNext.disabled = st.page >= st.pages
  }
  async function load () {
    try {
      window.__oslItems.loads++
      const res = await window.osl.call('items', {
        uid: curUid(), kw: (q.value || '').trim(),
        cat: (cat && cat.value && cat.value !== '常用') ? cat.value : 'all',
        classes: mode === 'fav' ? 'fav'
      : ((cat && cat.value && cat.value !== '全部分类') ? cat.value : 'common'),
    ownedOnly: st.owned,
        offset: (st.page - 1) * st.size, limit: st.size
      })
      const d = (res && res.data) || {}
      const off = d.serverRunning === false
      st.rows = (d.rows || []).map(r => r)
      st.total = d.total || 0; st.pages = d.pages || 1; st.page = d.page || 1; st.size = d.size || st.size
      window.__oslItems.rows = st.rows.length; window.__oslItems.page = st.page; window.__oslItems.pages = st.pages
      render()
      if (off && sum) sum.textContent = '服务端未启动，列表可查，持有数暂缺'
    } catch (e) {
      window.__oslItems.lastErr = String(e)
      if (sum) sum.textContent = '读取失败：' + e
    }
  }
  // —— 翻页控件（动态插入到表格与底部按钮之间）
  const bar = document.createElement('div')
  bar.className = 'pager'
  bar.style.cssText = 'display:flex;align-items:center;gap:10px;margin:10px 0 2px;font-size:13px;color:var(--ink-3)'
  bar.innerHTML = '<label style="display:flex;align-items:center;gap:6px;cursor:pointer">' +
    '<span style="margin-left:auto"></span>' +
    '<select class="field" id="pageSize" style="width:auto;padding:4px 6px">' +
    '<option value="30" selected>每页 30</option><option value="50">每页 50</option>' +
    '<option value="100">每页 100</option></select>' +
    '<button class="btn" id="prevPage">‹ 上一页</button>' +
    '<input class="field" id="pageInput" value="1" style="width:52px;text-align:center;padding:4px 6px">' +
    '<span id="pageTotal">/ 1 页</span>' +
    '<button class="btn" id="nextPage">下一页 ›</button>'
  tbl.parentNode.insertBefore(bar, tbl.nextSibling)
  const pageInput = bar.querySelector('#pageInput')
  const pageTotal = bar.querySelector('#pageTotal')
  const btnPrev = bar.querySelector('#prevPage')
  const btnNext = bar.querySelector('#nextPage')
  const pageSize = bar.querySelector('#pageSize')
  btnPrev.addEventListener('click', () => { if (st.page > 1) { st.page--; load() } })
  btnNext.addEventListener('click', () => { if (st.page < st.pages) { st.page++; load() } })
  pageSize.addEventListener('change', () => { st.size = Number(pageSize.value) || 30; st.page = 1; load() })
  function gotoPage () {
    let n = parseInt(pageInput.value, 10)
    if (!Number.isFinite(n)) n = st.page
    st.page = Math.min(st.pages, Math.max(1, n))
    load()
  }
  pageInput.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); gotoPage() } })
  pageInput.addEventListener('change', gotoPage)
  async function loadFav () {
    try {
      const r = await window.osl.call('fav', {})
      fav.set = new Set(((r && r.data) || {}).fav || [])
    } catch (e) {}
  }
  let timer = null
  if (q) q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => { st.page = 1; load() }, 300) })
  if (cat) cat.addEventListener('change', () => { picked.clear(); st.page = 1; load() })
  const btnSearch = document.getElementById('btnItemSearch')
  if (btnSearch) btnSearch.addEventListener('click', () => { clearTimeout(timer); st.page = 1; load() })
  function note (t) {
    const el = document.getElementById('pickSum')
    if (el) el.textContent = t
  }

  function sumSel () { note('已选 ' + picked.size + ' 件') }

  if (selAll) selAll.addEventListener('click', (e) => {
    e.preventDefault()
    for (const r of st.rows) picked.set(r.id, { name: r.name, num: 1 })
    document.querySelectorAll('#itemTbl tbody tr').forEach(tr => {
      const c = tr.querySelector('input[type=checkbox]')
      if (c) c.checked = true
    })
    sumSel()
  })

  if (selNone) selNone.addEventListener('click', (e) => {
    e.preventDefault()
    picked.clear()
    document.querySelectorAll('#itemTbl tbody tr input[type=checkbox]').forEach(c => { c.checked = false })
    sumSel()
  })

  if (btnFav) btnFav.addEventListener('click', async () => {
    const ids = [...picked.keys()]
    if (!ids.length) { note('先勾选要操作的道具'); return }
    const on = mode !== 'fav'
    for (const id of ids) await window.osl.call('fav', { id, on })
    await loadFav()
    note(on ? ('已加入收藏（' + ids.length + ' 件）') : ('已移出收藏（' + ids.length + ' 件）'))
    load()
  })

  function applyMode () {
    if (!picked.size) note('已选 0 件')
    if (itemH4) itemH4.firstChild.nodeValue = (mode === 'fav' ? '收藏' : '道具列表')
    if (cat) cat.style.display = (mode === 'fav' ? 'none' : '')
    if (btnFav) btnFav.textContent = (mode === 'fav' ? '移出收藏' : '收藏')
  }

  document.querySelectorAll('.side[data-side="console"] .nav2[data-mode]').forEach(b => {
    b.addEventListener('click', () => {
      mode = (b.dataset.mode === 'fav') ? 'fav' : 'all'
      st.page = 1
      picked.clear()
      applyMode()
      load()
    })
  })
  applyMode()

  if (chkAll) chkAll.addEventListener('change', () => {
    picked.clear()
    if (chkAll.checked) for (const r of st.rows) picked.set(r.id, { name: r.name, num: 1 })
    render()
  })
  function payload () { return Array.from(picked.entries()).map(([id, v]) => [id, v.num]) }
  async function send (mode) {
    const items = payload()
    const uid = curUid()
    if (!uid || !items.length) { if (sum) sum.textContent = !uid ? '先在「发给」里选一个账号' : '先勾选要发的道具'; return }
    if (sum) sum.textContent = '发送中…'
    const r = await window.osl.call('give', { uid, items, mode })
    const d = (r && r.data) || {}
    if (sum) sum.textContent = d.ok ? (d.message || ('已' + (mode === 'mail' ? '放进邮件' : '发放') + '：' + items.length + ' 种')) : ('失败：' + (d.error || '未知'))
  }
  if (btnMail) btnMail.addEventListener('click', () => send('mail'))
  if (btnGive) btnGive.addEventListener('click', () => send('bag'))
  document.querySelectorAll('.nav2[data-subv="items"]').forEach(b => b.addEventListener('click', () => setTimeout(load, 80)))
  loadFav().then(load)
})()

// 全局刷新（Ctrl+R）；右下角那行提示写在 index.html 的 appfoot 里
document.addEventListener('keydown', function (e) {
  if ((e.ctrlKey || e.metaKey) && (e.key === 'r' || e.key === 'R')) {
    e.preventDefault()
    try { refresh(true) } catch (_) {}
  }
})

// 首屏强制回「本机」：联机块（含最近连接）默认不该露出来
function bootInit () {
  try {
    const b = document.querySelector('#seg button[data-m="local"]')
    if (b) b.click()
  } catch (_) {}
}
document.addEventListener('DOMContentLoaded', function () { setTimeout(bootInit, 260) });
;(() => {
  const st = document.createElement('style')
  st.textContent = '.rcrow{display:flex;align-items:center;gap:8px;padding:6px 0;border-top:1px dashed #e8eef3}'
    + '.rcrow:first-child{border-top:0}'
    + '.rcrow .del{margin-left:auto;border:0;background:transparent;color:#8aa0ad;cursor:pointer;font-size:12px;opacity:0;transition:opacity .12s}'
    + '.rcrow:hover .del{opacity:1}'
    + '.rcrow .del:hover{color:#c0392b}'
  document.head.appendChild(st)
})()

async function renderRecentCard () {
  const card = (typeof cardByTitle === 'function') ? cardByTitle('最近连接') : null
  if (!card) return
  let rows = []
  try {
    const r = await window.osl.call('recent')
    const d = r && r.data ? r.data : {}
    rows = Array.isArray(d.list) ? d.list : []
  } catch (_) {}
  let box = card.querySelector('.rclist')
  if (!box) {
    box = document.createElement('div')
    box.className = 'rclist'
    card.appendChild(box)
  }
  if (!rows.length) {
    box.innerHTML = '<div class="hint" style="padding:8px 0">还没有记录，进游戏连一次就会出现在这里</div>'
    return
  }
  box.innerHTML = rows.map(function (x) {
    return '<div class="rcrow" data-uid="' + x.uid + '"><span class="nm2">' + (x.name || x.uid) + '</span>'
      + '<span class="uid">' + x.uid + '</span>'
      + '<button class="del" data-uid="' + x.uid + '">删除</button></div>'
  }).join('')
  box.querySelectorAll('.del').forEach(function (b) {
    b.addEventListener('click', async function (e) {
      e.stopPropagation()
      await window.osl.call('recent_del', { uid: Number(b.dataset.uid) })
      renderRecentCard()
    })
  })
}
setTimeout(renderRecentCard, 900)
setInterval(renderRecentCard, 5000);



// ---- 设置页：环境预检（只读，五级提示里的 Alert 条）----
async function renderPreflight () {
  const host = document.querySelector('.subv[data-subv="general"]')
  if (!host) return
  let card = host.querySelector('#pfCard')
  if (!card) {
    card = document.createElement('div')
    card.id = 'pfCard'
    card.style.cssText = 'margin:0 0 14px;padding:14px 16px;background:#fff;border:1px solid #e3ebf1;border-radius:10px'
    host.insertBefore(card, host.firstChild)
  }
  let rows = []
  try {
    const r = await window.osl.call('preflight')
    const d = r && r.data ? r.data : {}
    rows = Array.isArray(d.list) ? d.list : []
  } catch (_) {}
  syncById(rows)
  if (!rows.length) {
    card.textContent = '环境预检：等后端连接…'
    if (!card.dataset.retry) { card.dataset.retry = '1'; setTimeout(function () { card.dataset.retry = ''; renderPreflight() }, 900) }
    return
  }
  const bad = rows.filter(x => !x.ok).length
  card.innerHTML = '<div style="display:flex;align-items:center;margin-bottom:8px">'
    + '<b style="font-size:14px">环境预检</b>'
    + '<span style="margin-left:auto;font-size:12px;color:#8aa0ad">'
    + (bad ? (bad + ' 项需要处理') : '全部正常') + '</span></div>'
    + rows.map(function (x) {
      const bar = x.ok ? '#e8f6ee' : '#fdecec'
      const dot = x.ok ? '#38a169' : '#c0392b'
      return '<div style="display:flex;gap:8px;align-items:baseline;padding:6px 8px;margin-top:4px;border-radius:6px;background:' + bar + '">'
        + '<i style="width:6px;height:6px;border-radius:50%;background:' + dot + ';flex:none"></i>'
        + '<b style="font-size:13px">' + (x.label || '') + '</b>'
        + '<span style="font-size:12px;color:#5b6b76;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + (x.detail || '') + '</span>'
        + (x.ok ? '' : '<span style="margin-left:auto;font-size:12px;color:#c0392b">' + (x.hint || '') + '</span>')
        + '</div>'
    }).join('')
}
setInterval(function () { if (document.querySelector('.subv[data-subv="general"]')) renderPreflight() }, 6000);


// 切到设置页立刻刷新一次，不用等轮询（pf_click_hook）
document.addEventListener('click', function () {
  setTimeout(function () {
    if (document.querySelector('.subv[data-subv="general"]')) renderPreflight()
  }, 120)
}, true)


// 用固定 id 回填「客户端」卡（不再靠 class 猜）
function syncById (rows) {
  try {
    const c = rows.find(function (x) { return x.key === 'client' })
    if (!c) return
    const inp = document.getElementById('clientPath')
    // detail 可能是路径（已保存但文件不在了），也可能就是「未设置」这种说明
    const looksPath = /[\\/]/.test(String(c.detail || ''))
    if (inp && looksPath) { inp.value = c.detail; inp.dataset.saved = c.detail }
    const st = document.getElementById('clientState')
    if (st) st.textContent = c.ok ? '已找到' : ('未设置 · ' + (c.detail || ''))
  } catch (_) {}
}


/* ===== T2 尾巴：真实指令 / 邮件 / 备份 / 预检 / 诊断（2026-12-09） ===== */
;(function () {
  const $ = (s, r) => (r || document).querySelector(s)
  const $$ = (s, r) => [...(r || document).querySelectorAll(s)]
  const call = (c, a) => window.osl.call(c, a || {})
  const base = (p) => String(p || '').split(/[\\/]/).pop()
  const logEl = () => $('#cmdLog')
  function log (a, b) {
    const el = logEl(); if (!el) return
    const d = document.createElement('div')
    d.textContent = new Date().toLocaleTimeString('zh-CN', { hour12: false }) + ' ' + a + (b ? '　' + b : '')
    el.appendChild(d); el.scrollTop = el.scrollHeight
  }
  const toast = (text, opt) => window.UI.toast(text, opt)
  const pickOf = (root) => (root || document).querySelector('.pick[data-pick]') || $('.pick[data-pick]')
  const pickValue = (root) => { const p = pickOf(root); return p ? String(p.dataset.pick || '').trim() : '' }

  async function runMail () {
    const scope = ($('#mailGo') && $('#mailGo').closest('.subv')) || document
    const u = pickValue(scope)
    if (!/^\d+$/.test(u)) {
      UI.invalid(pickOf(scope) || $('#mailTitle'), '邮件只能发给一个账号，先在「发给」里选一个')
      return
    }
    const title = ($('#mailTitle') || {}).value || ''
    const body = ($('#mailBody') || {}).value || ''
    const days = parseInt((($('#mailDays') || {}).value) || '30', 10) || 30
    const rows = $$('#att .att').map(r => {
      const i = $$('input', r)
      const nm = (i[0] && i[0].value || '').trim()
      const n = parseInt((i[1] && i[1].value) || '1', 10) || 1
      return nm ? { nm, n, el: i[0] } : null
    }).filter(Boolean)
    if (!rows.length) {
      UI.invalid($('#att .att input') || $('#addAtt'), '至少填一件附件：写道具 id 或名字，数量默认 1')
      return
    }
    const items = []
    for (const it of rows) {
      if (/^\d+$/.test(it.nm)) { items.push([parseInt(it.nm, 10), it.n]); continue }
      const r = await call('item_lookup', { q: it.nm })
      const hit = ((r.data || {}).list || [])[0]
      if (!hit || !hit.id) { UI.invalid(it.el, '没找到这个道具：' + it.nm + '，换个名字或直接填 id'); return }
      items.push([hit.id, it.n])
    }
    const r = await call('mail_send', { to: parseInt(u, 10), title, content: body, days, items })
    const d = r.data || {}
    if (d.ok) { log('mail → ' + u, '已发送 ' + (d.sent || 1) + ' 个账号'); toast('邮件已发出', { type: 'ok' }) } else { log('mail 失败', d.error || ''); UI.fail(d.error, { fallback: '邮件没发出去，再试一次；还不行看下面的输出。' }) }
  }

  async function runCmd (text) {
    const t = (text != null ? text : (($('#cmdIn') || {}).value || '')).trim()
    if (!t) return
    const r = await call('gm_send', { cmd: t })
    const d = (r && r.data) || {}
    const ok = !!(r && r.ok && d.ok)
    log(t, ok ? '已执行' : ('失败：' + (d.error || (r && r.error) || '')))
    if (!ok) UI.fail(d.error || (r && r.error), { fallback: '这条指令没执行，原因看下面输出。' })
    return ok
  }

  async function sendMailQuick (uid, items, title, content) {
    const r = await call('give', { uid, items, mode: 'mail', title: title || 'OSL 快捷发放', content: content || '' })
    const d = (r && r.data) || {}
    if (d.ok) {
      log('发放 → ' + uid + '（邮箱）', '已放进邮箱：' + items.length + ' 种')
      toast('已发到邮箱', { type: 'ok', detail: '共 ' + items.length + ' 种道具' })
    } else {
      log('发放失败', d.error || '')
      UI.fail(d.error, { fallback: '这次没发到邮箱，确认服务端在运行后再试。' })
    }
    return !!d.ok
  }

  async function giveKind (uid, kind) {
    const r = await call('give', { uid, kind })
    const d = (r && r.data) || {}
    if (d.ok) {
      const msg = d.message || '已执行'
      log('发放 → ' + uid, msg)
      toast(kind === 'resources' ? '已发到邮箱' : '已发放', { type: 'ok', detail: msg })
    } else {
      log('发放失败', d.error || '')
      UI.fail(d.error, { fallback: kind === 'tools' ? '采集工具需要角色在线；先让账号进游戏再试。' : '这次没发出去，确认服务端在运行后再试。' })
    }
    return !!d.ok
  }

  async function unlockActions (uid) {
    const r = await call('unlock_actions', { uid })
    const d = (r && r.data) || {}
    if (d.ok) {
      const msg = d.message || '已解锁全部动作表情'
      log('解锁动作 → ' + uid, msg)
      toast('已解锁全部动作表情', { type: 'ok', detail: msg })
    } else {
      log('解锁失败', d.error || '')
      UI.fail(d.error, { fallback: '解锁没完成，确认服务端在运行后再试。' })
    }
    return !!d.ok
  }

  async function askFirework (cmd) {
    const parts = String(cmd || '').trim().split(/\s+/).slice(1)
    const num = (x, d) => (x && /^\d+$/.test(x) ? x : d)
    const id = num(parts[0], '10000')
    const dur = num(parts[1], '120')
    const start = num(parts[2], '')
    const opts = [
      { id: 10000, label: '烟火大会 01 · 1' },
      { id: 10001, label: '烟火大会 01 · 2' },
      { id: 10002, label: '烟火大会 01 · 3' },
      { id: 10003, label: '烟火大会 01 · 4' },
      { id: 10004, label: '烟火大会 01 · 5' },
      { id: 10005, label: '烟火大会 01 · 6' },
      { id: 10006, label: '烟火大会 · 马年' },
      { id: 10007, label: '烟火大会 · 周年庆' }
    ]
    let htmlOpts = opts.map(o => '<option value="' + o.id + '"' + (String(o.id) === String(id) ? ' selected' : '') + '>' + o.label + '</option>').join('')
    if (!opts.some(o => String(o.id) === String(id))) {
      htmlOpts += '<option value="' + id + '" selected>自定义（' + id + '）</option>'
    }
    let eId, eDur, eStart
    await UI.modal({
      title: '放烟花',
      okText: '执行',
      html: '<div class="ui-form">' +
        '<div class="ui-row"><div class="ui-cell"><label>烟花</label><select class="field" id="fwId">' + htmlOpts + '</select></div>' +
        '<div class="ui-cell"><label>持续秒数</label><input class="field" id="fwDur" inputmode="numeric" value="' + dur + '"></div></div>' +
        '<label>开始时间（Unix 秒，留空=立即）</label><input class="field" id="fwStart" inputmode="numeric" value="' + start + '" placeholder="留空表示现在开始">' +
        '<div class="hint">对应指令：firework &lt;烟花ID&gt; &lt;持续秒数&gt; [开始时间]</div></div>',
      onMount: ({ body }) => {
        eId = body.querySelector('#fwId'); eDur = body.querySelector('#fwDur'); eStart = body.querySelector('#fwStart')
      },
      onOk: async () => {
        const vId = (eId.value || '').trim(), vDur = (eDur.value || '').trim(), vStart = (eStart.value || '').trim()
        if (!/^\d+$/.test(vId) || Number(vId) <= 0) { UI.invalid(eId, '请从列表里选一个烟花'); return false }
        if (!/^\d+$/.test(vDur) || Number(vDur) <= 0) { UI.invalid(eDur, '持续秒数填正整数，例如 120'); return false }
        if (vStart && !/^\d+$/.test(vStart)) { UI.invalid(eStart, '开始时间填 Unix 秒，或留空表示立即'); return false }
        await runCmd('firework ' + Number(vId) + ' ' + Number(vDur) + (vStart ? ' ' + Number(vStart) : ''))
        return true
      }
    })
  }

  async function askTime (cmd) {
    const parts = String(cmd || '').trim().split(/\s+/).slice(1)
    const sec = (parts[0] && /^\d+$/.test(parts[0])) ? parts[0] : '3600'
    let eSec
    await UI.modal({
      title: '改一天内的时刻',
      okText: '执行',
      html: '<div class="ui-form"><label>往后调多少秒（1–86400）</label>' +
        '<input class="field" id="tmSec" inputmode="numeric" value="' + sec + '">' +
        '<div class="hint">例如 3600 = 往后 1 小时，86400 = 往后 1 天。</div></div>',
      onMount: ({ body }) => { eSec = body.querySelector('#tmSec') },
      onOk: async () => {
        const v = (eSec.value || '').trim()
        if (!/^\d+$/.test(v) || Number(v) < 1 || Number(v) > 86400) { UI.invalid(eSec, '秒数填 1–86400 的整数'); return false }
        await runCmd('time ' + Number(v))
        return true
      }
    })
  }

  async function handleQuick (btn, c) {
    const scope = (btn && btn.closest('.subv')) || document
    const raw = pickValue(scope)
    const uidOk = /^\d+$/.test(raw)
    const needUid = (c === 'give all' || c === 'give starter' || c === 'give tools' || c === 'give actions' || /^give\s+\d+\s+\d+$/.test(c))
    if (needUid && !uidOk) {
      UI.invalid(pickOf(scope) || (btn && btn.parentElement), '先选一个具体账号再发放')
      return false
    }
    if (c === 'give all') return giveKind(Number(raw), 'resources')
    if (c === 'give starter') {
      return sendMailQuick(Number(raw), [[119, 10000], [122, 5000], [6039, 100000], [10, 2000], [1, 5000]], '新手礼包', '点数 / 积分 / 交子 / 体力 / 经验')
    }
    if (c === 'give tools') return giveKind(Number(raw), 'tools')
    if (c === 'give actions') return unlockActions(Number(raw))
    const gm = /^give\s+(\d+)\s+(\d+)$/.exec(c)
    if (gm) return sendMailQuick(Number(raw), [[parseInt(gm[1], 10), parseInt(gm[2], 10)]], 'OSL 快捷发放', '')
    if (/^firework(?:\s|$)/.test(c)) return askFirework(c)
    if (/^time(?:\s|$)/.test(c)) return askTime(c)
    return runCmd(c)
  }

  async function onDataCmd (btn) {
    if (!btn || btn.dataset.t2) return
    btn.dataset.t2 = '1'
    btn.addEventListener('click', async (e) => {
      e.preventDefault()
      const c = btn.dataset.cmd || ''
      if (c === 'mail') return runMail()
      if (c === 'clock') {
        const v = ((($('#clockIn') || {}).value) || '0').trim() || '0'
        return runCmd('clock ' + v)
      }
      return handleQuick(btn, c)
    })
  }

  function wire () {
    window.__oslBindCmd = onDataCmd
    $$('[data-cmd]').forEach(onDataCmd)

    const on = (el, fn) => { if (el && !el.dataset.t2) { el.dataset.t2 = '1'; el.addEventListener('click', e => { e.preventDefault(); fn() }) } }
    on($('#cmdGo'), () => { runCmd() })
    const cmdIn = $('#cmdIn')
    if (cmdIn && !cmdIn.dataset.t2) {
      cmdIn.dataset.t2 = '1'
      cmdIn.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); runCmd() } })
    }
    on($('#clockBack'), async () => {
      const r = await call('gm_send', { cmd: 'clock 0' })
      const d = (r && r.data) || {}
      if (!d.ok) {
        UI.fail(d.error || '服务端没开', {
          actions: [{ label: '去启动', primary: true, onClick: () => UI.go('start') }]
        })
        return
      }
      const st = await call('status')
      applyStatus(st)
      toast('已回到真实时间', { type: 'ok' })
    })
    on($('#addAtt'), () => {
      const row = document.createElement('div'); row.className = 'att'
      row.innerHTML = '<input class="field" placeholder="道具 id 或名字"><input class="field" placeholder="数量"><button class="del">×</button>'
      $('#att').appendChild(row)
    })
    on($('#fillStarter'), () => {
      const box = $('#att'); box.innerHTML = ''
      ;[[102, 10000], [103, 10000], [119, 5000], [122, 5000]].forEach(([i, n]) => {
        const row = document.createElement('div'); row.className = 'att'
        row.innerHTML = '<input class="field" value="' + i + '"><input class="field" value="' + n + '"><button class="del">×</button>'
        box.appendChild(row)
      })
      toast('已填新手礼包：4 件', { type: 'ok' })
    })
    if (!document.__t2del) {
      document.__t2del = true
      document.addEventListener('click', e => {
        const b = e.target.closest && e.target.closest('#att .del')
        if (b) { e.preventDefault(); b.closest('.att').remove() }
      })
    }

    on($('#btnBackupNow'), async () => {
      const r = await call('backup_now', {}); const d = r.data || {}
      if (d.ok) { log('backup', base(d.file)); toast('已备份', { type: 'ok', detail: base(d.file) }) } else UI.fail(d.error, { fallback: '备份没生成，去「设置 › 日志」看看。' })
    })
    on($('#btnBackupOpen'), async () => {
      const r = await call('backup_list', {}); const d = r.data || {}
      if (d.dir) await call('open_path', { path: d.dir }); else toast('还没有备份', { type: 'info', detail: '先点「立即备份」生成一份。' })
    })
    on($('#btnPreflight'), async () => {
      const r = await call('preflight', {}); const d = r.data || {}
      const bad = (d.items || []).filter(x => !x.ok).map(x => x.name)
      log('preflight', bad.length ? ('失败项：' + bad.join('、')) : '全部正常')
      if (d.ok) { toast('预检通过', { type: 'ok' }); return }
      UI.alert({ id: 'preflight', type: 'warn', title: '预检有 ' + bad.length + ' 项没过', text: bad.join('、') + '，上面每条后面写了怎么处理。' })
    })
    async function diagPack () {
      const tp = toast('正在打包…', { type: 'info', duration: 0 })
      const r = await call('diag_pack', {}); const d = r.data || {}
      tp.close()
      if (d.ok) { log('diag', d.file); toast('诊断包已生成', { type: 'ok', detail: d.file }) } else UI.fail(d.error, { fallback: '诊断包没打出来，去「设置 › 日志」看看。' })
    }
    on($('#btnDiagPack'), diagPack)
    on($('#btnDiagPack2'), diagPack)
    on($('#btnOpenLogs'), async () => {
      const r = await call('meta', {}); const d = r.data || {}
      if (d.logDir) await call('open_path', { path: d.logDir }); else UI.fail('日志目录未知', { fallback: '日志目录没读到，可能还没启动过服务端；先启动一次再试。' })
    })
    on($('#btnCopyErr'), async () => {
      const r = await call('log_tail', { lines: 80 }); const d = r.data || {}
      if (!d.ok) { UI.fail(d.error, { fallback: '日志读不出来，直接点「打开日志目录」看文件。' }); return }
      try { await navigator.clipboard.writeText(d.text || ''); toast('已复制最近日志', { type: 'ok' }) } catch (_) { toast('复制失败：剪贴板被占用，点「打开日志目录」手动复制', { type: 'warn', duration: 5000 }) }
    })
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wire)
  else wire()
  setInterval(wire, 1500)
})()

/* ===== 账号页 CRUD（2026-12-09，全内联，不弹窗） ===== */
;(function () {
  const $ = (s, r) => (r || document).querySelector(s)
  const call = (c, a) => window.osl.call(c, a || {})
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
  let rows = []
  let sel = null

  const toast = (t, opt) => window.UI.toast(t, opt)

  function paint (raw) {
    const list = (raw || []).map(x => ({
      uid: x.uid, username: x.username || x.name, name: x.name || x.username,
      level: x.level || 0, chars: x.chars || 0
    }))
    rows = list
    const box = $('#accList'); if (!box) return
    const hint = $('.page[data-page="account"] .card h4 .hint')
    if (hint) hint.textContent = list.length + ' 个账号'
    const foot = $('#sideFoot')
    const accPage = $('.page[data-page="account"]')
    if (foot && accPage && accPage.classList.contains('on')) foot.textContent = list.length + ' 个账号'
    box.innerHTML = list.map(a => `
      <div class="acct${String(a.uid) === String(sel) ? ' open' : ''}" data-uid="${a.uid}">
        <div class="ar">
          <span class="dot${String(a.uid) === String(sel) ? ' ok' : ''}"></span>
          <b>${esc(a.name || a.username)}</b>
          <span class="au">${a.uid}</span>
          <span class="al">${a.level ? '等级 ' + a.level : '全新号'}</span>
          <svg class="chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m9.6 5.6 6.4 6.4-6.4 6.4"/></svg>
        </div>
        <div class="ar-detail">${String(a.uid) === String(sel) ? detail(a) : ''}</div>
      </div>`).join('')
    bindList()
  }

  async function refresh () {
    const box = $('#accList')
    if (box && !box.children.length) box.innerHTML = '<div class="hint" style="padding:18px 4px">正在读取账号…</div>'
    // 启动页/账号页/切换账号共用同一份缓存；有旧列表就先画出来，别等后端
    const cached = window.__oslAccounts.peek()
    if (cached && cached.length) paint(cached)
    const r = await window.__oslAccounts.fetch()
    if (!r || !r.ok) {
      if (box && !rows.length) box.innerHTML = '<div class="hint" style="padding:18px 4px">账号暂时读不出来，稍后再试。</div>'
      return
    }
    paint((r.data && r.data.list) || [])
  }

  function detail (a) {
    return `<dl class="kv">
        <dt>用户名</dt><dd>${esc(a.username || '')}</dd>
        <dt>显示名</dt><dd>${esc(a.name || '')}</dd>
        <dt>等级 / 角色</dt><dd>${a.level || 0} 级 · ${a.chars || 0} 个探索员</dd>
      </dl>
      <div class="od" data-od="${a.uid}"><div class="hint" style="padding:2px 0">正在读取离线详情…</div></div>
      <div class="acts" style="margin-top:8px">
        <button class="btn" data-a="edit" style="white-space:nowrap">编辑</button>
        <button class="btn" data-a="export" style="white-space:nowrap">导出存档…</button>
        <button class="btn" data-a="import" style="white-space:nowrap">导入存档…</button>
        <button class="btn danger" data-a="del" style="white-space:nowrap">删除账号</button>
      </div>`
  }

  function hydrateOffline () {
    document.querySelectorAll('#accList .acct.open .od[data-od]').forEach(host => {
      if (host.dataset.loading) return
      const uid = parseInt(host.dataset.od, 10)
      if (!uid) return
      host.dataset.loading = '1'
      const put = (html) => { if (host.isConnected) host.innerHTML = html }
      put('<div class="hint" style="padding:2px 0">正在读取离线详情…</div>')
      call('account_detail', { uid }).then(r => {
        const d = (r && r.data) || {}
        if (!d.ok) { put('<div class="hint">离线详情读不出来：' + esc(d.error || '') + '</div>'); return }
        const chars = (d.characters || []).map(x => '<span style="white-space:nowrap">' + esc(x.name) + ' ' + (x.level || 0) + ' 级' + (x.star ? ' · ' + x.star + ' 星' : '') + '</span>').join('　')
        const cur = (d.currencies || []).map(x => '<span style="white-space:nowrap">' + esc(x.name) + ' ' + Number(x.count || 0).toLocaleString('en-US') + '</span>').join('　')
        const top = (d.topItems || []).map(x => '<span style="white-space:nowrap">' + esc(x.name) + ' ×' + Number(x.count || 0).toLocaleString('en-US') + '</span>').join('　')
        const more = (d.chars || 0) > (d.characters || []).length ? '　等 ' + d.chars + ' 个' : ''
        put('<dl class="kv">' +
          '<dt>角色</dt><dd>' + (chars || '暂无') + more + '</dd>' +
          '<dt>货币</dt><dd>' + (cur || '暂无') + '</dd>' +
          '<dt>库存</dt><dd>' + (d.itemKinds || 0) + ' 种 / ' + Number(d.totalItems || 0).toLocaleString('en-US') + ' 件' +
          (d.equipCount ? ' · 装备 ' + d.equipCount : '') + (d.mailCount ? ' · 邮件 ' + d.mailCount : '') + '</dd>' +
          (top ? '<dt>主要道具</dt><dd>' + top + '</dd>' : '') +
          '</dl>')
      }).catch(e => { put('<div class="hint">离线详情读不出来：' + esc((e && e.message) || '') + '</div>') })
    })
  }

  const ACC_STARTER_ITEMS = [[119, 10000], [122, 5000], [6039, 100000], [10, 2000], [1, 5000]]

  function parseItemText (txt) {
    const out = []
    for (const part of String(txt || '').split(/[,，\n]/)) {
      const s = part.trim()
      if (!s) continue
      const m = s.match(/^(\d+)\s*[:：]\s*(\d+)$/)
      if (!m) return { error: '格式应为 物品ID:数量，例如 119:1000,10:200' }
      const id = Number(m[1])
      const n = Number(m[2])
      if (!id || !n) return { error: '物品 ID 和数量都要大于 0' }
      out.push([id, n])
    }
    return { items: out }
  }

  // 后端已经给服务端错误换了人话；这里再兜一层旧版后端的裸异常，避免再出现 URLError/HTTP 409。
  function cleanAcctErr (msg, fallback) {
    const s = String(msg == null ? '' : msg)
    if (/URLError|10061|积极拒绝|Connection refused|ConnectionRefused/i.test(s)) return '服务端没有运行，先回启动页点「启动游戏」再试'
    if (/HTTP (Error )?409|Conflict/i.test(s)) return '用户名或 uid 已被占用'
    if (/HTTP (Error )?5\d\d|Internal Server Error/i.test(s)) return '服务端处理失败，看一下日志再试'
    if (/HTTP (Error )?400/i.test(s)) return '服务端没接受这次请求，检查用户名、uid 和等级'
    if (/backend not connected|not connected/i.test(s)) return '启动器后端没连上，重启启动器再试'
    return s || fallback || '再试一次'
  }

  // 建号 / 编辑统一走弹窗：opt = {tpl: 模板对象} 或 {rename: 账号对象}
  async function openAccountForm (opt) {
    opt = opt || {}
    const tpl = opt.tpl || null
    const ren = opt.rename || null

    if (!ren) {
      // 建号要经过服务端 GM 接口；没启动就别让人填完一长串再报错。
      let st = {}
      try {
        const sr = await call('status')
        st = (sr && sr.ok && sr.data) || {}
      } catch (_) {}
      if (!st.gm) {
        const starting = !!st.server
        UI.fail(starting ? '服务端还在启动' : '服务端没有运行', {
          title: starting ? '再等一下' : '服务端没有运行',
          text: starting ? '服务端还在启动，稍等一下再试。' : '先回启动页点「启动游戏」，等服务起来后再建号。',
          id: 'acct-create-guard',
          actions: starting ? [] : [{ label: '去启动', primary: true, onClick: () => window.UI.go('start') }]
        })
        return
      }
    }

    if (ren) {
      UI.modal({
        title: '编辑账号',
        html: `<div class="ui-form">
          <label>登录用户名（不可改）</label>
          <div class="hint">${esc(ren.username || '')} · uid ${esc(String(ren.uid))}</div>
          <label>显示名</label>
          <input class="field" id="afName" maxlength="24" autocomplete="off" placeholder="进游戏显示的名字" value="${esc(ren.name || '')}">
          <label>等级</label>
          <input class="field" id="afLevel" type="number" min="1" max="100" value="${esc(String(ren.level || 1))}">
          <div class="hint" id="afHint">改名和等级会同步到游戏；登录用户名不变。</div>
        </div>`,
        okText: '保存',
        focus: '#afName',
        onOk: async () => {
          const inp = document.querySelector('.ui-dlg #afName')
          const lvIn = document.querySelector('.ui-dlg #afLevel')
          const hint = document.querySelector('.ui-dlg #afHint')
          const v = ((inp || {}).value || '').trim()
          const lv = parseInt((lvIn || {}).value, 10)
          if (!v) { UI.invalid(inp, '显示名不能是空的'); return false }
          if (!Number.isInteger(lv) || lv < 1 || lv > 100) { UI.invalid(lvIn, '等级要在 1 到 100 之间'); return false }
          if (hint) { hint.classList.remove('ui-err'); hint.textContent = '保存中…' }
          try {
            const r = await call('accounts_update', { uid: ren.uid, name: v, level: lv })
            const d = (r && r.data) || {}
            if (!d.ok) {
              UI.invalid(inp, '没改成：' + cleanAcctErr(d.error || (r && r.error), '再试一次'))
              if (hint) hint.textContent = '改名和等级会同步到游戏；登录用户名不变。'
              return false
            }
            toast('已保存', { type: 'ok', detail: v + ' · 等级 ' + lv })
            try { window.__oslAccounts.invalidate() } catch (_) {}
            refresh()
            try { if (window.__oslStartRefresh) window.__oslStartRefresh() } catch (_) {}
            return true
          } catch (e) {
            UI.invalid(inp, '没改成：' + cleanAcctErr((e && e.message) || (e && e.error), '再试一次'))
            if (hint) hint.textContent = '改名和等级会同步到游戏；登录用户名不变。'
            return false
          }
        }
      })
      return
    }

    const tplNote = tpl
      ? '<div class="hint" id="afTpl">将套用模板：' + esc(tpl.name || tpl.id) +
        (tpl.tables || tpl.rows ? '（' + (tpl.tables || 0) + ' 表 / ' + (tpl.rows || 0) + ' 行）' : '') +
        '。模板自带等级和资源，初始等级/资源不生效；勾全新号会放弃模板。</div>'
      : ''

    UI.modal({
      title: tpl ? '用模板建号' : '新建账号',
      html: `<div class="ui-form">
        <label>用户名</label>
        <input class="field" id="afUser" maxlength="20" autocomplete="off" placeholder="字母、数字或下划线">
        <label>显示名（可空）</label>
        <input class="field" id="afName" maxlength="24" autocomplete="off" placeholder="进游戏显示的名字，空着就用用户名">
        <div class="ui-row">
          <div class="ui-cell"><label>uid（可空）</label><input class="field" id="afUid" inputmode="numeric" placeholder="不填自动分配"></div>
          <div class="ui-cell"><label>初始等级</label><input class="field" id="afLevel" type="number" min="1" max="100" value="10" ${tpl ? 'disabled' : ''}></div>
        </div>
        <label class="ui-chk"><input type="checkbox" id="afFresh"> 全新号（1 级，从新手教程开始）</label>
        ${tplNote}
        <label>初始资源</label>
        <select class="field" id="afPack" ${tpl ? 'disabled' : ''}>
          <option value="none">不发放</option>
          <option value="starter" selected>新手礼包（邮件发放）</option>
          <option value="custom">自定义（下面填）</option>
        </select>
        <input class="field" id="afCustom" placeholder="物品ID:数量，逗号分隔，例如 119:1000,10:200" disabled>
        <div class="hint" id="afHint"></div>
      </div>`,
      okText: '创建',
      focus: '#afUser',
      onMount: ({ body }) => {
        const freshBox = body.querySelector('#afFresh')
        const lvIn = body.querySelector('#afLevel')
        const pack = body.querySelector('#afPack')
        const custom = body.querySelector('#afCustom')
        const tplHint = body.querySelector('#afTpl')
        const sync = () => {
          const isFresh = !!(freshBox && freshBox.checked)
          const locked = !!tpl || isFresh
          if (lvIn) lvIn.disabled = locked
          if (pack) pack.disabled = locked
          if (custom) {
            custom.disabled = locked || pack.value !== 'custom'
            custom.style.display = (!locked && pack.value === 'custom') ? '' : 'none'
          }
          if (tplHint) {
            tplHint.textContent = isFresh
              ? '已勾全新号：这次不套用模板，从 1 级、0 经验开始。'
              : '将套用模板：' + (tpl.name || tpl.id) +
                (tpl.tables || tpl.rows ? '（' + (tpl.tables || 0) + ' 表 / ' + (tpl.rows || 0) + ' 行）' : '') +
                '。模板自带等级和资源，初始等级/资源不生效。'
          }
        }
        if (freshBox) freshBox.addEventListener('change', () => {
          if (freshBox.checked && pack) pack.value = 'none'
          sync()
        })
        if (pack) pack.addEventListener('change', sync)
        sync()
      },
      onOk: async () => {
        const u = document.querySelector('.ui-dlg #afUser')
        const n = document.querySelector('.ui-dlg #afName')
        const uidIn = document.querySelector('.ui-dlg #afUid')
        const lvIn = document.querySelector('.ui-dlg #afLevel')
        const hint = document.querySelector('.ui-dlg #afHint')
        const freshBox = document.querySelector('.ui-dlg #afFresh')
        const pack = document.querySelector('.ui-dlg #afPack')
        const custom = document.querySelector('.ui-dlg #afCustom')
        const username = ((u || {}).value || '').trim()
        const name = ((n || {}).value || '').trim()
        if (!username) { UI.invalid(u, '用户名必填：字母或数字，比如 xingxi'); return false }
        if (!/^[A-Za-z0-9_]+$/.test(username)) { UI.invalid(u, '用户名只能用字母、数字或下划线'); return false }
        if (username.length < 2) { UI.invalid(u, '用户名至少 2 位'); return false }
        const uidText = ((uidIn || {}).value || '').trim()
        if (uidText && !/^\d+$/.test(uidText)) { UI.invalid(uidIn, 'uid 只能是数字'); return false }
        const uid = uidText ? Number(uidText) : 0
        if (uid && (!Number.isSafeInteger(uid) || uid < 1)) { UI.invalid(uidIn, 'uid 要是大于 0 的整数'); return false }
        const fresh = !!(freshBox && freshBox.checked)
        const level = parseInt((lvIn || {}).value, 10)
        if (!fresh && !tpl && (!Number.isInteger(level) || level < 1 || level > 100)) {
          UI.invalid(lvIn, '初始等级要在 1 到 100 之间'); return false
        }
        let items = []
        if (!fresh && !tpl) {
          const mode = pack ? pack.value : 'none'
          if (mode === 'starter') items = ACC_STARTER_ITEMS.map(x => [x[0], x[1]])
          else if (mode === 'custom') {
            const parsed = parseItemText(custom ? custom.value : '')
            if (parsed.error) { UI.invalid(custom, parsed.error); return false }
            if (!parsed.items.length) { UI.invalid(custom, '自定义资源至少填一件，例如 119:1000'); return false }
            items = parsed.items
          }
        }
        const payload = { username, name, fresh }
        if (uid) payload.uid = uid
        if (!fresh && !tpl) {
          payload.level = level
          payload.items = items
        }
        if (!fresh && tpl) { payload.template = true; payload.template_id = tpl.id }
        if (hint) { hint.classList.remove('ui-err'); hint.textContent = '创建中…' }
        try {
          const r = await call('accounts_create', payload)
          const d = (r && r.data) || {}
          if (!d.ok) {
            const err = cleanAcctErr(d.error || (r && r.error), '再看一眼用户名')
            UI.invalid(/uid/i.test(err) ? uidIn : u, '没建成：' + err)
            if (hint) hint.textContent = ''
            return false
          }
          const raw = d.raw || {}
          const gotUid = raw.uid || uid || 0
          const bits = []
          if (gotUid) bits.push('uid ' + gotUid)
          if (!fresh && tpl) bits.push('已套用模板')
          else if (fresh) bits.push('全新号 1 级')
          else bits.push('等级 ' + level + (items.length ? '，带 ' + items.length + ' 项资源' : ''))
          toast('账号已创建', { type: 'ok', detail: bits.join('，') })
          if (raw.warning) toast('账号已创建，但模板没复制成功', { type: 'err', detail: String(raw.warning).slice(0, 80) })
          if (gotUid) sel = Number(gotUid)
          const listTab = document.querySelector('.side[data-side="account"] .nav2[data-subv="list"]')
          if (listTab && !listTab.classList.contains('on')) listTab.click()
          try { window.__oslAccounts.invalidate() } catch (_) {}
          refresh()
          return true
        } catch (e) {
          UI.invalid(u, '没建成：' + cleanAcctErr((e && e.message) || (e && e.error), '再试一次'))
          if (hint) hint.textContent = ''
          return false
        }
      }
    })
  }
  window.__oslAccountForm = openAccountForm
  window.__oslRenameAccount = function (acc) { if (acc) openAccountForm({ rename: acc }) }

  async function exportAccount (a) {
    const tp = toast('正在导出存档…', { type: 'info', duration: 0 })
    try {
      const r = await call('account_export', { uid: a.uid })
      const d = (r && r.data) || {}
      tp.close()
      if (!d.ok) { UI.fail(d.error, { fallback: '导出没成功，先确认服务端已经停止。' }); return }
      toast('已导出账号存档', { type: 'ok', detail: d.file || '' })
    } catch (e) {
      tp.close()
      UI.fail((e && e.message) || '', { fallback: '导出失败，稍后再试。' })
    }
  }

  async function importAccount (a) {
    if (!window.osl || typeof window.osl.pickZip !== 'function') {
      UI.fail('文件选择器还没接好，重启一次启动器。', { fallback: '重启启动器后再试。' })
      return
    }
    let path = ''
    try { path = await window.osl.pickZip() } catch (e) { path = '' }
    if (!path) return
    let info = {}
    try {
      const r = await call('account_pack_info', { path })
      info = (r && r.data) || {}
    } catch (e) {
      UI.fail((e && e.message) || '', { fallback: '读不了这个存档文件。' })
      return
    }
    if (!info.ok) { UI.fail(info.error, { fallback: '这个 zip 不是 OSL 账号存档。' }); return }
    const packName = esc(info.name || '未命名')
    const body = '<div class="hint">包里的账号：<b>' + packName + '</b> · uid ' + info.uid +
      ' · ' + (info.level || 0) + ' 级 · ' + (info.rows || 0) + ' 行 / ' + (info.tables || 0) + ' 张表</div>' +
      '<div class="hint">新建：包里的 uid 空着就用；已经被占用时会自动分配新的 uid。' +
      (info.uidInUse ? '这个 uid 已被占用。' : '') + '</div>' +
      '<div class="hint">覆盖：当前账号 <b>' + esc(a.name || a.username) + '</b>（uid ' + a.uid +
      '）的角色和存档会被替换，登录用户名和密码保持不变。</div>'
    const choice = await UI.modal({
      title: '导入账号存档',
      html: body,
      actions: [
        { label: '取消', value: false },
        { label: '新建账号', value: 'new', tone: 'primary' },
        { label: '覆盖当前账号', value: 'overwrite', tone: 'danger' }
      ]
    })
    if (!choice) return
    if (choice === 'overwrite') {
      const ok = await UI.modal({
        title: '覆盖当前账号',
        message: '当前账号的角色、背包、任务等存档会被包里的内容替换，登录用户名和密码不变。覆盖前会自动备份 player.db。',
        list: [['当前账号', (a.name || a.username || '') + '（uid ' + a.uid + '）'],
               ['包里账号', (info.name || '未命名') + '（uid ' + info.uid + '）'],
               ['登录', '保持当前账号']],
        okText: '覆盖',
        tone: 'danger'
      })
      if (!ok) return
    }
    const tp = toast(choice === 'overwrite' ? '正在覆盖存档…' : '正在导入存档…', { type: 'info', duration: 0 })
    try {
      const r = await call('account_import', {
        path,
        overwrite: choice === 'overwrite',
        uid: choice === 'overwrite' ? a.uid : 0
      })
      const d = (r && r.data) || {}
      tp.close()
      if (!d.ok) { UI.fail(d.error, { fallback: '导入没有完成，原数据库未改。' }); return }
      toast('账号存档已导入', { type: 'ok', detail: 'uid ' + d.uid +
        (d.username ? ' · ' + d.username : '') + ' · ' + (d.rows || 0) + ' 行' })
      try { window.__oslAccounts.invalidate() } catch (_) {}
      if (!d.overwrite) sel = Number(d.uid)
      await refresh()
    } catch (e) {
      tp.close()
      UI.fail((e && e.message) || '', { fallback: '导入失败，原数据库未改。' })
    }
  }

  function bindDetail (acctEl, a) {
    acctEl.querySelectorAll('[data-a]').forEach(btn => {
      // wire() 每 3 秒会重新走一遍 bindList；同一组按钮只绑一次，避免点一下响应好几次
      if (btn.dataset.boundDetail) return
      btn.dataset.boundDetail = '1'
      btn.addEventListener('click', async e => {
        e.preventDefault(); e.stopPropagation()
        const act = btn.dataset.a
        if (act === 'edit') { openAccountForm({ rename: a }); return }
        if (act === 'export') { await exportAccount(a); return }
        if (act === 'import') { await importAccount(a); return }
        if (act === 'del') {
          const ok = await UI.modal({
            title: '删除账号',
            message: '账号和它的存档会一起删掉，删了找不回来。',
            list: [['账号', a.name || a.username || ''], ['uid', a.uid], ['等级', (a.level || 0) + ' 级']],
            okText: '删除账号',
            tone: 'danger'
          })
          if (!ok) return
          const r = await call('accounts_delete', { uid: a.uid })
          const d = (r && r.data) || {}
          if (d.ok) {
            toast('已删除 ' + (a.name || a.username || a.uid), { type: 'ok' })
            sel = null
            try { window.__oslAccounts.invalidate() } catch (_) {}
            refresh()
          }
          else UI.fail(d.error, { fallback: '账号没删掉，去「设置 › 日志」看看。' })
        }
      })
    })
  }

  function closeAcct (el, instant) {
    const uid = parseInt(el.dataset.uid, 10)
    const dt = el.querySelector('.ar-detail')
    const red = window.__oslAnim === false || (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches)
    const token = (el.__oslCloseT = (el.__oslCloseT || 0) + 1)
    const finish = () => {
      if (el.__oslCloseT !== token) return
      el.classList.remove('open')
      const d = el.querySelector('.ar-detail')
      if (d) {
        try { d.getAnimations().forEach(x => x.cancel()) } catch (_) {}
        d.style.overflow = ''
        d.innerHTML = ''
      }
      const dot = el.querySelector('.dot')
      if (dot) dot.className = 'dot'
      if (sel === uid) sel = null
    }
    if (!instant && dt && dt.offsetHeight > 0 && !red) {
      const h = dt.offsetHeight
      dt.style.overflow = 'hidden'
      const a = dt.animate(
        [{ height: h + 'px', opacity: 1, paddingTop: '2px', paddingBottom: '12px' },
         { height: '0px', opacity: 0, paddingTop: '0px', paddingBottom: '0px' }],
        { duration: 180, easing: 'cubic-bezier(.25,.46,.45,.94)', fill: 'forwards' }
      )
      a.onfinish = finish
      setTimeout(finish, 230)
    } else finish()
  }

  function openAcct (el, a) {
    const box = $('#accList'); if (!box) return
    box.querySelectorAll('.acct.open').forEach(x => { if (x !== el) closeAcct(x, true) })
    el.__oslCloseT = (el.__oslCloseT || 0) + 1
    sel = parseInt(el.dataset.uid, 10)
    const dot = el.querySelector('.dot')
    if (dot) dot.className = 'dot ok'
    const dt = el.querySelector('.ar-detail')
    if (dt) {
      // 先把旧动画/旧内容清掉，再挂 open；挂上 open 本身会触发 CSS 的 acOpen
      try { dt.getAnimations().forEach(x => x.cancel()) } catch (_) {}
      dt.style.overflow = ''
      dt.innerHTML = detail(a)
    }
    el.classList.add('open')
    bindDetail(el, a)
    hydrateOffline()
  }

  function bindList () {
    const box = $('#accList'); if (!box) return
    box.querySelectorAll('.acct').forEach(el => {
      if (el.dataset.bound) return
      el.dataset.bound = '1'
      el.querySelector('.ar').addEventListener('click', () => {
        const uid = parseInt(el.dataset.uid, 10)
        const a = rows.find(x => x.uid === uid)
        if (!a) return
        if (sel === uid || el.classList.contains('open')) { closeAcct(el); return }
        openAcct(el, a)
      })
    })
    box.querySelectorAll('.acct.open').forEach(el => {
      const a = rows.find(x => x.uid === parseInt(el.dataset.uid, 10))
      if (a) bindDetail(el, a)
    })
  }

  function newForm (tpl) { openAccountForm({ tpl: tpl || null }) }
  function wire () {
    const btn = $('#btnAccNew')
    if (btn && !btn.dataset.t2) { btn.dataset.t2 = '1'; btn.addEventListener('click', e => { e.preventDefault(); newForm() }) }
    if (!$('#accList') || !$('#accList').children.length) refresh().then(bindList)
    else bindList()
    hydrateOffline()
  }

  // 页面加载即暴露给模板页（之前只在 newForm 首次被调用时才赋值，模板页点「用它建号」会 ReferenceError）
  window.__oslNewForm = newForm

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(wire, 600))
  else setTimeout(wire, 600)
  setInterval(wire, 3000)
})()

/* ===== 备份列表与回档（2026-12-09） ===== */
;(function () {
  const $ = (s, r) => (r || document).querySelector(s)
  const call = (c, a) => window.osl.call(c, a || {})
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
  const kb = (n) => (n > 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB')
  const ts = (sec) => {
    const d = new Date(sec * 1000), p = (x) => String(x).padStart(2, '0')
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
  }
  const toast = (t, opt) => window.UI.toast(t, opt)

  async function refresh () {
    const box = $('#bakList'); if (!box) return
    const r = await call('backup_list', {}); const d = r.data || {}
    const list = d.list || []
    box.innerHTML = list.length ? list.map(x => `
      <div class="bkrow" data-name="${esc(x.name)}">
        <div class="bkmain"><b>${esc(x.name)}</b><span class="bkdetail">${kb(x.size)}</span></div>
        <span class="bktime">${ts(x.mtime)}</span>
        <span class="bksize">${kb(x.size)}</span>
        <span class="bktag${x.auto ? ' auto' : ''}">${x.auto ? '自动' : '手动'}</span>
        <span class="bkacts"><button class="btn danger" data-a="restore">回档</button></span>
      </div>`).join('') : '<div class="hint">还没有备份，点「立即备份」生成一份。</div>'
    box.querySelectorAll('[data-a="restore"]').forEach(btn => {
      btn.addEventListener('click', async e => {
        e.preventDefault()
        const row = btn.closest('.bkrow'); const name = row.dataset.name
        const ok = await UI.modal({
          title: '回档到这份备份',
          message: '会用备份覆盖现在的 player.db，覆盖后找不回来。回档完要重启服务端才生效。',
          list: [['备份', name], ['时间', row.querySelector('.bktime').textContent], ['大小', row.querySelector('.bksize').textContent]],
          okText: '覆盖回档', tone: 'danger'
        })
        if (!ok) return
        const rr = await call('backup_restore', { name }); const dd = rr.data || {}
        if (dd.ok) { toast('已回档', { type: 'ok', detail: '重启服务端后生效。' }); refresh() }
        else UI.fail(dd.error, { fallback: '回档失败：先停掉服务端再试。' })
      })
    })
  }
  window.__oslBackupRefresh = refresh

  async function exportSave () {
    const tp = toast('正在打包整份存档…', { type: 'info', duration: 0 })
    try {
      const r = await call('save_export', {})
      const d = (r && r.data) || {}
      tp.close()
      if (!d.ok) { UI.fail(d.error, { fallback: '导出没成功，先确认 player.db 存在。' }); return }
      toast('整份存档已导出', { type: 'ok', detail: d.file || '' })
      refresh()
    } catch (e) {
      tp.close()
      UI.fail((e && e.message) || '', { fallback: '导出失败，稍后再试。' })
    }
  }

  async function importSave () {
    if (!window.osl || typeof window.osl.pickZip !== 'function') {
      UI.fail('文件选择器还没接好，重启一次启动器。', { fallback: '重启启动器后再试。' }); return
    }
    let path = ''
    try { path = await window.osl.pickZip('save') } catch (_) { path = '' }
    if (!path) return
    let info = {}
    try {
      const r = await call('save_pack_info', { path }); info = (r && r.data) || {}
    } catch (e) {
      UI.fail((e && e.message) || '', { fallback: '读不了这个存档文件。' }); return
    }
    if (!info.ok) { UI.fail(info.error, { fallback: '这个 zip 不是 OSL 整份存档备份。' }); return }
    const cfgText = (info.configs || []).join('、') || '无'
    const ok = await UI.modal({
      title: '导入整份存档',
      message: '会用这个备份覆盖当前的全部账号、头像、模板和配置。导入前会自动备份当前整份存档；服务端必须已停止。',
      list: [['备份时间', info.created || '未知'], ['player.db', kb(info.dbSize || 0)],
             ['头像 / 模板', (info.avatars || 0) + ' 个头像 · ' + (info.templates || 0) + ' 个模板'],
             ['配置', cfgText]],
      okText: '覆盖导入', tone: 'danger'
    })
    if (!ok) return
    const tp = toast('正在导入整份存档…', { type: 'info', duration: 0 })
    try {
      const r = await call('save_import', { path }); const d = (r && r.data) || {}
      tp.close()
      if (!d.ok) { UI.fail(d.error, { fallback: '导入没有完成，原数据未改。' }); return }
      toast('整份存档已导入', { type: 'ok', detail: d.backup ? ('导入前自动备份：' + d.backup) : (d.hint || '') })
      try { window.__oslAccounts.invalidate() } catch (_) {}
      refresh()
    } catch (e) {
      tp.close()
      UI.fail((e && e.message) || '', { fallback: '导入失败，原数据未改。' })
    }
  }

  function wire () {
    const box = $('#bakList')
    if (box && !box.children.length) refresh()
    const now = $('#btnBackupNow')
    if (now && !now.dataset.bak) { now.dataset.bak = '1'; now.addEventListener('click', () => setTimeout(refresh, 1800)) }
    const ex = $('#btnSaveExport')
    if (ex && !ex.dataset.save) { ex.dataset.save = '1'; ex.addEventListener('click', (e) => { e.preventDefault(); exportSave() }) }
    const im = $('#btnSaveImport')
    if (im && !im.dataset.save) { im.dataset.save = '1'; im.addEventListener('click', (e) => { e.preventDefault(); importSave() }) }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(wire, 900))
  else setTimeout(wire, 900)
  setInterval(wire, 3000)
})()


/* ---------- 启动页三个按钮（真实后端） ---------- */
;(() => {
  const $ = (q) => document.querySelector(q)
  const call = (cmd, args) => window.osl.call(cmd, args || {})
  const side = () => $('.side[data-side="start"]')
  const lv = () => $('#launchView')
  const STEPS = ['检查环境', '启动本地服务端', '启动加速代理', '启动游戏']

  let busy = false, timer = null, t0 = 0

  function fmt(sec) { return sec.toFixed(1) + ' s' }
  function setPct(p) { const b = $('#lvBar'); if (b) b.style.width = Math.max(2, Math.min(100, p)) + '%'; const t = $('#lvPct2'); if (t) t.textContent = Math.round(p) + ' %' }
  function setStep(s) { const e = $('#lvStep'); if (e) e.textContent = s }
  function setTitle(s) { const e = $('#lvTitle'); if (e) e.textContent = s }
  function show(on) {
    const sd = side(); if (sd) sd.classList.toggle('busy', on)
    const v = lv(); if (v) v.classList.toggle('on', on)
    if (on) { t0 = Date.now(); setPct(2); setStep(STEPS[0]); stopTicker(); timer = setInterval(() => { const e = $('#lvElapsed'); if (e) e.textContent = fmt((Date.now() - t0) / 1000) }, 100) }
    else { stopTicker() }
  }
  function stopTicker() { if (timer) { clearInterval(timer); timer = null } }

  async function startFlow() {
    if (busy) return
    busy = true
    const bm = $('#btnMain'); if (bm) { bm.disabled = true; bm.textContent = '启动中…' }
    const bs = $('#btnStop'); if (bs) bs.disabled = true
    const lc = $('#lvCancel'); if (lc) lc.disabled = true
    show(true); setTitle('正在启动游戏')

    // 轮询状态推进步骤文案
    let i = 0
    const tick = setInterval(async () => {
      try {
        const r = await call('status'); const d = (r && r.data) || {}
        if (d.server) i = Math.max(i, 1)
        if (d.proxy) i = Math.max(i, 2)
        if (d.game) i = Math.max(i, 3)
        setStep(STEPS[Math.min(i, 3)]); setPct(10 + i * 22)
      } catch (_) {}
    }, 900)

    try {
      // 启动目标以“切换账号”保存的选择为准（'0' = 留空自动新建），不依赖内存里的临时值
      let startUid = window.__oslUid || 0
      try {
        const r0 = await call('cfg_get')
        const cfg = (r0 && r0.cfg) || {}   // call() 已经解包过 data，这里别再取一层
        if (cfg.boot_auto) startUid = 0
        else if (cfg.boot_uid) startUid = Number(cfg.boot_uid) || 0
      } catch (_) {
        try {
          const v = localStorage.getItem('osl.uid')
          if (v === '0') startUid = 0
          else if (v) startUid = Number(v) || startUid
        } catch (_) {}
      }
      console.log('[OSL] start uid =', startUid)
      const r = await call('start_all', { uid: startUid })
      const d = (r && r.data) || {}
      clearInterval(tick)
      if (r && r.ok && d.ok) {
        setPct(100); setStep('游戏已启动'); setTitle('启动完成')
        setTimeout(() => { show(false); if (bm) { bm.disabled = false; bm.textContent = '启动游戏' } if (bs) bs.disabled = false; if (lc) lc.disabled = false }, 1100)
        UI.toast('游戏已启动', { type: 'ok' })
      } else {
        clearInterval(tick); setStep('失败'); setTitle('启动失败'); setPct(100)
        UI.fail((d && d.error) || (r && r.error), { fallback: '启动没成功。服务端还没起的话，回启动页点「启动游戏」再试。' })
        setTimeout(() => { show(false); if (bm) { bm.disabled = false; bm.textContent = '启动游戏' } if (bs) bs.disabled = false; if (lc) lc.disabled = false }, 1800)
      }
    } catch (e) {
      clearInterval(tick); setTitle('启动失败'); setStep(String(e))
      UI.fail(e, { fallback: '启动异常，重试一次；还不行就导出诊断包。' })
      setTimeout(() => { show(false); if (bm) { bm.disabled = false; bm.textContent = '启动游戏' } if (bs) bs.disabled = false; if (lc) lc.disabled = false }, 1800)
    } finally { busy = false; window.__oslRunning = true }
  }

  async function stopFlow() {
    if (busy) return
    busy = true
    const bm = $('#btnMain'); if (bm) bm.disabled = true
    const bs = $('#btnStop'); if (bs) { bs.disabled = true; bs.textContent = '停止中…' }
    show(true); setTitle('正在停止游戏'); setStep('保存存档')
    let k = 0
    const tick = setInterval(async () => {
      try {
        const r = await call('status'); const d = (r && r.data) || {}
        const st = typeof d.stopStep === 'number' ? d.stopStep : k
        k = st
        const names = ['保存存档', '关闭游戏', '关闭加速代理', '关闭本地服务端', '还原登录组件', '已停止']
        setStep(names[Math.min(st, 5)]); setPct(10 + Math.min(st, 5) * 16)
      } catch (_) {}
    }, 700)
    try {
      const r = await call('stop_all', {})
      const d = (r && r.data) || {}
      clearInterval(tick)
      try { if (window.__oslBackupRefresh) window.__oslBackupRefresh() } catch (_) {}
      if (r && r.ok && d.ok) { setPct(100); setStep('已停止'); setTitle('已停止') }
      else { setStep('停止失败'); setTitle('停止失败'); UI.fail((d && d.error) || (r && r.error), { fallback: '没停干净，再点一次「停止游戏」。' }) }
    } catch (e) { clearInterval(tick); setTitle('停止失败'); UI.fail(e, { fallback: '停止异常，再点一次试试。' }) }
    finally {
      busy = false; window.__oslRunning = false
      setTimeout(() => { show(false); if (bm) { bm.disabled = false; bm.textContent = '启动游戏' } if (bs) { bs.disabled = false; bs.textContent = '停止游戏' } }, 1200)
    }
  }

  function bind() {
    const bm = $('#btnMain'), bs = $('#btnStop')
    if (bm && !bm.dataset.flow) { bm.dataset.flow = '1'; bm.addEventListener('click', e => { e.preventDefault(); startFlow() }) }
    if (bs && !bs.dataset.flow) { bs.dataset.flow = '1'; bs.addEventListener('click', e => { e.preventDefault(); stopFlow() }) }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind); else bind()
  setInterval(bind, 3000)
})()


/* ---------- 账号卡下面那三个图标按钮 ---------- */
;(() => {
  const $ = (q) => document.querySelector(q)
  const call = (cmd, args) => window.osl.call(cmd, args || {})
  const toastFn = (m, opt) => window.UI.toast(m, opt)

  async function currentAccount () {
    const nm = (document.querySelector('.acname') || {}).textContent || ''
    const r = await window.__oslAccounts.fetch(); const list = (r && r.data && r.data.list) || []
    return list.find(a => a.name === nm) || list[0] || null
  }

  function openEdit (acc) {
    if (!acc) return
    if (window.__oslRenameAccount) { window.__oslRenameAccount(acc); return }
    window.UI.toast('账号模块还没就绪，稍等一下再点', { type: 'warn' })
  }

  function pickAvatar () {
    const inp = document.createElement('input')
    inp.type = 'file'; inp.accept = 'image/*'
    inp.addEventListener('change', () => {
      const f = inp.files && inp.files[0]; if (!f) return
      if (f.size > 4 * 1024 * 1024) { toastFn('图片太大', { type: 'warn', detail: '换一张小于 4MB 的图。' }); return }
      const fr = new FileReader()
      fr.onload = () => {
        // 缩到 256×256 再存，既省空间也让首屏解码更快
        const im = new Image()
        im.onload = () => {
          const S = 256
          const c = document.createElement('canvas'); c.width = S; c.height = S
          const g = c.getContext('2d')
          // cover：取长边铺满，非正方形直接裁中间那块，别留透明边（contain 会补边，看着像一圈白）
          const k = Math.max(S / im.width, S / im.height)
          const w = Math.max(1, Math.round(im.width * k)), h = Math.max(1, Math.round(im.height * k))
          g.drawImage(im, Math.round((S - w) / 2), Math.round((S - h) / 2), w, h)
          const url = c.toDataURL('image/webp', 0.9)
          let uid = ''
          try { uid = localStorage.getItem('osl.uid') || String(window.__oslUid || '') } catch (_) {}
          if (!uid) { toastFn('先选一个账号，再换头像', { type: 'warn' }); return }
          try { localStorage.setItem('osl.avatar.' + uid, url) } catch (_) { toastFn('这张图存不下', { type: 'warn', detail: '换一张小一点的。' }); return }
          if (uid) { try { call('avatar_save', { uid: Number(uid) || uid, data: url }) } catch (_) {} }
          const e = document.getElementById('oslAvatarEarly'); if (e) e.remove()
          const st = document.createElement('style'); st.id = 'oslAvatarEarly'
          st.textContent = '.bigav{background-image:url(' + JSON.stringify(url) + ')!important;background-size:cover!important;background-position:center!important;color:transparent!important}'
          document.head.appendChild(st)
          applyAvatar(); toastFn('头像已更新', { type: 'ok' })
        }
        im.src = String(fr.result || '')
      }
      fr.readAsDataURL(f)
    })
    inp.click()
  }

  function applyAvatar (uidArg) {
    // 首屏注入的规则带 !important，会盖住内联 background-image；真正要换图前先撤掉它
    try { const e0 = document.getElementById('oslAvatarEarly'); if (e0) e0.remove() } catch (_) {}
    const av = $('.bigav'); if (!av) return
    let uid = String(uidArg || window.__oslUid || '')
    if (!uid) { try { uid = localStorage.getItem('osl.uid') || '' } catch (_) {} }
    const paint = (u) => {
      av.style.backgroundImage = 'url(' + u + ')'
      av.style.backgroundSize = 'cover'
      av.style.backgroundPosition = 'center'
      av.style.color = 'transparent'
    }
    let url = ''
    try { url = (uid && localStorage.getItem('osl.avatar.' + uid)) || '' } catch (_) {}
    if (!url && uid) {
      // 一次性迁移：老版本存的是全局 key，归到当前账号后删掉，避免所有号共用一张
      let legacy = ''
      try { legacy = localStorage.getItem('osl.avatar') || '' } catch (_) {}
      if (legacy) {
        try { localStorage.setItem('osl.avatar.' + uid, legacy); localStorage.removeItem('osl.avatar') } catch (_) {}
        url = legacy
      }
    }
    if (url) { paint(url); return }
    // 本地没有就落字；同时向后台要一次磁盘上的图（换机/清缓存后靠这条回来）
    av.style.backgroundImage = ''; av.style.color = ''
    av.textContent = (av.textContent || '星').slice(0, 1)
    if (!uid) return
    call('avatar_get', { uid: Number(uid) || uid }).then((r) => {
      const d = (r && r.data && r.data.data) || ''
      if (!d) return
      if (String(window.__oslUid || '') !== uid) return  // 期间又切了账号就丢掉这次结果
      try { localStorage.setItem('osl.avatar.' + uid, d) } catch (_) {}
      paint(d)
    }).catch(() => {})
  }

  function bind () {
    const btns = document.querySelectorAll('.iconrow button')
    if (!btns.length) return
    btns.forEach((b) => {
      if (b.dataset.wired) return
      b.dataset.wired = '1'
      const label = b.getAttribute('title') || ''
      b.addEventListener('click', async (e) => {
        e.preventDefault(); e.stopPropagation()
        if (label === '切换账号') { (window.__oslOpenSwitch || function () {})(); return }
        if (label === '编辑资料') {
          const acc = await currentAccount()
          if (!acc) { toastFn('还没拿到账号，等列表刷出来再点', { type: 'warn' }); return }
          openEdit(acc); return
        }
        if (label === '更换头像') { pickAvatar() }
      })
    })
    applyAvatar()
  }

  // 旧头像迁移：早期版本按 contain 画进 256×256，非正方形会补一圈透明边。
  // 开屏扫一遍 alpha 边界，有透明边就裁掉再按 cover 重编，顺便补一次落盘；只跑一次。
  function migrateAvatars () {
    try { if (localStorage.getItem('osl.av.mig') === '1') return } catch (_) { return }
    const keys = []
    try { for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k && k.indexOf('osl.avatar.') === 0) keys.push(k) } } catch (_) { return }
    let left = keys.length
    const mark = () => { try { localStorage.setItem('osl.av.mig', '1') } catch (_) {} }
    const fin = () => { if (--left > 0) return; mark(); try { applyAvatar() } catch (_) {} }
    if (!left) { mark(); return }
    keys.forEach((k) => {
      const uid = k.slice('osl.avatar.'.length)
      let src = ''
      try { src = localStorage.getItem(k) || '' } catch (_) {}
      if (!src || src.indexOf('base64,') < 0) { fin(); return }
      const im = new Image()
      im.onload = () => {
        try {
          const S = 256
          const c = document.createElement('canvas')
          c.width = im.width || S; c.height = im.height || S
          const g = c.getContext('2d'); g.drawImage(im, 0, 0)
          const id = g.getImageData(0, 0, c.width, c.height).data
          let x0 = c.width, y0 = c.height, x1 = -1, y1 = -1
          for (let y = 0; y < c.height; y++) {
            for (let x = 0; x < c.width; x++) {
              if (id[(y * c.width + x) * 4 + 3] > 8) {
                if (x < x0) x0 = x
                if (x > x1) x1 = x
                if (y < y0) y0 = y
                if (y > y1) y1 = y
              }
            }
          }
          const bw = x1 - x0 + 1, bh = y1 - y0 + 1
          const padded = bw > 0 && (bw < c.width - 1 || bh < c.height - 1)
          if (!padded) { fin(); return }
          const o = document.createElement('canvas'); o.width = S; o.height = S
          const g2 = o.getContext('2d')
          const k2 = Math.max(S / bw, S / bh)
          const w2 = Math.round(bw * k2), h2 = Math.round(bh * k2)
          g2.drawImage(c, x0, y0, bw, bh, Math.round((S - w2) / 2), Math.round((S - h2) / 2), w2, h2)
          const out = o.toDataURL('image/webp', 0.9)
          try { localStorage.setItem(k, out) } catch (_) {}
          try { call('avatar_save', { uid: Number(uid) || uid, data: out }) } catch (_) {}
        } catch (_) {}
        fin()
      }
      im.onerror = () => fin()
      im.src = src
    })
  }

  // 给「切换账号」那个 IIFE 用的桥（那边直接叫 applyAvatar 会 ReferenceError）
  window.__oslApplyAvatar = applyAvatar

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => { bind(); setTimeout(migrateAvatars, 900) })
  } else { bind(); setTimeout(migrateAvatars, 900) }
  setInterval(bind, 3000)
})()


/* ---------- 设置页：客户端 / 端口 / 日志 ---------- */
;(() => {
  const $ = (q) => document.querySelector(q)
  const call = (cmd, args) => window.osl.call(cmd, args || {})
  const T = (m, opt) => window.UI.toast(m, opt)
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))

  async function saveGamePath (path, quiet) {
    path = String(path || '').trim()
    if (!path) { UI.invalid($('#clientPath'), '路径是空的，选一个 launcher.exe'); return false }
    const r = await call('cfg_set', { game_exe: path })
    const d = (r && r.data) || {}
    if (d.ok) {
      const el = $('#clientPath'); if (el) { el.value = path; el.dataset.saved = path }
      if (!quiet) T('客户端路径已保存', { type: 'ok', detail: path })
      refreshPreflight()
      try { if (window.__oslSetupRefresh) window.__oslSetupRefresh() } catch (_) {}
      return true
    }
    if (!quiet) UI.invalid($('#clientPath'), '没保存上：' + (d.error || '再选一次')); return false
  }

  // 自动检测：后端先看配置里的路径，不对就扫盘找 launcher_Data/app.info
  async function autoGame (quiet) {
    let d = {}
    try { const r = await call('game_detect'); d = (r && r.data) || {} } catch (_) { d = {} }
    if (d.ok && d.exe) {
      await saveGamePath(d.exe, true)
      T(d.source === 'config' ? '客户端路径正常' : '已自动找到客户端', { type: 'ok', detail: d.source === 'config' ? '' : d.exe })
      return true
    }
    if (!quiet) T('没找到客户端', { type: 'warn', detail: '点「浏览」手动选 launcher.exe。' })
    return false
  }

  async function pickGame () {
    // 走主进程原生对话框（渲染进程 <input type=file> 在 Electron 32+ 拿不到路径）
    let path = ''
    try { path = await window.osl.pickExe() } catch (_) { path = '' }
    if (!path) return
    await saveGamePath(path)
  }

  function refreshPreflight () {
    const log = $('#preLog')
    if (!log) return
    call('preflight').then((r) => {
      const d = (r && r.data) || {}
      const rows = Array.isArray(d.list) ? d.list : []
      if (!rows.length) return
      const cl = rows.find((x) => x.key === 'client')
      if (cl) {
        const inp = $('#clientPath')
        const looksPath = /[\\/]/.test(String(cl.detail || ''))
        if (inp && looksPath && !inp.dataset.touched) { inp.value = cl.detail; inp.dataset.saved = cl.detail }
        const st = $('#clientState')
        if (st) st.textContent = cl.ok ? '已找到' : ('未设置 · ' + (cl.detail || ''))
        // 路径没设或失效：本次运行只自动找一次，免得每 3 秒扫一遍盘
        if (!cl.ok && !window.__oslAutoGameTried) {
          window.__oslAutoGameTried = 1
          setTimeout(() => { autoGame(true) }, 30)
        }
      }
      log.innerHTML = rows.map((x) => '<span class="l"><span class="' + (x.ok ? 'ok' : 'w') + '">' + (x.ok ? '[通过]' : '[注意]') + '</span> ' + esc(x.label) + ' ' + esc(x.detail || '') + (x.ok || !x.hint ? '' : '　→ ' + esc(x.hint)) + '</span>').join('')
    }).catch(() => {})
  }

  async function restoreStub (btn) {
    const ok = await UI.confirm(btn, {
      title: '还原登录组件',
      message: '把 PCSDKUI.exe 换回官方原件？换回去之后单机模式要重新启动游戏。',
      okText: '还原原件', tone: 'danger'
    })
    if (!ok) return
    const r = await call('stub_restore'); const d = (r && r.data) || {}
    if (d.ok) {
      T('登录组件已还原', { type: 'ok' })
      const st = $('#restoreState'); if (st) st.textContent = '已还原（官方原件）'
    } else UI.fail(d.error, { fallback: '还原失败：关掉游戏和服务端再试一次。' })
  }

  // 端口：型号固定，只显示当前值和占用情况（不做可编辑，改端口要连服务端/桩一起对齐）
  function portOwnedByUs (it, st) {
    if (!st || !st[it.name === 'http' ? 'server' : it.name]) return false
    const own = String(it.owner || '').toLowerCase()
    if (!own) return true
    return /^(ofps-server|osl|osl-backend|python|pythonw|mitmdump)\.exe$/.test(own)
  }
  async function loadPorts () {
    let cfg = {}
    try { const r = await call('cfg_get'); cfg = (r && r.data && r.data.cfg) || {} } catch (_) {}
    document.querySelectorAll('.kv .pv[data-k]').forEach((el) => {
      const v = cfg[el.dataset.k]
      if (v) el.textContent = String(v)
    })
    document.querySelectorAll('.pstate').forEach((el) => { el.textContent = '检测中…'; el.className = 'pstate' })
    let items = []
    try { const r2 = await call('ports_test'); items = ((r2 && r2.data && r2.data.items) || []) } catch (_) {}
    if (!items.length) { document.querySelectorAll('.pstate').forEach((el) => { el.textContent = '' }); return { items: [], st: {} } }
    let st = {}
    try { const r3 = await call('status'); st = (r3 && r3.data) || {} } catch (_) {}
    items.forEach((it) => {
      const el = document.querySelector('.pstate[data-n="' + it.name + '"]')
      if (!el) return
      if (portOwnedByUs(it, st)) {
        // 自己占的：正在跑就别报「被占用」，看着像出事了
        el.textContent = '运行中'
        el.className = 'pstate ok'
        return
      }
      el.textContent = it.free ? '空闲' : ('被占用' + (it.owner ? '（' + it.owner + '）' : ''))
      el.className = 'pstate ' + (it.free ? 'ok' : 'bad')
    })
    return { items, st }
  }

  async function portsTest () {
    const r = await loadPorts()
    const items = r.items || []
    if (!items.length) { T('没拿到端口信息'); return }
    const st = r.st || {}
    const bad = items.filter((x) => !x.free && !portOwnedByUs(x, st))
    if (!bad.length) {
      const mine = items.filter((x) => portOwnedByUs(x, st)).length
      T(mine ? ('端口正常（' + mine + ' 个由本启动器占用）') : '四个端口都空闲', { type: 'ok' })
      const a = document.getElementById('uiAlerts')
      if (a) { const old = a.querySelector('[data-aid="ports"]'); if (old) old.remove() }
    } else {
      const txt = bad.map(x => x.port + (x.owner ? '（' + x.owner + '）' : '')).join('、')
      UI.alert({
        id: 'ports', type: 'warn', title: '端口被占用',
        text: txt + ' 被别的程序占着。关掉它，或者先停服务端再测一次。',
        actions: [{ label: '重新检测', onClick: () => portsTest() }]
      })
    }
  }

  async function openLogs () {
    const r = await call('meta'); const d = (r && r.data) || {}
    if (d.logDir) await call('open_path', { path: d.logDir })
    else T('日志目录未知', { type: 'warn', detail: '服务端没起过就没有日志目录。' })
  }

  async function copyErr () {
    const r = await call('log_tail', { lines: 120 }); const d = (r && r.data) || {}
    if (!d.ok) { T('读日志失败', { type: 'err', detail: '先启动一次服务端。' }); return }
    try { await navigator.clipboard.writeText(d.text || ''); T('已复制最近日志', { type: 'ok' }) }
    catch (_) { T('复制失败', { type: 'err', detail: '手动全选日志再复制。' }) }
  }

  async function clearLogs (btn) {
    const ok = await UI.confirm(btn, {
      title: '清理日志', message: '删除 7 天前的日志？今天的会留着。', okText: '清理'
    })
    if (!ok) return
    const r = await call('logs_clear', { days: 7 }); const d = (r && r.data) || {}
    if (d.ok) T('日志已清理', { type: 'ok', detail: '删了 ' + (d.deleted || 0) + ' 个，保留 ' + (d.kept || 0) + ' 个' })
    else UI.fail(d.error, { fallback: '日志没清掉，可能正被别的程序占着，稍后再试。' })
  }

  async function loadClosePref () {
    const chk = $('#closeTrayChk'); if (!chk) return
    let cfg = {}
    try { const r = await call('cfg_get'); cfg = (r && r.data && r.data.cfg) || {} } catch (_) {}
    chk.checked = !!(cfg.ui && cfg.ui.close_to_tray)
  }

  async function loadAutoBackupPref () {
    const chk = $('#autoBackupChk'); if (!chk) return
    let cfg = {}
    try { const r = await call('cfg_get'); cfg = (r && r.data && r.data.cfg) || {} } catch (_) {}
    chk.checked = !(cfg.ui && cfg.ui.auto_backup === false)
  }

  function bind () {
    const b1 = $('#btnBrowseGame'); if (b1 && !b1.dataset.w) { b1.dataset.w = 1; b1.addEventListener('click', (e) => { e.preventDefault(); pickGame() }) }
    document.querySelectorAll('[data-help]').forEach((b) => {
      if (b.dataset.w) return
      b.dataset.w = '1'
      b.addEventListener('click', async (e) => {
        e.preventDefault()
        if (!window.osl || !window.osl.openHelp) return
        try {
          const r = await window.osl.openHelp(b.dataset.help)
          if (r && r.ok === false) T('帮助页打不开', { type: 'err', detail: r.error || '文件缺失，重新解压一次' })
        } catch (_) { T('帮助页打不开', { type: 'err', detail: '主进程没响应' }) }
      })
    })
    const ip = $('#clientPath')
    if (ip && !ip.dataset.w) {
      ip.dataset.w = 1
      // 允许直接粘路径：回车或失焦时保存
      ip.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); saveGamePath(ip.value) } })
      ip.addEventListener('blur', () => {
        const v = ip.value.trim()
        if (v && v !== ip.dataset.saved) saveGamePath(v)
      })
    }
    if (!bind.seen && window.osl) {
      bind.seen = 1; setTimeout(refreshPreflight, 1200); setTimeout(refreshPreflight, 6000)
      if (!window.__oslPortsLoaded) { window.__oslPortsLoaded = 1; loadPorts().catch(() => {}) }
    }
    const chk = $('#closeTrayChk')
    if (chk && !chk.dataset.w) {
      chk.dataset.w = '1'
      chk.addEventListener('change', async () => {
        if (chk.dataset.busy) return
        const on = chk.checked
        chk.dataset.busy = '1'
        try {
          const r = await call('cfg_set', { ui: { close_to_tray: on } })
          const d = (r && r.data) || {}
          if (d.ok) T(on ? '点关闭按钮时收进托盘' : '点关闭按钮时停服后退出', { type: 'ok' })
          else {
            chk.checked = !on
            UI.fail(d.error, { fallback: '没保存上，再试一次。' })
          }
        } catch (e) {
          chk.checked = !on
          UI.fail(e, { fallback: '没保存上，再试一次。' })
        } finally { chk.dataset.busy = '' }
      })
      loadClosePref()
    }
    const ab = $('#autoBackupChk')
    if (ab && !ab.dataset.w) {
      ab.dataset.w = '1'
      ab.addEventListener('change', async () => {
        if (ab.dataset.busy) return
        const on = ab.checked
        ab.dataset.busy = '1'
        try {
          const r = await call('cfg_set', { ui: { auto_backup: on } })
          const d = (r && r.data) || {}
          if (d.ok) T(on ? '自动备份已开启' : '自动备份已关闭，手动备份不受影响', { type: 'ok' })
          else {
            ab.checked = !on
            UI.fail(d.error, { fallback: '没保存上，再试一次。' })
          }
        } catch (e) {
          ab.checked = !on
          UI.fail(e, { fallback: '没保存上，再试一次。' })
        } finally { ab.dataset.busy = '' }
      })
      loadAutoBackupPref()
    }
    const b2 = $('#btnRestore'); if (b2 && !b2.dataset.w) { b2.dataset.w = 1; b2.addEventListener('click', (e) => { e.preventDefault(); restoreStub(b2) }) }
    const b3 = $('#btnRestore2'); if (b3 && !b3.dataset.w) { b3.dataset.w = 1; b3.addEventListener('click', (e) => { e.preventDefault(); restoreStub(b3) }) }
    const b4 = $('#btnPortTest'); if (b4 && !b4.dataset.w) { b4.dataset.w = 1; b4.addEventListener('click', (e) => { e.preventDefault(); portsTest() }) }
    const b5 = $('#btnOpenLogs2'); if (b5 && !b5.dataset.w) { b5.dataset.w = 1; b5.addEventListener('click', (e) => { e.preventDefault(); openLogs() }) }
    const b6 = $('#btnCopyErr2'); if (b6 && !b6.dataset.w) { b6.dataset.w = 1; b6.addEventListener('click', (e) => { e.preventDefault(); copyErr() }) }
    const b7 = $('#btnClearLogs'); if (b7 && !b7.dataset.w) { b7.dataset.w = 1; b7.addEventListener('click', (e) => { e.preventDefault(); clearLogs(b7) }) }
    const b8 = $('#btnAutoGame')
    if (b8 && !b8.dataset.w) {
      b8.dataset.w = 1
      b8.addEventListener('click', async (e) => {
        e.preventDefault()
        if (b8.dataset.busy) return
        b8.dataset.busy = 1
        const old = b8.textContent
        b8.textContent = '检测中…'; b8.disabled = true
        try { await autoGame(false) } finally {
          b8.dataset.busy = ''; b8.textContent = old; b8.disabled = false
        }
      })
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind); else bind()
  setInterval(bind, 3000)
  window.__oslGameAuto = autoGame
  window.__oslGamePick = pickGame
})()

/* ---------- 启动页：首次准备清单 ---------- */
;(function () {
  const $ = (s, r) => (r || document).querySelector(s)
  const call = (c, a) => window.osl.call(c, a || {})
  async function refresh () {
    const card = $('#setupCard'); if (!card) return
    let ready = true
    try {
      const r = await call('preflight'); const d = (r && r.data) || {}
      const rows = Array.isArray(d.list) ? d.list : []
      const cl = rows.find(x => x.key === 'client')
      ready = !!(cl && cl.ok)
    } catch (_) { ready = true }
    const st = $('#setupState')
    if (st) st.textContent = ready ? '客户端已就绪' : '还没有设置客户端'
    card.style.display = ready ? 'none' : ''
  }
  window.__oslSetupRefresh = refresh
  function wire () {
    const pick = $('#setupPick')
    if (pick && !pick.dataset.w) {
      pick.dataset.w = '1'
      pick.addEventListener('click', async (e) => {
        e.preventDefault()
        if (typeof window.__oslGamePick === 'function') await window.__oslGamePick()
        setTimeout(refresh, 300)
      })
    }
    const auto = $('#setupAuto')
    if (auto && !auto.dataset.w) {
      auto.dataset.w = '1'
      auto.addEventListener('click', async (e) => {
        e.preventDefault()
        if (auto.dataset.busy) return
        auto.dataset.busy = '1'; const old = auto.textContent; auto.textContent = '检测中…'; auto.disabled = true
        try { if (typeof window.__oslGameAuto === 'function') await window.__oslGameAuto(false) }
        finally { auto.dataset.busy = ''; auto.textContent = old; auto.disabled = false; setTimeout(refresh, 300) }
      })
    }
  }
  function boot () {
    wire()
    refresh()
    setTimeout(refresh, 3000)
    setInterval(wire, 4000)
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(boot, 900))
  else setTimeout(boot, 900)
})()


/* ---------- 设置页：登录组件的真实状态 ---------- */
;(() => {
  const $ = (q) => document.querySelector(q)
  const call = (cmd, args) => window.osl.call(cmd, args || {})

  async function syncStub () {
    const st = $('#restoreState'); if (!st) return
    let d = {}
    try { const r = await call('stub_status'); d = (r && r.data) || {} } catch (_) { return }
    if (d.installed) {
      st.textContent = d.backup ? '已替换（桩已就位，原件已备份）' : '已替换（桩已就位，未留备份）'
      st.style.color = '#2fa36b'
    } else {
      st.textContent = d.backup ? '原件（上次替换已还原，原件已归位）' : '原件（未替换）'
      st.style.color = ''
    }
  }

  function bind () {
    if (!$('#restoreState')) return
    if (!window.__stubTimer) {
      window.__stubTimer = setInterval(syncStub, 4000)
      syncStub()
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind); else bind()
  setInterval(bind, 3000)
})()


/* ---------- 账号页：存档模板 + 最近操作 ---------- */
;(() => {
  const $ = (q) => document.querySelector(q)
  const call = (cmd, args) => window.osl.call(cmd, args || {})
  const esc = (t) => String(t == null ? '' : t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))

  const toast = (t, opt) => window.UI.toast(t, opt)

  function badgeOf (it) {
    if (it.level != null && it.level !== '') return String(it.level)
    const m = String(it.name || '').match(/(\d{1,2})/)
    return m ? m[1] : '—'
  }

  let TPL = []
  let tplOffline = null

  function paintTpl () {
    const grid = $('#tplGrid'); if (!grid) return
    const list = TPL
    if (window.__oslTplCount) window.__oslTplCount(list.length)
    if (!list.length) {
      grid.innerHTML = '<div class="hint">还没有模板。在账号详情里「导出为模板」后会出现在这里。</div>'
      return
    }
    grid.innerHTML = list.map((it) => {
      const rows = it.rows ? (it.rows + ' 行') : '—'
      return `<div class="tcard" data-tpl-id="${esc(it.id)}">
        <div class="thead">
          <div class="tbadge">${esc(badgeOf(it))}</div>
          <div class="tname"><b>${esc(it.name || it.id)}</b><span>${esc(it.note || '自己导出')}</span></div>
        </div>
        <div class="trows">
          <div><i>来源 / 表数</i>${it.source_uid ? 'uid ' + esc(it.source_uid) : '—'} / ${esc(it.tables || 0)}</div>
          <div><i>数据量</i>${esc(rows)}</div>
          <div><i>存档 / 更新</i>${esc(it.sizeText || '—')} · ${esc(it.time || '—')}</div>
          <div><i>创建</i>${esc(it.created || '—')}</div>
        </div>
        <div class="tacts">
          <button class="btn primary" data-tpl-use="${esc(it.id)}">用它建号</button>
          <button class="btn danger" data-tpl-del="${esc(it.id)}">删除</button>
        </div>
      </div>`
    }).join('')

    grid.querySelectorAll('[data-tpl-use]').forEach((b) => b.addEventListener('click', () => {
      const id = b.dataset.tplUse
      const item = TPL.find((x) => String(x.id) === String(id)) || { id: id, name: id }
      const nf = window.__oslNewForm
      if (nf) nf(item)
      else b.textContent = '先打开「账号」页'
    }))
    grid.querySelectorAll('[data-tpl-del]').forEach((b) => b.addEventListener('click', async () => {
      const id = b.dataset.tplDel
      const ok = await UI.confirm(b, {
        title: '删除模板', message: '删掉模板「' + id + '」？只删模板，账号数据不动。', okText: '删除', tone: 'danger'
      })
      if (!ok) return
      const rr = await call('templates_delete', { id: id })
      const dd = (rr && rr.data) || {}
      if (dd.ok) {
        TPL = TPL.filter((x) => String(x.id) !== String(id))
        paintTpl()
        toast('模板已删除', { type: 'ok', detail: id })
        loadTpl()
      } else UI.fail(dd.error, { fallback: '模板没删掉：它可能正被占用，稍后再试。' })
    }))
  }

  async function loadTpl () {
    const grid = $('#tplGrid'); if (!grid) return
    const hint = $('#tplHint')
    let r
    try { r = await call('templates_list') } catch (e) { return }
    const d = (r && r.data) || {}
    if (!d.ok) {
      const msg = String(d.error || '')
      if (hint) {
        hint.textContent = msg.indexOf('服务端未启动') >= 0
          ? '先点「启动游戏」让服务端起来，这里就会列出模板'
          : ('读不到：' + (msg || '未知错误'))
        hint.style.color = msg.indexOf('服务端未启动') >= 0 ? '' : '#c0392b'
      }
      return
    }
    TPL = d.list || []
    tplOffline = !!d.offline
    if (hint) {
      hint.textContent = (tplOffline ? '服务端未启动，启动后才能用它建号 · 共 ' : '新建账号时可直接套用 · 共 ') + TPL.length + ' 个'
      hint.style.color = tplOffline ? '#9a6b00' : ''
    }
    paintTpl()
  }

  async function loadOps () {
    const box = $('#opsLog'); if (!box) return
    let r
    try { r = await call('ops_recent', { n: 12 }) } catch (e) { return }
    const d = (r && r.data) || {}
    const list = d.list || []
    if (!list.length) { box.innerHTML = '<div class="l" style="opacity:.55">暂无记录</div>'; return }
    box.innerHTML = list.map((x) => `<div class="l"><span class="t">${esc(x.time || '')}</span> ${esc(x.text || '')}</div>`).join('')
  }


  function openNewTpl () {
    const selOpts = '<option value="">正在读取账号…</option>'
    UI.modal({
      title: '新建模板',
      okText: '保存模板',
      cancelText: '取消',
      focus: '#tplAcc',
      html: '<div class="ui-form">'
        + '<label>从哪个账号另存</label>'
        + '<select class="field" id="tplAcc" disabled>' + selOpts + '</select>'
        + '<div class="hint" id="tplAccHint">把该账号当前的存档整份存成模板；账号本身不受影响。</div>'
        + '<label>模板名（可空）</label>'
        + '<input class="field" id="tplName" maxlength="30" placeholder="不填就用账号名">'
        + '<label>备注（可空）</label>'
        + '<input class="field" id="tplNote" maxlength="40" placeholder="比如：全资源 · 50 级">'
        + '<div class="ui-or">或者</div>'
        + '<div class="ui-file"><button class="btn" type="button" id="tplImport">选择模板文件…</button>'
        + '<span class="hint" id="tplFileName">支持导出的 .json.gz 模板</span></div>'
        + '<input type="file" id="tplFile" accept=".gz,.json.gz" style="display:none">'
        + '</div>',
      onMount: async ({ el, close }) => {
        const sel = el.querySelector('#tplAcc')
        const accHint = el.querySelector('#tplAccHint')
        let accs = []
        try {
          const r = await window.__oslAccounts.fetch({ fresh: true })
          accs = ((r && r.data) || {}).list || []
        } catch (_) {}
        if (!el.isConnected || !sel) return
        if (!accs.length) {
          sel.innerHTML = '<option value="">（还没有账号）</option>'
          accHint.textContent = '先去「账号 › 账号管理」建一个号，再来另存模板。'
          return
        }
        sel.innerHTML = accs.map((a) => '<option value="' + esc(a.uid) + '">' + esc(a.name || a.uid) + '（uid ' + esc(a.uid) + ' · 等级 ' + esc(a.level || 0) + '）</option>').join('')
        sel.disabled = false

        const fi = el.querySelector('#tplFile')
        const fname = el.querySelector('#tplFileName')
        const impBtn = el.querySelector('#tplImport')
        impBtn.addEventListener('click', () => fi.click())
        fi.addEventListener('change', async (ev) => {
          const f = ev.target.files && ev.target.files[0]; if (!f) return
          if (f.size > 16 * 1024 * 1024) {
            UI.toast('文件超过 16 MB', { type: 'warn', detail: '换一个小一点的模板文件。' })
            return
          }
          fname.textContent = '读取中…'; impBtn.disabled = true
          try {
            const buf = await f.arrayBuffer()
            let bin = ''
            const bytes = new Uint8Array(buf)
            for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000))
            fname.textContent = '导入中…'
            const r = await call('templates_import', { name: f.name.replace(/\.json\.gz$/i, '').replace(/\.gz$/i, ''), b64: btoa(bin) })
            const d = (r && r.data) || {}
            if (d.ok) {
              toast('模板已导入', { type: 'ok', detail: f.name.replace(/\.json\.gz$/i, '').replace(/\.gz$/i, '') })
              close(true); loadTpl()
            } else {
              UI.fail(d.error, { fallback: '导入失败：确认文件是导出的模板。' })
              fname.textContent = '支持导出的 .json.gz 模板'
            }
          } catch (e) {
            UI.fail(e, { fallback: '导入失败，重试一次。' })
            fname.textContent = '支持导出的 .json.gz 模板'
          } finally {
            impBtn.disabled = false
            try { fi.value = '' } catch (_) {}
          }
        })
      },
      onOk: async () => {
        const mask = document.querySelector('.ui-mask')
        if (!mask) return false
        const sel = mask.querySelector('#tplAcc')
        const uid = Number((sel && sel.value) || 0)
        if (!uid) { if (sel) UI.invalid(sel, '先选一个账号，再从它另存模板'); return false }
        const name = (mask.querySelector('#tplName').value || '').trim()
        const note = (mask.querySelector('#tplNote').value || '').trim()
        try {
          const r = await call('templates_export', { uid: uid, name: name, note: note })
          const d = (r && r.data) || {}
          if (!d.ok) { UI.fail(d.error, { fallback: '导出失败：先点「启动游戏」把服务端跑起来再试。' }); return false }
          toast('已保存模板', { type: 'ok', detail: d.warn || (name || d.id || '') })
          setTimeout(loadTpl, 60)
          return true
        } catch (e) { UI.fail(e, { fallback: '导出失败，重试一次。' }); return false }
      }
    })
  }

  function bindAddCard () {
    const btn = document.querySelector('.addcard')
    if (!btn || btn.dataset.bound) return
    btn.dataset.bound = '1'
    btn.addEventListener('click', () => openNewTpl())
  }

  function tick () {
    if (!document.querySelector('.page[data-page="account"]')) return
    bindAddCard()
    if (!window.__t3t) {
      window.__t3t = 1
      loadTpl(); loadOps()
      setInterval(loadOps, 6000)
      return
    }
    // 服务端起来/停掉后自动刷新模板卡和右上角提示，不再停在首次打开的离线文案。
    const st = window.__oslLastStatus
    if (!st || tplOffline == null) return
    const gmUp = st.gm != null ? !!st.gm : !!st.server
    if (gmUp !== !tplOffline) loadTpl()
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', tick); else tick()
  setInterval(tick, 3000)
})()


/* ---------- 联机模式（连别人的主机） ---------- */
;(() => {
  const $ = (q) => document.querySelector(q)
  const call = (cmd, args) => window.osl.call(cmd, args || {})
  const jHost = () => ($('#jHost') && $('#jHost').value || '').trim()
  const jUid = () => ($('#jUid') && $('#jUid').value || '').trim()
  const jName = () => ($('#jName') && $('#jName').value || '').trim()
  const isJoin = () => { const b = document.querySelector('#seg [data-m="join"]'); return !!(b && b.classList.contains('on')) }

  function setPing (text, color) {
    const box = $('#pingRes'); if (!box) return
    const sp = box.querySelector('span'); const dot = box.querySelector('i')
    if (sp) sp.textContent = text
    if (dot) dot.style.background = color || '#9aa7b2'
  }

  async function doPing () {
    const host = jHost()
    if (!host) { setPing('先填主机 IP', '#c0392b'); return }
    setPing('测试中…', '#2b8ec9')
    try {
      const r = await call('join_test', { host })
      const d = (r && r.data) || {}
      window.__joinPing = d
      setPing(d.msg || (d.ok ? '主机可达' : '连不上'), d.ok ? '#2fa36b' : '#c0392b')
      if (d.ok) addRecent(host, jUid(), jName())
    } catch (e) { setPing('测试失败：' + e, '#c0392b') }
  }

  function saveJoin () {
    try { window.osl.call('cfg_set', { join: { host: jHost(), uid: jUid(), name: jName(), port: 18080 } }) } catch (_) {}
  }

  const escH = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]))
  function fmtTs (ts) {
    const n = Number(ts) || 0
    if (!n) return ''
    const d = new Date(n * 1000)
    const p = (x) => (x < 10 ? '0' + x : '' + x)
    return p(d.getMonth() + 1) + '-' + p(d.getDate()) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes())
  }

  function paintRecent (rows) {
    const box = $('#joinHist'); if (!box) return
    const list = (rows || []).filter((r) => r && r.host)
    if (!list.length) {
      box.innerHTML = '<div class="histEmpty">还没有连接记录。连过一次主机会自动记在这里。</div>'
      return
    }
    box.innerHTML = list.map((r) => '<div class="h" data-host="' + escH(r.host) + '" data-uid="' + escH(r.uid) + '" data-name="' + escH(r.name) + '">' +
      '<span class="hdot"></span><span class="hip">' + escH(r.host) + '</span>' +
      '<span class="hn">' + escH(r.name || '—') + '</span><span class="hu">' + escH(r.uid || '—') + '</span>' +
      '<span class="htime">' + fmtTs(r.ts) + '</span>' +
      '<span class="hdel" title="删除这条">×</span></div>').join('')
  }

  async function loadRecent () {
    try {
      const r = await call('join_recent')
      paintRecent((r && r.data && r.data.list) || [])
    } catch (_) {}
  }

  async function addRecent (host, uid, name) {
    if (!host) return
    try {
      const r = await call('join_recent_add', { host: host, uid: uid || '', name: name || '' })
      const d = (r && r.data) || {}
      paintRecent(d.list || [])
    } catch (_) {}
  }

  async function joinStart () {
    const host = jHost(), uid = jUid(), name = jName()
    if (!host) { setPing('先填主机 IP', '#c0392b'); return }
    if (!uid) { setPing('先填对方给你的 uid', '#c0392b'); return }
    if (window.__joinBusy) return
    window.__joinBusy = true
    saveJoin()
    const lv = $('#launchView'), side = document.querySelector('.side[data-side="start"]')
    const bar = $('#lvBar'), pct = $('#lvPct2'), stepTxt = $('#lvStep')
    const title = $('#lvTitle'), elapsed = $('#lvElapsed')
    if (lv && side) { side.classList.add('busy'); lv.classList.add('on') }
    if (lv) lv.classList.remove('lvfail')
    if (title) { title.textContent = '正在连接主机'; title.classList.remove('ok') }
    if ($('#lvVer')) $('#lvVer').textContent = host
    if (stepTxt) stepTxt.textContent = '检查客户端'
    if (pct) pct.textContent = '6.0 %'
    if (bar) bar.style.width = '6%'
    if (window.__lvAnim) window.__lvAnim.spin()
    const t0 = performance.now()
    let cur = 6
    // 等后端回包期间让进度条和计时真的走起来，别停在一个数字上像卡死
    const tick = setInterval(() => {
      const dt = (performance.now() - t0) / 1000
      if (elapsed) elapsed.textContent = dt.toFixed(1) + ' s'
      const goal = Math.min(88, 18 + dt * 8)
      cur = cur + (goal - cur) * 0.12 + 0.25
      if (cur > 90) cur = 90
      if (bar) bar.style.width = cur.toFixed(1) + '%'
      if (pct) pct.textContent = cur.toFixed(1) + ' %'
    }, 120)
    const settle = (ok, msg) => {
      clearInterval(tick)
      if (bar) bar.style.width = ok ? '100%' : '60%'
      if (pct) pct.textContent = ok ? '100.0 %' : '—'
      if (stepTxt) stepTxt.textContent = ok ? '已连接' : (msg || '失败')
      if (title) { title.textContent = ok ? '已进入主机' : '连接失败'; title.classList.toggle('ok', ok) }
      if (ok) { if (window.__lvAnim) window.__lvAnim.succeed() } else if (lv) lv.classList.add('lvfail')
      // 成功失败都要把这层收掉：.side.busy 会藏掉除 .lv 以外的全部内容，不收就没有「停止游戏」按钮
      setTimeout(() => {
        if (lv) { lv.classList.remove('on'); lv.classList.remove('lvfail') }
        if (side) side.classList.remove('busy')
        window.__joinBusy = false
      }, ok ? 1200 : 2600)
    }
    try {
      const r = await call('join_start', { host, uid, uname: name })
      const d = (r && r.data) || {}
      const okAll = !!d.ok
      if (okAll) { window.__joinDoneHost = host; addRecent(host, uid, name) }
      setPing(okAll ? ('已连接 ' + host + '，游戏启动中') : (d.error || '连接失败'), okAll ? '#2fa36b' : '#c0392b')
      settle(okAll, d.error || '连接失败')
    } catch (e) {
      setPing('连接失败：' + e, '#c0392b')
      settle(false, String(e))
    }
  }

  window.__oslJoinStart = joinStart

  function fill () {
    const h = $('#jHost'), u = $('#jUid'), n = $('#jName')
    if (!h) return
    if (!window.__joinLoaded) {
      window.__joinLoaded = true
      call('cfg_get').then((rc) => {
        const cfg = (rc && rc.data && rc.data.cfg) || {}
        const j = cfg.join || {}
        const dl = $('#hostList')
        if (dl) {
          const rec = (cfg.ui && Array.isArray(cfg.ui.joinRecent)) ? cfg.ui.joinRecent : []
          const opts = rec.map((x) => x && x.host)
            .filter((v, i, arr) => v && arr.indexOf(v) === i)
          dl.innerHTML = opts.map((v) => '<option value="' + escH(v) + '"></option>').join('')
        }
        if (j.host && !h.value) h.value = j.host
        if (j.uid && !u.value) u.value = j.uid
        if (j.name && !n.value) n.value = j.name
      }).catch(() => {})
    }
  }

  function bindHist () {
    const hist = $('#joinHist')
    if (hist && !hist.__oslBound) {
      hist.__oslBound = true
      hist.addEventListener('click', async (e) => {
        const row = e.target.closest('.h')
        if (!row) return
        if (e.target.closest('.hdel')) {
          e.stopPropagation()
          try {
            const r = await call('join_recent_del', { host: row.dataset.host, uid: row.dataset.uid })
            paintRecent((r && r.data && r.data.list) || [])
          } catch (_) {}
          return
        }
        if ($('#jHost')) $('#jHost').value = row.dataset.host || ''
        if ($('#jUid')) $('#jUid').value = row.dataset.uid || ''
        if ($('#jName')) $('#jName').value = row.dataset.name || ''
        saveJoin()
      })
    }
    const clr = $('#joinHistClr')
    if (clr && !clr.__oslBound) {
      clr.__oslBound = true
      clr.addEventListener('click', async (e) => {
        e.preventDefault()
        const ok = await UI.confirm(clr, {
          title: '清空连接记录', message: '把下面这些历史连接全清掉？下次要重新填地址。', okText: '清空', tone: 'danger'
        })
        if (!ok) return
        try {
          const r = await call('join_recent_del', { all: true })
          paintRecent((r && r.data && r.data.list) || [])
        } catch (_) {}
      })
    }
  }

  function bind () {
    const p = $('#btnPing')
    if (p && !p.__oslBound) { p.__oslBound = true; p.addEventListener('click', (e) => { e.preventDefault(); doPing() }) }
    ;['#jHost', '#jUid', '#jName'].forEach((q) => { const el = $(q); if (el && !el.__oslSave) { el.__oslSave = true; el.addEventListener('blur', saveJoin) } })
    bindHist()
    if (!window.__joinHistLoaded) { window.__joinHistLoaded = 1; loadRecent() }
    fill()
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind); else bind()
  setInterval(bind, 2000)
})()


/* ---------- 联机模式：右栏三张卡换成 主机 / 本机代理 / 游戏 ---------- */
;(() => {
  const $ = (q) => document.querySelector(q)
  const isJoin = () => { const b = document.querySelector('#seg [data-m="join"]'); return !!(b && b.classList.contains('on')) }
  const stats = () => [...document.querySelectorAll('.grid-3 .stat')].slice(0, 3)

  function labelNode (stat) {
    const span = stat && stat.querySelector('span')
    if (!span) return null
    for (const n of span.childNodes) if (n.nodeType === 3 && n.nodeValue.trim()) return n
    return null
  }

  const orig = new WeakMap()
  function remember (stat) {
    if (orig.has(stat)) return
    const ln = labelNode(stat)
    const b = stat.querySelector('.brow b')
    const hint = stat.querySelector('.brow .hint')
    const dot = stat.querySelector('span i')
    orig.set(stat, {
      label: ln ? ln.nodeValue : '',
      b: b ? b.textContent : '',
      color: b ? b.style.color : '',
      hint: hint ? hint.textContent : '',
      dot: dot ? dot.className : '',
    })
  }

  function setCard (stat, label, value, hint, ok) {
    if (!stat) return
    const ln = labelNode(stat); if (ln) ln.nodeValue = label
    const b = stat.querySelector('.brow b')
    if (b && b.textContent !== value) { b.textContent = value; b.style.color = ok === null ? 'var(--ink-3)' : (ok ? '#2fa36b' : '#c0392b') }
    const h = stat.querySelector('.brow .hint')
    if (h && h.textContent !== hint) h.textContent = hint
    const dot = stat.querySelector('span i')
    if (dot) dot.className = ok === null ? '' : (ok ? 'ok' : 'bad')
  }

  function restore (stat) {
    const o = orig.get(stat); if (!o) return
    const ln = labelNode(stat); if (ln) ln.nodeValue = o.label
    const b = stat.querySelector('.brow b')
    if (b) { b.textContent = o.b; b.style.color = o.color }
    const h = stat.querySelector('.brow .hint')
    if (h) h.textContent = o.hint
    const dot = stat.querySelector('span i')
    if (dot) dot.className = o.dot
  }

  let shown = false
  function apply () {
    const list = stats(); if (list.length < 3) return
    list.forEach(remember)
    if (!isJoin()) {
      // 退出联机页时才把卡片（标签 / 文案 / 圆点）还给真实状态；别每 600ms 拿开局快照往回盖
      if (shown) {
        shown = false
        window.__joinShown = false
        list.forEach(restore)
        window.__oslApplyStatus && window.__oslApplyStatus(window.__oslLastStatus)
      }
      return
    }
    shown = true
    window.__joinShown = true
    const j = (window.__joinPing || {})
    const host = (($('#jHost') && $('#jHost').value || '').trim())
    setCard(list[0], '主机', j.ok ? '可达' : (j.host ? '不可达' : '未测试'), host || '未填', j.ok ? true : (j.host ? false : null))
    const done = !!host && window.__joinDoneHost === host
    const target = host ? (host + ':18080') : '未设置'
    setCard(list[1], '本机代理', done ? '已指向' : '未指向', target, done ? true : null)
  }

  // 记录 ping 结果，供卡片显示
  const _origCall = window.osl && window.osl.call
  if (_origCall && !window.__oslPingHooked) {
    window.__oslPingHooked = true
    window.osl.call = async (cmd, args) => {
      const r = await _origCall.call(window.osl, cmd, args)
      if (cmd === 'join_test' && r && r.data) window.__joinPing = r.data
      return r
    }
  }

  // 页面自己的状态刷新会往 #stSrv/#stPrx 写「运行中」，联机模式下要压住它
  function guard () {
    const list = stats(); if (list.length < 2) return
    const bs = [list[0].querySelector('.brow b'), list[1].querySelector('.brow b')].filter(Boolean)
    if (!window.__joinGuard) {
      window.__joinGuard = new MutationObserver(() => { if (isJoin()) apply() })
      bs.forEach((b) => window.__joinGuard.observe(b, { childList: true, characterData: true, subtree: true }))
    }
  }

  setInterval(() => { guard(); apply() }, 600)
})()


/* ---------- 切换账号（临时弹层，后期统一重绘） ---------- */
;(() => {
  const $ = (q) => document.querySelector(q)
  const call = (cmd, args) => window.osl.call(cmd, args || {})
  const LS = 'osl.uid'

  function esc (t) {
    return String(t == null ? '' : t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
  }

  function avUrlOf (uid) {
    try { return localStorage.getItem('osl.avatar.' + uid) || '' } catch (_) { return '' }
  }

  function applyCurrent (acc, fromUser, silent) {
    if (fromUser) {
      // 只有用户真的在弹层里点过，才算「本次手动选的号」；开机恢复配置不算，否则没存过 boot_uid 的机器会误建新号
      window.__oslChosen = acc ? Number(acc.uid) : 0
    }
    const uid = acc ? String(acc.uid) : '0'
    window.__oslUid = acc ? Number(acc.uid) : 0
    try { localStorage.setItem(LS, uid) } catch (_) {}
    // 同步到后端配置，和 Tk 版一致（boot_uid / boot_auto）
    try {
      Promise.resolve(call('cfg_set', { boot_uid: acc ? String(acc.uid) : '0', boot_auto: !acc })).then((r) => {
        const d = (r && r.data) || {}
        if ((r && r.ok === false) || d.ok === false) UI.toast('账号已切换，但配置没写进去', { type: 'warn', detail: '重启后可能又变回原账号。' })
      }).catch(() => {})
    } catch (_) {}
    const av = $('.bigav'); const nm = $('.acname'); const meta = $('.acmeta')
    const label = acc ? (acc.name || acc.username || ('uid ' + acc.uid)) : '留空（自动新建）'
    const initial = (acc ? (acc.name || acc.username || '?') : '新').slice(0, 1)
    if (av) { av.style.backgroundImage = ''; av.style.color = ''; av.textContent = initial }
    if (nm) nm.textContent = label
    if (meta) meta.textContent = acc ? ('uid ' + acc.uid + ' · 等级 ' + (acc.level || 0)) : '启动时自动建号'
    // 头像函数在另一个 IIFE 里，这里不能直接叫 applyAvatar（会 ReferenceError 被 try 吞掉），走 window 桥
    if (acc) { const _avFn = window.__oslApplyAvatar; if (_avFn) { try { _avFn(String(acc.uid)) } catch (_) {} } }
    const cards = document.querySelectorAll('.card')
    for (const c of cards) {
      const h = c.querySelector('h4, .cardtitle, .card-h')
      if (h && String(h.textContent).indexOf('当前账号') >= 0) {
        const b = c.querySelector('.brow b'); const hint = c.querySelector('.brow .hint')
        if (b) b.textContent = label
        if (hint) hint.textContent = acc ? ('uid ' + acc.uid + ' · 等级 ' + (acc.level || 0)) : '启动时自动新建一个全新号'
        break
      }
    }
    if (!silent) UI.toast(acc ? ('已切换到 ' + label) : '已切到「留空 · 自动新建」', { type: 'ok', detail: acc ? ('uid ' + acc.uid) : '' })
  }

  function openSwitch () {
    const curUid = String(window.__oslUid || 0)
    UI.modal({
      title: '切换账号',
      html: '<div class="ui-pick" id="swList"><div class="hint">正在读取账号…</div></div>'
        + '<div class="ui-pnote">切换后点「启动游戏」就用这个号；游戏已经开着的话，要重启游戏才生效。</div>',
      cancelText: '关闭',
      okText: false,
      onMount: async ({ body, close }) => {
        let rows = []
        let err = ''
        try {
          const r = await window.__oslAccounts.fetch({ fresh: true })
          rows = (r && r.data && r.data.list) || []
        } catch (e) { err = String(e) }
        if (!body.isConnected) return
        const list = body.querySelector('#swList')
        if (!list) return
        list.textContent = ''
        if (err) {
          const d = document.createElement('div')
          d.className = 'hint'
          d.textContent = '读取账号失败：' + err
          list.appendChild(d)
          return
        }
        if (!rows.length) {
          const d = document.createElement('div')
          d.className = 'hint'
          d.textContent = '还没有存档账号。可以直接选下面的「留空 · 自动新建」，或先去「账号」页建一个。'
          list.appendChild(d)
        }
        let h = ''
        rows.forEach((a) => {
          const nm = a.name || a.username || ('uid ' + a.uid)
          const cur = String(a.uid) === curUid
          h += '<button type="button" class="ui-prow' + (cur ? ' cur' : '') + '" data-uid="' + esc(a.uid) + '">'
            + '<span class="ui-pav">' + esc(String(nm).slice(0, 1)) + '</span>'
            + '<span class="ui-pinfo"><span class="ui-pnm">' + esc(nm) + '</span>'
            + '<span class="ui-pmeta">uid ' + esc(a.uid) + ' · 等级 ' + esc(a.level || 0) + '</span></span>'
            + (cur ? '<span class="ui-ptick">✓ 当前</span>' : '')
            + '</button>'
        })
        const autoCur = curUid === '0'
        h += '<button type="button" class="ui-prow' + (autoCur ? ' cur' : '') + '" data-uid="0">'
          + '<span class="ui-pav">新</span>'
          + '<span class="ui-pinfo"><span class="ui-pnm">留空 · 自动新建账号</span>'
          + '<span class="ui-pmeta">启动时建一个全新号（1 级 · 教程开场）</span></span>'
          + (autoCur ? '<span class="ui-ptick">✓ 当前</span>' : '')
          + '</button>'
        list.innerHTML = h
        list.querySelectorAll('.ui-prow').forEach((btn) => {
          const pav = btn.querySelector('.ui-pav')
          const av = avUrlOf(btn.getAttribute('data-uid'))
          if (pav && av) { pav.style.backgroundImage = 'url(' + av + ')'; pav.textContent = '' }
          btn.addEventListener('click', () => {
            const uid = btn.getAttribute('data-uid')
            const acc = uid === '0' ? null : rows.find((x) => String(x.uid) === uid)
            if (uid !== '0' && !acc) return
            applyCurrent(acc, true)
            close(true)
          })
        })
      }
    })
  }

  // 启动时恢复上次选择
  async function boot () {
    let saved = '0'
    try {
      const r = await call('cfg_get'); const cfg = (r && r.data && r.data.cfg) || {}
      if (cfg.boot_auto) saved = '0'
      else if (cfg.boot_uid) saved = String(cfg.boot_uid)
      else saved = localStorage.getItem(LS) || '0'
    } catch (_) {
      try { saved = localStorage.getItem(LS) || '0' } catch (_) {}
    }
    window.__oslUid = Number(saved) || 0
    if (!window.__oslUid) { applyCurrent(null, false, true); return }
    try {
      const r = await window.__oslAccounts.fetch(); const list = (r && r.data && r.data.list) || []
      const acc = list.find(a => String(a.uid) === String(window.__oslUid))
      if (acc) applyCurrent(acc, false, true)
    } catch (_) {}
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot()
  window.__oslOpenSwitch = openSwitch
})()


/* ===== 假占位换成真数据：启动页日志 / 最近发出 / 关于页 / 模板计数（2026-12-11） ===== */
;(function () {
  const $ = (s, r) => (r || document).querySelector(s)
  const call = (c, a) => window.osl.call(c, a || {})
  const escH = (t) => String(t == null ? '' : t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))

  // —— 启动页「最近日志」：展开时读 日志\electron.log 末尾，展开期间每 5 秒刷
  const wrap = $('#startLogWrap')
  const box = $('#startLog')
  const hint = $('#startLogHint')
  let timer = null
  async function loadStartLog () {
    if (!box) return
    let d = {}
    try { const r = await call('log_tail', { lines: 60 }); d = (r && r.data) || {} } catch (_) { d = {} }
    const txt = String(d.text || '')
    if (!txt.trim()) {
      box.innerHTML = '<div class="hint" style="padding:6px 2px">日志还是空的（服务端/客户端跑起来后才有内容）</div>'
      if (hint) hint.textContent = '空'
      return
    }
    box.innerHTML = txt.split(/\r?\n/).filter((l) => l.trim()).slice(-60).map((line) => {
      const m = line.match(/^(\d{2}:\d{2}:\d{2})[\s,]+(.*)$/)
      if (m) return '<div class="l"><span class="t">' + escH(m[1]) + '</span> ' + escH(m[2]) + '</div>'
      return '<div class="l">' + escH(line) + '</div>'
    }).join('')
    if (hint) hint.textContent = '更新于 ' + new Date().toLocaleTimeString('zh-CN', { hour12: false })
  }
  if (wrap && box) {
    wrap.addEventListener('toggle', () => {
      if (wrap.open) {
        loadStartLog()
        if (timer) clearInterval(timer)
        timer = setInterval(loadStartLog, 5000)
      } else if (timer) { clearInterval(timer); timer = null }
    })
  }

  // —— 邮件页「最近发出」：从操作日志里捞发邮件记录
  async function loadMailRecent () {
    const el = $('#mailRecent'); if (!el) return
    let rows = []
    try { const r = await call('ops_recent', { n: 60 }); rows = ((r && r.data) || {}).list || [] } catch (_) { rows = [] }
    rows = rows.filter((x) => /邮件|mail/i.test(String(x.text || ''))).slice(0, 5)
    if (!rows.length) {
      el.innerHTML = '<div class="hint" style="padding:6px 2px">还没有发送记录。发一封后会出现在这里。</div>'
      return
    }
    el.innerHTML = rows.map((x) => '<div class="rc"><span>' + escH(x.text || '') + '</span><span class="rt">' + escH(x.time || '') + '</span></div>').join('')
  }
  if ($('#mailRecent')) setTimeout(loadMailRecent, 1500)

  // —— 关于页：检查更新（只读 version.json，不下载）
  function fmtSize (n) {
    n = Number(n || 0)
    if (!n) return '—'
    if (n >= 1048576) return (n / 1048576).toFixed(1).replace(/\.0$/, '') + ' MB'
    if (n >= 1024) return Math.round(n / 1024) + ' KB'
    return n + ' B'
  }
  function trimVer (v) {
    const s = String(v || '').replace(/^v/i, '')
    const m = s.match(/^(\d+)\.(\d+)\.0$/)
    return (m && Number(m[2]) !== 0) ? (m[1] + '.' + m[2]) : s
  }

  function updRender (r) {
    const latest = $('#updLatest'), pack = $('#updPack'), note = $('#updResult'), cur = $('#updCurrent')
    if (cur && r && r.current) cur.textContent = 'v' + trimVer(r.current)
    if (!r || !r.ok) {
      if (latest) latest.textContent = '—'
      if (pack) pack.textContent = '—'
      if (note) {
        note.textContent = (r && r.code === 'no_source')
          ? '更新源未配置。'
          : '检查失败：' + ((r && r.error) || '未知错误')
      }
      return
    }
    const ver = 'v' + trimVer(r.latest)
    if (latest) latest.textContent = ver + (r.published ? ' · ' + r.published : '')
    if (!r.hasUpdate) {
      if (pack) pack.textContent = '不需要下载'
      if (note) note.textContent = '已经是最新版本。'
      return
    }
    const p = r.pick === 'patch' ? r.patch : r.full
    if (pack) pack.textContent = (r.pick === 'patch' ? '小更新 ' : '完整包 ') + fmtSize(p && p.size)
    if (note) note.textContent = r.notes || '有可用更新。'
  }

  let updPending = null
  let updDownloading = false
  let updChecking = false
  let updResultHandled = false

  function updPendingShow () {
    const b = $('#btnApplyUpdate')
    if (b) {
      b.style.display = ''
    b.textContent = updPending && updPending.latest ? '安装更新 v' + trimVer(updPending.latest) : '安装更新'
    }
    const note = $('#updResult')
    if (note && updPending) {
      note.textContent = '更新包已下载，点「安装更新」安装。'
    }
  }

  async function updResultShow () {
    if (!window.osl || typeof window.osl.updateResult !== 'function') return
    let r = null
    try { r = await window.osl.updateResult() } catch (_) { return }
    if (!r || !r.ok || !r.has) return
    updResultHandled = true
    const from = String(r.from || '').replace(/^v/i, '')
    const to = String(r.to || '').replace(/^v/i, '')
    const notes = String(r.notes || '').trim()
    const lead = from && from !== to ? '已经从 v' + escH(from) + ' 更新到 v' + escH(to) + '。' : '已经更新到 v' + escH(to) + '。'
    const html = '' +
      '<div style="font-size:13px;line-height:1.7">' + lead + '</div>' +
      '<div style="margin-top:14px;font-size:12px;color:#7c8b95;letter-spacing:.06em">更新日志</div>' +
      '<div style="margin-top:6px;padding-top:8px;border-top:1px solid #e3e9ed;max-height:260px;overflow:auto;white-space:pre-wrap;font-size:12.5px;line-height:1.8;color:#41505a">' +
      escH(notes || '这次没有写更新日志。') + '</div>'
    try {
      await UI.modal({ title: '已更新到 v' + to, html, okText: '知道了', cancelText: false })
    } finally {
      try { await window.osl.clearUpdateResult() } catch (_) {}
    }
  }

  async function updApplyNow () {
    if (!window.osl || typeof window.osl.applyUpdate !== 'function') {
      UI.toast('这个启动器版本还不能安装更新，重启一次再试', { type: 'err' })
      return false
    }
    try {
      const r = await window.osl.applyUpdate({ restart: true })
      if (!r || !r.ok) {
        UI.fail(r || { error: '更新器没有启动' }, { fallback: '更新器没有启动，重启一次再试' })
        return false
      }
      return true
    } catch (e) {
      UI.fail(e)
      return false
    }
  }

  async function updApply () {
    const ok = await UI.modal({
      title: '安装更新并重启',
      message: '会关闭启动器，退出后替换文件并自动重启。请先停止游戏。',
      okText: '安装并重启',
      cancelText: '取消'
    })
    if (!ok) return
    await updApplyNow()
  }

  async function updDownload (r) {
    if (updDownloading) return
    const p = r && (r.pick === 'patch' ? r.patch : r.full)
    if (!p) { UI.toast('更新包信息不完整', { type: 'err' }); return }
    if (!window.osl || typeof window.osl.downloadUpdate !== 'function') {
      UI.toast('这个启动器版本还不能下载更新，重启一次再试', { type: 'err' })
      return
    }
    updDownloading = true
    const t = UI.toast('正在下载更新…', { duration: 0, detail: fmtSize(p.size) + ' · 0%' })
    let off = null
    try {
      if (typeof window.osl.onUpdateProgress === 'function') {
        off = window.osl.onUpdateProgress((q) => {
          if (!q) return
          if (q.phase === 'verify') {
            t.update('正在校验更新包…', { detail: 'SHA256' })
            return
          }
          if (q.phase === 'extract') {
            const done = Number(q.done || 0)
            const all = Number(q.total || 0)
            t.update('正在解压更新…', { detail: all ? done + ' / ' + all + ' 个文件' : fmtSize(p.size) })
            return
          }
          if (q.phase !== 'download') return
          const total = Number(q.total || p.size || 0)
          const pct = Number.isFinite(q.percent) ? q.percent : 0
          const src = q.totalSources > 1 && q.attempt ? ' · 源 ' + q.attempt + '/' + q.totalSources : ''
          t.update('正在下载更新… ' + pct + '%', {
            detail: fmtSize(q.received) + (total ? ' / ' + fmtSize(total) : '') + src
          })
        })
      }
      const res = await window.osl.downloadUpdate({
        latest: r.latest,
        kind: r.pick,
        pack: {
          url: p.url,
          urls: Array.isArray(p.urls) && p.urls.length ? p.urls : (p.url ? [p.url] : []),
          size: p.size,
          sha256: p.sha256
        }
      })
      if (!res || !res.ok) throw new Error((res && res.error) || '下载失败')
      t.update('更新包已下载并校验', { detail: fmtSize(p.size) })
      setTimeout(() => { try { t.close() } catch (_) {} }, 1400)
      updPending = { latest: r.latest, kind: r.pick }
      updPendingShow()
      const pick = await UI.modal({
        title: '更新已准备好',
        message: '更新包已下载并通过校验。现在退出安装，还是稍后从关于页安装？',
        actions: [
          { label: '稍后', value: false },
          { label: '退出并安装', value: 'go', tone: 'primary' }
        ]
      })
      if (pick === 'go') await updApplyNow()
    } catch (e) {
      const msg = String((e && e.message) || e)
      t.update('更新下载失败', { detail: msg })
      setTimeout(() => { try { t.close() } catch (_) {} }, 7000)
    } finally {
      updDownloading = false
      if (typeof off === 'function') off()
    }
  }

  function updDialog (r) {
    if (!r || !r.ok) {
      return UI.modal({
        title: (r && r.code === 'no_source') ? '更新源未配置' : '检查更新失败',
        message: (r && r.code === 'no_source')
          ? '更新源未配置。'
          : '检查失败：' + ((r && r.error) || '未知错误'),
        okText: '确定',
        cancelText: false
      })
    }
    if (!r.hasUpdate) {
      return UI.modal({
        title: '已是最新版本',
      message: '当前 v' + trimVer(r.current || '') + ' 已经是最新版本。',
        okText: '确定',
        cancelText: false
      })
    }
    const p = r.pick === 'patch' ? r.patch : r.full
    const kind = r.pick === 'patch' ? '小更新' : '完整包'
    const notes = String(r.notes || '').trim()
    const html = '<div style="display:flex;align-items:baseline;gap:8px;flex-wrap:wrap">'
        + '<b style="font-size:20px;line-height:26px;color:#1f2d36">v' + escH(trimVer(r.latest || '')) + '</b>'
      + (r.published ? '<span style="font-size:12px;color:#94a3ad">' + escH(r.published) + '</span>' : '')
      + '<span style="margin-left:auto;font-size:11px;line-height:18px;color:#2f7f8f;background:#eef8fa;border:1px solid #d8edf1;padding:1px 8px;border-radius:10px">'
      + kind + ' ' + fmtSize(p && p.size) + '</span></div>'
      + '<div class="ui-dlist" style="margin-top:10px">'
        + '<div class="ui-drow"><span>当前版本</span><b>v' + escH(trimVer(r.current || '')) + '</b></div>'
      + (r.published ? '<div class="ui-drow"><span>发布日期</span><b>' + escH(r.published) + '</b></div>' : '')
      + '</div>'
      + (notes ? '<div style="margin-top:10px;white-space:pre-line;line-height:20px">' + escH(notes) + '</div>' : '')
      + '<div style="margin-top:10px;padding:8px 10px;background:#f6fafb;border:1px solid #e2edf1;border-radius:7px;color:#5c6b75;line-height:19px">'
      + '下载后确认安装，存档和日志不受影响。</div>'
    return UI.modal({
      title: '发现新版本',
      html: html,
      okText: '立即更新',
      cancelText: '取消',
      onOk: function () { setTimeout(function () { updDownload(r) }, 0); return true }
    })
  }

  async function checkUpdates (auto) {
    if (updChecking) return null
    updChecking = true
    const btn = $('#btnCheckUpdate')
    let old = ''
    if (btn) {
      old = btn.textContent
      btn.dataset.busy = '1'
      btn.disabled = true
      btn.textContent = '检查中…'
    }
    const latest = $('#updLatest'), pack = $('#updPack'), note = $('#updResult')
    if (latest) latest.textContent = '检查中…'
    if (pack) pack.textContent = '—'
    if (note) note.textContent = ''
    let r
    try {
      if (!window.osl || typeof window.osl.checkUpdate !== 'function') throw new Error('这个启动器版本还没有更新接口，重启一次再试')
      r = await window.osl.checkUpdate()
    } catch (e) {
      r = { ok: false, error: String((e && e.message) || e) }
    } finally {
      if (btn) {
        btn.disabled = false
        btn.textContent = old
        delete btn.dataset.busy
      }
      updChecking = false
    }
    updRender(r)
    // 启动时自动检查只在新版本出现时弹窗；已是最新、无更新源、检查失败都保持安静。
    if (auto !== true || (r && r.ok && r.hasUpdate)) await updDialog(r)
    return r
  }

  async function updAutoCheck () {
    if (!window.osl || typeof window.osl.checkUpdate !== 'function') return
    if (updChecking || updDownloading || updPending || updResultHandled) return
    if (document.querySelector('.ui-mask')) return
    try {
      if (typeof window.osl.pendingUpdate === 'function') {
        const p = await window.osl.pendingUpdate()
        if (p && p.ok && p.pending) {
          updPending = { latest: p.latest, kind: p.kind }
          updPendingShow()
          return
        }
      }
      if (typeof window.osl.updateResult === 'function') {
        const r = await window.osl.updateResult()
        if (r && r.ok && r.has) { updResultHandled = true; return }
      }
    } catch (_) {}
    if (updChecking || updDownloading || updPending || updResultHandled) return
    if (document.querySelector('.ui-mask')) return
    await checkUpdates(true)
  }
  const updBtn = $('#btnCheckUpdate')
  if (updBtn) updBtn.addEventListener('click', function () { checkUpdates(false) })
  const updApplyBtn = $('#btnApplyUpdate')
  if (updApplyBtn) updApplyBtn.addEventListener('click', updApply)
  if (window.osl && typeof window.osl.pendingUpdate === 'function') {
    setTimeout(async () => {
      try {
        const p = await window.osl.pendingUpdate()
        if (p && p.ok && p.pending) { updPending = { latest: p.latest, kind: p.kind }; updPendingShow() }
      } catch (_) {}
    }, 1300)
  }
  setTimeout(updResultShow, 1800)
  setTimeout(updAutoCheck, 2600)

  // —— 关于页：默认账号 / 数据概况
  async function loadAbout () {
    const a = $('#aboutDefault'), b = $('#aboutData')
    if (!a && !b) return
    let d = {}
    try { const r = await call('about'); d = (r && r.data) || {} } catch (_) { d = {} }
    if (a) a.textContent = d.defaultText || '—'
    const lv = $('#lvVer')
    if (lv && d.gameDate) lv.textContent = '单机模式 · 客户端 ' + d.gameDate + ' 快照'
    const srv = $('#aboutSrv')
    const uc = $('#updCurrent')
    if (uc) {
      const m = (($('#aboutVer') || {}).textContent || '').match(/\d+\.\d+(?:\.\d+)?/)
      if (m) uc.textContent = 'v' + m[0]
    }
    if (srv) {
      const kind = d.serverKind || 'ofps-server'
      srv.textContent = d.serverDate ? kind + ' · ' + d.serverDate + ' 构建' : kind
    }
    if (b) {
      const parts = []
      if (d.dbTables) parts.push('存档 ' + d.dbTables + ' 张表')
      if (d.itemCount) parts.push('道具 ' + Number(d.itemCount).toLocaleString('en-US') + ' 件')
      if (d.gameDate) parts.push('客户端 ' + d.gameDate + ' 快照')
      b.textContent = parts.length ? parts.join(' · ') : '—'
    }
  }
  if ($('#aboutDefault') || $('#aboutData')) setTimeout(loadAbout, 1800)

  // 模板列表画完顺手更新左下角计数（切到模板子页时）
  window.__oslTplCount = function (n) {
    const tplSub = document.querySelector('.page[data-page="account"] .subv[data-subv="tpl"]')
    const foot = $('#sideFoot')
    if (foot && tplSub && tplSub.classList.contains('on')) foot.textContent = n + ' 个模板'
  }
})()




/* ---------- 关窗口：最小化到托盘 / 停服后退出 ---------- */
;(() => {
  if (!window.osl || !window.osl.onClose || !window.UI) return
  const call = async (cmd, args) => {
    try { const r = await window.osl.call(cmd, args || {}); return (r && r.data) || null } catch (_) { return null }
  }
  let busy = false
  window.osl.onClose(async (source) => {
    window.osl.ackClose()
    if (busy) return
    busy = true
    try {
      const c = (await call('cfg_get')) || {}
      const ui = (c.cfg && c.cfg.ui) || {}
      const st = (await call('status')) || {}
      const running = !!(st.server || st.game || st.proxy)
      if (ui.close_to_tray && source !== 'tray') { window.osl.hide(); return }
      if (!running) { window.osl.quit(); return }
      const pick = await window.UI.modal({
        title: '关窗口前先停一下',
        message: '服务端 / 游戏 / 加速代理还在跑。直接退会硬杀进程，系统代理可能还指着 127.0.0.1:18080，浏览器会上不了网。',
        tone: 'danger',
        cancelText: false,
        okText: false,
        actions: [
          { label: '停服后退出', value: 'stop', tone: 'danger' },
          { label: '最小化到托盘', value: 'tray' },
          { label: '取消', value: false }
        ]
      })
      if (pick === 'stop') {
        const t = window.UI.toast('正在停服…', { type: 'info', duration: 0, detail: '存档落盘 → 关游戏 → 关代理 → 停服务端' })
        const r = await call('stop_all')
        if (t && t.close) t.close()
        if (r && r.ok === false) {
          window.UI.fail((r && (r.error || '停服没走完')) || '停服没走完', { fallback: '到启动页点「停止游戏」，等它走完再退出。' })
          return
        }
        window.osl.quit()
      } else if (pick === 'tray') {
        window.osl.hide()
      }
    } finally {
      busy = false
    }
  })
})()
