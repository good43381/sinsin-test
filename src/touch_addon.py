# SinSin M&C - touch panel diagnostic extension.
# Runs before the unmodified printer tester and adds a non-invasive toolbar.
import ctypes as _tp_ct
from ctypes import wintypes as _tp_wt
import re as _tp_re
import threading as _tp_thread
import time as _tp_time
import tkinter as _tp_tk
from tkinter import ttk as _tp_ttk
from tkinter import messagebox as _tp_mb

_TP_KNOWN = {
    "0457": ("SiS", "Silicon Integrated Systems Corp.", "SISTouchUtility-3.0.1.5ESQ-windows-installer_20221012"),
    "32D7": ("ACDC", "ACDC Limited", "ACDC_Touch_Studio_Installer_V0.8.1_20220712"),
    "0EEF": ("EETI (eGalax)", "eGalax Inc.", "HIDeGalaxTouch_2.13.0.14726-forPCAP-200926-Release"),
    # v4: ILITEK (usb.ids: 222a ILI Technology Corp.). imupos driver list no. 90 '신규 ILITEK 터치 인스톨러'.
    "222A": ("ILITEK", "ILI Technology Corp.", "아임유 드라이버 목록 '신규 ILITEK 터치 인스톨러'"),
}
_TP_VID = _tp_re.compile(r"VID[_&]([0-9A-F]{4})(?![0-9A-F])", _tp_re.I)
_TP_PID = _tp_re.compile(r"PID[_&]([0-9A-F]{4})(?![0-9A-F])", _tp_re.I)
_TP_COLORS = ("#40e59b", "#61b4ff", "#ff7272", "#ffd26b", "#c3a5ff", "#56dbe5")
_TP_BG = "#10141a"
_TP_ACCENT = "#ff7272"

def _tp_detect(records):
    """Identify guide VID matches and actual unknown touch candidates. Group by VID/PID."""
    grouped = {}
    for record in records:
        instance, friendly, description, hardware, compatible = record
        ids = " ".join((instance, hardware, compatible)).upper()
        vm, pm = _TP_VID.search(ids), _TP_PID.search(ids)
        vid = vm.group(1).upper() if vm else ""
        pid = pm.group(1).upper() if pm else ""
        known = _TP_KNOWN.get(vid)
        names = " ".join((friendly, description)).lower()
        touchscreen = ("HID_DEVICE_UP:000D_U:0004" in ids
                       or "touch screen" in names or "touchscreen" in names
                       or "touch panel" in names or "터치 스크린" in names
                       or "터치스크린" in names or "터치 패널" in names)
        if not known and not touchscreen:
            continue
        key = (vid, pid) if vid and pid else (vid, pid, instance)
        if key not in grouped:
            grouped[key] = {
                "vid": vid or "—", "pid": pid or "—", "known": bool(known),
                "ic": known[0] if known else "미등록 터치장치",
                "maker": known[1] if known else "확인 필요",
                "utility": known[2] if known else "확인 가이드에 등록되지 않은 장치입니다.",
                "touchscreen": touchscreen, "names": [], "instances": [],
            }
        row = grouped[key]
        row["touchscreen"] |= touchscreen
        label = friendly or description or instance
        if label and label not in row["names"]:
            row["names"].append(label)
        if instance and instance not in row["instances"]:
            row["instances"].append(instance)
    return sorted(grouped.values(), key=lambda r: (not r["known"], not r["touchscreen"], r["ic"], r["pid"]))

class _TP_DEVINFO(_tp_ct.Structure):
    _fields_ = [("cbSize", _tp_wt.DWORD), ("ClassGuid", _tp_ct.c_ubyte * 16),
                ("DevInst", _tp_wt.DWORD), ("Reserved", _tp_ct.c_size_t)]

def _tp_enumerate():
    """Present devices only, grouped into touch candidates."""
    return _tp_detect(_tp_device_records())

