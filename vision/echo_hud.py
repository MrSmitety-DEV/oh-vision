# echo_hud.py — หน้าตาใหม่ของตัวจับเวลา The Echo (แบบ Halo ไม่มีกรอบ)
# ใช้ร่วมกันใน OH-Vision Time Tracker และ OH Companion
#
#   Max     : ไอคอนบอสหายใจไล่เฉดสี ทอง→แดง, แสงเรือง, ตัวโน้ต Vision ลอย (วาด ~30 เฟรม/วินาที)
#   Classic : ไอคอนนิ่ง ไม่มีเอฟเฟกต์ (วาดวินาทีละครั้ง) สำหรับคอมไม่แรง
#
#   ช่วงเวลา (นับจากเวลาที่เหลือ left):
#     rest : รอบอส (จาง)
#     soon : 60 วิก่อนบอสเกิด → ความสว่างไล่ขึ้นแบบต่อเนื่อง จนสว่างสุดตอนบอสเกิด
#     boss : บอสเกิดแล้ว → หายใจ (เริ่มที่จุดสว่างสุด) สีค่อยๆ จากทองเป็นแดง ถึงแดงเต็มตอนเหลือ 60 วิ
#     end  : 10 วิสุดท้ายหายใจเร็วขึ้นเท่าตัว
#   เสียง: บอสเกิดใน 60/30/10 วิ, บอสจะหมดใน 60 วิ, หัวใจเต้นตรงจังหวะหายใจช่วง 30 วิสุดท้าย, ตูมตอนหมดเวลา

import math, os, random, struct, sys, tempfile, threading, time, wave, array
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

GOLD = ((110, 60, 10), (242, 173, 60), (255, 244, 212))
RED = ((106, 10, 24), (240, 52, 76), (255, 219, 224))
LAB_GOLD, LAB_RED = (241, 215, 156), (255, 179, 189)
BREATH_SLOW, BREATH_FAST = 2.4, 1.2      # วินาทีต่อรอบหายใจ (ปกติ / 10 วิสุดท้าย)


def _lerp(a, b, t): return a + (b - a) * t
def _lc(c1, c2, t): return tuple(int(round(_lerp(c1[i], c2[i], t))) for i in range(3))
_MUL = {}
def _mul(m):
    """ตารางคูณความสว่าง 0–255 ด้วย m (จำไว้ ไม่ต้องคำนวณใหม่ทุกเฟรม) · ละเอียด 1/512"""
    k = int(m * 512 + 0.5)
    t = _MUL.get(k)
    if t is None: t = _MUL[k] = [min(255, v * k >> 9) for v in range(256)]
    return t
_W1 = [i / 255.0 / 0.45 for i in range(256) if i / 255.0 < 0.45]
_W2 = [(i / 255.0 - 0.45) / 0.55 for i in range(256) if i / 255.0 >= 0.45]


# ─────────────────────────── เวลา → ค่าภาพ
def visual_state(vis, left, L, quality='max'):
    """คืน dict: ph, br (0..1 ความสว่าง), mix (0..1 ทอง→แดง), cycles (จำนวนรอบหายใจที่ผ่าน), d"""
    if not vis:
        if left <= 60:
            return {'ph': 'soon', 'br': 1.0 if quality == 'classic' else max(0.0, 1 - left / 60.0), 'mix': 0.0, 'cycles': None, 'd': None}
        return {'ph': 'rest', 'br': 0.15 if quality == 'classic' else 0.0, 'mix': 0.0, 'cycles': None, 'd': None}
    e = max(0.0, L - left)
    cut = max(0.0, L - 10)
    if e <= cut: cycles, d = e / BREATH_SLOW, BREATH_SLOW
    else: cycles, d = cut / BREATH_SLOW + (e - cut) / BREATH_FAST, BREATH_FAST
    frac = cycles % 1.0                       # 0 = จุดสว่างสุด (เริ่มที่สว่างสุดต่อจากช่วงใกล้เกิด)
    br = 0.25 + 0.75 * (0.5 + 0.5 * math.cos(2 * math.pi * frac))
    mix = min(1.0, e / max(1.0, L - 60))
    if quality == 'classic': br, mix = 1.0, (1.0 if left <= 60 else 0.0)
    return {'ph': 'end' if left <= 10 else 'boss', 'br': br, 'mix': mix, 'cycles': cycles, 'd': d}


