# -*- coding: utf-8 -*-
"""OH Companion — เครื่องมือเสริม Once Human จากช่อง MrSmitety รวมไว้ในโปรแกรมเดียว
  • Vision Timer   นับถอยหลังช่วง Vision ⇄ ช่วงพัก (แสดงตลอด แม้ไม่ได้เปิดเกม)
  • Thai Tooltip   ชี้ไอเทมในเกมแล้วขึ้นคำแปลไทย (ทำงานเฉพาะตอนเกมอยู่หน้าจอ)
  • Build Overlay  เช็คของที่ใส่ในหน้า Gear เทียบกับบิ้วจากเว็บ (ทำงานเฉพาะตอนเกมอยู่หน้าจอ)
ทุกโมดูลอ่านจากภาพหน้าจออย่างเดียว: ไม่อ่านหน่วยความจำเกม ไม่แก้ไฟล์เกม ไม่ส่งปุ่มเข้าเกม
สร้างโดย MrSmitety · hub.mrsmitety.com"""
VERSION = '1.1.5'
APP = 'OH Companion'
PORT = 47618
HUB = 'https://hub.mrsmitety.com'
SB_URL = 'https://ejletwoddaqdnjjqjwun.supabase.co'
SB_KEY = 'sb_publishable_uLX_CLa1meE1FxNGOaYm7g_RnvZ83u6'      # คีย์สาธารณะ (anon) ของเว็บ hub
DL_PREFIX = 'https://github.com/MrSmitety-DEV/oh-vision/releases/download/'   # อัปเดตโหลดได้จากที่นี่เท่านั้น

import os, sys, json, time, threading, queue, socket, traceback, urllib.request, webbrowser, hashlib, subprocess, shutil

IS_WIN = sys.platform == 'win32'
FROZEN = getattr(sys, 'frozen', False)
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w')
BASE = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
DATA = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 'OHCompanion')
os.makedirs(DATA, exist_ok=True)
LOG = os.path.join(DATA, 'OH Companion.log')


def log(*a):
    try:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + ' '.join(str(x) for x in a) + '\n')
    except Exception:
        pass


try:
    if os.path.getsize(LOG) > 2_000_000:
        os.remove(LOG)
except Exception:
    pass

if IS_WIN:
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

import tkinter as tk
from PIL import Image, ImageTk
import oc_ctx

# ───────────── ตั้งค่า ─────────────
SET_PATH = os.path.join(DATA, 'settings.json')
DEFAULT = {'mods': {'vision': True, 'thai': True, 'build': True}, 'first': True, 'new_seen': False,
           'autostart': False, 'flags': {}, 'home_xy': None, 'home_on_start': False}


def load_set():
    s = json.loads(json.dumps(DEFAULT))
    try:
        d = json.load(open(SET_PATH, encoding='utf-8'))
        s.update({k: v for k, v in d.items() if k != 'mods'})
        s['mods'].update(d.get('mods', {}))
    except Exception:
        pass
    return s


SET = load_set()


def save_set():
    try:
        json.dump(SET, open(SET_PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass


# ───────────── โมดูล ─────────────
MODS = [
    {'key': 'vision', 'mod': 'mod_vision', 'name': 'Vision Timer', 'logo': 'vision_logo.png', 'color': '#aa82ff', 'soft': '#b48cff', 'old_port': 47615,
     'desc': 'นับถอยหลังช่วง Vision ⇄ ช่วงพัก ลอยบนจอตลอดเวลา แม้ยังไม่ได้เปิดเกม · มีการ์ดบิ้วไว้ดูระหว่างเล่น',
     'keys': 'Ctrl+Alt+V ซ่อน/แสดง · Ctrl+Alt+L ล็อกให้คลิกทะลุ · คลิกขวาที่การ์ด = เมนู'},
    {'key': 'thai', 'mod': 'mod_thai', 'name': 'Thai Tooltip', 'logo': 'thai_tooltip.png', 'color': '#ff3c8c', 'soft': '#ff6b9a', 'old_port': 47616,
     'desc': 'ชี้ปืน เกราะ ม็อดในเกม แล้วขึ้นคำแปลไทยข้างกล่องรายละเอียด · ทำงานเฉพาะตอนเกมอยู่หน้าจอ',
     'keys': 'Ctrl+Alt+T เปิด/ปิดการแปล'},
    {'key': 'build', 'mod': 'mod_build', 'name': 'Build Overlay', 'logo': 'build_overlay.png', 'color': '#3cd26e', 'soft': '#57e08f', 'old_port': 47617, 'new': True,
     'desc': 'เลือกบิ้วจากเว็บ hub แล้วโชว์แถบเช็คในหน้า Gear ชิ้นไหนใส่ตรงบิ้วขึ้น ✓ · ทำงานเฉพาะตอนเกมอยู่หน้าจอ',
     'keys': 'Ctrl+Alt+B ซ่อน/แสดงแถบ · คลิกชื่อ MOD = คัดลอกไปค้นในเกม'},
]
BYKEY = {m['key']: m for m in MODS}

BG = '#171b22'; CARD = '#1f242c'; LINE = '#2e3541'; FG = '#e8ecf2'; DIM = '#8792a3'; TEAL = '#00dcd2'
OKC = '#3ddc84'; BAD = '#ff7a45'; WARN = '#ffd54a'
FONT = 'Leelawadee UI' if IS_WIN else 'DejaVu Sans'
SCOL = {'ok': OKC, 'bad': BAD, 'warn': WARN, 'dim': DIM}


def flag(key):
    return (SET.get('flags') or {}).get(key, 'public')


def vtuple(v):
    try:
        return tuple(int(x) for x in str(v).split('.'))
    except Exception:
        return (0,)


# ───────────── เปิดพร้อม Windows ─────────────
RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'


def set_autostart(on):
    if not (IS_WIN and FROZEN):
        return False
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE)
        if on:
            winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, f'"{sys.executable}" --tray')
        else:
            try:
                winreg.DeleteValue(k, APP)
            except FileNotFoundError:
                pass
        winreg.CloseKey(k)
        return True
    except Exception as e:
        log('autostart', e)
        return False


def make_shortcut():
    """สร้างทางลัด "OH Companion" บนเดสก์ท็อป (ชื่อมีช่องว่าง Windows จึงแสดงชื่อเต็มสองบรรทัด)"""
    if not (IS_WIN and FROZEN):
        return False
    ps = ("$d=[Environment]::GetFolderPath('Desktop');"
          "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'OH Companion.lnk'));"
          "$s.TargetPath=$env:OC_EXE;$s.WorkingDirectory=$env:OC_DIR;$s.IconLocation=$env:OC_EXE+',0';"
          "$s.Description='OH Companion by MrSmitety';$s.Save()")
    env = dict(os.environ, OC_EXE=sys.executable, OC_DIR=os.path.dirname(sys.executable))
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', ps], env=env,
                           creationflags=0x08000000, timeout=20, capture_output=True)
        log('shortcut', r.returncode, r.stderr[-300:])
        return r.returncode == 0
    except Exception as e:
        log('shortcut', e)
        return False


