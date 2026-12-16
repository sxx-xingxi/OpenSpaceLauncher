const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('osl', {
  call: (cmd, args) => ipcRenderer.invoke('osl:call', cmd, args),
  onEvent: (cb) => {
    const h = (_e, ev) => { try { cb(ev) } catch (err) {} }
    ipcRenderer.on('osl:event', h)
    return () => ipcRenderer.removeListener('osl:event', h)
  },
  onStatus: (cb) => {
    const h = (_e, r) => { try { cb(r) } catch (err) {} }
    ipcRenderer.on('osl:status', h)
    return () => ipcRenderer.removeListener('osl:status', h)
  },
  pickExe: () => ipcRenderer.invoke('osl:pickExe'),
  pickZip: (kind) => ipcRenderer.invoke('osl:pickZip', kind),
  openHelp: (anchor) => ipcRenderer.invoke('osl:openHelp', anchor),
  checkUpdate: () => ipcRenderer.invoke('osl:checkUpdate'),
  downloadUpdate: (payload) => ipcRenderer.invoke('osl:downloadUpdate', payload),
  pendingUpdate: () => ipcRenderer.invoke('osl:updatePending'),
  updateResult: () => ipcRenderer.invoke('osl:updateResult'),
  clearUpdateResult: () => ipcRenderer.invoke('osl:clearUpdateResult'),
  applyUpdate: (payload) => ipcRenderer.invoke('osl:applyUpdate', payload),
  onUpdateProgress: (cb) => {
    const h = (_e, p) => { try { cb(p) } catch (err) {} }
    ipcRenderer.on('osl:updateProgress', h)
    return () => ipcRenderer.removeListener('osl:updateProgress', h)
  },
  win: (action) => ipcRenderer.invoke('osl:win', action),
  moveBy: (dx, dy) => ipcRenderer.invoke('osl:moveBy', dx, dy),
  hide: () => ipcRenderer.invoke('osl:hide'),
  quit: () => ipcRenderer.invoke('osl:quit'),
  ackClose: () => ipcRenderer.send('osl:close-ack'),
  onClose: (cb) => {
    const h = (_e, source) => { try { cb(source || 'x') } catch (err) {} }
    ipcRenderer.on('osl:close-req', h)
    return () => ipcRenderer.removeListener('osl:close-req', h)
  }
})
