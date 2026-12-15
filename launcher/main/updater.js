// 更新包下载、校验、解压和退出后替换。替换由独立的 GUI 更新器 exe 完成，
// 避免 Windows 锁住正在运行的 OSL.exe / app.asar，也避免弹出控制台窗口。
const fs = require('fs')
const path = require('path')
const { spawn } = require('child_process')
const { downloadFile } = require('./update')
const { extractZip } = require('./zip')

const CACHE_PARTS = ['日志', '更新缓存']

function cacheDir (root) { return path.join(root, ...CACHE_PARTS) }
function pendingPath (root) { return path.join(cacheDir(root), 'pending.json') }
function resultPath (root) { return path.join(cacheDir(root), 'update-result.json') }

function readPending (root) {
  try {
    const p = pendingPath(root)
    if (!fs.existsSync(p)) return null
    const d = JSON.parse(fs.readFileSync(p, 'utf8'))
    if (!d || d.schema !== 1 || !d.stage || !fs.existsSync(d.stage)) return null
    return d
  } catch (e) { return null }
}

function readResult (root) {
  try {
    const p = resultPath(root)
    if (!fs.existsSync(p)) return { ok: true, has: false }
    const d = JSON.parse(fs.readFileSync(p, 'utf8'))
    if (!d || d.schema !== 1 || !d.to) return { ok: true, has: false }
    let notes = ''
    let changelog = String(d.changelog || '')
    if (!changelog) changelog = path.join(root, '更新日志-' + String(d.to) + '.txt')
    if (!fs.existsSync(changelog)) {
      const alt = path.join(root, '日志', '旧更新日志', '更新日志-' + String(d.to) + '.txt')
      if (fs.existsSync(alt)) changelog = alt
    }
    try {
      if (fs.existsSync(changelog)) notes = fs.readFileSync(changelog, 'utf8').slice(0, 12000)
    } catch (_) {}
    return {
      ok: true,
      has: true,
      from: String(d.from || ''),
      to: String(d.to),
      kind: String(d.kind || ''),
      at: String(d.at || ''),
      changelog,
      notes
    }
  } catch (e) {
    return { ok: false, has: false, error: String(e.message || e) }
  }
}

function clearResult (root) {
  try { fs.unlinkSync(resultPath(root)) } catch (_) {}
}

function writePending (root, d) {
  const dir = cacheDir(root)
  fs.mkdirSync(dir, { recursive: true })
  const p = pendingPath(root)
  const tmp = p + '.tmp'
  fs.writeFileSync(tmp, JSON.stringify(d, null, 2), 'utf8')
  fs.renameSync(tmp, p)
  return p
}

// 安装包里的更新器在 OSL/resources/updater；开发态在 tools。
function helperPath () {
  const list = []
  if (process.resourcesPath) list.push(path.join(process.resourcesPath, 'updater', 'OSLUpdater.exe'))
  list.push(path.join(__dirname, '..', 'tools', 'OSLUpdater.exe'))
  for (const p of list) {
    try { if (fs.existsSync(p)) return p } catch (_) {}
  }
  return ''
}

function writeJob (root, d, opts) {
  const dir = cacheDir(root)
  fs.mkdirSync(dir, { recursive: true })
  const p = path.join(dir, 'update-job.txt')
  const lines = [
    String(root),
    String(d.stage),
    pendingPath(root),
    path.join(root, '日志', '更新日志.txt'),
    String(opts.waitPid || 0),
    opts.restart ? '1' : '0',
    String(opts.restartExe || ''),
    String(opts.fromVersion || ''),
    resultPath(root),
    String(d.latest || ''),
    String(d.kind || '')
  ]
  fs.writeFileSync(p, lines.join('\r\n'), 'utf8')
  return p
}

async function prepareUpdate (opts) {
  const root = opts.root
  const pack = opts.pack
  const kind = opts.kind === 'patch' ? 'patch' : 'full'
  const latest = String(opts.latest || '')
  if (!root || !pack) throw new Error('缺少更新信息')
  const dir = cacheDir(root)
  fs.mkdirSync(dir, { recursive: true })
  const zip = path.join(dir, 'OSL-' + latest + '-' + kind + '.zip')
  const stage = path.join(dir, 'stage-' + latest + '-' + Date.now())
  fs.rmSync(stage, { recursive: true, force: true })
  try {
    await downloadFile(pack.urls && pack.urls.length ? pack.urls : pack.url, zip, {
      size: pack.size,
      sha256: pack.sha256,
      timeoutMs: 30000,
      onProgress: opts.onProgress
    })
    if (opts.onPhase) opts.onPhase({ phase: 'verify' })
    await extractZip(zip, stage, null, (done, total) => {
      if (opts.onPhase) opts.onPhase({ phase: 'extract', done, total })
    })
    const osl = path.join(stage, 'OSL')
    if (!fs.existsSync(osl) || !fs.statSync(osl).isDirectory()) throw new Error('更新包里没有 OSL 目录')
    const d = { schema: 1, stage, kind, latest, root, createdAt: new Date().toISOString() }
    writePending(root, d)
    try { fs.unlinkSync(zip) } catch (e) {}
    return { ok: true, stage, pending: d }
  } catch (e) {
    console.error('[update] prepare failed:', e && (e.stack || e.message || e))
    try { fs.unlinkSync(zip) } catch (_) {}
    try { fs.rmSync(stage, { recursive: true, force: true }) } catch (_) {}
    throw e
  }
}

function applyPending (opts) {
  const root = opts.root
  const d = readPending(root)
  if (!d) return { ok: false, error: '没有待安装的更新' }
  const helper = helperPath()
  if (!helper) return { ok: false, error: '更新器文件缺失，重新解压一次' }
  let runHelper = ''
  try {
    // 从缓存目录的副本运行，避免更新包里新版更新器覆盖正在运行的自己。
    runHelper = path.join(cacheDir(root), 'OSLUpdater.exe')
    fs.mkdirSync(cacheDir(root), { recursive: true })
    fs.copyFileSync(helper, runHelper)
    const job = writeJob(root, d, opts)
    return new Promise((resolve) => {
      let child
      let settled = false
      const done = (v) => { if (!settled) { settled = true; resolve(v) } }
      try {
        // --launch 通过 WMI 创建真正执行替换的第二个进程：普通 detached 子进程
        // 会随启动器所在 Job 一起被结束。更新器是 winexe，不会再弹控制台窗口。
        child = spawn(runHelper, ['--launch', job], { stdio: 'ignore', windowsHide: true })
      } catch (e) { return done({ ok: false, error: String(e.message || e) }) }
      child.on('error', (e) => {
        try { fs.appendFileSync(path.join(root, '日志', '更新日志.txt'), new Date().toISOString() + ' spawn failed ' + e.message + '\n') } catch (_) {}
        done({ ok: false, error: '更新器启动失败：' + e.message })
      })
      child.on('exit', (code) => {
        if (code === 0) done({ ok: true, pid: 0, helper: runHelper, job })
        else done({ ok: false, error: '更新器启动失败（退出码 ' + code + '）' })
      })
    })
  } catch (e) {
    return { ok: false, error: '更新器启动失败：' + String(e.message || e) }
  }
}

module.exports = { prepareUpdate, applyPending, readPending, readResult, clearResult, cacheDir, pendingPath, helperPath }
