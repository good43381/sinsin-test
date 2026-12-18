# v3: open Device Manager with Windows' default open method (ShellExecuteEx).
# The original printer module ran Popen(["mmc.exe","devmgmt.msc"]). On Windows 11 mmc.exe
# asks for administrator rights, and CreateProcess then fails with error 740 instead of
# showing the UAC prompt. ShellExecuteEx shows the prompt. It waits while the prompt is up,
# so it runs on a worker thread and the result comes back to Tk through after().
import os as _dm_os
import threading as _dm_thr
import ctypes as _dm_ct
from tkinter import messagebox as _dm_mb

_DM_TARGET="devmgmt.msc"
_DM_CANCELLED=1223          # ERROR_CANCELLED: the user chose "No" on the UAC prompt.
_DM_OK_TEXT="Windows 장치 관리자를 열었습니다."
_DM_WAIT_TEXT="장치 관리자를 여는 중입니다. 관리자 승인 창이 뜨면 '예'를 눌러 주세요."
_DM_CANCEL_TEXT="장치 관리자 열기를 취소했습니다."
_DM_FAIL_TEXT="장치 관리자를 열지 못했습니다."
_DM_FAIL_MSG=("장치 관리자를 열지 못했습니다.\n\n"
              "Windows 시작 버튼을 마우스 오른쪽 버튼으로 누르거나 Win+X를 누른 뒤 "
              "'장치 관리자'를 선택해 주세요.\n\n"
              "이 PC의 정책(키오스크·관리 도구 차단 설정)으로 관리 도구가 막혀 있으면 "
              "그 방법으로도 열리지 않을 수 있습니다. 이 경우 PC 관리자에게 문의해 주세요.")

class _DM_SEI(_dm_ct.Structure):
    _fields_=[("cbSize",_dm_ct.c_uint32),("fMask",_dm_ct.c_uint32),("hwnd",_dm_ct.c_void_p),
              ("lpVerb",_dm_ct.c_wchar_p),("lpFile",_dm_ct.c_wchar_p),
              ("lpParameters",_dm_ct.c_wchar_p),("lpDirectory",_dm_ct.c_wchar_p),
              ("nShow",_dm_ct.c_int),("hInstApp",_dm_ct.c_void_p),("lpIDList",_dm_ct.c_void_p),
              ("lpClass",_dm_ct.c_wchar_p),("hkeyClass",_dm_ct.c_void_p),
              ("dwHotKey",_dm_ct.c_uint32),("hIcon",_dm_ct.c_void_p),("hProcess",_dm_ct.c_void_p)]

def _dm_shell_execute(target):
    """Return 0 on success or the Windows error code. Never raises."""
    try:
        shell=_dm_ct.WinDLL("shell32",use_last_error=True)
        ole=_dm_ct.WinDLL("ole32")
    except Exception:
        return _dm_startfile(target)
    # Shell execution may use COM; initialise this worker thread (STA, no DDE).
    try:init=ole.CoInitializeEx(None,0x2|0x4)
    except Exception:init=-1
    try:
        sei=_DM_SEI()
        sei.cbSize=_dm_ct.sizeof(_DM_SEI)
        sei.fMask=0x100|0x400          # SEE_MASK_NOASYNC | SEE_MASK_FLAG_NO_UI (we show our own message)
        sei.lpVerb="open"
        sei.lpFile=target
        sei.nShow=1                    # SW_SHOWNORMAL
        fn=shell.ShellExecuteExW
        fn.argtypes=[_dm_ct.POINTER(_DM_SEI)]
        fn.restype=_dm_ct.c_int
        _dm_ct.set_last_error(0)
        if fn(_dm_ct.byref(sei)):return 0
        return _dm_ct.get_last_error() or 1
    except Exception:
        return _dm_startfile(target)
    finally:
        if init in (0,1):
            try:ole.CoUninitialize()
            except Exception:pass

def _dm_startfile(target):
    # Fallback: os.startfile is also ShellExecute ("open"), just without our flags.
    try:
        _dm_os.startfile(target)
        return 0
    except OSError as exc:
        return getattr(exc,"winerror",None) or exc.errno or 1
    except Exception:
        return 1

def _dm_open(root):
    """Replacement for PrinterTester.open_device_manager. Call from the Tk thread."""
    if getattr(root,"_dm_busy",False):return
    root._dm_busy=True
    box=[]
    def status(text):
        try:root.status_text.set(text)
        except Exception:pass
    status(_DM_WAIT_TEXT)
    def work():
        try:box.append(_dm_shell_execute(_DM_TARGET))
        except Exception:box.append(1)
    def check():
        if not box:
            try:root.after(150,check)
            except Exception:root._dm_busy=False
            return
        root._dm_busy=False
        code=box[0]
        if code==0:status(_DM_OK_TEXT)
        elif code==_DM_CANCELLED:status(_DM_CANCEL_TEXT)
        else:
            status(_DM_FAIL_TEXT)
            try:_dm_mb.showerror("장치 관리자",_DM_FAIL_MSG+"\n\n(오류 코드 "+str(code)+")",parent=root)
            except Exception:pass
    _dm_thr.Thread(target=work,daemon=True,name="devmgmt").start()
    root.after(150,check)

def _dm_install(root):
    """Make every caller (our button, the hidden original screen) use the new method."""
    cls=type(root)
    if "open_device_manager" in vars(cls):
        try:cls.open_device_manager=lambda self:_dm_open(self)
        except Exception:pass
    root.open_device_manager=lambda:_dm_open(root)
