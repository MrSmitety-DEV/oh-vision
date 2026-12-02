# -*- coding: utf-8 -*-
"""อัปเดตตัวเองสำหรับโปรแกรมแยก (OH-Vision / OH Thai Tooltip / OH Build Overlay) — หลักการเดียวกับ OH Companion
  • เปิดโปรแกรม (และทุก 6 ชั่วโมง) เช็คไฟล์ addons/<ชื่อ>.json บนเว็บ hub
  • มีเวอร์ชันใหม่ → หน้าต่างบอกรายการที่เปลี่ยน: อัปเดตเลย / ไว้ทีหลัง / ข้ามเวอร์ชันนี้
  • อัปเดตเลย → โหลดไฟล์จาก GitHub Releases ของ MrSmitety เท่านั้น ตรวจ SHA-256 ให้ตรง แล้วสลับไฟล์ เปิดตัวใหม่ให้เอง
ใช้:  oh_update.early(log)          # บรรทัดแรกๆ ของโปรแกรม (จัดการโหมดสลับไฟล์ แล้วปิดตัวเอง)
      oh_update.check(root, 'OH-Vision Time Tracker', VERSION, 'oh-vision.json', data_dir, quit_fn, log)
สร้างโดย MrSmitety"""
import os, sys, json, time, threading, hashlib, subprocess, shutil, urllib.request, webbrowser, traceback

HUB = 'https://hub.mrsmitety.com'
DL_PREFIX = 'https://github.com/MrSmitety-DEV/oh-vision/releases/'          # โหลดได้จากที่นี่เท่านั้น
BG = '#0d1318'; CARD = '#151d25'; LINE = '#2a3644'; FG = '#e9eef2'; DIM = '#8a96a3'; TEAL = '#00dcd2'; BAD = '#ff7a45'
OKC = '#5fe08a'; WARN = '#ffc65a'
FONT = 'Leelawadee UI' if sys.platform == 'win32' else 'DejaVu Sans'
FROZEN = getattr(sys, 'frozen', False)
IS_WIN = sys.platform == 'win32'
UPDATED_FROM = [None]          # ไฟล์ .update.exe ที่ต้องลบหลังอัปเดตเสร็จ


def vtuple(v):
    out = []
    for p in str(v or '0').split('.'):
        try: out.append(int(''.join(ch for ch in p if ch.isdigit()) or 0))
        except Exception: out.append(0)
    return tuple(out + [0] * (4 - len(out)))


def _log(log, *a):
    try: log(' '.join(str(x) for x in a))
    except Exception: pass


# ───────── ขั้นตอนสลับไฟล์ (รันก่อนอย่างอื่นในโปรแกรม)
def early(log=print):
    """--finish-update <target> <pid> : ก๊อปตัวเองทับไฟล์เดิมแล้วเปิดไฟล์เดิม จากนั้นปิด
       --updated <update_exe>         : เปิดหลังอัปเดต ลบไฟล์ .update.exe ทิ้ง (ทำในเบื้องหลัง)"""
    a = sys.argv
    if '--finish-update' in a:
        i = a.index('--finish-update')
        target = a[i + 1] if len(a) > i + 1 else ''
        me = sys.executable
        _log(log, 'finish update', me, '->', target)
        ok = False
        for _ in range(90):                       # ไฟล์เดิมถูกล็อกจนกว่าโปรแกรมเก่าปิดสนิท
            try:
                shutil.copyfile(me, target); ok = True; break
            except Exception:
                time.sleep(0.5)
        try:
            if ok: subprocess.Popen([target, '--updated', me], close_fds=True, creationflags=0x00000008)
            else: subprocess.Popen([me], close_fds=True, creationflags=0x00000008)
        except Exception:
            _log(log, 'finish update launch', traceback.format_exc())
        os._exit(0)
    if '--updated' in a:
        i = a.index('--updated')
        UPDATED_FROM[0] = a[i + 1] if len(a) > i + 1 else None
        p = UPDATED_FROM[0]

        def job():
            for _ in range(40):
                try:
                    if p and p.lower().endswith('.update.exe') and os.path.exists(p): os.remove(p)
                    return
                except Exception:
                    time.sleep(0.5)
        threading.Thread(target=job, daemon=True).start()


def _state(data_dir):
    p = os.path.join(data_dir, 'update_state.json')
    try: return p, json.load(open(p, encoding='utf-8'))
    except Exception: return p, {}


