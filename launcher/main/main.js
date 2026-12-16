// 必须在 require('electron') 之前把 cwd 挪出 exe 目录（Chromium 在本机对 cwd=自身目录会 0x80000003）
try {
  const _p0 = require('path')
  const _o0 = require('os')
  if (process.env.OSL_KEEPCWD !== '1') process.chdir(_o0.tmpdir())
} catch (e) {}

const path0 = require('path')
function logToFile(line) {
  try {
    let dir = path0.join(__dirname, '..', '..', '日志')
    if (app && app.isPackaged) {
      const pkg = path0.join(process.resourcesPath || '', '..', '..')
      if (fs.existsSync(path0.join(pkg, '存档')) || fs.existsSync(path0.join(pkg, '日志'))) {
        dir = path0.join(pkg, '日志')
      }
    }
    fs.mkdirSync(dir, { recursive: true })
    fs.appendFileSync(path0.join(dir, 'electron.log'), new Date().toISOString() + ' ' + line + '\n')
  } catch (e) {}
}
const { app, BrowserWindow, shell, ipcMain, dialog, Tray, Menu, nativeImage, screen } = require('electron')
const path = require('path')
const { pathToFileURL } = require('url')
const fs = require('fs')
const { spawn } = require('child_process')
const net = require('net')
const { checkUpdate } = require('./update')
const { prepareUpdate, applyPending, readPending, readResult, clearResult } = require('./updater')

// ---- 启动打点（打包后无控制台，靠临时文件定位崩溃点）----
const _os = require('os')
function _boot(tag) {
  try {
    const up = Math.round(process.uptime() * 1000)
    const fixed = process.env.OSL_BOOTLOG
    fs.appendFileSync(fixed || path.join(_os.tmpdir(), 'osl-boot.log'),
      new Date().toISOString() + ' ' + tag + ' t=' + Date.now() + ' up=' + up + 'ms pid=' + process.pid + '\n')
  } catch (e) {}
}
_boot('module')

const INDEX = path.join(__dirname, '..', 'render', 'index.html')
const SPLASH = path.join(__dirname, 'splash.html')
const BACKEND = path.join(__dirname, '..', 'backend', 'osl_backend.py')

const WIN_W = 980
const WIN_H = 620
let mainWin = null
let splashWin = null
let helpWin = null
let tray = null
let quitting = false
let closeAck = false
let splashShownAt = 0
const SPLASH_MIN_MS = 700

const isLocal = (u) =>
  u.startsWith('file://') || u.startsWith('devtools://') || u.startsWith('about:blank')

// ---- 后端（Python，stdio + NDJSON）----
let backend = null
let sock = null
let backendPort = 0
let seq = 0
const pending = new Map()
let backendLog = []

function backendPython() {
  if (process.env.OSL_PY) return process.env.OSL_PY
  // 开发态（源码目录）必须跑 backend/osl_backend.py，否则会用到旧的冻结 exe，
  // 新加的命令（items/give…）在里面不存在，界面就会「点了没反应」。
  if (!app.isPackaged) {
    return 'python'
  }
  // 打包后：resources/backend/osl-backend.exe
  const cands = [
    path.join(process.resourcesPath || '', 'backend', 'osl-backend.exe'),
    path.join(__dirname, '..', 'backend', 'osl-backend.exe')
  ]
  for (const c of cands) {
    try { if (c && fs.existsSync(c)) return c } catch (e) {}
  }
  return 'python'
}

