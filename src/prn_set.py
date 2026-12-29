# v11: 프린터 세팅 — printer models the user sent setting tools for, and the commands those tools send.
# The bytes come from reading the vendor tools (not running them):
#   TS100/TS400  Configuration Utility (SLK-TS, .NET) and MemorySaver 3.05: 1F 1B 1F ... commands
#   CPP3000      佳博设置工具 1.0.1.3 (GP80SettingTool, .NET): soft DIP 1F 1B 1F A1 ..., density 1F 1B 1F A9 ...
#   SCP-380CII   NvImage_PrtSet (T4T6, native): 02 00 81 00 ... packets, ESC c 3, 1F 43 n
#   SPP-300      BIXOLON Utility (native): memory switches with GS ( E — enter 1D 28 45 03 00 01 'IN',
#                set 1D 28 45 0A 00 03 n + 8 characters bit 8..bit 1 ('1' on, '0' off, '2' keep), end 1D 28 45 04 00 02 'OUT';
#                the bit tables are the SPP-300 user manual's (Manual_User_SPP-300_KOR_V1.00).
#   (SAM4S GIANT-100 was taken off the list at the user's request.)
#   EU-m30       (v13, user's request) Epson ESC/POS Command Reference, EU-m30 command list: user setting mode GS ( E fn 1
#                'IN' / fn 2 'OUT' (ends the mode with a software reset), customized values fn 5 [a nL nH]
#                (a=3 paper width 2/6, a=5 density 65530..6 = 70..130%, a=6 speed 1..13, a=100 autocut on cover close 0/1),
#                USB class fn 15 a=1 d=48 vendor / 49 printer, serial speed fn 11 a=1 + ASCII digits (the EU-m30 Developer's
#                Guide rev D 3.5.2 (5) names fn 11; the reference's fn 11 tables list EU-m30 with a=1..4, default "115200").
_PS_TSP=b"\x1f\x1b\x1f"
def _ps_ts(group,item,value=None):
    return _PS_TSP+bytes((0,0,1,group,item))+(bytes((value,)) if value is not None else b"")
_PS_SCP_HEAD=bytes((2,0,0x81,0))+bytes(8)
def _ps_scp(pre,mid,tail):
    return bytes((2,0,pre,0))+bytes(8)+bytes((mid[0],0,mid[1],0))+bytes(tail)

_PS_BXL_IN=b"\x1d\x28\x45\x03\x00\x01IN"
_PS_BXL_OUT=b"\x1d\x28\x45\x04\x00\x02OUT"
def _ps_bxl(sw,on):
    """One Bixolon memory switch change: on maps bit number (1..8) to 1/0; other bits are kept ('2')."""
    chars="".join("2" if b not in on else ("1" if on[b] else "0") for b in range(8,0,-1))
    return [_PS_BXL_IN,b"\x1d\x28\x45\x0a\x00\x03"+bytes((sw,))+chars.encode("ascii"),_PS_BXL_OUT]
def _ps_bits(sw,names,rows):
    """rows: (label, string of bits as the manual prints them, highest bit first) for the bit numbers in names."""
    return [(label,_ps_bxl(sw,{b:int(v) for b,v in zip(names,pattern)})) for label,pattern in rows]

def _ps_ep(a,n):
    """EU-m30 customized value (GS ( E fn 5) inside user setting mode. n is 0..65535 (negative density wraps)."""
    n&=0xFFFF
    return [_PS_BXL_IN,b"\x1d\x28\x45\x04\x00\x05"+bytes((a,n&255,n>>8)),_PS_BXL_OUT]
def _ps_ep_baud(bps):
    digits=str(bps).encode("ascii")
    return [_PS_BXL_IN,bytes((0x1d,0x28,0x45,2+len(digits),0,0x0b,1))+digits,_PS_BXL_OUT]
def _ps_ep_usb(d):
    return [_PS_BXL_IN,b"\x1d\x28\x45\x03\x00\x0f\x01"+bytes((d,)),_PS_BXL_OUT]
