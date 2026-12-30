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
        self.renew=_ui_button(row,"새로고침",root.refresh_ports,"soft",13,padx=10,pady=3)
        self.renew.pack(side="right")
        _ui_label(serial,"초록색은 연결된 포트입니다. 아래 9600을 누르면 1장 출력합니다.",13,False,_DS_NOTE,
                  wraplength=430).grid(row=1,column=0,sticky="w",pady=(1,3))
        grid=_ui_frame(serial)
        grid.grid(row=2,column=0,sticky="nsew",pady=2)
        for i in range(5):grid.columnconfigure(i,weight=1,uniform="ports")
        # v14: Tk's grid widens the two columns under the two-column 포트 지정 cell; equal minimums keep all five equal
        grid.bind("<Configure>",lambda e:[grid.columnconfigure(i,minsize=max(1,e.width//5)) for i in range(5)])
        for i in range(2):grid.rowconfigure(i,weight=1,uniform="lines")
        self.buttons={}
        self.edges={}
        self.speed_buttons={}
        self.fastjob=None
        self.custom_target=dict(kind="com",port="COM10",baud="9600",name="")
        for i in range(10):
            port=f"COM{i+1}"
            if i==8:
                # v14 (user's request "포트지정버튼을 com9번까지 자리를늘려주고"): 포트 지정 takes the COM9 cell too.
                # A hidden COM9 button stays in port_buttons for the program behind (전체 테스트 still sends to COM9).
                continue
            cell=_ui_frame(grid,_UI_WHITE)
            if i==9:cell.grid(row=1,column=3,columnspan=2,sticky="nsew",padx=2,pady=1 if _UI_SHORT else 3)
            else:cell.grid(row=i//5,column=i%5,sticky="nsew",padx=2,pady=1 if _UI_SHORT else 3)
            if i==9:
                # v14 (user's request): this cell picks any COM port and speed, or a printer driver.
                # The program behind still colours a COM10 button, so a hidden one stays in port_buttons.
                for hid in ("COM9",port):
                    self.buttons[hid]=_ds_tk.Radiobutton(cell,indicatoron=False,variable=root.selected_port,value=hid,text=hid)
                    self.edges[hid]=_ui_frame(cell,_UI_WHITE)
                # v14 (user's request "com9번자리밑에 9600에 속도지정할수있는걸로"): under the COM9 half a speed box,
                # under the COM10 half '출력 테스트'
                low=_ui_frame(cell,_UI_WHITE);low.pack(side="bottom",fill="x",padx=2,pady=(1,0))
                low.columnconfigure(0,weight=1,uniform="low");low.columnconfigure(1,weight=1,uniform="low")
                self.custom_baud=_ds_tk.StringVar(value=self.custom_target["baud"])
                self.speedbox=_ds_ttk.Combobox(low,values=_CP_BAUDS,textvariable=self.custom_baud,state="readonly",
                    font=_ui_font(12,True),style="SSSmall.TCombobox",width=1,justify="center")
                self.speedbox.grid(row=0,column=0,sticky="nsew",padx=(0,3))
                self.speedbox.bind("<<ComboboxSelected>>",lambda e:self.custom_speed())
                send=_ui_button(low,"출력 테스트",self.test_custom,"soft",13,padx=1,pady=2 if _UI_SHORT else 4,width=1)
                send.configure(bg="#E4F2EF",fg=_DS_ACC,activebackground="#CBE6E0")
                send.grid(row=0,column=1,sticky="nsew",padx=(3,0))
                self.speed_buttons["지정"]=send
                pick=_ui_frame(cell,"#C9D6DE");pick.pack(fill="both",expand=True)
                self.custombtn=_ds_tk.Button(pick,text="포트 지정\n"+_cp_label(self.custom_target),command=self.pick_custom,font=_ui_font(13,True),width=1,
                    bg="#F4EEDD",fg="#6B4E00",activebackground="#EADFC2",bd=0,highlightthickness=0,relief="flat",cursor="hand2",
                    pady=0,padx=0)
                self.custombtn.pack(fill="both",expand=True,padx=2,pady=2)
                continue
            quick=_ui_button(cell,"9600",lambda port=port:self.test_9600(port),"soft",13,
                             padx=1,pady=2 if _UI_SHORT else 4,width=1)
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
        self.all=_ui_button(actions,"전체 테스트",lambda:self.normal_print(root.start_all_test),"soft",13,padx=3)
        # v14 (user's request "전체 테스트 앞에 com1~com10 문구 지워주고"): the program behind writes its own text back after a run
        self.all.words={"COM1~COM10 전체 테스트":"전체 테스트"}
        self.all.grid(row=0,column=1,sticky="nsew",padx=(4,0))
        ip=_ui_card(top,18)
        ip.grid(row=0,column=1,sticky="nsew",padx=(gutter//2,0))
        ip.columnconfigure(0,weight=1)
        ip.rowconfigure(2,weight=1)
        _ui_label(ip,"IP 프린터",17,True).grid(row=0,column=0,sticky="w",pady=(2,0))
        # v14 (user's request): look for printers on this PC's network (port 9100) and fill the IP field
        self.scanbtn=_ui_button(ip,"IP 프린터 찾기",self.ip_scan,"soft",13)      # v14 (UI): as large as the test button, above it
        self.scanbtn.grid(row=3,column=0,sticky="ew")
        _ui_label(ip,"예시  192.168.0.100   ·   기본 포트 9100",13,False,_DS_NOTE).grid(row=1,column=0,sticky="w",pady=(5,14 if not _UI_SHORT else 9))
        entries=_ui_frame(ip)
        entries.grid(row=2,column=0,sticky="new")
        entries.columnconfigure(0,weight=1)
        for col,txt in enumerate(("IP 주소","포트")):
            _ui_label(entries,txt,13,True).grid(row=0,column=col,sticky="w",pady=(0,5))
        self.ip=_ds_ttk.Entry(entries,textvariable=root.ip_address,width=10,font=_ui_font(15),style="SS.TEntry")
        self.ip.grid(row=1,column=0,sticky="ew",padx=(0,7))
        self.port=_ui_combo(entries,["9100","5000",_UI_CUSTOM],textvariable=root.ip_port,width=8)
        self.port.grid(row=1,column=1,sticky="ew")
        # v9: any other port, typed by hand under the list (1-65535).
        self.custom=_ds_tk.StringVar(value="")
        root.ip_custom=self.custom              # v14: the typed port, read by the IP entries of the other printer pages
        digits=(self.page.register(lambda v:bool(_tp_re.fullmatch(r"[0-9]{0,5}",v))),"%P")
        _ui_label(entries,"직접 입력",13,True,_DS_NOTE).grid(row=2,column=0,sticky="e",padx=(0,7),pady=(5,0))
        self.portentry=_ds_ttk.Entry(entries,textvariable=self.custom,width=8,font=_ui_font(15),style="SS.TEntry",
                                     validate="key",validatecommand=digits)
        self.portentry.grid(row=2,column=1,sticky="ew",pady=(5,0))
        self.custom.trace_add("write",lambda *a:self.custom.get() and root.ip_port.get()!=_UI_CUSTOM and root.ip_port.set(_UI_CUSTOM))
        self.port.bind("<<ComboboxSelected>>",self.port_pick)
        self.iptest=_ui_button(ip,"IP 출력 테스트",self.ip_print,"primary")
        self.iptest.grid(row=4,column=0,sticky="ew",pady=(6 if _UI_SHORT else 9,0))
        result=_ui_card(page,16)
        result.grid(row=2,column=0,sticky="nsew",pady=(gutter,0))
        result.columnconfigure(0,weight=1)
        result.rowconfigure(2,weight=1)
        bar=_ui_frame(result)
        bar.grid(row=0,column=0,sticky="ew")
        # v9: 장치 관리자 in the middle; this PC's IP and the firewall state (read only) on the right.
        # v14 (UI): exactly in the middle while there is room; a long PC name moves the button instead of running over it
        def middle(e=None):
            room=bar.winfo_width()>=2*net.winfo_reqwidth()+self.devices.winfo_reqwidth()+20
            for i in (0,2):bar.columnconfigure(i,weight=1 if room or i==0 else 0,uniform="bar" if room else "")
        _ui_label(bar,"테스트 결과",16,True).grid(row=0,column=0,sticky="w")
        self.devices=_ui_button(bar,"장치 관리자",lambda:root.open_device_manager(),"soft",13,padx=10,pady=3)
        self.devices.grid(row=0,column=1,padx=8)
        net=_ui_frame(bar)
        net.grid(row=0,column=2,sticky="e")
        bar.bind("<Configure>",middle);net.bind("<Configure>",middle)
        self.fwlabel=_ui_label(net,"방화벽 확인 중",12,True,_DS_NOTE,cursor="hand2")
        self.fwlabel.pack(side="right")
        self.iplabel=_ui_label(net,"확인 중",12,True,_DS_INK,cursor="hand2")
        self.iplabel.pack(side="right",padx=(0,8))
        # v11 (user's request): "PC 이름/IP", then this computer's name, then its IP, in that order
        self.pcname=""
        self.namelabel=_ui_label(net,"",12,True,_DS_ACC,cursor="hand2")
        self.namelabel.pack(side="right",padx=(0,5))
        self.nametitle=_ui_label(net,"PC 이름/IP",12,True,_DS_NOTE,cursor="hand2")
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
        self.log.configure(yscrollcommand=_ui_autobar(scroll,scroll.grid,scroll.grid_remove))
        box.columnconfigure(0,weight=1);box.rowconfigure(0,weight=1)
        self.log.grid(row=0,column=0,sticky="nsew")
        scroll.grid(row=0,column=1,sticky="ns");scroll.grid_remove()
        self.show_result()
        self.status.bind("<Configure>",lambda e:self.status.configure(wraplength=max(150,e.width-5)))
        _ui_label(page,"전송 결과와 실제 출력이 다를 수 있습니다. 영수증에서 출력 상태를 확인해 주세요.",
                  13,False,_DS_NOTE).grid(row=3,column=0,sticky="w",pady=(7,0))
    def pick_custom(self):
        if self.root.is_testing or self.fastjob:return
        def done(t):
            self.custom_target=t
            self.custom_baud.set(t["baud"])
            self.custombtn.configure(text="포트 지정\n"+_cp_label(t))
            self.speedbox.configure(state="readonly" if t["kind"]=="com" else "disabled")
            self.root.status_text.set("지정 포트: %s. '출력 테스트'를 누르면 테스트 영수증 1장을 보냅니다."%_cp_where(t))
        self.customwin=_CPDialog(self.root,self.custom_target,done)
    def custom_speed(self):
        """The speed box under the COM9 half: the COM speed of 포트 지정 (drivers have none)."""
        self.custom_target=dict(self.custom_target,baud=self.custom_baud.get())
        self.custombtn.configure(text="포트 지정\n"+_cp_label(self.custom_target))
        self.speedbox.selection_clear()
    def test_custom(self):
        r=self.root
        if r.is_testing or self.fastjob:return
        t=dict(self.custom_target)
        drawer=bool(r.open_cash_drawer.get())
        baud=int(t["baud"]) if t["kind"]=="com" else 9600
        try:
            try:payload=r.make_payload(t["port"] if t["kind"]=="com" else "COM10",baud,drawer)
            except Exception:payload=r.make_payload("COM10",baud,drawer)
        except Exception as ex:
            r.status_text.set("테스트 영수증을 준비하지 못했습니다.");r.result_text.set(str(ex));return
        where=_cp_where(t)
        r.is_testing=True
        self.quick_controls(True)
        for b in (self.test,self.all,self.iptest,self.drawer,self.custombtn):b.configure(state="disabled")
        self.speed_buttons["지정"].configure(text="전송 중")
        r.status_text.set(where+"  로 테스트 영수증 1장을 전송합니다.")
        r.result_text.set(where+"   전송 중…")
        self.fastjob=_DSWork(lambda stop:_cp_send(t,payload))
        def done():
            if not self.fastjob.done.is_set():
                r.after(50,done);return
            job,self.fastjob=self.fastjob,None
            r.is_testing=False
            self.quick_controls(False)
            for b in (self.test,self.all,self.iptest,self.drawer,self.custombtn):b.configure(state="normal")
            self.speed_buttons["지정"].configure(text="출력 테스트")
            if job.error:
                r.status_text.set("포트·USB·드라이버와 다른 프로그램의 사용 여부를 확인해 주세요.")
                r.result_text.set(where+"   전송 실패\n"+job.error)
            else:
                r.status_text.set("프린터에서 영수증이 정상적으로 나왔는지 확인해 주세요.")
                r.result_text.set(where+"   전송 성공"+("   ·   금전함 신호 포함" if drawer else ""))
        r.after(50,done)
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
    def ip_scan(self):
        r=self.root
        old=getattr(self,"scanwin",None)
        try:
            if old and old.win.winfo_exists():old.win.lift();return
        except Exception:pass
        def pick(ip,port):
            r.ip_address.set(ip)
            if str(port) in ("9100","5000"):r.ip_port.set(str(port));self.custom.set("")
            else:r.ip_port.set(_UI_CUSTOM);self.custom.set(str(port))
            r.status_text.set("%s:%d 을(를) 골랐습니다. 'IP 출력 테스트'로 확인하거나 로고테스트·프린터 세팅의 포트 목록에서 고를 수 있습니다."%(ip,port))
        self.scanwin=_NSDialog(r,pick)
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
        def shorter(*_):
            text=r.status_text.get()
            if "COM1~COM10 전체 테스트" in text:r.status_text.set(text.replace("COM1~COM10 전체 테스트","전체 테스트"))
        r.status_text.trace_add("write",shorter)
        r.selected_port.trace_add("write",self.select_update)
        try:r.refresh_ports()
        except Exception as exc:r.status_text.set("포트 새로고침 오류  "+str(exc))
        r.after(250,self.net_refresh)

# v4: the touch tab became the 장비확인 tab (device_tab.py, _UIDevice).
