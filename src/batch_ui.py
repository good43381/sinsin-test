class _UIBatch:
    """Separate confirmation window for the selected Temp action."""
    def __init__(self,owner):
        self.owner=owner
        self.reuse=bool(owner.rows) and isinstance(owner.base,_CLBatch)
        self.batch=owner.base if self.reuse else _CLBatch(owner.days)
        self.chosen=set()
        self.chosen_size=0
        self.stage="scan"
        self.job=None
        root=owner.root
        w=self.win=_ds_tk.Toplevel(root,bg=_UI_BG)
        w.title("임시파일 일괄 정리")
        w.transient(root)
        width=min(765,root.winfo_width()-24)
        height=min(512,root.winfo_height()-22)
        w.geometry(f"{width}x{height}+{max(0,root.winfo_rootx()+(root.winfo_width()-width)//2)}+{max(0,root.winfo_rooty()+(root.winfo_height()-height)//2)}")
        w.minsize(min(655,width),min(413,height))
        w.protocol("WM_DELETE_WINDOW",self.cancel)
        w.bind("<Escape>",lambda ev:self.cancel())
        w.columnconfigure(0,weight=1)
        w.rowconfigure(2,weight=1)
        _ui_label(w,"임시파일 일괄 정리",20,True).grid(row=0,column=0,sticky="w",padx=16,pady=(12,3))
        _ui_label(w,owner.age.get()+"  ·  사용자·Windows Temp, 인터넷 임시파일, 웹 캐시  ·  다운로드 폴더 제외",13,False,_DS_NOTE).grid(row=1,column=0,sticky="w",padx=16,pady=(0,11))
        card=_ui_card(w,10)
        card.grid(row=2,column=0,sticky="nsew",padx=16)
        card.columnconfigure(0,weight=1)
        card.rowconfigure(1,weight=1)
        top=_ui_frame(card)
        top.grid(row=0,column=0,sticky="ew",pady=(0,6))
        self.total=_ui_label(top,"임시파일을 찾고 있습니다…",15,True,width=1)
        self.total.pack(side="left",fill="x",expand=True)
        self.none=_ui_button(top,"선택 해제",lambda:self.choose(False),"plain",13,padx=7,pady=3)
        self.allbtn=_ui_button(top,"전체 선택",lambda:self.choose(True),"soft",13,padx=10,pady=3)
        panel,self.table=_ui_table(card,[("pick","선택",52,False,"center"),("category","위치",120,False,"w"),("file","정리 대상",110,True,"w"),("size","크기 ↓",98,False,"e")])
        panel.grid(row=1,column=0,sticky="nsew")
        self.table.configure(selectmode="none")
        self.table.tag_configure("chosen",background="#E0F3EE",foreground="#105850")
        self.table.bind("<Button-1>",self.click)
        self.table.bind("<space>",lambda e:self.toggle(self.table.focus()))
        self.table.bind("<Control-a>",lambda e:self.choose(True))
        self.table.bind("<Motion>",self.inspect)
        bottom=_ui_frame(card)
        bottom.grid(row=2,column=0,sticky="ew",pady=(6,0))
        self.next=_ui_button(bottom,"다음",lambda:self.show(self.page+1),"plain",12,padx=4,pady=2)
        self.prev=_ui_button(bottom,"이전",lambda:self.show(self.page-1),"plain",12,padx=4,pady=2)
        self.where=_ui_label(bottom,"",12,False,_DS_NOTE,width=1)
        self.where.pack(side="left",fill="x",expand=True)
        self.warn=_ui_label(w,"검색이 끝나면 목록과 용량을 확인해 주세요.",13,True,_UI_WARN,wraplength=max(560,width-40))
        self.warn.grid(row=3,column=0,sticky="ew",padx=16,pady=8)
        foot=_ui_frame(w)
        foot.grid(row=4,column=0,sticky="ew",padx=16,pady=(0,13))
        self.confirm=_ui_button(foot,"전체 영구 삭제",self.go,"stop",disabledforeground="#71808E")
        self.confirm.configure(state="disabled",bg="#DCE3E8")
        self.confirm.pack(side="right")
        self.back=_ui_button(foot,"검색 취소",self.cancel,"soft")
        self.back.pack(side="right",padx=8)
        self.info=_ui_label(foot,"",12,False,_DS_NOTE,width=1)
        self.info.pack(side="left",fill="x",expand=True)
        w.grab_set()
        self.back.focus_set()
        self.job=_DSWork((lambda stop:self.batch) if self.reuse else self.batch.collect)
        self.win.after(65,self.poll)
    def inspect(self,e=None):
        if self.stage!="review":return
        row=self.table.identify_row(e.y)
        if row:_ui_clip(self.where,self.batch.rows[int(row)][1].path)
    def click(self,e):
        if self.stage!="review" or self.table.identify_region(e.x,e.y)!="cell":return
        iid=self.table.identify_row(e.y)
        if iid:
            self.table.focus_set()
            self.table.focus(iid)
            self.toggle(iid)
        return "break"
    def toggle(self,iid):
        if self.stage!="review" or not iid:return
        ix=int(iid)
        row=self.batch.rows[ix][1]
        if ix in self.chosen:self.chosen.remove(ix);self.chosen_size-=row.size
        else:self.chosen.add(ix);self.chosen_size+=row.size
        self.table.set(iid,"pick","✓" if ix in self.chosen else "□")
        self.table.item(iid,tags=self.tags(ix))
        _ui_clip(self.where,row.path)
        self.count()
    def tags(self,ix):
        return ("chosen",) if ix in self.chosen else (("zebra",) if ix%2 else ())
    def choose(self,yes):
        if self.stage!="review":return
        self.chosen=set(range(len(self.batch.rows))) if yes else set()
        self.chosen_size=self.batch.size if yes else 0
        self.show(self.page)
        self.count()
    def count(self):
        n=len(self.chosen)
        self.total.configure(text=f"선택 {n:,} / {len(self.batch.rows):,}개    ·    {_ds_size(self.chosen_size)}")
        self.none.configure(state="normal" if n else "disabled")
        self.allbtn.configure(state="normal" if n<len(self.batch.rows) else "disabled")
        self.confirm.configure(state="normal" if n else "disabled",bg="#AE4039" if n else "#DCE3E8",text=f"{n:,}개 영구 삭제")
    def show(self,index=0):
        b=self.batch
        limit=_DS_PAGE
        pages=max(1,(len(b.rows)+limit-1)//limit)
        self.page=max(0,min(index,pages-1))
        self.table.delete(*self.table.get_children())
        for ix in range(self.page*limit,min(len(b.rows),(self.page+1)*limit)):
            kind,row=b.rows[ix]
            rel=_ds_os.path.relpath(row.path,b.roots[kind])
            self.table.insert("","end",iid=str(ix),values=("✓" if ix in self.chosen else "□",_CL_BATCH_NAMES[kind],_ds_display(rel),_ds_size(row.size)),
                              tags=self.tags(ix))
        if pages>1:
            self.next.pack(side="right")
            self.prev.pack(side="right",padx=6)
            self.prev.configure(state="normal" if self.page>0 else "disabled")
            self.next.configure(state="normal" if self.page+1<pages else "disabled")
        _ui_clip(self.where,f"{self.page+1} / {pages}쪽   ·   항목을 눌러 선택하거나 해제할 수 있습니다." if b.rows else "조건을 충족한 파일이 없습니다.")
    def go(self):
        if self.job or self.stage!="review" or not self.chosen:return
        self.stage="apply"
        self.allbtn.pack_forget()
        self.none.pack_forget()
        self.confirm.configure(state="disabled",bg="#DCE3E8")
        self.back.configure(text="정리 중지")
        self.back.focus_set()
        self.table.delete(*self.table.get_children())
        self.next.pack_forget()
        self.prev.pack_forget()
        self.warn.configure(text="중지하면 남은 파일은 그대로 둡니다. 이미 삭제된 항목은 되돌릴 수 없습니다.")
        _ui_clip(self.where,"사용 중이거나 변경된 파일은 건너뜁니다.")
        selected=frozenset(self.chosen)
        self.job=_DSWork(lambda stop:self.batch.apply(stop,selected))
        self.win.after(40,self.poll)
    def cancel(self):
        if self.job:
            self.job.cancel.set()
            self.back.configure(state="disabled",text="중지 중…")
            return
        self.win.grab_release()
        self.win.destroy()
        o=self.owner
        o.busy=False
        o.preview=None
        if self.stage=="finished":
            o.reset()
            o.note.configure(text=self.summary)
            if self.batch.count and o.disk.started:
                o.disk.read_volume()
                if o.disk.scope:o.disk.status.configure(text="정리 후 최신 용량을 확인하려면 다시 분석해 주세요.")
        o.count()
    def poll(self):
        b=self.batch
        job=self.job
        if not job.done.is_set():
            if self.stage=="scan":self.total.configure(text=f"검사 중    {b.seen:,}개 확인    ·    정리 후보 {len(b.rows):,}개")
            else:self.total.configure(text=f"정리 중    {b.done:,} / {len(self.chosen):,}개    ·    삭제 {_ds_size(b.removed_bytes)}")
            self.win.after(100,self.poll)
            return
        self.job=None
        self.back.configure(text="닫기",state="normal")
        if self.stage=="scan":
            if job.error:
                self.total.configure(text="검사를 마치지 못했습니다.")
                self.warn.configure(text=job.error)
                return
            if job.cancel.is_set():self.cancel();return
            self.stage="review"
            if self.reuse:self.chosen=set(self.owner.checked)
            else:self.chosen=set(range(len(b.rows)))
            self.chosen_size=sum(b.rows[ix][1].size for ix in self.chosen)
            self.show()
            self.none.pack(side="right")
            self.allbtn.pack(side="right",padx=4)
            self.count()
            status=f"검사 제외 {b.skipped:,}개"
            if b.running:status+="  ·  사용 중 등  "+", ".join(b.running)
            if b.unavailable:status+="   ·   확인 불가  "+", ".join(b.unavailable)
            _ui_clip(self.info,status)
            if getattr(b,"admin",False):self.owner.need_admin(True)
            if not b.rows:
                self.warn.configure(text="정리할 수 있는 임시파일이 없습니다." if b.roots else "임시 폴더를 확인할 수 없습니다.",fg=_DS_NOTE)
                return
            self.warn.configure(text="모든 페이지에서 선택한 파일을 휴지통을 거치지 않고 영구 삭제합니다. 되돌릴 수 없습니다.")
            self.back.configure(text="취소")
            self.back.focus_set()
            return
        self.stage="finished"
        self.confirm.pack_forget()
        self.summary=f"일괄 정리   ·   삭제 {b.count:,}개  ({_ds_size(b.removed_bytes)})   ·   미처리 {len(self.chosen)-b.count:,}개   ·   검사 제외 {b.skipped:,}개"
        if getattr(b,"folders",0):self.summary+=f"   ·   빈 폴더 {b.folders:,}개 정리"
        self.total.configure(text="정리 중지" if b.stopped or job.error else "정리 완료")
        self.warn.configure(text=job.error or self.summary,fg=_UI_WARN if job.error else _DS_ACC)
        _ui_clip(self.where,"사용 중이거나 읽기 전용인 파일은 남아 있을 수 있습니다.")
        self.table.configure(displaycolumns=("category","file","size"))
        self.table.heading("file",text="작업 결과")
        self.table.heading("size",text="삭제 용량")
        self.table.insert("","end",values=("","임시파일",f"{b.count:,}개 삭제",_ds_size(b.removed_bytes)))
        self.table.insert("","end",values=("","미처리",f"{len(self.chosen)-b.count:,}개","—"))
        self.back.focus_set()
