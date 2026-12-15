var k32mod = Process.getModuleByName("kernel32.dll");
var WriteFileAddr = k32mod.getExportByName("WriteFile");
var ReadFileAddr  = k32mod.getExportByName("ReadFile");
var GetFileType   = k32mod.getExportByName("GetFileType");
var gft = new NativeFunction(GetFileType, 'uint32', ['pointer']);

function toHex(p, n) {
  var s = "";
  try {
    var b = new Uint8Array(p.readByteArray(Math.min(n, 8192)));
    for (var i = 0; i < b.length; i++) s += (b[i] < 16 ? "0" : "") + b[i].toString(16);
  } catch (e) { s = "<err>"; }
  return s;
}
function toTxt(p, n) {
  try { return p.readUtf8String(Math.min(n, 8192)); } catch (e) { return ""; }
}

send({ t: "ready" });

Interceptor.attach(WriteFileAddr, {
  onEnter: function (args) {
    var t = gft(args[0]);
    if (t !== 3) return;                 // 3 = FILE_TYPE_PIPE
    var n = args[2].toInt32();
    send({ t: "W", n: n, hex: toHex(args[1], n), txt: toTxt(args[1], n) });
  }
});

Interceptor.attach(ReadFileAddr, {
  onEnter: function (args) {
    this.isPipe = (gft(args[0]) === 3);
    this.buf = args[1];
    this.pread = args[3];
  },
  onLeave: function (ret) {
    if (!this.isPipe) return;
    var ok = ret.toInt32();
    var got = 0;
    try { got = this.pread.readU32(); } catch (e) {}
    if (ok && got > 0) send({ t: "R", got: got, hex: toHex(this.buf, got), txt: toTxt(this.buf, got) });
  }
});
