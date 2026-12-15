// 抓时序：谁先建管道、谁先连、什么时刻开始读写
// 输出 JSON 行到文件，字段：ts, ev, name/handle, len, preview
'use strict';

const k32 = Process.getModuleByName('kernel32.dll');
const CreateFileW = k32.getExportByName('CreateFileW');
const CreateNamedPipeW = k32.getExportByName('CreateNamedPipeW');
const ConnectNamedPipe = k32.getExportByName('ConnectNamedPipe');
const ReadFile = k32.getExportByName('ReadFile');
const WriteFile = k32.getExportByName('WriteFile');

const T0 = Date.now();
let logPtr = null;
let logFn = null;

function emit(obj) {
  obj.ms = Date.now() - T0;
  const line = JSON.stringify(obj) + '\n';
  if (!logFn) {
    // 延迟初始化：把日志写到 Frida 自己的控制台（由 python 侧捕获）
    send(line);
    return;
  }
  logFn(line);
}

function isPipe(h) {
  try { return k32.getExportByName('GetFileType') !== null && h !== null; } catch (e) { return true; }
}

function wstr(p) {
  try { return p.isNull() ? '' : p.readUtf16String(); } catch (e) { return ''; }
}

CreateNamedPipeW.interceptor.attach(ptr(CreateNamedPipeW), {
  onEnter(args) { this.name = wstr(args[0]); },
  onLeave(ret) {
    emit({ ev: 'CreateNamedPipe', name: this.name, handle: ret.toString() });
  },
});

CreateFileW.interceptor.attach(ptr(CreateFileW), {
  onEnter(args) { this.name = wstr(args[0]); },
  onLeave(ret) {
    const h = ret.toString();
    const hex = ret.toInt32 ? ret.toInt32() : -1;
    if (this.name && this.name.indexOf('pipe') >= 0) {
      emit({ ev: 'CreateFile', name: this.name, handle: h, ok: hex !== -1 });
    }
  },
});

ConnectNamedPipe.interceptor.attach(ptr(ConnectNamedPipe), {
  onEnter(args) { this.handle = args[0].toString(); },
  onLeave(ret) {
    emit({ ev: 'ConnectNamedPipe', handle: this.handle, ret: ret.toInt32(), err: k32.getExportByName ? 0 : 0 });
  },
});

WriteFile.interceptor.attach(ptr(WriteFile), {
  onEnter(args) {
    this.h = args[0].toString();
    this.n = args[2].toInt32();
    this.buf = args[1];
    const t = Number(this.n);
    if (t > 0 && t < 4000) {
      try { this.txt = this.buf.readUtf8String(t); } catch (e) { this.txt = ''; }
    } else { this.txt = ''; }
  },
  onLeave(ret) {
    const s = (this.txt || '').replace(/\s+/g, ' ');
    if (!s || s.indexOf('mojom') >= 0 || s.indexOf('IPC') >= 0) return;
    emit({ ev: 'W', h: this.h, n: this.n, txt: s.slice(0, 120) });
  },
});

ReadFile.interceptor.attach(ptr(ReadFile), {
  onEnter(args) { this.h = args[0].toString(); this.buf = args[1]; this.want = args[2].toInt32(); },
  onLeave(ret) {
    if (!ret.toInt32()) return;
    let got = 0;
    try { got = this.gotPtr; } catch (e) {}
    emit({ ev: 'Rcall', h: this.h, want: this.want });
  },
});

send('hook loaded');
