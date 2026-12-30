# v14 (user's request "컴포트 10번자리에 컴포트 지정 +프린터드라이버 지정해서 신호보낼수있는포트 만들어줘"):
# the 10th cell of the COM grid is '포트 지정' (v14 later: it takes the COM9 cell too). It sends the same test receipt as the 9600 buttons, to a COM port the
# user picks (COM1..COM30, any speed) or to an installed Windows printer driver (RAW job).
_CP_COMS=tuple("COM%d"%n for n in range(1,31))
_CP_BAUDS=("9600","19200","38400","57600","115200")

def _cp_groups(active,usb=()):
    """[(heading or '', ports)]: the active ports (any number), the USB printers, then the other COM1..30.
    No heading for the COM ports when the active ones are unknown."""
    mid=[("── USB 프린터 ──",list(usb))] if usb else []
    if active is None:return mid+[("── COM 포트 ──" if mid else "",list(_CP_COMS))]
    rest=[c for c in _CP_COMS if c not in active]
    out=[]
    if active:out.append(("── 연결된 COM 포트 ──",list(active)))
    out+=mid
    out.append(("── 그 밖의 COM 포트 ──" if out else "",rest))
    return out

def _cp_label(t,limit=22):
    """Text for the cell under '포트 지정': 'COM12' (its speed is in the box under the cell) or (user's request) the driver's name."""
    if t["kind"]=="com":return t["port"]
    if t["kind"]=="usb" and t.get("usb")==_PI_USB_ANY:return "USB (자동)"
    name=(t.get("usb") or "USB 프린터") if t["kind"]=="usb" else (t.get("name") or "드라이버")
    return name if len(name)<=limit else name[:limit-1]+"…"

def _cp_where(t):
    if t["kind"]=="usb":return _PI_USB_TAG+t["usb"]
    return "%s · %s bps"%(t["port"],t["baud"]) if t["kind"]=="com" else "드라이버: "+t["name"]

def _cp_send(t,payload):
    if not payload:raise ValueError("출력 데이터가 없습니다.")
    if t["kind"]=="usb":
        with _PIUSB(_pi_usb_path(t["usb"])) as dev:            # looked up now: the path changes with the USB socket
            if dev.write(payload)!=len(payload):raise OSError("일부 데이터만 전송되었습니다.")
        return _cp_where(t)
    if t["kind"]=="drv":
        with _PIDriver(t["name"]) as dev:
            if dev.write(payload)!=len(payload):raise OSError("일부 데이터만 전송되었습니다.")
        return _cp_where(t)
    if not _pi_is_com(t["port"]):raise ValueError("지원하지 않는 COM 포트입니다.")
    import serial as wire
    baud=int(t["baud"])
    with wire.Serial(port=t["port"],baudrate=baud,bytesize=wire.EIGHTBITS,parity=wire.PARITY_NONE,
                     stopbits=wire.STOPBITS_ONE,timeout=0.5,write_timeout=len(payload)*10/baud+2) as dev:
        dev.reset_output_buffer()
        if dev.write(payload)!=len(payload):raise OSError("일부 데이터만 전송되었습니다.")
        dev.flush()
    return _cp_where(t)

