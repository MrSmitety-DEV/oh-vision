# เปิดโปรแกรมตอนไม่มีเกม → เปิดเกม (จำลองด้วยไฟล์ชื่อ once_human.exe) → ปิดเกม แล้วดูว่าหยุด/กลับมาทำงานเอง
import sys, os, time, json, subprocess, tempfile, base64, io, shutil, psutil
from PIL import ImageGrab
label, cmd = sys.argv[1], sys.argv[2:]; here = os.path.dirname(os.path.abspath(__file__)); ad = tempfile.mkdtemp()
game = os.path.join(os.path.dirname(sys.executable), 'once_human.exe'); shutil.copy(sys.executable, game)
for d in ('OHCompanion', 'OHThaiTooltip', 'OHBuildOverlay', 'MrSmitetyVision'): os.makedirs(ad + '/' + d); json.dump({'never': True}, open(f'{ad}/{d}/companion_notice.json', 'w'))
json.dump({'first': False, 'home_on_start': True, 'home_xy': [1200, 300]}, open(ad + '/OHCompanion/settings.json', 'w'))
json.dump({'x': 1400, 'y': 200}, open(ad + '/MrSmitetyVision/config.json', 'w'))
json.dump({'mt': False}, open(ad + '/OHThaiTooltip/settings.json', 'w'))
cwd = None
if cmd[0].endswith('.pyw'): cwd = os.path.dirname(os.path.abspath(cmd[0])); cmd = [sys.executable, os.path.abspath(cmd[0])]
else: cmd[0] = os.path.abspath(cmd[0])
p = subprocess.Popen(cmd, env=dict(os.environ, APPDATA=ad), cwd=cwd)
def tree(): return [psutil.Process(p.pid)] + psutil.Process(p.pid).children(recursive=True)
def shot(n):
    im = ImageGrab.grab(); im.thumbnail((1280, 720)); b = io.BytesIO(); im.save(b, 'JPEG', quality=82); e = base64.b64encode(b.getvalue()).decode(); print('IMG_BEGIN', label, n)
    for k in range(0, len(e), 1000): print('C64:' + e[k:k + 1000])
    print('IMG_END', flush=True)
def meas(n, d):
    T = tree(); a = sum(sum(q.cpu_times()[:2]) for q in T); time.sleep(d)
    print(f'STEP|{label}|{n}|{time.strftime("%H:%M:%S")}|cpu {(sum(sum(q.cpu_times()[:2]) for q in T) - a) / d * 100:.1f}% core|private {sum(q.memory_info().private for q in T) / 1e6:.0f} MB|rss {sum(q.memory_info().rss for q in T) / 1e6:.0f} MB', flush=True)
time.sleep(12); meas('no_game', 10); shot('no_game')
for r in range(1):
    s = subprocess.Popen([game, here + '/scene2.py', ad + '/step.txt']); print('GAME START', time.strftime('%H:%M:%S')); open(ad + '/step.txt', 'w').write('play'); time.sleep(9); meas('play', 6)
    open(ad + '/step.txt', 'w').write('tip'); meas('tip', 7); shot('tip%d' % r)
    open(ad + '/step.txt', 'w').write('weapons'); meas('weapons', 7); shot('weapons%d' % r)
    s.kill(); s.wait(); print('GAME CLOSED', time.strftime('%H:%M:%S')); time.sleep(4); meas('closed', 8)
shot('closed')
for q in reversed(tree()):
    try: q.kill()
    except psutil.Error: pass
for r, _, fs in os.walk(ad):
    for f in fs:
        if f.endswith('.log'):
            for l in open(os.path.join(r, f), encoding='utf-8', errors='replace').read()[-3000:].split('\n'):
                if l.strip(): print('LOG', label, f[:14], l.encode('ascii', 'backslashreplace').decode()[:300], flush=True)