# ───────────── ตัวควบคุมหลัก ─────────────
class Host:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.ctl = {}          # key -> ตัวควบคุมโมดูลที่เริ่มแล้ว
        self.err = {}          # key -> ข้อความเมื่อเริ่มไม่ได้
        self.locks = {}        # จองพอร์ตของโปรแกรมตัวเดิม กันเปิดซ้อน
        self.tray = None
        self.home = None
        self.update = None     # {'ver', 'url'} เมื่อมีเวอร์ชันใหม่
        self.main_thread = threading.get_ident()
        self._toast_init()

    # ── เรียกได้จากทุกเธรด
    def call(self, fn):
        self.q.put(('call', fn))

    def toast(self, msg, ms=4000):
        if threading.get_ident() == self.main_thread:
            self._toast(msg, ms)
        else:
            self.q.put(('call', lambda: self._toast(msg, ms)))

    def refresh(self):
        self.q.put(('refresh', None))

    def report(self, preset=''):
        """เปิดหน้าต่างแจ้งปัญหา (แนบ log) · เรียกได้จากทุกเธรด"""
        self.q.put(('call', lambda: self._report(preset)))

    def suggest_report(self, why):
        """เจอปัญหาที่น่าจะต้องแจ้ง → ชวนให้ส่งรายงาน (ครั้งเดียวต่อเรื่องต่อการเปิดโปรแกรม ไม่ส่งเอง)"""
        self.q.put(('call', lambda: self._suggest(why)))

    def _report(self, preset=''):
        try:
            import oh_report
            oh_report.open_dialog(self.root, APP, VERSION, self.diag, os.path.join(BASE, 'oh_companion.ico'), preset, log)
        except Exception:
            log('report', traceback.format_exc()); webbrowser.open(HUB + '/#oh-addons')

    def diag(self):
        d = {'ส่วนที่เปิด': {k: bool(v) for k, v in SET.get('mods', {}).items()},
             'ส่วนที่เปิดไม่สำเร็จ': dict(self.err) or '-'}
        try:
            import mod_vision as V
            d['Vision'] = V.diag()
        except Exception:
            pass
        return d

    def _suggest(self, why):
        seen = self.__dict__.setdefault('_suggested', set())
        if why in seen:
            return
        seen.add(why); log('suggest report:', why)
        w = tk.Toplevel(self.root); w.overrideredirect(True); w.attributes('-topmost', True)
        w.configure(bg=BG, highlightthickness=1, highlightbackground=BAD)
        tk.Label(w, text='OH Companion เจอปัญหา', bg=BG, fg=FG, font=(FONT, -15, 'bold')).pack(anchor='w', padx=16, pady=(12, 0))
        tk.Label(w, text=why + '\nส่งรายงานพร้อม log ให้ MrSmitety ช่วยดูไหม? (ดูได้ก่อนว่าส่งอะไร)', bg=BG, fg=DIM,
                 font=(FONT, -13), justify='left', wraplength=380).pack(anchor='w', padx=16, pady=(4, 10))
        bf = tk.Frame(w, bg=BG); bf.pack(fill='x', padx=16, pady=(0, 12))
        def go():
            w.destroy(); self._report('เจอปัญหา: ' + why + '\n\n')
        for t, fn, pri in (('แจ้งปัญหา', go, True), ('ไม่เป็นไร', w.destroy, False)):
            b = tk.Label(bf, text=t, bg=TEAL if pri else CARD, fg='#0b1416' if pri else FG, font=(FONT, -13, 'bold'), padx=14, pady=5, cursor='hand2')
            b.bind('<Button-1>', lambda e, fn=fn: fn()); b.pack(side='left', padx=(0, 6))
        w.update_idletasks()
        w.geometry(f'+{self.root.winfo_screenwidth() - w.winfo_reqwidth() - 24}+{24 + 90}')
        w.after(60000, lambda: w.winfo_exists() and w.destroy())

    def show_home(self):
        self.q.put(('call', self._show_home))

    def quit(self):
        self.q.put(('call', self._quit))

    def set_enabled(self, key, on):
        if threading.get_ident() != self.main_thread:
            self.q.put(('call', lambda: self.set_enabled(key, on)))
            return
        m = BYKEY[key]
        if on and flag(key) == 'off':
            self.toast(f'{m["name"]} ปิดใช้งานชั่วคราวจากเว็บ hub'); return
        SET['mods'][key] = bool(on); save_set()
        if on and key not in self.ctl:
            self.start_mod(key)
        c = self.ctl.get(key)
        if c:
            c.set_enabled(bool(on))
        self._refresh()

    # ── ภายใน (เธรดหน้าต่าง)
    def _toast_init(self):
        w = self.toast_w = tk.Toplevel(self.root)
        w.overrideredirect(True); w.attributes('-topmost', True); w.withdraw()
        w.configure(bg=BG, highlightthickness=1, highlightbackground=TEAL)
        self.toast_l = tk.Label(w, bg=BG, fg=FG, font=(FONT, -15), padx=16, pady=10, justify='left')
        self.toast_l.pack()
        self.toast_job = None

    def _toast(self, msg, ms):
        w = self.toast_w
        self.toast_l.config(text=msg); w.update_idletasks()
        w.geometry(f'+{self.root.winfo_screenwidth() - w.winfo_reqwidth() - 24}+24')
        w.deiconify(); w.lift()
        clickthrough(w)
        if self.toast_job:
            self.root.after_cancel(self.toast_job)
        self.toast_job = self.root.after(ms, w.withdraw)

    def lock_port(self, key):
        """จองพอร์ตของโปรแกรมตัวเดิม: ถ้าจองไม่ได้ = ตัวเดิมยังเปิดอยู่"""
        if key in self.locks:
            return True
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.bind(('127.0.0.1', BYKEY[key]['old_port'])); s.listen(4)
            self.locks[key] = s
            if key == 'vision':           # ตัวเดิมเปิด → ส่ง quit มาหาเรา แล้วปิดตัวเอง: รับแล้วทิ้ง
                def eat():
                    while True:
                        try:
                            c, _ = s.accept(); c.close()
                        except Exception:
                            return
                threading.Thread(target=eat, daemon=True).start()
            return True
        except OSError:
            return False

    def start_mod(self, key):
        m = BYKEY[key]
        self.err.pop(key, None)
        try:
            if key == 'vision':
                import mod_vision as V
                for _ in range(15):            # mod_vision สั่งปิดตัวเดิมตอนโหลด รอให้ปล่อยพอร์ต
                    if self.lock_port(key):
                        break
                    time.sleep(0.1)
                V.start(self)

                class VC:
                    name = 'vision'
                    enabled = lambda s: V.ENABLED[0]
                    set_enabled = lambda s, on: V.set_enabled(on)
                    actions = lambda s: V.actions()
                    shutdown = lambda s: V.save_cfg()

                    def status(s):
                        if not V.ENABLED[0]:
                            return 'ปิดอยู่', 'dim'
                        try:
                            t = V.tip_text()
                        except Exception:
                            t = ''
                        return (t + (' · ซ่อนอยู่ (Ctrl+Alt+V)' if V.HIDDEN else ''), 'dim' if V.HIDDEN else 'ok')
                self.ctl[key] = VC()
            else:
                if not self.lock_port(key):
                    self.err[key] = (f'โปรแกรม OH {m["name"]} ตัวเดิมยังเปิดอยู่ · ปิดตัวเดิมก่อน '
                                     '(คลิกขวาไอคอนในถาด → ออก) แล้วกดสวิตช์ใหม่')
                    SET['mods'][key] = False; save_set()
                    return
                mod = __import__(m['mod'])
                self.ctl[key] = mod.start(self.root, self)
            log('started', key)
        except Exception:
            log('start', key, traceback.format_exc())
            self.err[key] = 'เปิดไม่สำเร็จ · กด "แจ้งปัญหา" ในหน้าเกี่ยวกับเพื่อส่ง log ให้ MrSmitety'
            SET['mods'][key] = False; save_set()
            self.suggest_report(f'{m["name"]} เปิดไม่สำเร็จ')

    def _refresh(self):
        for k, c in self.ctl.items():          # ซิงก์กับปุ่มลัดของแต่ละโมดูล
            try:
                SET['mods'][k] = bool(c.enabled())
            except Exception:
                pass
        if self.home:
            self.home.update_cards()
        if self.tray:
            try:
                self.tray.update_menu()
            except Exception:
                pass

    def _show_home(self):
        if not self.home:
            self.home = Home(self)
        self.home.show()

    def _quit(self):
        for c in self.ctl.values():
            try:
                c.shutdown()
            except Exception:
                pass
        save_set()
        try:
            if self.tray:
                self.tray.stop()
        except Exception:
            pass
        try:
            self.root.destroy()
        finally:
            os._exit(0)

    def pump(self):
        try:
            for _ in range(200):
                k, v = self.q.get_nowait()
                try:
                    if k == 'call':
                        v()
                    elif k == 'refresh':
                        self._refresh()
                except Exception:
                    log('host', traceback.format_exc())
        except queue.Empty:
            pass
        self.root.after(40, self.pump)

    # ── ถาด
    def start_tray(self):
        try:
            import pystray
        except Exception as e:
            log('no pystray', e); return
        I, M = pystray.MenuItem, pystray.Menu

        def run(fn):
            return lambda icon, item: self.call(fn)

        def conv(acts):
            out = []
            for a in acts:
                if a is None:
                    out.append(M.SEPARATOR)
                elif isinstance(a[1], list):
                    out.append(I(a[0], M(*conv(a[1]))))
                else:
                    lab, fn, chk = a
                    out.append(I(lab, run(fn), checked=(lambda item, chk=chk: bool(chk())) if chk else None))
            return out

        def items():
            it = [I(f'{APP} v{VERSION}', None, enabled=False),
                  I('เปิดหน้าหลัก', run(self._show_home), default=True), M.SEPARATOR]
            for m in MODS:
                k = m['key']
                if flag(k) == 'off':
                    continue
                sub = [I('เปิดใช้งาน', run(lambda k=k: self.set_enabled(k, not SET['mods'].get(k))),
                         checked=lambda item, k=k: bool(SET['mods'].get(k)))]
                c = self.ctl.get(k)
                if c:
                    try:
                        sub += [M.SEPARATOR] + conv(c.actions())
                    except Exception:
                        log('menu', k, traceback.format_exc())
                it.append(I(m['name'] + ('  (ปิด)' if not SET['mods'].get(k) else ''), M(*sub)))
            it += [M.SEPARATOR,
                   I('แจ้งปัญหา (แนบ log)', run(self._report)),
                   I('เปิดเว็บ MrSmitety Hub', lambda i, t: webbrowser.open(HUB + '/#oh-addons')),
                   I('ออกจาก OH Companion', run(self._quit))]
            return it

        try:
            img = Image.open(os.path.join(BASE, 'oh_companion.png')).convert('RGBA').resize((64, 64), Image.LANCZOS)
            self.tray = pystray.Icon('ohcompanion', img, APP, M(items))
            self.tray.run_detached()
        except Exception:
            log('tray', traceback.format_exc())

        def tip():
            try:
                t = APP
                v = self.ctl.get('vision')
                if v and SET['mods'].get('vision'):
                    t += ' · ' + v.status()[0][:50]
                self.tray.title = t
            except Exception:
                pass
            self.root.after(5000, tip)
        tip()

    # ── ค่าจากเว็บ: เวอร์ชันใหม่ + สวิตช์ฟีเจอร์ (companion_flags)
    def web_check(self):
        def job():
            try:
                r = urllib.request.urlopen(urllib.request.Request(
                    HUB + '/addons/oh-companion.json?t=%d' % time.time(), headers={'User-Agent': f'OHCompanion/{VERSION}'}), timeout=10)
                j = json.loads(r.read().decode('utf-8'))
                if vtuple(j.get('ver')) > vtuple(VERSION):
                    first = self.update is None
                    self.update = j
                    self.call(self._refresh)
                    if first and SET.get('skip_ver') != j.get('ver'):
                        self.call(lambda: UpdateDialog(self, j))
            except Exception as e:
                log('update check', e)
            try:
                req = urllib.request.Request(SB_URL + '/rest/v1/app_settings?select=value&key=eq.companion_flags',
                                             headers={'apikey': SB_KEY, 'Authorization': 'Bearer ' + SB_KEY})
                rows = json.load(urllib.request.urlopen(req, timeout=10))
                fl = json.loads(rows[0]['value']) if rows and rows[0].get('value') else {}
                if isinstance(fl, dict) and fl != SET.get('flags'):
                    SET['flags'] = {k: str(v) for k, v in fl.items() if k in BYKEY}; save_set()

                    def apply():
                        for k in BYKEY:
                            if flag(k) == 'off' and k in self.ctl:
                                self.ctl[k].set_enabled(False)
                        self._refresh()
                    self.call(apply)
            except Exception as e:
                log('flags', e)
        threading.Thread(target=job, daemon=True).start()
        self.root.after(6 * 3600 * 1000, self.web_check)


