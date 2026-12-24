"""v10 USB 체크: grouping of device nodes into USB devices, state/driver text, the SetupAPI reader (mocked)
and the 장비확인 sub-tab. Windows is mocked."""
import ctypes, types, unittest
import tkinter as tk
from combine import combined
ctx={"__name__":"usb_v10"}
exec(compile(combined(),"sinsin_app.py","exec"),ctx)
build=ctx["_ub_build"]
OK=0x0000000A          # DN_DRIVER_LOADED | DN_STARTED
PROBLEM=0x00000400     # DN_HAS_PROBLEM

def node(dn,parent,inst,**kw):
    base=dict(dn=dn,parent=parent,inst=inst,name="",desc="",hw="",compat="",service="",cls="",drv="",mfg="",loc="",bus="",
              status=OK,problem=0)
    base.update(kw)
    return base

NODES=[
    node(1,None,r"PCI\VEN_8086&DEV_22B5\3&11583659&0&A0",desc="Intel(R) USB 3.0 eXtensible 호스트 컨트롤러",cls="USB",drv="{36fc9e60-c465-11cf-8056-444553540000}\\0000"),
    node(2,1,r"USB\ROOT_HUB30\4&1A2B&0&0",desc="USB 루트 허브(USB 3.0)",cls="USB",service="USBHUB3",drv="{36fc9e60-c465-11cf-8056-444553540000}\\0001"),
    # eGalax touch: composite parent (Microsoft) -> HID touch screen
    node(3,2,r"USB\VID_0EEF&PID_0001\5&2C&0&2",desc="USB 입력 장치",cls="HIDClass",service="HidUsb",mfg="(표준 시스템 장치)",
         drv="{745a17a0-74d3-11d0-b6fe-00a0c90f57da}\\0003",loc="Port_#0002.Hub_#0001",bus="eGalaxTouch EXC3189-2206-08.00.00.00"),
    node(4,3,r"HID\VID_0EEF&PID_0001\6&1F&0&0000",desc="HID 규격 터치 스크린",cls="HIDClass",compat="HID_DEVICE_UP:000D_U:0004",
         drv="{745a17a0-74d3-11d0-b6fe-00a0c90f57da}\\0004"),
    # Prolific USB-serial, maker driver
    node(5,2,r"USB\VID_067B&PID_2303\5&2C&0&3",name="Prolific USB-to-Serial Comm Port (COM3)",desc="Prolific USB-to-Serial Comm Port",
         cls="Ports",service="Serial2pl",mfg="Prolific",drv="{4d36e978-e325-11ce-bfc1-08002be10318}\\0002",loc="Port_#0003.Hub_#0001",
         bus="USB-Serial Controller"),
    # CH340 with no driver (code 28)
    node(6,2,r"USB\VID_1A86&PID_7523\5&2C&0&4",desc="USB2.0-Serial",status=0x01806400,problem=28,loc="Port_#0004.Hub_#0001"),
    # failed enumeration (code 43)
    node(7,2,r"USB\VID_0000&PID_0002\5&2C&0&5",desc="알 수 없는 USB 장치(장치 설명자 요청 실패)",cls="USB",status=0x01806400,problem=43,
         drv="{36fc9e60-c465-11cf-8056-444553540000}\\0009"),
    # disabled keyboard-style barcode reader (code 22)
    node(8,2,r"USB\VID_0C2E&PID_0B61\5&2C&0&6",desc="USB 입력 장치",cls="HIDClass",status=0x01802400,problem=22,
         drv="{745a17a0-74d3-11d0-b6fe-00a0c90f57da}\\0005"),
    # hub with a printer behind it
    node(9,2,r"USB\VID_05E3&PID_0608\5&2C&0&1",desc="일반 USB 허브",cls="USB",service="USBHUB",drv="{36fc9e60-c465-11cf-8056-444553540000}\\0002",loc="Port_#0001.Hub_#0001"),
    node(10,9,r"USB\VID_1504&PID_0006\6&3D&0&1",desc="USB 인쇄 지원",cls="USB",service="usbprint",drv="{36fc9e60-c465-11cf-8056-444553540000}\\0003",loc="Port_#0001.Hub_#0002"),
    node(11,10,r"USBPRINT\BIXOLONSRP-350PLUSIII\7&1&0&USB001",desc="BIXOLON SRP-350plusIII",cls="Printer",drv="{4d36e979-e325-11ce-bfc1-08002be10318}\\0001"),
    # USB memory: USBSTOR disk and a volume below it
    node(12,2,r"USB\VID_0781&PID_5581\4C53",desc="USB 대용량 저장 장치",cls="USB",service="USBSTOR",drv="{36fc9e60-c465-11cf-8056-444553540000}\\0004"),
    node(13,12,r"USBSTOR\DISK&VEN_SANDISK&PROD_ULTRA&REV_1.00\4C53&0",name="SanDisk Ultra USB Device",cls="DiskDrive",service="disk",
         drv="{4d36e967-e325-11ce-bfc1-08002be10318}\\0002"),
    node(14,13,r"STORAGE\VOLUME\_??_USBSTOR#DISK",desc="일반 볼륨",cls="Volume",drv="{71a27cdd-812a-11d0-bec7-08002be2092f}\\0005"),
    # composite with interfaces: keyboard + mouse
    node(15,2,r"USB\VID_046D&PID_C52B\5&2C&0&7",desc="USB Composite Device",cls="USB",service="usbccgp",drv="{36fc9e60-c465-11cf-8056-444553540000}\\0005"),
    node(16,15,r"USB\VID_046D&PID_C52B&MI_00\6&AA&0&0000",desc="USB 입력 장치",cls="HIDClass",drv="{745a17a0-74d3-11d0-b6fe-00a0c90f57da}\\0006"),
    node(17,16,r"HID\VID_046D&PID_C52B&MI_00\7&BB&0&0000",desc="HID 키보드 장치",cls="Keyboard",service="kbdhid",drv="{4d36e96b-e325-11ce-bfc1-08002be10318}\\0001"),
    node(18,15,r"USB\VID_046D&PID_C52B&MI_01\6&AA&0&0001",desc="USB 입력 장치",cls="HIDClass",drv="{745a17a0-74d3-11d0-b6fe-00a0c90f57da}\\0007"),
    node(19,18,r"HID\VID_046D&PID_C52B&MI_01\7&CC&0&0000",desc="HID 규격 마우스",cls="Mouse",service="mouhid",drv="{4d36e96f-e325-11ce-bfc1-08002be10318}\\0001"),
    # not USB at all
    node(20,None,r"ACPI\PNP0501\1",name="통신 포트(COM1)",cls="Ports",drv="{4d36e978-e325-11ce-bfc1-08002be10318}\\0000"),
    node(21,None,r"HID\ELAN2514&COL01\5&1",desc="HID 규격 터치 스크린",cls="HIDClass",compat="HID_DEVICE_UP:000D_U:0004"),
]
MS=dict(ProviderName="Microsoft",DriverVersion="10.0.14393.0",DriverDate="6-21-2006",InfPath="input.inf")
DRIVERS={
    "{4d36e978-e325-11ce-bfc1-08002be10318}\\0002":dict(DriverDesc="Prolific USB-to-Serial Comm Port",ProviderName="Prolific",
        DriverVersion="3.8.39.0",DriverDate="7-1-2020",InfPath="oem12.inf",MatchingDeviceId="usb\\vid_067b&pid_2303"),
    "{4d36e979-e325-11ce-bfc1-08002be10318}\\0001":dict(DriverDesc="BIXOLON SRP-350plusIII",ProviderName="BIXOLON",DriverVersion="3.2.0.0",
        DriverDate="11-3-2021",InfPath="oem7.inf"),
    "{4d36e967-e325-11ce-bfc1-08002be10318}\\0002":dict(DriverDesc="디스크 드라이브",ProviderName="Microsoft",DriverVersion="10.0.14393.0",
        DriverDate="6-21-2006",InfPath="disk.inf"),
}
def driver_of(key):
    return DRIVERS.get(key) or dict(MS,DriverDesc="표준 드라이버")

