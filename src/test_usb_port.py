"""v14 USB printers in the port lists: the interface GUID, 로고테스트·프린터 세팅 and 포트 지정."""
import unittest, uuid
from combine import combined
ctx={"__name__":"usb_port_v14"}
exec(combined(),ctx)
ANY="USB: 연결된 프린터 (자동)"
A=("TS400W","path-a");B=("PR-200","path-b")

class Guid(unittest.TestCase):
    def test_usbprint_interface(self):
        """The value Windows registers for a USB printer (seen on a real TS400W); a wrong one finds nothing, silently."""
        self.assertEqual(ctx["_PI_USBPRINT"],uuid.UUID("28d78fad-5a12-11d1-ae5b-0000f803a8c2").bytes_le)

class Name(unittest.TestCase):
    def test_name_only(self):
        """Names as three real printers gave them; the USB numbers are left out."""
        f=ctx["_pi_usb_label"];none=lambda p:""
        self.assertEqual(f("Generic  POS Printer","p",none),"Generic POS Printer")
        self.assertEqual(f("EML POS-80C","p",none),"EML POS-80C")
        self.assertEqual(f("","p",lambda p:"EMLPOS-80C"),"EMLPOS-80C")
        self.assertEqual(f("","p",none),"USB 프린터")
        self.assertEqual(ctx["_pi_usb_portname"]("nothing"),"")

TS="\\\\?\\usb#vid_0525&pid_a700#1";BST="\\\\?\\USB#VID_0483&PID_5743#2"
class Known(unittest.TestCase):
    """'Generic POS Printer' and 'EML POS-80C' are shown as the printers people know."""
    def setUp(self):
        self.real={k:ctx[k] for k in ("_PIUSB","_sw_ask","_pi_usb_list")};self.addCleanup(lambda:(ctx.update(self.real),ctx["_PI_NAMED"].clear(),ctx["_PI_USB_WAS"].clear()))
        ctx["_PI_NAMED"].clear();self.asked=[];self.says=b"_SLK SERIES\0"
        class Dev:
            def __init__(s,path,wait=0):self.asked.append(path)
            def __enter__(s):return s
            def __exit__(s,*a):return False
        ctx["_PIUSB"]=Dev;ctx["_sw_ask"]=lambda dev,cmd,*a,**k:(self.assertEqual(cmd,b"\x1dI\x43"),self.says)[1]
        self.label=lambda p:ctx["_pi_usb_label"]("Generic  POS Printer" if p==TS else "EML POS-80C",p)
        ctx["_pi_usb_list"]=lambda:[(self.label(TS),TS),(self.label(BST),BST)]
    def test_ts400_only_after_its_answer(self):
        self.assertEqual([self.label(TS),self.label(BST)],["Generic POS Printer","BST PR-200"])
        found=ctx["_pi_usb_list"]();self.assertEqual(ctx["_pi_usb_unnamed"](found),[TS])
        ctx["_pi_usb_ask"](TS);self.assertEqual(self.label(TS),"세우 SLK-TS400");self.assertEqual(ctx["_pi_usb_unnamed"](found),[])
        self.assertEqual(ctx["_pi_usb_unnamed"]([]),[]);self.assertEqual(self.label(TS),"Generic POS Printer")      # unplugged: asked again next time
    def test_other_maker_or_silent(self):
        self.says=b"_TM-T88III\0";ctx["_pi_usb_ask"](TS);found=ctx["_pi_usb_list"]()
        self.assertEqual((self.label(TS),ctx["_pi_usb_unnamed"](found)),("Generic POS Printer",[]))
        ctx["_PI_NAMED"].clear();self.says=b""
        while ctx["_pi_usb_unnamed"](found):ctx["_pi_usb_ask"](TS)
        self.assertEqual((self.label(TS),len(self.asked)),("Generic POS Printer",6))                               # five tries, then left alone
    def test_not_while_a_printer_is_in_use(self):
        ctx["_PI_USB_USE"][0]=1
        try:ctx["_pi_usb_ask"](TS)
        finally:ctx["_PI_USB_USE"][0]=0
        self.assertEqual(self.asked,[]);self.assertEqual(ctx["_pi_usb_unnamed"](ctx["_pi_usb_list"]()),[TS])
    def test_saved_names(self):
        path=ctx["_pi_usb_path"]
        self.assertEqual((path("EML POS-80C"),path("BST PR-200")),(BST,BST));self.assertEqual(self.asked,[])
        self.assertEqual(path("세우 SLK-TS400"),TS);self.assertEqual((path("Generic POS Printer"),self.asked),(TS,[TS]))