def clickthrough(win):
    if not IS_WIN:
        return
    try:
        u = ctypes.windll.user32
        h = u.GetParent(win.winfo_id()) or win.winfo_id()
        u.SetWindowLongW(h, -20, u.GetWindowLongW(h, -20) | 0x80000 | 0x20 | 0x80 | 0x08000000)
    except Exception:
        pass


# ───────────── หน้าหลัก (แบบ B · Control Center) ─────────────
# แผงสวิตช์: กดที่ไทล์ = เปิด/ปิดโปรแกรมนั้น · ปุ่ม ⋯ = ตั้งค่าของตัวนั้น · ปุ่มเฟือง = ตั้งค่ารวม
from PIL import ImageDraw, ImageOps
import tkinter.font as tkfont

T_FG2 = '#a3adbd'; T_OFF = '#9aa4b3'


def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _hex(t):
    return '#%02x%02x%02x' % tuple(max(0, min(255, int(round(v)))) for v in t)


def mix(a, b, t):
    """สี a ผสมลงบน b ด้วยสัดส่วน t (0..1)"""
    A, B = _rgb(a), _rgb(b)
    return _hex(tuple(A[i] * t + B[i] * (1 - t) for i in range(3)))


TILE = mix('#ffffff', BG, .04)
TILE_H = mix('#ffffff', BG, .07)


def dark_titlebar(win):
    if not IS_WIN:
        return
    try:
        h = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        v = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(h, 20, ctypes.byref(v), 4)
        r, g, b = _rgb(BG)
        c = ctypes.c_int(r | (g << 8) | (b << 16))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(h, 35, ctypes.byref(c), 4)
    except Exception:
        pass


