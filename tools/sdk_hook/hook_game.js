'use strict';
const k32 = Process.getModuleByName('kernel32.dll');
function emit(o){ send(JSON.stringify(o)); }
function wstr(p){ try { return p.isNull() ? '' : p.readUtf16String(); } catch(e){ return ''; } }
let pipeH = null;
Interceptor.attach(k32.getExportByName('CreateNamedPipeW'), {
  onEnter(a){ this.nm = wstr(a[0]); },
  onLeave(r){ if (this.nm && this.nm.indexOf('quickpc') >= 0) { pipeH = r.toString(); emit({ev:'NP', name:this.nm, h:pipeH}); } }
});
Interceptor.attach(k32.getExportByName('ReadFile'), {
  onEnter(a){ this.h = a[0]; this.buf = a[1]; this.n = a[2].toInt32(); },
  onLeave(r){ try {
    if (pipeH && this.h.toString() === pipeH) {
      const ok = r.toInt32();
      let got = 0;
      if (ok) { try { got = this.buf.readU32(); } catch(e) {} }
      emit({ev:'RF', want:this.n, ok:ok, got:got, head: ok ? this.buf.readUtf8String(Math.min(60, got||60)) : ''});
    }
  } catch(e){} }
});
emit({ev:'ready'});