function startBackend() {
  armConnGate()
  const py = backendPython()
  const isBackendExe = /osl-backend.*\.exe$/i.test(py)
  const args = isBackendExe ? ['--tcp'] : ['-u', BACKEND, '--tcp']
  console.log('BACKEND_PY ' + py)
  try {
    backend = spawn(py, args, {
      stdio: ['pipe', 'pipe', 'pipe'],   // stdin 必须保持打开：后端靠 stdin EOF 感知父进程退出
      windowsHide: true,
      cwd: process.env.TEMP || path.dirname(BACKEND),
      env: { ...process.env, PYTHONIOENCODING: 'utf-8', PYTHONUTF8: '1' }
    })
  } catch (e) {
    console.log('BACKEND_SPAWN_FAIL ' + e.message)
    return
  }
  console.log('BACKEND_START pid=' + backend.pid)
  backend.on('error', (e) => console.log('BACKEND_SPAWN_ERROR ' + e.message))

  let outBuf = ''
  backend.stdout.on('data', (d) => {
    outBuf += d.toString('utf8')
    let i
    while ((i = outBuf.indexOf('\n')) >= 0) {
      const line = outBuf.slice(0, i).trim()
      outBuf = outBuf.slice(i + 1)
      if (!line) continue
      try {
        const ev = JSON.parse(line)
        if (ev.event === 'listening') {
          backendPort = ev.port
          console.log('BACKEND_LISTEN ' + backendPort); logToFile('BACKEND_LISTEN ' + backendPort)
          connectBackend()
        } else if (ev.event) {
          if (mainWindow && !mainWindow.isDestroyed()) {
            mainWindow.webContents.send('osl:event', ev)
          }
        }
      } catch (e) {
        console.log('BACKEND_BAD_LINE ' + line.slice(0, 120))
      }
    }
  })
  backend.stderr.on('data', (d) => {
    const text = d.toString('utf8').trim()
    if (!text) return
    backendLog.push(text)
    if (backendLog.length > 200) backendLog.shift()
    console.log('BACKEND_ERR ' + text.slice(0, 200))
  })
  backend.on('exit', (code) => {
    console.log('BACKEND_EXIT ' + code)
    for (const done of pending.values()) done({ ok: false, error: 'backend exited (' + code + ')' })
    pending.clear()
    backend = null
  })
}

let connReady = null
let connResolve = null

function armConnGate() {
  if (connReady) return
  connReady = new Promise((r) => { connResolve = r })
  setTimeout(() => { if (connResolve) { connResolve(); connResolve = null } }, 3000)
}

function connectBackend() {
  if (sock) { try { sock.destroy() } catch (e) {} sock = null }
  sock = net.connect({ host: '127.0.0.1', port: backendPort }, () => {
    console.log('BACKEND_CONNECTED ' + backendPort)
    if (connResolve) { connResolve(); connResolve = null }
  })
  sock.setEncoding('utf8')
  let sBuf = ''
  sock.on('data', (d) => {
    sBuf += d
    let i
    while ((i = sBuf.indexOf('\n')) >= 0) {
      const line = sBuf.slice(0, i).trim()
      sBuf = sBuf.slice(i + 1)
      if (!line) continue
      try {
        const msg = JSON.parse(line)
        const done = pending.get(msg.id)
        if (done) { pending.delete(msg.id); done(msg) }
      } catch (e) {
        console.log('BACKEND_BAD_REPLY ' + line.slice(0, 120))
      }
    }
  })
  sock.on('error', (e) => console.log('BACKEND_SOCK_ERR ' + e.message))
  sock.on('close', () => console.log('BACKEND_SOCK_CLOSE'))
}

async function callBackend(cmd, meta) {
  if ((!sock || !sock.writable) && connReady) {
    await Promise.race([connReady, new Promise((r) => setTimeout(r, 3000))])
  }
  if (!sock || !sock.writable) return { ok: false, error: 'backend not connected' }
  const id = ++seq
  return new Promise((resolve) => {
    pending.set(id, resolve)
    sock.write(JSON.stringify({ id, cmd, args: meta || {} }) + '\n')
    const LONG_MS = { start_all: 240000, stop_all: 150000, server_start: 120000, mitm_start: 60000, game_start: 90000, cert_ensure: 60000,
      account_export: 60000, account_pack_info: 30000, account_import: 90000 }
    setTimeout(() => {
      if (pending.has(id)) {
        pending.delete(id)
        resolve({ ok: false, error: 'timeout: ' + cmd })
      }
    }, LONG_MS[cmd] || 15000)
  })
}

function stopBackend() {
  if (!backend) return
  const pid = backend.pid
  const proc = backend
  backend = null
  try { proc.stdin.end() } catch (e) {}
  try { proc.kill() } catch (e) {}
  if (pid) {
    try {
      require('child_process').spawnSync('taskkill', ['/PID', String(pid), '/T', '/F'], { windowsHide: true })
      console.log('BACKEND_KILLTREE ' + pid)
    } catch (e) {
      console.log('BACKEND_KILLTREE_ERR ' + e.message)
    }
  }
}

