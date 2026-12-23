# ทดสอบการทำงานจริง: เดิน → กล่องไอเทม → เดิน → หน้า Weapons → เดิน แล้วถ่ายภาพ + อ่าน log
import sys, os, time, json, subprocess, tempfile, base64, io, psutil
from PIL import ImageGrab
src, label = os.path.abspath(sys.argv[1]), sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__)); ad = tempfile.mkdtemp()
for d in ('OHCompanion', 'OHThaiTooltip', 'OHBuildOverlay'): os.makedirs(ad + '/' + d)
json.dump({'first': False}, open(ad + '/OHCompanion/settings.json', 'w'))
for d in ('OHThaiTooltip', 'OHBuildOverlay'): json.dump({'any_window': True, 'mt': False}, open(f'{ad}/{d}/settings.json', 'w'))
env = dict(os.environ, APPDATA=ad, BENCH_SRC=src, BENCH_OUT=ad + '/c.json', PYTHONIOENCODING='utf-8')
s = subprocess.Popen([sys.executable, here + '/scene2.py', ad + '/step.txt']); time.sleep(4)
p = subprocess.Popen([sys.executable, here + '/launch.py'], env=env); P = psutil.Process(p.pid); time.sleep(12)
def shot(n):
    im = ImageGrab.grab(); im.thumbnail((960, 540)); b = io.BytesIO(); im.save(b, 'JPEG', quality=78); e = base64.b64encode(b.getvalue()).decode(); print('IMG_BEGIN', label, n)
    for k in range(0, len(e), 1000): print('C64:' + e[k:k + 1000])
    print('IMG_END', flush=True)
for st, d in (('play', 6), ('tip', 9), ('play', 5), ('weapons', 9), ('play', 5), ('tip', 5)):
    open(ad + '/step.txt', 'w').write(st); a = sum(P.cpu_times()[:2]); t0 = time.strftime('%H:%M:%S'); time.sleep(d)
    print(f'STEP|{label}|{st}|from {t0}|cpu {(sum(P.cpu_times()[:2]) - a) / d * 100:.0f}% core', flush=True); shot(st)
p.kill(); s.kill()
for r, _, fs in os.walk(ad):
    for f in fs:
        if f.endswith('.log') and 'Vision' not in f:
            for l in open(os.path.join(r, f), encoding='utf-8', errors='replace').read()[-3000:].split('\n'):
                if l.strip(): print('LOG', label, f[:12], l.encode('ascii', 'backslashreplace').decode()[:400], flush=True)