def _tp_device_records():
    """Present devices only. Read SetupAPI properties (no driver or registry changes)."""
    api = _tp_ct.WinDLL("setupapi", use_last_error=True)
    handle = _tp_wt.HANDLE
    pd = _tp_ct.POINTER(_TP_DEVINFO)
    p_dword = _tp_ct.POINTER(_tp_wt.DWORD)
    api.SetupDiGetClassDevsW.argtypes = [_tp_ct.c_void_p, _tp_wt.LPCWSTR, _tp_wt.HWND, _tp_wt.DWORD]
    api.SetupDiGetClassDevsW.restype = handle
    api.SetupDiEnumDeviceInfo.argtypes = [handle, _tp_wt.DWORD, pd]
    api.SetupDiEnumDeviceInfo.restype = _tp_wt.BOOL
    api.SetupDiGetDeviceInstanceIdW.argtypes = [handle, pd, _tp_wt.LPWSTR, _tp_wt.DWORD, p_dword]
    api.SetupDiGetDeviceInstanceIdW.restype = _tp_wt.BOOL
    api.SetupDiGetDeviceRegistryPropertyW.argtypes = [handle, pd, _tp_wt.DWORD, p_dword, _tp_ct.c_void_p, _tp_wt.DWORD, p_dword]
    api.SetupDiGetDeviceRegistryPropertyW.restype = _tp_wt.BOOL
    api.SetupDiDestroyDeviceInfoList.argtypes = [handle]
    api.SetupDiDestroyDeviceInfoList.restype = _tp_wt.BOOL
    h = api.SetupDiGetClassDevsW(None, None, None, 0x02 | 0x04)
    if h is None or h == _tp_ct.c_void_p(-1).value:
        raise OSError("장치 목록을 열 수 없습니다 (오류 %s)." % _tp_ct.get_last_error())
    def prop(info, num):
        buf = _tp_ct.create_string_buffer(8192)
        kind, size = _tp_wt.DWORD(), _tp_wt.DWORD()
        ok = api.SetupDiGetDeviceRegistryPropertyW(h, _tp_ct.byref(info), num, _tp_ct.byref(kind), buf, len(buf), _tp_ct.byref(size))
        if not ok:
            if _tp_ct.get_last_error() != 122 or not 0 < size.value <= 1024*1024:
                return ""
            buf = _tp_ct.create_string_buffer(size.value)
            if not api.SetupDiGetDeviceRegistryPropertyW(h, _tp_ct.byref(info), num, _tp_ct.byref(kind), buf, len(buf), _tp_ct.byref(size)):
                return ""
        return " ".join(x for x in buf.raw[:size.value].decode("utf-16-le", errors="replace").split("\0") if x)
    records = []
    try:
        index = 0
        while True:
            info = _TP_DEVINFO()
            info.cbSize = _tp_ct.sizeof(info)
            if not api.SetupDiEnumDeviceInfo(h, index, _tp_ct.byref(info)):
                err = _tp_ct.get_last_error()
                if err == 259:  # ERROR_NO_MORE_ITEMS
                    break
                raise OSError("장치 조회 오류: %s" % err)
            index += 1
            instance = _tp_ct.create_unicode_buffer(4096)
            if not api.SetupDiGetDeviceInstanceIdW(h, _tp_ct.byref(info), instance, len(instance), None):
                continue
            records.append((instance.value, prop(info, 12), prop(info, 0), prop(info, 1), prop(info, 2)))
    finally:
        api.SetupDiDestroyDeviceInfoList(h)
    return records

class _TP_INPUT(_tp_ct.Structure):
    _fields_ = [("x", _tp_wt.LONG), ("y", _tp_wt.LONG), ("hSource", _tp_wt.HANDLE),
                ("dwID", _tp_wt.DWORD), ("dwFlags", _tp_wt.DWORD), ("dwMask", _tp_wt.DWORD),
                ("dwTime", _tp_wt.DWORD), ("dwExtraInfo", _tp_ct.c_size_t),
                ("cxContact", _tp_wt.DWORD), ("cyContact", _tp_wt.DWORD)]

