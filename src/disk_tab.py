class _UIDisk:
    def __init__(self,root,host):
        self.root=root
        self.started=False
        self.scanjob=None
        self.scanner=None
        self.viewjob=None
        self.voljob=None
        self.vol_timer=None
        self.inside=[]
        self.path=""
        self.scope=None
        self.rows=[]
        self.cells=[]
        self.loc={}
        self.tail=[]
        self.choice=None
        self.current_page=0
        self.mode=0
        self.matches=0
        self.recent={}
        self.msg=""
        self.delayed=None
        self.vol=None
        self.folder=""
        self.repoll=False
        self.small=_UI_SHORT
        self.safety=None
        self.tfilter=None
        self.types={}
        self.typejob=None
        self.typerows=[]
        self.goto_clean=None
        self.page,title=_ui_page(host,"디스크 사용량")
        p=self.page
        p.rowconfigure(3,weight=1)
        self.go=_ui_button(title,"분석 시작",self.begin,"primary",width=9,padx=4)
        self.go.pack(side="right")
        self.browse=_ui_button(title,"폴더 선택",self.pick_folder)
        self.browse.pack(side="right",padx=8)
        self.pick=_ui_combo(title,[""],width=18 if self.small else 26,postcommand=self.update_roots)
        self.pick.pack(side="right")
        self.pick.bind("<<ComboboxSelected>>",lambda e:self.changed())
        self.volbar=_ds_tk.Canvas(p,height=60 if self.small else 70,highlightthickness=0,bd=0,bg="white")
        self.gainbtn=_ui_button(self.volbar,"정리하러 가기",self.open_cleanup,"primary",13,padx=10,pady=4)
        self.volbar.grid(row=1,column=0,sticky="ew")
        self.volbar.bind("<Configure>",lambda e:self.draw_volume())
        nav=_ui_frame(p)
        nav.grid(row=2,column=0,sticky="ew",pady=7 if self.small else 10)
        self.home=_ui_button(nav,"처음",lambda:self.up(True),"soft",13,padx=8,pady=5)
        self.home.pack(side="left")
        self.back=_ui_button(nav,"상위",self.up,"soft",13,padx=8,pady=5)
        self.back.pack(side="left",padx=(5,8))
        self.crumb=_ui_label(nav,"",13,True,_DS_INK,width=1)
        self.crumb.pack(side="left",fill="x",expand=True,padx=(0,6))
        self.filters=[]
        self.size=_ui_combo(nav,_DS_MINS,width=10)
        self.size.current(0)
        self.size.pack(side="right")
        self.size.bind("<<ComboboxSelected>>",lambda e:self.query_now())
        self.term=_ds_tk.StringVar(master=root)
        self.clear=_ui_button(nav,"초기화" if self.small else "검색 초기화",self.clear_query,"plain",12,pady=3,padx=4 if self.small else 5)
        self.clear.pack(side="right",padx=(0,4))
        self.field=_ds_ttk.Entry(nav,textvariable=self.term,font=_ui_font(13),width=9 if self.small else 16,style="SS.TEntry")
        self.field.pack(side="right")
        self.field.bind("<Return>",lambda e:self.query_now())
        self.field.bind("<Escape>",lambda e:self.clear_query())
        self.term.trace_add("write",self.type_query)
        _ui_label(nav,"검색",13,False,_DS_NOTE).pack(side="right",padx=(0,5))
        self.modes=[None,None,None]
        for i,label in ((2,"종류별"),(1,"큰 파일"),(0,"현재 폴더")):
            btn=_ui_button(nav,label,lambda i=i:self.setmode(i),"soft",13,padx=7 if self.small else 9,pady=5)
            btn.pack(side="right",padx=(0,8 if i==2 else 2))
            self.modes[i]=btn
        self.filters=[self.field,self.clear,self.size]+self.modes
        self.mark_mode()
        self.panel=body=_ui_frame(p)
        body.grid(row=3,column=0,sticky="nsew")
        body.rowconfigure(0,weight=1)
        body.columnconfigure(0,weight=61,uniform="disk")
        body.columnconfigure(1,weight=39,uniform="disk")
        self.map=_ds_tk.Canvas(body,bg="white",highlightthickness=0,bd=0,width=10,height=10)
        self.map.grid(row=0,column=0,sticky="nsew",padx=(0,9))
        self.map.bind("<Configure>",lambda e:self.draw_map())
        self.map.bind("<Button-1>",self.select_map)
        self.map.bind("<Double-Button-1>",self.enter_map)
        self.map.bind("<Motion>",self.over)
        self.map.bind("<Leave>",lambda e:self.describe(self.choice))
        self.map.bind("<Button-3>",lambda e:self.up())
        self.tablebox,self.table=_ui_table(body,[("#0","항목",72,True,"w"),("warn","구분",65 if self.small else 75,False,"center"),("size","크기 ↓",80 if self.small else 95,False,"e")],True)
        self.tablebox.grid(row=0,column=1,sticky="nsew")
        self.table.tag_configure("protected",foreground="#933A2B",background="#FFF3EA")
        self.table.tag_configure("cleanable",foreground="#17603F",background="#EAF7EF")
        self.table.bind("<<TreeviewSelect>>",self.selected)
        self.table.bind("<Double-Button-1>",self.open_row)
        self.table.bind("<Return>",lambda e:self.enter())
        self.table.bind("<BackSpace>",lambda e:self.up())
        self.icons={}
        self.switcher=_ui_frame(self.tablebox,_UI_WHITE)
        self.switcher.grid(row=1,column=0,columnspan=2,sticky="ew")
        self.npage=_ui_button(self.switcher,"다음",lambda:self.turn(1),"plain",13,pady=3,padx=7)
        self.npage.pack(side="right")
        self.ppage=_ui_button(self.switcher,"이전",lambda:self.turn(-1),"plain",13,pady=3,padx=7)
        self.ppage.pack(side="right")
        self.pages=_ui_label(self.switcher,"",12,False,_DS_NOTE,width=1)
        self.pages.pack(side="left",fill="x",expand=True,padx=(10,2))
        self.blank=_ui_frame(body,"white")
        self.blank.grid(row=0,column=0,columnspan=2,sticky="nsew")
        self.blank.columnconfigure(0,weight=1)
        self.blank.rowconfigure(0,weight=1)
        self.blank.rowconfigure(4,weight=1)
        self.symbol=_ds_tk.Canvas(self.blank,width=68,height=47,background="white",highlightthickness=0,bd=0)
        self.symbol.grid(row=1,column=0,pady=(0,10))
        for i,(x,y,a,b) in enumerate(((1,1,34,46),(37,1,67,20),(37,23,51,46),(54,23,67,46))):
            self.symbol.create_rectangle(x,y,a,b,fill=("#1D6D70","#7194CB","#F49479","#92C9B9")[i],outline="")
        self.head=_ui_label(self.blank,"",17,True,anchor="center")
        self.head.grid(row=2,column=0)
        self.sub=_ui_label(self.blank,"",14,False,_DS_NOTE,anchor="center",justify="center",wraplength=620)
        self.sub.grid(row=3,column=0,pady=(5,0))
        line=_ui_frame(p,"white")
        line.grid(row=4,column=0,sticky="ew",pady=(8,0))
        line.columnconfigure(0,weight=1)
        self.info=_ui_label(line,"",13,True,_DS_FG,width=1)
        self.info.grid(row=0,column=0,sticky="ew",padx=(12,3),pady=2)
        self.drill=_ui_button(line,"폴더 보기",self.enter,"soft",13,padx=9,pady=5)
        self.drill.grid(row=0,column=1,padx=3,pady=5)
        self.cp=_ui_button(line,"경로 복사",self.copy,"soft",13,padx=9,pady=5)
        self.cp.grid(row=0,column=2,padx=3,pady=5)
        self.explorer=_ui_button(line,"위치 열기",self.explore,"soft",13,padx=9,pady=5)
        self.explorer.grid(row=0,column=3,padx=(3,7),pady=5)
        status=_ui_frame(p)
        status.grid(row=5,column=0,sticky="ew",pady=(5,0))
        self.excluded=_ui_button(status,"제외 내역",self.issues,"plain",12,padx=4,pady=0)
        self.excluded.pack(side="right")
        self.excluded.pack_forget()
        self.status=_ui_label(status,"",12,False,_DS_NOTE,width=1)
        self.status.pack(fill="x",expand=True,side="left")
        self.idle()
    def on_show(self):
        if not self.started:
            self.started=True
            self.update_roots()
            self.pick.current(0)
            self.changed()
        else:
            self.draw_map()
            self.draw_volume()
    def update_roots(self):
        roots=_ds_drives()
        if self.folder and self.folder not in roots:roots.append(self.folder)
        self.pick.configure(values=roots)
    def pick_folder(self):
        if self.scanjob:return
        try:
            name=str(self.root.tk.call("tk_chooseDirectory","-title","분석할 폴더 선택","-mustexist",1,
                         "-parent",self.root._w))
            if not name:return
            self.folder=_ds_os.path.normpath(name)
            self.update_roots()
            self.pick.set(self.folder)
            self.changed()
        except _ds_tk.TclError as exc:
            _ds_mb.showerror("폴더 선택",str(exc),parent=self.root)
    def changed(self):
        if self.scanjob:return
        self.cancel_view()
        self.path=self.pick.get()
        self.scanner=None
        self.scope=None
        self.safety=None
        self.types={}
        self.inside=[]
        self.idle()
        self.vol=None
        self.draw_volume()
        self.read_volume()
    def cancel_volume(self):
        if self.voljob:self.voljob.cancel.set()
        if self.vol_timer is not None:
            self.root.after_cancel(self.vol_timer)
            self.vol_timer=None
    def read_volume(self):
        self.cancel_volume()
        where=self.path
        job=self.voljob=_DSWork(lambda stop:_ds_volume(where))
        def check():
            self.vol_timer=None
            if self.voljob is not job:return
            if not job.done.is_set():
                self.vol_timer=self.root.after(95,check)
                return
            self.voljob=None
            self.vol=job.value
            self.draw_volume()
        self.vol_timer=self.root.after(30,check)
    def open_cleanup(self):
        if self.goto_clean:self.goto_clean()
    def draw_volume(self):
        # v2: one box with the drive bar split by use, a legend and the cleanup estimate.
        c=self.volbar
        c.delete("all")
        w,h=c.winfo_width(),c.winfo_height()
        if w<50:return
        c.create_rectangle(0,0,w-1,h-1,outline=_DS_RULE)
        y1,y2=round(h*.34),round(h*.73)
        drive=(_ds_os.path.splitdrive(self.path)[0] or self.path or "선택한 드라이브")
        if not self.vol:
            txt="드라이브 용량 확인 중…" if self.voljob else "드라이브 용량을 확인할 수 없습니다."
            c.create_text(14,h/2,anchor="w",font=_ui_font(13),fill=_DS_NOTE,text=txt)
            return
        total,used,free=self.vol
        right=w-10
        safe=self.safety if self.safety and self.safety.ready and not self.scanjob else None
        if safe:
            gain=safe.cleanable
            if gain>0:
                c.create_window(right,h/2,anchor="e",window=self.gainbtn)
                right-=self.gainbtn.winfo_reqwidth()+10
                a=c.create_text(right,y1,anchor="e",font=_ui_font(12),fill=_DS_NOTE,text="정리하면 최대 약")
                b=c.create_text(right,y2,anchor="e",font=_ui_font(15,True),fill=_DS_SAFE_INK[2],text=_ds_size(gain)+" 확보")
                right=min(c.bbox(a)[0],c.bbox(b)[0])-16
            else:
                a=c.create_text(right,h/2,anchor="e",font=_ui_font(12),fill=_DS_NOTE,
                    text="정리할 임시파일이\n거의 없습니다" if safe.whole_drive() or safe.zones else "이 위치에는\n정리 대상이 없습니다",justify="right")
                right=c.bbox(a)[0]-16
        label=c.create_text(14,y1,anchor="w",font=_ui_font(14,True),fill=_DS_INK,text=f"{drive}  {_ds_size(total)}")
        pct=c.create_text(right,y1,anchor="e",font=_ui_font(13,True),fill=_DS_INK,text=_ds_pct(used,total)+" 사용")
        x0,x1=c.bbox(label)[2]+14,c.bbox(pct)[0]-10
        legend=[]
        if x1>x0+10:
            c.create_rectangle(x0,y1-6,x1,y1+6,outline="",fill=_DS_FREE_INK)
            if safe:
                parts=safe.segments(self.vol)
                known=sum(v for k,v in parts if k in (0,1,2))
                scale=used/known if known>used>0 else 1
                x=x0
                for k,v in parts:
                    if k=="free":break
                    part=(v*scale if k in (0,1,2) else v)*(x1-x0)/max(total,1)
                    color=_DS_SAFE_INK[k] if k in (0,1,2) else _DS_OTHER_INK
                    if part>=.5:c.create_rectangle(x,y1-6,min(x1,x+part),y1+6,outline="",fill=color)
                    x+=part
            else:
                c.create_rectangle(x0,y1-6,x0+(x1-x0)*used/max(total,1),y1+6,
                                   outline="",fill="#CE564B" if used>=.9*total else _DS_ACC)
        if safe:
            names={0:("시스템·삭제 금지","시스템"),1:("사용자 자료·확인 필요","사용자 자료"),2:("정리 가능","정리 가능"),
                   "rest":("분석 못 한 영역","기타"),"outside":("선택 폴더 밖","폴더 밖"),"free":("여유","여유")}
            for k,v in safe.segments(self.vol):
                if k in ("rest","outside") and v<=0:continue
                color=_DS_SAFE_INK[k] if k in (0,1,2) else (_DS_OTHER_INK if k!="free" else _DS_FREE_INK)
                legend.append((color,names[k],v,k))
        else:
            legend=[(_DS_ACC if used<.9*total else "#CE564B",("사용","사용"),used,"used"),(_DS_FREE_INK,("여유","여유"),free,"free")]
        font=_ui_font(12)
        bold=_ui_font(12,True)
        def measure(t,f=font):return int(c.tk.call("font","measure",f,t))
        room=right-14
        for style,gap in ((0,14),(1,14),(1,9),(2,9)):
            need=sum(13+(measure(n[min(style,1)]+" ") if style<2 or k!="rest" else 0)+measure(_ds_size(v),bold)+gap for _,n,v,k in legend)
            if need<=room:break
        x=14
        for color,name,v,k in legend:
            if x+12>right:break
            c.create_rectangle(x,y2-5,x+9,y2+5,outline="#B9C6CE" if color==_DS_FREE_INK else "",fill=color)
            x+=13
            if style<2 or k!="rest":
                t=c.create_text(x,y2,anchor="w",font=font,fill=_DS_NOTE,text=name[min(style,1)]+" ")
                x=c.bbox(t)[2]
            t=c.create_text(x,y2,anchor="w",font=bold,fill=_DS_INK,text=_ui_fit(c,_ds_size(v),bold,max(0,right-x)))
            x=c.bbox(t)[2]+gap if c.bbox(t) else x+gap
        if not safe:
            if self.scanjob:note="분석이 끝나면 용도별로 나눠 보여 줍니다."
            elif self.safety is False:note="용도별 분류를 만들지 못했습니다."
            else:note="분석하면 시스템·사용자 자료·정리 가능 용량을 나눠 보여 줍니다."
            c.create_text(x+6,y2,anchor="w",font=font,fill=_DS_NOTE,text=_ui_fit(c,note,font,max(0,right-x-6)))
    def msgbox(self,heading,sub):
        self.head.configure(text=heading)
        self.sub.configure(text=_ds_display(sub))
        self.blank.grid()
        self.blank.lift()
    def idle(self):
        self.rows=[]
        self.cells=[]
        self.choice=None
        self.tail=[]
        self.current_page=0
        self.table.delete(*self.table.get_children())
        self.map.delete("all")
        self.excluded.pack_forget()
        self.go.configure(text="분석 시작",bg=_DS_ACC,activebackground="#0A524E",state="normal")
        self.enable(False)
        self.msgbox("드라이브나 폴더를 선택한 후 분석을 시작하세요",
            "용량이 큰 항목일수록 지도에서 넓게 표시됩니다.")
        _ui_clip(self.crumb,self.path)
        self.info.configure(fg=_DS_FG)
        _ui_clip(self.info,"선택한 위치  "+self.path)
        self.status.configure(text="파일 내용은 열지 않으며, 선택한 위치의 파일명과 크기만 조회합니다.")
    def enable(self,yes):
        for f in self.filters:
            f.configure(state=("readonly" if f==self.size else "normal") if yes else "disabled")
        self.home.configure(state="normal" if yes and (self.inside or self.tail) else "disabled")
        self.back.configure(state="normal" if yes and (self.inside or self.tail) else "disabled")
        self.ops(yes)
    def ops(self,yes):
        v=self.choice
        self.drill.configure(text="묶음 보기" if v and v.other else "폴더 보기",
            state="normal" if yes and v and (v.folder or v.other) else "disabled")
        allow="normal" if yes and not (v and v.other) else "disabled"
        self.cp.configure(state=allow)
        self.explorer.configure(state=allow)
    def begin(self):
        if self.scanjob:
            self.scanjob.cancel.set()
            self.go.configure(text="중지 중…",state="disabled")
            return
        if not self.pick.get():return
        self.cancel_view()
        self.path=self.pick.get()
        self.scope=None
        self.inside=[]
        self.mode=0
        self.term.set("")
        self.size.current(0)
        self.mark_mode()
        self.idle()
        self.safety=None
        self.types={}
        self.tfilter=None
        self.scanner=s=_DSScan(self.path)
        self.pick.configure(state="disabled")
        self.browse.configure(state="disabled")
        self.go.configure(text="분석 중지",bg="#AE4039",activebackground="#913B34")
        def work(cancel):
            s.run()
            # Classification is informational. A failure never hides the scan result.
            try:s.safety=_ds_safety_for(s.root,s.path,cancel)
            except _DSStop:raise
            except Exception:s.safety=False
            return s
        self.scanjob=_DSWork(work,s.cancel)
        self.msgbox("분석 중…","파일 크기를 확인하고 있습니다.")
        self.status.configure(text="분석 중에도 다른 탭을 사용할 수 있습니다.")
        self.root.after(70,self.poll_scan)
    def poll_scan(self):
        job=self.scanjob
        if not job:return
        s=self.scanner
        if not job.done.is_set():
            n,d,amount,where,errors,links,preview=s.progress
            if s.volume and self.vol!=s.volume:
                self.vol=s.volume
                self.draw_volume()
            self.status.configure(text=f"분석 중    파일 {n:,}개    폴더 {d:,}개    합계 {_ds_size(amount)}    제외 {errors+links:,}개")
            _ui_clip(self.info,where)
            if preview:
                self.tablebox.grid_remove()
                self.map.grid_configure(columnspan=2,padx=0)
                self.blank.grid_remove()
                self.cells=[_DSItem(name,"",amt) for name,amt in preview if amt]
                self.draw_map()
            self.root.after(160,self.poll_scan)
            return
        self.scanjob=None
        self.pick.configure(state="readonly")
        self.browse.configure(state="normal")
        self.map.grid_configure(columnspan=1,padx=(0,9))
        self.tablebox.grid()
        self.go.configure(text="다시 분석",bg=_DS_ACC,activebackground="#0A524E",state="normal")
        if job.cancel.is_set() or job.error:
            self.scanner=None
            self.idle()
            if job.error:
                self.msgbox("분석할 수 없습니다",job.error+"\n연결 상태와 폴더 접근 권한을 확인해 주세요.")
                self.status.configure(text="다른 드라이브 또는 폴더를 선택해 다시 시도할 수 있습니다.")
            else:
                self.msgbox("분석을 중지했습니다","다시 분석하려면 분석 시작을 눌러 주세요.")
            return
        self.scope=(s.root,self.path)
        self.safety=getattr(s,"safety",None)
        if s.volume:self.vol=s.volume
        self.draw_volume()
        if s.issues:self.excluded.pack(side="right")
        self.query_now()
    def cancel_view(self):
        if self.viewjob:self.viewjob.cancel.set()
        self.viewjob=None
        if self.typejob:self.typejob.cancel.set()
        self.typejob=None
        if self.delayed is not None:
            self.root.after_cancel(self.delayed)
            self.delayed=None
    def cancel(self):
        self.cancel_view()
        self.cancel_volume()
        for job in (self.scanjob,self.voljob):
            if job:job.cancel.set()
    def type_query(self,*_):
        if not self.scope or self.scanjob:return
        if self.delayed:self.root.after_cancel(self.delayed)
        self.delayed=self.root.after(360,self.query_now)
    def clear_query(self):
        self.term.set("")
        self.size.current(0)
        self.tfilter=None
        self.query_now()
    def setmode(self,i):
        if not self.scope or self.mode==i and not (i==1 and self.tfilter is not None):return
        self.mode=i
        self.tfilter=None
        self.mark_mode()
        self.query_now()
    def pick_type(self,t):
        if not self.scope:return
        self.tfilter=t
        self.mode=1
        self.mark_mode()
        self.query_now()
    def type_name(self,t):
        return _DS_TYPES[t][0] if t<len(_DS_TYPES) else _DS_TYPE_REST[0]
    def mark_mode(self):
        for i,b in enumerate(self.modes):
            b.configure(bg=_DS_INK if i==self.mode else "#E4EAEF",fg="white" if i==self.mode else _DS_INK,
                        activebackground="#30485D" if i==self.mode else "#D4E1E7",
                        activeforeground="white" if i==self.mode else _DS_INK)
    def query_now(self,restore=None):
        self.cancel_view()
        if not self.scope or self.scanjob:return
        if self.mode==2:return self.show_types()
        self.normal_layout()
        folder,where=self.scope
        mode=self.mode
        q=self.term.get()
        minval=_DS_MINS.get(self.size.get(),0)
        ftype=self.tfilter if mode==1 else None
        self.tail=[]
        self.choice=None
        self.rows=[]
        self.cells=[]
        self.ops(False)
        self.enable(True)
        self.ops(False)
        _ui_clip(self.crumb,where)
        self.msgbox("목록 정리 중…","분석한 파일에서 일치하는 항목을 찾고 있습니다.")
        self.status.configure(text="폴더와 파일을 용량 순으로 정렬하고 있습니다.")
        self.viewjob=job=_DSWork(lambda stop:_ds_view(folder,where,mode,q,minval,stop,ftype))
        def ready():
            if job is not self.viewjob:return
            if not job.done.is_set():
                self.root.after(55,ready)
                return
            self.viewjob=None
            if job.error:
                self.msgbox("목록을 만들지 못했습니다",job.error)
                return
            if not job.cancel.is_set():
                self.rows,self.matches=job.value
                self.display(restore)
        self.root.after(20,ready)
    def normal_layout(self):
        self.map.grid_configure(columnspan=1,padx=(0,9))
        self.tablebox.grid()
    def wide_layout(self):
        self.tablebox.grid_remove()
        self.map.grid_configure(columnspan=2,padx=0)
    def show_types(self):
        # v2: size by file type below the current folder, from the names already scanned.
        folder,where=self.scope
        self.tail=[]
        self.choice=None
        self.rows=[]
        self.cells=[]
        self.typedata=None
        self.typerows=[]
        self.enable(True)
        for f in (self.field,self.clear,self.size):f.configure(state="disabled")
        _ui_clip(self.crumb,where)
        self.table.delete(*self.table.get_children())
        self.switcher.grid_remove()
        self.wide_layout()
        def finish(data):
            self.typedata=data
            self.blank.grid_remove()
            self.draw_map()
            sizes,counts=data
            s=self.scanner
            self.status.configure(text=f"종류별 용량  ·  파일 {sum(counts):,}개  ·  합계 {_ds_size(sum(sizes))}   |   전체 분석 {s.n:,}개 파일  ·  제외 {s.errors+s.links:,}개")
            self.describe(None)
            self.ops(True)
        if folder in self.types:return finish(self.types[folder])
        self.msgbox("종류별로 모으는 중…","분석한 파일 이름의 확장자로 용량을 나누고 있습니다.")
        self.status.configure(text="파일 내용은 열지 않고 이름과 크기만 사용합니다.")
        self.typejob=job=_DSWork(lambda stop:_ds_types(folder,stop))
        def ready():
            if job is not self.typejob:return
            if not job.done.is_set():
                self.root.after(55,ready)
                return
            self.typejob=None
            if job.error:
                self.msgbox("종류별 용량을 만들지 못했습니다",job.error)
                return
            if not job.cancel.is_set():
                self.types[folder]=job.value
                finish(job.value)
        self.root.after(20,ready)
    def draw_types(self):
        c=self.map
        self.typerows=[]
        data=getattr(self,"typedata",None)
        w,h=c.winfo_width(),c.winfo_height()
        if not data or w<120 or h<80:return
        sizes,counts=data
        total=sum(sizes)
        rest=len(_DS_TYPES)
        order=sorted(range(rest),key=lambda t:(-sizes[t],t))+[rest]
        pad=12 if self.small else 16
        head=_ui_font(13,True)
        c.create_text(pad,pad,anchor="nw",font=head,fill=_DS_INK,text="파일 종류별 용량  ·  이 폴더와 하위 폴더 전체")
        c.create_text(w-pad,pad,anchor="ne",font=head,fill=_DS_INK,text="합계 "+_ds_size(total))
        top=pad+28
        rowh=max(26,min(52,(h-top-pad/2)/len(order)))
        biggest=max(sizes) or 1
        namefont=_ui_font(14,True)
        infofont=_ui_font(12)
        sizefont=_ui_font(13,True)
        def measure(t,f):return int(c.tk.call("font","measure",f,t))
        namew=max(measure(self.type_name(t),namefont) for t in order)+pad+26
        infow=measure("999.9 GB",sizefont)+measure("  100%  ·  999,999개",infofont)+8
        x0,x1=namew,max(namew+40,w-pad-infow)
        for i,t in enumerate(order):
            y=top+i*rowh
            mid=y+rowh/2
            color=_DS_TYPES[t][1] if t<rest else _DS_TYPE_REST[1]
            if i%2==0:c.create_rectangle(0,y,w,y+rowh,fill="#F7F9FA",outline="")
            c.create_rectangle(pad,mid-6,pad+12,mid+6,fill=color,outline="")
            c.create_text(pad+20,mid,anchor="w",font=namefont,fill=_DS_INK if counts[t] else "#92A1AC",text=self.type_name(t))
            bar=max(6,min(16,rowh*.34))
            c.create_rectangle(x0,mid-bar/2,x1,mid+bar/2,fill="#E6EDF1",outline="")
            if sizes[t]:c.create_rectangle(x0,mid-bar/2,x0+max(2,(x1-x0)*sizes[t]/biggest),mid+bar/2,fill=color,outline="")
            a=c.create_text(x1+10,mid,anchor="w",font=sizefont,fill=_DS_INK,text=_ds_size(sizes[t]))
            c.create_text(c.bbox(a)[2],mid,anchor="w",font=infofont,fill=_DS_NOTE,text=f"  {_ds_pct(sizes[t],total)}  ·  {counts[t]:,}개")
            if counts[t]:self.typerows.append((t,y,y+rowh))
    def display(self,restore=None):
        self.cells=_ds_areas(self.rows)
        self.choice=None
        self.current_page=0
        self.enable(True)
        if restore:
            for i,r in enumerate(self.rows):
                if r.path==restore:
                    self.choice=r
                    self.current_page=i//_DS_PAGE
                    break
        if not self.rows:
            if self.term.get().strip() or self.size.current()>0:
                self.msgbox("검색 결과가 없습니다","검색어와 크기 조건을 지우거나 다른 폴더에서 다시 찾아보세요.")
            else:self.msgbox("표시할 항목이 없습니다","폴더가 비어 있거나 읽을 수 있는 파일이 없습니다.")
        else:
            self.blank.grid_remove()
        self.visible_total=sum(r.size for r in self.rows)
        self.listing()
        self.draw_map()
        self.describe(self.choice)
        self.ops(True)
        node,path=self.scope
        typed=self.tfilter is not None and self.mode==1
        _ui_clip(self.crumb,path+("  /  기타" if self.tail else "")+("  /  "+self.type_name(self.tfilter)+"만" if typed else ""))
        s=self.scanner
        prefix="하위 포함 큰 파일" if self.mode else "현재 폴더"
        if typed:prefix=self.type_name(self.tfilter)+" 파일"
        if self.tail:prefix="기타 항목"
        if self.mode and self.matches>len(self.rows) and not self.tail:
            prefix=(self.type_name(self.tfilter)+" 파일" if typed else "큰 파일")+f" {self.matches:,}개 중 상위"
        result=f"{prefix} {len(self.rows):,}개  ·  표시 합계 {_ds_size(self.visible_total)}   |   전체 분석 {s.n:,}개 파일  ·  제외 {s.errors+s.links:,}개"
        if typed and not self.rows:
            self.msgbox(self.type_name(self.tfilter)+" 파일이 없습니다","검색어와 크기 조건을 바꾸거나 종류별 보기로 돌아가 보세요.")
        self.status.configure(text=result)
    def color(self,i):
        return _DS_PALETTE[i%len(_DS_PALETTE)]
    def safe_kind(self,r):
        # v2: color by what may be done with the item, not by position.
        if r.other:return None
        if self.safety:return self.safety.kind_of(r)
        return 0 if _ds_protected(r,bool(self.scanjob)) else 1
    def tint(self,r,i):
        k=self.safe_kind(r)
        return "#607587" if k is None else _DS_SAFE_FILL[k][i%3]
    def clean_inside(self,r):
        return self.safety.inside(r) if self.safety and not r.other else 0
    def listing(self):
        tree=self.table
        tree.delete(*tree.get_children())
        count=len(self.rows)
        count_pages=max(1,(count+_DS_PAGE-1)//_DS_PAGE)
        self.current_page=max(0,min(self.current_page,count_pages-1))
        start=self.current_page*_DS_PAGE
        for i in range(start,min(start+_DS_PAGE,count)):
            r=self.rows[i]
            kind=self.safe_kind(r)
            tint=_DS_SAFE_INK[kind] if kind is not None else "#7C8F9A"
            k=(tint,"folder" if r.folder else "file")
            if k not in self.icons:self.icons[k]=_ui_icon(tree,*k)
            shield=kind==0
            tag=("protected",) if shield else ("cleanable",) if kind==2 else (("zebra",) if i%2 else ())
            tree.insert("","end",iid=str(i),text=" "+_ds_display(r.name),image=self.icons[k],
                        values=(_DS_SAFE_NAMES[kind] if kind in (0,2) else "",_ds_size(r.size)),tags=tag)
            if r is self.choice:
                tree.selection_set(str(i))
                tree.see(str(i))
        if count_pages<=1:self.switcher.grid_remove()
        else:
            self.switcher.grid()
            self.pages.configure(text=f"{self.current_page+1:,} / {count_pages:,} 쪽")
            self.npage.configure(state="normal" if self.current_page+1<count_pages else "disabled")
            self.ppage.configure(state="normal" if self.current_page else "disabled")
    def turn(self,delta):
        self.current_page+=delta
        self.choice=None
        self.listing()
        self.draw_map()
        self.describe(None)
        self.ops(True)
    def draw_map(self):
        c=self.map
        c.delete("all")
        self.loc={}
        w,h=c.winfo_width(),c.winfo_height()
        if w<20 or h<20:return
        if self.mode==2 and not self.scanjob:return self.draw_types()
        if not self.cells:
            if self.rows:c.create_text(w/2,h/2,text="표시할 파일 용량이 없습니다.",font=_ui_font(14),fill=_DS_NOTE)
            return
        total=sum(r.size for r in self.cells)
        for i,(r,x,y,width,height) in enumerate(_ds_layout(self.cells,0,0,w,h)):
            a,b,l,t=round(x)+1,round(y)+1,round(x+width)-1,round(y+height)-1
            if l<=a or t<=b:continue
            self.loc[r]=(a,b,l,t)
            col=self.tint(r,i)
            c.create_rectangle(a,b,l,t,fill=col,outline="")
            cw,ch=l-a,t-b
            kind=self.safe_kind(r)
            guard=kind==0
            green=kind==2
            inner=self.clean_inside(r)
            if guard and cw>=16 and ch>=16 and (cw<68 or ch<46):
                c.create_rectangle(a+1,b+1,a+15,b+15,fill="#FFE5CA",outline="")
                c.create_text(a+8,b+8,text="!",font=_ui_font(12,True),fill="#8D301E")
                continue
            if cw>=32 and ch>=20:
                large=cw>=159 and ch>=111
                pad=13 if large else 6
                font=_ui_font(18 if large else 13,True)
                label_font=_ui_font(12,True)
                word="삭제 금지" if guard else "정리 가능"
                badge_w=int(c.tk.call("font","measure",label_font,word))+10
                if (guard or green) and badge_w+4<=cw:
                    x0=a+min(pad,max(1,(cw-badge_w)//2))
                    y1=b+(pad if ch>=78 else 3)
                    c.create_rectangle(x0,y1,x0+badge_w,y1+20,outline="",fill="#FFE5CA" if guard else "#E2F5EA")
                    c.create_text(x0+badge_w/2,y1+10,text=word,font=label_font,fill="#8D301E" if guard else "#145A3A")
                    y0=y1+22
                elif ch>=142 and cw>=140:
                    kind="묶음" if r.other else ("폴더" if r.folder else "파일")
                    if self.scanjob:kind="분석 중"
                    c.create_text(a+pad,b+pad,text=kind,anchor="nw",font=_ui_font(12),fill="#F1F9FE")
                    y0=b+pad+23
                else:y0=b+(pad if ch>=33 else 0)
                name=_ui_fit(c,r.name,font,cw-2*pad,True)
                c.create_text(a+pad,y0,text=name,anchor="nw",font=font,fill="white")
                if ch>=(68 if guard or green else 44) and cw>=60:
                    text=_ds_size(r.size)
                    perc=_ds_pct(r.size,total)
                    if cw>=148 and not large:text+="  ·  "+perc
                    font2=_ui_font(15 if large else 12)
                    c.create_text(a+pad,y0+(27 if large else 19),text=_ui_fit(c,text,font2,cw-2*pad),anchor="nw",font=font2,fill="white")
                    if large and (not (guard or green) or ch>=133):
                        c.create_text(a+pad,t-pad,text=perc,font=_ui_font(19 if ch<145 else 25,True),anchor="sw",fill="white")
                # Folders that hold cleanup candidates get a small green tag at the bottom right.
                if inner>0 and not self.scanjob:
                    tagfont=_ui_font(11,True)
                    word="정리 가능 "+_ds_size(inner)
                    tw=int(c.tk.call("font","measure",tagfont,word))+10
                    if tw+8<=cw and ch>=(92 if large else 70):
                        x0,y0b=l-tw-6,t-24
                        c.create_rectangle(x0,y0b,x0+tw,y0b+19,outline="",fill="#E2F5EA")
                        c.create_text(x0+tw/2,y0b+9.5,text=word,font=tagfont,fill="#145A3A")
            if self.choice is r and cw>8 and ch>8:
                c.create_rectangle(a+2,b+2,l-2,t-2,width=2,outline="white")
                c.create_rectangle(a,b,l,t,width=2,outline=_DS_INK)
    def type_hit(self,e):
        if self.mode!=2 or self.scanjob or self.typejob:return None
        for t,top,bottom in self.typerows:
            if top<=e.y<=bottom:return t
        return None
    def hit(self,e):
        if self.scanjob or self.viewjob or self.mode==2:return None
        for item,(a,b,l,t) in self.loc.items():
            if a<=e.x<=l and b<=e.y<=t:return item
    def over(self,e):
        if self.mode==2:
            self.map.configure(cursor="hand2" if self.type_hit(e) is not None else "")
            return
        it=self.hit(e)
        self.map.configure(cursor="hand2" if it else "")
        if not self.scanjob:self.describe(it or self.choice)
    def describe(self,r):
        if self.scanjob or self.viewjob or self.typejob:return
        if not self.scope:return
        kind=None
        if self.mode==2:
            text="막대를 누르면 그 종류의 큰 파일 목록을 보여 줍니다."
        elif not r:
            text="파일을 선택하면 경로가 표시됩니다." if self.mode else "폴더를 두 번 누르면 하위 항목을 볼 수 있습니다."
            if self.safety:
                text="빨강 삭제 금지 · 노랑 확인 필요 · 초록 정리 가능  |  "+("파일을 누르면 경로가 보입니다." if self.mode else "두 번 누르면 열립니다.")
            elif not self.mode and any(_ds_protected(v) for v in self.cells):
                text="‘삭제 금지’ 폴더는 그대로 두세요. 폴더를 두 번 누르면 열립니다."
        elif r.other:
            text=f"{r.name}  ·  {_ds_size(r.size)}  ·  두 번 눌러 펼치기"
        else:
            kind=self.safe_kind(r)
            text=f"{r.path}    ·    {_ds_size(r.size)}    {_ds_pct(r.size,self.visible_total)}"
            inner=self.clean_inside(r)
            if kind in (0,2):text=_DS_SAFE_NAMES[kind]+"  ·  "+text
            if inner>0 and kind!=2:text+=f"    ·  정리 가능 {_ds_size(inner)} 포함"
        self.info.configure(fg="#933A2B" if kind==0 else "#17603F" if kind==2 else _DS_FG)
        _ui_clip(self.info,text)
    def selected(self,e=None):
        ids=self.table.selection()
        if not ids or self.scanjob or self.viewjob:return
        ix=int(ids[0])
        if ix>=len(self.rows):return
        self.choice=self.rows[ix]
        self.draw_map()
        self.describe(self.choice)
        self.ops(True)
    def select_map(self,e):
        t=self.type_hit(e)
        if t is not None:return self.pick_type(t)
        r=self.hit(e)
        if not r:return
        self.choice=r
        if r.other:
            self.table.selection_remove(*self.table.selection())
        else:
            ix=self.cells.index(r)
            if ix//_DS_PAGE!=self.current_page:
                self.current_page=ix//_DS_PAGE
                self.listing()
            self.table.selection_set(str(ix))
            self.table.see(str(ix))
        self.draw_map()
        self.describe(r)
        self.ops(True)
    def enter_map(self,e):
        r=self.hit(e)
        if not r:return
        self.select_map(e)
        self.enter()
    def open_row(self,e):
        row=self.table.identify_row(e.y)
        if not row:return
        self.table.selection_set(row)
        self.selected()
        self.enter()
    def enter(self):
        r=self.choice
        if not self.scope or self.viewjob or not r:return
        if r.other:
            self.tail.append(self.rows)
            self.rows=self.rows[r.other:]
            self.display()
        elif r.folder:
            self.inside.append(self.scope)
            self.scope=(r.folder,r.path)
            self.tfilter=None
            self.term.set("")
            self.size.current(0)
            self.query_now()
        else:self.describe(r)
    def up(self,home=False):
        if not self.scope:return
        if self.tail and not home:
            self.rows=self.tail.pop()
            self.display()
        elif self.inside:
            restore=self.scope[1]
            if home:
                self.scope=self.inside[0]
                self.inside=[]
            else:self.scope=self.inside.pop()
            self.term.set("")
            self.size.current(0)
            self.mode=0
            self.tfilter=None
            self.mark_mode()
            self.query_now(restore)
        elif self.tail:
            self.rows=self.tail[0]
            self.tail=[]
            self.display()
    def selected_path(self):
        return self.choice.path if self.choice else self.scope[1]
    def copy(self):
        if not self.scope:return
        self.root.clipboard_clear()
        self.root.clipboard_append(_ds_display(self.selected_path()))
        _ui_clip(self.info,"경로를 복사했습니다.   "+self.selected_path())
    def explore(self):
        if not self.scope:return
        path=self.selected_path()
        if self.choice and not self.choice.folder:path=_ds_os.path.dirname(path)
        try:
            if _ds_os.name!="nt" or not _ds_os.path.isdir(path):raise OSError("폴더가 이동되었거나 접근할 수 없습니다.")
            _ds_os.startfile(_ds_os.path.normpath(path),"explore")
        except (OSError,AttributeError) as exc:_ds_mb.showwarning("폴더 열기",str(exc),parent=self.root)
    def issues(self):
        s=self.scanner
        if not s or not s.issues:return
        w=_ds_tk.Toplevel(self.root,bg=_UI_BG)
        w.title("분석 제외 내역")
        w.geometry("680x385")
        _ui_label(w,f"조회 실패 {s.errors:,}개   ·   링크 등 제외 {s.links:,}개   ·   최대 60개 표시",14,True).pack(anchor="w",padx=12,pady=12)
        t=_ds_tk.Text(w,font=_ui_font(13),wrap="char",bd=0,padx=8,pady=8)
        scroll=_ds_ttk.Scrollbar(w,command=t.yview)
        scroll.pack(side="right",fill="y")
        t.configure(yscrollcommand=scroll.set)
        t.pack(fill="both",expand=True,padx=(10,0),pady=(0,10))
        for path,why in s.issues:t.insert("end",_ds_display(why)+"    "+_ds_display(path)+"\n")
        t.configure(state="disabled")