def rows():
    return build(NODES,driver_of)
def row(vidpid):
    return next(r for r in rows() if r["vid"]+":"+r["pid"]==vidpid)

class Grouping(unittest.TestCase):
    def test_only_usb_devices_and_no_root_hub(self):
        ids=sorted(r["vid"]+":"+r["pid"] for r in rows() if not r["onboard"])
        self.assertEqual(ids,sorted(["0EEF:0001","067B:2303","1A86:7523","0000:0002","0C2E:0B61","05E3:0608","1504:0006","0781:5581","046D:C52B"]))
    def test_children_go_to_their_device(self):
        self.assertEqual([f["instance"].split("\\")[0] for f in row("0781:5581")["functions"]],["USB","USBSTOR","STORAGE"])
        self.assertEqual(len(row("046D:C52B")["functions"]),5)
        self.assertEqual(len(row("05E3:0608")["functions"]),1)   # the printer behind the hub is its own device
        self.assertEqual(len(row("1504:0006")["functions"]),2)
    def test_kinds(self):
        self.assertEqual(row("0EEF:0001")["kind"],"터치스크린")
        self.assertEqual(row("067B:2303")["kind"],"COM 포트")
        self.assertEqual(row("067B:2303")["com"],"COM3")
        self.assertEqual(row("1504:0006")["kind"],"프린터")
        self.assertEqual(row("0781:5581")["kind"],"저장장치")
        self.assertEqual(row("046D:C52B")["kind"],"키보드")
        self.assertEqual(row("05E3:0608")["kind"],"USB 허브")
        self.assertTrue(row("05E3:0608")["hub"])
    def test_states(self):
        r=row("1A86:7523")
        self.assertEqual((r["level"],r["state"]),(2,"드라이버 없음"))
        self.assertIn("코드 28",r["why"])
        self.assertIsNone(r["driver"])
        self.assertEqual(ctx["_ub_driver_text"](r["driver"]),"드라이버 없음")
        r=row("0000:0002")
        self.assertEqual((r["level"],r["state"]),(2,"오류 43"))
        self.assertIn("Windows가 중지",r["why"])
        r=row("0C2E:0B61")
        self.assertEqual((r["level"],r["state"],r["vendor"]),(1,"사용 안 함","Honeywell"))
        self.assertEqual((row("067B:2303")["level"],row("067B:2303")["state"]),(0,"정상"))
        # a problem in a part shows on the device
        bad=[dict(n) for n in NODES]
        next(n for n in bad if n["dn"]==17).update(status=0x01806400,problem=10)
        r=next(r for r in build(bad,driver_of) if r["pid"]=="C52B")
        self.assertEqual((r["level"],r["state"]),(2,"오류 10"))
    def test_state_edge_cases(self):
        st=ctx["_ub_state"]
        self.assertEqual(st(dict(status=None))[1],"확인 불가")
        self.assertEqual(st(dict(status=0x2,drv=""))[1],"드라이버 없음")
        self.assertEqual(st(dict(status=0x2,drv="x"))[1],"시작 안 됨")
        self.assertEqual(st(dict(status=PROBLEM,problem=99))[1],"오류 99")
    def test_order_problems_first_hubs_last(self):
        r=rows()
        self.assertEqual([x["level"] for x in r[:3]],[2,2,1])
        self.assertTrue(r[-1]["hub"])
        self.assertEqual(ctx["_ub_counts"](r),(8,2,1))
    def test_maker_driver_is_chosen(self):
        d=row("067B:2303")["driver"]
        self.assertEqual((d["provider"],d["version"],d["date"],d["inf"]),("Prolific","3.8.39.0","2020-07-01","oem12.inf"))
        self.assertEqual(ctx["_ub_driver_text"](d),"Prolific 3.8.39.0 (2020-07-01)")
        self.assertEqual(row("1504:0006")["driver"]["provider"],"BIXOLON")
        self.assertEqual(row("0EEF:0001")["driver"]["provider"],"Microsoft")   # only Microsoft drivers: the device's own
        self.assertEqual(row("0EEF:0001")["driver_of"],"HID 규격 터치 스크린")
    def test_names_location_bus(self):
        r=row("0EEF:0001")
        self.assertEqual(r["name"],"HID 규격 터치 스크린  [eGalaxTouch EXC3189-2206-08.00.00.00]")
        self.assertEqual(r["location"],"허브 1 · 포트 2")
        self.assertEqual(row("067B:2303")["name"],"Prolific USB-to-Serial Comm Port (COM3)  [USB-Serial Controller]")
        self.assertEqual(ctx["_ub_date"]("12-31-2019"),"2019-12-31")
        self.assertEqual(ctx["_ub_date"]("odd"),"odd")
    def test_driver_reader_errors_are_soft(self):
        def broken(key):raise OSError("denied")
        r=next(r for r in build(NODES,broken) if r["pid"]=="2303")
        self.assertEqual(r["level"],0)
        self.assertEqual(ctx["_ub_driver_text"](r["driver"]),"제공자 미상")
    def test_detail_and_report(self):
        text=ctx["_ub_detail"](row("1A86:7523"))
        self.assertIn("상태: 드라이버 없음 - 코드 28",text)
        self.assertIn("VID:PID: 1A86:7523 (WCH(CH340))",text)
        self.assertIn("드라이버: 없음",text)
        text=ctx["_ub_detail"](row("067B:2303"))
        self.assertIn("INF oem12.inf · 서비스 Serial2pl",text)
        lines=ctx["_ub_report_lines"](rows())
        self.assertEqual(lines[0],"USB 체크: USB 장치 8개 (허브 제외) · COM COM1, COM3 · 문제 2 · 확인 필요 1")
        self.assertTrue(any("067B:2303" in l and "oem12.inf" in l for l in lines))
        info=dict(smbios={},cpu="x",os="y",displays=[],com=[],printers=[],devices=[],usbcheck=rows(),errors=[])
        report=ctx["_di_report"](info,[])
        self.assertIn("USB 체크: USB 장치 8개",report)
    def test_empty(self):
        self.assertEqual(build([],driver_of),[])
        self.assertEqual(ctx["_ub_report_lines"]([])[0],"USB 체크: USB 장치 0개 (허브 제외) · COM 없음 · 문제 0 · 확인 필요 0")