class _TP_CanvasTouch:
    """Listen to actual WM_TOUCH messages on Tk's native canvas HWND, when supported."""
    def __init__(self, canvas):
        self.canvas = canvas
        self.hwnd = canvas.winfo_id()
        self.events = []
        self.last_native = -100.0
        self.registered = False
        self.previous = 0
        self.u = _tp_ct.WinDLL("user32", use_last_error=True)
        u = self.u
        self.proc_type = _tp_ct.WINFUNCTYPE(_tp_ct.c_ssize_t, _tp_wt.HWND, _tp_wt.UINT, _tp_wt.WPARAM, _tp_wt.LPARAM)
        u.RegisterTouchWindow.argtypes = [_tp_wt.HWND, _tp_wt.ULONG]
        u.RegisterTouchWindow.restype = _tp_wt.BOOL
        u.UnregisterTouchWindow.argtypes = [_tp_wt.HWND]
        u.UnregisterTouchWindow.restype = _tp_wt.BOOL
        u.GetTouchInputInfo.argtypes = [_tp_wt.HANDLE, _tp_wt.UINT, _tp_ct.POINTER(_TP_INPUT), _tp_ct.c_int]
        u.GetTouchInputInfo.restype = _tp_wt.BOOL
        u.CloseTouchInputHandle.argtypes = [_tp_wt.HANDLE]
        u.CloseTouchInputHandle.restype = _tp_wt.BOOL
        u.ScreenToClient.argtypes = [_tp_wt.HWND, _tp_ct.POINTER(_tp_wt.POINT)]
        u.ScreenToClient.restype = _tp_wt.BOOL
        u.GetMessageExtraInfo.argtypes = []
        u.GetMessageExtraInfo.restype = _tp_wt.LPARAM
        self.setter = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
        self.setter.argtypes = [_tp_wt.HWND, _tp_ct.c_int, _tp_ct.c_void_p]
        self.setter.restype = _tp_ct.c_void_p
        u.CallWindowProcW.argtypes = [_tp_ct.c_void_p, _tp_wt.HWND, _tp_wt.UINT, _tp_wt.WPARAM, _tp_wt.LPARAM]
        u.CallWindowProcW.restype = _tp_ct.c_ssize_t
        self.callback = self.proc_type(self._window_proc)
        if not u.RegisterTouchWindow(self.hwnd, 0):
            raise OSError("WM_TOUCH 등록 실패")
        self.registered = True
        self.previous = self.setter(self.hwnd, -4, _tp_ct.cast(self.callback, _tp_ct.c_void_p))
        if not self.previous:
            u.UnregisterTouchWindow(self.hwnd)
            self.registered = False
            raise OSError("터치 메시지 연결 실패")
    def _window_proc(self, hwnd, msg, wp, lp):
        u = self.u
        if msg == 0x0240:  # WM_TOUCH
            try:
                n = int(wp) & 0xffff
                if 0 < n <= 256:
                    entries = (_TP_INPUT * n)()
                    if u.GetTouchInputInfo(lp, n, entries, _tp_ct.sizeof(_TP_INPUT)):
                        self.last_native = _tp_time.monotonic()
                        for item in entries:
                            point = _tp_wt.POINT(round(item.x/100), round(item.y/100))
                            if not u.ScreenToClient(hwnd, _tp_ct.byref(point)):
                                continue
                            kind = "up" if item.dwFlags & 4 else "down" if item.dwFlags & 2 else "move" if item.dwFlags & 1 else None
                            if kind:
                                self.events.append((kind, int(item.dwID), point.x, point.y))
            except Exception:
                pass
            finally:
                u.CloseTouchInputHandle(lp)
            return 0
        return u.CallWindowProcW(self.previous, hwnd, msg, wp, lp)
    def synthetic_mouse(self):
        # Suppress touch-promoted mouse input only when real WM_TOUCH is arriving.
        return (_tp_time.monotonic() - self.last_native < 0.6
                and (int(self.u.GetMessageExtraInfo()) & 0xFFFFFF00) == 0xFF515700)
    def close(self):
        if self.previous:
            self.setter(self.hwnd, -4, self.previous)
            self.previous = 0
        if self.registered:
            self.u.UnregisterTouchWindow(self.hwnd)
            self.registered = False

