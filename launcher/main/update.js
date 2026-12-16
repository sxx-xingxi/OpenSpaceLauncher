// 检查更新：只读 version.json，不下载、不替换文件。
// 支持 https/http 和本地 file://（本地 file 只用于开发测试）。
const fs = require('fs')
const path = require('path')
const http = require('http')
const https = require('https')
const crypto = require('crypto')
const { fileURLToPath } = require('url')

const MAX_JSON = 512 * 1024
const MAX_REDIRECTS = 3

function parseVersion (v) {
  if (typeof v !== 'string') return null
  const m = v.trim().match(/^v?(\d+)\.(\d+)(?:\.(\d+))?(?:[-+].*)?$/i)
  if (!m) return null
  return [Number(m[1]), Number(m[2]), Number(m[3] || 0)]
}

function compareVersions (a, b) {
  const x = parseVersion(a)
  const y = parseVersion(b)
  if (!x || !y) return 0
  for (let i = 0; i < 3; i++) {
    if (x[i] !== y[i]) return x[i] > y[i] ? 1 : -1
  }
  return 0
}

function assertUrl (u, label, allowFile) {
  const s = typeof u === 'string' ? u.trim() : ''
  const re = allowFile === false ? /^https?:\/\//i : /^(https?|file):\/\//i
  if (!re.test(s)) {
    throw new Error(label + '地址不是 http(s) 链接')
  }
  return s
}

function normalizeUrls (raw, label, allowFile) {
  const arr = Array.isArray(raw) ? raw : [raw]
  const out = []
  for (const item of arr) {
    if (typeof item !== 'string' || !item.trim()) continue
    const u = assertUrl(item, label, allowFile)
    if (out.indexOf(u) < 0) out.push(u)
  }
  if (!out.length) throw new Error(label + '地址缺失')
  return out
}

function readBody (res, timeoutMs, resolve, reject) {
  res.setTimeout(timeoutMs, () => res.destroy(new Error('检查更新超时')))
  let size = 0
  const chunks = []
  res.on('data', (chunk) => {
    size += chunk.length
    if (size > MAX_JSON) {
      res.destroy(new Error('version.json 超过 ' + MAX_JSON + ' 字节'))
      return
    }
    chunks.push(chunk)
  })
  res.on('end', () => resolve(Buffer.concat(chunks)))
  res.on('error', reject)
}

