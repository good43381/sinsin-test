"""v3 Device Manager button: ShellExecuteEx path, UAC cancel, failure message. Windows is mocked."""
import ctypes, threading, time, types, unittest
import tkinter as tk
from combine import combined
ctx={"__name__":"devmgr_v3"}
exec(compile(combined(),"sinsin_app.py","exec"),ctx)

class FakeShell:
    def __init__(self,ok,err):
        self.ok,self.err,self.calls=ok,err,[]
        outer=self
        class Fn:
            argtypes=restype=None
            def __call__(self,ptr):
                sei=ctypes.cast(ptr,ctypes.POINTER(ctx["_DM_SEI"])).contents
                outer.calls.append((sei.lpVerb,sei.lpFile,sei.fMask,sei.nShow,sei.cbSize))
                fake.last=outer.err
                return outer.ok
        self.ShellExecuteExW=Fn()
class FakeOle:
    def __init__(self):self.init=self.uninit=0
    def CoInitializeEx(self,a,b):
        self.init+=1;return 0
    def CoUninitialize(self):self.uninit+=1
fake=types.SimpleNamespace(**{k:getattr(ctypes,k) for k in ("Structure","c_uint32","c_void_p","c_wchar_p","c_int","sizeof","POINTER","byref")})
fake.last=0
fake.set_last_error=lambda v:setattr(fake,"last",v)
fake.get_last_error=lambda:fake.last

class PrinterTester(tk.Tk):
    """Stand-in for the binary class: same method name and status_text."""
    def __init__(self):
        super().__init__()
        self.status_text=tk.StringVar(self,"")
        self.old_calls=0
    def open_device_manager(self):
        self.old_calls+=1

class DeviceManager(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=PrinterTester()
        cls.root.withdraw()
    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
    def setUp(self):
        self.real=ctx["_dm_ct"],ctx["_dm_shell_execute"],ctx["_dm_mb"]
        self.errors=[]
        ctx["_dm_mb"]=types.SimpleNamespace(showerror=lambda *a,**k:self.errors.append((a,k)))
    def tearDown(self):
        ctx["_dm_ct"],ctx["_dm_shell_execute"],ctx["_dm_mb"]=self.real
        self.root._dm_busy=False
    def use_shell(self,ok,err):
        shell,ole=FakeShell(ok,err),FakeOle()
        fake.WinDLL=lambda name,**k:shell if name=="shell32" else ole
        ctx["_dm_ct"]=fake
        return shell,ole
    def wait(self):
        end=time.time()+5
        while self.root._dm_busy and time.time()<end:
            self.root.update();time.sleep(.02)
        self.assertFalse(self.root._dm_busy)
    def test_shell_execute_open_verb(self):
        shell,ole=self.use_shell(1,0)
        self.assertEqual(ctx["_dm_shell_execute"]("devmgmt.msc"),0)
        verb,target,mask,show,size=shell.calls[0]
        self.assertEqual((verb,target,show),("open","devmgmt.msc",1))
        self.assertEqual(mask,0x500)
        self.assertEqual(size,ctypes.sizeof(ctx["_DM_SEI"]))
        self.assertEqual(size,112)          # SHELLEXECUTEINFOW on 64-bit Windows
        self.assertEqual((ole.init,ole.uninit),(1,1))
    def test_shell_execute_errors(self):
        self.use_shell(0,1223)
        self.assertEqual(ctx["_dm_shell_execute"]("devmgmt.msc"),1223)
        self.use_shell(0,0)
        self.assertEqual(ctx["_dm_shell_execute"]("devmgmt.msc"),1)
    def test_no_windows_never_raises(self):
        ctx["_dm_ct"]=self.real[0]
        self.assertNotEqual(ctx["_dm_shell_execute"]("devmgmt.msc"),0)
    def run_open(self,code):
        seen=[]
        gate=threading.Event()
        def fake_exec(target):
            seen.append((target,threading.current_thread() is threading.main_thread()))
            gate.wait(2)
            return code
        ctx["_dm_shell_execute"]=fake_exec
        ctx["_dm_install"](self.root)
        self.root.open_device_manager()
        self.root.open_device_manager()          # double click while waiting: ignored
        self.root.update()
        self.assertIn("관리자 승인", self.root.status_text.get())
        gate.set()
        self.wait()
        self.assertEqual(seen,[("devmgmt.msc",False)])   # ran once, off the Tk thread
        return self.root.status_text.get()
    def test_success(self):
        self.assertEqual(self.run_open(0),"Windows 장치 관리자를 열었습니다.")
        self.assertEqual(self.errors,[])
    def test_uac_cancel_is_quiet(self):
        self.assertIn("취소",self.run_open(1223))
        self.assertEqual(self.errors,[])
    def test_failure_message(self):
        self.assertIn("열지 못했",self.run_open(740))
        self.assertEqual(len(self.errors),1)
        (title,msg),kw=self.errors[0]
        self.assertEqual(title,"장치 관리자")
        self.assertIn("Win+X",msg)
        self.assertIn("정책",msg)
        self.assertIn("740",msg)
        self.assertIs(kw["parent"],self.root)
    def test_install_replaces_class_method(self):
        calls=[]
        ctx["_dm_shell_execute"]=lambda t:(calls.append(t),0)[1]
        ctx["_dm_install"](self.root)
        PrinterTester.open_device_manager(self.root)   # e.g. any caller going through the class
        self.wait()
        self.assertEqual(calls,["devmgmt.msc"])
        self.assertEqual(self.root.old_calls,0)

if __name__=="__main__":
    unittest.main()
