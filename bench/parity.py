# เทียบหน้าตา Vision: ตัวแยก กับใน OH Companion ที่การย่อขยายจอ 100% และมากกว่า
import sys, os, time, json, subprocess, tempfile, base64, io, ctypes, psutil
from ctypes import wintypes as W
ctypes.windll.shcore.SetProcessDpiAwareness(2)
from PIL import ImageGrab
U = ctypes.windll.user32; apps = [a.split('=', 1) for a in sys.argv[1:]]
def dpi():
    x, y = W.UINT(), W.UINT(); ctypes.windll.shcore.GetDpiForMonitor(U.MonitorFromPoint(W.POINT(0, 0), 1), 0, ctypes.byref(x), ctypes.byref(y)); return x.value
CB = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
def wins(pids):
    out = []
    def f(h, l):
        p = W.DWORD(); U.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value in pids and U.IsWindowVisible(h):
            r = W.RECT(); U.GetWindowRect(h, ctypes.byref(r))
            if r.right - r.left > 60: out.append((r.left, r.top, r.right - r.left, r.bottom - r.top))
        return True
    U.EnumWindows(CB(f), 0); return out
for step in (0, 2):
    U.SystemParametersInfoW(0x009F, step, None, 1); time.sleep(4); print('PARITY scale step', step, 'dpi', dpi(), flush=True)
    for name, path in apps:
        ad = tempfile.mkdtemp()
        for d in ('OHCompanion', 'MrSmitetyVision'): os.makedirs(ad + '/' + d); json.dump({'never': True}, open(f'{ad}/{d}/companion_notice.json', 'w'))
        json.dump({'first': False, 'mods': {'vision': True, 'thai': False, 'build': False}}, open(ad + '/OHCompanion/settings.json', 'w'))
        cwd = None; cmd = [os.path.abspath(path), '--tray']
        if path.endswith('.pyw'): cwd = os.path.dirname(cmd[0]); cmd = [sys.executable, cmd[0], '--tray']
        if 'Time Tracker' in path or 'Tracker' in path: cmd = cmd[:-1]
        p = subprocess.Popen(cmd, env=dict(os.environ, APPDATA=ad), cwd=cwd); time.sleep(16)
        T = [psutil.Process(p.pid)] + psutil.Process(p.pid).children(recursive=True); aw = []
        for q in T:
            h = ctypes.windll.kernel32.OpenProcess(0x1000, 0, q.pid); a = W.INT(-1); ctypes.windll.shcore.GetProcessDpiAwareness(W.HANDLE(h), ctypes.byref(a)); aw.append(a.value)
        print('PARITY', step, name, 'awareness', aw, 'windows', wins({q.pid for q in T}), flush=True)
        im = ImageGrab.grab(bbox=(0, 0, 640, 640)); b = io.BytesIO(); im.save(b, 'JPEG', quality=88); e = base64.b64encode(b.getvalue()).decode(); print('IMG_BEGIN', name, 'dpi%d' % dpi())
        for k in range(0, len(e), 1000): print('C64:' + e[k:k + 1000])
        print('IMG_END', flush=True)
        for q in reversed(T):
            try: q.kill()
            except psutil.Error: pass
        time.sleep(2)
U.SystemParametersInfoW(0x009F, 0, None, 1)
