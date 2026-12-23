# -*- coding: utf-8 -*-
"""ตัวช่วยถาม Windows แบบประหยัด ใช้ร่วมกันใน Thai Tooltip และ Build Overlay
  • fg_exe()  ชื่อโปรแกรมที่อยู่หน้าสุด (จำผลของหน้าต่างเดิมไว้ ไม่ต้องเปิดโปรเซสดูใหม่ทุกครั้ง)
  • game_running()  เกมเปิดอยู่ในเครื่องไหม (ดูจากรายชื่อโปรแกรมที่เปิดอยู่ ไม่ได้แตะตัวเกม)
  • cursor()  ตำแหน่งเมาส์ + เมาส์โชว์อยู่บนจอไหม (กำลังเดิน/ยิงในเกม เมาส์จะซ่อน = ไม่มีกล่องไอเทมให้อ่าน)"""
import os, sys, time
IS_WIN = sys.platform == 'win32'
if IS_WIN:
    import ctypes
    from ctypes import wintypes as W
    _u = ctypes.WinDLL('user32'); _k = ctypes.WinDLL('kernel32')
    _u.GetForegroundWindow.restype = W.HWND
    _u.GetWindowThreadProcessId.argtypes = [W.HWND, ctypes.POINTER(W.DWORD)]
    _k.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]; _k.OpenProcess.restype = W.HANDLE
    _k.CloseHandle.argtypes = [W.HANDLE]
    _k.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD)]

    class CURSORINFO(ctypes.Structure):
        _fields_ = [('cbSize', W.DWORD), ('flags', W.DWORD), ('hCursor', W.HANDLE), ('pt', W.POINT)]
    _u.GetCursorInfo.argtypes = [ctypes.POINTER(CURSORINFO)]
_fg = [None, 0, '', 0.0]            # hwnd, pid, ชื่อไฟล์, เวลาที่ถาม


def fg_exe():
    if not IS_WIN:
        return ''
    h = _u.GetForegroundWindow()
    if not h:
        return ''
    pid = W.DWORD(); _u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    if _fg[0] == h and _fg[1] == pid.value and time.time() - _fg[3] < 30:
        return _fg[2]
    name = ''
    p = _k.OpenProcess(0x1000, False, pid.value)      # PROCESS_QUERY_LIMITED_INFORMATION
    if p:
        try:
            buf = ctypes.create_unicode_buffer(520); n = W.DWORD(520)
            if _k.QueryFullProcessImageNameW(p, 0, buf, ctypes.byref(n)):
                name = os.path.basename(buf.value).lower()
        finally:
            _k.CloseHandle(p)
    _fg[:] = [h, pid.value, name, time.time()]
    return name


def _processes():
    """ชื่อไฟล์ .exe ของโปรแกรมทั้งหมดที่เปิดอยู่ (ตัวพิมพ์เล็ก) · None = ถามไม่ได้"""
    class PE(ctypes.Structure):
        _fields_ = [('dwSize', W.DWORD), ('cntUsage', W.DWORD), ('pid', W.DWORD), ('heap', ctypes.c_size_t), ('mod', W.DWORD),
                    ('threads', W.DWORD), ('ppid', W.DWORD), ('prio', W.LONG), ('flags', W.DWORD), ('exe', W.WCHAR * 260)]
    _k.CreateToolhelp32Snapshot.argtypes = [W.DWORD, W.DWORD]; _k.CreateToolhelp32Snapshot.restype = W.HANDLE
    _k.Process32FirstW.argtypes = _k.Process32NextW.argtypes = [W.HANDLE, ctypes.c_void_p]
    h = _k.CreateToolhelp32Snapshot(2, 0)
    if not h or h == ctypes.c_void_p(-1).value:
        return None
    out = set(); e = PE(); e.dwSize = ctypes.sizeof(PE)
    try:
        ok = _k.Process32FirstW(h, ctypes.byref(e))
        while ok:
            out.add(e.exe.lower())
            ok = _k.Process32NextW(h, ctypes.byref(e))
    finally:
        _k.CloseHandle(h)
    return out or None


