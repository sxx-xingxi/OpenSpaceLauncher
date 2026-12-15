// 只读 ZIP 解包：用于更新包，先校验路径，再逐项解压并核对 CRC。
// 只支持普通 ZIP（store/deflate），不支持 ZIP64/加密/符号链接；更新包由 tools/mkzip.py 生成。
// Electron 会把路径里的 app.asar 当成归档拦截，普通 fs 写不进更新包里的 app.asar；
// original-fs 绕开这层拦截。纯 Node 环境没有这个模块，回退到普通 fs。
const baseFs = require('fs')
let fs = baseFs
try { fs = require('original-fs') } catch (_) {}
const fsp = fs.promises || baseFs.promises
const path = require('path')
const zlib = require('zlib')
const { Transform } = require('stream')
const { pipeline } = require('stream/promises')

const SIG_EOCD = 0x06054b50
const SIG_CEN = 0x02014b50
const SIG_LOCAL = 0x04034b50

function u16 (b, o) { return b[o] | (b[o + 1] << 8) }
function u32 (b, o) { return (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0 }

const CRC_TABLE = (() => {
  const t = new Uint32Array(256)
  for (let n = 0; n < 256; n++) {
    let c = n
    for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1)
    t[n] = c >>> 0
  }
  return t
})()
function crcUpdate (crc, buf) {
  let c = crc
  for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8)
  return c >>> 0
}

function safeName (raw) {
  const s = String(raw).replace(/\\/g, '/')
  if (!s || s.indexOf('\u0000') >= 0) throw new Error('更新包里有空文件名')
  if (/^[a-zA-Z]:/.test(s) || s.startsWith('/') || s.startsWith('//')) throw new Error('更新包里有绝对路径：' + s)
  const parts = s.split('/')
  const clean = []
  for (const p of parts) {
    if (!p || p === '.') continue
    if (p === '..') throw new Error('更新包里有越界路径：' + s)
    clean.push(p)
  }
  if (!clean.length) throw new Error('更新包里有空路径')
  return clean.join('/')
}

async function readExact (fh, length, position) {
  const b = Buffer.alloc(length)
  let off = 0
  while (off < length) {
    const r = await fh.read(b, off, length - off, position + off)
    if (!r.bytesRead) throw new Error('更新包读取不完整')
    off += r.bytesRead
  }
  return b
}

async function listZip (file) {
  const fh = await fsp.open(file, 'r')
  try {
    const st = await fh.stat()
    if (st.size < 22) throw new Error('不是有效的 ZIP 文件')
    const tailLen = Math.min(st.size, 22 + 65535)
    const tail = await readExact(fh, tailLen, st.size - tailLen)
    let e = -1
    for (let i = tail.length - 22; i >= 0; i--) { if (u32(tail, i) === SIG_EOCD) { e = i; break } }
    if (e < 0) throw new Error('不是有效的 ZIP 文件')
    const count = u16(tail, e + 10)
    const cdSize = u32(tail, e + 12)
    const cdOff = u32(tail, e + 16)
    if (count === 0xffff || cdSize === 0xffffffff || cdOff === 0xffffffff) throw new Error('暂不支持 ZIP64 更新包')
    if (cdOff + cdSize > st.size) throw new Error('ZIP 目录位置不合法')
    const cd = await readExact(fh, cdSize, cdOff)
    const entries = []
    let p = 0
    for (let i = 0; i < count; i++) {
      if (p + 46 > cd.length || u32(cd, p) !== SIG_CEN) throw new Error('ZIP 目录损坏')
      const flags = u16(cd, p + 8)
      const method = u16(cd, p + 10)
      const crc = u32(cd, p + 16)
      const compSize = u32(cd, p + 20)
      const size = u32(cd, p + 24)
      const fnLen = u16(cd, p + 28)
      const extraLen = u16(cd, p + 30)
      const commentLen = u16(cd, p + 32)
      const extAttr = u32(cd, p + 38)
      const localOff = u32(cd, p + 42)
      if (p + 46 + fnLen + extraLen + commentLen > cd.length) throw new Error('ZIP 目录损坏')
      if (flags & 1) throw new Error('更新包不能加密')
      if (compSize === 0xffffffff || size === 0xffffffff || localOff === 0xffffffff) throw new Error('暂不支持 ZIP64 更新包')
      if (method !== 0 && method !== 8) throw new Error('更新包用了不支持的压缩方式')
      const rawName = cd.slice(p + 46, p + 46 + fnLen).toString('utf8')
      const name = safeName(rawName)
      const mode = (extAttr >>> 16) & 0xf000
      if (mode === 0xa000) throw new Error('更新包不能包含符号链接')
      entries.push({
        name,
        isDir: /[\\/]$/.test(rawName) || mode === 0x4000,
        method,
        crc,
        compSize,
        size,
        localOff
      })
      p += 46 + fnLen + extraLen + commentLen
    }
    return entries
  } finally {
    await fh.close()
  }
}

async function extractZip (file, outDir, filter, onEntry) {
  const entries = await listZip(file)
  const root = path.resolve(outDir)
  await fsp.mkdir(root, { recursive: true })
  const todo = entries.filter(e => !e.isDir && (!filter || filter(e))).length
  let done = 0
  const fh = await fsp.open(file, 'r')
  try {
    for (const ent of entries) {
      if (filter && !filter(ent)) continue
      const target = path.resolve(root, ent.name)
      if (target !== root && !target.startsWith(root + path.sep)) throw new Error('更新包路径越界：' + ent.name)
      if (ent.isDir) { await fsp.mkdir(target, { recursive: true }); continue }
      await fsp.mkdir(path.dirname(target), { recursive: true })
      const hdr = await readExact(fh, 30, ent.localOff)
      if (u32(hdr, 0) !== SIG_LOCAL) throw new Error('ZIP 文件头损坏：' + ent.name)
      const fnLen = u16(hdr, 26)
      const extraLen = u16(hdr, 28)
      const dataStart = ent.localOff + 30 + fnLen + extraLen
      if (ent.compSize === 0) {
        await fsp.writeFile(target, Buffer.alloc(0))
      } else {
        const rs = fs.createReadStream(file, { start: dataStart, end: dataStart + ent.compSize - 1 })
        let crc = 0xffffffff
        let total = 0
        const meter = new Transform({
          transform (chunk, _enc, cb) {
            total += chunk.length
            crc = crcUpdate(crc, chunk)
            cb(null, chunk)
          }
        })
        const ws = fs.createWriteStream(target)
        if (ent.method === 8) await pipeline(rs, zlib.createInflateRaw(), meter, ws)
        else await pipeline(rs, meter, ws)
        if (total !== ent.size || ((crc ^ 0xffffffff) >>> 0) !== ent.crc) {
          try { await fsp.unlink(target) } catch (_) {}
          throw new Error('更新包校验失败：' + ent.name)
        }
      }
      done++
      if (typeof onEntry === 'function') {
        try { onEntry(done, todo) } catch (_) {}
      }
    }
  } finally {
    await fh.close()
  }
  return entries
}

module.exports = { listZip, extractZip, safeName }