# ─────────────────────────── อนุภาคตัวโน้ต
class Notes:
    def __init__(self, sprites, scale):
        self.sp = sprites; self.s = scale; self.ps = []
    def update(self, dt, ph, cx, cy, rim):
        rate = {'rest': 0.0, 'soon': 0.10, 'boss': 0.30, 'end': 0.42}.get(ph, 0) * 0.12 * 60  # ต่อวินาที
        n = rate * dt
        while n > 0:
            if random.random() < n: self._spawn(cx, cy, rim)
            n -= 1
        keep = []
        for p in self.ps:
            p['l'] += dt
            if p['l'] > p['L']: continue
            p['w'] += 1.5 * dt
            p['x'] += (p['vx'] + math.sin(p['w']) * 0.35) * 60 * dt * self.s
            p['y'] += p['vy'] * 60 * dt * self.s
            keep.append(p)
        self.ps = keep
    def _spawn(self, cx, cy, rim):
        a = random.random() * math.tau
        x = cx + math.cos(a) * rim * (0.9 + random.random() * 0.3)
        y = cy + 10 * self.s + math.sin(a) * rim * 0.75
        side = -1 if x < cx else 1
        self.ps.append({'x': x + side * 15 * self.s, 'y': y + 5 * self.s, 'vx': side * (0.15 + random.random() * 0.25),
                        'vy': -(0.45 + random.random() * 0.35) / 2, 'l': 0.0, 'L': 3.3 + random.random() * 1.4,
                        'img': random.randrange(len(self.sp)), 'w': random.random() * 6.28,
                        'rot': (random.random() - 0.5) * 30, 'sz': 0.8 + random.random() * 0.45})
    def draw(self, im):
        for p in self.ps:
            a = math.sin(math.pi * p['l'] / p['L'])
            if a <= 0.02: continue
            src = self.sp[p['img']]
            sc = 0.48 * p['sz'] * self.s
            w, h = max(1, int(src.width * sc)), max(1, int(src.height * sc))
            spr = src.resize((w, h), Image.BILINEAR).rotate(p['rot'] + math.sin(p['w']) * 8, Image.BILINEAR, expand=True)
            if a < 0.98: spr.putalpha(spr.getchannel(3).point(_mul(a)))
            im.alpha_composite(spr, (int(p['x'] - spr.width / 2), int(p['y'] - spr.height / 2)))