class _CPDialog:
    """포트 지정: a port (COM with its speed, or a USB printer written directly) or an installed printer driver."""
    def __init__(self,root,target,done):
        self.root=root;self.done=done
        w=self.win=_ds_tk.Toplevel(root)
        w.title("포트 지정");w.configure(bg=_UI_WHITE);w.transient(root);w.resizable(False,False)
        w.columnconfigure(0,weight=1)
        self.com=target["port"]                                  # the COM port to go back to
        self.kind=_ds_tk.StringVar(value="drv" if target["kind"]=="drv" else "port")
        self.port=_ds_tk.StringVar(value=_PI_USB_TAG+target["usb"] if target["kind"]=="usb" else self.com)
        self.baud=_ds_tk.StringVar(value=target["baud"])
        drivers=_pi_drv_names()
        self.name=_ds_tk.StringVar(value=target.get("name") or (drivers[0] if drivers else ""))
        def radio(text,value,row):
            b=_ds_tk.Radiobutton(w,text=text,variable=self.kind,value=value,command=self.changed,bg=_UI_WHITE,fg=_DS_INK,
                                 activebackground=_UI_WHITE,selectcolor="white",font=_ui_font(13,True),bd=0,highlightthickness=0)
            b.grid(row=row,column=0,sticky="w",padx=14,pady=(12 if row==0 else 10,2))
            return b
        radio("포트 (COM · USB)","port",0)
        # v14: the ports this PC has now come first, under their own headings: COM, then USB printers (no driver needed)
        self.ports=_ui_combo(w,[],textvariable=self.port,width=36)
        self.ports.grid(row=1,column=0,sticky="ew",padx=(36,14))
        self.ports.bind("<<ComboboxSelected>>",lambda e:self.picked())
        self.ports.bind("<Button-1>",lambda e:self.load(),add="+")
        box=_ui_frame(w,_UI_WHITE);box.grid(row=2,column=0,sticky="ew",padx=(36,14),pady=(4,0))
        _ui_label(box,"속도",12,True,bg=_UI_WHITE).pack(side="left",padx=(0,8))
        self.bauds=_ui_combo(box,_CP_BAUDS,textvariable=self.baud,width=8);self.bauds.pack(side="left")
        radio("프린터 드라이버","drv",3)
        self.names=_ui_combo(w,drivers or ["(설치된 프린터 없음)"],textvariable=self.name,width=36)
        self.names.grid(row=4,column=0,sticky="ew",padx=(36,14))
        self.note=_ui_label(w,"",11,False,_DS_NOTE,bg=_UI_WHITE,wraplength=360,justify="left")
        self.note.grid(row=5,column=0,sticky="ew",padx=14,pady=(8,0))
        self.has_drivers=bool(drivers)
        acts=_ui_frame(w,_UI_WHITE);acts.grid(row=6,column=0,sticky="ew",padx=14,pady=12)
        acts.columnconfigure(0,weight=1);acts.columnconfigure(1,weight=1)
        self.okbtn=_ui_button(acts,"확인",self.ok,"primary",13,padx=4);self.okbtn.grid(row=0,column=0,sticky="ew",padx=(0,4))
        _ui_button(acts,"취소",self.close,"plain",13,padx=4).grid(row=0,column=1,sticky="ew",padx=(4,0))
        w.protocol("WM_DELETE_WINDOW",self.close)
        self.load()
    def load(self):
        """The ports present now (read again each time the list opens). A USB printer that is gone gives way to the fixed USB entry."""
        try:found=_pi_usb_list()
        except Exception:found=[]
        usb=[_PI_USB_TAG+label for label,_ in found]
        for label,path in found:                                  # chosen under the name Windows has for it
            if self.port.get() not in usb and self.port.get()==_PI_USB_TAG+_PI_USB_WAS.get(path,""):self.port.set(_PI_USB_TAG+label)
        usb.insert(0,_PI_USB_TAG+_PI_USB_ANY)
        self.groups=_cp_groups(_pi_active_coms(),usb)
        self.ports.configure(values=[v for h,items in self.groups for v in ([h] if h else [])+items])
        if self.port.get().startswith(_PI_USB_TAG) and self.port.get() not in usb:self.port.set(usb[0])
        self.usb=usb;self.name_usb()
        self.last_port=self.port.get()
        self.changed()
    def name_usb(self):
        """The one USB printer that is connected is shown by its name (the same rule as _PSConn)."""
        if self.port.get()==self.usb[0] and len(self.usb)==2:self.port.set(self.usb[1])
    def picked(self):
        name=self.port.get()
        for h,items in self.groups:
            if h and name==h:self.port.set(items[0] if items else self.last_port);break
        self.name_usb()
        self.last_port=self.port.get()
        self.changed()
    def changed(self):
        port=self.kind.get()=="port";usb=self.port.get().startswith(_PI_USB_TAG)
        if not usb:self.com=self.port.get()
        self.ports.configure(state="readonly" if port else "disabled")
        self.bauds.configure(state="readonly" if port and not usb else "disabled")
        self.names.configure(state="disabled" if port or not self.has_drivers else "readonly")
        if port and self.port.get()==_PI_USB_TAG+_PI_USB_ANY:self.note.configure(text="출력할 때 꽂혀 있는 USB 프린터를 찾아 드라이버 없이 바로 보냅니다.",fg=_DS_NOTE)
        elif port and usb:self.note.configure(text="고른 USB 프린터로 드라이버 없이 바로 보냅니다.",fg=_DS_NOTE)
        elif port:self.note.configure(text="고른 COM 포트와 속도로 테스트 영수증 1장을 보냅니다.",fg=_DS_NOTE)
        elif self.has_drivers:self.note.configure(text="고른 Windows 프린터 드라이버로 보냅니다(RAW 인쇄 작업). 드라이버의 포트(COM·USB·LAN)로 그대로 나갑니다.",fg=_DS_NOTE)
        else:self.note.configure(text="이 PC에 설치된 프린터 드라이버가 없습니다.",fg=_UI_WARN)
        self.okbtn.configure(state="normal" if port or self.has_drivers else "disabled")
    def ok(self):
        name=self.port.get();usb=name.startswith(_PI_USB_TAG)
        t=dict(kind="drv" if self.kind.get()=="drv" else "usb" if usb else "com",port=self.com if usb else name,baud=self.baud.get(),
               name=self.name.get() if self.has_drivers else "",usb=name[len(_PI_USB_TAG):] if usb else "")
        self.close()
        self.done(t)
    def close(self):
        try:self.win.destroy()
        except Exception:pass