def check(root, app, version, json_name, data_dir, quit_fn, log=print, delay_ms=4000, icon=None):
    """เช็คเวอร์ชันใหม่จากเว็บ (หลังเปิด delay_ms แล้วทุก 6 ชม.) · ต้องเรียกจากเธรดหน้าต่าง"""
    shown = {'v': None}

    def run():
        def job():
            try:
                raw = urllib.request.urlopen(urllib.request.Request(
                    HUB + '/addons/%s?t=%d' % (json_name, time.time()), headers={'User-Agent': '%s/%s' % (app, version)}), timeout=10).read()
                j = json.loads(raw.decode('utf-8'))
            except Exception as e:
                _log(log, 'update check', repr(e)); return
            if vtuple(j.get('ver')) <= vtuple(version): return
            sp, st = _state(data_dir)
            if st.get('skip_ver') == j.get('ver') or shown['v'] == j.get('ver'): return
            shown['v'] = j.get('ver')
            root.after(0, lambda: Dialog(root, app, version, j, data_dir, quit_fn, log, icon))
        threading.Thread(target=job, daemon=True).start()
        root.after(6 * 3600 * 1000, run)

    if UPDATED_FROM[0]:
        root.after(1500, lambda: _toast(root, 'อัปเดต %s เป็นเวอร์ชัน %s แล้ว' % (app, version)))
    root.after(delay_ms, run)


def _toast(root, text, ms=5000):
    import tkinter as tk
    try:
        w = tk.Toplevel(root); w.overrideredirect(True); w.attributes('-topmost', True); w.configure(bg=CARD)
        tk.Label(w, text=text, bg=CARD, fg=FG, font=(FONT, 11), padx=16, pady=10).pack()
        w.update_idletasks(); sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        w.geometry('+%d+%d' % (sw - w.winfo_reqwidth() - 24, sh - w.winfo_reqheight() - 70))
        w.after(ms, w.destroy)
    except Exception: pass


def changes_since(j, version):
    out = [c for c in (j.get('changes') or []) if vtuple(c.get('ver')) > vtuple(version)]
    out.sort(key=lambda c: vtuple(c.get('ver')), reverse=True)
    return out