class ComPorts(unittest.TestCase):
    """v10 (user's request 07:38): COM ports show in USB 체크, USB-serial and the ones on the board."""
    def test_onboard_and_usb_ports(self):
        extra=[node(30,None,r"ACPI\PNP0501\2",name="통신 포트(COM2)",cls="Ports",service="Serial",drv="{4d36e978-e325-11ce-bfc1-08002be10318}\\0001"),
               node(31,None,r"PCI\VEN_1415&DEV_C158\3&1",name="PCI Serial Port",cls="Ports",port="COM10",status=0x01806400,problem=10,
                    drv="{4d36e978-e325-11ce-bfc1-08002be10318}\\0003"),
               node(32,None,r"ACPI\PNP0400\1",name="프린터 포트(LPT1)",cls="Ports"),
               node(33,2,r"USB\VID_0403&PID_6010\5&2C&0&8",desc="USB Composite Device",cls="USB",service="usbccgp",drv="{36fc9e60-c465-11cf-8056-444553540000}\\0006"),
               node(34,33,r"FTDIBUS\VID_0403+PID_6010+A\0000",name="USB Serial Port (COM5)",cls="Ports",port="COM5"),
               node(35,33,r"FTDIBUS\VID_0403+PID_6010+B\0000",name="USB Serial Port",cls="Ports",port="COM4")]
        r=build(NODES+extra,driver_of)
        on=[x for x in r if x["onboard"]]
        self.assertEqual([(x["com"],x["where"],x["state"]) for x in on],[("COM10","PCI 카드","오류 10"),("COM1","본체","정상"),("COM2","본체","정상")])
        self.assertLess(r.index(on[0]),3)           # a broken port is among the problems at the top
        self.assertGreater(r.index(on[1]),[i for i,x in enumerate(r) if not x["onboard"] and not x["hub"]][-1])
        self.assertTrue(r[-1]["hub"])
        ftdi=next(x for x in r if x["vid"]=="0403")
        self.assertEqual((ftdi["kind"],ftdi["com"]),("COM 포트","COM4, COM5"))
        self.assertEqual(row("067B:2303")["com"],"COM3")
        self.assertEqual(ctx["_ub_coms"](r),["COM1","COM2","COM3","COM4","COM5","COM10"])
        self.assertEqual(ctx["_ub_counts"](r),(9,3,1))
        self.assertNotIn("LPT1"," ".join(x["com"] for x in r))
        text=ctx["_ub_detail"](on[1])
        self.assertIn("연결: 본체 (USB 아님)",text)
        self.assertIn("COM 포트: COM1",text)
        self.assertTrue(any(l.startswith("  정상 | COM 포트 COM1 | 본체(USB 아님)") for l in ctx["_ub_report_lines"](r)))
    def test_port_name_wins_over_label(self):
        p=ctx["_ub_port"]
        self.assertEqual(p(dict(port="COM9",name="X (COM3)")),"COM9")
        self.assertEqual(p(dict(port="",name="통신 포트(COM1)")),"COM1")
        self.assertEqual(p(dict(port="garbage",name="no port")),"")
    def test_reader_reads_port_name(self):
        seen=[]
        last=[0]
        api=FakeApi([n for n in NODES if n["dn"] in (5,20)],last)
        real=ctx["_tp_ct"],ctx["_di_reg_values"]
        fake=types.SimpleNamespace(**{k:getattr(ctypes,k) for k in dir(ctypes) if not k.startswith("_")})
        fake.WinDLL=lambda name,**k:api
        fake.get_last_error=lambda:last[0]
        ctx["_tp_ct"]=fake
        ctx["_di_reg_values"]=lambda path:seen.append(path) or {"PortName":"COM%d"%(len(seen)+6)}
        try:got=ctx["_ub_read_nodes"]()
        finally:ctx["_tp_ct"],ctx["_di_reg_values"]=real
        self.assertEqual([g["port"] for g in got],["COM7","COM8"])
        self.assertEqual(seen[0],"SYSTEM\\CurrentControlSet\\Enum\\"+NODES[4]["inst"]+"\\Device Parameters")