class Fakes(unittest.TestCase):
    """Fixed COM ports, drivers and USB printers, whatever this PC has."""
    def setUp(self):
        self.usb=[];self.coms=["COM1","COM3"]
        self.real={k:ctx[k] for k in ("_pi_usb_list","_pi_active_coms","_pi_drv_names","_PIUSB")}
        ctx["_pi_usb_list"]=lambda:list(self.usb)
        ctx["_pi_active_coms"]=lambda read=None:list(self.coms)
        ctx["_pi_drv_names"]=lambda enum=None:["POS-80"]
    def tearDown(self):ctx.update(self.real)
    def window(self):
        tk=ctx["_ds_tk"]
        try:root=tk.Tk()
        except Exception as exc:self.skipTest("no display: %s"%exc)
        self.addCleanup(root.destroy)
        root.withdraw()
        root.selected_port=tk.StringVar(root,"COM3")
        return root

class Send(Fakes):
    def test_label_where_and_send(self):
        got=[]
        class Fake:
            def __init__(self,path):got.append(path)
            def __enter__(self):return self
            def __exit__(self,*a):return False
            def write(self,b):got.append(bytes(b));return len(b)
        ctx["_PIUSB"]=Fake
        t=dict(kind="usb",port="COM10",baud="9600",name="",usb=A[0])
        self.assertEqual(ctx["_cp_label"](t),A[0]);self.assertEqual(ctx["_cp_where"](t),"USB: "+A[0])
        with self.assertRaises(OSError):ctx["_cp_send"](t,b"x")          # not plugged in: nothing is sent
        self.assertEqual(got,[])
        self.usb=[B,A]
        self.assertEqual(ctx["_cp_send"](t,b"\x1b\x40hi"),"USB: "+A[0])
        self.assertEqual(got,["path-a",b"\x1b\x40hi"])
    def test_fixed_entry_is_looked_up_when_sending(self):
        got=[];ctx["_PIUSB"]=lambda path:got.append(path) or "open"
        t=dict(kind="usb",port="COM10",baud="9600",name="",usb=ANY[5:])
        self.assertEqual((ctx["_cp_label"](t),ctx["_cp_where"](t)),("USB (자동)",ANY))
        for self.usb,words in (([],"없습니다"),([A,B],"2대")):              # none or several: nothing is opened
            for send in (lambda:ctx["_cp_send"](t,b"x"),lambda:ctx["_pi_open"](ANY,"9600",usb={ANY:""})):
                with self.assertRaises(OSError) as e:send()
                self.assertIn(words,str(e.exception))
        self.assertEqual(got,[])
        self.usb=[B];self.assertEqual(ctx["_pi_open"](ANY,"9600",usb={ANY:""}),"open");self.assertEqual(got,["path-b"])

