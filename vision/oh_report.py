# -*- coding: utf-8 -*-
"""แจ้งปัญหาจากโปรแกรม (ใช้ร่วมกันทุกตัว: OH Companion / Vision / Thai Tooltip / Build Overlay)

• เก็บ log ของทุกโปรแกรมใน %APPDATA% (เฉพาะช่วงท้าย) + ข้อมูลเครื่องที่ช่วยหาสาเหตุ
• ตัดข้อมูลส่วนตัวออกก่อน (ชื่อผู้ใช้ Windows, ชื่อเครื่อง, อีเมล)
• ผู้ใช้ดูได้ทุกอย่างก่อนส่ง และไม่มีอะไรถูกส่งถ้าไม่กดส่งเอง
• ส่งเข้า "ข้อความผู้ใช้" ในหน้าแอดมินของ hub.mrsmitety.com (rpc app_report)

ไฟล์นี้มีสำเนาอยู่ในทุกโฟลเดอร์โปรแกรม · แก้ที่ไหนให้คัดลอกไปทุกโฟลเดอร์ด้วย
"""
import os, sys, re, json, time, threading, platform, urllib.request, urllib.error

SB_URL = 'https://ejletwoddaqdnjjqjwun.supabase.co'
SB_KEY = 'sb_publishable_uLX_CLa1meE1FxNGOaYm7g_RnvZ83u6'      # คีย์สาธารณะ (anon) ของเว็บ hub
HUB = 'https://hub.mrsmitety.com'
IS_WIN = sys.platform == 'win32'
APPDATA = os.environ.get('APPDATA') or os.path.expanduser('~')
LOG_DIRS = ['OHCompanion', 'MrSmitetyVision', 'OHThaiTooltip', 'OHBuildOverlay']
PER_LOG, TOTAL_LOG = 40_000, 180_000

BG = '#171b22'; CARD = '#1f242c'; LINE = '#2e3541'; FG = '#e8ecf2'; DIM = '#8792a3'; TEAL = '#00dcd2'
OKC = '#3ddc84'; BAD = '#ff7a45'
FONT = 'Leelawadee UI' if IS_WIN else 'DejaVu Sans'


# ─────────────────────────── ตัดข้อมูลส่วนตัว
def _secrets():
    s = set()
    for k in ('USERNAME', 'USER', 'COMPUTERNAME', 'USERDOMAIN'):
        v = os.environ.get(k)
        if v and len(v) >= 2: s.add(v)
    try: s.add(os.path.basename(os.path.expanduser('~')))
    except Exception: pass
    return sorted((x for x in s if x and x.lower() not in ('user', 'users', 'admin', 'windows')), key=len, reverse=True)

def redact(text):
    if not text: return text
    t = re.sub(r'(?i)([A-Z]:\\Users\\)[^\\/\r\n"\']+', r'\1<user>', text)
    t = re.sub(r'(?i)(/home/|/Users/)[^/\r\n"\']+', r'\1<user>', t)
    t = re.sub(r'[\w.+-]+@[\w-]+\.[\w.-]+', '<email>', t)
    for s in _secrets():
        t = re.sub(r'(?<![A-Za-z0-9])' + re.escape(s) + r'(?![A-Za-z0-9])', '<user>', t, flags=re.I)
    return t


# ─────────────────────────── ข้อมูลเครื่อง
def _screens():
    if not IS_WIN: return []
    out = []
    try:
        import ctypes
        from ctypes import wintypes as W
        u = ctypes.WinDLL('user32'); sh = None
        try: sh = ctypes.WinDLL('shcore')
        except Exception: pass
        class MI(ctypes.Structure):
            _fields_ = [('cbSize', W.DWORD), ('rcMonitor', W.RECT), ('rcWork', W.RECT), ('dwFlags', W.DWORD)]
        CB = ctypes.WINFUNCTYPE(W.BOOL, W.HMONITOR, W.HDC, ctypes.POINTER(W.RECT), W.LPARAM)
        u.GetMonitorInfoW.argtypes = [W.HMONITOR, ctypes.POINTER(MI)]
        u.EnumDisplayMonitors.argtypes = [W.HDC, ctypes.c_void_p, CB, W.LPARAM]
        def cb(hm, hdc, rc, lp):
            mi = MI(); mi.cbSize = ctypes.sizeof(MI); u.GetMonitorInfoW(hm, ctypes.byref(mi))
            r = mi.rcMonitor; dpi = None
            if sh:
                x, y = W.UINT(), W.UINT()
                if sh.GetDpiForMonitor(hm, 0, ctypes.byref(x), ctypes.byref(y)) == 0: dpi = x.value
            out.append('%dx%d at %d,%d%s%s' % (r.right - r.left, r.bottom - r.top, r.left, r.top,
                                                (' @%d%%' % round(dpi / 96 * 100)) if dpi else '', ' (หลัก)' if mi.dwFlags & 1 else ''))
            return True
        u.EnumDisplayMonitors(None, None, CB(cb), 0)
    except Exception as e:
        out.append('อ่านไม่ได้ %r' % e)
    return out