class FakeApi:
    """setupapi + cfgmgr32 stand-in that writes into the ctypes buffers the reader passes."""
    def __init__(self,nodes,last):
        self.nodes,self.last,self.destroyed=nodes,last,0
        props={12:"name",0:"desc",1:"hw",2:"compat",4:"service",7:"cls",9:"drv",11:"mfg",13:"loc"}
        api=self
        class F:
            argtypes=restype=None
            def __init__(self,fn):self.fn=fn
            def __call__(self,*a):return self.fn(*a)
        def classdevs(a,b,c,flags):
            assert flags==0x06
            return 77
        def enum(h,i,ref):
            if i>=len(api.nodes):
                api.last[0]=259
                return False
            ref._obj.DevInst=api.nodes[i]["dn"]
            return True
        def inst(h,ref,buf,n,size):
            buf.value=api.by(ref)["inst"]
            return True
        def regprop(h,ref,num,kind,buf,n,size):
            value=api.by(ref).get(props.get(num,""),"")
            if not value:
                api.last[0]=13
                return False
            data=(value+"\0").encode("utf-16-le")
            if len(data)>n:
                size._obj.value=len(data)
                api.last[0]=122
                return False
            ctypes.memmove(buf,data,len(data))
            size._obj.value=len(data)
            return True
        def devprop(h,ref,key,kind,buf,n,size,flags):
            k=key._obj
            assert (bytes(k.fmtid).hex(),k.pid)==("7e940b54408bbc45a8a26a0b894cbda2",4)
            value=api.by(ref).get("bus","")
            if not value:return False
            data=(value+"\0").encode("utf-16-le")
            ctypes.memmove(buf,data,len(data))
            size._obj.value=len(data)
            kind._obj.value=0x12
            return True
        def destroy(h):
            api.destroyed+=1
            return True
        def status(st,pr,dn,flags):
            n=api.find(dn)
            if n["status"] is None:return 13
            st._obj.value=n["status"]
            pr._obj.value=n["problem"]
            return 0
        def parent(out,dn,flags):
            p=api.find(dn)["parent"]
            if p is None:return 13
            out._obj.value=p
            return 0
        self.SetupDiGetClassDevsW=F(classdevs)
        self.SetupDiEnumDeviceInfo=F(enum)
        self.SetupDiGetDeviceInstanceIdW=F(inst)
        self.SetupDiGetDeviceRegistryPropertyW=F(regprop)
        self.SetupDiGetDevicePropertyW=F(devprop)
        self.SetupDiDestroyDeviceInfoList=F(destroy)
        self.CM_Get_DevNode_Status=F(status)
        self.CM_Get_Parent=F(parent)
    def find(self,dn):return next(n for n in self.nodes if n["dn"]==dn)
    def by(self,ref):return self.find(ref._obj.DevInst)

