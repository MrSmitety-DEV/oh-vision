import sys, os, time, json, subprocess, tempfile, psutil
exe, label = os.path.abspath(sys.argv[1]), sys.argv[2]; print('SIZE', label, round(os.path.getsize(exe) / 1e6, 1))
for n in range(3):
    ad = tempfile.mkdtemp(); os.makedirs(ad + '/OHCompanion'); json.dump({'first': False}, open(ad + '/OHCompanion/settings.json', 'w'))
    t = time.time(); p = subprocess.Popen([exe, '--tray'], env=dict(os.environ, APPDATA=ad)); marks = {}
    logp = ad + '/OHCompanion/OH Companion.log'
    while time.time() - t < 60 and 'started build' not in marks:
        try: s = open(logp, encoding='utf-8').read()
        except OSError: s = ''
        for k in ('start 1', 'started vision', 'started thai', 'started build'):
            if k in s and k not in marks: marks[k] = round(time.time() - t, 2)
        time.sleep(.03)
    time.sleep(max(1, 25 - (time.time() - t)))
    ps = [psutil.Process(p.pid)] + psutil.Process(p.pid).children(recursive=True)
    print(f'EXE|{label}|{marks}|cpu first 25s {sum(sum(q.cpu_times()[:2]) for q in ps):.1f}s|private {sum(q.memory_info().private for q in ps) / 1e6:.0f} MB|rss {sum(q.memory_info().rss for q in ps) / 1e6:.0f} MB', flush=True)
    for q in reversed(ps):
        try: q.kill()
        except psutil.Error: pass
    if n == 2:
        for r, _, fs in os.walk(ad):
            for f in fs:
                if f.endswith('.log'):
                    for l in open(os.path.join(r, f), encoding='utf-8', errors='replace').read()[-900:].split('\n'):
                        if l.strip(): print('LOG', label, f[:12], l.encode('ascii', 'backslashreplace').decode()[:300])
    time.sleep(3)
