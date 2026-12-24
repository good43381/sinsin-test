class _UIShell:
    def __init__(self,root):
        global _UI_SHORT
        self.root=root
        self.active=-1
        self.active_once=False
        self.old=root.pack_slaves()
        sw,sh=root.winfo_screenwidth(),root.winfo_screenheight()
        # v2: POS screens. Open at 800x600 and shrink only when the screen is smaller.
        width=max(640,min(800,sw))
        height=max(480,min(600,sh-70))
        _UI_SHORT=height<625 or width<890
        _ui_style(root)
        self.frame=_ui_frame(root,_UI_BG)
        self.frame.columnconfigure(0,weight=1)
        self.frame.rowconfigure(2,weight=1)
        header=_ui_frame(self.frame,"white")
        header.grid(row=0,column=0,sticky="ew")
        if hasattr(root,"_sinsin_icon"):
            self.mark=root._sinsin_icon.subsample(2,2)
            _ui_label(header,image=self.mark).pack(side="left",padx=(16,8),pady=8 if _UI_SHORT else 12)
        _ui_label(header,"신신엠엔씨-테스트",17,True).pack(side="left",padx=(0,6))
        # v7: program version next to the name (updates come from the GitHub releases).
        self.version=_ui_label(header,"v%d"%_UP_VERSION,13,False,_DS_NOTE)
        self.version.pack(side="left",pady=(4,0))
        self.buttons=[]
        nav=_ui_frame(header)
        nav.pack(side="right",fill="y",padx=(0,10))
        for i,name in enumerate(("프린터","장비확인","디스크","임시파일 정리")):
            f=_ui_frame(nav)
            f.pack(side="left",fill="y",padx=2)
            b=_ui_button(f,name,lambda i=i:self.select(i),"plain",15,pady=5,padx=0,width=10 if _UI_SHORT else 11)
            line=_ui_frame(f,"white",height=3)
            line.pack(side="bottom",fill="x")
            b.pack(fill="both",expand=True)
            self.buttons.append((b,line))
        _ui_frame(self.frame,_DS_RULE,height=1).grid(row=1,column=0,sticky="ew")
        pad=12 if _UI_SHORT else 20
        host=_ui_frame(self.frame)
        host.grid(row=2,column=0,sticky="nsew",padx=pad,pady=(10 if _UI_SHORT else 16,10 if _UI_SHORT else 14))
        host.columnconfigure(0,weight=1)
        host.rowconfigure(0,weight=1)
        self.printer=_UIPrinter(root,host)
        self.logo=_UILogo(root,host)          # v11: 로고테스트 next to 프린터 테스트 inside the printer tab
        self.pset=_UIPrinterSet(root,host,self.logo)   # v11: 프린터 세팅 next to 로고테스트
        self.sub=0
        self.subpages=(self.printer,self.logo,self.pset)
        _lg_subnav(tuple((v.title,k) for k,v in enumerate(self.subpages)),0,self.printer_sub)
        self.touch=_UIDevice(root,host)  # v4: 장비확인 (touch IC list and full-screen test inside)
        self.disk=_UIDisk(root,host)
        self.cleanup=_UIClean(root,host,self.disk)
        self.disk.goto_clean=lambda:self.select(3)
        # v7: GitHub updates. Equipment data applies right away; a new program version asks first.
        self.updater=_UPUpdater(root,self)
        self.touch.attach_updater(self.updater)
        self.views=(self.printer,self.touch,self.disk,self.cleanup)
        for v in self.views:v.page.grid(row=0,column=0,sticky="nsew")
        self.logo.page.grid(row=0,column=0,sticky="nsew")
        self.pset.page.grid(row=0,column=0,sticky="nsew")
        self.select(0)
        root.title("신신엠엔씨-테스트")
        root.resizable(True,True)
        root.minsize(min(width,760),min(height,500))
        x=max(0,(sw-width)//2)
        y=max(0,(sh-height-60)//2)
        root.geometry(f"{width}x{height}+{x}+{y}")
        root.configure(bg=_UI_BG)
        for widget in self.old:widget.pack_forget()
        self.frame.pack(fill="both",expand=True)
        self.printer.activate()
        root.protocol("WM_DELETE_WINDOW",self.close)
        for i in range(4):
            root.bind("<Control-Key-"+str(i+1)+">",lambda ev,i=i:self.select(i))
        root.bind("<F5>",self.reload)
        root.after(110,self.touch.scan)
        if self.updater.auto:root.after(300,self.updater.start)   # v8: check once right away at start
    def select(self,index):
        self.active=index
        for i,(button,line) in enumerate(self.buttons):
            button.configure(fg=_DS_ACC if index==i else _DS_NOTE)
            line.configure(bg=_DS_ACC if index==i else "white")
        for i,view in enumerate(self.views):
            if i==index:view.page.grid()
            else:view.page.grid_remove()
        # v11: the printer tab shows 프린터 테스트 or 로고테스트
        for k,v in enumerate(self.subpages):
            if index==0 and k==self.sub:v.page.grid()
            else:v.page.grid_remove()
        self.root.focus_set()
        if index==2:self.disk.on_show()
        if index==0 and self.active_once:self.printer.net_refresh()   # v9: PC IP may have changed
        self.active_once=True
    def printer_sub(self,k):
        self.sub=k
        self.select(0)
    def reload(self,ev=None):
        if self.active==0 and self.sub==0 and not self.root.is_testing:
            self.root.refresh_ports()
            self.printer.net_refresh()
        elif self.active==1:self.touch.scan()
        elif self.active==2 and self.disk.scanjob is None:self.disk.begin()
        elif self.active==3 and not self.cleanup.work:self.cleanup.scan()
    def close(self):
        if self.cleanup.busy or self.updater.busy or self.logo.job or self.pset.job:return
        if self.cleanup.work:self.cleanup.work.cancel.set()
        self.disk.cancel()
        if self.touch.full and not self.touch.full.closed:self.touch.full.close()
        self.root.destroy()

# Bring the new UI up before the printer starts its normal Tk event loop.
# This hook keeps all original printer payloads, serial and IP callbacks.
def _ui_mainloop(self,*args,**kwargs):
    if not hasattr(self,"_ss_app"):
        # v3: Device Manager opens through ShellExecute so the UAC prompt can show.
        try:_dm_install(self)
        except Exception:
            pass
        # v7: equipment data saved from an earlier GitHub download, when newer than the built-in copy.
        try:_up_load_cache()
        except Exception:
            pass
        try:
            self._sinsin_icon=_tp_tk.PhotoImage(data=_UI_ICON_B64)
            self.iconphoto(True,self._sinsin_icon)
        except Exception:
            pass
        try:
            self._ss_app=_UIShell(self)
        except Exception as exc:
            _tp_mb.showwarning("장비 테스트","통합 화면을 열지 못했습니다.\n"+str(exc),parent=self)
            return _tp_mainloop(self,*args,**kwargs)
    return _tp_original_mainloop(self,*args,**kwargs)

_tp_tk.Tk.mainloop=_ui_mainloop