def _gpus():
    if not IS_WIN: return []
    res = []
    try:
        import ctypes
        from ctypes import wintypes as W
        class DD(ctypes.Structure):
            _fields_ = [('cb', W.DWORD), ('DeviceName', W.WCHAR * 32), ('DeviceString', W.WCHAR * 128),
                        ('StateFlags', W.DWORD), ('DeviceID', W.WCHAR * 128), ('DeviceKey', W.WCHAR * 128)]
        u = ctypes.WinDLL('user32'); i = 0
        while i < 16:
            d = DD(); d.cb = ctypes.sizeof(DD)
            if not u.EnumDisplayDevicesW(None, i, ctypes.byref(d), 0): break
            if d.DeviceString and d.DeviceString not in res and d.StateFlags & 1: res.append(d.DeviceString)
            i += 1
    except Exception: pass
    return res

def _ram_gb():
    if not IS_WIN: return None
    try:
        import ctypes
        class MS(ctypes.Structure):
            _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong), ('ullTotalPhys', ctypes.c_ulonglong),
                        ('ullAvailPhys', ctypes.c_ulonglong), ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                        ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong), ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
        m = MS(); m.dwLength = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return round(m.ullTotalPhys / 2 ** 30, 1)
    except Exception: return None

def _windows():
    try:
        if IS_WIN:
            v = sys.getwindowsversion()
            name = 'Windows 11' if v.build >= 22000 else 'Windows %s' % platform.release()
            return '%s build %d.%d.%d %s' % (name, v.major, v.minor, v.build, platform.win32_edition() or '')
    except Exception: pass
    return platform.platform()

def sysinfo(app, ver, extra=None):
    s = {'โปรแกรม': app, 'เวอร์ชัน': ver, 'แบบ': 'exe' if getattr(sys, 'frozen', False) else 'python',
         'Windows': _windows(), 'Python': platform.python_version() + (' 64-bit' if sys.maxsize > 2 ** 32 else ' 32-bit'),
         'จอ': _screens(), 'การ์ดจอ': _gpus(), 'RAM (GB)': _ram_gb(),
         'ภาษา/เขตเวลา': '%s · UTC%+.1f' % (os.environ.get('LANG') or _locale(), -time.timezone / 3600 if not time.daylight else -time.altzone / 3600),
         'เวลาเครื่อง': time.strftime('%Y-%m-%d %H:%M:%S')}
    for k, v in (extra or {}).items():
        try: json.dumps(v); s[k] = v
        except Exception: s[k] = repr(v)
    return json.loads(redact(json.dumps(s, ensure_ascii=False)))

def _locale():
    try:
        import locale; return locale.getlocale()[0] or ''
    except Exception: return ''


# ─────────────────────────── log
def collect_logs():
    parts, total = [], 0
    files = []
    for d in LOG_DIRS:
        p = os.path.join(APPDATA, d)
        try:
            for n in os.listdir(p):
                if n.lower().endswith('.log'): files.append(os.path.join(p, n))
        except Exception: pass
    files.sort(key=lambda f: os.path.getmtime(f) if os.path.exists(f) else 0, reverse=True)   # ล่าสุดก่อน
    for f in files:
        try:
            with open(f, 'rb') as fh:
                fh.seek(0, 2); size = fh.tell(); fh.seek(max(0, size - PER_LOG))
                txt = fh.read().decode('utf-8', 'replace')
            if size > PER_LOG: txt = '…(ตัดช่วงต้นออก)\n' + txt.split('\n', 1)[-1]
        except Exception as e:
            txt = '(อ่านไม่ได้ %r)' % e
        block = '===== %s =====\n%s\n' % (os.path.basename(f), txt.rstrip())
        if total + len(block) > TOTAL_LOG: break
        parts.append(block); total += len(block)
    return redact('\n'.join(parts) or '(ไม่พบไฟล์ log)')


