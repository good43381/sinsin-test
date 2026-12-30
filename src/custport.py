# v14 (user's request "컴포트 10번자리에 컴포트 지정 +프린터드라이버 지정해서 신호보낼수있는포트 만들어줘"):
# the 10th cell of the COM grid is '포트 지정' (v14 later: it takes the COM9 cell too). It sends the same test receipt as the 9600 buttons, to a COM port the
# user picks (COM1..COM30, any speed) or to an installed Windows printer driver (RAW job).
_CP_COMS=tuple("COM%d"%n for n in range(1,31))
_CP_BAUDS=("9600","19200","38400","57600","115200")

def _cp_groups(active):
    """[(heading or '', ports)]: the active ports (any number), then the other COM1..30. No headings when unknown."""
    if active is None:return [("",list(_CP_COMS))]
    rest=[c for c in _CP_COMS if c not in active]
    out=[]
    if active:out.append(("── 연결된 COM 포트 ──",list(active)))
    out.append(("── 그 밖의 COM 포트 ──" if active else "",rest))
    return out

def _cp_label(t,limit=22):
    """Text for the cell under '포트 지정': 'COM12' (its speed is in the box under the cell) or (user's request) the driver's name."""
    if t["kind"]=="com":return t["port"]
    name=t.get("name") or "드라이버"
    return name if len(name)<=limit else name[:limit-1]+"…"

def _cp_where(t):
    return "%s · %s bps"%(t["port"],t["baud"]) if t["kind"]=="com" else "드라이버: "+t["name"]

def _cp_send(t,payload):
    if not payload:raise ValueError("출력 데이터가 없습니다.")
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
    """포트 지정: a COM port with its speed, or a printer driver."""
    def __init__(self,root,target,done):
        self.root=root;self.done=done
        w=self.win=_ds_tk.Toplevel(root)
        w.title("포트 지정");w.configure(bg=_UI_WHITE);w.transient(root);w.resizable(False,False)
        w.columnconfigure(1,weight=1)
        self.kind=_ds_tk.StringVar(value=target["kind"])
        self.port=_ds_tk.StringVar(value=target["port"])
        self.baud=_ds_tk.StringVar(value=target["baud"])
        drivers=_pi_drv_names()
        self.name=_ds_tk.StringVar(value=target.get("name") or (drivers[0] if drivers else ""))
        def radio(text,value,row):
            b=_ds_tk.Radiobutton(w,text=text,variable=self.kind,value=value,command=self.changed,bg=_UI_WHITE,fg=_DS_INK,
                                 activebackground=_UI_WHITE,selectcolor="white",font=_ui_font(13,True),bd=0,highlightthickness=0)
            b.grid(row=row,column=0,columnspan=2,sticky="w",padx=14,pady=(12 if row==0 else 10,2))
            return b
        radio("COM 포트","com",0)
        box=_ui_frame(w,_UI_WHITE);box.grid(row=1,column=0,columnspan=2,sticky="ew",padx=(36,14))
        # v14: the COM ports this PC has now come first, under their own heading (the rest of COM1..30 after them)
        self.groups=_cp_groups(_pi_active_coms())
        self.ports=_ui_combo(box,[v for h,items in self.groups for v in ([h] if h else [])+items],textvariable=self.port,width=11)
        self.ports.pack(side="left");self.last_port=self.port.get()
        self.ports.bind("<<ComboboxSelected>>",lambda e:self.picked())
        _ui_label(box,"속도",12,True,bg=_UI_WHITE).pack(side="left",padx=(10,4))
        self.bauds=_ui_combo(box,_CP_BAUDS,textvariable=self.baud,width=7);self.bauds.pack(side="left")
        radio("프린터 드라이버","drv",2)
        self.names=_ui_combo(w,drivers or ["(설치된 프린터 없음)"],textvariable=self.name,width=30)
        self.names.grid(row=3,column=0,columnspan=2,sticky="ew",padx=(36,14))
        self.note=_ui_label(w,"",11,False,_DS_NOTE,bg=_UI_WHITE,wraplength=320,justify="left")
        self.note.grid(row=4,column=0,columnspan=2,sticky="ew",padx=14,pady=(8,0))
        self.has_drivers=bool(drivers)
        acts=_ui_frame(w,_UI_WHITE);acts.grid(row=5,column=0,columnspan=2,sticky="ew",padx=14,pady=12)
        acts.columnconfigure(0,weight=1);acts.columnconfigure(1,weight=1)
        self.okbtn=_ui_button(acts,"확인",self.ok,"primary",13,padx=4);self.okbtn.grid(row=0,column=0,sticky="ew",padx=(0,4))
        _ui_button(acts,"취소",self.close,"plain",13,padx=4).grid(row=0,column=1,sticky="ew",padx=(4,0))
        w.protocol("WM_DELETE_WINDOW",self.close)
        self.changed()
    def picked(self):
        name=self.port.get()
        for h,items in self.groups:
            if h and name==h:self.port.set(items[0] if items else self.last_port);break
        self.last_port=self.port.get()
    def changed(self):
        com=self.kind.get()=="com"
        self.ports.configure(state="readonly" if com else "disabled")
        self.bauds.configure(state="readonly" if com else "disabled")
        self.names.configure(state="disabled" if com or not self.has_drivers else "readonly")
        if com:self.note.configure(text="고른 COM 포트와 속도로 테스트 영수증 1장을 보냅니다.",fg=_DS_NOTE)
        elif self.has_drivers:self.note.configure(text="고른 Windows 프린터 드라이버로 보냅니다(RAW 인쇄 작업). 드라이버의 포트(COM·USB·LAN)로 그대로 나갑니다.",fg=_DS_NOTE)
        else:self.note.configure(text="이 PC에 설치된 프린터 드라이버가 없습니다.",fg=_UI_WARN)
        self.okbtn.configure(state="normal" if com or self.has_drivers else "disabled")
    def ok(self):
        if self.kind.get()=="com":
            t=dict(kind="com",port=self.port.get(),baud=self.baud.get(),name=self.name.get() if self.has_drivers else "")
        else:
            t=dict(kind="drv",port=self.port.get(),baud=self.baud.get(),name=self.name.get())
        self.close()
        self.done(t)
    def close(self):
        try:self.win.destroy()
        except Exception:pass