class Reader(unittest.TestCase):
    def test_reads_nodes_like_build_expects(self):
        last=[0]
        long_name="긴 이름 "*400   # longer than the first buffer: the reader asks again with the size
        nodes=[dict(n) for n in NODES]
        nodes[4]["mfg"]=long_name
        api=FakeApi(nodes,last)
        real=ctx["_tp_ct"]
        fake=types.SimpleNamespace(**{k:getattr(ctypes,k) for k in dir(ctypes) if not k.startswith("_")})
        fake.WinDLL=lambda name,**k:api
        fake.get_last_error=lambda:last[0]
        ctx["_tp_ct"]=fake
        try:got=ctx["_ub_read_nodes"]()
        finally:ctx["_tp_ct"]=real
        self.assertEqual(api.destroyed,1)
        self.assertEqual(len(got),len(NODES))
        for a,b in zip(got,nodes):
            for k in ("inst","dn","parent","name","desc","hw","compat","service","cls","drv","loc","bus","status","problem"):
                self.assertEqual(a[k],b[k],(b["inst"],k))
        self.assertEqual(got[4]["mfg"],long_name.strip())
        self.assertEqual([r["vid"]+r["pid"] for r in build(got,driver_of)],[r["vid"]+r["pid"] for r in rows()])
    def test_driver_key_path(self):
        seen=[]
        real=ctx["_di_reg_values"]
        ctx["_di_reg_values"]=lambda p:seen.append(p) or {}
        try:ctx["_ub_driver_values"]("{4d36e978-e325-11ce-bfc1-08002be10318}\\0002")
        finally:ctx["_di_reg_values"]=real
        self.assertEqual(seen,["SYSTEM\\CurrentControlSet\\Control\\Class\\{4d36e978-e325-11ce-bfc1-08002be10318}\\0002"])
    def test_devpropkey_layout(self):
        self.assertEqual(ctx["_UB_DEVPROPKEY"].pid.offset,16)

