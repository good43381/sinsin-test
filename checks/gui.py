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
    assert len(app.printer.speed_buttons)==10
    for i in range(1,11):
        port='COM'+str(i)
        r.open_cash_drawer.set(i==4)
        app.printer.speed_buttons[port].invoke()
        app.printer.speed_buttons[port].invoke()
        assert r.is_testing and str(r.all_test_button['state'])=='disabled'
        assert pump(r,lambda:not r.is_testing,secs=1.5)
        assert r.selected_port.get()==port and len(sent)==i and sent[-1]==(port,(port,9600,i==4))
        assert ('실패' if i==6 else '성공') in r.result_text.get()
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
    def heads(title):return [w.cget("text") for box in title.winfo_children() if isinstance(box,tk.Frame) for w in box.winfo_children() if isinstance(w,tk.Label)]
    assert heads(app.printer.title)==["프린터 테스트","로고테스트","프린터 세팅"]==heads(lg.title)==heads(app.pset.title)
    assert app.printer.page.winfo_ismapped() and not lg.page.winfo_ismapped()
    nav=[w for box in app.printer.title.winfo_children() if isinstance(box,tk.Frame) for w in box.winfo_children() if isinstance(w,tk.Label)]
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
    assert pump(r,lambda:lg.job is None and len(sentlg)==7,1.5) and sentlg[-1][4:]==("epson",True)
    assert "키 코드와 상관없이" in asked[-1][1]
    grab(r,"logo_eum30")
    lg.device.set(d['_PS_DEVICES']["SPP-300"]["name"]);lg.device_changed();pump(r)
    d['_lg_send'],d['_lg_clear'],d['_ds_mb'].askyesno=real
    assert not r.is_testing
    app.select(1);app.select(0);pump(r)
    assert lg.page.winfo_ismapped()                 # the printer tab remembers 로고테스트
    nav=[w for box in lg.title.winfo_children() if isinstance(box,tk.Frame) for w in box.winfo_children() if isinstance(w,tk.Label)]
    nav[0].event_generate("<Button-1>");pump(r)
    assert app.sub==0 and app.printer.page.winfo_ismapped() and not lg.page.winfo_ismapped()
    # v11: 프린터 세팅 — choose a model, every apply asks first and shows the bytes; the CPP3000 DIP rows go out together.
    ps=app.pset
    nav=[w for box in app.printer.title.winfo_children() if isinstance(box,tk.Frame) for w in box.winfo_children() if isinstance(w,tk.Label)]
    nav[2].event_generate("<Button-1>");pump(r)
    assert app.sub==2 and ps.page.winfo_ismapped() and not app.printer.page.winfo_ismapped()
    assert ps.key()=="TS" and ps.conn.baud.get()=="19200" and len(ps.buttons)==8
    grab(r,"pset_ts")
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
    ps.vars["dipbaud"].set("115200");ps.vars["dip2"].set("사용 안 함")
    dipbtn=[b for b in ps.buttons if b.cget("text").startswith("딥스위치")][0];dipbtn.invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==2,1.5)
    dip=sentps[-1][2]
    assert dip[1]==bytes.fromhex("1f1b1fc015141312111077") and dip[2]==bytes.fromhex("1f1b1fa1101112131415")+bytes([0b01111101]),dip      # DIP2 off, DIP7 off, DIP8 on
    ps.device.set(d['_PS_DEVICES']["SPP-300"]["name"]);ps.device_changed();pump(r)
    assert len(ps.buttons)==7 and ps.conn.baud.get()=="115200" and len(ps.devices.cget("values"))==5
    grab(r,"pset_spp")
    ps.vars["baud"].set("9600");ps.buttons[0].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==3,1.5)
    assert sentps[-1][2][1]==b"\x1d\x28\x45\x0a\x00\x03\x0821002222" and ps.conn.baud.get()=="9600",sentps[-1]
    # v13: EPSON EU-m30 settings (GS ( E fn 1 / fn 5 / fn 2), DTR/DSR; the width warning is in the confirm box
    ps.device.set(d['_PS_DEVICES']["EU-m30"]["name"]);ps.device_changed();pump(r)
    assert len(ps.buttons)==6 and ps.conn.baud.get()=="115200"
    grab(r,"pset_eum30")
    ps.vars["density"].set("120%");ps.buttons[1].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==4,1.5)
    assert sentps[-1][2][1]==bytes.fromhex("1d2845040005050400") and sentps[-1][3:]==(0.5,True),sentps[-1]
    ps.vars["width"].set("58mm");ps.buttons[3].invoke()
    assert pump(r,lambda:ps.job is None and len(sentps)==5,1.5) and "용지 가이드" in asked[-1][1]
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
    grab(r,"pset_driver")
    d['_pi_drv_enum']=realenum;ps.conn.port.set("COM1");ps.conn.refresh()
    d['_pi_send'],d['_ds_mb'].askyesno=realps
    assert not r.is_testing
    nav=[w for box in ps.title.winfo_children() if isinstance(box,tk.Frame) for w in box.winfo_children() if isinstance(w,tk.Label)]
    nav[0].event_generate("<Button-1>");pump(r)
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
    assert app.version.cget("text")=="v13"
    assert not app.updater.auto
    foot=dv.datainfo._whole
    base=d['_DI_DATA_VERSION']
    app.updater.checked=""
    dv.show_versions()
    right=dv.verinfo.cget("text")
    assert right=="프로그램 v13 · 장비 데이터 v%d · 갱신 기록 없음"%base, right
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
    assert dv.verinfo.cget("text")=="프로그램 v13 · 장비 데이터 v%d · 갱신 2026-12-21 09:05"%base, dv.verinfo.cget("text")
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
