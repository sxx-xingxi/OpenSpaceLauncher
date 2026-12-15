// 只抓管道相关的建/连/写，带毫秒时间戳
'use strict';
const k32 = Process.getModuleByName('kernel32.dll');
const T0 = Date.now();
function emit(o) { o.ms = Date.now() - T0; send(JSON.stringify(o)); }
function wstr(p) { try { return p.isNull() ? '' : p.readUtf16String(); } catch (e) { return ''; } }
function buf2str(p, n) { try { return p.readUtf8String(n) || ''; } catch (e) { return ''; } }

function hook(name, onEnter, onLeave) {
  const a = k32.getExportByName(name);
  if (!a) { emit({ ev: 'MISSING', name }); return; }
  Interceptor.attach(a, { onEnter, onLeave });
}

hook('CreateNamedPipeW', function (args) { this.nm = wstr(args[0]); },
  function (ret) { emit({ ev: 'NP', name: this.nm, h: ret.toString() }); });

hook('CreateFileW', function (args) { this.nm = wstr(args[0]); },
  function (ret) { if (this.nm && this.nm.indexOf('pipe') >= 0) emit({ ev: 'CF', name: this.nm, h: ret.toString(), ok: !ret.equals(ptr('-1')) }); });

hook('ConnectNamedPipe', function (args) { this.h = args[0].toString(); },
  function () { emit({ ev: 'CNP', h: this.h }); });

hook('WriteFile', function (args) {
  this.h = args[0].toString(); this.n = args[2].toInt32(); this.t = '';
  if (this.n > 0 && this.n < 4000) this.t = buf2str(args[1], this.n);
}, function (ret) {
  const s = (this.t || '').replace(/\s+/g, ' ');
  if (!s || s.indexOf('mojom') >= 0 || s.indexOf('IPC') >= 0) return;
  emit({ ev: 'W', h: this.h, n: this.n, txt: s.slice(0, 100) });
});
emit({ ev: 'ready' });