function createSplash() {
  splashWin = new BrowserWindow({
    width: 280, height: 200, frame: false, resizable: false,
    alwaysOnTop: true, skipTaskbar: true, show: false,
    backgroundColor: '#f6f9fc',
    webPreferences: { sandbox: false }
  })
  splashWin.loadFile(SPLASH)
  splashWin.once('ready-to-show', () => {
    splashShownAt = Date.now()
    if (splashWin) splashWin.show()
    _boot('splash-shown')
  })
}

function showMain () {
  if (!mainWin || mainWin.isDestroyed()) return
  if (mainWin.isMinimized()) mainWin.restore()
  mainWin.show()
  mainWin.focus()
}

function trayIconPath () {
  if (!app.isPackaged) return path.join(__dirname, '..', 'assets', 'tray.png')
  return path.join(process.resourcesPath, 'tray.png')
}

function createTray () {
  if (tray) return
  try {
    let img = nativeImage.createFromPath(trayIconPath())
    if (img.isEmpty()) img = nativeImage.createFromPath(path.join(__dirname, '..', 'build', 'icon.ico'))
    tray = new Tray(img)
    tray.setToolTip('OSL · 开放空间')
    tray.setContextMenu(Menu.buildFromTemplate([
      { label: '显示主界面', click: () => showMain() },
      { type: 'separator' },
      { label: '退出', click: () => requestQuit('tray') }
    ]))
    tray.on('click', () => showMain())
    tray.on('double-click', () => showMain())
  } catch (e) {
    console.log('TRAY_ERR ' + e.message)
    tray = null
  }
}

// 让渲染进程决定怎么退：它要查服务端/代理状态，必要时先停服
function requestQuit (source) {
  if (!mainWin || mainWin.isDestroyed()) { quitting = true; app.quit(); return }
  showMain()
  closeAck = false
  console.log('CLOSE_REQ ' + (source || 'x'))
  try { mainWin.webContents.send('osl:close-req', source || 'x') } catch (e) {}
  setTimeout(() => {
    if (closeAck) return
    // 渲染进程没接住（崩了/还在加载）就别把窗口卡死
    quitting = true
    app.quit()
  }, 1500)
}