class Tab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=tk.Tk()
        cls.root.geometry("800x600")
        ctx["_ui_style"](cls.root)
        host=ctx["_ui_frame"](cls.root)
        host.pack(fill="both",expand=True)
        cls.tab=ctx["_UIDevice"](cls.root,host)
        cls.tab.page.pack(fill="both",expand=True)
    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
    def load(self,usb):
        t=self.tab
        t.work=types.SimpleNamespace(done=types.SimpleNamespace(is_set=lambda:True),
            value=dict(smbios={},cpu="Intel(R) Celeron(R) CPU J1900",os="Windows 10",displays=[(1024,768,True,"m")],com=["COM1"],
                       printers=[],devices=[],usbcheck=usb,errors=[]),error=None)
        t.poll()
        self.root.update()
    def test_usb_tab(self):
        t=self.tab
        self.load(rows())
        self.assertEqual(ctx["_DI_MODES"][4],"USB 체크")
        t.setmode(4)
        self.root.update()
        tree=t.usbtree
        self.assertEqual(len(tree.get_children()),10)
        first=tree.get_children()[0]
        self.assertEqual(tree.item(first,"values")[0],"드라이버 없음")
        self.assertIn("bad",tree.item(first,"tags"))
        self.assertEqual(t.count.cget("text"),"USB 8개 · COM 2개 · 문제 2 · 확인 1")
        com1=next(i for i in tree.get_children() if tree.item(i,"values")[2]=="COM1")
        self.assertEqual(tuple(tree.item(com1,"values")[:4]),("정상","COM 포트","COM1","본체"))
        kb=next(i for i in tree.get_children() if tree.item(i,"values")[3]=="046D:C52B")
        self.assertEqual(len(tree.get_children(kb)),5)
        tree.selection_set(kb+".2")
        t.selected()
        self.assertIn("(kbdhid)",t.note._whole)
        r,f=t.usb_pick()
        self.assertEqual(f["name"],"HID 키보드 장치")
        ser=next(i for i in tree.get_children() if tree.item(i,"values")[3]=="067B:2303")
        tree.selection_set(ser)
        t.selected()
        self.assertEqual(tree.item(ser,"values")[2],"COM3")
        self.assertIn("COM3 사용",t.note._whole)
        self.assertEqual(tree.item(ser,"values")[4],"Prolific 3.8.39.0 (2020-07-01)")
        win=t.usb_detail()
        self.root.update()
        self.assertIn("Serial2pl",next(w for w in win.winfo_children() if isinstance(w,tk.Text)).get("1.0","end"))
        win.destroy()
        info=[t.tables[1][1].item(i,"values") for i in t.tables[1][1].get_children()]
        self.assertIn(("USB 체크","USB 장치 8개 · COM COM1, COM3 · 문제 2개 · 확인 필요 1개 (USB 체크 탭에서 자세히)"),[tuple(v) for v in info])
    def test_empty_usb(self):
        t=self.tab
        self.load([])
        t.setmode(4)
        self.root.update()
        self.assertEqual(t.empty.cget("text"),"연결된 USB 장치와 COM 포트를 찾지 못했습니다.")
        self.assertEqual(t.count.cget("text"),"USB 0개 · COM 0개")
        t.setmode(0)

if __name__=="__main__":
    unittest.main()