class _TP_Fullscreen:
    def __init__(self, parent):
        self.window = _tp_tk.Toplevel(parent)
        self.window.title("터치패널 전체 화면 테스트")
        self.window.configure(bg=_TP_BG)
        self.window.attributes("-fullscreen", True)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.canvas = _tp_tk.Canvas(self.window, bg=_TP_BG, highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self.contacts = {}
        self.items = []
        self.count = 0
        self.seq = 0
        self.xy = (0, 0)
        self.closed = False
        self.menu_bottom = False
        self.menu_areas = []
        self.menu_taps = {}
        self.native = None
        self.received_native = False
        self.mouse_promoted = False
        self.canvas.bind("<Configure>", self.layout)
        self.canvas.bind("<ButtonPress-1>", self.mouse_down)
        self.canvas.bind("<B1-Motion>", self.mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self.mouse_up)
        self.window.bind("<Escape>", lambda e: self.close())
        self.window.bind("<KeyPress-r>", lambda e: self.reset())
        self.window.bind("<KeyPress-R>", lambda e: self.reset())
        self.window.bind("<F2>", lambda e: self.move_menu())
        self.window.update_idletasks()
        try:
            self.native = _TP_CanvasTouch(self.canvas)
        except (OSError, AttributeError):
            self.native = None
        self.window.bind("<FocusOut>", self.focus_lost)
        self.canvas.focus_set()
        self.window.lift()
        self.layout()
        self.window.after(12, self.poll)
    def mouse_is_promoted(self):
        try:
            return (int(self.native.u.GetMessageExtraInfo()) & 0xFFFFFF00) == 0xFF515700 if self.native else False
        except Exception:
            return False
    def mouse_down(self, e):
        self.mouse_promoted = self.mouse_is_promoted()
        if self.native and self.native.synthetic_mouse():
            return "break"
        self.begin("mouse", e.x, e.y)
        return "break"
    def mouse_move(self, e):
        if not (self.native and self.native.synthetic_mouse()):
            self.move("mouse", e.x, e.y)
        return "break"
    def mouse_up(self, e):
        if not (self.native and self.native.synthetic_mouse()):
            self.end("mouse", e.x, e.y)
        return "break"
    def poll(self):
        if self.closed:
            return
        if self.native:
            pending, self.native.events = self.native.events, []
            if pending and self.mouse_promoted and "mouse" in self.contacts:
                p = self.contacts.pop("mouse")
                if not p["moved"]: self.canvas.delete(p["tap"])
                for item in p["marker"]: self.canvas.delete(item)
                self.menu_taps.pop("mouse", None)
                self.mouse_promoted = False
            for kind, pointer, x, y in pending:
                if self.closed:
                    return
                self.received_native = True
                key = ("native", pointer)
                if kind == "down":
                    self.begin(key, x, y)
                elif kind == "move":
                    self.move(key, x, y)
                else:
                    self.end(key, x, y)
            if pending:
                self.overlay()
        if not self.closed:
            self.window.after(12, self.poll)
    def focus_lost(self, event):
        # Do not leave an active marker after Alt-Tab or loss of the input window.
        if self.closed:
            return
        self.window.after_idle(self._check_focus)
    def _check_focus(self):
        if self.closed:
            return
        try:
            if self.window.focus_displayof() is None or self.window.focus_displayof().winfo_toplevel() != self.window:
                for key in list(self.contacts):
                    self.end(key, None, None)
                self.menu_taps.clear()
        except _tp_tk.TclError:
            pass
    def layout(self, event=None):
        if self.closed:
            return
        c = self.canvas
        w, h = max(1, c.winfo_width()), max(1, c.winfo_height())
        c.delete("grid")
        for i in range(9):
            x = round(i*(w-1)/8)
            c.create_line(x, 0, x, h, fill="#526070", width=1, tags="grid")
        for i in range(7):
            y = round(i*(h-1)/6)
            c.create_line(0, y, w, y, fill="#526070", width=1, tags="grid")
        for row in range(6):
            for col in range(8):
                c.create_text(col*w/8+8, row*h/6+9, text="%s%d"%(chr(65+row),col+1), anchor="nw",
                              fill="#8994a4", font=("맑은 고딕", 10), tags="grid")
        c.create_rectangle(1, 1, w-2, h-2, outline="#92a0af", width=2, tags="grid")
        c.tag_lower("grid")
        self.overlay()
    def overlay(self):
        if self.closed: return
        c = self.canvas
        w, h = c.winfo_width(), c.winfo_height()
        c.delete("overlay")
        y = h-42 if self.menu_bottom else 3
        # Small, movable control strip. Grid and traces remain across the entire canvas.
        boxw = min(w-8, 900)
        x = max(4, (w-boxw)//2)
        c.create_rectangle(x, y, x+boxw, y+39, fill="#202733", outline="#455365", tags="overlay")
        count = len(self.contacts)
        status = ("● 현재 터치 중 %d개" % count) if count else "● 터치 대기 중"
        coord = "X: %d   Y: %d" % self.xy
        mode = "멀티터치 입력" if self.received_native else "마우스 / 터치 대기"
        left = x+10
        c.create_text(left, y+10, text=status, anchor="nw", fill="#42e69a" if count else "#cbd5e1", font=("맑은 고딕", 10, "bold"), tags="overlay")
        if boxw >= 680:
            c.create_text(left+155, y+10, text=coord+"   ·   "+str(self.count)+"회   ·   "+mode, anchor="nw", fill="#b8c4d3", font=("맑은 고딕", 10), tags="overlay")
        elif boxw >= 450:
            c.create_text(left+145, y+10, text=coord, anchor="nw", fill="#b8c4d3", font=("맑은 고딕", 9), tags="overlay")
        self.menu_areas = []
        right=x+boxw-5
        buttons=[("종료 Esc", self.close), ("메뉴 이동", self.move_menu), ("초기화 R", self.reset)]
        for label, fn in buttons:
            bw=82
            x0=right-bw
            c.create_rectangle(x0,y+4,right,y+35,fill="#343f4e",outline="#536171",tags="overlay")
            c.create_text((x0+right)/2,y+19,text=label,fill="white",font=("맑은 고딕",9),tags="overlay")
            self.menu_areas.append((x0,y+4,right,y+35,fn))
            right=x0-5
        if not self.count:
            c.create_text(w/2,h/2,text="화면을 터치하거나 손가락으로 선을 그려보세요.\n짧은 터치는 원형, 이동 경로는 선으로 남습니다.\n메뉴 이동(F2)으로 상단·하단도 검사할 수 있습니다.",
                          justify="center",fill="#d7e0eb",font=("맑은 고딕",14),tags="overlay")
    def menu_action(self, x, y):
        for x0,y0,x1,y1,fn in self.menu_areas:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return fn
        return None
    def begin(self, key, x, y):
        if self.closed: return
        fn = self.menu_action(x,y)
        if fn:
            self.menu_taps[key] = (fn, x, y)
            return
        if key in self.contacts:
            self.end(key, None, None)
        self.seq += 1
        self.count += 1
        color = _TP_COLORS[(self.seq-1)%len(_TP_COLORS)]
        c = self.canvas
        tap = c.create_oval(x-6,y-6,x+6,y+6,outline=color,width=3,tags="trace")
        ring = c.create_oval(x-23,y-23,x+23,y+23,outline=color,width=3,tags="active")
        dot = c.create_oval(x-3,y-3,x+3,y+3,fill=color,outline="",tags="active")
        ty = y-35 if y > 55 else y+35
        text = c.create_text(x,ty,text="터치 중",fill=color,font=("맑은 고딕",12,"bold"),tags="active")
        self.contacts[key]={"color":color,"start":(x,y),"last":(x,y),"tap":tap,"marker":(ring,dot,text),"moved":False}
        self.xy = (x,y)
        self.overlay()
        c.tag_raise("active")
    def move(self, key, x, y):
        if self.closed: return
        if key in self.menu_taps:
            return
        p = self.contacts.get(key)
        if p is None:
            return
        c=self.canvas
        lx,ly=p["last"]
        ax,ay=p["start"]
        if not p["moved"] and (x-ax)**2+(y-ay)**2 >= 4:
            p["moved"]=True
            c.delete(p["tap"])
            lx,ly=ax,ay
        if p["moved"] and (x,y)!=(lx,ly):
            c.create_line(lx,ly,x,y,fill=p["color"],width=3,capstyle="round",tags="trace")
        p["last"]=(x,y)
        ring,dot,text=p["marker"]
        c.coords(ring,x-23,y-23,x+23,y+23)
        c.coords(dot,x-3,y-3,x+3,y+3)
        c.coords(text,max(35,min(c.winfo_width()-35,x)),y-35 if y>55 else y+35)
        self.xy=(x,y)
        self.overlay()
        c.tag_raise("active")
    def end(self,key,x,y):
        if self.closed:return
        action=self.menu_taps.pop(key,None)
        if action:
            fn, ax, ay=action
            if x is not None and y is not None and (x-ax)**2+(y-ay)**2<400 and self.menu_action(x,y)==fn:
                fn()
            return
        p=self.contacts.get(key)
        if p is None:return
        if x is not None and y is not None:
            self.move(key,x,y)
        self.contacts.pop(key,None)
        for item in p["marker"]:
            self.canvas.delete(item)
        self.overlay()
    def reset(self):
        if self.closed:return
        self.contacts.clear()
        self.menu_taps.clear()
        self.canvas.delete("trace")
        self.canvas.delete("active")
        self.count=0
        self.seq=0
        self.xy=(0,0)
        self.overlay()
    def move_menu(self):
        if self.closed:return
        self.menu_bottom=not self.menu_bottom
        self.overlay()
    def close(self):
        if self.closed:return
        self.closed=True
        if self.native:
            try:self.native.close()
            except Exception:pass
        self.window.destroy()

class _TP_Manager:
    def __init__(self, root):
        self.root=root
        self.dialog=None
        self.full=None
        self.data=[]
        self.scan_state="검색 중"
        self.busy=False
        self.scan_result=None
        self.scan_error=None
        existing = root.pack_slaves()
        toolbar=_tp_ttk.Frame(root,padding=(10,5))
        opts={"side":"top","fill":"x"}
        if existing:opts["before"]=existing[0]
        toolbar.pack(**opts)
        _tp_ttk.Label(toolbar,text="장비 테스트",font=("맑은 고딕",10,"bold")).pack(side="left",padx=(0,9))
        _tp_ttk.Button(toolbar,text="터치패널 확인 / 테스트",command=self.open).pack(side="left")
        self.summary=_tp_ttk.Label(toolbar,text="터치패널 검색 중…",foreground="#555555")
        self.summary.pack(side="right",padx=5)
        root.update_idletasks()
        try:
            old_w,old_h=root.winfo_width(),root.winfo_height()
            target=max(640,old_h+toolbar.winfo_reqheight())
            root.geometry("%dx%d"%(max(old_w,610),target))
        except _tp_tk.TclError:
            pass
        self.scan()
    def scan(self):
        if self.busy:return
        self.busy=True
        self.scan_result=None
        self.scan_error=None
        self.summary.configure(text="터치패널 검색 중…")
        if self.dialog and self.dialog.winfo_exists():
            self.status.set("현재 연결된 장치를 검색하고 있습니다…")
            self.refresh.configure(state="disabled")
        def worker():
            try:self.scan_result=_tp_enumerate()
            except Exception as exc:self.scan_error=str(exc)
        _tp_thread.Thread(target=worker,daemon=True).start()
        self.root.after(70,self.poll)
    def poll(self):
        if self.scan_result is None and self.scan_error is None:
            self.root.after(70,self.poll)
            return
        self.busy=False
        self.data=self.scan_result or []
        if self.scan_error:
            summary="터치패널 조회 오류"
            self.scan_state="검색 오류: "+self.scan_error
        else:
            known=[r for r in self.data if r["known"]]
            summary=" · ".join(dict.fromkeys(r["ic"] for r in known)) if known else ("미등록 터치장치" if self.data else "등록 터치 IC 미감지")
            self.scan_state=("연결된 장치에서 %d개 후보를 찾았습니다."%len(self.data)) if self.data else "가이드에 등록된 VID 또는 터치스크린 장치가 발견되지 않았습니다."
        self.summary.configure(text=summary)
        if self.dialog and self.dialog.winfo_exists():
            self.refresh.configure(state="normal")
            self.fill()
    def open(self):
        if self.dialog and self.dialog.winfo_exists():
            self.dialog.lift()
            return
        w=self.dialog=_tp_tk.Toplevel(self.root)
        w.title("터치패널 자동 식별 · 전체 화면 테스트")
        w.geometry("750x520")
        w.minsize(690,485)
        w.transient(self.root)
        base=_tp_ttk.Frame(w,padding=16)
        base.pack(fill="both",expand=True)
        _tp_ttk.Label(base,text="터치패널 확인",font=("맑은 고딕",18,"bold")).pack(anchor="w")
        _tp_ttk.Label(base,text="연결된 장치의 Vendor ID(VID)를 가이드 기준으로 자동 식별합니다.").pack(anchor="w",pady=(3,10))
        top=_tp_ttk.Frame(base)
        top.pack(fill="x")
        self.status=_tp_tk.StringVar(value=self.scan_state)
        _tp_ttk.Label(top,textvariable=self.status,wraplength=520).pack(side="left",fill="x",expand=True)
        self.refresh=_tp_ttk.Button(top,text="다시 검색",command=self.scan)
        self.refresh.pack(side="right")
        if self.busy:self.refresh.configure(state="disabled")
        table_frame=_tp_ttk.Frame(base)
        table_frame.pack(fill="x",pady=(9,6))
        self.tree=_tp_ttk.Treeview(table_frame,columns=("ic","vid","pid","device"),show="headings",height=5,selectmode="browse")
        for name,title,width in (("ic","터치 IC",142),("vid","VID",65),("pid","PID",65),("device","장치명",345)):
            self.tree.heading(name,text=title)
            self.tree.column(name,width=width,minwidth=50,stretch=(name=="device"),anchor="w")
        scroll=_tp_ttk.Scrollbar(table_frame,orient="vertical",command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left",fill="x",expand=True)
        scroll.pack(side="right",fill="y")
        self.tree.bind("<<TreeviewSelect>>",lambda e:self.detail())
        _tp_ttk.Label(base,text="권장 프로그램 / 장치 정보",font=("맑은 고딕",11,"bold")).pack(anchor="w",pady=(5,4))
        self.info=_tp_tk.Text(base,height=6,wrap="word",font=("맑은 고딕",10),bg="#f5f7fa",relief="flat",padx=8,pady=6)
        self.info.pack(fill="both",expand=True)
        self.info.configure(state="disabled")
        _tp_ttk.Label(base,text="※ VID 기준 식별 결과입니다. 드라이버는 직접 설치하며, 실제 터치 동작은 아래 테스트에서 확인하세요.",
                       foreground="#666666",wraplength=680).pack(anchor="w",pady=(5,7))
        controls=_tp_ttk.Frame(base)
        controls.pack(fill="x")
        _tp_ttk.Button(controls,text="선택 장치 정보 복사",command=self.copy).pack(side="left")
        _tp_tk.Button(controls,text="전체 화면 터치 테스트 시작",command=self.start,bg=_TP_ACCENT,fg="#202020",
                       activebackground="#ff9696",relief="flat",font=("맑은 고딕",11,"bold"),padx=14,pady=8).pack(side="right")
        self.fill()
        if not self.busy:self.scan()
    def fill(self):
        self.tree.delete(*self.tree.get_children())
        self.status.set(self.scan_state)
        for i,r in enumerate(self.data):
            self.tree.insert("","end",iid=str(i),values=(r["ic"],r["vid"],r["pid"]," / ".join(r["names"])))
        if self.data:self.tree.selection_set("0")
        self.detail()
    def selected(self):
        sel=self.tree.selection()
        return self.data[int(sel[0])] if sel else None
    def describe(self,r):
        if r is None:
            return "식별된 장치가 없습니다.\nUSB 케이블 또는 터치 드라이버를 확인해 주세요.\n장치 식별과 별개로 전체 화면 테스트는 실행할 수 있습니다."
        return ("터치 IC: %s    제조사: %s\nVID: %s    PID: %s\n권장 프로그램: %s\n장치명: %s\n식별 기준: %s\n장치 ID: %s" %
                (r["ic"],r["maker"],r["vid"],r["pid"],r["utility"]," / ".join(r["names"]),
                 "확인 가이드 VID 일치" if r["known"] else "미등록 터치스크린 후보",
                 "\n".join(r["instances"])))
    def detail(self):
        self.info.configure(state="normal")
        self.info.delete("1.0","end")
        self.info.insert("1.0",self.describe(self.selected()))
        self.info.configure(state="disabled")
    def copy(self):
        text=self.describe(self.selected())
        self.dialog.clipboard_clear()
        self.dialog.clipboard_append(text)
        self.status.set("장치 정보를 복사했습니다.")
    def start(self):
        if self.full and not self.full.closed:
            self.full.window.lift()
            return
        self.full=_TP_Fullscreen(self.dialog)

# Keep the existing printer module and its runtime entry point untouched.
# This hook is activated only once, after the original UI has been constructed.
_tp_original_mainloop = _tp_tk.Tk.mainloop
def _tp_mainloop(self, *args, **kwargs):
    if not getattr(self,"_sinsin_touch_extension",None):
        try:
            self._sinsin_icon = _tp_tk.PhotoImage(data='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')
            self.iconphoto(True, self._sinsin_icon)
        except Exception:
            pass
        try:
            self._sinsin_touch_extension=_TP_Manager(self)
        except Exception as exc:
            _tp_mb.showwarning("터치패널 기능", "터치패널 메뉴를 초기화하지 못했습니다.\n기존 프린터 테스트는 계속 사용할 수 있습니다.\n"+str(exc),parent=self)
    return _tp_original_mainloop(self,*args,**kwargs)

_tp_tk.Tk.mainloop = _tp_mainloop