class Home:
    W = 400

    def __init__(self, host):
        self.host = host
        root = host.root
        try:
            dpi = root.winfo_fpixels('1i')
        except Exception:
            dpi = 96
        self.S = max(1.0, round(dpi / 96 * 4) / 4)
        z = self.z
        w = self.w = tk.Toplevel(root)
        w.title(APP); w.configure(bg=BG); w.resizable(False, False)
        try:
            w.iconbitmap(os.path.join(BASE, 'oh_companion.ico'))
        except Exception:
            pass
        w.protocol('WM_DELETE_WINDOW', self.close)
        w.bind('<Unmap>', self.on_unmap)          # กดย่อ (_) = ซ่อนไปที่ถาด ไม่ค้างใน Taskbar
        self.imgs = []; self.logos = {}
        self.f_name = tkfont.Font(family=FONT, size=-z(15), weight='bold')
        self.f_txt = tkfont.Font(family=FONT, size=-z(12))
        self.f_pill = tkfont.Font(family=FONT, size=-z(11), weight='bold')
        self.f_sm = tkfont.Font(family=FONT, size=-z(11))
        self.f_row = tkfont.Font(family=FONT, size=-z(13))
        # ตัวเลขเวลาใช้ฟอนต์เดียวกับตัวจับเวลาบนจอ (Bahnschrift) · เครื่องที่ไม่มีใช้ฟอนต์เดิม
        num = next((f for f in ('Bahnschrift SemiBold', 'Bahnschrift') if f in tkfont.families()), None)
        self.f_time = tkfont.Font(family=num or FONT, size=-z(32 if num else 30), weight='normal' if num == 'Bahnschrift SemiBold' else 'bold')
        self.IW = z(self.W - 32)                  # ความกว้างเนื้อหา
        self.hover = None; self.sheet_on = False
        body = self.body = tk.Frame(w, bg=BG); body.pack(fill='both', padx=z(16), pady=(z(12), z(14)))

        # หัว: โลโก้ ชื่อ เวอร์ชัน เฟือง
        top = tk.Frame(body, bg=BG); top.pack(fill='x', pady=(0, z(12)))
        lg = self.logo('oh_companion.png', z(30), z(8))
        if lg:
            tk.Label(top, image=lg, bg=BG).pack(side='left')
        tt = tk.Frame(top, bg=BG); tt.pack(side='left', padx=z(10))
        tk.Label(tt, text=APP, bg=BG, fg=FG, font=self.f_name).pack(anchor='w')
        tk.Label(tt, text=f'เวอร์ชัน {VERSION} · ทุกอย่างทำงานในถาด', bg=BG, fg=DIM, font=self.f_sm).pack(anchor='w')
        self.gear = tk.Canvas(top, width=z(34), height=z(34), bg=BG, highlightthickness=0, bd=0, cursor='hand2')
        self.gear.pack(side='right')
        self.gear.bind('<Button-1>', lambda e: self.toggle_sheet())
        self.gear.bind('<Enter>', lambda e: self.draw_gear(True)); self.gear.bind('<Leave>', lambda e: self.draw_gear(False))
        self.draw_gear(False)

        # แถบแจ้งอัปเดต (โชว์เมื่อมีเวอร์ชันใหม่)
        self.upd = tk.Canvas(body, width=self.IW, height=z(46), bg=BG, highlightthickness=0, bd=0, cursor='hand2')
        self.upd.bind('<Button-1>', lambda e: self.host.update and UpdateDialog(self.host, self.host.update))

        # เวลา Vision สด ๆ
        self.live = tk.Canvas(body, width=self.IW, height=z(70), bg=BG, highlightthickness=0, bd=0)
        self.live.pack(pady=(0, z(10)))

        # ไทล์ของแต่ละโปรแกรม
        self.grid = tk.Frame(body, bg=BG); self.grid.pack(fill='x')
        self.tiles = {}
        for m in MODS:
            cv = tk.Canvas(self.grid, bg=BG, highlightthickness=0, bd=0, cursor='hand2')
            k = m['key']
            cv.bind('<Button-1>', lambda e, k=k: self.tile_click(k, e))
            cv.bind('<Motion>', lambda e, k=k: self.tile_hover(k, e))
            cv.bind('<Leave>', lambda e, k=k: self.tile_hover(None, e))
            self.tiles[k] = {'cv': cv, 'm': m, 'sig': None, 'hot': [], 'img': None, 'pos': None}

        # แผงตั้งค่ารวม (กดเฟือง)
        self.sheet = tk.Canvas(body, width=self.IW, bg=BG, highlightthickness=0, bd=0)
        self.sheet.bind('<Button-1>', self.sheet_click)
        self.sheet.bind('<Motion>', self.sheet_motion)
        self.sheet.bind('<Leave>', lambda e: self.sheet_motion(None))
        self.sheet_hot = []; self.sheet_hv = None

        # ปุ่มล่าง
        self.bar = tk.Canvas(body, width=self.IW, height=z(42), bg=BG, highlightthickness=0, bd=0, cursor='hand2')
        self.bar.pack(pady=(z(12), 0))
        self.bar.bind('<Button-1>', self.bar_click)
        self.bar.bind('<Motion>', lambda e: self.draw_bar(self.bar_at(e.x)))
        self.bar.bind('<Leave>', lambda e: self.draw_bar(None))
        self.bar_hv = -1
        self.draw_bar(None)

        ft = tk.Frame(body, bg=BG); ft.pack(pady=(z(10), 0))
        tk.Label(ft, text='สร้างโดย MrSmitety ·', bg=BG, fg=DIM, font=self.f_sm).pack(side='left')
        lk = tk.Label(ft, text='hub.mrsmitety.com', bg=BG, fg=mix(TEAL, FG, .7), font=self.f_sm, cursor='hand2')
        lk.pack(side='left', padx=(z(4), 0)); lk.bind('<Button-1>', lambda e: webbrowser.open(HUB))
        self.update_cards()
        w.after(50, lambda: dark_titlebar(w))

    # ── ตัวช่วยวาด
    def z(self, n):
        return int(round(n * getattr(self, 'S', 1.0)))

    def rr(self, w, h, r, fill, outline=None, under=BG, im=None, xy=(0, 0)):
        """สี่เหลี่ยมมุมโค้งขอบเนียน (วาดใหญ่ 3 เท่าแล้วย่อ)"""
        ss = 3
        big = Image.new('RGBA', (w * ss, h * ss), (0, 0, 0, 0)); d = ImageDraw.Draw(big)
        d.rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], r * ss, fill=fill,
                            outline=outline, width=ss if outline else 0)
        sm = big.resize((w, h), Image.LANCZOS)
        if im is None:
            im = Image.new('RGB', (w, h), under)
        im.paste(sm, xy, sm)
        return im

    def circle(self, im, cx, cy, r, fill):
        ss = 3; big = Image.new('RGBA', (r * 2 * ss, r * 2 * ss), (0, 0, 0, 0))
        ImageDraw.Draw(big).ellipse([0, 0, r * 2 * ss - 1, r * 2 * ss - 1], fill=fill)
        sm = big.resize((r * 2, r * 2), Image.LANCZOS); im.paste(sm, (cx - r, cy - r), sm)

    def logo(self, fn, sz, rad=0, off=False, tk_img=True):
        key = (fn, sz, rad, off)
        if key not in self.logos:
            try:
                im = Image.open(os.path.join(BASE, fn)).convert('RGBA').resize((sz, sz), Image.LANCZOS)
                if rad:
                    mk = Image.new('L', (sz * 3, sz * 3), 0)
                    ImageDraw.Draw(mk).rounded_rectangle([0, 0, sz * 3 - 1, sz * 3 - 1], rad * 3, fill=255)
                    mk = mk.resize((sz, sz), Image.LANCZOS)
                    a = im.split()[3]; im.putalpha(Image.composite(a, Image.new('L', (sz, sz), 0), mk))
                if off:
                    g = ImageOps.grayscale(im).convert('RGBA'); g.putalpha(im.split()[3])
                    im = Image.blend(im, g, .85)
                    im.putalpha(im.split()[3].point(lambda v: int(v * .55)))
                self.logos[key] = im
            except Exception:
                self.logos[key] = None
        im = self.logos[key]
        if im is None or not tk_img:
            return im
        p = ImageTk.PhotoImage(im); self.imgs.append(p); return p

    def fit(self, text, font, width, lines):
        """ตัดข้อความให้พอดีความกว้าง ไม่เกินจำนวนบรรทัด (เกินใส่ …)"""
        out = []; ws = str(text).split(); cur = ''
        while ws:
            wd = ws[0]; t = (cur + ' ' + wd).strip()
            if font.measure(t) <= width:
                cur = t; ws.pop(0); continue
            if not cur:                                  # คำเดียวยาวเกิน ตัดตามความกว้าง
                n = len(wd)
                while n > 1 and font.measure(wd[:n]) > width:
                    n -= 1
                cur = wd[:n]; ws[0] = wd[n:]
                if not ws[0]:
                    ws.pop(0)
            out.append(cur); cur = ''
            if len(out) == lines:
                break
        if cur:
            out.append(cur)
        if ws and out:
            last = out[-1]
            while last and font.measure(last + '…') > width:
                last = last[:-1]
            out[-1] = last.rstrip() + '…'
        return '\n'.join(out)

    # ── หัว / เฟือง
    def draw_gear(self, hv):
        z = self.z; c = self.gear; c.delete('all')
        bg = mix('#ffffff', BG, .14 if self.sheet_on else (.09 if hv else .05))
        im = Image.new('RGB', (z(34), z(34)), BG); self.circle(im, z(17), z(17), z(17), bg)
        p = ImageTk.PhotoImage(im); c._p = p; c.create_image(0, 0, image=p, anchor='nw')
        c.create_text(z(17), z(17), text='⚙', fill=FG if (hv or self.sheet_on) else '#c6cdd8', font=(FONT, -z(16)))

    # ── เวลาสด
    def draw_live(self):
        z = self.z; c = self.live; W, H = self.IW, z(70)
        lab, sub, tm, col = 'Vision Timer ปิดอยู่', 'กดไทล์ Vision Timer เพื่อเปิด', '--:--', '#5d6675'
        lc, em = T_FG2, None              # สีป้าย + ตราสัญลักษณ์: ชุดเดียวกับตัวจับเวลาบนจอ (ทอง → แดงเมื่อบอสใกล้หมดเวลา)
        V = sys.modules.get('mod_vision')
        if 'vision' in self.host.ctl and V and SET['mods'].get('vision'):
            try:
                st = V.state(False)
                if st.get('off'):
                    lab, sub, tm, col = 'ตัวจับเวลาปิดอยู่ (ตั้งจากเว็บ)', '', '--:--', '#5d6675'
                else:
                    lab, sub, tm = st['label'], st['sub'], st['time']
                    col = '#ffffff'
                    H_ = V.echo_hud; q = round(H_.visual_state(st['vis'], st['left'], float(V.CFG['settings']['len']) * 60)['mix'], 1)
                    lc = '#%02x%02x%02x' % H_._lc(H_.LAB_GOLD, H_.LAB_RED, q)
                    em = (lc, getattr(V.ECHO.r, 'icon_mask', None) is not None)
                    if getattr(V, 'HIDDEN', False):
                        sub = 'ซ่อนบนจออยู่ · Ctrl+Alt+V'
            except Exception:
                pass
        sig = (lab, sub, tm, col, lc, em, W)
        if sig == getattr(c, '_sig', None):
            return
        c._sig = sig; c.delete('all')
        if not getattr(c, '_bg', None):
            c._bg = ImageTk.PhotoImage(self.rr(W, H, z(16), TILE))
        c.create_image(0, 0, image=c._bg, anchor='nw')
        x = z(16)
        if em and em[1]:
            if getattr(c, '_emk', None) != em:
                ic = z(46); mk = V.ECHO.r.icon_mask; mk = mk.crop(mk.getbbox() or (0, 0, 1, 1)); mk.thumbnail((ic, ic), Image.LANCZOS)
                im = Image.new('RGBA', mk.size, em[0]); im.putalpha(mk.point(lambda v: int(v * .8))); c._emk, c._em = em, ImageTk.PhotoImage(im)
            c.create_image(z(12) + z(23), H // 2, image=c._em); x = z(12) + z(46) + z(9)
        c.create_text(x, z(22), text=lab, fill=lc, font=self.f_row, anchor='w')
        if sub:
            c.create_text(x, z(46), text=sub, fill=DIM, font=self.f_sm, anchor='w')
        c.create_text(W - z(16), H // 2, text=tm, fill=col, font=self.f_time, anchor='e')

    # ── ไทล์
    def tile_state(self, k):
        h = self.host; m = BYKEY[k]
        on = bool(SET['mods'].get(k))
        if k in h.err:
            txt, tone = h.err[k], 'bad'
        elif not on:
            txt, tone = 'ปิดอยู่ · กดเพื่อเปิด', 'off'
        elif k in h.ctl:
            try:
                txt, tone = h.ctl[k].status()
            except Exception:
                txt, tone = '', 'dim'
        else:
            txt, tone = 'กำลังเปิด…', 'dim'
        badge = None
        if flag(k) == 'beta':
            badge = ('ทดลอง', WARN)
        elif m.get('new') and not SET.get('new_seen'):
            badge = ('ใหม่', TEAL)
        return on, txt, tone, badge

    def layout(self):
        vis = [k for k in self.tiles if flag(k) != 'off']
        small = [k for k in vis if k != 'build']
        pos = {}
        r = 0
        if len(small) == 2:
            pos[small[0]] = (r, 0, 1); pos[small[1]] = (r, 1, 1); r += 1
        elif small:
            pos[small[0]] = (r, 0, 2); r += 1
        if 'build' in vis:
            pos['build'] = (r, 0, 2)
        g = self.z(10)
        for k, t in self.tiles.items():
            p = pos.get(k)
            if p == t['pos']:
                continue
            t['pos'] = p; t['sig'] = None
            if p is None:
                t['cv'].grid_forget(); continue
            row, col, span = p
            wide = span == 2
            wd = self.IW if wide else (self.IW - g) // 2
            t['cv'].config(width=wd, height=self.z(96 if wide else 158))
            t['cv'].grid(row=row, column=col, columnspan=span, sticky='w',
                          padx=(0, g if (col == 0 and not wide) else 0), pady=(0, g))

    def draw_tile(self, k):
        t = self.tiles[k]; cv = t['cv']
        if t['pos'] is None:
            return
        z = self.z; m = t['m']; c = m.get('soft', m['color'])
        on, txt, tone, badge = self.tile_state(k)
        wide = t['pos'][2] == 2
        W, H = int(cv['width']), int(cv['height'])
        hv = self.hover[1] if self.hover and self.hover[0] == k else None
        sig = (on, txt, tone, badge, hv, W, H)
        if sig == t['sig']:
            return
        t['sig'] = sig
        base = TILE_H if hv == 'body' else TILE
        rest = on and tone == 'sleep'                # เกมไม่ได้เปิด: ไทล์หรี่ลง ป้ายขึ้น "พัก"
        fill = mix(c, base, .05 if rest else .14) if on else base
        edge = mix(c, BG, .22 if rest else .45) if on else (mix('#ffffff', BG, .10) if hv == 'body' else base)
        im = self.rr(W, H, z(18), fill, edge)
        hot = []
        ic = z(38)
        ix, iy = (z(16), (H - ic) // 2) if wide else (z(14), z(14))
        lg = self.logo(m['logo'], ic, z(10), off=not on, tk_img=False)
        if lg:
            im.paste(lg, (ix, iy), lg)
        mr = z(13)
        mx, my = (W - z(16) - mr, H // 2) if wide else (W - z(10) - mr, z(10) + mr)
        self.circle(im, mx, my, mr, mix('#000000', fill, .22 if hv == 'more' else .12))
        hot.append(('more', mx - mr, my - mr, mx + mr, my + mr))
        # ปุ่มเลือกบิ้ว
        pick = None
        if k == 'build':
            pw = self.f_pill.measure('เลือกบิ้ว') + z(22); ph = z(28)
            px1 = (mx - mr - z(8)) if wide else (W - z(14)); px0 = px1 - pw
            py0 = (H - ph) // 2 if wide else H - z(14) - ph
            self.rr(pw, ph, ph // 2, mix(c, fill, .34 if hv == 'pick' else .22), im=im, xy=(px0, py0))
            hot.append(('pick', px0, py0, px1, py0 + ph)); pick = (px0, py0, pw, ph)
        # ป้ายเปิด/ปิด
        pill = 'พัก' if rest else 'เปิด' if on else 'ปิด'
        pw = self.f_pill.measure(pill) + z(18); ph = z(20)
        tx = ix + ic + z(14) if wide else z(14)
        py = z(62) if wide else H - z(14) - ph
        self.rr(pw, ph, ph // 2, mix(c, fill, .28) if rest else c if on else mix('#ffffff', fill, .07), im=im, xy=(tx, py))
        bx = tx + pw + z(6)
        if badge:
            bw = self.f_pill.measure(badge[0]) + z(18)
            self.rr(bw, ph, ph // 2, mix(badge[1], fill, .85), im=im, xy=(bx, py))
        p = ImageTk.PhotoImage(im); t['img'] = p
        cv.delete('all'); cv.create_image(0, 0, image=p, anchor='nw')
        cv.create_text(mx, my - z(1), text='⋯', fill=FG if on else T_OFF, font=(FONT, -z(14), 'bold'))
        if pick:
            cv.create_text(pick[0] + pick[2] // 2, pick[1] + pick[3] // 2, text='เลือกบิ้ว',
                           fill=mix(c, '#ffffff', .55), font=self.f_pill)
        cv.create_text(tx + pw // 2, py + ph // 2, text=pill, fill=mix(c, '#ffffff', .55) if rest else '#0b0d12' if on else T_OFF, font=self.f_pill)
        if badge:
            cv.create_text(bx + bw // 2, py + ph // 2, text=badge[0], fill='#14110a', font=self.f_pill)
        # ชื่อ + สถานะ
        if tone == 'bad':
            scol = mix(BAD, '#ffffff', .8)
        elif tone == 'warn':
            scol = mix(WARN, '#ffffff', .8)
        elif on and tone != 'off':
            scol = mix(c, '#ffffff', .7) if tone == 'ok' else T_FG2
        else:
            scol = T_FG2 if on else '#7d8797'
        if wide:
            right = (pick[0] if pick else mx - mr) - z(10)
            cv.create_text(tx, z(18), text=m['name'], fill='#ffffff' if on else T_OFF, font=self.f_name, anchor='nw')
            cv.create_text(tx, z(40), text=self.fit(txt, self.f_txt, right - tx, 1), fill=scol, font=self.f_txt, anchor='nw')
        else:
            cv.create_text(z(14), z(62), text=m['name'], fill='#ffffff' if on else T_OFF, font=self.f_name, anchor='nw')
            cv.create_text(z(14), z(84), text=self.fit(txt, self.f_txt, W - z(28), 2), fill=scol, font=self.f_txt,
                           anchor='nw', justify='left')
        t['hot'] = hot

    def hit(self, k, x, y):
        for name, x0, y0, x1, y1 in self.tiles[k]['hot']:
            if x0 - 4 <= x <= x1 + 4 and y0 - 4 <= y <= y1 + 4:
                return name
        return 'body'

    def tile_hover(self, k, e):
        new = (k, self.hit(k, e.x, e.y)) if k else None
        if new != self.hover:
            old = self.hover; self.hover = new
            for kk in {x[0] for x in (old, new) if x}:
                self.draw_tile(kk)

    def tile_click(self, k, e):
        part = self.hit(k, e.x, e.y)
        cv = self.tiles[k]['cv']
        if part == 'more':
            self.menu(k, cv.winfo_rootx() + e.x - self.z(120), cv.winfo_rooty() + e.y + self.z(14))
        elif part == 'pick':
            self.pick()
        else:
            self.host.set_enabled(k, not bool(SET['mods'].get(k)))
            self.update_cards()

    def pick(self):
        if 'build' not in self.host.ctl:
            self.host.set_enabled('build', True)
        c = self.host.ctl.get('build')
        if c:
            c.pick()

    def menu(self, k, x, y):
        c = self.host.ctl.get(k)
        mn = tk.Menu(self.w, tearoff=0, font=(FONT, -self.z(13)), bg=CARD, fg=FG, activebackground=LINE,
                     activeforeground=FG, bd=0, relief='flat')
        mn.add_command(label='  ' + BYKEY[k]['keys'], state='disabled')
        mn.add_separator()
        if not c:
            mn.add_command(label='     เปิดสวิตช์ก่อนถึงจะตั้งค่าได้ (กดที่ไทล์)', state='disabled')
        else:
            def fill(menu, acts):
                for a in acts:
                    if a is None:
                        menu.add_separator()
                    elif isinstance(a[1], list):
                        sub = tk.Menu(menu, tearoff=0, font=(FONT, -self.z(13)), bg=CARD, fg=FG, activebackground=LINE,
                                      activeforeground=FG, bd=0, relief='flat')
                        fill(sub, a[1]); menu.add_cascade(label='     ' + a[0], menu=sub)
                    else:
                        lab, fn, chk = a
                        on = bool(chk()) if chk else False
                        menu.add_command(label=('  ✓  ' if on else '     ') + lab,
                                         command=lambda fn=fn: (fn(), self.host.refresh()))
            fill(mn, c.actions())
        mn.tk_popup(x, y)

    # ── แผงตั้งค่ารวม
    def sheet_rows(self):
        st = 'มีเวอร์ชันใหม่ ' + str(self.host.update.get('ver')) if self.host.update else 'ล่าสุดแล้ว'
        return [
            ('auto', 'เปิด OH Companion พร้อม Windows', ('sw', bool(SET.get('autostart')), FROZEN)),
            ('hos', 'เปิดหน้านี้ทุกครั้งที่เปิดโปรแกรม', ('sw', bool(SET.get('home_on_start')), True)),
            ('lnk', 'ทางลัดบนเดสก์ท็อป', ('btn', 'สร้างทางลัด')),
            ('upd', f'เวอร์ชัน {VERSION} · {st}', ('btn', 'อัปเดต' if self.host.update else 'เกี่ยวกับ')),
        ]

    def draw_sheet(self):
        z = self.z; c = self.sheet; rows = self.sheet_rows()
        RH = z(46); W = self.IW; H = RH * len(rows) + z(10) + z(30)
        c.config(height=H)
        im = self.rr(W, H - z(30), z(16), TILE)
        full = Image.new('RGB', (W, H), BG); full.paste(im, (0, 0))
        hot = []
        d = ImageDraw.Draw(full)
        for i, (key, lab, ctl) in enumerate(rows):
            y = z(5) + i * RH
            if i:
                d.line([z(14), y, W - z(14), y], fill=mix('#ffffff', TILE, .07))
            if ctl[0] == 'sw':
                on, en = ctl[1], ctl[2]
                sw, sh = z(42), z(24); x0 = W - z(14) - sw; y0 = y + (RH - sh) // 2
                col = (mix(TEAL, TILE, .8) if on else '#3a4252') if en else '#2a303b'
                self.rr(sw, sh, sh // 2, col, im=full, xy=(x0, y0))
                kx = x0 + (sw - sh // 2 - z(1) if on else sh // 2 + z(1))
                self.circle(full, kx, y0 + sh // 2, sh // 2 - z(3), '#ffffff' if en else '#5b6672')
                hot.append((key, x0 - z(200), y, W, y + RH))
            else:
                bw = self.f_pill.measure(ctl[1]) + z(24); bh = z(28); x0 = W - z(14) - bw; y0 = y + (RH - bh) // 2
                hv = self.sheet_hv == key
                self.rr(bw, bh, bh // 2, mix('#ffffff', TILE, .14 if hv else .08), im=full, xy=(x0, y0))
                hot.append((key, x0, y0, x0 + bw, y0 + bh))
        p = ImageTk.PhotoImage(full); c._p = p
        c.delete('all'); c.create_image(0, 0, image=p, anchor='nw')
        for i, (key, lab, ctl) in enumerate(rows):
            y = z(5) + i * RH + RH // 2
            dis = ctl[0] == 'sw' and not ctl[2]
            c.create_text(z(16), y, text=lab, fill='#6b7482' if dis else FG, font=self.f_row, anchor='w')
            if ctl[0] == 'btn':
                h = [x for x in hot if x[0] == key][0]
                c.create_text((h[1] + h[3]) // 2, (h[2] + h[4]) // 2, text=ctl[1], fill=FG, font=self.f_pill)
        c.create_text(z(4), H - z(14), text='ปิดหน้าต่างนี้ได้ โปรแกรมยังทำงานอยู่ที่ไอคอนในถาด (มุมขวาล่าง)',
                      fill=DIM, font=self.f_sm, anchor='w')
        self.sheet_hot = hot

    def sheet_at(self, x, y):
        for key, x0, y0, x1, y1 in self.sheet_hot:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return key
        return None

    def sheet_motion(self, e):
        k = self.sheet_at(e.x, e.y) if e else None
        self.sheet.config(cursor='hand2' if k else '')
        if k != self.sheet_hv:
            self.sheet_hv = k; self.draw_sheet()

    def sheet_click(self, e):
        k = self.sheet_at(e.x, e.y)
        if k == 'auto':
            if FROZEN:
                self.toggle_auto(not SET.get('autostart'))
        elif k == 'hos':
            SET['home_on_start'] = not SET.get('home_on_start'); save_set()
        elif k == 'lnk':
            self.shortcut()
        elif k == 'upd':
            if self.host.update:
                UpdateDialog(self.host, self.host.update)
            else:
                self.about()
        if k:
            self.draw_sheet()

    def toggle_sheet(self, on=None):
        self.sheet_on = (not self.sheet_on) if on is None else on
        if self.sheet_on:
            self.draw_sheet(); self.sheet.pack(pady=(self.z(2), 0), before=self.bar)
        else:
            self.sheet.pack_forget()
        self.draw_gear(False)

    # ── ปุ่มล่าง
    def bar_at(self, x):
        return 0 if x < (self.IW - self.z(8)) // 2 else 1

    def draw_bar(self, hv):
        z = self.z; W, H = self.IW, z(42); bw = (W - z(8)) // 2
        if hv == self.bar_hv and getattr(self.bar, '_p', None):
            return
        self.bar_hv = hv
        im = Image.new('RGB', (W, H), BG)
        self.rr(bw, H, z(12), mix('#ffffff', BG, .10 if hv == 0 else .055), im=im, xy=(0, 0))
        self.rr(bw, H, z(12), '#ffffff' if hv == 1 else FG, im=im, xy=(W - bw, 0))
        p = ImageTk.PhotoImage(im); self.bar._p = p
        self.bar.delete('all'); self.bar.create_image(0, 0, image=p, anchor='nw')
        self.bar.create_text(bw // 2, H // 2, text='ออกจากโปรแกรม', fill=FG, font=self.f_row)
        self.bar.create_text(W - bw // 2, H // 2, text='ซ่อนไปที่ถาด', fill='#0b0d12', font=(FONT, -z(13), 'bold'))

    def bar_click(self, e):
        if self.bar_at(e.x) == 0:
            self.host._quit()
        else:
            self.close()

    # ── อัปเดตหน้าจอ
    def draw_upd(self):
        z = self.z; c = self.upd; W, H = self.IW, z(46)
        txt = f'มีเวอร์ชันใหม่ {self.host.update.get("ver")} · ตอนนี้ใช้ {VERSION}'
        if getattr(c, '_sig', None) == txt:
            return
        c._sig = txt
        im = self.rr(W, H, z(14), mix(WARN, BG, .10), mix(WARN, BG, .40))
        bw = self.f_pill.measure('ดู / อัปเดต') + z(24); bh = z(28)
        self.rr(bw, bh, bh // 2, mix(WARN, BG, .85), im=im, xy=(W - z(9) - bw, (H - bh) // 2))
        p = ImageTk.PhotoImage(im); c._p = p
        c.delete('all'); c.create_image(0, 0, image=p, anchor='nw')
        c.create_text(z(14), H // 2, text=txt, fill=mix(WARN, '#ffffff', .75), font=self.f_txt, anchor='w')
        c.create_text(W - z(9) - bw // 2, H // 2, text='ดู / อัปเดต', fill='#1a1400', font=self.f_pill)

    def update_cards(self):
        self.layout()
        for k in self.tiles:
            self.draw_tile(k)
        self.draw_live()
        if self.host.update:
            self.draw_upd()
            if not self.upd.winfo_manager():
                self.upd.pack(pady=(0, self.z(10)), before=self.live)
        if self.sheet_on:
            self.draw_sheet()

    def tick(self):
        if self.w.winfo_viewable():
            self.update_cards()
            self.w.after(1000, self.tick)

    def show(self):
        w = self.w
        w.deiconify()
        xy = SET.get('home_xy')
        w.update_idletasks()
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        if not xy or not (0 <= xy[0] < sw - 80 and 0 <= xy[1] < sh - 80):
            xy = [(sw - w.winfo_reqwidth()) // 2, max(20, (sh - w.winfo_reqheight()) // 2)]
        w.geometry('+%d+%d' % tuple(xy))
        w.lift(); w.focus_force()
        self.update_cards()
        w.after(1000, self.tick)
        if os.environ.get('OC_UITEST'):                 # ใช้ตอนทดสอบบน CI: เปิดแผงตั้งค่าให้ถ่ายภาพ
            w.after(int(os.environ['OC_UITEST']) * 1000, lambda: self.toggle_sheet(True))

    def close(self):
        try:
            SET['home_xy'] = [self.w.winfo_x(), self.w.winfo_y()]
        except Exception:
            pass
        SET['new_seen'] = True; save_set()
        self.w.withdraw()
        if not SET.get('tray_tip_shown'):
            SET['tray_tip_shown'] = True; SET['first'] = False; save_set()
            self.host.toast('OH Companion ซ่อนไปที่ถาดแล้ว (มุมขวาล่าง ถ้าไม่เห็นดูในลูกศร ^)\nคลิกไอคอน OH เพื่อเปิดหน้านี้อีกครั้ง', 6000)

    def shortcut(self):
        if not FROZEN:
            self.host.toast('ใช้ได้เฉพาะตอนเปิดจากไฟล์ .exe'); return

        def job():
            ok = make_shortcut()
            self.host.toast('สร้างทางลัด "OH Companion" บนเดสก์ท็อปแล้ว\nไฟล์ .exe ตัวจริงย้ายไปเก็บที่อื่นได้ แต่ต้องสร้างทางลัดใหม่' if ok
                            else 'สร้างทางลัดไม่สำเร็จ · ลองคลิกขวาไฟล์ .exe → Show more options → Send to → Desktop', 7000)
        threading.Thread(target=job, daemon=True).start()

    def on_unmap(self, e):
        if e.widget is not self.w:
            return

        def chk():
            try:
                if self.w.state() == 'iconic':
                    self.close()
            except Exception:
                pass
        self.w.after(60, chk)

    def toggle_auto(self, on):
        if set_autostart(on):
            SET['autostart'] = on; save_set()

    def about(self):
        d = tk.Toplevel(self.w); d.title('เกี่ยวกับ ' + APP); d.configure(bg=BG); d.resizable(False, False)
        d.transient(self.w)
        d.geometry('+%d+%d' % (self.w.winfo_rootx() + 20, self.w.winfo_rooty() + 40))
        lg = self.logo('oh_companion.png', self.z(72), self.z(16))
        if lg:
            tk.Label(d, image=lg, bg=BG).pack(pady=(18, 6))
        tk.Label(d, text=f'{APP}  v{VERSION}', bg=BG, fg=FG, font=(FONT, -self.z(20), 'bold')).pack()
        tk.Label(d, text='สร้างโดย MrSmitety', bg=BG, fg=mix(TEAL, FG, .7), font=(FONT, -self.z(15), 'bold')).pack(pady=(2, 10))
        txt = ('รวม Vision Timer · Thai Tooltip · Build Overlay ไว้ในโปรแกรมเดียว\n'
               'ทุกส่วนอ่านจากภาพหน้าจออย่างเดียว ไม่แก้ไฟล์เกม ไม่อ่านหน่วยความจำ\n'
               'และไม่กดปุ่มแทนผู้เล่น · ทีมงานเกมเป็นผู้ตัดสินเรื่องโปรแกรมภายนอกเสมอ\n\n'
               'การตั้งค่าแต่ละส่วนเก็บไว้ที่ %APPDATA% (MrSmitetyVision, OHThaiTooltip,\n'
               'OHBuildOverlay, OHCompanion) · ใช้ค่าเดิมจากโปรแกรมตัวเดิมต่อได้เลย')
        tk.Label(d, text=txt, bg=BG, fg=DIM, font=(FONT, -self.z(13)), justify='center').pack(padx=24)
        bf = tk.Frame(d, bg=BG); bf.pack(pady=16)
        for t, fn in (('เปิดเว็บ hub', lambda: webbrowser.open(HUB)),
                      ('แจ้งปัญหา / สอบถาม', lambda: self.host.report()),
                      ('เปิดโฟลเดอร์ข้อมูล', lambda: os.startfile(DATA) if IS_WIN else None)):
            tk.Button(bf, text=t, command=fn, bg=CARD, fg=FG, relief='flat', font=(FONT, -self.z(12)), padx=10,
                      cursor='hand2', activebackground=LINE, activeforeground=FG).pack(side='left', padx=4)
        d.after(50, lambda: dark_titlebar(d))


# ───────────── อัปเดต ─────────────
def changes_since(j):
    """รายการเปลี่ยนแปลงทุกเวอร์ชันที่ใหม่กว่าตัวที่ใช้อยู่ (จาก oh-companion.json ช่อง changes)"""
    out = []
    for c in j.get('changes') or []:
        if vtuple(c.get('ver')) > vtuple(VERSION):
            out.append(c)
    out.sort(key=lambda c: vtuple(c.get('ver')), reverse=True)
    return out


class UpdateDialog:
    OPEN = None

    def __init__(self, host, j):
        if UpdateDialog.OPEN:
            try:
                UpdateDialog.OPEN.d.lift(); return
            except Exception:
                pass
        UpdateDialog.OPEN = self
        self.host = host; self.j = j; self.busy = False
        d = self.d = tk.Toplevel(host.root); d.title('อัปเดต ' + APP); d.configure(bg=BG); d.resizable(False, False)
        d.attributes('-topmost', True)
        try:
            d.iconbitmap(os.path.join(BASE, 'oh_companion.ico'))
        except Exception:
            pass
        d.protocol('WM_DELETE_WINDOW', self.later)
        self.img = None
        try:
            self.img = ImageTk.PhotoImage(Image.open(os.path.join(BASE, 'oh_companion.png')).convert('RGBA').resize((48, 48), Image.LANCZOS))
        except Exception:
            pass
        top = tk.Frame(d, bg=BG); top.pack(fill='x', padx=20, pady=(18, 8))
        if self.img:
            tk.Label(top, image=self.img, bg=BG).pack(side='left')
        tt = tk.Frame(top, bg=BG); tt.pack(side='left', padx=12)
        tk.Label(tt, text=f'มีเวอร์ชันใหม่ {j.get("ver")}', bg=BG, fg=FG, font=(FONT, -20, 'bold')).pack(anchor='w')
        mb = (j.get('size') or 0) / 1048576
        tk.Label(tt, text=f'ตอนนี้ใช้ {VERSION}' + (f' · ขนาดไฟล์ {mb:.0f} MB' if mb else ''), bg=BG, fg=DIM, font=(FONT, -13)).pack(anchor='w')

        box = tk.Frame(d, bg=CARD, highlightthickness=1, highlightbackground=LINE); box.pack(fill='both', padx=20, pady=4)
        t = tk.Text(box, bg=CARD, fg=FG, font=(FONT, -14), wrap='word', width=58, height=min(14, max(5, 2 + sum(1 + len(c.get('items') or []) for c in changes_since(j)))), relief='flat', bd=0,
                    padx=12, pady=10, cursor='arrow')
        t.tag_config('h', font=(FONT, -15, 'bold'), foreground=TEAL, spacing1=6, spacing3=4)
        t.tag_config('i', lmargin1=8, lmargin2=26, spacing3=3)
        tag = {'new': ('ใหม่', OKC), 'fix': ('แก้', WARN), 'change': ('ปรับ', '#8fb4ff')}
        for k, (lab, col) in tag.items():
            t.tag_config(k, foreground=col, font=(FONT, -13, 'bold'))
        ch = changes_since(j)
        if not ch:
            t.insert('end', 'ปรับปรุงและแก้ไขข้อผิดพลาดเล็กน้อย', 'i')
        for c in ch:
            t.insert('end', f'เวอร์ชัน {c.get("ver")}' + (f'  ·  {c["date"]}' if c.get('date') else '') + '\n', 'h')
            for it in c.get('items') or []:
                if isinstance(it, str):
                    kind, txt = 'change', it
                else:
                    kind, txt = it.get('type', 'change'), it.get('text', '')
                lab = tag.get(kind, tag['change'])[0]
                t.insert('end', '• ', 'i'); t.insert('end', f'[{lab}] ', kind); t.insert('end', txt + '\n', 'i')
        t.config(state='disabled')
        sb = tk.Scrollbar(box, command=t.yview); t.config(yscrollcommand=sb.set)
        t.pack(side='left', fill='both', expand=True)
        if len(ch) > 1 or sum(len(c.get('items') or []) for c in ch) > 9:
            sb.pack(side='right', fill='y')

        self.msg = tk.Label(d, text='', bg=BG, fg=DIM, font=(FONT, -13)); self.msg.pack(anchor='w', padx=20, pady=(8, 0))
        self.bar = tk.Canvas(d, width=500, height=8, bg=CARD, highlightthickness=0)
        bf = tk.Frame(d, bg=BG); bf.pack(fill='x', padx=20, pady=(8, 18))
        self.b_up = tk.Button(bf, text='อัปเดตเลย', command=self.go, bg=TEAL, fg='#052322', relief='flat',
                              font=(FONT, -14, 'bold'), padx=16, pady=4, cursor='hand2', activebackground='#33e6de')
        self.b_up.pack(side='right')
        self.b_later = tk.Button(bf, text='ไว้ทีหลัง', command=self.later, bg=CARD, fg=FG, relief='flat', font=(FONT, -13),
                                 padx=12, pady=4, cursor='hand2', activebackground=LINE)
        self.b_later.pack(side='right', padx=6)
        self.b_skip = tk.Button(bf, text='ข้ามเวอร์ชันนี้', command=self.skip, bg=BG, fg=DIM, relief='flat', font=(FONT, -12),
                                cursor='hand2', activebackground=BG, activeforeground=FG)
        self.b_skip.pack(side='left')
        d.update_idletasks()
        sw, sh = d.winfo_screenwidth(), d.winfo_screenheight()
        d.geometry('+%d+%d' % ((sw - d.winfo_reqwidth()) // 2, (sh - d.winfo_reqheight()) // 3))
        d.lift(); d.focus_force()

    def close(self):
        UpdateDialog.OPEN = None
        self.d.destroy()

    def later(self):
        if not self.busy:
            self.close()

    def skip(self):
        SET['skip_ver'] = self.j.get('ver'); save_set()
        self.host.toast(f'ข้ามเวอร์ชัน {self.j.get("ver")} แล้ว · อัปเดตได้ทุกเมื่อจากแถบในหน้าหลัก', 5000)
        self.close()

    def set_prog(self, f, text):
        self.msg.config(text=text)
        self.bar.delete('all')
        self.bar.create_rectangle(0, 0, int(500 * max(0, min(1, f))), 8, fill=TEAL, outline='')

    def go(self):
        if self.busy:
            return
        url = self.j.get('url') or ''
        # โหลดได้เฉพาะไฟล์จาก GitHub Releases ของ repo นี้ และต้องมี SHA-256 กำกับ (กันกรณีไฟล์ JSON บนเว็บถูกแก้ให้ชี้ไปไฟล์อื่น)
        if not (FROZEN and IS_WIN and url.startswith(DL_PREFIX) and '..' not in url
                and len(self.j.get('sha256') or '') == 64):
            webbrowser.open(HUB + '/#oh-addons'); self.close(); return
        self.busy = True
        for b in (self.b_up, self.b_later, self.b_skip):
            b.config(state='disabled')
        self.bar.pack(padx=20, pady=(4, 0), before=self.b_up.master)
        self.set_prog(0, 'กำลังดาวน์โหลด…')
        threading.Thread(target=self.download, args=(url,), daemon=True).start()

    def download(self, url):
        exe = sys.executable
        new = os.path.join(os.path.dirname(exe), 'OH-Companion.update.exe')
        try:
            req = urllib.request.Request(url, headers={'User-Agent': f'OHCompanion/{VERSION}'})
            r = urllib.request.urlopen(req, timeout=30)
            total = int(r.headers.get('Content-Length') or self.j.get('size') or 0)
            h = hashlib.sha256(); got = 0; last = 0
            with open(new, 'wb') as f:
                while True:
                    b = r.read(1 << 18)
                    if not b:
                        break
                    f.write(b); h.update(b); got += len(b)
                    if time.time() - last > 0.15:
                        last = time.time()
                        fr = got / total if total else 0
                        self.host.call(lambda fr=fr, got=got: self.set_prog(fr, f'กำลังดาวน์โหลด… {got / 1048576:.0f} / {total / 1048576:.0f} MB'))
            want = (self.j.get('sha256') or '').lower()
            if h.hexdigest() != want:
                os.remove(new)
                raise ValueError('ไฟล์ที่โหลดมาไม่ตรงกับต้นฉบับ (SHA-256) ลองใหม่อีกครั้ง')
            log('update downloaded', self.j.get('ver'))
            self.host.call(lambda: self.set_prog(1, 'โหลดเสร็จ กำลังเปิดเวอร์ชันใหม่…'))
            self.host.call(lambda: self.host.root.after(600, lambda: self.swap(new, exe)))
        except PermissionError:
            log('update perm', traceback.format_exc())
            self.host.call(lambda: self.fail('โฟลเดอร์ที่วางโปรแกรมไม่ให้เขียนไฟล์ · โหลดเวอร์ชันใหม่จากหน้าเว็บแทน', True))
        except Exception as e:
            log('update', traceback.format_exc())
            self.host.call(lambda e=e: self.fail(f'อัปเดตไม่สำเร็จ: {e}', False))

    def fail(self, text, web):
        self.busy = False
        self.msg.config(text=text, fg=BAD)
        for b in (self.b_up, self.b_later, self.b_skip):
            b.config(state='normal')
        if web:
            self.b_up.config(text='เปิดหน้าดาวน์โหลด', command=lambda: (webbrowser.open(HUB + '/#oh-addons'), self.close()))

    def swap(self, new, exe):
        """เปิดไฟล์ใหม่ในโหมด --finish-update: รอตัวนี้ปิด แล้วก๊อปตัวเองทับไฟล์เดิม เปิดไฟล์เดิมขึ้นมาใหม่"""
        try:
            subprocess.Popen([new, '--finish-update', exe, str(os.getpid())], close_fds=True,
                             creationflags=0x00000008 | 0x00000200)   # DETACHED_PROCESS | NEW_PROCESS_GROUP
        except Exception as e:
            log('swap', traceback.format_exc()); self.fail(f'เปิดเวอร์ชันใหม่ไม่ได้: {e}', True); return
        self.host._quit()


def finish_update(target, pid):
    """รันจากไฟล์ OH-Companion.update.exe: รอเวอร์ชันเก่าปิด → ก๊อปทับ → เปิดใหม่ → ไฟล์ใหม่จะลบตัว .update.exe ทิ้งเอง"""
    me = sys.executable
    log('finish update', me, '->', target)
    for _ in range(90):                      # ไฟล์เดิมยังถูกล็อกจนกว่าโปรแกรมเก่าปิดสนิท
        try:
            shutil.copyfile(me, target)
            break
        except Exception:
            time.sleep(0.5)
    else:
        log('finish update: copy failed, run from update file')
        subprocess.Popen([me], close_fds=True, creationflags=0x00000008); return
    subprocess.Popen([target, '--updated', me], close_fds=True, creationflags=0x00000008)


def cleanup_update(path):
    def job():
        for _ in range(40):
            try:
                if os.path.basename(path).lower() == 'oh-companion.update.exe' and os.path.exists(path):
                    os.remove(path)
                return
            except Exception:
                time.sleep(0.5)
    threading.Thread(target=job, daemon=True).start()


# ───────────── main ─────────────
def main():
    if '--finish-update' in sys.argv:
        i = sys.argv.index('--finish-update')
        finish_update(sys.argv[i + 1], sys.argv[i + 2] if len(sys.argv) > i + 2 else '')
        return
    if '--updated' in sys.argv:
        i = sys.argv.index('--updated')
        if len(sys.argv) > i + 1:
            cleanup_update(sys.argv[i + 1])
        for _ in range(20):                  # เวอร์ชันเก่าอาจยังปล่อยพอร์ตไม่ทัน
            try:
                t = socket.socket(); t.bind(('127.0.0.1', PORT)); t.close(); break
            except OSError:
                time.sleep(0.3)
    try:
        lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        lock.bind(('127.0.0.1', PORT)); lock.listen(2)
    except OSError:
        try:                                    # เปิดอยู่แล้ว → ให้ตัวที่เปิดอยู่โชว์หน้าหลัก
            s = socket.create_connection(('127.0.0.1', PORT), timeout=1); s.sendall(b'show'); s.close()
        except OSError:
            pass
        return

    log('start', VERSION, sys.version.split()[0])
    root = tk.Tk(); root.withdraw()
    root.report_callback_exception = lambda et, ev, tb: log('callback', ''.join(traceback.format_exception(et, ev, tb)))
    host = Host(root)
    if os.environ.get('OC_UITEST_REPORT'):           # ใช้ตอนทดสอบบน CI เท่านั้น: ชวนแจ้งปัญหา แล้วเปิดหน้าต่างแจ้งปัญหา
        root.after(9000, lambda: host.suggest_report('ทดสอบระบบแจ้งปัญหา'))
        root.after(14000, lambda: host.report())
    oc_ctx.MASTER = root; oc_ctx.HOST = host

    def listen():
        while True:
            try:
                c, _ = lock.accept()
                c.settimeout(2)
                if c.recv(16) == b'show':
                    host.show_home()
                c.close()
            except Exception:
                time.sleep(0.5)
    threading.Thread(target=listen, daemon=True).start()

    root.after(40, host.pump)
    host.start_tray()
    tray_only = '--tray' in sys.argv or '--updated' in sys.argv
    if '--updated' in sys.argv:
        root.after(1500, lambda: host.toast(f'อัปเดต OH Companion เป็นเวอร์ชัน {VERSION} แล้ว', 6000))
    if SET.get('first') or (SET.get('home_on_start') and not tray_only):
        host._show_home()
        SET['first'] = False; save_set()
    else:
        host.toast('OH Companion ทำงานแล้ว · คลิกไอคอนในถาดเพื่อเปิดหน้าหลัก', 4000)

    def boot():                                 # เปิดทีละโมดูล (Vision ก่อน เพราะต้องโชว์ตลอด)
        for m in MODS:
            k = m['key']
            if SET['mods'].get(k) and flag(k) != 'off':
                host.set_enabled(k, True)
        host._refresh()
    root.after(150, boot)
    root.after(3000, host.web_check)
    root.mainloop()


if __name__ == '__main__':
    try:
        main()
    except Exception:
        log('fatal', traceback.format_exc())
        try:
            from tkinter import messagebox
            messagebox.showerror(APP, 'โปรแกรมหยุดทำงาน\nดูรายละเอียดที่\n' + LOG)
        except Exception:
            pass