function createMain() {
  mainWin = new BrowserWindow({
    width: WIN_W, height: WIN_H, minWidth: WIN_W, minHeight: WIN_H,
    resizable: false, maximizable: false, fullscreenable: false,
    transparent: !process.env.OSL_OPAQUE, backgroundColor: '#00000000',
    frame: false, show: false, hasShadow: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
      backgroundThrottling: false,
      paintWhenInitiallyHidden: false,
      spellcheck: false
    }
  })

  mainWin.webContents.on('console-message', (_e, level, message) => {
    console.log('RENDERER ' + message); logToFile('RENDERER ' + message)
  })
  mainWin.loadFile(INDEX)

  // 点 X 不再直接退：交给渲染进程查一下服务端/代理，必要时先停服
  mainWin.on('close', (e) => {
    if (quitting) return
    e.preventDefault()
    requestQuit('x')
  })

  _boot('win-created')
  mainWin.once('ready-to-show', () => {
    _boot('ready-to-show')
    const wait = splashShownAt ? Math.max(0, SPLASH_MIN_MS - (Date.now() - splashShownAt)) : 0
    const reveal = () => {
      if (splashWin) { splashWin.destroy(); splashWin = null }
      mainWin.show()
      _boot('main-shown')
    }
    if (wait > 0) setTimeout(reveal, wait)
    else reveal()
    console.log('SPLASH_WAIT ' + wait)
    if (PROBE) {
      setTimeout(async () => {
        try {
          const dbg = await mainWin.webContents.executeJavaScript('JSON.stringify({osl: !!window.osl, pyweb: !!window.pywebview, err: window.__oslErr || null})')
          console.log('PROBE_API ' + dbg)
          if (PROBE_JS_FILE) {
            try {
              const js = fs.readFileSync(PROBE_JS_FILE, 'utf8')
              const out = await mainWin.webContents.executeJavaScript(js, true)
              console.log('PROBE_JS ' + JSON.stringify(out))
            } catch (e) { console.log('PROBE_JS_ERR ' + String(e)) }
          }
          const st = await mainWin.webContents.executeJavaScript('window.osl.call("status")')
          console.log('PROBE_STATUS ' + JSON.stringify(st))
          const mt = await mainWin.webContents.executeJavaScript('window.osl.call("meta")')
          console.log('PROBE_META ' + JSON.stringify(mt))
          const lg = await mainWin.webContents.executeJavaScript('window.osl.call("logs")')
          console.log('PROBE_LOGS ' + JSON.stringify(lg).slice(0, 1200))
          const css = await mainWin.webContents.executeJavaScript(`(() => {
            const b = getComputedStyle(document.body), a = getComputedStyle(document.querySelector('.app'))
            const r = document.querySelector('.app').getBoundingClientRect()
            return { bodyBg: b.backgroundColor, pad: b.padding, appBg: a.backgroundColor,
                     radius: a.borderRadius, w: Math.round(r.width), h: Math.round(r.height),
                     x: Math.round(r.x), y: Math.round(r.y) }
          })()`)
          console.log('PROBE_CSS ' + JSON.stringify(css))
          console.log('PROBE_WINBG ' + mainWin.getBackgroundColor() + ' resizable=' + mainWin.isResizable() + ' maximizable=' + mainWin.isMaximizable())
          if (PROBE_PAGE) {
            const info = await mainWin.webContents.executeJavaScript(`(async () => {
              const b = document.querySelector('#nav button[data-page="${PROBE_PAGE}"]')
              if (!b) return { ok: false, reason: 'no-nav' }
              b.click()
              await new Promise(r => setTimeout(r, 420))
              const on = document.querySelector('.page.on')
              const side = document.querySelector('.side.on')
              return { ok: true, page: on && on.dataset.page, side: side && side.dataset.side,
                       wide: document.querySelector('.body').classList.contains('wide') }
            })()`)
            console.log('PROBE_PAGE ' + JSON.stringify(info))
          }
          const img = await mainWin.webContents.capturePage()
          const out = PROBE_OUT || path.join(__dirname, '..', 'probe.png')
          fs.writeFileSync(out, img.toPNG())
          console.log('PROBE_SAVED ' + out)
          try { console.log('PROBE_TITLE ' + String(mainWin.getTitle())) } catch (e) {}
        } catch (e) {
          console.log('PROBE_FAIL ' + e.message)
        }
        app.quit()
      }, PROBE_DELAY)
    }
  })

  const wc = mainWin.webContents
  wc.setWindowOpenHandler(({ url }) => {
    if (!isLocal(url)) shell.openExternal(url)
    return { action: 'deny' }
  })
  wc.on('will-navigate', (e, url) => {
    if (!isLocal(url)) { e.preventDefault(); shell.openExternal(url) }
  })
  mainWin.on('closed', () => { mainWin = null })
}

// ---- probe: 无桌面交互地截主窗，落盘后退出（验收用）----
const PROBE = process.argv.includes('--probe')
const PROBE_OUT = (() => {
  const i = process.argv.indexOf('--probe-out')
  return i > -1 ? process.argv[i + 1] : null
})()
const PROBE_PAGE = (() => {
  const i = process.argv.indexOf('--probe-page')
  return i > -1 ? process.argv[i + 1] : null
})()
const PROBE_JS_FILE = (() => {
  const i = process.argv.indexOf('--probe-js-file')
  return i > -1 ? process.argv[i + 1] : null
})()
const PROBE_DELAY = (() => {
  const i = process.argv.indexOf('--probe-delay')
  return i > -1 ? Number(process.argv[i + 1]) || 1500 : 1500
})()

ipcMain.handle('osl:probe-ready', () => true)

ipcMain.on('osl:close-ack', () => { closeAck = true })
ipcMain.handle('osl:hide', () => { console.log('WIN_HIDE'); if (mainWin && !mainWin.isDestroyed()) mainWin.hide() })
ipcMain.handle('osl:quit', () => { quitting = true; app.quit() })

