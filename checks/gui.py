from pathlib import Path
import sys, time, tkinter as tk, traceback, os, threading
try:
    from PIL import ImageGrab
except ImportError:
    # v11: without Pillow, take the screenshot with ImageMagick's import from the X display.
    import subprocess
    class _Shot:
        def __init__(self,box):self.box=box
        def save(self,path):
            x0,y0,x1,y1=self.box
            subprocess.run(["import","-window","root","-crop","%dx%d+%d+%d"%(x1-x0,y1-y0,x0,y0),"+repage",str(path)],check=True)
    class ImageGrab:
        grab=staticmethod(lambda bbox:_Shot(bbox))
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'src'))
from combine import combined
d={"__name__":"integration"}
source=combined()
if len(sys.argv)>1:
    from package import verify
    source=verify(Path(sys.argv[1]).read_bytes())
    print("Exact packaged source verified")
exec(compile(source,"sinsin_app.py","exec"),d)
# Data v3 keeps only measured units; the screens below are checked with the full v2 list (fixture).
d['_DI_BUILTIN']=d['_di_parse_doc']((HERE.parent/'src'/'fixture_devices_v2.json').read_bytes())
d['_di_use'](d['_DI_BUILTIN'],"내장")
d['threading_event']=threading.Event
# v9: printer tab network panel reads this PC's IPv4 and the firewall registry; give it fixed answers.
NET=[("이더넷","192.168.0.25","192.168.0.1"),("Wi-Fi","192.168.10.7","")]
FW={"profiles":[("도메인",True,False),("개인",True,False),("공용",False,True)],"service":True}
d['_ni_ip_list']=lambda:list(NET)
d['_ni_firewall']=lambda:dict(FW)
d['_ni_pc_name']=lambda:"DESKTOP-ABCD123"   # v11: a typical 15-character Windows name
errors=[]
def fail(*args,**kwargs):
    errors.append("alert "+str(args))
    print("ERROR alert",args)
    traceback.print_stack(limit=5)
d['_ds_mb'].showwarning=fail
d['_ds_mb'].showerror=fail
d['_ds_mb'].askyesno=lambda *a,**kw:False
d['_tp_enumerate']=lambda:d['_tp_detect']([(r'USB\VID_0457&PID_15C3\TEST','SiS Touch Controller','','',''),
              (r'HID\VID_0457&PID_15C3\TEST','HID 터치 스크린','','','HID_DEVICE_UP:000D_U:0004')])
# v4: 장비확인 reads Windows through _di_collect; give it a sample N95 POS with ACDC touch and a Bixolon printer.
DEV_INFO=dict(smbios={"SystemManufacturer":"To be filled by O.E.M.","SystemProductName":"To be filled by O.E.M.",
                      "BaseBoardManufacturer":"Default string","BaseBoardProduct":"Default string",
                      "BIOSVendor":"American Megatrends International, LLC.","BIOSVersion":"5.27","BIOSReleaseDate":"03/14/2024"},
              cpu="Intel(R) N95",os="Windows 10 IoT Enterprise LTSC 2021 빌드 19044",
              displays=[(1024,768,True,"Generic PnP Monitor")],com=["COM1","COM2","COM3","COM4","COM5","COM6"],
              printers=[("영수증 프린터","BIXOLON SRP-350III","USB001")],
              devices=[(r'USB\VID_32D7&PID_0001\TEST','ACDC Touch Controller','','',''),
                       (r'HID\VID_32D7&PID_0001&MI_00\TEST','HID 규격 터치 스크린','','','HID_DEVICE_UP:000D_U:0004'),
                       (r'USB\VID_1504&PID_0123\TEST','USB 인쇄 지원','',r'USB\VID_1504&PID_0123','')],errors=[])
# v10: USB 체크 sample built from device nodes the way Windows reports them.
def _usb_node(dn,parent,inst,**kw):
    base=dict(dn=dn,parent=parent,inst=inst,name="",desc="",hw="",compat="",service="",cls="",drv="",mfg="",loc="",bus="",status=0xA,problem=0)
    base.update(kw);return base
USB_NODES=[_usb_node(2,None,r"USB\ROOT_HUB30\4&1",desc="USB 루트 허브(USB 3.0)",cls="USB",service="USBHUB3",drv="u\\0001"),
    _usb_node(3,2,r"USB\VID_32D7&PID_0001\5&1",desc="USB 입력 장치",cls="HIDClass",drv="h\\0003",loc="Port_#0002.Hub_#0001",bus="ACDC Touch Controller"),
    _usb_node(4,3,r"HID\VID_32D7&PID_0001&MI_00\6&1",desc="HID 규격 터치 스크린",cls="HIDClass",compat="HID_DEVICE_UP:000D_U:0004",drv="h\\0004"),
    _usb_node(5,2,r"USB\VID_1504&PID_0123\5&2",desc="USB 인쇄 지원",cls="USB",service="usbprint",drv="u\\0003",loc="Port_#0003.Hub_#0001"),
    _usb_node(6,5,r"USBPRINT\BIXOLONSRP-350III\7&1",desc="BIXOLON SRP-350III",cls="Printer",drv="p\\0001"),
    _usb_node(7,2,r"USB\VID_067B&PID_2303\5&3",name="Prolific USB-to-Serial Comm Port (COM7)",cls="Ports",service="Serial2pl",drv="c\\0002",loc="Port_#0004.Hub_#0001",bus="USB-Serial Controller"),
    _usb_node(8,2,r"USB\VID_1A86&PID_7523\5&4",desc="USB2.0-Serial",status=0x01806400,problem=28,loc="Port_#0005.Hub_#0001"),
    _usb_node(9,2,r"USB\VID_05E3&PID_0608\5&5",desc="일반 USB 허브",cls="USB",service="USBHUB",drv="u\\0002",loc="Port_#0001.Hub_#0001")]
# v10: COM ports on the board show in the same list (user's request 07:38).
USB_NODES+=[_usb_node(40+n,None,"ACPI\\PNP0501\\%d"%n,name="통신 포트(COM%d)"%n,cls="Ports",service="Serial",drv="s\\%04d"%n,port="COM%d"%n) for n in range(1,7)]
USB_DRV={"c\\0002":dict(ProviderName="Prolific",DriverVersion="3.8.39.0",DriverDate="7-1-2020",InfPath="oem12.inf",DriverDesc="Prolific USB-to-Serial Comm Port"),
         "p\\0001":dict(ProviderName="BIXOLON",DriverVersion="3.2.0.0",DriverDate="11-3-2021",InfPath="oem7.inf",DriverDesc="BIXOLON SRP-350III")}
DEV_INFO["usbcheck"]=d['_ub_build'](USB_NODES,lambda k:USB_DRV.get(k) or dict(ProviderName="Microsoft",DriverVersion="10.0.19041.1",DriverDate="6-21-2006",InfPath="input.inf"))
# v10: 디스크 sample: a SATA SSD (Windows), an older HDD with a few bad sectors, a USB stick without health values.
_A=d['_HD_ATTR']
def _attrs(rows):return [(i,_A.get(i,"속성 %d"%i),c,w,t,r) for i,c,w,t,r in rows]
DEV_INFO["disks"]=[d['_hd_finish'](x) for x in (
    dict(index=0,model="Samsung SSD 860 EVO 250GB",vendor="",firmware="RVT04B6Q",serial="S3YJNB0K123456A",bus="SATA",busno=11,ssd=True,
         size=250059350016,letters=["C:"],system=True,why="",
         smart=d['_hd_smart_from_ata'](_attrs([(5,100,100,10,0),(9,99,99,0,15234),(12,99,99,0,1203),(177,95,95,0,40),(194,67,52,0,33),
                                              (199,100,100,0,0),(231,95,95,10,95)]))),
    dict(index=1,model="ST1000DM010-2EP102",vendor="",firmware="CC46",serial="Z9A1B2C3",bus="SATA",busno=11,ssd=False,
         size=1000204886016,letters=["D:"],system=False,why="",
         smart=d['_hd_smart_from_ata'](_attrs([(5,100,100,10,8),(9,51,51,0,43800),(12,98,98,20,2400),(194,42,40,0,42),
                                              (197,100,100,0,2),(198,100,100,0,0),(199,200,200,0,0)]))),
    dict(index=2,model="SanDisk Ultra",vendor="SanDisk",firmware="1.00",serial="4C53",bus="USB",busno=7,ssd=None,
         size=32017047552,letters=["E:"],system=False,why="USB로 연결된 디스크는 상태 값을 대부분 알려 주지 않습니다.",smart=None))]
d['_di_collect']=lambda:DEV_INFO
# v5: values from the user's 'PC 정보 복사' on their unit; v6: the user confirmed it is a J100 (2026-12-18).
J1900_INFO=dict(smbios={"SystemManufacturer":"O.E.M","SystemProductName":"EIBD-SGA","SystemFamily":"None","SystemSKU":"None",
                        "BaseBoardManufacturer":"O.E.M","BaseBoardProduct":"EIBD-SGA","BIOSVendor":"American Megatrends Inc.",
                        "BIOSVersion":"5.6.5","BIOSReleaseDate":"01/15/2019"},
                cpu="Intel(R) Celeron(R) CPU J1900 @ 1.99GHz",os="Windows 10 Enterprise 2016 LTSB 빌드 14393",
                displays=[(1024,768,True,"Generic PnP Monitor")],com=["COM%d"%n for n in range(1,7)],
                printers=[("Microsoft Print to PDF","Microsoft Print To PDF","PORTPROMPT:")],
                devices=[(r'USB\VID_05E3&PID_0610\5&1','일반 USB 허브','','',''),
                         (r'USB\VID_0EEF&PID_0001\5&2','USB Touchscreen Controller(Universal)','','','')],errors=[])
class Printer(tk.Tk):
 def __init__(self,small=False):
    super().__init__()
    self.small=small
    self.geometry('610x600')
    self.resizable(False,False)
    for v,val in [('selected_port','COM1'),('status_text','포트 선택'),('result_text','아직 테스트하지 않았습니다.'),('ip_address',''),('ip_port','9100')]:
        setattr(self,v,tk.StringVar(self,value=val))
    self.open_cash_drawer=tk.BooleanVar(self,value=False)
    self.is_testing=False
    self.calls=[]
    self.ip_ports=[]
    self.orig=tk.Frame(self)
    self.orig.pack()
 def report_callback_exception(self,*args):
    traceback.print_exception(*args);errors.append(str(args[1]))
 def winfo_screenwidth(self):return 800 if self.small else super().winfo_screenwidth()
 def winfo_screenheight(self):return 600 if self.small else super().winfo_screenheight()
 def refresh_ports(self):
    self.status_text.set("Windows 감지 포트: COM1, COM3, COM6")
    for key,btn in self.port_buttons.items():
        if key in ('COM1','COM3','COM6'):btn.configure(bg="#DDF4E4",fg="#0A6B35",activebackground="#C9EBCF",selectcolor="#C9EBCF")
        else:btn.configure(bg="#DCEEFF",fg="#1769AA",activebackground="#C7E2FA",selectcolor="#C7E2FA")
 def update_selection(self):
    self.status_text.set("선택됨: "+self.selected_port.get())
 def make_payload(self,port,baud,drawer):return (port,baud,drawer)
 def mark_port_success(self,port):self.status_text.set("성공")
 def mark_port_failed(self,port):self.status_text.set("실패")
 def start_test(self):self.calls.append('serial');self.result_text.set("전송 성공 포트\n\n"+self.selected_port.get())
 def start_ip_test(self):self.calls.append('ip');self.ip_ports.append(self.ip_port.get())
 def start_all_test(self):self.calls.append('all')
 def open_device_manager(self):self.calls.append('devices')
def pump(r,when=lambda:False,secs=.2):
 end=time.monotonic()+secs
 while time.monotonic()<end:
    r.update()
    if when():return True
    time.sleep(.01)
 return False
