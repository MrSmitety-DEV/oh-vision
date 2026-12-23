# -*- coding: utf-8 -*-
"""ตัวอ่านตัวหนังสือบนจอ (OCR) ชุดเดียว ใช้ร่วมกันทั้ง Thai Tooltip และ Build Overlay
  • โหลดตอนเปิดเกมจริงเท่านั้น (warm) และคืน RAM ทันทีที่ปิดเกม หรือเมื่อสลับไปทำอย่างอื่นเกิน 10 นาที (idle)
  • โมเดลโหลดชุดเดียว (เดิมโหลดแยกตัวละชุด) · จำกัดจำนวนเธรด และไม่ให้เธรดวนรอเปล่าๆ กันแย่ง CPU จากเกม"""
import gc, os, sys, threading, time
import oh_win

UNLOAD_AFTER = 600            # วินาทีที่ไม่ได้อยู่ในเกม แล้วค่อยคืน RAM
_lock = threading.RLock()
_base = None                  # RapidOCR ตัวหลัก
_views = {}                   # limit -> ตัวที่ใช้โมเดลชุดเดียวกัน แต่ย่อภาพคนละขนาด
_last = [0.0]
_busy = [0]
_log = [lambda *a: None]


def threads():
    return max(2, min(4, (os.cpu_count() or 2) // 2))


def _patch_sessions():
    """onnxruntime: หลังทำงานเสร็จไม่ต้องให้เธรดวนรองานถัดไป (ค่าเดิมวนกิน CPU อยู่พักหนึ่ง)"""
    try:
        from rapidocr.inference_engine.onnxruntime import main as om
        cls = om.OrtInferSession
        if getattr(cls, '_oh_patched', False):
            return
        orig = cls._init_sess_opts

        def opts(cfg):
            o = orig(cfg)
            try:
                o.add_session_config_entry('session.intra_op.allow_spinning', '0')
            except Exception:
                pass
            return o
        cls._init_sess_opts = staticmethod(opts); cls._oh_patched = True
    except Exception as e:
        _log[0]('ocr patch', repr(e))


def _make(limit):
    from rapidocr import RapidOCR
    p = {"Det.limit_type": "max", "Det.limit_side_len": limit}
    try:
        return RapidOCR(params={**p, "Global.log_level": "critical",
                                "EngineConfig.onnxruntime.intra_op_num_threads": threads(),
                                "EngineConfig.onnxruntime.inter_op_num_threads": 1})
    except Exception as e:
        _log[0]('ocr params', repr(e))
        return RapidOCR(params=p)


def _get(limit):
    global _base
    with _lock:
        if limit in _views:
            return _views[limit]
        if _base is None:
            t = time.time()
            _patch_sessions()
            before = oh_win.own_threads()
            o = _make(limit)
            try:                                   # โหลดโมเดลหาข้อความ + อ่านข้อความเลย (ไม่ใช้โมเดลหมุนภาพ)
                o._load_det_model(); o._load_rec_model()
            except AttributeError:
                pass
            _base = _views[limit] = o
            _log[0]('ocr loaded', round(time.time() - t, 2), 's · threads', threads(), '· low priority', oh_win.lower_new_threads(before))
            return o
        try:                                       # ใช้โมเดลที่โหลดไว้แล้ว แค่เปลี่ยนขนาดที่ย่อภาพ
            import copy
            o = copy.copy(_base); o.text_det = copy.copy(_base.text_det)
            o.text_det.limit_side_len = limit
        except Exception as e:
            _log[0]('ocr share', repr(e)); o = _make(limit)
        _views[limit] = o
        return o


class OCR:
    """ใช้แทน RapidOCR: เรียก ocr(img, use_cls=False) ได้เหมือนเดิม · โหลดเองถ้ายังไม่ได้โหลด"""
    def __init__(self, limit, log=None):
        self.limit = limit
        if log:
            _log[0] = log

    def __call__(self, img, use_cls=False):
        with _lock:
            _busy[0] += 1
        try:
            return _get(self.limit)(img, use_cls=use_cls)
        finally:
            with _lock:
                _busy[0] -= 1; _last[0] = time.time()

    def warm(self):
        """เข้าเกมแล้ว: โหลดเตรียมไว้ในเธรดนี้ (ชี้ไอเทมครั้งแรกจะได้ไม่ต้องรอ) · โยนข้อผิดพลาดถ้าโหลดไม่ได้"""
        if self.limit not in _views:
            _get(self.limit)
        _last[0] = time.time()

    @property
    def loaded(self):
        return _base is not None


def idle(now=False):
    """ไม่ได้อยู่ในเกม: ถ้านานพอแล้ว คืน RAM ของโมเดล (~250 MB) · now=True = ปิดเกมแล้ว คืนเลย"""
    global _base
    if _base is None or time.time() - _last[0] < (1 if now else UNLOAD_AFTER):
        return False
    with _lock:
        if _base is None or _busy[0]:
            return False
        _base = None; _views.clear()
    gc.collect()
    trim()
    _log[0]('ocr unloaded')
    return True


def trim():
    """บอก Windows ว่าหน่วยความจำที่ค้างอยู่ไม่ได้ใช้แล้ว เอาคืนไปได้"""
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        from ctypes import wintypes as W
        k = ctypes.WinDLL('kernel32')
        k.GetCurrentProcess.restype = W.HANDLE
        k.SetProcessWorkingSetSize.argtypes = [W.HANDLE, ctypes.c_size_t, ctypes.c_size_t]
        k.SetProcessWorkingSetSize(k.GetCurrentProcess(), ctypes.c_size_t(-1).value, ctypes.c_size_t(-1).value)
    except Exception:
        pass
