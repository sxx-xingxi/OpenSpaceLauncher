
import json, os, shutil, socket, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VER = json.load(open(os.path.join(ROOT, 'package.json'), encoding='utf-8'))['version']
PKG = os.path.join(ROOT, 'build', 'pkg', 'OSL-' + VER, 'OSL')
shutil.copy(os.path.join(ROOT, 'build', 'backend', 'osl-backend.exe'),
            os.path.join(PKG, 'resources', 'backend', 'osl-backend.exe'))
exe = os.path.join(PKG, 'resources', 'backend', 'osl-backend.exe')
env = dict(os.environ); env.pop('ELECTRON_RUN_AS_NODE', None)
t0=time.time()
p = subprocess.Popen([exe, '--tcp'], cwd=os.environ.get('TEMP'), env=env,
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
def rl():
    return json.loads(p.stdout.readline().decode('utf-8'))
first = rl(); print('listening in %.1fs' % (time.time()-t0), first)
port = first['port']
s = socket.create_connection(('127.0.0.1', port), timeout=10)
fi = s.makefile('rwb')
def call(cmd, args=None, tmo=200):
    req = {'id': 1, 'cmd': cmd}
    if args is not None: req['args'] = args
    fi.write((json.dumps(req)+'\n').encode()); fi.flush()
    s.settimeout(tmo)
    line = fi.readline()
    return json.loads(line.decode('utf-8'))

def po(p_):
    c=socket.socket(); c.settimeout(0.2)
    try: c.connect(('127.0.0.1',p_)); return True
    except OSError: return False
    finally: c.close()

m = call('meta')['data']
print('meta:', {k: m.get(k) for k in ('version','db','dbExists','root','logDir')})
print('accounts:', call('accounts')['data'])
print('-- server_start --'); t1=time.time()
r = call('server_start'); print('server_start %.1fs' % (time.time()-t1), r.get('data'))
print('ports 21000/11033:', po(21000), po(11033))
st = call('status')['data']; print('status:', st)
it = call('items', {'limit': 2})['data']
print('items total', it.get('total'), 'first', (it.get('rows') or [{}])[0].get('name'))
t2=time.time(); r2 = call('server_stop'); print('server_stop %.1fs' % (time.time()-t2), r2.get('data'))
time.sleep(1); print('after stop 21000/11033:', po(21000), po(11033))
try:
    p.stdin.write(b''); p.stdin.close()
except Exception: pass
time.sleep(0.8)
if p.poll() is None: p.kill()
err = p.stderr.read().decode('utf-8','ignore')[-800:]
print('--- stderr tail ---'); print(err)
