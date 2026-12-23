# เปิดโปรแกรมจริง (exe หรือ .pyw) กับฉากจำลอง แล้วดู log + ภาพ
import sys, os, time, json, subprocess, tempfile, base64, io, psutil
from PIL import ImageGrab
label, steps, cmd = sys.argv[1], sys.argv[2].split(','), sys.argv[3:]; here = os.path.dirname(os.path.abspath(__file__)); ad = tempfile.mkdtemp()
for d in ('OHCompanion', 'OHThaiTooltip', 'OHBuildOverlay'): os.makedirs(ad + '/' + d)
json.dump({'first': False}, open(ad + '/OHCompanion/settings.json', 'w'))
for d in ('OHThaiTooltip', 'OHBuildOverlay'): json.dump({'any_window': True, 'mt': False, 'always': bool(os.environ.get('ALWAYS'))}, open(f'{ad}/{d}/settings.json', 'w'))
for d in ('OHThaiTooltip', 'OHBuildOverlay'): json.dump({'never': True}, open(f'{ad}/{d}/companion_notice.json', 'w'))
env = dict(os.environ, APPDATA=ad); cwd = None
if cmd[0].endswith('.pyw'): cwd = os.path.dirname(os.path.abspath(cmd[0])); cmd = [sys.executable, os.path.abspath(cmd[0])]
else: cmd[0] = os.path.abspath(cmd[0])
s = subprocess.Popen([sys.executable, here + '/scene2.py', ad + '/step.txt']); time.sleep(3)
p = subprocess.Popen(cmd, env=env, cwd=cwd); time.sleep(16); print('ALIVE', label, p.poll() is None)
def tree(): return [psutil.Process(p.pid)] + psutil.Process(p.pid).children(recursive=True)
def shot(n):
    im = ImageGrab.grab(); im.thumbnail((960, 540)); b = io.BytesIO(); im.save(b, 'JPEG', quality=78); e = base64.b64encode(b.getvalue()).decode(); print('IMG_BEGIN', label, n)
    for k in range(0, len(e), 1000): print('C64:' + e[k:k + 1000])
    print('IMG_END', flush=True)
seen = set()
try:
    for st in steps:
        open(ad + '/step.txt', 'w').write(st); T = tree(); a = sum(sum(q.cpu_times()[:2]) for q in T); time.sleep(7)
        print(f'STEP|{label}|{st}|cpu {(sum(sum(q.cpu_times()[:2]) for q in T if q.is_running()) - a) / 7 * 100:.0f}% core|rss {sum(q.memory_info().rss for q in T) / 1e6:.0f} MB', flush=True)
        if (st != 'play' or os.environ.get('ALWAYS')) and st not in seen: seen.add(st); shot(st)
except psutil.Error as e: print('DEAD', label, repr(e), 'main alive', p.poll() is None)
try:
    for q in reversed(tree()): q.kill()
except psutil.Error: pass
s.kill()
for r, _, fs in os.walk(ad):
    for f in fs:
        if f.endswith('.log'):
            for l in open(os.path.join(r, f), encoding='utf-8', errors='replace').read()[-3000:].split('\n'):
                if l.strip(): print('LOG', label, f[:14], l.encode('ascii', 'backslashreplace').decode()[:400], flush=True)