class PortList(Fakes):
    def test_plug_choose_unplug(self):
        root=self.window();said=[]
        owner=type("Owner",(),dict(job=None,find_baud=lambda s:None,say=lambda s,text,bad=False:said.append((text,bad))))()
        c=ctx["_PSConn"](owner,ctx["_ds_tk"].Frame(root),root,0);c.stop_poll()
        self.assertEqual([v for v in c.ports.cget("values") if "USB" in v],["── USB 프린터 ──",ANY])      # always there
        self.assertEqual((c.port.get(),c.only_usb()),("COM3",None))
        c.poll(again=False);self.usb=[A];c.poll(again=False)             # a printer was plugged in: picked at once
        self.assertEqual(c.port.get(),"USB: "+A[0]);self.assertEqual(c.get()[2]["USB: "+A[0]],"path-a")
        self.assertEqual((str(c.bauds.cget("state")),str(c.find.cget("state"))),("disabled","disabled"))
        c.port.set("COM3");c.picked();self.assertEqual(str(c.bauds.cget("state")),"readonly")
        c.port.set("── USB 프린터 ──");c.picked();self.assertEqual(c.port.get(),"USB: "+A[0])          # shown by its name
        self.assertEqual(str(c.bauds.cget("state")),"disabled")
        c.port.set("USB: "+A[0]);c.picked();self.usb=[];c.poll(again=False)
        self.assertEqual(c.port.get(),ANY);self.assertTrue(said[-1][1])  # unplugged: stays on USB
        self.usb=[B];c.poll(again=False)                                 # plugged in: the fixed entry becomes its name
        self.assertEqual(c.port.get(),"USB: "+B[0]);self.assertIn(B[0],said[-1][0])
        self.usb=[];c.poll(again=False);self.usb=[A,B];c.poll(again=False)   # two at once: the user chooses
        self.assertEqual(c.port.get(),ANY);self.assertFalse(said[-1][1])
        c.port.set("USB: "+B[0]);c.picked();self.usb=[A];c.poll(again=False)  # the chosen one is gone, the other is named
        self.assertEqual(c.port.get(),"USB: "+A[0]);self.assertTrue(said[-1][1])

    def test_new_name_keeps_the_choice(self):
        root=self.window();said=[]
        owner=type("Owner",(),dict(job=None,find_baud=lambda s:None,say=lambda s,text,bad=False:said.append(text)))()
        owner.status=ctx["_ds_tk"].Label(root,text="포트를 'USB: %s'(으)로 골랐습니다."%A[0])
        self.usb=[A,B];c=ctx["_PSConn"](owner,ctx["_ds_tk"].Frame(root),root,0);c.stop_poll();c.poll(again=False)
        for chosen,want in (("COM3","COM3"),("USB: "+A[0],"USB: 세우")):
            c.port.set(chosen);c.picked();self.usb=[("세우",A[1]),B];c.poll(again=False)
            self.assertEqual((c.port.get(),said),(want,[]));self.assertIn("USB: 세우",c.ports.cget("values"));self.assertEqual(c.usb["USB: 세우"],"path-a")
            self.assertIn("'USB: 세우'",owner.status.cget("text"))
            self.usb=[A,B];c.port.set("COM3");c.poll(again=False)
        c.port.set("USB: "+A[0]);self.usb=[("세우",A[1]),B];c.refresh();self.assertEqual((c.port.get(),said),("USB: 세우",[]))   # the list was opened first

class Dialog(Fakes):
    def test_groups(self):
        g=ctx["_cp_groups"]
        self.assertEqual([h for h,_ in g(["COM1"],["USB: x"])],["── 연결된 COM 포트 ──","── USB 프린터 ──","── 그 밖의 COM 포트 ──"])
        self.assertEqual(g(None,["USB: x"])[0],("── USB 프린터 ──",["USB: x"]))
        self.assertEqual([h for h,_ in g([],["USB: x"])],["── USB 프린터 ──","── 그 밖의 COM 포트 ──"])
    def test_usb(self):
        root=self.window();done=[];com=dict(kind="com",port="COM10",baud="9600",name="")
        d=ctx["_CPDialog"](root,com,done.append)
        self.usb=[A];d.load()                                           # plugged in while the window is open
        self.assertEqual(d.port.get(),"COM10")
        d.port.set("── USB 프린터 ──");d.picked();self.assertEqual(d.port.get(),"USB: "+A[0])
        d.port.set("USB: "+A[0]);d.picked()
        self.assertEqual((d.port.get(),str(d.bauds.cget("state"))),("USB: "+A[0],"disabled"))
        d.ok()
        self.assertEqual(done[-1],dict(kind="usb",port="COM10",baud="9600",name="POS-80",usb=A[0]))
        d=ctx["_CPDialog"](root,done[-1],done.append);self.assertEqual(d.port.get(),"USB: "+A[0])     # opens on the same choice
        d.kind.set("drv");d.changed();self.assertEqual((str(d.ports.cget("state")),str(d.names.cget("state"))),("disabled","readonly"))
        d.ok();self.assertEqual((done[-1]["kind"],done[-1]["name"]),("drv","POS-80"))
        self.usb=[]
        d=ctx["_CPDialog"](root,done[0],done.append)                    # unplugged since: the fixed USB entry
        self.assertEqual((d.port.get(),str(d.bauds.cget("state"))),(ANY,"disabled"))
        d.ok();self.assertEqual((done[-1]["kind"],done[-1]["port"],done[-1]["usb"]),("usb","COM10",ANY[5:]))
        d=ctx["_CPDialog"](root,done[-1],done.append);d.port.set("COM3");d.picked();d.ok()
        self.assertEqual((done[-1]["kind"],done[-1]["port"],done[-1]["usb"]),("com","COM3",""))

if __name__=="__main__":unittest.main()
