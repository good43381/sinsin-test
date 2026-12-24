_UI_CUSTOM="직접 입력"
def _ui_port_value(text):
    """v9: a port typed by hand. 1-65535 in plain digits, otherwise None."""
    text=(text or "").strip()
    if not _tp_re.fullmatch(r"[0-9]{1,5}",text):return None
    port=int(text)
    return port if 1<=port<=65535 else None

class _UIPrinter(_UIQuickPrint):
    def __init__(self,root,host):
        self.root=root
        page,title=_ui_page(host,"프린터 테스트")
        self.page=page
        self.title=title
        page.rowconfigure(1,weight=4)
        page.rowconfigure(2,weight=2)
        top=_ui_frame(page)
        top.grid(row=1,column=0,sticky="nsew")
        top.columnconfigure(0,weight=6,uniform="printer")
        top.columnconfigure(1,weight=4,uniform="printer")
        top.rowconfigure(0,weight=1)
        gutter=10 if _UI_SHORT else 14
        serial=_ui_card(top,18)
        serial.grid(row=0,column=0,sticky="nsew",padx=(0,gutter//2))
        serial.columnconfigure(0,weight=1)
        serial.rowconfigure(2,weight=1)
        row=_ui_frame(serial)
        row.grid(row=0,column=0,sticky="ew")
        _ui_label(row,"COM 프린터",17,True).pack(side="left")
        # v10 (user's request): the cash drawer check sits next to the COM 프린터 heading, not at the page top.
        self.drawer=_ds_tk.Checkbutton(row,text="출력 시 금전함 열기",variable=root.open_cash_drawer,
            bg=row.cget("bg"),fg=_DS_INK,activebackground=row.cget("bg"),activeforeground=_DS_ACC,selectcolor="white",
            font=_ui_font(13,True),bd=0,highlightthickness=0,padx=4,pady=2,cursor="hand2")
        self.drawer.pack(side="left",padx=(12,0))
        self.renew=_ui_button(row,"새로고침",root.refresh_ports,"plain",13,padx=4,pady=2)
        self.renew.pack(side="right")
        _ui_label(serial,"포트 아래 9600을 누르면 해당 속도로 1장만 출력합니다.",13,False,_DS_NOTE,
                  wraplength=378).grid(row=1,column=0,sticky="w",pady=(1,3))
        grid=_ui_frame(serial)
        grid.grid(row=2,column=0,sticky="nsew",pady=2)
        for i in range(5):grid.columnconfigure(i,weight=1,uniform="ports")
        for i in range(2):grid.rowconfigure(i,weight=1,uniform="lines")
        self.buttons={}
        self.edges={}
        self.speed_buttons={}
        self.fastjob=None
        for i in range(10):
            port=f"COM{i+1}"
            cell=_ui_frame(grid,_UI_WHITE)
            cell.grid(row=i//5,column=i%5,sticky="nsew",padx=2,pady=1 if _UI_SHORT else 3)
            quick=_ui_button(cell,"9600",lambda port=port:self.test_9600(port),"soft",12,
                             padx=1,pady=0 if _UI_SHORT else 2,width=1)
            quick.configure(bg="#E4F2EF",fg=_DS_ACC,activebackground="#CBE6E0")
            quick.pack(side="bottom",fill="x",padx=2,pady=(1,0))
            self.speed_buttons[port]=quick
            edge=_ui_frame(cell,_UI_WHITE)
            edge.pack(fill="both",expand=True)
            radio=_ds_tk.Radiobutton(edge,indicatoron=False,variable=root.selected_port,value=port,text=port,
                      font=_ui_font(13,True),width=1,bg="#EFF3F6",fg=_DS_FG,highlightthickness=0,bd=0,
                      relief="flat",offrelief="flat",selectcolor=_UI_MINT,activebackground="#DFEBEF",
                      command=root.update_selection,anchor="center",cursor="hand2",pady=1 if _UI_SHORT else 4, padx=0)
            radio.pack(fill="both",expand=True,padx=2,pady=2)
            self.buttons[port]=radio
            self.edges[port]=edge
        self.select_update()
        actions=_ui_frame(serial)
        actions.grid(row=3,column=0,sticky="ew",pady=(4 if _UI_SHORT else 9,0))
        actions.columnconfigure(0,weight=1,uniform="print")
        actions.columnconfigure(1,weight=1,uniform="print")
        self.test=_ui_button(actions,"선택 포트 테스트",lambda:self.normal_print(root.start_test),"primary",padx=4)
        self.test.grid(row=0,column=0,sticky="ew",padx=(0,4))
        self.all=_ui_button(actions,"COM1~COM10 전체 테스트",lambda:self.normal_print(root.start_all_test),"soft",13,padx=3)
        self.all.grid(row=0,column=1,sticky="ew",padx=(4,0))
        ip=_ui_card(top,18)
        ip.grid(row=0,column=1,sticky="nsew",padx=(gutter//2,0))
        ip.columnconfigure(0,weight=1)
        ip.rowconfigure(2,weight=1)
        _ui_label(ip,"IP 프린터",17,True).grid(row=0,column=0,sticky="w",pady=(2,0))
        _ui_label(ip,"예시  192.168.0.100   ·   기본 포트 9100",13,False,_DS_NOTE).grid(row=1,column=0,sticky="w",pady=(5,8 if not _UI_SHORT else 4))
        entries=_ui_frame(ip)
        entries.grid(row=2,column=0,sticky="ew")
        entries.columnconfigure(0,weight=1)
        for col,txt in enumerate(("IP 주소","포트")):
            _ui_label(entries,txt,13,True).grid(row=0,column=col,sticky="w",pady=(0,5))
        self.ip=_ds_ttk.Entry(entries,textvariable=root.ip_address,width=10,font=_ui_font(15),style="SS.TEntry")
        self.ip.grid(row=1,column=0,sticky="ew",padx=(0,7))
        self.port=_ui_combo(entries,["9100","5000",_UI_CUSTOM],textvariable=root.ip_port,width=8)
        self.port.grid(row=1,column=1,sticky="ew")
        # v9: any other port, typed by hand under the list (1-65535).
        self.custom=_ds_tk.StringVar(value="")
        digits=(self.page.register(lambda v:bool(_tp_re.fullmatch(r"[0-9]{0,5}",v))),"%P")
        _ui_label(entries,"직접 입력",13,True,_DS_NOTE).grid(row=2,column=0,sticky="e",padx=(0,7),pady=(5,0))
        self.portentry=_ds_ttk.Entry(entries,textvariable=self.custom,width=8,font=_ui_font(15),style="SS.TEntry",
                                     validate="key",validatecommand=digits)
        self.portentry.grid(row=2,column=1,sticky="ew",pady=(5,0))
        self.custom.trace_add("write",lambda *a:self.custom.get() and root.ip_port.get()!=_UI_CUSTOM and root.ip_port.set(_UI_CUSTOM))
        self.port.bind("<<ComboboxSelected>>",self.port_pick)
        self.iptest=_ui_button(ip,"IP 출력 테스트",self.ip_print,"primary")
        self.iptest.grid(row=3,column=0,sticky="ew",pady=(6 if _UI_SHORT else 9,0))
        result=_ui_card(page,16)
        result.grid(row=2,column=0,sticky="nsew",pady=(gutter,0))
        result.columnconfigure(0,weight=1)
        result.rowconfigure(2,weight=1)
        bar=_ui_frame(result)
        bar.grid(row=0,column=0,sticky="ew")
        # v9: 장치 관리자 in the middle; this PC's IP and the firewall state (read only) on the right.
        bar.columnconfigure(0,weight=1,uniform="bar")
        bar.columnconfigure(2,weight=1,uniform="bar")
        _ui_label(bar,"테스트 결과",16,True).grid(row=0,column=0,sticky="w")
        self.devices=_ui_button(bar,"장치 관리자",lambda:root.open_device_manager(),"plain",13,padx=3,pady=2)
        self.devices.grid(row=0,column=1)
        net=_ui_frame(bar)
        net.grid(row=0,column=2,sticky="e")
        self.fwlabel=_ui_label(net,"방화벽 확인 중",11,True,_DS_NOTE,cursor="hand2")
        self.fwlabel.pack(side="right")
        self.iplabel=_ui_label(net,"확인 중",11,True,_DS_INK,cursor="hand2")
        self.iplabel.pack(side="right",padx=(0,8))
        # v11 (user's request): "PC 이름/IP", then this computer's name, then its IP, in that order
        self.pcname=""
        self.namelabel=_ui_label(net,"",11,True,_DS_ACC,cursor="hand2")
        self.namelabel.pack(side="right",padx=(0,5))
        self.nametitle=_ui_label(net,"PC 이름/IP",11,True,_DS_NOTE,cursor="hand2")
        self.nametitle.pack(side="right",padx=(0,5))
        for w in (self.nametitle,self.namelabel,self.iplabel,self.fwlabel):w.bind("<Button-1>",lambda e:self.net_detail())
        self.net=([],{})
        self.status=_ui_label(result,"",13,False,_DS_NOTE,textvariable=root.status_text,wraplength=665)
        self.status.grid(row=1,column=0,sticky="ew",pady=(3,6))
        box=_ui_frame(result,"#F1F7F6")
        box.grid(row=2,column=0,sticky="nsew")
        self.log=_ds_tk.Text(box,bg="#F1F7F6",fg="#104F4E",font=_ui_font(14,True),bd=0,
                highlightthickness=0,wrap="word",height=2,width=5,padx=10,pady=5,state="disabled")
        scroll=_ds_ttk.Scrollbar(box,command=self.log.yview,style="SS.Vertical.TScrollbar")
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y")
        self.log.pack(side="left",fill="both",expand=True)
        self.show_result()
        self.status.bind("<Configure>",lambda e:self.status.configure(wraplength=max(150,e.width-5)))
        _ui_label(page,"전송 결과와 실제 출력이 다를 수 있습니다. 영수증에서 출력 상태를 확인해 주세요.",
                  13,False,_DS_NOTE).grid(row=3,column=0,sticky="w",pady=(7,0))
    def port_pick(self,e=None):
        if self.root.ip_port.get()==_UI_CUSTOM:self.portentry.focus_set()
        else:self.custom.set("")
    def ip_print(self):
        r=self.root
        if r.is_testing or self.fastjob:return
        if r.ip_port.get()!=_UI_CUSTOM:return self.normal_print(r.start_ip_test)
        port=_ui_port_value(self.custom.get())
        if port is None:
            _ds_mb.showwarning("포트 확인","포트 번호를 1부터 65535 사이의 숫자로 입력해 주세요.",parent=r)
            self.portentry.focus_set()
            return
        # The printer module reads the port from ip_port when the test starts; show the list choice again after.
        r.ip_port.set(str(port))
        try:self.normal_print(r.start_ip_test)
        finally:r.ip_port.set(_UI_CUSTOM)
    def net_refresh(self):
        try:ips=_ni_ip_list()
        except Exception:ips=[]
        try:fw=_ni_firewall()
        except Exception:fw={"profiles":[],"service":None}
        self.net=(ips,fw)
        self.iplabel.configure(text=_ni_ip_only(ips))
        try:self.pcname=_ni_pc_name()
        except Exception:self.pcname=""
        self.namelabel.configure(text=_ni_name_text(self.pcname))
        text,tone=_ni_fw_text(fw)
        self.fwlabel.configure(text=text,fg={"ok":_DS_ACC,"warn":_UI_WARN}.get(tone,_DS_NOTE))
    def net_detail(self):
        self.net_refresh()
        _ds_mb.showinfo("PC 이름 · IP · 방화벽",_ni_detail(*self.net,name=self.pcname),parent=self.root)
    def show_result(self,*_):
        self.log.configure(state="normal")
        self.log.delete("1.0","end")
        self.log.insert("1.0",self.root.result_text.get() or "전송 중…")
        self.log.configure(state="disabled")
    def select_update(self,*_):
        value=self.root.selected_port.get()
        for name,wrap in self.edges.items():
            wrap.configure(bg=_DS_ACC if name==value else _UI_WHITE)
    def activate(self):
        r=self.root
        r.test_button,r.all_test_button,r.ip_test_button=self.test,self.all,self.iptest
        r.cash_drawer_check,r.port_buttons=self.drawer,self.buttons
        r.result_text.trace_add("write",self.show_result)
        r.selected_port.trace_add("write",self.select_update)
        try:r.refresh_ports()
        except Exception as exc:r.status_text.set("포트 새로고침 오류  "+str(exc))
        r.after(250,self.net_refresh)

# v4: the touch tab became the 장비확인 tab (device_tab.py, _UIDevice).