function fetchBuffer (url, timeoutMs, redirects) {
  redirects = redirects || 0
  if (url.startsWith('file:')) {
    let p
    try { p = fileURLToPath(url) } catch (e) { return Promise.reject(new Error('文件地址不合法')) }
    try {
      const st = fs.statSync(p)
      if (st.size > MAX_JSON) return Promise.reject(new Error('version.json 超过 ' + MAX_JSON + ' 字节'))
      return Promise.resolve(fs.readFileSync(p))
    } catch (e) { return Promise.reject(new Error('读不到 version.json：' + p)) }
  }
  if (!/^https?:\/\//i.test(url)) return Promise.reject(new Error('更新地址不是 http(s) 链接'))
  return new Promise((resolve, reject) => {
    const mod = url.startsWith('https:') ? https : http
    const req = mod.get(url, {
      headers: { 'User-Agent': 'OSL-Updater', Accept: 'application/json' }
    }, (res) => {
      const code = res.statusCode || 0
      if ([301, 302, 303, 307, 308].indexOf(code) >= 0 && res.headers.location && redirects < MAX_REDIRECTS) {
        res.resume()
        let next
        try { next = new URL(res.headers.location, url).href } catch (e) { return reject(new Error('重定向地址不合法')) }
        if (!/^https?:\/\//i.test(next)) return reject(new Error('重定向地址不合法'))
        return resolve(fetchBuffer(next, timeoutMs, redirects + 1))
      }
      if (code !== 200) {
        res.resume()
        return reject(new Error('更新源返回 HTTP ' + code))
      }
      readBody(res, timeoutMs, resolve, reject)
    })
    req.setTimeout(timeoutMs, () => req.destroy(new Error('检查更新超时')))
    req.on('error', reject)
  })
}

function normalizePack (p, label) {
  if (!p || typeof p !== 'object') throw new Error(label + '信息缺失')
  const raw = Array.isArray(p.urls) && p.urls.length ? p.urls : p.url
  const urls = normalizeUrls(raw, label, false)
  if (typeof p.url === 'string' && p.url.trim()) {
    const u = assertUrl(p.url, label, false)
    if (urls.indexOf(u) < 0) urls.push(u)
  }
  const size = Number(p.size)
  if (!(size > 0)) throw new Error(label + '大小不正确')
  const sha256 = String(p.sha256 || '').toLowerCase()
  if (!/^[0-9a-f]{64}$/.test(sha256)) throw new Error(label + ' SHA256 不是 64 位十六进制')
  return {
    url: urls[0],
    urls,
    size,
    sha256,
    base: typeof p.base === 'string' ? p.base.trim().replace(/^v/i, '') : '',
    electron: typeof p.electron === 'string' ? p.electron.trim() : ''
  }
}

function checkManifest (m, currentVersion, electronVersion) {
  if (!m || typeof m !== 'object') throw new Error('version.json 不是对象')
  if (m.schema != null && Number(m.schema) !== 1) throw new Error('version.json 版本格式不认识')
  const latestRaw = typeof m.latest === 'string' ? m.latest.trim() : ''
  if (!parseVersion(latestRaw)) throw new Error('version.json 的 latest 不是版本号')
  const latest = latestRaw.replace(/^v/i, '')
  const full = normalizePack(m.full, '完整包')
  let patch = null
  if (m.patch) patch = normalizePack(m.patch, '小更新包')

  const cmp = compareVersions(latest, currentVersion)
  const hasUpdate = cmp > 0
  let patchUsable = false
  let patchReason = ''
  if (patch) {
    if (!hasUpdate) {
      patchReason = '当前已经是最新版本'
    } else if (patch.base !== currentVersion) {
      patchReason = '小更新包要求 ' + (patch.base || '未知版本') + '，当前是 ' + currentVersion
    } else if (patch.electron && electronVersion && patch.electron !== electronVersion) {
      patchReason = 'Electron 版本从 ' + patch.electron + ' 变成 ' + electronVersion + '，要用完整包'
    } else {
      patchUsable = true
    }
  }

  const notes = Array.isArray(m.notes)
    ? m.notes.filter((x) => typeof x === 'string' && x.trim()).map((x) => x.trim()).join('\n')
    : (typeof m.notes === 'string' ? m.notes.trim() : '')

  return {
    ok: true,
    current: currentVersion,
    latest,
    hasUpdate,
    notes,
    published: typeof m.published === 'string' ? m.published.trim() : '',
    electron: electronVersion || '',
    full,
    patch,
    patchUsable,
    patchReason,
    pick: hasUpdate ? (patchUsable ? 'patch' : 'full') : 'none'
  }
}

function firstSuccess (urls, timeoutMs, run, timeoutMessage) {
  return new Promise((resolve, reject) => {
    let pending = urls.length
    let done = false
    const errors = new Array(urls.length)
    const timers = []
    const finish = (err, value) => {
      if (done) return
      done = true
      for (const t of timers) clearTimeout(t)
      if (err) reject(err)
      else resolve(value)
    }
    const failOne = (i, err) => {
      if (done || errors[i]) return
      errors[i] = err instanceof Error ? err : new Error(String(err))
      pending -= 1
      if (pending > 0) return
      const msgs = []
      for (const e of errors) {
        const m = String((e && e.message) || e)
        if (m && msgs.indexOf(m) < 0) msgs.push(m)
      }
      const all = new Error('连不上更新源：' + (msgs[0] || '网络错误'))
      all.errors = msgs
      finish(all)
    }
    urls.forEach((url, i) => {
      timers[i] = setTimeout(() => failOne(i, new Error(timeoutMessage)), timeoutMs + 1000)
      let p
      try {
        p = run(url)
      } catch (e) {
        clearTimeout(timers[i])
        failOne(i, e)
        return
      }
      p.then((v) => finish(null, v), (e) => { clearTimeout(timers[i]); failOne(i, e) })
    })
  })
}

async function checkUpdate (opts) {
  opts = opts || {}
  const urls = normalizeUrls(opts.urls != null ? opts.urls : opts.url, '更新源', true)
  const currentVersion = String(opts.currentVersion || '')
  if (!parseVersion(currentVersion)) throw new Error('当前版本号不合法')
  const electronVersion = String(opts.electronVersion || '')
  const timeoutMs = Number(opts.timeoutMs) || 8000
  return firstSuccess(urls, timeoutMs, (source) => {
    return fetchBuffer(source, timeoutMs, 0).then((buf) => {
      let raw
      try { raw = JSON.parse(buf.toString('utf8').replace(/^\uFEFF/, '')) } catch (e) { throw new Error('version.json 不是合法 JSON') }
      const result = checkManifest(raw, currentVersion, electronVersion)
      result.source = source
      return result
    })
  }, '检查更新超时')
}

// 下载更新包到本地，边下边算 SHA256；只接受 http(s)，不使用 file://。
function downloadOne (url, dest, opts) {
  opts = opts || {}
  const timeoutMs = Number(opts.timeoutMs) || 30000
  const expectedSize = Number(opts.size) || 0
  const expectedSha = String(opts.sha256 || '').toLowerCase()
  const onProgress = typeof opts.onProgress === 'function' ? opts.onProgress : null
  const part = dest + '.part'
  try { fs.mkdirSync(path.dirname(dest), { recursive: true }) } catch (e) { return Promise.reject(e) }
  try { fs.unlinkSync(part) } catch (e) {}
  try { fs.unlinkSync(dest) } catch (e) {}

  return new Promise((resolve, reject) => {
    let done = false
    let req = null
    let out = null
    let received = 0
    let lastAt = 0
    const hash = crypto.createHash('sha256')
    const fail = (err) => {
      if (done) return
      done = true
      try { if (out) out.destroy() } catch (e) {}
      try { if (req) req.destroy() } catch (e) {}
      try { fs.unlinkSync(part) } catch (e) {}
      reject(err instanceof Error ? err : new Error(String(err)))
    }
    const start = (u, redirects) => {
      if (!/^https?:\/\//i.test(u)) return fail(new Error('更新包地址不是 http(s) 链接'))
      const mod = u.startsWith('https:') ? https : http
      req = mod.get(u, { headers: { 'User-Agent': 'OSL-Updater', Accept: 'application/octet-stream' } }, (res) => {
        const code = res.statusCode || 0
        if ([301, 302, 303, 307, 308].indexOf(code) >= 0 && res.headers.location && redirects < MAX_REDIRECTS) {
          res.resume()
          let next
          try { next = new URL(res.headers.location, u).href } catch (e) { return fail(new Error('更新包重定向地址不合法')) }
          if (!/^https?:\/\//i.test(next)) return fail(new Error('更新包重定向地址不合法'))
          return start(next, redirects + 1)
        }
        if (code !== 200) { res.resume(); return fail(new Error('下载更新包失败：HTTP ' + code)) }
        const total = expectedSize || Number(res.headers['content-length'] || 0)
        res.setTimeout(timeoutMs, () => fail(new Error('下载更新包超时')))
        const report = (force) => {
          if (!onProgress) return
          const now = Date.now()
          if (!force && now - lastAt < 200 && received < total) return
          lastAt = now
          onProgress({ received, total, percent: total ? Math.min(100, Math.round(received / total * 100)) : 0 })
        }
        report(true)
        out = fs.createWriteStream(part)
        out.on('error', fail)
        out.on('finish', () => {
          if (done) return
          if (expectedSize && received !== expectedSize) return fail(new Error('更新包大小不对，可能没下载完整'))
          const sha = hash.digest('hex')
          if (expectedSha && sha !== expectedSha) return fail(new Error('更新包 SHA256 校验失败'))
          try { fs.renameSync(part, dest) } catch (e) { return fail(e) }
          done = true
          resolve({ file: dest, size: received, sha256: sha })
        })
        res.on('data', (chunk) => {
          if (done) return
          received += chunk.length
          if (expectedSize && received > expectedSize) return fail(new Error('更新包比声明的大，已停止下载'))
          hash.update(chunk)
          report(false)
        })
        res.on('error', fail)
        res.pipe(out)
      })
      req.setTimeout(timeoutMs, () => fail(new Error('下载更新包超时')))
      req.on('error', fail)
    }
    start(url, 0)
  })
}

async function downloadFile (urls, dest, opts) {
  opts = opts || {}
  const list = normalizeUrls(urls, '更新包', false)
  const errors = []
  for (let i = 0; i < list.length; i++) {
    const source = list[i]
    const onProgress = typeof opts.onProgress === 'function'
      ? (p) => opts.onProgress(Object.assign({}, p, { url: source, attempt: i + 1, totalSources: list.length }))
      : null
    try {
      const r = await downloadOne(source, dest, Object.assign({}, opts, { onProgress }))
      return Object.assign({}, r, { url: source, attempt: i + 1 })
    } catch (e) {
      errors.push(e)
    }
  }
  const msgs = []
  for (const e of errors) {
    const m = String((e && e.message) || e)
    if (m && msgs.indexOf(m) < 0) msgs.push(m)
  }
  const err = new Error('所有下载源都失败：' + (msgs.join('；').slice(0, 300) || '网络错误'))
  err.errors = msgs
  throw err
}

module.exports = { checkUpdate, checkManifest, parseVersion, compareVersions, fetchBuffer, downloadFile, normalizeUrls }