def _ps_ep_density():
    order=[100]+[p for p in range(70,135,5) if p!=100]
    return [("%d%%%s"%(p," (기본)" if p==100 else ""),_ps_ep(5,(p-100)//5)) for p in order]

# choice lists: (label, bytes or list of bytes)
_PS_DEVICES={
  "SPP-300":dict(name="빅솔론 SPP-300 (K1 키오스크)",baud=115200,clear="bixolon",
      note="BIXOLON Utility와 같은 가상 메모리 스위치 명령입니다. 적용하면 프린터가 다시 시작하고, 매뉴얼대로 전원을 껐다 켜면 확실히 반영됩니다.",
      items=[
        dict(key="baud",label="통신 속도",baud=True,choices=_ps_bits(8,(7,6,5),[("115200","000"),("57600","001"),("38400","010"),
             ("19200","011"),("9600","100"),("4800","101"),("2400","110")])),
        dict(key="speed",label="인쇄 속도",choices=_ps_bits(1,(3,2,1),[("250mm/s","000"),("230mm/s","010"),("200mm/s","001"),("170mm/s","011"),
             ("150mm/s","100"),("130mm/s","101"),("120mm/s","110"),("100mm/s","111")])),
        dict(key="density",label="인쇄 농도",choices=_ps_bits(1,(8,7,6),[("100%","000"),("105%","100"),("110%","101"),("95%","001"),("90%","010")])),
        dict(key="cut",label="오토 커터",choices=_ps_bits(5,(2,1),[("부분 절단","00"),("전체 절단","01"),("명령대로","10"),("절단 안 함","11")])),
        dict(key="cols",label="한 줄 칼럼 (폰트 A)",choices=_ps_bits(10,(8,7),[("48칼럼","00"),("42칼럼","01"),("44칼럼","10")])),
        dict(key="width",label="인쇄 폭",choices=_ps_bits(7,(1,),[("3인치 (80mm)","0"),("2인치 (58mm)","1")])),
        dict(key="font2",label="2바이트 폰트",choices=_ps_bits(12,(5,4,3,2,1),[("한글 (KS5601)","00001"),("STD (코드페이지)","00000")])),
      ]),
  "TS":dict(name="세우 SLK-TS100 · TS400",baud=19200,clear="blank",
      note="Configuration Utility·MemorySaver와 같은 명령입니다. 속도를 바꾸면 바로 새 속도로 다시 연결해야 합니다.",
      items=[
        dict(key="baud",label="통신 속도",baud=True,choices=[("9600",_ps_ts(0xFF,4)),("19200",_ps_ts(0xFF,5)),("38400",_ps_ts(0xFF,6)),
             ("115200",_ps_ts(0xFF,7)),("57600",_ps_ts(0xFF,8))]),
        dict(key="density",label="인쇄 농도",choices=[("%d단계"%n,b"\x1b\x42\x02\x03"+_PS_TSP+bytes((0x13,0x14,0,n))) for n in range(1,9)]),
        dict(key="cut",label="오토 커터",choices=[("사용",_ps_ts(0xFF,0,1)),("사용 안 함",_ps_ts(0xFF,0,0))]),
        dict(key="buzzer",label="부저",choices=[("사용",_ps_ts(0xFF,1,1)),("사용 안 함",_ps_ts(0xFF,1,0))]),
        dict(key="cpl",label="한 줄 글자 수",choices=[("48자",_ps_ts(0xFF,2,0)),("42자",_ps_ts(0xFF,2,1))]),
        dict(key="drawer",label="절단 시 돈통 열기",choices=[("사용",_ps_ts(0xFF,3,1)),("사용 안 함",_ps_ts(0xFF,3,0))]),
        dict(key="codepage",label="코드페이지",choices=[("한국어 (949)",[_PS_TSP+b"\xff\x00\x00",_ps_ts(0xFE,2)]),
             ("PC437",_ps_ts(0xFE,4)),("PC850",_ps_ts(0xFE,6))]),
        dict(key="usbmode",label="USB 모드",usb=True,choices=[("USB 프린터",_PS_TSP+b"\xb8\x13\x14\x00\x01"),("가상 COM",_PS_TSP+b"\xb8\x13\x14\x01\x00")]),
      ]),
  "CPP3000":dict(name="CPP3000 (가보 설정 툴)",baud=19200,clear="blank",
      note="딥스위치 설정 8개는 한 번에 적용되고 프린터가 다시 켜집니다(소프트 딥스위치를 켬).",
      dip=True,
      items=[
        dict(key="dip1",label="커터",dip=0,choices=[("사용",0),("사용 안 함",1)]),
        dict(key="dip2",label="부저",dip=1,choices=[("사용",0),("사용 안 함",1)]),
        dict(key="dip3",label="농도 (딥스위치)",dip=2,choices=[("연하게",0),("진하게",1)]),
        dict(key="dip4",label="문자 방식",dip=3,choices=[("2바이트 (한글·중문)",0),("1바이트 (영문)",1)]),
        dict(key="dip5",label="한 줄 글자 수",dip=4,choices=[("48자",0),("42자",1)]),
        dict(key="dip6",label="커터·돈통 (주문 알림)",dip=5,choices=[("사용",0),("사용 안 함",1)]),
        dict(key="dipbaud",label="통신 속도",baud=True,dipbaud=True,choices=[("9600",(1,0)),("19200",(0,0)),("38400",(1,1)),("115200",(0,1))]),
        dict(key="density",label="인쇄 농도 (단계)",choices=[(str(n),_PS_TSP+bytes((0xA9,6,5,4,3,2,1,v))) for n,v in
             zip(range(1,11),(0x16,0x61,1,2,3,4,5,6,7,8))]),
        dict(key="width",label="인쇄 폭",choices=[("80mm",_PS_TSP+bytes((0xA4,1,2,3,0x11,0x12,0x13,0x55))),("58mm",_PS_TSP+bytes((0xA4,1,2,3,0x11,0x12,0x13,0x33)))]),
        dict(key="cover",label="커버 닫으면 절단",choices=[("사용",_PS_TSP+bytes((0xB0,4,6,8,8,6,4,0x56))),("사용 안 함",_PS_TSP+bytes((0xB0,4,6,8,8,6,4,0x65)))]),
        dict(key="usbmode",label="USB 모드",usb=True,choices=[("USB 프린터 (UTP)",_PS_TSP+bytes((0xA3,0x16,0x17,0x18,0x19,0x18,0x17,0x76))),
             ("가상 COM (VCOM)",_PS_TSP+bytes((0xA3,0x16,0x17,0x18,0x19,0x18,0x17,0x67)))]),
      ]),
  "SCP":dict(name="SCP-380CII (T4 · T6)",baud=9600,clear="blank",
      note="NvImage 툴의 SCP-380CII Setting과 같은 명령입니다.",
      items=[
        dict(key="baud",label="통신 속도",baud=True,choices=[("9600",_ps_scp(0x81,(1,0x82),(0,0))),("19200",_ps_scp(0x81,(1,0x82),(1,1))),
             ("115200",_ps_scp(0x81,(1,0x82),(4,4)))]),
        dict(key="cols",label="한 줄 글자 수",choices=[("42자",_ps_scp(0x92,(3,0x93),(0x0D,1,0xF8,0xF4))),("48자",_ps_scp(0x92,(3,0x93),(0x0D,0,0,0x0D)))]),
        dict(key="buzzer",label="부저",choices=[("사용",_ps_scp(0x82,(2,0x82),(0xE5,0,0xE5))),("사용 안 함",_ps_scp(0x82,(2,0x82),(0xE1,0,0xE1)))]),
        dict(key="near",label="용지 거의 없음 센서",choices=[("사용",b"\x1b\x63\x33\x01"),("사용 안 함",b"\x1b\x63\x33\x00")]),
        dict(key="cut",label="커터 방식",choices=[("명령대로",_ps_scp(0x92,(2,0x92),(0x0C,0,0x0C))),("전체 절단",_ps_scp(0x92,(2,0x92),(0x0C,2,0x0E))),
             ("부분 절단",_ps_scp(0x92,(2,0x92),(0x0C,1,0x0D)))]),
        dict(key="jam",label="용지 걸림 센서",choices=[("사용",_ps_scp(0x92,(2,0x92),(0x84,1,0x85))),("사용 안 함",_ps_scp(0x92,(2,0x92),(0x84,0,0x84)))]),
        dict(key="feed",label="절단 후 이송",choices=[("%dmm"%n,bytes((0x1F,0x43,n))) for n in (0,3,5,7,10,15,20)]),
      ]),
}
_PS_DEVICES["EU-m30"]=dict(name="EPSON EU-m30",baud=115200,clear="epson",logo="epson",flow=True,pause=0.5,
      note="EU-m30 매뉴얼과 Epson 명령 자료의 사용자 설정 명령(GS ( E)입니다. 적용하면 프린터가 다시 시작합니다.",
      items=[
        dict(key="baud",label="통신 속도",baud=True,choices=[("%d%s"%(b," (기본)" if b==115200 else ""),_ps_ep_baud(b))
             for b in (115200,57600,38400,19200,9600,4800,2400)]),
        dict(key="density",label="인쇄 농도",choices=_ps_ep_density()),
        dict(key="speed",label="인쇄 속도",choices=[("%d단계%s"%(n," (가장 빠름·기본)" if n==13 else (" (가장 느림)" if n==1 else "")),_ps_ep(6,n))
             for n in range(13,0,-1)]),
        dict(key="width",label="용지 폭",choices=[("80mm (기본)",_ps_ep(3,6)),("58mm",_ps_ep(3,2))],
             warn="58mm로 쓰려면 58mm 용지 가이드를 먼저 끼워야 합니다. Epson 안내로는 58mm로 쓴 뒤 80mm로 되돌리면 안 됩니다(헤드·커터 손상)."),
        dict(key="cover",label="커버 닫으면 자동 절단",choices=[("사용 (기본)",_ps_ep(100,1)),("사용 안 함",_ps_ep(100,0))]),
        dict(key="usbmode",label="USB 모드",usb=True,choices=[("프린터 클래스 (기본)",_ps_ep_usb(49)),("벤더 클래스",_ps_ep_usb(48))],
             warn="벤더 클래스로 바꾸면 Windows USB 프린터 목록과 일반 드라이버로는 연결되지 않고 Epson 전용 드라이버가 필요합니다."),
      ])
_PS_ORDER=("SPP-300","TS","CPP3000","SCP","EU-m30")
def _ps_names():return [_PS_DEVICES[k]["name"] for k in _PS_ORDER]
def _ps_key(name):
    for k in _PS_ORDER:
        if _PS_DEVICES[k]["name"]==name:return k
    return "SPP-300"

def _ps_dip_byte(picks):
    """CPP3000 soft DIP: bit k is 1 when DIP k+1 is OFF (the tool's unchecked box). picks: key -> choice index."""
    dev=_PS_DEVICES["CPP3000"]
    on=[False]*8
    for it in dev["items"]:
        if "dip" in it:on[it["dip"]]=bool(it["choices"][picks.get(it["key"],0)][1])
        if it.get("dipbaud"):
            d7,d8=it["choices"][picks.get(it["key"],0)][1]
            on[6],on[7]=bool(d7),bool(d8)
    return sum(1<<k for k in range(8) if not on[k])

def _ps_dip_payload(picks):
    """The Gprinter tool's main window: 'Enable DIP Setting' (开启DIP设置) sends C0 15..10 77 and restarts;
    'Set DIP' sends ESC @, A1 10..15 + byte and restarts. (C0 .. AA is the other window's '硬件 DIP 开关 开启', i.e.
    the printer goes back to its hardware switches, so the soft values were ignored.) Both in one go, one restart."""
    return [b"\x1b\x40",
            _PS_TSP+bytes((0xC0,0x15,0x14,0x13,0x12,0x11,0x10,0x77)),      # use the soft DIP values
            _PS_TSP+bytes((0xA1,0x10,0x11,0x12,0x13,0x14,0x15,_ps_dip_byte(picks))),
            _PS_TSP+bytes((0x09,0x09,0x06,0x06,0x66))]                  # restart the printer

def _ps_hex(payload):
    parts=payload if isinstance(payload,(list,tuple)) else [payload]
    return " | ".join(" ".join("%02X"%b for b in p) for p in parts)

class _PSConn:
    """Port (COM1..10, USB printers and printer drivers) and speed with 찾기, shared by 로고테스트 and 프린터 세팅."""
    def __init__(self,owner,parent,root,row0):
        self.owner=owner
        self.usb={}
        self.port=_ds_tk.StringVar(value=root.selected_port.get() if root.selected_port.get() in _PI_COMS else "COM1")
        self.baud=_ds_tk.StringVar(value="115200")
        _ui_label(parent,"포트",13,True).grid(row=row0,column=0,sticky="w",padx=(0,8),pady=2)
        box=_ui_frame(parent);box.grid(row=row0,column=1,sticky="ew",pady=2);box.columnconfigure(0,weight=1)
        self.ports=_ui_combo(box,_PI_COMS,textvariable=self.port,width=8)
        self.ports.grid(row=0,column=0,sticky="ew")
        self.ports.bind("<<ComboboxSelected>>",lambda e:self.changed())
        self.ports.bind("<Button-1>",lambda e:self.refresh(),add="+")
        _ui_label(parent,"속도",13,True).grid(row=row0+1,column=0,sticky="w",padx=(0,8),pady=2)
        sp=_ui_frame(parent);sp.grid(row=row0+1,column=1,sticky="ew",pady=2);sp.columnconfigure(0,weight=1)
        self.bauds=_ui_combo(sp,_LG_BAUDS,textvariable=self.baud,width=7)
        self.bauds.grid(row=0,column=0,sticky="ew")
        self.find=_ui_button(sp,"찾기",owner.find_baud,"soft",12,padx=6,pady=2)
        self.find.grid(row=0,column=1,padx=(5,0))
        self.refresh()
    def refresh(self):
        try:found=_pi_usb_list()
        except Exception:found=[]
        self.usb={_PI_USB_TAG+label:path for label,path in found}
        self.usb.update({_PI_DRV_TAG+name:name for name in _pi_drv_names()})      # v13: installed printer drivers
        self.ports.configure(values=list(_PI_COMS)+list(self.usb))
        if _pi_is_usb(self.port.get()) and self.port.get() not in self.usb:self.port.set("COM1")
        self.changed()
    def changed(self):
        usb=_pi_is_usb(self.port.get())
        state="disabled" if usb else "readonly"
        self.bauds.configure(state=state)
        self.find.configure(state="disabled" if usb or self.owner.job else "normal")
    def get(self):return self.port.get(),self.baud.get(),self.usb

class _UIPrinterSet:
    def __init__(self,root,host,logo):
        self.root=root;self.logo=logo;self.job=None
        page,title=_ui_page(host,"프린터 세팅")
        self.page=page;self.title=title
        page.rowconfigure(1,weight=1)
        body=_ui_frame(page);body.grid(row=1,column=0,sticky="nsew")
        body.columnconfigure(0,weight=4,uniform="pset");body.columnconfigure(1,weight=6,uniform="pset");body.rowconfigure(0,weight=1)
        gutter=10 if _UI_SHORT else 14
        left=_ui_card(body,16);left.grid(row=0,column=0,sticky="nsew",padx=(0,gutter//2));left.columnconfigure(1,weight=1)
        _ui_label(left,"프린터",13,True).grid(row=0,column=0,sticky="w",padx=(0,8),pady=2)
        self.device=_ds_tk.StringVar(value=_PS_DEVICES["TS"]["name"])
        self.devices=_ui_combo(left,_ps_names(),textvariable=self.device,width=16)
        self.devices.grid(row=0,column=1,sticky="ew",pady=2)
        self.devices.bind("<<ComboboxSelected>>",lambda e:self.device_changed())
        self.conn=_PSConn(self,left,root,1)
        self.note=_ui_label(left,"",12,False,_DS_NOTE,wraplength=240)
        self.note.grid(row=3,column=0,columnspan=2,sticky="ew",pady=(8,0))
        left.bind("<Configure>",lambda e:self.note.configure(wraplength=max(120,e.width-30)))
        right=_ui_card(body,16);right.grid(row=0,column=1,sticky="nsew",padx=(gutter//2,0))
        right.columnconfigure(0,weight=1);right.rowconfigure(1,weight=1)
        _ui_label(right,"설정",16,True).grid(row=0,column=0,sticky="w")
        # the list scrolls: CPP3000 has more rows than an 800x600 window shows
        holder=_ui_frame(right,_UI_WHITE);holder.grid(row=1,column=0,sticky="nsew",pady=(6,0))
        holder.columnconfigure(0,weight=1);holder.rowconfigure(0,weight=1)
        self.canvas=_ds_tk.Canvas(holder,bg=_UI_WHITE,highlightthickness=0,bd=0,width=300,height=200)
        bar=_ds_ttk.Scrollbar(holder,orient="vertical",command=self.canvas.yview,style="SS.Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=bar.set)
        self.canvas.grid(row=0,column=0,sticky="nsew");bar.grid(row=0,column=1,sticky="ns")
        self.rows=_ui_frame(self.canvas,_UI_WHITE)
        self.inner=self.canvas.create_window(0,0,window=self.rows,anchor="nw")
        self.rows.bind("<Configure>",lambda e:self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",lambda e:self.canvas.itemconfigure(self.inner,width=e.width))
        for w in (self.canvas,self.rows):
            w.bind("<MouseWheel>",self.wheel);w.bind("<Button-4>",self.wheel);w.bind("<Button-5>",self.wheel)
        self.status=_ui_label(page,"프린터를 고르고, 바꿀 설정 옆의 '적용'을 누르세요. 적용 전에 확인창이 나옵니다.",13,False,_DS_NOTE,wraplength=740)
        self.status.grid(row=2,column=0,sticky="ew",pady=(7,0))
        self.status.bind("<Configure>",lambda e:self.status.configure(wraplength=max(150,e.width-5)))
        self.vars={};self.buttons=[]
        self.device_changed()
    def wheel(self,e):
        step=-1 if getattr(e,"num",0)==4 or getattr(e,"delta",0)>0 else 1
        self.canvas.yview_scroll(step*2,"units")
    def key(self):return _ps_key(self.device.get())
    def device_changed(self):
        dev=_PS_DEVICES[self.key()]
        if not _pi_is_usb(self.conn.port.get()):self.conn.baud.set(str(dev["baud"]))
        self.note.configure(text=dev["note"])
        if hasattr(self,"status"):self.say("프린터를 고르고, 바꿀 설정 옆의 '적용'을 누르세요. 적용 전에 확인창이 나옵니다.")
        for w in self.rows.winfo_children():w.destroy()
        self.vars={};self.buttons=[]
        self.rows.columnconfigure(1,weight=1)
        if not dev["items"]:
            _ui_label(self.rows,"이 프린터는 여기서 바꿀 설정이 없습니다.",13,False,_DS_NOTE,bg=_UI_WHITE).grid(row=0,column=0,columnspan=3,sticky="w")
        items=dev["items"]
        if dev.get("dip"):
            group=[it for it in items if "dip" in it or it.get("dipbaud")]
            items=group+[None]+[it for it in items if it not in group]
        for r,it in enumerate(items):
            if it is None:
                b=_ui_button(self.rows,"딥스위치 설정 한 번에 적용",self.apply_dip,"primary",12,padx=8,pady=2)
                b.grid(row=r,column=0,columnspan=3,sticky="ew",pady=(4,10));self.buttons.append(b)
                continue
            _ui_label(self.rows,it["label"],13,True,bg=_UI_WHITE).grid(row=r,column=0,sticky="w",padx=(0,8),pady=1 if _UI_SHORT else 2)
            v=_ds_tk.StringVar(value=it["choices"][0][0]);self.vars[it["key"]]=v
            _ui_combo(self.rows,[c for c,_ in it["choices"]],textvariable=v,width=12).grid(row=r,column=1,sticky="ew",pady=1)
            if "dip" in it or it.get("dipbaud"):continue                 # CPP3000 DIP rows go out together
            b=_ui_button(self.rows,"적용",lambda it=it:self.apply(it),"soft",12,padx=8,pady=1)
            b.grid(row=r,column=2,padx=(6,0),pady=1);self.buttons.append(b)
        for w in self.rows.winfo_children():
            w.bind("<MouseWheel>",self.wheel,add="+");w.bind("<Button-4>",self.wheel,add="+");w.bind("<Button-5>",self.wheel,add="+")
        self.canvas.yview_moveto(0)
        self.update_buttons()
    def pick(self,it):
        names=[c for c,_ in it["choices"]]
        val=self.vars[it["key"]].get()
        return names.index(val) if val in names else 0
    def update_buttons(self):
        busy=bool(self.job)
        for b in self.buttons:b.configure(state="disabled" if busy else "normal")
        self.devices.configure(state="disabled" if busy else "readonly")
        self.conn.changed()
    def say(self,text,bad=False):self.status.configure(text=text,fg=_UI_WARN if bad else _DS_NOTE)
    def run(self,what,fn,done):
        r=self.root
        if getattr(r,"is_testing",False) or self.job or self.logo.job:
            self.say("다른 프린터 작업이 진행 중입니다. 끝난 뒤 다시 눌러 주세요.",True);return
        r.is_testing=True
        self.job=_DSWork(fn);self.update_buttons();self.say(what)
        def check():
            if not self.job.done.is_set():r.after(80,check);return
            job,self.job=self.job,None
            r.is_testing=False;self.update_buttons()
            if job.error:self.say(job.error+"\n포트·속도·케이블과 다른 프로그램이 포트를 쓰는지 확인해 주세요.",True)
            else:done(job.value)
        r.after(60,check)
    def find_baud(self):
        port,baud,usb=self.conn.get()
        def done(b):
            if b:self.conn.baud.set(str(b));self.say("%s에서 프린터가 %d bps로 응답했습니다."%(port,b))
            else:self.say(port+"에서 응답이 없습니다. 포트와 케이블을 확인하거나 속도를 직접 골라 주세요.",True)
        self.run(port+"에서 프린터 속도를 찾는 중입니다…",lambda stop:_lg_find_baud(port,stop),done)
    def confirm(self,title,lines):
        port,baud,usb=self.conn.get()
        where=port if _pi_is_usb(port) else "%s · %s bps"%(port,baud)
        return _ds_mb.askyesno(title,"%s\n%s 프린터 설정을 바꿉니다.\n\n%s\n\n적용할까요?"%(self.device.get(),where,"\n".join(lines)),
                               icon="warning",default="no",parent=self.root)
    def apply(self,it):
        choice,payload=it["choices"][self.pick(it)]
        lines=["· %s → %s"%(it["label"],choice)]
        if it.get("baud"):lines.append("· 적용하면 지금 속도로는 연결이 끊깁니다. 새 속도 %s bps로 다시 연결해야 합니다."%choice.split()[0])
        if it.get("usb"):lines.append("· USB 연결 방식이 바뀝니다. USB를 다시 꽂거나 드라이버가 달라질 수 있습니다.")
        if it.get("warn"):lines.append("· "+it["warn"])
        lines.append("· 보내는 명령: "+_ps_hex(payload))
        if not self.confirm(it["label"],lines):return
        port,baud,usb=self.conn.get()
        def done(v):
            msg="%s을(를) %s(으)로 보냈습니다."%(it["label"],choice)
            if it.get("baud") and not _pi_is_usb(port):
                self.conn.baud.set(choice.split()[0]);msg+=" 이제 %s bps로 연결합니다. 안 되면 프린터를 껐다 켠 뒤 '찾기'를 눌러 주세요."%choice.split()[0]
            else:msg+=" 셀프 테스트나 시험 출력으로 바뀌었는지 확인해 주세요."
            self.say(msg)
        dev=_PS_DEVICES[self.key()]
        self.run("%s 설정을 보내는 중입니다…"%it["label"],
                 lambda stop:_pi_send(port,baud,payload,usb,dev.get("pause",0.3),dev.get("flow",False)),done)
    def apply_dip(self):
        dev=_PS_DEVICES["CPP3000"]
        picks={it["key"]:self.pick(it) for it in dev["items"] if "dip" in it or it.get("dipbaud")}
        payload=_ps_dip_payload(picks)
        lines=["· %s → %s"%(it["label"],it["choices"][picks[it["key"]]][0]) for it in dev["items"] if it["key"] in picks]
        lines.append("· 8개 딥스위치 설정이 한 번에 바뀌고 프린터가 다시 켜집니다(소프트 딥스위치 사용).")
        lines.append("· 통신 속도가 지금과 다르면 지금 속도로는 연결이 끊깁니다.")
        lines.append("· 보내는 명령: "+_ps_hex(payload))
        if not self.confirm("딥스위치 설정",lines):return
        port,baud,usb=self.conn.get()
        newbaud=[it for it in dev["items"] if it.get("dipbaud")][0]
        newbaud=newbaud["choices"][picks[newbaud["key"]]][0]
        def done(v):
            if not _pi_is_usb(port):self.conn.baud.set(newbaud)
            self.say("딥스위치 설정을 보냈습니다. 프린터가 다시 켜진 뒤 셀프 테스트로 확인해 주세요. 통신 속도는 %s bps입니다."%newbaud)
        self.run("딥스위치 설정을 보내는 중입니다…",lambda stop:_pi_send(port,baud,payload,usb,0.5),done)