ipcMain.handle('osl:win', (e, action) => {
  const w = BrowserWindow.fromWebContents(e.sender)
  if (!w) return
  if (action === 'min') w.minimize()
  else if (action === 'max') w.isMaximized() ? w.unmaximize() : w.maximize()
  else if (action === 'close') w.close()
})

// 检查更新：只读 version.json，不下载、不替换。地址可写进 package.json 的 osl.updateUrls，
// 测试时用 OSL_UPDATE_URL / OSL_UPDATE_URLS 覆盖；留空就明确告诉界面「更新源还没配置」。
let updateCfg = {}
try { updateCfg = require('../package.json').osl || {} } catch (e) {}
function splitUpdateUrls (v) {
  if (Array.isArray(v)) return v.map((x) => String(x || '').trim()).filter(Boolean)
  return String(v || '').split(/[\r\n,]+/).map((x) => x.trim()).filter(Boolean)
}
const UPDATE_URLS = splitUpdateUrls(
  process.env.OSL_UPDATE_URLS || process.env.OSL_UPDATE_URL ||
  (updateCfg.updateUrls != null ? updateCfg.updateUrls : updateCfg.updateUrl)
)
ipcMain.handle('osl:checkUpdate', async () => {
  const current = app.getVersion()
  if (!UPDATE_URLS.length) return { ok: false, code: 'no_source', current, error: '还没有配置更新源' }
  try {
    return await checkUpdate({
      urls: UPDATE_URLS,
      currentVersion: current,
      electronVersion: process.versions.electron,
      timeoutMs: 8000
    })
  } catch (err) {
    return { ok: false, code: 'check_failed', current, error: String((err && err.message) || err) }
  }
})

// 全自动更新：下载、校验、解压到 日志/更新缓存，退出后由 OSLUpdater.exe 替换。
function updateRoot () {
  return app.isPackaged
    ? path.resolve(process.resourcesPath || '', '..', '..')
    : path.resolve(__dirname, '..')
}

