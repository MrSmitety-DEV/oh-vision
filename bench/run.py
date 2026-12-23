import sys, os, time, json, subprocess, tempfile, psutil
src, label = os.path.abspath(sys.argv[1]), sys.argv[2]; here = os.path.dirname(os.path.abspath(__file__))
def scen(name, scene=None, left=1500, vis=0, any_window=False, warm=40, dur=30, shot=False):
    ad = tempfile.mkdtemp()
    for d in ('OHCompanion', 'OHThaiTooltip', 'OHBuildOverlay'): os.makedirs(ad + '/' + d)
    json.dump({'first': False, 'home_on_start': False}, open(ad + '/OHCompanion/settings.json', 'w'))
    for d in ('OHThaiTooltip', 'OHBuildOverlay'): json.dump({'any_window': any_window}, open(f'{ad}/{d}/settings.json', 'w'))
    env = dict(os.environ, APPDATA=ad, BENCH_SRC=src, BENCH_OUT=ad + '/c.json', BENCH_LEFT=str(left), BENCH_VIS=str(vis), PYTHONIOENCODING='utf-8')
    p = subprocess.Popen([sys.executable, here + '/launch.py'], env=env); s = None
    time.sleep(6)
    if scene: s = subprocess.Popen([sys.executable, here + '/scene.py', scene])
    time.sleep(warm - 6)
    P = psutil.Process(p.pid)
    def rd():
        for _ in range(20):
            try: return json.load(open(ad + '/c.json'))
            except ValueError: time.sleep(.05)
    c0 = rd(); a = P.cpu_times(); t = time.time(); time.sleep(dur)
    b = P.cpu_times(); el = time.time() - t; c1 = rd(); m = P.memory_info()
    print(f"RESULT|{label}|{name}|cpu {((b.user + b.system) - (a.user + a.system)) / el * 100:.2f}% core|private {m.private / 1e6:.0f} MB|rss {m.rss / 1e6:.0f} MB|"
          f"draw/s {(c1['draw'] - c0['draw']) / el:.1f}|grab/s {(c1['grab'] - c0['grab']) / el:.2f}|Mpx/s {(c1['grab_mpx'] - c0['grab_mpx']) / el:.1f}|ocr/s {(c1['ocr'] - c0['ocr']) / el:.2f}", flush=True)
    if shot:
        from PIL import ImageGrab
        import base64, io
        im = ImageGrab.grab().crop((0, 0, 420, 420)); bb = io.BytesIO(); im.save(bb, 'JPEG', quality=80); e = base64.b64encode(bb.getvalue()).decode()
        print('IMG_BEGIN', label, name)
        for k in range(0, len(e), 1000): print('C64:' + e[k:k + 1000])
        print('IMG_END', flush=True)
    for q in (s, p):
        if q: q.kill(); q.wait()
    for r, _, fs in os.walk(ad):
        for f in fs:
            if f.endswith('.log'):
                for l in open(os.path.join(r, f), encoding='utf-8', errors='replace').read()[-1200:].split('\n'):
                    if l.strip(): print('LOG', label, name, f[:12], l.encode('ascii', 'backslashreplace').decode()[:300], flush=True)
scen('warmup', dur=5)
scen('desktop_rest', shot=True); scen('desktop_boss', left=900, vis=1, shot=True)
scen('ingame_cursor_hidden', 'hidden', any_window=True); scen('ingame_cursor_shown', 'shown', any_window=True)