# ─────────────────────────── ส่ง
def send(app, ver, kind, message, contact, info, logs, timeout=20):
    """คืน (True, เลขที่เรื่อง) หรือ (False, ข้อความผิดพลาดภาษาไทย)"""
    body = json.dumps({'p_app': app, 'p_ver': ver, 'p_kind': kind, 'p_message': message, 'p_contact': contact,
                       'p_sysinfo': info or {}, 'p_logs': logs or ''}, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(SB_URL + '/rest/v1/rpc/app_report', data=body, method='POST', headers={
        'apikey': SB_KEY, 'Authorization': 'Bearer ' + SB_KEY, 'Content-Type': 'application/json', 'User-Agent': '%s/%s' % (app.replace(' ', ''), ver)})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return True, json.loads(r.read().decode('utf-8') or 'null')
    except urllib.error.HTTPError as e:
        try: msg = json.loads(e.read().decode('utf-8', 'replace')).get('message') or str(e)
        except Exception: msg = str(e)
        return False, msg
    except Exception as e:
        return False, 'ต่อเน็ตไม่ได้ (%s)' % (getattr(e, 'reason', None) or e)


# ─────────────────────────── หน้าต่าง
_OPEN = [None]

def open_dialog(master, app, ver, extra=None, icon=None, preset='', log=None):
    """เปิดหน้าต่างแจ้งปัญหา · extra = การตั้งค่าที่ช่วยหาสาเหตุ (dict หรือฟังก์ชันที่คืน dict) · preset = ข้อความตั้งต้น"""
    import tkinter as tk
    if _OPEN[0] is not None:
        try: _OPEN[0].deiconify(); _OPEN[0].lift(); _OPEN[0].focus_force(); return _OPEN[0]
        except Exception: _OPEN[0] = None
    w = tk.Toplevel(master); _OPEN[0] = w
    w.title('แจ้งปัญหา · ' + app); w.configure(bg=BG); w.resizable(False, False); w.attributes('-topmost', True)
    if icon:
        try: w.iconbitmap(icon)
        except Exception: pass
    def close():
        _OPEN[0] = None
        try: w.destroy()
        except Exception: pass
    w.protocol('WM_DELETE_WINDOW', close)
    pad = tk.Frame(w, bg=BG); pad.pack(fill='both', expand=True, padx=22, pady=18)
    tk.Label(pad, text='แจ้งปัญหา / สอบถาม', bg=BG, fg=FG, font=(FONT, -20, 'bold')).pack(anchor='w')
    tk.Label(pad, text='ส่งตรงถึง MrSmitety · แนบ log ไปด้วยจะช่วยหาสาเหตุได้เร็วขึ้นมาก', bg=BG, fg=DIM, font=(FONT, -13)).pack(anchor='w', pady=(2, 12))

    kind = tk.StringVar(value='bug')
    kr = tk.Frame(pad, bg=BG); kr.pack(anchor='w', pady=(0, 8))
    kb = {}
    def setk(k):
        kind.set(k)
        for kk, b in kb.items(): b.config(bg=TEAL if kk == k else CARD, fg='#0b1416' if kk == k else FG)
    for k, t in (('bug', '🐞 เจอปัญหา'), ('question', '❓ สอบถาม'), ('idea', '💡 ไอเดีย')):
        b = tk.Label(kr, text=t, bg=CARD, fg=FG, font=(FONT, -13, 'bold'), padx=12, pady=5, cursor='hand2')
        b.pack(side='left', padx=(0, 6)); b.bind('<Button-1>', lambda e, k=k: setk(k)); kb[k] = b
    setk('bug')

    tk.Label(pad, text='เกิดอะไรขึ้น (ทำอะไรอยู่ตอนเจอ / เห็นอะไรบนจอ)', bg=BG, fg=FG, font=(FONT, -13)).pack(anchor='w')
    msg = tk.Text(pad, width=58, height=6, bg=CARD, fg=FG, insertbackground=FG, relief='flat', font=(FONT, -14), wrap='word',
                  highlightthickness=1, highlightbackground=LINE, highlightcolor=TEAL, padx=8, pady=6)
    msg.pack(fill='x', pady=(4, 10))
    if preset: msg.insert('1.0', preset)
    tk.Label(pad, text='ช่องทางติดต่อกลับ (ไม่ใส่ก็ได้) เช่น Discord, Facebook', bg=BG, fg=FG, font=(FONT, -13)).pack(anchor='w')
    contact = tk.Entry(pad, bg=CARD, fg=FG, insertbackground=FG, relief='flat', font=(FONT, -14),
                       highlightthickness=1, highlightbackground=LINE, highlightcolor=TEAL)
    contact.pack(fill='x', pady=(4, 10), ipady=5)

    attach = tk.BooleanVar(value=True)
    ar = tk.Frame(pad, bg=BG); ar.pack(fill='x')
    tk.Checkbutton(ar, text='แนบ log และข้อมูลเครื่อง (ตัดชื่อผู้ใช้/ชื่อเครื่องออกแล้ว)', variable=attach, bg=BG, fg=FG,
                   selectcolor=CARD, activebackground=BG, activeforeground=FG, font=(FONT, -13)).pack(side='left')
    pv = tk.Label(ar, text='ดูสิ่งที่จะส่ง', bg=BG, fg=TEAL, font=(FONT, -13, 'underline'), cursor='hand2'); pv.pack(side='right')

    data = {}
    def gather():
        if not data:
            ex = extra() if callable(extra) else (extra or {})
            data['info'] = sysinfo(app, ver, ex); data['logs'] = collect_logs()
        return data
    def preview(_=None):
        d = gather()
        p = tk.Toplevel(w); p.title('สิ่งที่จะส่ง'); p.configure(bg=BG); p.attributes('-topmost', True)
        if icon:
            try: p.iconbitmap(icon)
            except Exception: pass
        t = tk.Text(p, width=100, height=34, bg='#0d1016', fg=FG, relief='flat', font=('Consolas' if IS_WIN else 'DejaVu Sans Mono', -12), wrap='none')
        sy = tk.Scrollbar(p, command=t.yview); t.config(yscrollcommand=sy.set)
        sy.pack(side='right', fill='y'); t.pack(fill='both', expand=True)
        t.insert('1.0', '── ข้อมูลเครื่อง ──\n' + '\n'.join('%s: %s' % (k, ', '.join(map(str, v)) if isinstance(v, list) else v) for k, v in d['info'].items())
                 + '\n\n── log ──\n' + d['logs'])
        t.config(state='disabled'); t.see('end')
    pv.bind('<Button-1>', preview)

    st = tk.Label(pad, text='', bg=BG, fg=DIM, font=(FONT, -13), wraplength=520, justify='left'); st.pack(anchor='w', pady=(10, 0))
    br = tk.Frame(pad, bg=BG); br.pack(fill='x', pady=(12, 0))
    def mk(t, cmd, pri=False):
        b = tk.Label(br, text=t, bg=TEAL if pri else CARD, fg='#0b1416' if pri else FG, font=(FONT, -14, 'bold'), padx=18, pady=7, cursor='hand2')
        b.bind('<Button-1>', lambda e: cmd()); return b
    def do_send():
        if sb.cget('text') != 'ส่ง': return
        m = msg.get('1.0', 'end').strip()
        if len(m) < 3 and not attach.get():
            st.config(text='พิมพ์อาการสั้นๆ ก่อนส่ง', fg=BAD); return
        sb.config(text='กำลังส่ง…', bg=LINE); st.config(text='กำลังเก็บ log และส่ง…', fg=DIM)
        c = contact.get().strip(); k = kind.get(); att = attach.get()
        def job():
            try:
                d = gather() if att else {'info': {'โปรแกรม': app, 'เวอร์ชัน': ver}, 'logs': ''}
                ok, res = send(app, ver, k, m, c, d['info'], d['logs'])
            except Exception as e:
                ok, res = False, repr(e)
            if log:
                try: log('report send ok=%s %s' % (ok, res))
                except Exception: pass
            def done():
                try:
                    if ok:
                        st.config(text='ส่งแล้ว ขอบคุณครับ · เลขที่เรื่อง #%s%s' % (res, ('\nถ้าใส่ช่องทางติดต่อไว้ จะติดต่อกลับทางนั้น' if c else '')), fg=OKC)
                        sb.config(text='ส่งแล้ว ✓', bg=LINE); cb_.config(text='ปิด')
                    else:
                        st.config(text='ส่งไม่สำเร็จ: %s\nลองใหม่ หรือแจ้งทางเว็บ %s' % (res, HUB), fg=BAD); sb.config(text='ส่ง', bg=TEAL)
                except Exception: pass
            try: w.after(0, done)
            except Exception: pass
        threading.Thread(target=job, daemon=True).start()
    cb_ = mk('ยกเลิก', close); cb_.pack(side='right')
    sb = mk('ส่ง', do_send, True); sb.pack(side='right', padx=(0, 8))
    web = tk.Label(br, text='แจ้งทางเว็บแทน', bg=BG, fg=DIM, font=(FONT, -12, 'underline'), cursor='hand2'); web.pack(side='left')
    def openweb(_=None):
        import webbrowser; webbrowser.open(HUB + '/#oh-addons')
    web.bind('<Button-1>', openweb)

    w.update_idletasks()
    try:
        sw, sh_ = w.winfo_screenwidth(), w.winfo_screenheight()
        w.geometry('+%d+%d' % ((sw - w.winfo_reqwidth()) // 2, max(20, (sh_ - w.winfo_reqheight()) // 3)))
    except Exception: pass
    msg.focus_set()
    return w


if __name__ == '__main__':      # ทดสอบ: python oh_report.py → เปิดหน้าต่าง (ไม่ส่งจนกว่าจะกด)
    import tkinter as tk
    r = tk.Tk(); r.withdraw()
    d = open_dialog(r, 'OH Companion', 'test', {'ทดสอบ': True})
    d.protocol('WM_DELETE_WINDOW', r.destroy)
    r.mainloop()
