# เวลาต่อเฟรมของ Vision แยกเป็นขั้น
import sys, os, time, ctypes; src = os.path.abspath(sys.argv[1]); sys.path.insert(0, src)
import tkinter as tk, echo_hud as E
from PIL import ImageFont, Image
if len(sys.argv) > 3: Image.core.set_blocks_max(int(sys.argv[3]))
r = tk.Tk(); r.overrideredirect(True); r.geometry('320x330+40+40'); r.update()
h = ctypes.windll.user32.GetParent(r.winfo_id()) or r.winfo_id(); L = E.LayeredWindow(h); c = {}
def F(k, z): return c.setdefault((k, z), ImageFont.truetype('segoeui.ttf', z))
R = E.EchoRenderer(src, F, 1.0); n = 300; a = b = 0
pc = time.perf_counter
for i in range(n + 60):
    vs = E.visual_state(True, 900 - i / 30, 1800); t0 = pc(); im = R.render('The Echo', '15:%02d' % (i // 30), vs, 1 / 30); t1 = pc(); ok = L.show(im, 40, 40, .88); t2 = pc()
    if i >= 60: a += t1 - t0; b += t2 - t1
    r.update()
t = pc(); 
for i in range(200): im.convert('RGBa').tobytes('raw', 'BGRa')
print(f'HALO|{sys.argv[2]}|render {a / n * 1e3:.2f} ms|show {b / n * 1e3:.2f} ms (of which premultiply-new {(pc() - t) / 200 * 1e3:.2f})|ok {ok}')

import cProfile, pstats, io
if len(sys.argv) > 4:
    p = cProfile.Profile(); p.enable()
    for i in range(300): R.render('The Echo', '14:%02d' % (i // 30), E.visual_state(True, 880 - i / 30, 1800), 1 / 30)
    p.disable(); o = io.StringIO(); pstats.Stats(p, stream=o).sort_stats('tottime').print_stats(14); print('\n'.join('PROF ' + l for l in o.getvalue().split('\n')[6:]))