class Dialog:
    OPEN = None

    def __init__(self, root, app, version, j, data_dir, quit_fn, log, icon):
        import tkinter as tk
        if Dialog.OPEN:
            try: Dialog.OPEN.d.lift(); return
            except Exception: pass
        Dialog.OPEN = self
        self.tk = tk; self.root = root; self.app = app; self.version = version; self.j = j
        self.data_dir = data_dir; self.quit_fn = quit_fn; self.log = log; self.busy = False
        d = self.d = tk.Toplevel(root); d.title('อัปเดต ' + app); d.configure(bg=BG); d.resizable(False, False)
        d.attributes('-topmost', True); d.protocol('WM_DELETE_WINDOW', self.later)
        if icon:
            try: d.iconbitmap(icon)
            except Exception: pass
        top = tk.Frame(d, bg=BG); top.pack(fill='x', padx=20, pady=(18, 8))
        tk.Label(top, text='%s · มีเวอร์ชันใหม่ %s' % (app, j.get('ver')), bg=BG, fg=FG, font=(FONT, 15, 'bold')).pack(anchor='w')
        mb = (j.get('size') or 0) / 1048576
        tk.Label(top, text='ตอนนี้ใช้ %s' % version + (' · ขนาดไฟล์ %.0f MB' % mb if mb else ''), bg=BG, fg=DIM, font=(FONT, 10)).pack(anchor='w')
        box = tk.Frame(d, bg=CARD, highlightthickness=1, highlightbackground=LINE); box.pack(fill='both', padx=20, pady=4)
        ch = changes_since(j, version)
        t = tk.Text(box, bg=CARD, fg=FG, font=(FONT, 10), wrap='word', width=58,
                    height=min(14, max(4, 2 + sum(1 + len(c.get('items') or []) for c in ch))), relief='flat', bd=0, padx=12, pady=10, cursor='arrow')
        t.tag_config('h', font=(FONT, 11, 'bold'), foreground=TEAL, spacing1=6, spacing3=4)
        t.tag_config('i', lmargin1=8, lmargin2=26, spacing3=3)
        tag = {'new': ('ใหม่', OKC), 'fix': ('แก้', WARN), 'change': ('ปรับ', '#8fb4ff')}
        for k, (lab, col) in tag.items(): t.tag_config(k, foreground=col, font=(FONT, 10, 'bold'))
        if not ch: t.insert('end', 'ปรับปรุงและแก้ไขข้อผิดพลาดเล็กน้อย', 'i')
        for c in ch:
            t.insert('end', 'เวอร์ชัน %s' % c.get('ver') + ('  ·  %s' % c['date'] if c.get('date') else '') + '\n', 'h')
            for it in c.get('items') or []:
                kind, txt = ('change', it) if isinstance(it, str) else (it.get('type', 'change'), it.get('text', ''))
                t.insert('end', '• ', 'i'); t.insert('end', '[%s] ' % tag.get(kind, tag['change'])[0], kind); t.insert('end', txt + '\n', 'i')
        t.config(state='disabled'); t.pack(fill='both', expand=True)
        self.msg = tk.Label(d, text='', bg=BG, fg=DIM, font=(FONT, 10)); self.msg.pack(anchor='w', padx=20, pady=(8, 0))
        self.bar = tk.Canvas(d, width=480, height=8, bg=CARD, highlightthickness=0)
        bf = self.bf = tk.Frame(d, bg=BG); bf.pack(fill='x', padx=20, pady=(8, 18))
        self.b_up = tk.Button(bf, text='อัปเดตเลย', command=self.go, bg=TEAL, fg='#052322', relief='flat', font=(FONT, 11, 'bold'),
                              padx=16, pady=4, cursor='hand2', activebackground='#33e6de')
        self.b_up.pack(side='right')
        self.b_later = tk.Button(bf, text='ไว้ทีหลัง', command=self.later, bg=CARD, fg=FG, relief='flat', font=(FONT, 10),
                                 padx=12, pady=4, cursor='hand2', activebackground=LINE)
        self.b_later.pack(side='right', padx=6)
        self.b_skip = tk.Button(bf, text='ข้ามเวอร์ชันนี้', command=self.skip, bg=BG, fg=DIM, relief='flat', font=(FONT, 9),
                                cursor='hand2', activebackground=BG, activeforeground=FG)
        self.b_skip.pack(side='left')
        d.update_idletasks(); sw, sh = d.winfo_screenwidth(), d.winfo_screenheight()
        d.geometry('+%d+%d' % ((sw - d.winfo_reqwidth()) // 2, (sh - d.winfo_reqheight()) // 3))
        d.lift(); d.focus_force()

    def close(self):
        Dialog.OPEN = None
        try: self.d.destroy()
        except Exception: pass

    def later(self):
        if not self.busy: self.close()

    def skip(self):
        sp, st = _state(self.data_dir); st['skip_ver'] = self.j.get('ver')
        try:
            os.makedirs(self.data_dir, exist_ok=True); json.dump(st, open(sp, 'w', encoding='utf-8'))
        except Exception: pass
        self.close()

    def call(self, fn): self.root.after(0, fn)

    def set_prog(self, f, text):
        self.msg.config(text=text); self.bar.delete('all')
        self.bar.create_rectangle(0, 0, int(480 * max(0, min(1, f))), 8, fill=TEAL, outline='')

    def go(self):
        if self.busy: return
        url = self.j.get('url') or ''
        # โหลดได้เฉพาะไฟล์จาก GitHub Releases ของ repo นี้ และต้องมี SHA-256 กำกับ
        if not (FROZEN and IS_WIN and url.startswith(DL_PREFIX) and '..' not in url and len(self.j.get('sha256') or '') == 64):
            webbrowser.open(HUB + '/?p=oh-addons'); self.close(); return
        self.busy = True
        for b in (self.b_up, self.b_later, self.b_skip): b.config(state='disabled')
        self.bar.pack(padx=20, pady=(4, 0), before=self.bf)
        self.set_prog(0, 'กำลังดาวน์โหลด…')
        threading.Thread(target=self.download, args=(url,), daemon=True).start()

    def download(self, url):
        exe = sys.executable
        new = os.path.splitext(exe)[0] + '.update.exe'
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': '%s/%s' % (self.app, self.version)}), timeout=30)
            total = int(r.headers.get('Content-Length') or self.j.get('size') or 0)
            h = hashlib.sha256(); got = 0; last = 0
            with open(new, 'wb') as f:
                while True:
                    b = r.read(1 << 18)
                    if not b: break
                    f.write(b); h.update(b); got += len(b)
                    if time.time() - last > 0.15:
                        last = time.time(); fr = got / total if total else 0
                        self.call(lambda fr=fr, got=got: self.set_prog(fr, 'กำลังดาวน์โหลด… %.0f / %.0f MB' % (got / 1048576, total / 1048576)))
            if h.hexdigest() != (self.j.get('sha256') or '').lower():
                os.remove(new); raise ValueError('ไฟล์ที่โหลดมาไม่ตรงกับต้นฉบับ (SHA-256) ลองใหม่อีกครั้ง')
            _log(self.log, 'update downloaded', self.j.get('ver'))
            self.call(lambda: self.set_prog(1, 'โหลดเสร็จ กำลังเปิดเวอร์ชันใหม่…'))
            self.call(lambda: self.root.after(600, lambda: self.swap(new, exe)))
        except PermissionError:
            _log(self.log, 'update perm', traceback.format_exc())
            self.call(lambda: self.fail('โฟลเดอร์ที่วางโปรแกรมไม่ให้เขียนไฟล์ · โหลดเวอร์ชันใหม่จากหน้าเว็บแทน', True))
        except Exception as e:
            _log(self.log, 'update', traceback.format_exc())
            self.call(lambda e=e: self.fail('อัปเดตไม่สำเร็จ: %s' % e, False))

    def fail(self, text, web):
        self.busy = False; self.msg.config(text=text, fg=BAD)
        for b in (self.b_up, self.b_later, self.b_skip): b.config(state='normal')
        if web: self.b_up.config(text='เปิดหน้าดาวน์โหลด', command=lambda: (webbrowser.open(HUB + '/?p=oh-addons'), self.close()))

    def swap(self, new, exe):
        try:
            subprocess.Popen([new, '--finish-update', exe, str(os.getpid())], close_fds=True, creationflags=0x00000008 | 0x00000200)
        except Exception as e:
            _log(self.log, 'swap', traceback.format_exc()); self.fail('เปิดเวอร์ชันใหม่ไม่ได้: %s' % e, True); return
        try: self.quit_fn()
        except Exception: os._exit(0)
