import sys, os, threading, time, json, runpy
src = os.environ['BENCH_SRC']; sys.path.insert(0, src); os.chdir(src)
T0 = time.time(); C = {'grab': 0, 'grab_mpx': 0.0, 'ocr': 0, 'draw': 0}
def patch():
    done = set(); left0 = float(os.environ.get('BENCH_LEFT', '1500')); vis = os.environ.get('BENCH_VIS') == '1'
    last = 0
    while True:
        V = sys.modules.get('mod_vision')
        if V and hasattr(V, 'start') and 'v' not in done:
            done.add('v'); s = time.time(); V.phase = lambda t: (vis, max(1, left0 - (time.time() - s)), 0.5)
        E = sys.modules.get('echo_hud')
        if E and hasattr(E, 'LayeredWindow') and 'e' not in done:
            done.add('e'); sh = E.LayeredWindow.show
            def show(self, *a, **k): C['draw'] += 1; return sh(self, *a, **k)
            E.LayeredWindow.show = show
        m = sys.modules.get('mss')
        if m and hasattr(m, 'mss') and 'm' not in done:
            done.add('m'); o = m.mss
            def mk(*a, **k):
                sct = o(*a, **k); g = sct.grab
                class W:
                    def __getattr__(s, n): return getattr(sct, n)
                    def grab(s, r): C['grab'] += 1; C['grab_mpx'] += r['width'] * r['height'] / 1e6; return g(r)
                return W()
            m.mss = mk
        r = sys.modules.get('rapidocr')
        if r and hasattr(r, 'RapidOCR') and 'r' not in done:
            done.add('r'); K = r.RapidOCR; oc = K.__call__
            def call(self, *a, **k): C['ocr'] += 1; return oc(self, *a, **k)
            K.__call__ = call
        if time.time() - last > 1:
            last = time.time(); json.dump(C, open(os.environ['BENCH_OUT'], 'w'))
        time.sleep(0.002 if time.time() - T0 < 12 else 0.5)
threading.Thread(target=patch, daemon=True).start()
sys.argv = ['OH Companion.pyw', '--tray']
runpy.run_path(os.path.join(src, 'OH Companion.pyw'), run_name='__main__')