function validPack (p) {
  if (!p || typeof p !== 'object') return '更新包信息不完整'
  const list = Array.isArray(p.urls) && p.urls.length ? p.urls : (p.url ? [p.url] : [])
  if (!list.length) return '更新包地址缺失'
  for (const u of list) {
    if (!/^https?:\/\//i.test(String(u || '').trim())) return '更新包地址不是 http(s) 链接'
  }
  if (p.url && !/^https?:\/\//i.test(String(p.url).trim())) return '更新包地址不是 http(s) 链接'
  if (!(Number(p.size) > 0)) return '更新包大小不正确'
  if (!/^[0-9a-f]{64}$/i.test(String(p.sha256 || ''))) return '更新包 SHA256 不正确'
  return ''
}

ipcMain.handle('osl:downloadUpdate', async (e, args) => {
  args = args || {}
  const pack = args.pack
  const bad = validPack(pack)
  if (bad) return { ok: false, error: bad }
  const latest = String(args.latest || '').replace(/^v/i, '')
  if (!/^\d+\.\d+(?:\.\d+)?$/.test(latest)) return { ok: false, error: '版本号不正确' }
  const kind = args.kind === 'patch' ? 'patch' : 'full'
  const sender = e.sender
  const send = (p) => { try { if (!sender.isDestroyed()) sender.send('osl:updateProgress', p) } catch (_) {} }
  send({ phase: 'download', received: 0, total: Number(pack.size) || 0, percent: 0 })
  try {
    const r = await prepareUpdate({
      root: updateRoot(),
      pack,
      kind,
      latest,
      onProgress: (p) => send(Object.assign({ phase: 'download' }, p)),
      onPhase: (p) => send(p)
    })
    send({ phase: 'ready', latest, kind })
    return { ok: true, latest, kind, stage: r.stage }
  } catch (err) {
    const msg = String((err && err.message) || err)
    console.error('[update] download failed:', err && (err.stack || err))
    send({ phase: 'error', error: msg })
    return { ok: false, error: msg }
  }
})

ipcMain.handle('osl:updatePending', () => {
  const d = readPending(updateRoot())
  return { ok: true, pending: !!d, latest: d ? d.latest : '', kind: d ? d.kind : '' }
})

ipcMain.handle('osl:updateResult', () => readResult(updateRoot()))

ipcMain.handle('osl:clearUpdateResult', () => {
  clearResult(updateRoot())
  return { ok: true }
})

ipcMain.handle('osl:applyUpdate', async (e, args) => {
  args = args || {}
  const d = readPending(updateRoot())
  if (!d) return { ok: false, error: '没有待安装的更新' }
  try {
    const st = await callBackend('status')
    const s = (st && st.data) || {}
    if (s.server || s.game || s.proxy) return { ok: false, error: '服务端 / 游戏 / 代理还在运行，先停止游戏再安装更新' }
  } catch (_) {}
  const restart = !!args.restart
  const restartExe = path.join(updateRoot(), 'OpenSpace Launcher 开放空间.exe')
  const r = await applyPending({ root: updateRoot(), restart, restartExe, waitPid: process.pid, fromVersion: app.getVersion() })
  if (!r || !r.ok) return { ok: false, error: (r && r.error) || '更新器没有启动' }
  quitting = true
  setTimeout(() => { try { app.quit() } catch (_) {} }, 350)
  return { ok: true, pid: r.pid || 0 }
})

// 选客户端 launcher.exe：渲染进程的 <input type=file> 在 Electron 32+ 拿不到真实路径
// （File.path 已被移除），所以统一走主进程原生对话框。
ipcMain.handle('osl:pickExe', async (e) => {
  const w = BrowserWindow.fromWebContents(e.sender)
  const r = await dialog.showOpenDialog(w || mainWin, {
    title: '选客户端启动程序',
    properties: ['openFile'],
    filters: [{ name: '启动程序', extensions: ['exe'] }]
  })
  if (r.canceled || !r.filePaths || !r.filePaths.length) return ''
  return r.filePaths[0]
})

// 账号存档选择：导入用的 zip。返回空字符串表示用户取消。
ipcMain.handle('osl:pickZip', async (e, kind) => {
  const w = BrowserWindow.fromWebContents(e.sender)
  const isSave = kind === 'save'
  const r = await dialog.showOpenDialog(w || mainWin, {
    title: isSave ? '选整份存档备份' : '选账号存档',
    properties: ['openFile'],
    filters: [isSave ? { name: '整份存档备份', extensions: ['zip'] } : { name: '账号存档', extensions: ['zip'] }]
  })
  if (r.canceled || !r.filePaths || !r.filePaths.length) return ''
  return r.filePaths[0]
})

// 帮助页：本地 docs/<章节>.html，默认用启动器内的独立窗口打开。
// 以后要挂公网时，设置 OSL_HELP_WEB=https://... 就会改走系统浏览器；
// 不设置则完全离线，不依赖系统 .html 关联（有些机器关联到已停用的 IE）。
const HELP_PAGES = new Set(['start', 'garden', 'pool', 'items', 'trouble'])
const HELP_TITLES = { start: '使用说明', garden: '家园主题', pool: '卡池时间', items: '道具列表', trouble: '常见问题' }
ipcMain.handle('osl:openHelp', async (e, anchor) => {
  const key = HELP_PAGES.has(anchor) ? anchor : 'start'
  const file = key + '.html'
  const webBase = String(process.env.OSL_HELP_WEB || '').replace(/\/+$/, '')
  if (webBase) {
    if (!/^https?:\/\//i.test(webBase)) return { ok: false, error: 'OSL_HELP_WEB 必须是 http(s) 地址' }
    const webUrl = webBase + '/' + file
    if (process.env.OSL_HELP_DRYRUN === '1') return { ok: true, url: webUrl, mode: 'web', opened: false }
    try { await shell.openExternal(webUrl); return { ok: true, url: webUrl, mode: 'web', opened: true } }
    catch (err) { return { ok: false, error: String((err && err.message) || err) } }
  }
  const p = app.isPackaged
    ? path.join(process.resourcesPath || '', 'docs', file)
    : path.join(__dirname, '..', 'docs', file)
  if (!fs.existsSync(p)) return { ok: false, error: '帮助页没找到：' + p }
  const url = pathToFileURL(p).href
  if (process.env.OSL_HELP_DRYRUN === '1') return { ok: true, path: p, url, mode: 'window', opened: false }

  if (!helpWin || helpWin.isDestroyed()) {
    const area = screen.getPrimaryDisplay().workAreaSize
    helpWin = new BrowserWindow({
      width: Math.min(1280, Math.max(980, area.width - 120)),
      height: Math.min(860, Math.max(640, area.height - 120)),
      minWidth: 900,
      minHeight: 600,
      parent: mainWin || undefined,
      show: false,
      center: true,
      autoHideMenuBar: true,
      backgroundColor: '#f3efe6',
      title: 'OSL 帮助 · ' + (HELP_TITLES[key] || ''),
      webPreferences: {
        nodeIntegration: false,
        contextIsolation: true,
        sandbox: true,
        spellcheck: false
      }
    })
    helpWin.setMenu(null)
    helpWin.webContents.setWindowOpenHandler(() => ({ action: 'deny' }))
    helpWin.webContents.on('will-navigate', (ev, target) => {
      if (!String(target).startsWith('file://')) ev.preventDefault()
    })
    helpWin.webContents.on('before-input-event', (ev, input) => {
      if (input.type !== 'keyDown') return
      if (input.key === 'Escape') { ev.preventDefault(); helpWin.close() }
      if ((input.control || input.meta) && String(input.key).toLowerCase() === 'p') {
        ev.preventDefault()
        helpWin.webContents.print({ silent: false, printBackground: true })
      }
    })
    helpWin.on('closed', () => { helpWin = null })
  }

  try {
    await helpWin.loadFile(p)
    helpWin.show()
    helpWin.focus()
    return { ok: true, path: p, url, mode: 'window', opened: true }
  } catch (err) {
    if (helpWin && !helpWin.isDestroyed()) helpWin.destroy()
    helpWin = null
    return { ok: false, error: '帮助页加载失败：' + String((err && err.message) || err) }
  }
})

ipcMain.handle('osl:moveBy', (e, dx, dy) => {
  const w = BrowserWindow.fromWebContents(e.sender)
  if (!w) return
  const b = w.getBounds()
  // 不能用 setPosition：Windows 非 100% 缩放（如这台 175%）下它会把窗口尺寸按缩放比放大，
  // 拖得越久窗口越大（Electron #9477）。setBounds 每次显式带上宽高，尺寸钉死。
  w.setBounds({
    x: Math.round(b.x + (dx || 0)),
    y: Math.round(b.y + (dy || 0)),
    width: WIN_W,
    height: WIN_H
  })
})

ipcMain.handle('osl:call', async (e, cmd, args) => {
  if (cmd === 'ping') return { ok: true, data: { pong: Date.now() } }
  if (cmd === 'logs') return { ok: true, data: { lines: backendLog.slice(-50) } }
  return callBackend(cmd, args)
})

// 状态卡：主进程每 2 秒查一次后端再推给渲染进程，渲染进程不再自己轮询
let statusTimer = null
function startStatusPush () {
  if (statusTimer) return
  statusTimer = setInterval(async () => {
    if (!connReady || !sock || !sock.writable) return
    if (!mainWin || mainWin.isDestroyed() || mainWin.isMinimized()) return
    try {
      const r = await callBackend('status')
      if (r && r.ok && mainWin && !mainWin.isDestroyed()) mainWin.webContents.send('osl:status', r)
    } catch (e) {}
  }, 2000)
}

const gotLock = process.env.OSL_NOLOCK ? true : app.requestSingleInstanceLock()
if (!gotLock) {
  app.quit()
} else {
  app.on('second-instance', () => {
    if (mainWin) {
      if (mainWin.isMinimized()) mainWin.restore()
      mainWin.show()
      _boot('main-shown')
      mainWin.focus()
    }
  })
  _boot('before-whenReady')
app.whenReady().then(() => {
  _boot('ready')
    startBackend()
    createSplash()
    createMain()
    createTray()
    startStatusPush()
    app.on('activate', () => {
      if (BrowserWindow.getAllWindows().length === 0) createMain()
    })
  })
  app.on('before-quit', () => { quitting = true; stopBackend() })
  app.on('will-quit', () => stopBackend())
  process.on('exit', () => stopBackend())
  for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(sig, () => { stopBackend(); process.exit(0) })
  app.on('window-all-closed', () => { stopBackend(); app.quit() })
}
