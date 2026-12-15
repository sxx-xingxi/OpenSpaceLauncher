/* UI 组件（2026-12-12 星晞定：五级提示 + 全局过渡统一收口）
   Tooltip 悬停解释 > Toast 几秒自消 > Alert 常驻通知条 > 气泡确认 > Modal 停下决定
   依赖 index.html 的 :root 变量，样式由本文件注入，改这里就够 */
;(function () {
  'use strict'
  if (window.UI) return
  var D = document
  /* 提示类动画统一用这一套：入场轻微过冲、退场干脆不弹（跟页面切换同一家族曲线） */
  var E_UI = 'cubic-bezier(.25,1.4,.5,1)'
  var E_OUT = 'cubic-bezier(.4,0,.7,.5)'

  var CSS = [
    /* ---- 图标与通用 ---- */
    '.ui-ico{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto}',
    '.ui-ico svg{display:block}',
    '.ui-x{appearance:none;border:0;background:none;color:#9fb0bd;cursor:pointer;padding:2px;line-height:0;border-radius:6px}',
    '.ui-x:hover{background:rgba(0,0,0,.06);color:#5b6b78}',
    /* ---- Toast ---- */
    '.ui-toastbox{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:70;display:flex;flex-direction:column;align-items:center;gap:8px;pointer-events:none}',
    '.ui-toast{pointer-events:auto;display:flex;align-items:flex-start;gap:9px;max-width:460px;padding:9px 10px 9px 9px;border-radius:10px;background:rgba(30,42,51,.96);color:#fff;box-shadow:0 10px 26px rgba(18,38,52,.26);animation:uiToastIn .26s ' + E_UI + ' both}',
    '.ui-toast.ui-out{animation:uiToastOut .17s ' + E_OUT + ' forwards}',
    '.ui-toast .ui-ico{width:20px;height:20px;border-radius:50%;margin-top:1px}',
    '.ui-t-ok .ui-ico{background:rgba(47,163,107,.2);color:#5fd39b}',
    '.ui-t-err .ui-ico{background:rgba(217,83,79,.2);color:#f0908d}',
    '.ui-t-warn .ui-ico{background:rgba(217,139,43,.2);color:#f0b768}',
    '.ui-t-info .ui-ico{background:rgba(92,196,210,.22);color:#7fdbe6}',
    '.ui-tbody{min-width:0;padding-top:1px}',
    '.ui-tmsg{font-size:12.5px;line-height:18px;word-break:break-word}',
    '.ui-tdet{font-size:11.5px;line-height:16px;color:#b9c8d3;margin-top:2px;word-break:break-word}',
    '.ui-toast .ui-x{margin-left:4px;color:#a9bac6}',
    '.ui-toast .ui-x:hover{background:rgba(255,255,255,.12);color:#fff}',
    '@keyframes uiToastIn{from{opacity:0;transform:translateY(16px) scale(.96)}to{opacity:1;transform:none}}',
    '@keyframes uiToastOut{to{opacity:0;transform:translateY(10px) scale(.98)}}',
    /* ---- Alert 通知条 ---- */
    '.ui-alerts{display:flex;flex-direction:column;gap:7px;margin:0 3px 10px 0}',
    '.ui-alerts:empty{display:none}',
    '.ui-alert{display:flex;align-items:flex-start;gap:9px;padding:8px 9px 8px 10px;border-radius:9px;background:#fff;border:1px solid var(--line);border-left:3px solid #9aa8b4;box-shadow:0 1px 3px rgba(24,44,64,.06)}',
    '.ui-alert.ui-a-err{border-left-color:#d9534f;background:#fffafa}',
    '.ui-alert.ui-a-warn{border-left-color:var(--warn);background:#fffdf8}',
    '.ui-alert.ui-a-ok{border-left-color:var(--ok);background:#f8fdfa}',
    '.ui-alert.ui-a-info{border-left-color:var(--brand);background:#f8fdff}',
    '.ui-alert .ui-ico{width:17px;height:17px;margin-top:1px;color:#8494a6}',
    '.ui-a-err .ui-ico{color:#d9534f}',
    '.ui-a-warn .ui-ico{color:var(--warn)}',
    '.ui-a-ok .ui-ico{color:var(--ok)}',
    '.ui-a-info .ui-ico{color:var(--brand-deep)}',
    '.ui-abody{flex:1;min-width:0}',
    '.ui-atitle{font-size:12.5px;font-weight:600;color:var(--ink);line-height:18px}',
    '.ui-atext{font-size:12px;color:var(--ink-2);line-height:17px;margin-top:1px;word-break:break-word}',
    '.ui-aacts{display:flex;align-items:center;gap:6px;flex:0 0 auto;margin-left:4px}',
    '.ui-abtn{height:24px;padding:0 10px;font-size:12px;border-radius:6px;border:1px solid var(--line);background:#fff;color:var(--ink-2);cursor:pointer;white-space:nowrap}',
    '.ui-abtn:hover{border-color:#c9d7e2;background:#f7fafc}',
    '.ui-abtn.primary{background:var(--act);border-color:var(--act);color:#fff;font-weight:600}',
    '.ui-abtn.primary:hover{background:var(--act-h);border-color:var(--act-h)}',
    '.ui-alert .ui-x{margin-top:0}',
    /* ---- Tooltip ---- */
    '.ui-tip{position:fixed;z-index:90;max-width:280px;padding:5px 8px;border-radius:6px;background:#22333b;color:#fff;font-size:11.5px;line-height:16px;box-shadow:0 6px 18px rgba(18,38,52,.24);pointer-events:none;opacity:0;transform:translateY(4px) scale(.98);transition:opacity .13s ease,transform .18s ' + E_UI + '}',
    '.ui-tip.on{opacity:1;transform:none}',
    /* ---- 气泡确认 ---- */
    '.ui-pop{position:fixed;z-index:95;width:250px;padding:11px 12px 10px;border-radius:10px;background:#fff;border:1px solid var(--line);box-shadow:0 12px 30px rgba(16,42,56,.18);transform-origin:top center}',
    '.ui-pop.ui-up{transform-origin:bottom center}',
    '.ui-parrow{position:absolute;top:-5px;width:9px;height:9px;background:#fff;border-left:1px solid var(--line);border-top:1px solid var(--line);transform:rotate(45deg)}',
    '.ui-pop.ui-up .ui-parrow{top:auto;bottom:-5px;border-left:0;border-top:0;border-right:1px solid var(--line);border-bottom:1px solid var(--line)}',
    '.ui-ptitle{font-size:12.5px;font-weight:600;color:var(--ink);line-height:18px}',
    '.ui-pmsg{font-size:12px;color:var(--ink-2);line-height:17px;margin-top:3px;word-break:break-word}',
    '.ui-pbtns{display:flex;justify-content:flex-end;gap:7px;margin-top:10px}',
    '.ui-pbtns .btn{height:26px;padding:0 12px;font-size:12px}',
    '.ui-pop.ui-danger .ui-pok{background:#c0453f;border-color:#c0453f;color:#fff}',
    '.ui-pop.ui-danger .ui-pok:hover{background:#ab3b36;border-color:#ab3b36}',
    '.ui-pop .ui-pok{background:var(--act);border-color:var(--act);color:#fff;font-weight:600}',
    '.ui-pop .ui-pok:hover{background:var(--act-h);border-color:var(--act-h)}',
    /* ---- Modal ---- */
    '.ui-mask{position:fixed;inset:0;z-index:100;background:rgba(16,32,42,.34);display:flex;align-items:center;justify-content:center;padding:18px;opacity:0;transition:opacity .16s ease;will-change:opacity}',
    '.ui-mask.ui-in{opacity:1}',
    '.ui-mask.ui-out{opacity:0;pointer-events:none;transition-duration:.12s}',
    '.ui-dlg{width:380px;max-width:100%;max-height:100%;overflow:auto;background:#fff;border-radius:12px;box-shadow:0 24px 60px rgba(12,30,42,.3);padding:16px 18px 14px}',
    '.ui-dhead{display:flex;align-items:center;gap:8px}',
    '.ui-dhead .ui-ico{width:22px;height:22px;border-radius:50%;background:#fdeeee;color:#c0453f}',
    '.ui-dlg-normal .ui-dhead .ui-ico{background:#eef8fa;color:var(--brand-deep)}',
    '.ui-dtitle{font-size:14px;font-weight:600;color:var(--ink)}',
    '.ui-dbody{margin-top:9px;font-size:12.5px;color:var(--ink-2);line-height:19px;word-break:break-word}',
    '.ui-dbody b{color:var(--ink);font-weight:600}',
  '.ui-form{display:flex;flex-direction:column;gap:6px}',
  '.ui-form>label{font-size:11.5px;color:var(--ink-3);margin-top:6px;letter-spacing:.02em}',
  '.ui-form .ui-row{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:6px}',
  '.ui-form .ui-cell{display:flex;flex-direction:column;gap:6px;min-width:0}',
  '.ui-form .ui-cell>label{font-size:11.5px;color:var(--ink-3);letter-spacing:.02em}',
  '.ui-form .field{width:100%;height:32px;font-size:12.5px}',
  '.ui-form .field[disabled]{opacity:.5;background:#f4f7f9;cursor:not-allowed}',
  '.ui-form .hint{font-size:11.5px;color:var(--ink-3);line-height:17px;margin-top:2px;text-align:left}',
    '.ui-form .hint.ui-err{color:#c0453f}',
    '.ui-form .ui-chk{display:flex;flex-direction:row;align-items:center;gap:6px;font-size:12.5px;color:var(--ink-2);margin-top:8px;cursor:pointer}',
    '.ui-form .ui-chk input{width:14px;height:14px;accent-color:var(--brand)}',
    '.ui-dlist{margin-top:8px;border:1px solid var(--line);border-radius:8px;overflow:hidden}',
    '.ui-drow{display:flex;gap:10px;padding:6px 9px;font-size:12px;border-top:1px solid var(--line);background:#fbfdfe}',
    '.ui-drow:first-child{border-top:0}',
    '.ui-drow span{color:var(--ink-3);flex:0 0 64px}',
    '.ui-drow b{color:var(--ink);font-weight:500;word-break:break-all}',
    '.ui-dfoot{display:flex;justify-content:flex-end;gap:8px;margin-top:14px}',
    '.ui-dfoot .btn{height:30px;padding:0 16px;font-size:12.5px}',
    '.ui-dfoot .ui-danger{background:#c0453f;border-color:#c0453f;color:#fff;font-weight:600}',
    '.ui-dfoot .ui-danger:hover{background:#ab3b36;border-color:#ab3b36}',
    /* 选择型弹窗（切换账号等） */
    '.ui-pick{display:flex;flex-direction:column;gap:2px;margin:2px -6px 0;max-height:54vh;overflow:auto;padding:0 6px}',
    '.ui-prow{display:flex;align-items:center;gap:10px;padding:7px 8px;border-radius:8px;cursor:pointer;border:1px solid transparent;text-align:left;background:none;font:inherit;width:100%}',
    '.ui-prow:hover{background:#f2f7fa}',
    '.ui-prow.cur{background:#eef8fa;border-color:#cfe9ee}',
    '.ui-pav{width:30px;height:30px;border-radius:8px;background:#e3f2f6;color:#2f93a1;display:flex;align-items:center;justify-content:center;font-weight:600;flex:0 0 30px;font-size:13px;background-size:cover;background-position:center}',
    '.ui-pinfo{flex:1;min-width:0}',
    '.ui-pnm{display:block;font-size:13px;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
    '.ui-pmeta{display:block;font-size:11.5px;color:var(--ink-3);margin-top:2px}',
    '.ui-ptick{color:var(--brand-deep);font-size:11.5px;white-space:nowrap}',
    '.ui-pnote{margin-top:10px;padding-top:9px;border-top:1px solid var(--line);font-size:11.5px;color:var(--ink-3);line-height:17px;text-align:left}',
    '.ui-or{display:flex;align-items:center;gap:9px;margin:13px 0 9px;color:var(--ink-3);font-size:11.5px}',
    '.ui-or:before,.ui-or:after{content:"";height:1px;background:var(--line);flex:1}',
    '.ui-file{display:flex;align-items:center;gap:9px;flex-wrap:wrap}',
    '.ui-file .btn{height:30px;padding:0 12px;font-size:12.5px;white-space:nowrap}',
    /* ---- 表单校验 ---- */
    '.ui-bad{border-color:#d9534f !important;box-shadow:0 0 0 3px rgba(217,83,79,.13) !important}',
    '.ui-fmsg{color:#c0392b;font-size:11.5px;line-height:16px;margin-top:4px;animation:uiFmsgIn .18s ' + E_UI + ' both}',
    '.ui-shake{animation:uiShake .32s ease}',
    '@keyframes uiShake{10%,90%{transform:translateX(-1px)}20%,80%{transform:translateX(2px)}30%,50%,70%{transform:translateX(-3px)}40%,60%{transform:translateX(3px)}}',
    '@keyframes uiFmsgIn{from{opacity:0;transform:translateY(-2px)}to{opacity:1;transform:none}}',
    /* ---- 页面与子视图过渡 ---- */
    '@media (prefers-reduced-motion:reduce){.page.on,.subv.on,.ui-toast,.ui-mask,.ui-fmsg{animation:none}.ui-tip{transition:none}}',
    '.ui-nomove .ui-toast,.ui-nomove .ui-fmsg{animation:none}'
  ].join('')

  function ensureCSS () {
    if (D.getElementById('uiStyle')) return
    var s = D.createElement('style')
    s.id = 'uiStyle'
    s.textContent = CSS
    D.head.appendChild(s)
  }
  ensureCSS()

  var IC = {
    ok: '<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3.4 8.4l3 3 6.2-6.6"/></svg>',
    err: '<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><circle cx="8" cy="8" r="5.6"/><path d="M8 5v3.7M8 10.9v.1"/></svg>',
    warn: '<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M8 2.9l6.2 10.6H1.8z"/><path d="M8 6.6v2.8M8 11.4v.1" stroke-linecap="round"/></svg>',
    info: '<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="8" cy="8" r="5.8"/><path d="M8 7.3v3.5M8 5.2v.1"/></svg>',
    x: '<svg viewBox="0 0 16 16" width="11" height="11" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M4.4 4.4l7.2 7.2M11.6 4.4l-7.2 7.2"/></svg>'
  }

  function esc (s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return c === '&' ? '&amp;' : c === '<' ? '&lt;' : c === '>' ? '&gt;' : '&quot;'
    })
  }
  function isFn (f) { return typeof f === 'function' }

  /* ---------------- Toast ---------------- */
  var toastBoxEl = null
  function toastBox () {
    if (toastBoxEl && toastBoxEl.isConnected) return toastBoxEl
    toastBoxEl = D.getElementById('uiToast')
    if (!toastBoxEl) {
      toastBoxEl = D.createElement('div')
      toastBoxEl.id = 'uiToast'
      toastBoxEl.className = 'ui-toastbox'
      D.body.appendChild(toastBoxEl)
    }
    return toastBoxEl
  }

  /* 新一条弹出、旧一条消失时，让还在的几条平滑挪位，而不是瞬间跳一格 */
  function grabTops (box, skip) {
    if (reduceMotion()) return []
    var out = []
    Array.prototype.forEach.call(box.children, function (c) {
      if (c !== skip) out.push([c, c.getBoundingClientRect().top])
    })
    return out
  }
  function playTops (list) {
    list.forEach(function (p) {
      var dy = p[1] - p[0].getBoundingClientRect().top
      if (Math.abs(dy) > 1) {
        p[0].animate([{ transform: 'translateY(' + dy + 'px)' }, { transform: 'none' }],
          { duration: 200, easing: E_UI })
      }
    })
  }

  function toast (msg, opt) {
    opt = opt || {}
    var type = opt.type || 'info'
    if (!IC[type]) type = 'info'
    var box = toastBox()
    var el = D.createElement('div')
    el.className = 'ui-toast ui-t-' + type
    el.innerHTML = '<i class="ui-ico">' + IC[type] + '</i><div class="ui-tbody"><div class="ui-tmsg"></div>'
      + (opt.detail ? '<div class="ui-tdet"></div>' : '')
      + '</div><button class="ui-x" title="关闭" aria-label="关闭">' + IC.x + '</button>'
    el.querySelector('.ui-tmsg').textContent = String(msg == null ? '' : msg)
    if (opt.detail) el.querySelector('.ui-tdet').textContent = String(opt.detail)
    var tops = grabTops(box)
    box.appendChild(el)
    playTops(tops)
    while (box.children.length > 3) box.removeChild(box.firstChild)

    var closed = false
    var total = opt.duration == null ? 2600 : opt.duration
    var left = total
    var timer = 0
    var t0 = 0
    function close () {
      if (closed) return
      closed = true
      if (timer) clearTimeout(timer)
      el.classList.add('ui-out')
      setTimeout(function () {
        if (!el.parentNode) return
        var tops = grabTops(box, el)
        el.remove()
        playTops(tops)
      }, 190)
    }
    function arm () {
      if (closed || left <= 0) return
      t0 = Date.now()
      timer = setTimeout(close, left)
    }
    function disarm () {
      if (!timer) return
      clearTimeout(timer); timer = 0
      left -= Date.now() - t0
    }
    el.addEventListener('mouseenter', disarm)
    el.addEventListener('mouseleave', arm)
    el.querySelector('.ui-x').addEventListener('click', close)
    if (opt.duration !== 0) arm()
    return {
      close: close,
      update: function (m, o) {
        o = o || {}
        el.querySelector('.ui-tmsg').textContent = String(m == null ? '' : m)
        var det = el.querySelector('.ui-tdet')
        if (o.detail != null) {
          if (!det) { det = D.createElement('div'); det.className = 'ui-tdet'; el.querySelector('.ui-tbody').appendChild(det) }
          det.textContent = String(o.detail)
        }
        closed = false
        left = o.duration == null ? total : o.duration
        if (timer) clearTimeout(timer)
        arm()
      }
    }
  }

  /* ---------------- Alert 通知条 ---------------- */
  var alertSeq = 0
  var alertMap = {}

  function alertHost () {
    var h = D.getElementById('uiAlerts')
    if (h) return h
    var main = D.querySelector('.app .main') || D.querySelector('.main')
    if (!main) return null
    h = D.createElement('div')
    h.id = 'uiAlerts'
    h.className = 'ui-alerts'
    main.insertBefore(h, main.firstChild)
    return h
  }

  function alert (opts) {
    if (typeof opts === 'string') opts = { text: opts }
    opts = opts || {}
    var type = opts.type || 'err'
    if (!IC[type]) type = 'err'
    var id = opts.id || ('a' + (++alertSeq))
    var host = alertHost()
    if (!host) { toast(opts.title || opts.text || '', { type: type }); return { close: function () {} } }
    if (alertMap[id]) alertMap[id].close()

    var el = D.createElement('div')
    el.className = 'ui-alert ui-a-' + type
    el.dataset.aid = id
    el.innerHTML = '<i class="ui-ico">' + IC[type] + '</i><div class="ui-abody"><div class="ui-atitle"></div><div class="ui-atext"></div></div><div class="ui-aacts"></div><button class="ui-x" title="关闭" aria-label="关闭">' + IC.x + '</button>'
    var titleEl = el.querySelector('.ui-atitle')
    titleEl.textContent = String(opts.title || '')
    if (!opts.title) titleEl.style.display = 'none'
    var textEl = el.querySelector('.ui-atext')
    textEl.textContent = String(opts.text || '')
    if (!opts.text) textEl.style.display = 'none'
    var acts = el.querySelector('.ui-aacts')
    ;(opts.actions || []).forEach(function (a) {
      if (!a) return
      var b = D.createElement('button')
      b.className = 'ui-abtn' + (a.primary ? ' primary' : '')
      b.textContent = a.label || '处理'
      b.addEventListener('click', function () {
        if (isFn(a.onClick)) a.onClick()
        if (a.keep !== true) close()
      })
      acts.appendChild(b)
    })
    if (!acts.children.length) acts.style.display = 'none'

    var closing = false
    function close () {
      if (closing) return
      closing = true
      if (alertMap[id]) delete alertMap[id]
      if (!el.parentNode) return
      if (reduceMotion()) { el.remove(); return }
      var h1 = el.offsetHeight
      el.style.overflow = 'hidden'
      var aout = el.animate([{ height: h1 + 'px', opacity: 1 }, { height: '0px', opacity: 0 }],
        { duration: 160, easing: E_OUT, fill: 'forwards' })
      aout.onfinish = function () { el.remove() }
    }
    el.querySelector('.ui-x').addEventListener('click', close)
    if (opts.dismissible === false) el.querySelector('.ui-x').style.display = 'none'
    host.appendChild(el)
    while (host.children.length > 3) host.removeChild(host.firstChild)
    if (!reduceMotion()) {
      var h0 = el.offsetHeight
      el.style.overflow = 'hidden'
      var ain = el.animate([{ height: '0px', opacity: 0 }, { height: h0 + 'px', opacity: 1 }],
        { duration: 240, easing: E_UI })
      ain.onfinish = function () { el.style.overflow = '' }
    }
    alertMap[id] = { id: id, close: close, el: el }
    return alertMap[id]
  }

  /* ---------------- Tooltip ---------------- */
  var tipEl = null
  var tipTimer = 0
  var tipTarget = null

  function tipNode () {
    if (!tipEl) {
      tipEl = D.createElement('div')
      tipEl.className = 'ui-tip'
      D.body.appendChild(tipEl)
    }
    return tipEl
  }
  function tipHide () {
    if (tipTimer) { clearTimeout(tipTimer); tipTimer = 0 }
    tipTarget = null
    if (tipEl) tipEl.classList.remove('on')
  }
  function tipShow (el) {
    var text = el.getAttribute('data-tip')
    if (!text) return
    var t = tipNode()
    t.textContent = text
    t.style.left = '0px'; t.style.top = '0px'
    t.classList.add('on')
    var r = el.getBoundingClientRect()
    var w = t.offsetWidth, h = t.offsetHeight
    var vw = window.innerWidth, vh = window.innerHeight
    var left = Math.round(r.left + r.width / 2 - w / 2)
    left = Math.max(8, Math.min(left, vw - w - 8))
    var top = Math.round(r.top - h - 8)
    if (top < 8) top = Math.round(r.bottom + 8)
    t.style.left = left + 'px'
    t.style.top = top + 'px'
  }
  D.addEventListener('pointerover', function (e) {
    var el = e.target && e.target.closest ? e.target.closest('[data-tip]') : null
    if (!el) { if (tipTarget && !el) tipHide(); return }
    if (el === tipTarget) return
    tipHide()
    tipTarget = el
    tipTimer = setTimeout(function () { if (tipTarget === el) tipShow(el) }, 360)
  }, true)
  D.addEventListener('pointerout', function (e) {
    if (!tipTarget) return
    var to = e.relatedTarget
    if (to && tipTarget.contains(to)) return
    if (e.target && tipTarget.contains(e.target)) tipHide()
  }, true)
  window.addEventListener('scroll', tipHide, true)

  /* ---------------- 气泡确认 ---------------- */
  var popState = null

  function popClose (val) {
    if (!popState) return
    var p = popState
    popState = null
    var pel = p.el
    if (pel.parentNode) {
      if (reduceMotion()) pel.remove()
      else {
        var aout = pel.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'scale(.975)' }],
          { duration: 130, easing: E_OUT, fill: 'forwards' })
        aout.onfinish = function () { pel.remove() }
      }
    }
    D.removeEventListener('keydown', p.onKey, true)
    D.removeEventListener('pointerdown', p.onOut, true)
    window.removeEventListener('resize', p.onRe)
    p.resolve(!!val)
  }

  function confirmUI (btn, opt) {
    opt = opt || {}
    return new Promise(function (resolve) {
      if (popState) popClose(false)
      if (!btn || !btn.getBoundingClientRect) { resolve(false); return }
      var danger = opt.tone === 'danger'
      var el = D.createElement('div')
      el.className = 'ui-pop' + (danger ? ' ui-danger' : '')
      el.innerHTML = '<div class="ui-parrow"></div><div class="ui-ptitle"></div><div class="ui-pmsg"></div>'
        + '<div class="ui-pbtns"><button class="btn ui-pcancel" type="button"></button>'
        + '<button class="btn primary ui-pok" type="button"></button></div>'
      el.querySelector('.ui-ptitle').textContent = String(opt.title || '确认操作')
      var msgEl = el.querySelector('.ui-pmsg')
      msgEl.textContent = String(opt.message || '')
      if (!opt.message) msgEl.style.display = 'none'
      var okB = el.querySelector('.ui-pok')
      var noB = el.querySelector('.ui-pcancel')
      okB.textContent = String(opt.okText || '确定')
      noB.textContent = String(opt.cancelText || '取消')
      D.body.appendChild(el)

      function place () {
        var r = btn.getBoundingClientRect()
        var w = el.offsetWidth, h = el.offsetHeight
        var vw = window.innerWidth, vh = window.innerHeight
        var left = Math.round(r.left + r.width / 2 - w / 2)
        left = Math.max(8, Math.min(left, vw - w - 8))
        var top = Math.round(r.bottom + 10)
        var up = false
        if (top + h > vh - 8) { top = Math.round(r.top - h - 10); up = true }
        if (top < 8) top = 8
        el.classList.toggle('ui-up', up)
        el.style.left = left + 'px'
        el.style.top = top + 'px'
        var cx = Math.round(r.left + r.width / 2 - left)
        el.querySelector('.ui-parrow').style.left = Math.max(14, Math.min(cx - 5, w - 24)) + 'px'
      }
      place()
      if (!reduceMotion()) {
        var upDir = el.classList.contains('ui-up')
        el.animate([
          { opacity: 0, transform: 'translateY(' + (upDir ? 7 : -7) + 'px) scale(.965)' },
          { opacity: 1, transform: 'none' }
        ], { duration: 200, easing: E_UI })
      }

      popState = {
        el: el,
        resolve: resolve,
        onKey: function (e) {
          if (e.key === 'Escape') { e.stopPropagation(); popClose(false) }
          else if (e.key === 'Enter' && D.activeElement === okB) { e.preventDefault(); popClose(true) }
        },
        onOut: function (e) {
          if (el.contains(e.target) || e.target === btn || btn.contains(e.target)) return
          popClose(false)
        },
        onRe: function () { popClose(false) }
      }
      D.addEventListener('keydown', popState.onKey, true)
      D.addEventListener('pointerdown', popState.onOut, true)
      window.addEventListener('resize', popState.onRe)
      setTimeout(function () { try { okB.focus({ preventScroll: true }) } catch (_) {} }, 30)
      okB.addEventListener('click', function () { popClose(true) })
      noB.addEventListener('click', function () { popClose(false) })
    })
  }

  /* ---------------- Modal ---------------- */
  var modalState = null

  function modal (opt) {
    opt = opt || {}
    return new Promise(function (resolve) {
      if (modalState) modalState.close(false)
      var tone = opt.tone === 'danger' ? 'danger' : 'normal'
      var mask = D.createElement('div')
      mask.className = 'ui-mask'
      var actions = Array.isArray(opt.actions) ? opt.actions : null
      var html = '<div class="ui-dlg ui-dlg-' + tone + '"><div class="ui-dhead"><i class="ui-ico">'
        + (tone === 'danger' ? IC.err : IC.info) + '</i><div class="ui-dtitle"></div></div>'
        + '<div class="ui-dbody"></div>'
        + '<div class="ui-dfoot">'
        + (actions ? '' : ((opt.cancelText === false ? '' : '<button class="btn ui-dcancel" type="button"></button>')
          + (opt.okText === false ? '' : '<button class="btn ' + (tone === 'danger' ? 'ui-danger' : 'primary') + ' ui-dok" type="button"></button>')))
        + '</div></div>'
      mask.innerHTML = html
      var dlg = mask.firstChild
      dlg.querySelector('.ui-dtitle').textContent = String(opt.title || '确认')
      var body = dlg.querySelector('.ui-dbody')
      if (opt.html) body.innerHTML = opt.html
      else if (opt.message) body.textContent = String(opt.message)
      if (Array.isArray(opt.list) && opt.list.length) {
        var box = D.createElement('div')
        box.className = 'ui-dlist'
        opt.list.forEach(function (row) {
          var r = D.createElement('div')
          r.className = 'ui-drow'
          var k = D.createElement('span'); k.textContent = String(row[0])
          var v = D.createElement('b'); v.textContent = String(row[1])
          r.appendChild(k); r.appendChild(v)
          box.appendChild(r)
        })
        body.appendChild(box)
      }
      var okB = dlg.querySelector('.ui-dok')
      if (okB) okB.textContent = String(opt.okText || '确定')
      if (actions) {
        var foot = dlg.querySelector('.ui-dfoot')
        actions.forEach(function (a) {
          var b = D.createElement('button')
          b.type = 'button'
          b.className = 'btn' + (a.tone === 'danger' ? ' ui-danger' : (a.tone === 'primary' ? ' primary' : ''))
          b.textContent = String(a.label || '确定')
          b.addEventListener('click', function () { close(a.value) })
          foot.appendChild(b)
        })
      }
      var noB = dlg.querySelector('.ui-dcancel')
      if (noB) {
        noB.textContent = String(opt.cancelText || '取消')
        noB.addEventListener('click', function () { close(false) })
      }
      if (okB) okB.addEventListener('click', function () {
        if (okB.disabled) return
        if (isFn(opt.onOk)) {
          var r
          try { r = opt.onOk() } catch (_) { return }
          if (r === false) return
          if (r && isFn(r.then)) {
            okB.disabled = true
            r.then(function (v) {
              okB.disabled = false
              if (v !== false) close(true)
            }, function () { okB.disabled = false })
            return
          }
        }
        close(true)
      })
      function onKey (e) {
        if (e.key === 'Escape') { e.stopPropagation(); close(false); return }
        if (e.key === 'Enter' && !e.isComposing) {
          var tg = e.target
          if (tg && /^(INPUT|SELECT)$/.test(tg.tagName) && okB) { e.preventDefault(); okB.click(); return }
        }
        if (e.key === 'Tab') {
          var f = dlg.querySelectorAll('button:not(:disabled),[href],input,select,textarea')
          if (!f.length) return
          var first = f[0], last = f[f.length - 1]
          if (e.shiftKey && D.activeElement === first) { e.preventDefault(); last.focus() }
          else if (!e.shiftKey && D.activeElement === last) { e.preventDefault(); first.focus() }
        }
      }
      function close (val) {
        if (!modalState) return
        modalState = null
        D.removeEventListener('keydown', onKey, true)
        mask.classList.remove('ui-in')
        mask.classList.add('ui-out')
        if (!reduceMotion()) {
          dlg.animate([
            { opacity: 1, transform: 'none' },
            { opacity: 0, transform: 'translateY(10px) scale(.975)' }
          ], { duration: 160, easing: E_OUT, fill: 'forwards' })
        }
        setTimeout(function () { if (mask.parentNode) mask.remove() }, 180)
        resolve(actions ? val : !!val)
      }
      D.body.appendChild(mask)
      if (!reduceMotion()) {
        dlg.animate([
          { opacity: 0, transform: 'translateY(14px) scale(.96)' },
          { opacity: 1, transform: 'none' }
        ], { duration: 280, easing: E_UI, fill: 'backwards' })
      }
      // 先以 opacity:0 落位，下一帧再淡入：避免插入瞬间整屏底色闪一下
      requestAnimationFrame(function () {
        requestAnimationFrame(function () { if (mask.parentNode) mask.classList.add('ui-in') })
      })
      modalState = { close: close }
      D.addEventListener('keydown', onKey, true)
      if (isFn(opt.onMount)) {
        try { opt.onMount({ el: dlg, body: body, close: close, ok: okB, cancel: noB }) } catch (_) {}
      }
      setTimeout(function () {
        try {
          var t = null
          if (opt.focus === 'cancel' && noB) t = noB
          else if (opt.focus === 'ok') t = okB
          else if (typeof opt.focus === 'string') t = dlg.querySelector(opt.focus)
          if (!t && actions && actions.length) t = dlg.querySelector('.ui-dfoot .btn')
          if (t || okB || noB) (t || okB || noB).focus({ preventScroll: true })
        } catch (_) {}
      }, 40)
    })
  }

  /* ---------------- 表单校验 ---------------- */
  function invalid (el, msg) {
    if (!el) return function () {}
    var isField = /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)
    var anchor = isField ? el : (el.closest('.row') || el.closest('.target') || el.closest('.fr') || el.closest('.fld') || el)
    el.classList.remove('ui-shake')
    void el.offsetWidth
    el.classList.add('ui-bad', 'ui-shake')
    var tip = el.__uiMsgEl
    if (!tip) {
      tip = D.createElement('div')
      tip.className = 'ui-fmsg'
      el.__uiMsgEl = tip
      if (anchor.parentNode) anchor.parentNode.insertBefore(tip, anchor.nextSibling)
    }
    tip.textContent = String(msg || '请检查这一项')
    function clear () {
      el.classList.remove('ui-bad', 'ui-shake')
      if (tip && tip.parentNode) tip.remove()
      el.__uiMsgEl = null
      el.removeEventListener('input', clear)
      el.removeEventListener('change', clear)
      el.removeEventListener('click', clear)
      if (clear.__t) clearTimeout(clear.__t)
    }
    function onInput () { clear() }
    el.addEventListener('input', onInput)
    el.addEventListener('change', onInput)
    el.addEventListener('click', onInput)
    clear.__t = setTimeout(clear, 8000)
    return clear
  }

  /* ---------------- 错误文案 ---------------- */
  function explain (err, fallback) {
    var s = ''
    if (err && typeof err === 'object') s = String(err.error || err.message || err.msg || '')
    else s = String(err == null ? '' : err)
    s = s.trim()
    var t = { title: '操作没有成功', text: s || fallback || '再试一次；还不行就去「设置 › 日志」导出诊断包发给我。' }
    if (/server_running|还在运行/i.test(s)) {
      t.title = '服务端还在运行'
      t.text = s || '先回启动页点「停止游戏」，等服务端停了再试一次。'
    } else if (/端口|占用|EADDRINUSE/i.test(s)) {
      t.title = '端口被别的程序占了'
      t.text = '去「设置 › 端口与代理」点「测试占用」，看是谁占着。'
    } else if (/超时|timeout|未响应/i.test(s)) {
      t.title = '等太久了'
      t.text = '先把游戏或服务端停掉，再重试一次。'
    } else if (/路径|找不到|不存在|ENOENT|not found/i.test(s)) {
      t.title = '文件没找到'
      t.text = '去「设置 › 常规」确认客户端路径，或者点「自动检测」。'
    } else if (/未启动|没启动|未运行|没有运行|没开|没起|not running|server down/i.test(s)) {
      t.title = '服务端没有运行'
      t.text = '回启动页点「启动游戏」，服务起来之后再试一次。'
    }
    return t
  }

  function fail (err, opt) {
    opt = opt || {}
    var e = explain(err, opt.fallback)
    return alert({
      id: opt.id || 'fail',
      type: 'err',
      title: opt.title || e.title,
      text: opt.text || e.text,
      actions: opt.actions
    })
  }

  function go (page) {
    var b = D.querySelector('#nav button[data-page="' + page + '"]')
    if (b) b.click()
  }

  /* ── 页面切换过渡：先收再开，逐项错峰（节奏参考 PCL2） ── */
  var E_IN = 'cubic-bezier(.5,.06,.7,.5)'
  /* 入场用单条连续曲线：前段快、末段柔，落到终点后过冲约 14% 再回弹。
     早先用「两段曲线」拼接，接缝处速度从近 0 突然跳到 4.6 倍，看起来就是顿一下 */
  var E_RISE = 'cubic-bezier(.34,1.7,.64,1)'
  var MOV = {
    out: 130, outY: -6,
    in: 520, inStep: 34, inMax: 6, inFrom: -18,
    subOut: 150, subIn: 480, subStep: 28, subMax: 5, subFrom: -10,
    sideIn: 620, sideStep: 55, sideMax: 12, sideFrom: -30
  }
  var animLists = new WeakMap()
  var pageSeq = 0
  var pageExit = null
  var subSeq = {}

  function reduceMotion () {
    if (window.__oslAnim === false) return true
    try { return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) } catch (e) { return false }
  }

  function stopAll (box) {
    var l = animLists.get(box)
    if (!l) return
    for (var i = 0; i < l.length; i++) { try { l[i].cancel() } catch (e) {} }
    animLists.delete(box)
  }

  function pick (box, max) {
    var out = []
    var kids = box.children
    for (var i = 0; i < kids.length && out.length < max; i++) {
      var k = kids[i]
      if (!k || k.nodeType !== 1 || k.hasAttribute('data-noanim')) continue
      if (k.classList.contains('spacer') || k.classList.contains('appfoot')) continue
      var cs = getComputedStyle(k)
      if (cs.display === 'none' || cs.visibility === 'hidden') continue
      if (k.getBoundingClientRect().height < 6) continue
      out.push(k)
    }
    return out
  }

  function rise (el, axis, from, dur, delay) {
    var a = axis === 'X' ? 'translate3d(' + from + 'px,0,0)' : 'translate3d(0,' + from + 'px,0)'
    /* 动画开始前先提升合成层、结束后收回，减少换页那一帧的光栅化卡顿 */
    el.__oslWa = (el.__oslWa || 0) + 1
    el.style.willChange = 'transform, opacity'
    var an = el.animate([
      { opacity: 0, transform: a },
      { opacity: 1, transform: 'translate3d(0,0,0)' }
    ], { duration: dur, delay: delay, fill: 'backwards', easing: E_RISE })
    function done () {
      el.__oslWa = Math.max(0, (el.__oslWa || 1) - 1)
      if (!el.__oslWa) el.style.willChange = ''
    }
    an.onfinish = done
    an.oncancel = done
    return an
  }

  function enterPage (page) {
    /* 账号/控制台/设置页的顶层子元素是 .subv 包装层，直接动它就只是整块淡入；
       这类页面改为动当前子页里的卡片，逐项错峰才看得出来 */
    var box = page
    var first = page.children[0]
    if (first && first.classList && first.classList.contains('subv')) {
      var act = page.querySelector('.subv.on')
      if (act) box = act
    }
    var kids = pick(box, MOV.inMax)
    var list = []
    for (var i = 0; i < kids.length; i++) list.push(rise(kids[i], 'Y', MOV.inFrom, MOV.in, i * MOV.inStep))
    animLists.set(page, list)
  }

  function enterSide (key) {
    var side = D.querySelector('.side[data-side="' + key + '"]')
    if (!side) return
    var kids = pick(side, MOV.sideMax)
    var list = []
    for (var i = 0; i < kids.length; i++) list.push(rise(kids[i], 'X', MOV.sideFrom, MOV.sideIn, i * MOV.sideStep))
    animLists.set(side, list)
  }

  function swapPage (cur, next) {
    if (cur) {
      stopAll(cur)
      try { cur.getAnimations({ subtree: true }).forEach(function (x) { x.cancel() }) } catch (e) {}
      cur.classList.remove('on')
      cur.style.pointerEvents = ''
    }
    stopAll(next)
    try { next.getAnimations({ subtree: true }).forEach(function (x) { x.cancel() }) } catch (e) {}
    next.classList.add('on')
    var key = next.dataset.page
    var sides = D.querySelectorAll('[data-side]')
    for (var j = 0; j < sides.length; j++) sides[j].classList.toggle('on', sides[j].dataset.side === key)
    for (var m = 0; m < sides.length; m++) stopAll(sides[m])
    var body = D.querySelector('.body')
    if (body) body.classList.toggle('wide', key === 'start')
    if (!reduceMotion()) { enterPage(next); enterSide(key) }
  }

  function pageTo (key) {
    var next = D.querySelector('.page[data-page="' + key + '"]')
    if (!next) return false
    var cur = D.querySelector('.page.on')
    if (cur === next) return true
    var seq = ++pageSeq
    if (pageExit) { try { pageExit.cancel() } catch (e) {} pageExit = null }
    if (cur) stopAll(cur)
    if (reduceMotion() || !cur || !cur.animate) { swapPage(cur, next); return true }
    var cs = getComputedStyle(cur)
    var fromO = parseFloat(cs.opacity)
    if (isNaN(fromO)) fromO = 1
    var a = cur.animate([
      { opacity: fromO, transform: 'translate3d(0,0,0)' },
      { opacity: 0, transform: 'translate3d(0,' + MOV.outY + 'px,0)' }
    ], { duration: MOV.out, easing: E_IN, fill: 'forwards' })
    pageExit = a
    cur.style.pointerEvents = 'none'
    a.finished.then(function () {
      cur.style.pointerEvents = ''
      if (seq !== pageSeq) return
      pageExit = null
      try { a.cancel() } catch (e) {}
      swapPage(cur, next)
    }, function () { cur.style.pointerEvents = '' })
    return true
  }

  function swapSub (cur, next) {
    if (cur) {
      stopAll(cur)
      try { cur.getAnimations().forEach(function (x) { x.cancel() }) } catch (e) {}
      cur.classList.remove('on')
    }
    next.classList.add('on')
    if (reduceMotion()) return
    var kids = pick(next, MOV.subMax)
    var list = []
    for (var i = 0; i < kids.length; i++) list.push(rise(kids[i], 'Y', MOV.subFrom, MOV.subIn, i * MOV.subStep))
    animLists.set(next, list)
  }

  function subvTo (pageKey, name) {
    var page = D.querySelector('.page[data-page="' + pageKey + '"]')
    if (!page) return false
    var next = page.querySelector('.subv[data-subv="' + name + '"]')
    if (!next) return false
    var cur = page.querySelector('.subv.on')
    if (cur === next) return true
    subSeq[pageKey] = (subSeq[pageKey] || 0) + 1
    var seq = subSeq[pageKey]
    if (reduceMotion() || !cur || !cur.animate) { swapSub(cur, next); return true }
    var a = cur.animate([{ opacity: 1 }, { opacity: 0 }], { duration: MOV.subOut, easing: E_IN, fill: 'forwards' })
    a.finished.then(function () {
      if (seq !== subSeq[pageKey]) return
      try { a.cancel() } catch (e) {}
      swapSub(cur, next)
    }, function () {})
    return true
  }

  window.UI = {
    toast: toast,
    alert: alert,
    confirm: confirmUI,
    modal: modal,
    tip: { hide: tipHide, show: tipShow },
    invalid: invalid,
    clearInvalid: function (el) {
      if (!el) return
      el.classList.remove('ui-bad', 'ui-shake')
      if (el.__uiMsgEl && el.__uiMsgEl.parentNode) el.__uiMsgEl.remove()
      el.__uiMsgEl = null
    },
    explain: explain,
    fail: fail,
    go: go,
    esc: esc,
    pageTo: pageTo,
    subvTo: subvTo
  }
  /* 兼容旧调用：window.toast('...') 与 window.__oslToast('...') */
  window.toast = toast
  window.__oslToast = toast
  window.__oslConfirm = function (btn, text, okText, onOk) {
    confirmUI(btn, { title: text, okText: okText, tone: 'danger' }).then(function (ok) {
      if (ok && isFn(onOk)) onOk()
    })
  }
  /* 减动效时给 <html> 挂 ui-nomove：index.html 里的按压/悬停位移规则据此关掉 */
  try {
    if (reduceMotion()) document.documentElement.classList.add('ui-nomove')
    else document.documentElement.classList.remove('ui-nomove')
  } catch (e) {}
})()