_run = [False, 0.0]                 # เกมเปิดอยู่ไหม, เวลาที่ดูล่าสุด


def game_running(exe='once_human.exe', every=2.0):
    """เกมเปิดอยู่ไหม · ดูใหม่ทุก 2 วิ (เกมอยู่หน้าสุดอยู่แล้วไม่ต้องดู) · ถามไม่ได้ = ถือว่าเปิดอยู่ จะได้ไม่หยุดทำงานผิดๆ"""
    if not IS_WIN:
        return True
    now = time.time()
    if fg_exe() == exe:
        _run[:] = [True, now]
    elif now - _run[1] >= every:
        try:
            ps = _processes()
        except Exception:
            ps = None
        _run[:] = [ps is None or exe in ps, now]
    return _run[0]


def cursor():
    """(x, y, โชว์อยู่ไหม)"""
    if not IS_WIN:
        return 0, 0, True
    ci = CURSORINFO(); ci.cbSize = ctypes.sizeof(CURSORINFO)
    if _u.GetCursorInfo(ctypes.byref(ci)):
        # flags: 0 = ซ่อน · 1 = โชว์ · 2 = Windows พักการวาดเมาส์เอง (ทัช/ปากกา/ไม่มีเมาส์) ซึ่งไม่ได้แปลว่าเกมซ่อน
        return ci.pt.x, ci.pt.y, bool(ci.flags & 2) or bool(ci.flags & 1 and ci.hCursor)
    p = W.POINT(); _u.GetCursorPos(ctypes.byref(p))
    return p.x, p.y, True


def low_priority():
    """เธรดที่เรียกฟังก์ชันนี้ ยอมให้เกมได้ CPU ก่อน (หน้าต่างโปรแกรมยังลื่นเท่าเดิม)"""
    if not IS_WIN:
        return
    try:
        _k.GetCurrentThread.restype = W.HANDLE; _k.SetThreadPriority.argtypes = [W.HANDLE, ctypes.c_int]
        _k.SetThreadPriority(_k.GetCurrentThread(), -1)           # THREAD_PRIORITY_BELOW_NORMAL
    except Exception:
        pass


def own_threads():
    """เลขเธรดทั้งหมดของโปรแกรมเราเอง"""
    if not IS_WIN:
        return set()
    try:
        class TE(ctypes.Structure):
            _fields_ = [('dwSize', W.DWORD), ('cntUsage', W.DWORD), ('tid', W.DWORD), ('pid', W.DWORD),
                        ('base', W.LONG), ('delta', W.LONG), ('flags', W.DWORD)]
        _k.CreateToolhelp32Snapshot.argtypes = [W.DWORD, W.DWORD]; _k.CreateToolhelp32Snapshot.restype = W.HANDLE
        _k.Thread32First.argtypes = _k.Thread32Next.argtypes = [W.HANDLE, ctypes.POINTER(TE)]
        h = _k.CreateToolhelp32Snapshot(4, 0); me = os.getpid(); out = set()
        t = TE(); t.dwSize = ctypes.sizeof(TE); ok = _k.Thread32First(h, ctypes.byref(t))
        while ok:
            if t.pid == me:
                out.add(t.tid)
            ok = _k.Thread32Next(h, ctypes.byref(t))
        _k.CloseHandle(h)
        return out
    except Exception:
        return set()


def lower_new_threads(before):
    """เธรดคำนวณที่ตัวอ่านตัวหนังสือสร้างขึ้นใหม่ → ยอมให้เกมก่อนเหมือนกัน · คืนจำนวนที่ปรับ"""
    n = 0
    if not IS_WIN or not before:
        return n
    try:
        _k.OpenThread.argtypes = [W.DWORD, W.BOOL, W.DWORD]; _k.OpenThread.restype = W.HANDLE
        _k.SetThreadPriority.argtypes = [W.HANDLE, ctypes.c_int]
        for tid in own_threads() - before:
            h = _k.OpenThread(0x0020, False, tid)                 # THREAD_SET_INFORMATION
            if h:
                n += bool(_k.SetThreadPriority(h, -1)); _k.CloseHandle(h)
    except Exception:
        pass
    return n