# ─────────────────────────── ตัววาด
class EchoRenderer:
    BASE_W, BASE_H = 320, 330

    def __init__(self, res_dir, font_fn, scale=1.0):
        self.res = res_dir; self.F = font_fn; self._buf = None
        try: Image.core.set_blocks_max(4)              # ให้ Pillow เก็บหน่วยความจำภาพเล็กๆ ไว้ใช้ซ้ำ ไม่ต้องขอใหม่ทุกเฟรม (เร็วขึ้น ~20%)
        except Exception: pass
        self.set_scale(scale)

    def _asset(self, n):
        for d in (os.path.join(self.res, 'echo_assets'), self.res):
            p = os.path.join(d, n)
            if os.path.exists(p): return Image.open(p).convert('RGBA')
        raise FileNotFoundError(n)

    def set_scale(self, scale):
        s = self.s = scale
        self.W, self.H = int(self.BASE_W * s), int(self.BASE_H * s)
        ic = self._asset('boss_icon.png')
        box = int(132 * s); ic.thumbnail((box, box), Image.LANCZOS)
        self.icon_mask = ic.split()[3]
        iw, ih = ic.size; self.iw, self.ih = iw, ih
        self.cx, self.cy = self.W // 2, int(150 * s)
        # ไล่เฉดแนวเฉียง 160° (0 = มุมบนสว่าง, 255 = ล่างเข้ม)
        ramp = Image.new('L', (iw, ih)); px = ramp.load()
        for y in range(ih):
            for x in range(iw):
                px[x, y] = max(0, min(255, int(((y / ih) * 0.85 + (1 - x / iw) * 0.25) / 1.1 * 255)))
        self.ramp = ramp
        dark = Image.new('RGBA', (iw, ih), (26, 20, 12, 255)); dark.putalpha(self.icon_mask)
        tint = Image.new('RGBA', (iw, ih), (216, 201, 173, 0)); tint.putalpha(self.icon_mask.point(lambda v: int(v * 0.26)))
        self.base = Image.alpha_composite(dark, tint)
        pad = int(30 * s)
        gm = Image.new('L', (iw + pad * 2, ih + pad * 2)); gm.paste(self.icon_mask, (pad, pad))
        self.glow_mask = gm.filter(ImageFilter.GaussianBlur(12 * s)); self.glow_pad = pad
        ar = int((max(iw, ih) / 2 + 30 * s)); self.aura_r = ar
        aura = Image.new('L', (ar * 2, ar * 2)); ap = aura.load()
        for y in range(ar * 2):
            for x in range(ar * 2):
                r = math.hypot(x - ar, y - ar) / ar
                ap[x, y] = int(255 * 0.36 * max(0.0, 1 - r / 0.62) ** 1.6) if r < 0.62 else 0
        self.aura = aura
        self.shadow = Image.new('RGBA', (iw, ih), (0, 0, 0, 0)); self.shadow.putalpha(self.icon_mask.filter(ImageFilter.GaussianBlur(7 * s)).point(lambda v: int(v * 0.7)))
        sprites = []
        for c in ('blue', 'purple', 'red', 'white', 'yellow'):
            try: sprites.append(self._asset('phenomenon_cbt3_icon_note_%s.png' % c))
            except Exception: pass
        self.notes = Notes(sprites, s) if sprites else None
        self._tcache = {}

    def _lut3(self, c1, c2, c3):
        L = []
        for a, b, c in zip(c1, c2, c3):
            d, e = b - a, c - b
            L.append([int(a + d * t + 0.5) for t in _W1] + [int(b + e * t + 0.5) for t in _W2])
        return L

    def _text(self, label, tm, mix, sub):
        key = (label, tm, round(mix, 2), sub)
        if key in self._tcache: return self._tcache[key]
        s = self.s; W = self.W
        im = Image.new('RGBA', (W, int(110 * s)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        fl, fn, fs = self.F('t', int(15 * s)), self.F('n', int(54 * s)), self.F('t', int(12 * s))
        lab = _lc(LAB_GOLD, LAB_RED, mix)
        # เงาให้อ่านออกบนฉากสว่าง
        sh = Image.new('L', im.size); sd = ImageDraw.Draw(sh)
        sd.text((W / 2, 2 * s), label, font=fl, fill=255, anchor='ma')
        sd.text((W / 2, 22 * s), tm, font=fn, fill=255, anchor='ma')
        if sub: sd.text((W / 2, 84 * s), sub, font=fs, fill=255, anchor='ma')
        shadow = Image.new('RGBA', im.size, (0, 0, 0, 0)); shadow.putalpha(sh.filter(ImageFilter.GaussianBlur(3 * s)).point(lambda v: min(255, int(v * 1.6))))
        d.text((W / 2, 2 * s), label, font=fl, fill=lab + (255,), anchor='ma')
        d.text((W / 2, 22 * s), tm, font=fn, fill=(255, 255, 255, 255), anchor='ma')
        if sub: d.text((W / 2, 84 * s), sub, font=fs, fill=(170, 180, 196, 255), anchor='ma')
        num = Image.new('L', im.size); ImageDraw.Draw(num).text((W / 2, 22 * s), tm, font=fn, fill=255, anchor='ma')
        glow = num.filter(ImageFilter.GaussianBlur(9 * s))
        # รวมเงา+ตัวหนังสือเป็นชั้นเดียว และตัดขอบว่างทิ้ง → วาดแต่ละเฟรมเบาลง · (ภาพ, ตำแหน่ง) คู่กัน
        txt = Image.alpha_composite(shadow, im)
        tb = txt.getchannel(3).getbbox() or (0, 0, 1, 1); gb = glow.getbbox() or (0, 0, 1, 1)
        out = (txt.crop(tb), tb[:2], glow.crop(gb), gb[:2])
        if len(self._tcache) > 40: self._tcache.clear()
        self._tcache[key] = out
        return out

    def still(self, vs, fx=True):
        """ภาพนิ่งอยู่ไหม (รอบอส ไม่มีแสงหายใจ/ตัวโน้ตลอยค้าง) → วาดใหม่เฉพาะตอนตัวเลขเปลี่ยนก็พอ"""
        return not fx or (vs['ph'] == 'rest' and not (self.notes and self.notes.ps))

    def render(self, label, tm, vs, dt=0.0, sub='', fx=True):
        s = self.s; W, H = self.W, self.H; br, mix = vs['br'], vs['mix']
        dk, md, lt = (_lc(GOLD[i], RED[i], mix) for i in range(3))
        c1, c2, c3 = _lc(md, lt, br), _lc(dk, md, br), _lc((42, 22, 6), dk, br)
        im = self._buf                                  # ใช้ภาพเดิมซ้ำ ไม่ต้องจองหน่วยความจำใหม่ทุกเฟรม
        if im is None or im.size != (W, H): im = self._buf = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        else: im.paste((0, 0, 0, 0), (0, 0, W, H))
        iw, ih = self.iw, self.ih
        if fx:
            # แสงรอบตัว
            k = 0.94 + 0.14 * br; r = self.aura_r; sz = max(2, int(r * 2 * k))
            a = self.aura.resize((sz, sz), Image.BILINEAR).point(_mul(0.12 + 0.88 * br))
            au = Image.new('RGBA', (sz, sz), md + (0,)); au.putalpha(a)
            im.alpha_composite(au, (self.cx - sz // 2, self.cy - sz // 2))
            if self.notes:
                self.notes.update(dt, vs['ph'], self.cx, self.cy, max(iw, ih) * 0.55)
                self.notes.draw(im)                     # ตัวโน้ตอยู่หลังไอคอนเสมอ
            g = Image.new('RGBA', self.glow_mask.size, md + (0,)); g.putalpha(self.glow_mask.point(_mul(0.75 * br)))
            gx, gy = self.cx - iw // 2 - self.glow_pad, self.cy - ih // 2 - self.glow_pad
            im.alpha_composite(g, (gx, gy))
        # ตัวไอคอน
        L = self._lut3(c1, c2, c3)
        lit = Image.merge('RGB', [self.ramp.point(L[0]), self.ramp.point(L[1]), self.ramp.point(L[2])]).convert('RGBA')
        lit.putalpha(self.icon_mask.point(_mul(min(1.0, br * 1.4))))
        ico = Image.alpha_composite(self.base, lit)
        if fx:
            k = 0.985 + 0.045 * br
            if abs(k - 1) > 0.003:
                ico = ico.resize((max(1, int(iw * k)), max(1, int(ih * k))), Image.BILINEAR)
        im.alpha_composite(self.shadow, (self.cx - iw // 2, self.cy - ih // 2 + int(5 * s)))
        im.alpha_composite(ico, (self.cx - ico.width // 2, self.cy - ico.height // 2))
        # ข้อความ
        txt, tp, nglow, gp = self._text(label, tm, mix, sub)
        ty = int(222 * s)
        if fx and br > 0.05:
            gl = Image.new('RGBA', nglow.size, md + (0,)); gl.putalpha(nglow.point(_mul(0.7 * br)))
            im.alpha_composite(gl, (gp[0], ty + gp[1]))
        im.alpha_composite(txt, (tp[0], ty + tp[1]))
        return im


# ─────────────────────────── หน้าต่างโปร่งใสแบบ per-pixel (Windows)
class LayeredWindow:
    """วาดภาพ RGBA ลงหน้าต่างด้วย UpdateLayeredWindow (ขอบเนียน แสงเรืองโปร่งจริง) · ใช้ได้เฉพาะ Windows
    ใช้ WinDLL ของตัวเอง + กำหนดชนิดอาร์กิวเมนต์ครบ (กันแฮนเดิล 64 บิตเพี้ยน) และตรวจผลทุกครั้ง:
    show() คืน False ถ้าวาดไม่สำเร็จ (เหตุผลอยู่ใน self.err) ให้ฝั่งเรียกถอยไปใช้การ์ดแบบเดิมแทนจอดำ"""
    def __init__(self, hwnd):
        import ctypes
        from ctypes import wintypes as W
        self.c, self.w = ctypes, W
        u = self.u = ctypes.WinDLL('user32', use_last_error=True)
        g = self.g = ctypes.WinDLL('gdi32', use_last_error=True)
        u.GetDC.argtypes = [W.HWND]; u.GetDC.restype = W.HDC
        g.CreateCompatibleDC.argtypes = [W.HDC]; g.CreateCompatibleDC.restype = W.HDC
        g.CreateDIBSection.argtypes = [W.HDC, ctypes.c_void_p, W.UINT, ctypes.POINTER(ctypes.c_void_p), W.HANDLE, W.DWORD]
        g.CreateDIBSection.restype = W.HBITMAP
        g.SelectObject.argtypes = [W.HDC, W.HGDIOBJ]; g.SelectObject.restype = W.HGDIOBJ
        g.DeleteObject.argtypes = [W.HGDIOBJ]; g.DeleteObject.restype = W.BOOL
        u.GetWindowLongW.argtypes = [W.HWND, ctypes.c_int]; u.GetWindowLongW.restype = W.LONG
        u.SetWindowLongW.argtypes = [W.HWND, ctypes.c_int, W.LONG]; u.SetWindowLongW.restype = W.LONG
        u.IsWindow.argtypes = [W.HWND]; u.IsWindow.restype = W.BOOL
        u.UpdateLayeredWindow.argtypes = [W.HWND, W.HDC, ctypes.c_void_p, ctypes.c_void_p, W.HDC, ctypes.c_void_p,
                                          W.DWORD, ctypes.c_void_p, W.DWORD]
        u.UpdateLayeredWindow.restype = W.BOOL
        self.size = None; self.bits = None; self.hbmp = None; self.err = ''; self.ok_once = False
        self.hdc_screen = u.GetDC(None); self.hdc = g.CreateCompatibleDC(self.hdc_screen)
        if not self.hdc_screen or not self.hdc:
            raise OSError('GetDC/CreateCompatibleDC ล้มเหลว (err %d)' % ctypes.get_last_error())
        self.hwnd = None; self.set_hwnd(hwnd)

    def set_hwnd(self, hwnd):
        """Tk อาจสร้างกรอบหน้าต่างใหม่เอง (แฮนเดิลเปลี่ยน) → ตามไปใช้ตัวใหม่ และใส่ WS_EX_LAYERED ให้ทุกครั้ง"""
        GWL_EXSTYLE, WS_EX_LAYERED = -20, 0x80000
        self.hwnd = hwnd
        st = self.u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if not st & WS_EX_LAYERED: self.u.SetWindowLongW(hwnd, GWL_EXSTYLE, st | WS_EX_LAYERED)

    def _ensure(self, w, h):
        if self.size == (w, h): return
        c = self.c
        class BIH(c.Structure):
            _fields_ = [('biSize', c.c_uint32), ('biWidth', c.c_int32), ('biHeight', c.c_int32), ('biPlanes', c.c_uint16),
                        ('biBitCount', c.c_uint16), ('biCompression', c.c_uint32), ('biSizeImage', c.c_uint32),
                        ('biXPelsPerMeter', c.c_int32), ('biYPelsPerMeter', c.c_int32), ('biClrUsed', c.c_uint32), ('biClrImportant', c.c_uint32)]
        bih = BIH(c.sizeof(BIH), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        bits = c.c_void_p()
        hb = self.g.CreateDIBSection(self.hdc, c.byref(bih), 0, c.byref(bits), None, 0)
        if not hb or not bits.value:
            raise OSError('CreateDIBSection %dx%d ล้มเหลว (err %d)' % (w, h, c.get_last_error()))
        old = self.hbmp
        self.g.SelectObject(self.hdc, hb)
        if old: self.g.DeleteObject(old)
        self.hbmp, self.bits, self.size = hb, bits, (w, h)

    def show(self, img, x, y, alpha=1.0, hwnd=None):
        c, w = self.c, self.w
        if hwnd and hwnd != self.hwnd: self.set_hwnd(hwnd)
        if os.environ.get('ECHO_FAIL_ULW'):           # ใช้ทดสอบบน CI เท่านั้น: จำลองเครื่องที่วาดแบบโปร่งใสไม่ได้
            self.err = 'จำลองความผิดพลาด (ECHO_FAIL_ULW)'; return False
        if not self.u.IsWindow(self.hwnd):
            self.err = 'hwnd %r ไม่มีอยู่แล้ว' % self.hwnd; return False
        W, H = img.size; self._ensure(W, H)
        data = img.convert('RGBa').tobytes('raw', 'BGRa')                    # premultiplied alpha
        c.memmove(self.bits, data, len(data))
        class BLEND(c.Structure): _fields_ = [('op', c.c_ubyte), ('flags', c.c_ubyte), ('alpha', c.c_ubyte), ('fmt', c.c_ubyte)]
        bl = BLEND(0, 0, max(0, min(255, int(255 * alpha))), 1)
        pt, sz, src = w.POINT(int(x), int(y)), w.SIZE(W, H), w.POINT(0, 0)
        ok = self.u.UpdateLayeredWindow(self.hwnd, self.hdc_screen, c.byref(pt), c.byref(sz), self.hdc, c.byref(src), 0, c.byref(bl), 2)
        if not ok:
            self.err = 'UpdateLayeredWindow ล้มเหลว (err %d) hwnd=%r size=%dx%d' % (c.get_last_error(), self.hwnd, W, H); return False
        self.ok_once = True; self.err = ''
        return True

    @staticmethod
    def unlayer(hwnd):
        """ถอด WS_EX_LAYERED (หลังใช้ UpdateLayeredWindow แล้ว Tk ตั้ง -alpha/-transparentcolor ไม่ได้ ต้องถอดก่อน)"""
        import ctypes
        from ctypes import wintypes as W
        u = ctypes.WinDLL('user32')
        u.GetWindowLongW.argtypes = [W.HWND, ctypes.c_int]; u.GetWindowLongW.restype = W.LONG
        u.SetWindowLongW.argtypes = [W.HWND, ctypes.c_int, W.LONG]; u.SetWindowLongW.restype = W.LONG
        st = u.GetWindowLongW(hwnd, -20); u.SetWindowLongW(hwnd, -20, st & ~0x80000)


# ─────────────────────────── เสียง (สังเคราะห์เอง ไม่ต้องมีไฟล์เสียง)
SR = 22050

class _Mix:
    def __init__(self, dur): self.b = [0.0] * int(SR * dur)
    def add(self, t0, samples):
        i0 = int(t0 * SR); b = self.b; n = len(b)
        for i, v in enumerate(samples):
            j = i0 + i
            if j >= n: break
            b[j] += v
    def wav(self, gain=0.9):
        pk = max(1e-6, max(abs(v) for v in self.b)); k = min(1.0, 0.95 / pk) * gain
        a = array.array('h', (int(max(-1, min(1, v * k)) * 32767) for v in self.b))
        if sys.byteorder == 'big': a.byteswap()
        import io
        f = io.BytesIO()
        with wave.open(f, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(a.tobytes())
        return f.getvalue()

def _env(n, att, dur):
    out = []
    a = max(1, int(att * SR))
    for i in range(n):
        t = i / SR
        out.append(t / att if i < a else math.exp(-5.5 * (t - att) / max(0.01, dur)))
    return out

def _bell(f, dur=1.2, vol=0.22, sq=False):
    n = int(SR * dur); e = _env(n, 0.008, dur); out = []
    for i in range(n):
        t = i / SR; x = math.sin(math.tau * f * t)
        if sq: x = 1.0 if x >= 0 else -1.0; x *= 0.5
        out.append(vol * e[i] * (x + 0.25 * math.sin(math.tau * f * 2.01 * t)))
    return out

def _drum(f=60, vol=0.9, dur=0.45):
    n = int(SR * dur); out = []; ph = 0.0
    for i in range(n):
        t = i / SR; fr = f + (f * 1.6) * math.exp(-t / 0.03); ph += math.tau * fr / SR
        out.append(vol * math.exp(-t / (dur / 5)) * math.sin(ph))
    return out

def _noise(dur=0.08, vol=0.25):
    n = int(SR * dur); prev = 0.0; out = []
    for i in range(n):
        x = random.uniform(-1, 1); y = x - prev; prev = x          # ไฮพาสแบบง่าย
        out.append(vol * y * (1 - i / n))
    return out

def _saw(f, dur=0.22, vol=0.16):
    n = int(SR * dur); out = []
    for i in range(n):
        t = i / SR; x = 0.0
        for m in (1.0, 1.005, 0.995): x += 2 * ((f * m * t) % 1.0) - 1
        env = min(1.0, t / 0.01) * math.exp(-4.0 * t / dur)
        out.append(vol * env * x / 3)
    return out

N = {'C5': 523.25, 'E5': 659.25, 'G5': 783.99, 'C6': 1046.5, 'E6': 1318.5, 'D4': 293.66, 'F4': 349.23, 'A4': 440.0, 'D5': 587.33}

def build_sound(name):
    # เสียงเตือนแบบครั้งเดียว (ไม่เป็นจังหวะยาว) · สูงขึ้นเมื่อใกล้บอสเกิด
    if name == 's60':
        m = _Mix(1.8); m.add(0, _bell(N['G5'], 1.6, .24))
    elif name == 's30':
        m = _Mix(1.8); m.add(0, _bell(N['C6'], 1.6, .24))
    elif name == 's10':
        m = _Mix(2.4); m.add(0, _bell(N['E6'], 2.2, .26)); m.add(0, _bell(N['C6'], 2.2, .16))
    elif name == 'e60':          # บอสจะหมดใน 60 วิ: ตูม + เสียงทองเหลืองครั้งเดียว
        m = _Mix(1.4); m.add(0, _drum(48, 1.0, .7)); m.add(0, _saw(N['D5'], .9, .18)); m.add(0, _saw(N['A4'], .9, .12)); m.add(0, _noise(.12, .25))
    elif name == 'end':
        m = _Mix(1.6); m.add(0, _drum(38, 1.1, 1.2)); m.add(0, _noise(.4, .35)); m.add(0, _saw(N['D4'], .9, .2)); m.add(0, _saw(N['A4'], .9, .14))
    elif name.startswith('hb'):                       # หัวใจเต้น: hbNN = เหลือ NN วิ
        s = int(name[2:]); k = max(0.0, (30 - s) / 30.0)
        m = _Mix(0.7); m.add(0, _drum(52 + k * 10, .55 + k * .35, .3)); m.add(.13, _drum(52 + k * 10, .35 + k * .3, .25))
        if s <= 10:
            j = 10 - s; m.add(.02, _noise(.04, .18 + .02 * j)); m.add(0, _bell(440 * 2 ** (j / 12), .18, .08 + .006 * j, True))
    else:
        return None
    return m.wav()


class Sound:
    """เล่นเสียงแบบไม่บล็อก ปรับความดัง 0–100 (ทีละ 1%) หรือปิดเสียง · สร้างไฟล์เสียงครั้งแรกแล้วเก็บไว้ใน temp"""
    def __init__(self, app_name='MrSmitetyVision'):
        self.dir = os.path.join(tempfile.gettempdir(), app_name + '_sfx_v2'); os.makedirs(self.dir, exist_ok=True)
        self.vol, self.muted = 70, False
        self.lock = threading.Lock()
        threading.Thread(target=self._prebuild, daemon=True).start()
    def _path(self, name):
        p = os.path.join(self.dir, name + '.wav')
        if not os.path.exists(p):
            with self.lock:
                if not os.path.exists(p):
                    data = build_sound(name)
                    if not data: return None
                    tmp = p + '.tmp'
                    with open(tmp, 'wb') as f: f.write(data)
                    os.replace(tmp, p)
        return p
    def _prebuild(self):
        for n in ['s60', 's30', 's10', 'e60', 'end'] + ['hb%02d' % i for i in range(30, 0, -1)]:
            try: self._path(n)
            except Exception: pass
    def set_volume(self, v, muted=None):
        self.vol = max(0, min(100, int(v)))
        if muted is not None: self.muted = bool(muted)
        self._apply()
    def _apply(self):
        if sys.platform != 'win32': return
        try:
            import ctypes
            lv = int(65535 * (self.vol / 100.0) ** 2)          # ยกกำลังสอง = หูรู้สึกเป็นเส้นตรง
            ctypes.windll.winmm.waveOutSetVolume(None, lv | (lv << 16))
        except Exception: pass
    def play(self, name):
        if self.muted or self.vol <= 0: return
        def job():
            try:
                p = self._path(name)
                if not p: return
                self._apply()
                if sys.platform == 'win32':
                    import winsound
                    winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            except Exception: pass
        threading.Thread(target=job, daemon=True).start()


class Alerts:
    """ดูเวลาที่เปลี่ยนแล้วสั่งเสียงตามจังหวะ (เรียกทุกเฟรม/ทุกวินาที)"""
    def __init__(self, sound): self.snd = sound; self.prev = None
    def tick(self, vis, left, vs, cfg):
        p = self.prev; self.prev = (vis, left, vs.get('cycles'))
        if p is None or not cfg.get('snd_on', True): return
        pvis, pleft, pcyc = p
        cross = lambda x: pleft > x >= left
        if pvis == vis:
            if not vis:
                if cfg.get('snd_spawn', True):
                    if cross(60): self.snd.play('s60')
                    elif cross(30): self.snd.play('s30')
                    elif cross(10): self.snd.play('s10')
            else:
                if cross(60) and cfg.get('snd_end60', True): self.snd.play('e60')
                c = vs.get('cycles')
                if cfg.get('snd_heart', True) and left <= 30 and c is not None and pcyc is not None and int(c) > int(pcyc):
                    self.snd.play('hb%02d' % max(1, min(30, int(math.ceil(left)))))   # จุดสว่างสุดของรอบหายใจ
        elif pvis and not vis and cfg.get('snd_heart', True):
            self.snd.play('end')


# ─────────────────────────── หน้าต่างตั้งค่าเสียง (ใช้ร่วม Vision Tracker / OH Companion)
SNDWIN = [None]
def sound_window(root, CFG, save_cfg, snd, FONT_TK='Leelawadee UI', icon=None):
    """หน้าต่างตั้งค่าเสียง: ความดัง 0–100 (ทีละ 1%) · ปิดเสียง · เลือกเสียงที่ต้องการ"""
    import tkinter as tk
    if SNDWIN[0] is not None:
        try: SNDWIN[0].deiconify(); SNDWIN[0].lift(); return
        except Exception: SNDWIN[0] = None
    w = tk.Toplevel(root); SNDWIN[0] = w; w.title('ตั้งค่าเสียง · The Echo'); w.attributes('-topmost', True); w.resizable(False, False)
    if icon:
        try: w.iconbitmap(icon)
        except Exception: pass
    BG, FG, MU = '#141925', '#eef2f8', '#93a0b4'; w.configure(bg=BG, padx=18, pady=14)
    fnt = (FONT_TK, 10); fb = (FONT_TK, 11, 'bold')
    def lab(t, **k): return tk.Label(w, text=t, bg=BG, fg=k.pop('fg', FG), font=k.pop('font', fnt), anchor='w', **k)
    lab('ความดัง', font=fb).grid(row=0, column=0, sticky='w', columnspan=3)
    vv = tk.IntVar(value=int(CFG['vol'])); mv = tk.BooleanVar(value=bool(CFG['muted']))
    pct = lab('%d%%' % vv.get(), font=fb, width=5)
    def on_vol(_=None):
        CFG['vol'] = int(float(vv.get())); pct.config(text=('ปิด' if mv.get() else '%d%%' % CFG['vol']))
        snd and snd.set_volume(CFG['vol'], CFG['muted']); save_cfg()
    sc = tk.Scale(w, from_=0, to=100, resolution=1, orient='horizontal', length=260, variable=vv, command=on_vol, showvalue=False,
                  bg=BG, fg=FG, troughcolor='#2a3142', highlightthickness=0, activebackground='#ffc65a', sliderrelief='flat', bd=0)
    sc.grid(row=1, column=0, columnspan=2, sticky='we', pady=(4, 0)); pct.grid(row=1, column=2, padx=(8, 0))
    def kb(e):
        vv.set(max(0, min(100, vv.get() + (1 if e.keysym in ('Right', 'Up') else -1)))); on_vol()
    sc.bind('<Left>', kb); sc.bind('<Right>', kb); sc.bind('<Up>', kb); sc.bind('<Down>', kb); sc.focus_set()
    def on_mute():
        CFG['muted'] = bool(mv.get()); on_vol()
    tk.Checkbutton(w, text='ปิดเสียงทั้งหมด (Mute)', variable=mv, command=on_mute, bg=BG, fg=FG, selectcolor='#2a3142', activebackground=BG,
                   activeforeground=FG, font=fnt, anchor='w').grid(row=2, column=0, columnspan=3, sticky='w', pady=(4, 10))
    lab('เสียงที่ต้องการ', font=fb).grid(row=3, column=0, sticky='w', columnspan=3)
    rows = (('snd_spawn', 'เตือนก่อนบอสเกิด 1 นาที / 30 วิ / 10 วิ', 's30'),
            ('snd_end60', 'เตือนบอสจะหมดในอีก 60 วิ', 'e60'),
            ('snd_heart', 'เสียงหัวใจเต้น 30 วิสุดท้าย + ตอนหมดเวลา', 'hb12'))
    for i, (k, t, demo) in enumerate(rows):
        v = tk.BooleanVar(value=bool(CFG.get(k, True)))
        tk.Checkbutton(w, text=t, variable=v, command=lambda k=k, v=v: (CFG.__setitem__(k, bool(v.get())), save_cfg()), bg=BG, fg=FG,
                       selectcolor='#2a3142', activebackground=BG, activeforeground=FG, font=fnt, anchor='w').grid(row=4 + i, column=0, columnspan=2, sticky='w')
        tk.Button(w, text='▶ ฟัง', command=lambda d=demo: snd and snd.play(d), bg='#2a3142', fg=FG, relief='flat', font=fnt,
                  activebackground='#3a4560', activeforeground=FG, padx=8).grid(row=4 + i, column=2, padx=(8, 0), pady=2)
    lab('ปรับทีละ 1% ด้วยลูกศรซ้าย/ขวาได้', fg=MU).grid(row=8, column=0, columnspan=3, sticky='w', pady=(10, 0))
    def close(): SNDWIN[0] = None; w.destroy()
    w.protocol('WM_DELETE_WINDOW', close)
    w.update_idletasks(); w.geometry('+%d+%d' % (max(0, root.winfo_x()), max(0, root.winfo_y() + 40)))