def grab(r,name):
 pump(r,secs=.1)
 x,y=r.winfo_rootx(),r.winfo_rooty()
 w,h=r.winfo_width(),r.winfo_height()
 im=ImageGrab.grab(bbox=(x,y,x+w,y+h))
 im.save(HERE/(("small" if r.small else "big")+name+".png"))
 print("grab",name,w,h)
def data():
 f=d['_DSFolder']('C:\\')
 for n,amount in [('Windows',34.3),('Users',29.2),('Program Files',15.9),('POS_Backup',12.4),('ProgramData',8.5),('매장 자료',4.1),('Downloads',2.7),('Drivers',1.02),('기타 자료',1.01),('Games',0.8),('Driver',.45)]:
    node=d['_DSFolder'](n)
    node.size=int(amount*1024**3)
    node.count=4
    f.dirs.append(node)
    node.pages=[d['_ds_codec'].dumps([('정산 백업 파일.zip',node.size//2),('temp.log',node.size//4),('영상.mp4',node.size//4),('notes.txt',0)])]
    f.size+=node.size
    f.count+=node.count
    if n=='Users':
        # v2: a profile with the cleanup tab's own folders, for the safety colors and estimate.
        pos=d['_DSFolder']('POS')
        node.dirs.append(pos)
        app=d['_DSFolder']('AppData');local=d['_DSFolder']('Local');temp=d['_DSFolder']('Temp')
        dl=d['_DSFolder']('Downloads');docs=d['_DSFolder']('Documents')
        pos.dirs+= [app,dl,docs];app.dirs.append(local);local.dirs.append(temp)
        temp.pages=[d['_ds_codec'].dumps([('tmp4f2a.tmp',900*1024**2),('cache.tmp',700*1024**2),('~WRL0001.tmp',200*1024**2)])]
        dl.pages=[d['_ds_codec'].dumps([('포스 설치안내.pdf',300*1024**2),('매장 행사.mp4',500*1024**2),('setup.exe',100*1024**2)])]
        docs.pages=[d['_ds_codec'].dumps([('매출 정리.xlsx',2*1024**3)])]
        temp.size=1800*1024**2;local.size=temp.size+3*1024**3;app.size=local.size+2*1024**3
        dl.size=900*1024**2;docs.size=2*1024**3
        pos.size=app.size+dl.size+docs.size
        for x in (pos,app,local,temp,dl,docs):x.count=3
 return f
ROOTS={0:"C:\\Users\\POS\\AppData\\Local\\Temp",1:"C:\\Users\\POS\\Downloads"}
app_ref=[None]
def verify(r):
    app=r._ss_app
    app_ref[0]=app
    assert app.active==0 and r.title()=="신신엠엔씨-테스트"
    assert not r.orig.winfo_ismapped() and r._sinsin_icon.width()==64
    grab(r,"printer")
    r.port_buttons['COM8'].invoke()
    assert r.selected_port.get()=="COM8" and r.status_text.get().endswith("COM8")
    r.test_button.invoke();r.ip_test_button.invoke();r.all_test_button.invoke()
    assert r.calls==["serial","ip","all"] and "COM8" in app.printer.log.get("1.0","end")
    sent=[]
    def send(port,payload):
        sent.append((port,payload))
        if port=='COM6':raise OSError('fake failure')
        return port
    d['_ui_send_9600']=send
    # v10: the cash drawer check sits in the COM 프린터 heading row, right after the heading.
    # v11: PC name left of the PC IP in the result bar
    pump(r,secs=.4)
    P=app.printer
    assert P.nametitle.cget("text")=="PC 이름/IP" and P.namelabel.cget("text")=="DESKTOP-ABCD123"
    assert P.nametitle.winfo_rootx()<P.namelabel.winfo_rootx()<P.iplabel.winfo_rootx()<P.fwlabel.winfo_rootx(),"order: PC 이름/IP, name, IP, firewall"
    assert P.nametitle.winfo_rootx()>P.devices.winfo_rootx()+P.devices.winfo_width(),"PC 이름/IP overlaps 장치 관리자"
    hdr=app.printer.drawer.master.winfo_children()
    assert hdr[0].cget("text")=="COM 프린터" and hdr[1] is app.printer.drawer and r.cash_drawer_check is app.printer.drawer, hdr
    app.printer.drawer.invoke();assert r.open_cash_drawer.get();app.printer.drawer.invoke();assert not r.open_cash_drawer.get()
    assert len(app.printer.speed_buttons)==9          # v14: COM1..COM8 and 포트 지정 (it takes the COM9 cell too)
    for i in range(1,9):
        port='COM'+str(i)
        r.open_cash_drawer.set(i==4)
        app.printer.speed_buttons[port].invoke()
        app.printer.speed_buttons[port].invoke()
        assert r.is_testing and str(r.all_test_button['state'])=='disabled'
        assert pump(r,lambda:not r.is_testing,secs=1.5)
        assert r.selected_port.get()==port and len(sent)==i and sent[-1]==(port,(port,9600,i==4))
        assert ('실패' if i==6 else '성공') in r.result_text.get()
    # v14: the 10th cell is '포트 지정' — any COM port and speed, or a printer driver
    P=app.printer
    assert "COM10" in r.port_buttons and not r.port_buttons["COM10"].winfo_ismapped() and P.custombtn.winfo_ismapped()
    assert "COM9" in r.port_buttons and not r.port_buttons["COM9"].winfo_ismapped() and "COM9" not in P.speed_buttons
    assert P.custombtn.cget("text")=="포트 지정\nCOM10",P.custombtn.cget("text")
    # the cell is two columns wide (COM9 and COM10), with the speed box under the COM9 half
    c8=r.port_buttons["COM8"]
    assert P.custombtn.winfo_rootx()>c8.winfo_rootx()+c8.winfo_width() and P.custombtn.winfo_width()>c8.winfo_width()*1.8,(P.custombtn.winfo_width(),c8.winfo_width())
    assert P.speedbox.winfo_rootx()<P.speed_buttons["지정"].winfo_rootx() and P.speed_buttons["지정"].cget("text")=="출력 테스트"
    assert str(P.speedbox.cget("state"))=="readonly" and P.custom_baud.get()=="9600",(P.speedbox.cget("state"),P.custom_baud.get())
    P.custom_baud.set("38400");P.custom_speed()
    assert P.custom_target["baud"]=="38400" and P.custombtn.cget("text").endswith("COM10")
    P.custom_baud.set("9600");P.custom_speed()
    csent=[]
    realcp=d['_cp_send'],d['_pi_drv_names']
    d['_pi_drv_names']=lambda enum=None:["EPSON TM-m30","POS-80"]
    d['_cp_send']=lambda t,payload:(csent.append((dict(t),payload)),"ok")[1]
    P.speed_buttons["지정"].invoke()
    assert pump(r,lambda:not r.is_testing and len(csent)==1,1.5) and csent[-1][0]["port"]=="COM10" and csent[-1][1]==("COM10",9600,False)
    assert "COM10 · 9600 bps   전송 성공" in r.result_text.get(),r.result_text.get()
    realac=d['_pi_active_coms'];d['_pi_active_coms']=lambda read=None:["COM3","COM12"]
    P.custombtn.invoke();pump(r)
    cw=P.customwin
    cv=list(cw.ports.cget("values"))
    assert cv[:6]==["── 연결된 COM 포트 ──","COM3","COM12","── USB 프린터 ──","USB: 연결된 프린터 (자동)","── 그 밖의 COM 포트 ──"] and "COM3" not in cv[6:] and len(cv)==2+1+2+29,cv
    cw.port.set(cv[0]);cw.picked();assert cw.port.get()=="COM3"
    d['_pi_active_coms']=realac
    cw.port.set("COM15");cw.baud.set("115200");cw.ok();pump(r)
    assert P.custombtn.cget("text").endswith("COM15") and P.custom_baud.get()=="115200" and str(P.speedbox.cget("state"))=="readonly"
    P.speed_buttons["지정"].invoke()
    assert pump(r,lambda:not r.is_testing and len(csent)==2,1.5) and csent[-1][1]==("COM15",115200,False)
    P.custombtn.invoke();pump(r)
    cw=P.customwin
    assert list(cw.names.cget("values"))==["EPSON TM-m30","POS-80"]
    cw.kind.set("drv");cw.changed();cw.name.set("POS-80")
    cw.win.small=r.small;grab(cw.win,"custport")
    cw.ok();pump(r)
    assert P.custombtn.cget("text")=="포트 지정\nPOS-80" and str(P.speedbox.cget("state"))=="disabled",P.custombtn.cget("text")
    grab(r,"printer_custom_driver")
    P.speed_buttons["지정"].invoke()
    assert pump(r,lambda:not r.is_testing and len(csent)==3,1.5) and csent[-1][0]["kind"]=="drv" and csent[-1][0]["name"]=="POS-80"
    assert "드라이버: POS-80   전송 성공" in r.result_text.get()
    # v14: USB printers are in the port list of 포트 지정, read again when the list opens
    conns=(app.pset.conn,app.pset.logo.conn)
    for c in conns:c.stop_poll()                       # their 2 s look would pick the printer that is only shown to this window
    realul=d['_pi_usb_list'];d['_pi_usb_list']=lambda:[]
    P.custombtn.invoke();pump(r)
    cw=P.customwin
    cw.kind.set("port");cw.changed()
    assert [v for v in cw.ports.cget("values") if "USB" in v]==["── USB 프린터 ──","USB: 연결된 프린터 (자동)"]      # always there
    d['_pi_usb_list']=lambda:[("TS400W","fake")]
    cw.load();cw.port.set("── USB 프린터 ──");cw.picked();pump(r)
    assert cw.port.get()=="USB: TS400W"                 # the connected one is shown by its name
    assert cw.port.get()=="USB: TS400W" and str(cw.bauds.cget("state"))=="disabled"
    cw.win.small=r.small;grab(cw.win,"custport_usb")
    cw.ok();pump(r)
    assert P.custombtn.cget("text")=="포트 지정\nTS400W" and str(P.speedbox.cget("state"))=="disabled"
    P.speed_buttons["지정"].invoke()
    assert pump(r,lambda:not r.is_testing and len(csent)==4,1.5) and csent[-1][0]["kind"]=="usb" and csent[-1][1]==("COM10",9600,False)
    assert "USB: TS400W   전송 성공" in r.result_text.get()
    d['_pi_usb_list']=realul
    for c in conns:c.schedule()
    d['_cp_send']=lambda t,payload:(_ for _ in ()).throw(OSError("fake"))
    P.speed_buttons["지정"].invoke()
    assert pump(r,lambda:not r.is_testing and "전송 실패" in r.result_text.get(),1.5)
    d['_cp_send'],d['_pi_drv_names']=realcp
    print("PASS 10 quick buttons, repeated clicks, busy state, success and error, drawer flag")
    # v3: the Device Manager button goes through the ShellExecute replacement, not the old method.
    def find(w,text):
        for c in w.winfo_children():
            if isinstance(c,tk.Button) and c.cget("text")==text:return c
            f=find(c,text)
            if f:return f
    dev=find(app.printer.page,"장치 관리자")
    assert dev is not None and dev.winfo_ismapped()
    # v9: 장치 관리자 sits in the middle of the result bar, PC IP and firewall to its right.
    pg=app.printer
    assert pump(r,lambda:pg.iplabel.cget("text")!="확인 중",1.0)
    assert pg.iplabel.cget("text")=="192.168.0.25 외 1",pg.iplabel.cget("text")
    assert pg.fwlabel.cget("text")=="방화벽 꺼짐: 공용",pg.fwlabel.cget("text")
    bar=dev.master
    mid=dev.winfo_rootx()+dev.winfo_width()/2-bar.winfo_rootx()
    assert abs(mid-bar.winfo_width()/2)<bar.winfo_width()*0.12,(mid,bar.winfo_width())
    assert pg.iplabel.winfo_rootx()>dev.winfo_rootx()+dev.winfo_width() and pg.fwlabel.winfo_rootx()>pg.iplabel.winfo_rootx()
    assert pg.fwlabel.winfo_rootx()+pg.fwlabel.winfo_width()<=bar.winfo_rootx()+bar.winfo_width()+1
    info=[]
    real_info=d['_ds_mb'].showinfo
    d['_ds_mb'].showinfo=lambda *a,**k:info.append(a)
    pg.iplabel.event_generate("<Button-1>");pump(r,secs=.05)
    d['_ds_mb'].showinfo=real_info
    assert info and "192.168.0.1" in info[0][1] and "공용   꺼짐   (그룹 정책)" in info[0][1],info
    # v9: port typed by hand under the 9100/5000 list.
    assert tuple(pg.port.cget("values"))==("9100","5000","직접 입력")
    r.ip_address.set("192.168.0.50")
    pg.custom.set("8080")
    assert r.ip_port.get()=="직접 입력"
    grab(r,"printer_port")
    pg.iptest.invoke()
    assert r.ip_ports[-1]=="8080" and r.ip_port.get()=="직접 입력",r.ip_ports
    warned=[]
    real_warn=d['_ds_mb'].showwarning
    d['_ds_mb'].showwarning=lambda *a,**k:warned.append(a)
    for bad in ("0","65536",""):
        pg.custom.set(bad);r.ip_port.set("직접 입력")
        n=len(r.ip_ports);pg.iptest.invoke()
        assert len(r.ip_ports)==n and warned,bad
    d['_ds_mb'].showwarning=real_warn
    pg.portentry.delete(0,"end");pg.portentry.insert(0,"12a3")
    assert pg.custom.get()=="","letters must not be typed"
    pg.custom.set("65535");pg.iptest.invoke();assert r.ip_ports[-1]=="65535"
    r.ip_port.set("5000");pg.port_pick()
    assert pg.custom.get()==""
    pg.iptest.invoke();assert r.ip_ports[-1]=="5000"
    r.ip_port.set("9100");r.ip_address.set("")
    print("PASS v9 printer bar layout, PC IP, firewall, custom IP port")
    shown=[];opened=[]
    real=d['_dm_shell_execute'],d['_dm_mb']
    d['_dm_mb']=type("M",(),{"showerror":staticmethod(lambda *a,**k:shown.append(a))})
    for code,text in ((0,"열었습니다"),(1223,"취소"),(740,"열지 못했")):
        d['_dm_shell_execute']=lambda t,code=code:(opened.append(t),code)[1]
        dev.invoke()
        assert pump(r,lambda:not getattr(r,"_dm_busy",False),secs=1.5)
        assert text in r.status_text.get(),(code,r.status_text.get())
    d['_dm_shell_execute'],d['_dm_mb']=real
    assert opened==["devmgmt.msc"]*3 and len(shown)==1 and "Win+X" in shown[0][1]
    assert "devices" not in r.calls
    print("PASS device manager button: ShellExecute path, UAC cancel quiet, failure message")
    # v11: 로고테스트 next to 프린터 테스트 inside the printer tab (four top tabs as before).
    assert [b.cget("text") for b,_ in app.buttons]==["프린터","장비확인","디스크","임시파일 정리"]
    lg=app.logo
    def heads(title):return [w.cget("text") for box in title.winfo_children() if isinstance(box,tk.Frame) and box is not lg.keybox for w in box.winfo_children() if isinstance(w,tk.Label)]
    assert heads(app.printer.title)==["프린터 테스트","로고테스트","프린터 세팅"]==heads(lg.title)==heads(app.pset.title)
    assert app.printer.page.winfo_ismapped() and not lg.page.winfo_ismapped()
    nav=[w for box in app.printer.title.winfo_children() if isinstance(box,tk.Frame) and box is not lg.keybox for w in box.winfo_children() if isinstance(w,tk.Label)]
    nav[1].event_generate("<Button-1>");pump(r)
    assert app.sub==1 and app.active==0 and lg.page.winfo_ismapped() and not app.printer.page.winfo_ismapped()
    assert str(lg.store.cget("state"))=="disabled" and str(lg.clearbtn.cget("state"))=="normal"
    pic=d['_ds_tk'].PhotoImage(master=r,width=420,height=140)
    pic.put("#FFFFFF",to=(0,0,420,140));pic.put("#000000",to=(30,30,390,110));pic.put("#FFFFFF",to=(60,50,360,90))
    pic.put("#000000",to=(80,60,340,80))
    lp=HERE/"_logo_sample.png";pic.write(str(lp),format="png")
    lg.load(str(lp));lp.unlink();pump(r)
    assert lg.made and lg.made[1]==576 and str(lg.store.cget("state"))=="normal",lg.made and lg.made[1:]
    grab(r,"logo")
    sentlg=[];asked=[]
    real=d['_lg_send'],d['_lg_clear'],d['_ds_mb'].askyesno
    d['_lg_send']=lambda port,baud,payload,stored=False,stop=None,usb=None,flow=False,wait=25:(sentlg.append((port,baud,payload[:3],stored,payload,flow,wait)),"answered")[1]
    d['_lg_clear']=lambda port,baud,stop=None,usb=None,style=None,flow=False:(sentlg.append((port,baud,"clear",style=="bixolon",style,flow)),"answered")[1]
    d['_ds_mb'].askyesno=lambda *a,**k:(asked.append(a),False)[1]
    lg.save();pump(r);lg.clear();pump(r)
    assert len(asked)==2 and "기존 로고는 모두 지워" in asked[0][1] and "되돌릴 수 없습니다" in asked[1][1] and not sentlg
    d['_ds_mb'].askyesno=lambda *a,**k:(asked.append(a),True)[1]
    lg.save()
    assert pump(r,lambda:lg.job is None and bool(sentlg),1.5)
    assert sentlg[-1][2]==b"\x1c\x71\x01" and sentlg[-1][3] and "다시 응답" in lg.status.cget("text"),sentlg
    lg.print_nv()
    assert pump(r,lambda:lg.job is None and len(sentlg)==2,1.5) and sentlg[-1][2]==b"\x1b\x40\x1c"
    lg.print_once()
    assert pump(r,lambda:lg.job is None and len(sentlg)==3,1.5) and sentlg[-1][2]==b"\x1b\x40\x1d"
    lg.clear()
    assert pump(r,lambda:lg.job is None and len(sentlg)==4,1.5) and sentlg[-1][2]=="clear" and "지우고" in lg.status.cget("text")
    # v13: EPSON EU-m30 stores NV graphics (GS ( L fn 66 + fn 67 key '01'), prints with fn 69, clears with fn 65; DTR/DSR, 60 s
    lg.device.set(d['_PS_DEVICES']["EU-m30"]["name"]);lg.device_changed();pump(r)
    assert lg.baud.get()=="115200"
    asked.clear();lg.save()
    assert pump(r,lambda:lg.job is None and len(sentlg)==5,1.5)
    assert "키 코드 01" in asked[-1][1] and "FS q" not in asked[-1][1],asked[-1]
    p=sentlg[-1]
    assert p[4][:9]==bytes.fromhex("1d284c040030423031") and p[4][9:12]==b"\x1d\x28\x4c" and p[4][14:17]==b"\x30\x43\x30" and p[5] and p[6]==60,p[:4]
    lg.print_nv()
    assert pump(r,lambda:lg.job is None and len(sentlg)==6,1.5) and sentlg[-1][4].startswith(bytes.fromhex("1b401d284c0600304530310101")) and sentlg[-1][5]
    lg.clear()
    assert pump(r,lambda:lg.job is None and len(sentlg)==7,1.5) and sentlg[-1][4:]==("epson","dtr")
    assert "키 코드와 상관없이" in asked[-1][1]
    assert lg.keybox.winfo_ismapped()
    # v14: another key code, typed; a bad one is refused before anything is sent
    lg.key.set("02");lg.save()
    assert pump(r,lambda:lg.job is None and len(sentlg)==8,1.5) and "키 코드 02" in asked[-1][1]
    assert sentlg[-1][4][:9]==bytes.fromhex("1d284c040030423032") and sentlg[-1][4][17:19]==b"02",sentlg[-1][4][:20]
    lg.print_nv()
    assert pump(r,lambda:lg.job is None and len(sentlg)==9,1.5) and sentlg[-1][4].startswith(bytes.fromhex("1b401d284c0600304530320101"))
    lg.key.set("1");lg.save();pump(r)
    assert len(sentlg)==9 and "글자 두 개" in lg.status.cget("text")
    lg.key.set("01")
    grab(r,"logo_eum30")
    lg.device.set(d['_PS_DEVICES']["SPP-300"]["name"]);lg.device_changed();pump(r)
    assert not lg.keybox.winfo_ismapped()
    d['_lg_send'],d['_lg_clear'],d['_ds_mb'].askyesno=real
    assert not r.is_testing
    app.select(1);app.select(0);pump(r)
    assert lg.page.winfo_ismapped()                 # the printer tab remembers 로고테스트
    nav=[w for box in lg.title.winfo_children() if isinstance(box,tk.Frame) and box is not lg.keybox for w in box.winfo_children() if isinstance(w,tk.Label)]
    nav[0].event_generate("<Button-1>");pump(r)
    assert app.sub==0 and app.printer.page.winfo_ismapped() and not lg.page.winfo_ismapped()
    # v11: 프린터 세팅 — choose a model, every apply asks first and shows the bytes; the CPP3000 DIP rows go out together.
    ps=app.pset
    nav=[w for box in app.printer.title.winfo_children() if isinstance(box,tk.Frame) and box is not lg.keybox for w in box.winfo_children() if isinstance(w,tk.Label)]
    nav[2].event_generate("<Button-1>");pump(r)
    assert app.sub==2 and ps.page.winfo_ismapped() and not app.printer.page.winfo_ismapped()
    assert ps.key()=="TS" and ps.conn.baud.get()=="19200" and len(ps.buttons)==8
    grab(r,"pset_ts")
    print("BAR ts",ps.bar.winfo_ismapped(),ps.rows.winfo_reqheight(),ps.canvas.winfo_height())
    assert not ps.bar.winfo_ismapped()               # v14: the bar only shows when the rows do not fit
    sentps=[];asked=[]
    realps=d['_pi_send'],d['_ds_mb'].askyesno
    d['_pi_send']=lambda port,baud,payload,usb=None,pause=0.0,flow=False:(sentps.append((port,baud,payload,pause,flow)),"sent")[1]
    d['_ds_mb'].askyesno=lambda *a,**k:(asked.append(a),False)[1]
    ps.vars["baud"].set("115200");ps.buttons[0].invoke();pump(r)
    assert len(asked)==1 and "연결이 끊깁니다" in asked[0][1] and "1F 1B 1F 00 00 01 FF 07" in asked[0][1] and not sentps,asked
    d['_ds_mb'].askyesno=lambda *a,**k:(asked.append(a),True)[1]
    ps.buttons[0].invoke()
    assert pump(r,lambda:ps.job is None and bool(sentps),1.5)
    assert sentps[-1][2]==bytes.fromhex("1f1b1f000001ff07") and ps.conn.baud.get()=="115200",sentps
    ps.device.set(d['_PS_DEVICES']["CPP3000"]["name"]);ps.device_changed();pump(r)
    assert ps.conn.baud.get()=="19200"
    grab(r,"pset_cpp")
    print("BAR cpp",ps.bar.winfo_ismapped(),ps.rows.winfo_reqheight(),ps.canvas.winfo_height())
    assert ps.bar.winfo_ismapped()==(ps.rows.winfo_reqheight()>ps.canvas.winfo_height()+1)
    ps.vars["dipbaud"].set("115200");ps.vars["dip2"].set("사용 안 함")
    dipbtn=[b for b in ps.buttons if b.cget("text").startswith("딥스위치")][0];dipbtn.invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==2,1.5)
    dip=sentps[-1][2]
    assert dip[1]==bytes.fromhex("1f1b1fc015141312111077") and dip[2]==bytes.fromhex("1f1b1fa1101112131415")+bytes([0b01111101]),dip      # DIP2 off, DIP7 off, DIP8 on
    ps.device.set(d['_PS_DEVICES']["SPP-300"]["name"]);ps.device_changed();pump(r)
    assert len(ps.buttons)==7 and ps.conn.baud.get()=="115200" and len(ps.devices.cget("values"))==11
    grab(r,"pset_spp")
    ps.vars["baud"].set("9600");ps.buttons[0].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==3,1.5)
    assert sentps[-1][2][1]==b"\x1d\x28\x45\x0a\x00\x03\x0821002222" and ps.conn.baud.get()=="9600",sentps[-1]
    # v14: the printer list has three groups; choosing a heading moves to its first printer
    vals=list(ps.devices.cget("values"))
    assert vals==["── 일반 프린터 ──","세우 SLK-TS100 · TS400","CPP3000","── 네트워크 프린터 ──","세우 SLK-TS400B (블루투스)","세우 SLK-TS400W (Wi-Fi)",
                  "BST PR-200 (Wi-Fi·블루투스)","── 키오스크 프린터 ──","K1 키오스크 (빅솔론 SPP-300)","T4 · T6 (SCP-380CII)","PS20 키오스크 (EPSON EU-m30)"],vals
    # v14: TS400B — the TS settings plus 블루투스 설정 (read with a faked printer, each save asks first and sends ESC b t …)
    assert not ps.netbtn.winfo_ismapped()
    ps.device.set(vals[4]);ps.device_changed();pump(r)
    assert ps.key()=="TS400B" and len(ps.buttons)==8 and ps.netbtn.winfo_ismapped() and "블루투스" in ps.netbtn.cget("text") and not ps.statbtn.winfo_ismapped()
    realbt,realwf=d['_sw_bt_read'],d['_sw_wifi_read']
    d['_sw_bt_read']=lambda port,baud,usb=None,ask=None:dict(name="SEWOO_BT",addr="00:11:22:33:44:55",disc="on",ble="SW_BLE",disc_on=False)
    ps.netbtn.invoke();pump(r)
    nw=ps.netwin
    nw.bt_read();assert pump(r,lambda:ps.job is None and nw.vars["name"].get()=="SEWOO_BT",1.5)
    assert "00:11:22:33:44:55" in nw.info.cget("text") and nw.vars["disc"].get()=="끄기" and nw.vars["ble"].get()=="SW_BLE"
    nw.vars["name"].set("가게1");nw.bt_name();pump(r);assert "영문" in nw.msg.cget("text")
    n0=len(sentps)
    nw.vars["name"].set("POS-01");nw.bt_name()
    assert pump(r,lambda:ps.job is None and len(sentps)==n0+1,1.5) and sentps[-1][2]==bytes.fromhex("1b62740781")+b"POS-01",sentps[-1]
    nw.vars["pair"].set("핀코드");nw.bt_pair()
    assert pump(r,lambda:ps.job is None and len(sentps)==n0+2,1.5) and sentps[-1][2]==bytes.fromhex("1b6274029a50")
    nw.vars["pin"].set("1234");nw.bt_pin()
    assert pump(r,lambda:ps.job is None and len(sentps)==n0+3,1.5) and sentps[-1][2]==bytes.fromhex("1b62740590")+b"1234"
    nw.win.small=r.small;grab(nw.win,"pset_bt")
    nw.close();pump(r)
    # v14: TS400W — read the Wi-Fi block, change SSID / password / fixed IP, the block goes back with only those changed
    ps.device.set(vals[5]);ps.device_changed();pump(r)
    assert ps.key()=="TS400W" and "Wi-Fi" in ps.netbtn.cget("text")
    blk=bytearray(b" "*1013);blk[2:14]=b"0011223344AA";blk[0x0E:0x17]=b"SW_1234\r\n";blk[0x30]=0x31;blk[0x31:0x51]=b"C0A86401FFFFFF00C0A8640108080808"
    blk[0x51]=0x32;blk[0x52:0x54]=b"01";blk[0x54]=0x30;blk[0xC1:0x101]=bytes(64);blk[0x101:0x105]=b"238C";blk=bytes(blk)
    d['_sw_wifi_read']=lambda port,baud,usb=None,ask=None:(3,blk)
    wrote=[]
    # a save: the module restarts, then the block is read back and its IP is tried
    def _wr(port,baud,block,usb=None):wrote.append(block);d['_sw_wifi_read']=lambda *a,**k:(3,took(block));return True
    took=lambda b:b
    realww=d['_sw_wifi_write'];d['_sw_wifi_write']=_wr;realrs,d['_SW_RESTART']=d['_SW_RESTART'],0.05
    realc0=d['_ps_ip_check'];d['_ps_ip_check']=lambda ip,port:None
    # the same as the PR-200 window: a free IP is looked for on opening and goes in; the printer's buttons are not blocked meanwhile
    realfree=d['_sw_free_ips'];lan=lambda *used:(lambda:realfree([("LAN","10.0.7.5","10.0.7.1")],lambda ip:ip.endswith(used)))
    d['_sw_free_ips']=lan(".190");ps.netbtn.invoke()
    nw=ps.netwin;four=lambda:[nw.vars[k].get() for k in ("dhcp","ip","mask","gateway")];fixed=["직접 입력","10.0.7.191","255.255.255.0","10.0.7.1"]
    assert "신호를 보내는" in nw.msg.cget("text") and ps.job is None and str(nw.freebtn.cget("state"))=="disabled"
    assert pump(r,lambda:nw.finding is None,1.5) and four()==fixed and "정보 읽기" in nw.msg.cget("text") and str(nw.freebtn.cget("state"))=="normal",four()
    # DHCP is read: the free one stays the default, what the printer has now is shown above; an own fixed address and one reached over IP stay
    dh=bytearray(blk);dh[0x51]=0x31;dh[0x31:0x39]=b"0A000709"
    def readas(block,first=True):
        d['_sw_wifi_read']=lambda port,baud,usb=None,ask=None:(3,bytes(block))
        if first:nw.block=None
        nw.wifi_read();assert pump(r,lambda:ps.job is None and nw.block==bytes(block),1.5);pump(r);return four()
    seen=d['_sw_wifi_parse'];d['_sw_wifi_parse']=lambda b:dict(seen(b),dhcp=True)
    assert readas(dh)==fixed and "IP 자동" in nw.info.cget("text") and "채웠습니다" in nw.msg.cget("text")
    assert readas(dh,False)[0].startswith("자동")                      # read again (after a save): the printer's own values
    ps.conn.port.set("IP: 10.0.7.9:9100");assert readas(dh)[0].startswith("자동");ps.conn.port.set("COM1")
    d['_sw_wifi_parse']=lambda b:dict(seen(b),dhcp=False)
    assert readas(dh)[1]=="10.0.7.9";nw.vars["free"].set("10.0.7.195");nw.free.event_generate("<<ComboboxSelected>>");pump(r)
    assert readas(dh)[1]=="10.0.7.195";nw.picked=""                        # picked by hand before reading: kept
    d['_sw_wifi_parse']=seen
    # the read ends before the search does
    nw.close();hold=threading.Event();d['_sw_free_ips']=lambda:(hold.wait(5),lan(".190")())[1]
    ps.netbtn.invoke();nw=ps.netwin;d['_sw_wifi_parse']=lambda b:dict(seen(b),dhcp=True)
    assert readas(dh)[0].startswith("자동") and nw.finding;hold.set();assert pump(r,lambda:nw.finding is None,1.5) and four()==fixed
    d['_sw_wifi_parse']=seen;nw.close()
    d['_sw_wifi_read']=lambda port,baud,usb=None,ask=None:(3,blk);d['_sw_free_ips']=lan(".190")
    ps.netbtn.invoke();nw=ps.netwin;assert pump(r,lambda:nw.finding is None,1.5)
    nw.wifi_save();pump(r);assert "먼저" in nw.msg.cget("text") and not wrote
    def _dead(port,baud,usb=None,ask=None):raise ValueError("답 없음")
    d['_sw_wifi_read'],_ok=_dead,d['_sw_wifi_read']
    nw.wifi_read();assert "읽는 중" in nw.msg.cget("text");assert pump(r,lambda:ps.job is None and "답 없음" in nw.msg.cget("text"),1.5)   # seen in this window
    d['_sw_wifi_read']=_ok
    nw.wifi_read();assert pump(r,lambda:ps.job is None and nw.block is not None,1.5)
    assert nw.vars["ssid"].get()=="SW_1234" and nw.vars["ip"].get()=="192.168.100.1" and "SoftAP" in nw.vars["mode"].get() and "INC" in nw.info.cget("text")
    # an access point of its own keeps its address; choosing the router mode brings the free one
    nw.vars["mode"].set(d['_SW_MODES']["1"]);nw.fields["mode"].event_generate("<<ComboboxSelected>>");pump(r);assert four()==fixed,four()
    nw.vars["ssid"].set("StoreAP");nw.vars["dhcp"].set("자동 (DHCP)");nw.vars["enc"].set(d['_SW_ENCS']["3"]);nw.vars["key"].set("secret123")
    assert str(nw.fields["mask"].cget("state"))=="disabled";nw.vars["dhcp"].set("직접 입력");assert str(nw.fields["mask"].cget("state"))=="normal"
    nw.vars["ip"].set("192.168.0.50");nw.vars["gateway"].set("192.168.0.1")
    nw.wifi_save()
    assert pump(r,lambda:ps.job is None and len(wrote)==1,1.5)
    w0=wrote[0]
    assert w0[0x0E:0x17]==b"StoreAP\r\n" and w0[0x51:0x52]==b"1" and w0[0x54:0x55]==b"3" and w0[0xBF:0xC1]==b"52" and w0[0x31:0x39]==b"C0A80032",w0[:0x60]
    assert "IP 192.168.0.50 " in nw.info.cget("text") and "다시 읽어 확인" in nw.msg.cget("text") and "192.168.0.50로 연결도" in nw.msg.cget("text"),nw.msg.cget("text")
    # the password field may stay empty for the same network; a value the printer did not take and a silent IP are named
    assert nw.vars["key"].get()=="";nw.vars["ip"].set("192.168.0.51");took=lambda b:w0;nw.wifi_save()
    assert pump(r,lambda:ps.job is None and len(wrote)==2,1.5) and wrote[1][0xC1:0x101]==w0[0xC1:0x101] and "IP 주소" in nw.msg.cget("text"),nw.msg.cget("text")
    took=lambda b:b;d['_ps_ip_check']=lambda ip,port:"timed out";nw.vars["ip"].set("192.168.0.50");nw.wifi_save()
    assert pump(r,lambda:ps.job is None and len(wrote)==3,1.5) and "아직 연결되지" in nw.msg.cget("text"),nw.msg.cget("text")
    nw.vars["ssid"].set("Other");nw.wifi_save();pump(r);assert "비밀번호도" in nw.msg.cget("text") and len(wrote)==3
    nw.vars["ssid"].set("StoreAP");d['_ps_ip_check']=realc0
    # 사용 가능한 IP 찾기, under the IP address: only free ones are listed, the chosen one becomes a fixed IP
    assert nw.fields["ip"].winfo_rooty()<nw.freebtn.winfo_rooty()<nw.fields["gateway"].winfo_rooty() and str(nw.free.cget("state"))=="readonly"
    d['_sw_free_ips']=lambda:realfree([("LAN","10.0.7.5","10.0.7.1")],lambda ip:not ip.endswith((".191",".200")))
    nw.vars["dhcp"].set("자동 (DHCP)");nw.freebtn.invoke();assert pump(r,lambda:nw.finding is None and "2개" in nw.msg.cget("text"),1.5),nw.msg.cget("text")
    assert list(nw.free.cget("values"))==["10.0.7.191","10.0.7.200"] and nw.vars["ip"].get()=="192.168.0.50"
    nw.vars["free"].set("10.0.7.191");nw.free.event_generate("<<ComboboxSelected>>");pump(r)
    assert [nw.vars[k].get() for k in ("dhcp","ip","mask","gateway")]==["직접 입력","10.0.7.191","255.255.255.0","10.0.7.1"] and "10.0.7.191:" in nw.iptest.cget("text")
    d['_sw_free_ips']=lambda:realfree([("LAN","10.0.7.5","10.0.7.1")],lambda ip:True)
    nw.freebtn.invoke();assert pump(r,lambda:nw.finding is None and "모두 사용 중" in nw.msg.cget("text"),1.5) and str(nw.free.cget("state"))=="disabled"
    d['_sw_free_ips']=realfree;nw.vars["ip"].set("192.168.0.50")
    # "이 IP로 시험 인쇄" (the last row): goes to the IP in the window, the chosen port stays
    assert nw.iptest.winfo_rooty()>max(b.winfo_rooty() for b in nw.acts.winfo_children()) and "192.168.0.50:9100" in nw.iptest.cget("text")
    assert nw.win.winfo_height()<=r.winfo_height(),(nw.win.winfo_height(),r.winfo_height())
    iptests=[];realipt=d['_sw_ip_test'];d['_sw_ip_test']=lambda ip,port:iptests.append((ip,port))
    nw.vars["ip"].set("");nw.iptest.invoke();pump(r);assert "비어" in nw.msg.cget("text") and not iptests
    nw.vars["ip"].set("192.168.0.50");nw.vars["port"].set("9x");nw.iptest.invoke();pump(r);assert "숫자" in nw.msg.cget("text") and not iptests
    nw.vars["port"].set("9100");nw.iptest.invoke()
    assert pump(r,lambda:ps.job is None and "보냈습니다" in nw.msg.cget("text"),1.5) and iptests==[("192.168.0.50",9100)] and ps.conn.port.get()=="COM1"
    d['_sw_ip_test']=lambda ip,port:"timed out"
    nw.iptest.invoke();assert pump(r,lambda:ps.job is None and "연결하지 못했습니다" in nw.msg.cget("text"),1.5) and "공유기" in nw.msg.cget("text")
    d['_sw_ip_test']=realipt
    # the window has no connect button any more; its IP waits in 무선 연결 (IP) on 프린터 세팅
    assert not [b for b in nw.acts.winfo_children() if "연결" in b.cget("text")] and ps.iptext.get()=="192.168.0.50"
    nw.win.small=r.small;grab(nw.win,"pset_wifi")
    ps.conn.port.set("IP: 192.168.0.50:9100");assert "읽고" in nw.hint.cget("text");nw.block=None;nw.vars["ssid"].set("")
    d['_sw_wifi_read']=lambda port,baud,usb=None,ask=None:(3,blk) if port.startswith("IP: ") else 1/0
    nw.readbtn.invoke();assert pump(r,lambda:ps.job is None and nw.vars["ssid"].get()=="SW_1234",1.5)
    nw.vars["dhcp"].set("자동 (DHCP)");n1=len(wrote);nw.wifi_save();assert "끊깁니다" in asked[-1][1]
    assert pump(r,lambda:ps.job is None and len(wrote)==n1+1 and "다시 연결" in nw.msg.cget("text"),1.5)
    ps.conn.port.set("드라이버: X");nw.wifi_read();pump(r);assert "드라이버" in nw.msg.cget("text")
    ps.conn.port.set("COM1");ps.iptext.set("192.168.0.50")
    nw.close();pump(r)
    # 무선 연결 (IP): the port changes only after the printer took the connection, then a setting goes to that IP
    realck=d['_ps_ip_check'];assert ps.ipbtn.winfo_ismapped() and ps.ipstate.winfo_rooty()+ps.ipstate.winfo_height()<=ps.status.winfo_rooty()
    ps.iptext.set("300.1.1.1");ps.ipbtn.invoke();pump(r);assert "올바르지" in ps.status.cget("text") and ps.conn.port.get()=="COM1"
    ps.iptext.set("192.168.0.50");d['_ps_ip_check']=lambda ip,port:"timed out"
    ps.ipbtn.invoke();assert pump(r,lambda:ps.job is None and "못했습니다" in ps.status.cget("text"),1.5) and ps.conn.port.get()=="COM1"
    d['_ps_ip_check']=lambda ip,port:None
    ps.ipbtn.invoke();assert pump(r,lambda:ps.job is None and "무선으로 연결했습니다" in ps.status.cget("text"),1.5)
    assert ps.conn.port.get()=="IP: 192.168.0.50:9100" and "IP: 192.168.0.50:9100" in list(ps.conn.ports.cget("values")) and "무선 사용 중" in ps.ipstate.cget("text")
    n0=len(sentps);ps.buttons[1].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==n0+1,1.5) and sentps[-1][0]=="IP: 192.168.0.50:9100",sentps[-1]
    # only what can be set over the network is shown; the rest comes back with its value when a cable is chosen
    shown=lambda:[w.cget("text") for w in ps.rows.winfo_children() if isinstance(w,tk.Label) and w.winfo_ismapped()]
    pump(r);assert "통신 속도" not in shown() and "USB 모드" not in shown() and "인쇄 농도" in shown(),shown()
    grab(r,"pset_wireless");ps.vars["baud"].set("38400");ps.conn.port.set("COM1");pump(r)
    assert "통신 속도" in shown() and "USB 모드" in shown() and ps.vars["baud"].get()=="38400"
    ps.conn.port.set("IP: 192.168.0.50:9100")
    ps.device.set("CPP3000");ps.device_changed();pump(r);assert "통신 속도" in shown() and "USB 모드" not in shown(),shown()
    ps.device.set(d['_PS_DEVICES']["EU-m30"]["name"]);ps.device_changed();pump(r);assert "핸드셰이크" not in shown() and "용지 폭" in shown(),shown()
    # PR-200 sends everything in one frame: over IP it must be read first, and the hidden two go back as read
    ps.device.set(vals[6]);ps.device_changed();pump(r);assert "통신 속도" not in shown() and "USB 통신 모드" not in shown()
    n1=len(sentps);ps.pr_apply();pump(r);assert "먼저" in ps.status.cget("text") and len(sentps)==n1
    realrd=d['_ps_pr_read'];d['_ps_pr_read']=lambda port,baud,usb=None:sentps[-1][2][6:] if len(sentps)>n1 else bytes([6,1,7,1,2,3,1,0,1,2,4])
    ps.pr_read();assert pump(r,lambda:ps.job is None and ps.pr_count==11,1.5)
    ps.vars["density"].set("8단계");ps.pr_apply();assert pump(r,lambda:ps.job is None and len(sentps)==n1+1,1.5)
    assert sentps[-1][2]==bytes.fromhex("1f1b11121402 0801070102030100010204") and "통신 속도 → 그대로" in asked[-1][1],sentps[-1]
    assert "다시 읽어 확인" in ps.status.cget("text"),ps.status.cget("text")
    grab(r,"pset_wireless_pr");d['_ps_pr_read']=realrd;d['_ps_ip_check']=realck;del sentps[n0:]
    d['_sw_bt_read'],d['_sw_wifi_read'],d['_sw_wifi_write']=realbt,realwf,realww;d['_SW_RESTART']=realrs
    r.found_printers=[];ps.conn.refresh();ps.conn.port.set("COM1");ps.conn.changed()
    # v14: BST PR-200 — read the 11 values, then everything goes out in one frame (1F 1B 11 12 14 02 …)
    ps.device.set(vals[6]);ps.device_changed();pump(r)
    assert ps.key()=="PR-200" and ps.conn.baud.get()=="9600" and ps.netbtn.winfo_ismapped() and "Wi-Fi" in ps.netbtn.cget("text")
    texts=[b.cget("text") for b in ps.buttons]
    assert texts==["현재 설정 읽기","설정 한 번에 저장","설정 초기화 (공장 값)"],texts
    realpr=d['_ps_pr_read'];d['_ps_pr_read']=lambda port,baud,usb=None:bytes([6,1,7,1,2,3,1,0,1,2,4])
    ps.buttons[0].invoke()
    assert pump(r,lambda:ps.job is None and ps.pr_count==11,1.5),ps.status.cget("text")
    assert ps.vars["baud"].get()=="115200" and ps.vars["melody"].get()=="멜로디 B" and ps.vars["margin"].get()=="20mm"
    ps.vars["density"].set("8단계");n0=len(sentps)
    ps.buttons[1].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==n0+1,1.5)
    assert sentps[-1][2]==bytes.fromhex("1f1b11121402 0801070102030100010204") and ps.conn.baud.get()=="115200",sentps[-1]
    grab(r,"pset_pr200")
    ps.buttons[2].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==n0+2,1.5) and sentps[-1][2]==bytes.fromhex("1f1b11121402 0600030000020000000001")
    assert ps.conn.baud.get()=="9600" and "초기화" in asked[-1][0]
    d['_ps_pr_read']=realpr
    # v14: PR-200 블루투스·Wi-Fi option (PrinterTest V5.2C commands, send only)
    # the default IP is a free one on this PC's network, 190..200; Wi-Fi and IP go out in one command, over a cable only
    realfree=d['_sw_free_ips'];d['_sw_free_ips']=lambda:realfree([("LAN","192.168.0.5","192.168.0.1")],lambda ip:ip.endswith(".190"))
    ps.netbtn.invoke();pump(r)
    nw=ps.netwin;assert nw.msg.cget("text"),"nothing said while looking"
    assert pump(r,lambda:nw.finding is None and nw.vars["ip"].get()=="192.168.0.191",1.5),nw.vars["ip"].get()
    assert nw.vars["name"].get()=="Printer001" and nw.vars["enc"].get()=="WPA2_AES_PSK" and "보내기만" in nw.hint.cget("text") and nw.vars["gateway"].get()=="192.168.0.1"
    assert nw.win.winfo_height()<=r.winfo_height() and "192.168.0.191:9100" in nw.iptest.cget("text"),nw.win.winfo_height()
    nw.vars["ip"].set("");nw.free_find(True);nw.vars["ip"].set("10.1.1.1");assert pump(r,lambda:nw.finding is None,1.5) and nw.vars["ip"].get()=="10.1.1.1"   # typed meanwhile: kept
    n0=len(sentps)
    nw.vars["name"].set("");nw.pr_bt();pump(r);assert "하나는" in nw.msg.cget("text") and len(sentps)==n0
    nw.vars["name"].set("POS-PR200");nw.vars["pin"].set("1234");nw.pr_bt()
    assert pump(r,lambda:ps.job is None and len(sentps)==n0+1,1.5)
    assert sentps[-1][2]==b"\x1f\x1b\x1fbts\r\nAT+NAMEPOS-PR200\r\nAT+PIN1234\r\n\r\n\x00\x00",sentps[-1]
    nw.vars["ip"].set("192.168.0.60");nw.pr_all();pump(r);assert "SSID" in nw.msg.cget("text") and len(sentps)==n0+1
    nw.vars["ssid"].set("StoreAP");nw.vars["key"].set("secret123");keep=ps.conn.port.get()
    ps.conn.port.set("IP: 1.2.3.4:9100");nw.pr_all();pump(r);assert "USB로 꽂고" in nw.msg.cget("text") and len(sentps)==n0+1;ps.conn.port.set(keep)
    nw.pr_all()
    assert pump(r,lambda:ps.job is None and len(sentps)==n0+2,1.5) and ps.iptext.get()=="192.168.0.60"
    assert sentps[-1][2]==bytes.fromhex("1f1b1fb4c0a8003cffffff00c0a8000106")+b"StoreAP\x00secret123\x00",sentps[-1]
    nw.pr_selftest();assert pump(r,lambda:ps.job is None and len(sentps)==n0+3,1.5) and sentps[-1][2]==b"\x1f\x1b\x1fg"
    d['_sw_free_ips']=realfree
    nw.win.small=r.small;grab(nw.win,"pset_pr200net")
    nw.close();pump(r)
    # v14: "USB로 바로인식" — a USB printer (or COM port) that appears is picked at once, in 프린터 세팅 and 로고테스트
    realul,realac=d['_pi_usb_list'],d['_pi_active_coms']
    plug=[];coms=["COM1"]
    d['_pi_usb_list']=lambda:list(plug);d['_pi_active_coms']=lambda read=None:list(coms)
    for c in (ps.conn,lg.conn):c.poll(again=False);c.port.set("COM1")
    plug.append(("TS400W","\\\\?\\usb#vid_0525&pid_a700#x#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}"))
    for c in (ps.conn,lg.conn):c.poll(again=False)
    assert ps.conn.port.get()=="USB: TS400W" and lg.conn.port.get()=="USB: TS400W",(ps.conn.port.get(),lg.conn.port.get())
    assert "새로 연결된" in ps.status.cget("text") and str(ps.conn.bauds.cget("state"))=="disabled"
    del plug[:];coms.append("COM7")
    ps.conn.poll(again=False)
    assert ps.conn.port.get()=="COM7" and "COM7" in ps.status.cget("text"),ps.conn.port.get()
    # choosing a Wi-Fi model with one USB printer plugged in picks it
    plug.append(("PR-200","\\\\?\\usb#vid_1fc9&pid_2016#y#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}"))
    ps.conn.poll(again=False);ps.conn.port.set("COM1");ps.conn.changed()
    ps.device.set(vals[4]);ps.device_changed();pump(r)
    assert ps.conn.port.get()=="USB: PR-200" and "USB로 연결된" in ps.status.cget("text")
    # v14: the USB printer is an entry of the port list; there is no separate box or 찾기 for it
    vals2=list(ps.conn.ports.cget("values"))
    assert vals2[vals2.index("── USB 프린터 ──")+1:][:2]==["USB: 연결된 프린터 (자동)","USB: PR-200"] and str(ps.conn.bauds.cget("state"))=="disabled"
    grab(r,"pset_usb")
    del plug[:];del coms[1:]
    for c in (ps.conn,lg.conn):c.poll(again=False);c.port.set("COM1");c.changed()
    d['_pi_usb_list'],d['_pi_active_coms']=realul,realac
    for c in (ps.conn,lg.conn):c.seen=None;c.poll(again=False)
    ps.device.set(vals[6]);ps.device_changed();pump(r)
    del sentps[3:]
    ps.device.set(vals[7]);ps.device_changed();pump(r)
    assert not ps.netbtn.winfo_ismapped()
    assert ps.device.get()==d['_PS_DEVICES']["SPP-300"]["name"] and ps.key()=="SPP-300"
    lgv=list(lg.devices.cget("values"))
    assert lgv==vals,lgv
    # v13: EPSON EU-m30 settings (GS ( E fn 1 / fn 5 / fn 2), DTR/DSR; the width warning is in the confirm box
    ps.device.set(d['_PS_DEVICES']["EU-m30"]["name"]);ps.device_changed();pump(r)
    assert len(ps.buttons)==9 and ps.conn.baud.get()=="115200"
    assert ps.statbtn.winfo_ismapped() and "DTR/DSR" in ps.flowlabel.cget("text")
    # v14: status (DLE EOT 2 / 4) — cover open, paper near end
    realst=d['_ps_ep_status']
    d['_ps_ep_status']=lambda port,baud,usb=None,flow=False:(b"\x16",b"\x1e")
    ps.statbtn.invoke()
    assert pump(r,lambda:ps.job is None and "EU-m30 상태" in ps.status.cget("text"),1.5),ps.status.cget("text")
    assert "커버 열림" in ps.status.cget("text") and "용지 부족" in ps.status.cget("text")
    d['_ps_ep_status']=lambda port,baud,usb=None,flow=False:(b"",b"")
    ps.statbtn.invoke()
    assert pump(r,lambda:ps.job is None and "답하지" in ps.status.cget("text"),1.5)
    d['_ps_ep_status']=realst
    grab(r,"pset_eum30")
    ps.vars["density"].set("120%");ps.buttons[1].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==4,1.5)
    assert sentps[-1][2][1]==bytes.fromhex("1d2845040005050400") and sentps[-1][3:]==(0.5,"dtr"),sentps[-1]
    ps.vars["width"].set("58mm");ps.buttons[3].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==5,1.5) and "용지 가이드" in asked[-1][1]
    # v14: handshake → XON/XOFF; the program follows it for COM
    ps.vars["handshake"].set("XON/XOFF");ps.buttons[5].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==6,1.5)
    assert sentps[-1][2][1]==bytes.fromhex("1d28450300 0b 03 31") and sentps[-1][4]=="dtr",sentps[-1]
    assert d['_PS_EP_FLOW'][0]=="xon" and "XON/XOFF" in ps.flowlabel.cget("text")
    ps.vars["handshake"].set("DTR/DSR (기본)");ps.buttons[5].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==7,1.5) and sentps[-1][4]=="xon" and d['_PS_EP_FLOW'][0]=="dtr"
    del sentps[5:]
    lg.key.set("05")
    ps.vars["toplogo"].set("켜기 · 가운데");ps.buttons[6].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==6,1.5) and "키 코드 05" in asked[-1][1]
    assert sentps[-1][2]==bytes.fromhex("1b401c284506003e0230353100"),sentps[-1]
    lg.key.set("01")
    del sentps[5:]
    ps.vars["baud"].set("9600");ps.buttons[0].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==6,1.5)
    assert sentps[-1][2][1]==bytes.fromhex("1d284506000b01")+b"9600" and ps.conn.baud.get()=="9600",sentps[-1]
    ps.vars["baud"].set("115200 (기본)");ps.buttons[0].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==7,1.5) and ps.conn.baud.get()=="115200"
    del sentps[3:]
    # v13: installed printer drivers are in the port list (fax / PDF left out); speed and 찾기 are off for them.
    realenum=d['_pi_drv_enum']
    d['_pi_drv_enum']=lambda:["BIXOLON SRP-350III","Microsoft Print to PDF","Fax","CPP3000 Printer"]
    ps.conn.refresh()
    vals=list(ps.conn.ports.cget("values"))
    assert "드라이버: BIXOLON SRP-350III" in vals and "드라이버: CPP3000 Printer" in vals and not any("PDF" in v or "Fax" in v for v in vals),vals
    ps.conn.port.set("드라이버: CPP3000 Printer");ps.conn.changed()
    assert str(ps.conn.bauds.cget("state"))=="disabled" and str(ps.conn.find.cget("state"))=="disabled"
    ps.device.set(d['_PS_DEVICES']["CPP3000"]["name"]);ps.device_changed();pump(r)
    dipbtn=[b for b in ps.buttons if b.cget("text").startswith("딥스위치")][0];dipbtn.invoke()
    assert "드라이버: CPP3000 Printer" in asked[-1][1],asked[-1]
    assert pump(r,lambda:ps.job is None and len(sentps)==4,1.5)
    assert sentps[-1][0]=="드라이버: CPP3000 Printer" and ps.conn.usb["드라이버: CPP3000 Printer"]=="CPP3000 Printer",sentps[-1]
    # v14: CPP3000 USB mode through the driver — ESC @ first like the Gprinter tool, and the confirm box says to power-cycle
    ps.vars["usbmode"].set("가상 COM (VCOM)")
    ub=[b for b in ps.buttons if b.cget("text")=="적용"][-1];ub.invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==5,1.5),len(sentps)
    assert sentps[-1][2]==[b"\x1b\x40",bytes.fromhex("1f1b1fa316171819181767")] and "전원을 껐다 켜야" in asked[-1][1],(sentps[-1],asked[-1][1])
    del sentps[4:]
    grab(r,"pset_driver")
    d['_pi_drv_enum']=realenum;ps.conn.port.set("COM1");ps.conn.refresh()
    d['_pi_send'],d['_ds_mb'].askyesno=realps
    assert not r.is_testing
    nav=[w for box in ps.title.winfo_children() if isinstance(box,tk.Frame) for w in box.winfo_children() if isinstance(w,tk.Label)]
    nav[0].event_generate("<Button-1>");pump(r)
    # v14: IP 프린터 찾기 — scans this PC's /24 on 9100 (faked here), lists what answered, fills the IP field;
    # the found printers and the typed IP show up as 'IP: a.b.c.d:9100' in the 로고테스트·프린터 세팅 port lists.
    realns=d['_ns_scan'],d['_ni_ip_list']
    d['_ni_ip_list']=lambda:[("이더넷","192.168.0.25","192.168.0.1")]
    d['_ns_scan']=lambda pres,own=(),stop=None,progress=None,**k:(progress and progress(254,254),[("192.168.0.50",9100),("192.168.0.77",15000)])[1]
    nav[0].event_generate("<Button-1>");pump(r)
    pr=app.printer
    pr.scanbtn.invoke()
    sw=pr.scanwin
    assert pump(r,lambda:sw.list.size()==2,2.0),sw.list.size()
    assert "192.168.0.1~254" in sw.head.cget("text") and "2대" in sw.head.cget("text"),sw.head.cget("text")
    sw.win.small=r.small;grab(sw.win,"ipscan")
    sw.list.selection_clear(0,"end");sw.list.selection_set(1);sw.use();pump(r)
    assert r.ip_address.get()=="192.168.0.77" and r.ip_port.get()==d['_UI_CUSTOM'] and pr.custom.get()=="15000" and not sw.win.winfo_exists()
    ps.conn.refresh()
    vals=list(ps.conn.ports.cget("values"))
    assert "IP: 192.168.0.77:15000" in vals and "IP: 192.168.0.50:9100" in vals,vals
    ps.conn.port.set("IP: 192.168.0.50:9100");ps.conn.changed()
    assert str(ps.conn.bauds.cget("state"))=="disabled"
    ps.conn.port.set("COM1");ps.conn.changed()
    # v14: the port list shows the COM ports this PC has now, then USB printers, drivers and IP printers, under headings
    realac,realenum=d['_pi_active_coms'],d['_pi_drv_enum']
    d['_pi_active_coms']=lambda read=None:["COM1","COM3","COM12"]
    d['_pi_drv_enum']=lambda:["CPP3000 Printer","Microsoft Print to PDF"]
    ps.conn.refresh()
    vals=list(ps.conn.ports.cget("values"))
    assert vals[:4]==["── COM 포트 ──","COM1","COM3","COM12"] and "COM2" not in vals,vals
    assert vals.index("── 프린터 드라이버 ──")<vals.index("드라이버: CPP3000 Printer")<vals.index("── IP 프린터 ──")<vals.index("IP: 192.168.0.77:15000"),vals
    assert vals[4:6]==["── USB 프린터 ──","USB: 연결된 프린터 (자동)"],vals      # fixed: there without a USB printer too
    assert app.printer.all.cget("text")=="전체 테스트"
    ps.conn.port.set("── IP 프린터 ──");ps.conn.picked()
    assert ps.conn.port.get()==vals[vals.index("── IP 프린터 ──")+1] and str(ps.conn.bauds.cget("state"))=="disabled"
    ps.conn.port.set("── COM 포트 ──");ps.conn.picked()
    assert ps.conn.port.get()=="COM1" and str(ps.conn.bauds.cget("state"))=="readonly"
    ps.conn.port.set("COM12");ps.conn.picked();assert ps.conn.port.get()=="COM12"
    ps.conn.port.set("COM5");ps.conn.refresh();assert ps.conn.port.get()=="COM1"      # a COM port that went away
    pnav=[w for box in pr.title.winfo_children() if isinstance(box,tk.Frame) and box is not lg.keybox for w in box.winfo_children() if isinstance(w,tk.Label)]
    pnav[2].event_generate("<Button-1>");pump(r)
    assert ps.page.winfo_ismapped()
    r.tk.call("ttk::combobox::Post",str(ps.conn.ports));pump(r,secs=.2)
    grab(r,"pset_ports")
    r.tk.call("ttk::combobox::Unpost",str(ps.conn.ports));pump(r)
    pnav=[w for box in ps.title.winfo_children() if isinstance(box,tk.Frame) and box is not lg.keybox for w in box.winfo_children() if isinstance(w,tk.Label)]
    pnav[0].event_generate("<Button-1>");pump(r)
    assert pr.page.winfo_ismapped()
    lg.conn.refresh()
    assert list(lg.conn.ports.cget("values"))==list(ps.conn.ports.cget("values"))
    d['_pi_active_coms'],d['_pi_drv_enum']=realac,realenum
    ps.conn.refresh();ps.conn.port.set("COM1");ps.conn.changed()
    d['_ns_scan'],d['_ni_ip_list']=realns
    print("PASS logo: inside the printer tab next to 프린터 테스트, preview, save/clear ask first, FS q, NV print, print once, clear")
    app.select(1)
    dv=app.touch
    assert app.buttons[1][0].cget("text")=="장비확인"
    assert pump(r,lambda:dv.work is None and dv.info is not None,secs=2)
    assert dv.badge.cget("text")=="후보", dv.badge.cget("text")
    names=[x["model"]["name"] for x in dv.results if x["level"]==1]
    assert "200 시리즈 NA-200" in names and "250 시리즈 NA-250" in names, names
    assert any(x["model"]["name"]=="SRP-350III" and x["level"]==2 for x in dv.results)
    assert len(dv.tables[0][1].get_children())==len(dv.results)
    grab(r,'device')
    dv.setmode(1);pump(r)
    vals=[dv.tables[1][1].item(i,"values") for i in dv.tables[1][1].get_children()]
    assert ("CPU","Intel(R) N95") in [tuple(v) for v in vals], vals
    grab(r,'deviceinfo')
    dv.setmode(2);pump(r)
    assert dv.record()['vid']=='32D7' and "권장 프로그램" in dv.note._whole
    grab(r,'devicetouch')
    dv.setmode(3);pump(r)
    assert len(dv.tables[3][1].get_children())==len(d['_DI_MODELS'])
    grab(r,'devicelist')
    # v14: double-click a 장비 목록 row for its whole entry; 출처 leaves out the parts quoting the user ('사용자 말')
    ct=dv.tables[3][1]
    pick=next((i for i,m in enumerate(d['_DI_MODELS']) if "사용자 말" in m["source"]),0)
    ct.selection_set(str(pick));ct.focus(str(pick));pump(r)
    assert "사용자 말" not in dv.note._whole and "더블클릭하면 자세히" in dv.note._whole,dv.note._whole
    assert ct.bind("<Double-1>") and ct.bind("<Return>")
    mw=dv.model_detail();pump(r)
    txt=[w for w in mw.winfo_children() if isinstance(w,tk.Text)][0].get("1.0","end")
    m=d['_DI_MODELS'][pick]
    assert txt.startswith(m["maker"]+" "+m["name"]) and "사용자 말" not in txt and "판정: " in txt,txt
    mw.small=r.small;grab(mw,'devicedetail')
    mw.destroy();pump(r)
    # v10: USB 체크 sub-tab
    dv.setmode(4);pump(r)
    ut=dv.usbtree
    assert len(ut.get_children())==11, ut.get_children()
    top=ut.get_children()[0]
    assert ut.item(top,"values")[0]=="드라이버 없음" and "bad" in ut.item(top,"tags"), ut.item(top)
    assert dv.count.cget("text")=="USB 4개 · COM 7개 · 문제 1", dv.count.cget("text")
    pr=next(i for i in ut.get_children() if ut.item(i,"values")[3]=="1504:0123")
    assert ut.item(pr,"values")[1]=="프린터" and ut.item(pr,"values")[4].startswith("BIXOLON 3.2.0.0"), ut.item(pr)
    assert [ut.item(i,"values")[2] for i in ut.get_children() if ut.item(i,"values")[3]=="본체"]==["COM%d"%n for n in range(1,7)]
    ser=next(i for i in ut.get_children() if ut.item(i,"values")[3]=="067B:2303")
    assert ut.item(ser,"values")[2]=="COM7", ut.item(ser)
    ut.selection_set(ser);pump(r)
    assert "oem12.inf" in dv.note._whole and "허브 1 · 포트 4" in dv.note._whole, dv.note._whole
    grab(r,'deviceusb')
    ut.yview_moveto(1);pump(r);grab(r,'deviceusb_com');ut.yview_moveto(0)
    ut.item(pr,open=True);ut.selection_set(pr);pump(r)
    grab(r,'deviceusb_open')
    win=dv.usb_detail();pump(r,secs=.3)
    x,y=win.winfo_rootx(),win.winfo_rooty()
    ImageGrab.grab(bbox=(x,y,x+win.winfo_width(),y+win.winfo_height())).save(HERE/(("small" if r.small else "big")+"deviceusb_detail.png"))
    win.destroy()
    dv.setmode(1);pump(r)
    vals=[tuple(dv.tables[1][1].item(i,"values")) for i in dv.tables[1][1].get_children()]
    assert ("USB 체크","USB 장치 4개 · COM COM1, COM2, COM3, COM4, COM5, COM6, COM7 · 문제 1개 · 확인 필요 0개 (USB 체크 탭에서 자세히)") in vals, vals
    print("PASS USB 체크 tab: states, kinds, drivers, parts, detail window")
    # v10: 디스크 view
    dv.setmode(5);pump(r)
    dt=dv.disktree
    assert len(dt.get_children())==3 and dv.count.cget("text")=="하드디스크 3개 · 주의 1", dv.count.cget("text")
    assert dv.tabs[5][0].cget("text")=="하드디스크"
    assert dt.item("d0","values")[0]=="정상 · SSD (SATA) · 250 GB · C: · Windows", dt.item("d0")
    assert dt.item("d1","values")[0].startswith("주의 · HDD (SATA) · 1 TB"), dt.item("d1")
    assert dt.item("d2","values")[0].startswith("확인 불가 · 종류 미상 (USB)"), dt.item("d2")
    grab(r,'devicedisk')
    dt.selection_set("d1");dt.see("d1");pump(r)
    assert "재할당된 섹터 8개" in dv.note._whole, dv.note._whole
    grab(r,'devicedisk_hdd')
    win=dv.disk_detail();pump(r,secs=.3)
    x,y=win.winfo_rootx(),win.winfo_rooty()
    ImageGrab.grab(bbox=(x,y,x+win.winfo_width(),y+win.winfo_height())).save(HERE/(("small" if r.small else "big")+"devicedisk_detail.png"))
    win.destroy()
    print("PASS 하드디스크 view: model, size, hours, health, detail")
    dv.copy()
    clip=r.clipboard_get()
    assert "하드디스크: 3개" in clip and "Samsung SSD 860 EVO 250GB" in clip, clip
    assert "USB 체크: USB 장치 4개" in clip and "067B:2303" in clip and "COM 포트 COM1 | 본체(USB 아님)" in clip, clip
    assert "판정: 후보" in clip and "CPU: Intel(R) N95" in clip and "USB/HID: VID 1504 PID 0123" in clip, clip
    assert r.winfo_width()==800
    dv.setmode(0)
    print("PASS device tab: candidates, printer name, PC info, touch IC, catalog, copy")
    # v5: the user's measured unit (J1900, O.E.M / EIBD-SGA, EETI touch) shows as 확인.
    d['_di_collect']=lambda:J1900_INFO
    dv.scan()
    assert pump(r,lambda:dv.work is None and dv.info is J1900_INFO,secs=2)
    assert dv.badge.cget("text")=="확인", dv.badge.cget("text")
    assert dv.results[0]["model"]["name"]=="J100" and dv.results[0]["level"]==2
    grab(r,'device_j1900')
    d['_di_collect']=lambda:DEV_INFO
    dv.scan()
    assert pump(r,lambda:dv.work is None and dv.info is DEV_INFO,secs=2)
    print("PASS device tab: measured J100 unit confirmed")
    # v7: versions in the header and the device tab footer; new equipment data from GitHub applies right away.
    assert app.version.cget("text")=="v14"
    assert not app.updater.auto
    foot=dv.datainfo._whole
    base=d['_DI_DATA_VERSION']
    app.updater.checked=""
    dv.show_versions()
    right=dv.verinfo.cget("text")
    assert right=="프로그램 v14 · 장비 데이터 v%d · 갱신 기록 없음"%base, right
    assert "켤 때마다 자동으로 확인합니다" in dv.datainfo._whole and "데이터 프로그램 내장" in dv.datainfo._whole, dv.datainfo._whole
    assert str(dv.upbtn["state"])=="normal"
    import json as _j
    doc=_j.loads((HERE.parent/'src'/'fixture_devices_v2.json').read_text(encoding='utf-8'))
    doc["data_version"]=base+1
    doc["models"].append(dict(maker="아임유",name="시험 모델 X1",kind="POS",codes=["X1TEST"]))
    raw=_j.dumps(doc,ensure_ascii=False).encode()
    n=len(d['_DI_MODELS'])
    msg=app.updater.apply_data({"data":(d['_di_parse_doc'](raw,7),raw)})
    assert "v%d에서 v%d로"%(base,base+1) in msg, msg
    assert pump(r,lambda:dv.work is None,secs=2)
    assert len(dv.tables[3][1].get_children())==n+1==len(d['_DI_MODELS'])
    assert "장비 데이터 v%d · "%(base+1) in dv.verinfo.cget("text") and "GitHub 최신" in dv.datainfo._whole, dv.datainfo._whole
    assert dv.badge.cget("text")=="후보", dv.badge.cget("text")
    grab(r,'device_v7_data')
    d['_di_use'](d['_DI_BUILTIN'],"내장")
    dv.data_changed()
    assert pump(r,lambda:dv.work is None,secs=2)
    assert len(dv.tables[3][1].get_children())==n
    print("PASS v7: versions shown, data update applied and judged again")
    # v8: the startup check's outcome stays in the footer.
    app.updater.result="09:05 확인: 프로그램 최신, 데이터 최신"
    app.updater.checked="2026-12-21 09:05"
    app.updater.notify()
    assert dv.datainfo._whole.startswith("09:05 확인: 프로그램 최신, 데이터 최신"), dv.datainfo._whole
    # v9: versions and the last update time bottom right, inside the window.
    assert dv.verinfo.cget("text")=="프로그램 v14 · 장비 데이터 v%d · 갱신 2026-12-21 09:05"%base, dv.verinfo.cget("text")
    pump(r,secs=.05)
    page=dv.verinfo.winfo_toplevel()
    assert dv.verinfo.winfo_rootx()+dv.verinfo.winfo_width()<=page.winfo_rootx()+page.winfo_width()
    assert dv.verinfo.winfo_rootx()>dv.upbtn.winfo_rootx()
    grab(r,'device_v8_footer')
    app.updater.result=""
    app.updater.checked=""
    app.updater.notify()
    print("PASS v8/v9: startup check result, versions and update time in the footer")
    app.touch.start()
    pump(r)
    tr=app.touch.full
    tr.begin('A',120,150)
    tr.end('A',120,150)
    tr.begin('B',195,215)
    tr.move('B',250,260)
    tr.begin('C',360,225)
    assert len(tr.contacts)==2 and len(tr.canvas.find_withtag('trace'))==3
    tr.reset()
    assert len(tr.canvas.find_withtag('trace'))==0
    tr.close()
    app.select(2)
    u=app.disk
    pump(r)
    grab(r,"idle")
    u.pick.set(str(HERE.parent/'src'));u.changed();u.begin()
    assert pump(r,lambda:u.scanjob is None and not u.viewjob and bool(u.rows),3)
    assert u.scanner.total==sum(f.stat().st_size for f in (HERE.parent/'src').rglob('*') if f.is_file())
    grab(r,"diskreal")
    u.scope=(data(),"C:\\")
    u.path="C:\\"
    u.pick.set(u.path);u.scanner.n=241720;u.scanner.errors=7;u.scanner.issues=[('C:\\protected','접근 실패')]
    u.excluded.pack(side="right")
    u.vol=tuple(int(q*1024**3) for q in [238.1,130.8,107.3])
    u.safety=d['_ds_safety_for'](u.scope[0],"C:\\",d['threading_event'](),ROOTS)
    G=1024**3
    users=next(x for x in u.scope[0].dirs if x.name=='Users')
    appdata=users.dirs[0].dirs[0]
    assert u.safety.parts=={0:1800*1024**2,1:800*1024**2}, u.safety.parts   # v9: whole Temp
    assert u.safety.system==sum(int(a*G) for a in (34.3,15.9,8.5,1.02))+appdata.size-1800*1024**2, u.safety.system
    assert u.safety.inside(d['_DSItem']('Users','C:\\Users',1,users))==2600*1024**2
    u.draw_volume();u.query_now()
    pump(r)
    assert u.rows and u.rows[0].name=='Windows' and u.visible_total==u.scope[0].size
    assert u.table.set('0','warn')=='삭제 금지'
    assert u.table.set('1','warn')=='삭제 금지'
    assert u.table.set('2','warn')=='삭제 금지'
    assert u.table.set('3','warn')==''
    assert u.table.set('4','warn')=='삭제 금지'
    texts=[u.map.itemcget(item,"text") for item in u.map.find_all() if u.map.type(item)=="text"]
    assert "정리 가능 2.54 GB" in texts, texts
    vtexts=[u.volbar.itemcget(item,"text") for item in u.volbar.find_all() if u.volbar.type(item)=="text"]
    assert "2.54 GB 확보" in vtexts and "정리하면 최대 약" in vtexts, vtexts
    fills={u.map.itemcget(item,"fill") for item in u.map.find_all() if u.map.type(item)=="rectangle"}
    assert fills & set(d['_DS_SAFE_FILL'][0]) and fills & set(d['_DS_SAFE_FILL'][1]), fills
    assert r.winfo_width()==800 and r.winfo_height()==(530 if r.small else 600), (r.winfo_width(),r.winfo_height())
    assert any(u.map.itemcget(item,"text")=="삭제 금지" for item in u.map.find_all() if u.map.type(item)=="text")
    grab(r,"disk")
    u.map.event_generate('<Button-1>',x=30,y=36)
    pump(r)
    assert u.choice.name=='Windows'
    u.enter()
    pump(r)
    assert u.inside and u.scope[0].name=='Windows'
    u.up()
    pump(r)
    assert not u.inside
    # Drill into the profile: Temp and Downloads are green, Documents is not.
    u.choice=next(x for x in u.rows if x.name=='Users');u.enter();pump(r)
    u.choice=next(x for x in u.rows if x.name=='POS');u.enter();pump(r)
    names={x.name:u.safety.kind_of(x) for x in u.rows}
    assert names=={'AppData':0,'Documents':1,'Downloads':2}, names
    grab(r,"profile")
    u.choice=next(x for x in u.rows if x.name=='Downloads');u.enter();pump(r)
    kinds={x.name:u.safety.kind_of(x) for x in u.rows}
    assert kinds=={'포스 설치안내.pdf':2,'매장 행사.mp4':2,'setup.exe':1}, kinds
    assert u.table.set('0','warn')=='정리 가능'
    u.up(True);pump(r)
    assert not u.inside
    u.gainbtn.invoke();pump(r)
    assert app_ref[0].active==3
    app_ref[0].select(2);pump(r)
    u.setmode(2)
    assert pump(r,lambda:u.typejob is None and bool(u.typerows),2)
    sizes,counts=u.typedata
    assert counts[0]==12 and sizes[3]==100*1024**2 and sum(counts)==51, (sizes,counts)
    assert not u.tablebox.winfo_ismapped()
    grab(r,"types")
    top=next(y0 for t,y0,y1 in u.typerows if t==0)
    u.map.event_generate('<Button-1>',x=60,y=int(top)+5)
    assert pump(r,lambda:u.viewjob is None and bool(u.rows),2)
    assert u.mode==1 and u.tfilter==0 and len(u.rows)==12 and all(x.name.endswith('.mp4') for x in u.rows)
    assert u.tablebox.winfo_ismapped()
    grab(r,"typevideo")
    u.setmode(0);pump(r)
    u.setmode(1)
    pump(r)
    assert u.matches==51
    u.term.set('*.mp4')
    pump(r,secs=.5)
    assert all(r.name.endswith('.mp4') for r in u.rows) and len(u.rows)==12
    grab(r,"large")
    u.term.set('NO_SUCH_FILE')
    u.query_now()
    pump(r)
    assert not u.rows
    u.clear_query();pump(r)
    assert len(u.rows)==51
    u.begin()
    u.begin()
    pump(r,secs=.35)
    assert not u.scanjob and not u.scope
    app.select(3)
    t=app.cleanup
    assert t.days==0 and t.age.get()=='전체 기간'
    grab(r,"idleclean")
    entries=d['_CLFile']
    names=["2026_설치안내.pdf","상품 사진.jpg","동영상_샘플.mp4","거래 내역.csv","지난달 안내장.pdf","포스 배경.png","메뉴 구성.txt","원격지원_안내.pdf"]
    def fake_scan(stop,kind,days):
        return r"C:\Users\POS\Downloads",[entries(n,n,(1,i,24000000//(i+1),0,0),1793000000-i*10000) for i,n in enumerate(names)],4
    d['_cl_scan']=fake_scan
    t.kind.current(1);t.reset();t.scan();pump(r)
    assert len(t.rows)==8 and not t.checked
    assert not t.batchbtn.winfo_ismapped() and not t.allbtn.winfo_ismapped()
    t.bulk();assert t.preview is None
    t.choose(True);assert not t.checked
    for ix in ("1","4"):
        x,y,w,h=t.list.bbox(ix,"fn")
        t.list.event_generate("<Button-1>",x=x+w//2,y=y+h//2)
        t.list.event_generate("<ButtonRelease-1>",x=x+w//2,y=y+h//2)
        pump(r,secs=.05)
    assert sorted(t.checked)==[1,4]
    called=[]
    d['_cl_send_to_bin']=lambda *a:called.append(a)
    t.submit()
    assert not called and t.checked=={1,4}
    grab(r,'clean')
    try:
        d['_ds_mb'].askyesno=lambda *a,**kw:True
        d['_cl_send_to_bin']=lambda base,chosen,kind,days,hwnd:(called.append([x.name for x in chosen]) or (chosen,""))
        t.submit()
        assert t.busy and pump(r,lambda:not t.busy,1.5)
        assert called==[[names[1],names[4]]] and not t.checked and len(t.rows)==6
    finally:
        d['_ds_mb'].askyesno=lambda *a,**kw:False
    t.kind.current(0);t.reset();assert not t.checked and not t.rows
    pump(r,secs=.08)
    assert t.batchbtn.winfo_ismapped()
    mode=[]
    class MockBatch:
        def __init__(self,days=0):
            self.days=days
            self.running=[]
            self.rows=[]
            self.roots={0:"/Temp",6:"/Windows/Temp",2:"/INetCache"}
            self.seen=self.skipped=self.count=self.removed_bytes=self.done=0
            self.admin=False
            self.unavailable=[]
            self.stopped=False
        def collect(self,stop):
            for i in range(114):
                kind=(0,6,2)[i%3]
                n="cache_"+str(i)+(".png" if kind==2 else ".tmp")
                self.rows.append((kind,entries(n,self.roots[kind]+("/IE/AB12CD34/" if kind==2 else "/test/")+n,(1,i,2300400//(i+1),0,0),1793000000-i*10000)))
            self.size=sum(row.size for k,row in self.rows)
            self.skipped=37
            return self
        def apply(self,stop,selection):
            mode.append(selection)
            self.count=len(selection)-1
            self.removed_bytes=self.size-220
            return self
    d['_CLBatch']=MockBatch
    def run_mock(stop,kind,days):
        assert kind==0
        batch=MockBatch(days).collect(stop)
        return batch,[x[1] for x in batch.rows],batch.skipped
    d['_cl_scan']=run_mock
    t.scan()
    assert pump(r,lambda:not t.work,1.5)
    assert len(t.rows)==114 and t.allbtn.winfo_ismapped() and not t.checked
    assert not t.adminbtn.winfo_ismapped()
    names_shown={t.list.set(i,"fn").split("  ·  ")[0] for i in t.list.get_children()}
    assert names_shown=={"사용자 Temp","Windows Temp","인터넷 임시파일"},names_shown
    # v9: Windows Temp needs administrator rights; the tab offers to open the program again that way.
    t.base.admin=True;t.base.unavailable=[d['_CL_ADMIN_NOTE']]
    t.need_admin(True);pump(r,secs=.05)
    assert t.adminbtn.winfo_ismapped()
    grab(r,'admin')
    asked=[]
    try:
        d['_ds_mb'].askyesno=lambda *a,**kw:(asked.append(a) or True)
        d['_cl_run_as_admin']=lambda hwnd:5
        t.adminbtn.invoke()
        assert asked and "관리자 권한으로 열지 않았습니다" in str(t.note["text"]) and r.winfo_exists()
    finally:d['_ds_mb'].askyesno=lambda *a,**kw:False
    t.need_admin(False);pump(r,secs=.05)
    assert not t.adminbtn.winfo_ismapped()
    print("PASS v9 temp locations shown and administrator prompt")
    t.some.invoke();assert len(t.checked)==100
    t.next.invoke();assert t.index==1
    t.allbtn.invoke();assert t.checked==set(range(114))
    t.toggle('111');assert len(t.checked)==113
    t.prev.invoke();assert len(t.checked)==113
    t.allbtn.invoke()
    grab(r,'selectall')
    t.none.invoke();assert not t.checked and str(t.bin['state'])=='disabled'
    t.allbtn.invoke();t.toggle("3")
    sent_tmp=[]
    try:
        d['_ds_mb'].askyesno=lambda *a,**kw:True
        d['_cl_send_to_bin']=lambda base,chosen,kind,days,hwnd:(sent_tmp.extend(chosen) or (chosen,""))
        retained=t.rows[3]
        t.submit()
        assert t.busy and pump(r,lambda:not t.busy,1.5)
        assert len(sent_tmp)==113 and t.rows==[retained] and t.base.rows[0][1] is retained
    finally:d['_ds_mb'].askyesno=lambda *a,**kw:False
    t.age.current(2);t.reset();assert t.days==7 and not t.rows
    t.batchbtn.invoke();first=t.preview
    assert pump(r,lambda:first.job is None,1.5)
    assert first.batch.days==7 and len(first.chosen)==114
    first.back.invoke()
    t.age.current(0);t.reset();t.scan();assert pump(r,lambda:not t.work,1.5)
    t.allbtn.invoke()
    t.toggle('1')
    for accept in [False,True]:
        t.batchbtn.invoke()
        prev=t.preview
        assert prev and pump(r,lambda:prev.job is None,1.5)
        assert prev.stage=="review" and len(prev.table.get_children())==100
        assert prev.chosen==set(range(114))-{1}
        prev.none.invoke()
        assert not prev.chosen and str(prev.confirm['state'])=='disabled'
        prev.allbtn.invoke()
        assert prev.chosen==set(range(114))
        if not accept:
            prev.win.small=r.small
            grab(prev.win,"batch")
            prev.next.invoke()
            assert len(prev.table.get_children())==14
            prev.back.invoke()
            assert not mode and not t.busy
        else:
            prev.next.invoke();prev.toggle("110");prev.prev.invoke()
            assert prev.chosen==set(range(114))-{110}
            prev.confirm.invoke()
            assert pump(r,lambda:prev.stage=="finished",1.5)
            prev.back.invoke()
            assert mode==[set(range(114))-{110}] and not t.busy and "112개" in str(t.note["text"])
    print("PASS batch confirm, pagination, cancel and progress summary")
    print("PASS UI",r.small)
for small in (False,True):
 r=Printer(small)
 def run():
    try:verify(r)
    except BaseException as ex:errors.append(str(ex));traceback.print_exc()
    finally:
        if getattr(r,'_ss_app',None):r._ss_app.close()
        else:r.destroy()
 r.after(350,run)
 r.mainloop()
 if errors: break
assert not errors,errors
