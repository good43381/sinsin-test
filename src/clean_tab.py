_CL_BANNER="사용자·Windows Temp와 인터넷 임시파일 폴더 안의 파일, 웹 캐시를 찾습니다. 사용 중인 파일은 건너뜁니다."
_CL_BANNER_SHORT="사용자·Windows Temp, 인터넷 임시파일 안의 파일과 웹 캐시"
def _cl_is_admin():
    try:return bool(_ds_ct.WinDLL("shell32").IsUserAnAdmin())
    except (AttributeError,OSError):return False

def _cl_run_as_admin(hwnd,shell=None):
    """v9: start this program again with the Windows administrator prompt (UAC).
    Returns 0 when Windows started it, otherwise the ShellExecute code (5 = the user said no)."""
    import sys
    if _ds_os.name!="nt" or not getattr(sys,"frozen",False):raise OSError("설치된 프로그램 파일에서만 사용할 수 있습니다.")
    exe=sys.executable
    keep=dict(_ds_os.environ)
    # When UAC is off Windows starts the copy directly with this environment; it must unpack itself again.
    for k in list(_ds_os.environ):
        if k.startswith("_PYI") or k in ("_MEIPASS2","_MEIPASS"):_ds_os.environ.pop(k,None)
    _ds_os.environ["PYINSTALLER_RESET_ENVIRONMENT"]="1"
    try:
        if shell is None:
            shell=_ds_ct.WinDLL("shell32",use_last_error=True).ShellExecuteW
            shell.argtypes=[_ds_ct.c_void_p,_ds_ct.c_wchar_p,_ds_ct.c_wchar_p,_ds_ct.c_wchar_p,_ds_ct.c_wchar_p,_ds_ct.c_int]
            shell.restype=_ds_ct.c_void_p
        code=shell(hwnd,"runas",exe,None,_ds_os.path.dirname(exe),1)
        code=int(code or 0)
        return 0 if code>32 else (code or 1)
    finally:
        _ds_os.environ.clear()
        _ds_os.environ.update(keep)

class _UIClean:
    def __init__(self,root,host,disk):
        self.root,self.disk=root,disk
        self.page,title=_ui_page(host,"임시파일 정리")
        self.page.rowconfigure(2,weight=1)
        self.busy=False
        self.work=None
        self.base=""
        self.rows=[]
        self.checked=set()
        self.index=0
        self.group=0
        self.days=0
        self.scanbtn=_ui_button(title,"파일 찾기",self.scan,"primary")
        self.scanbtn.pack(side="right")
        self.age=_ui_combo(title,list(_CL_AGES),width=10)
        self.age.current(0)
        self.age.pack(side="right",padx=8)
        self.kind=_ui_combo(title,_CL_GROUPS,width=16)
        self.kind.current(0)
        self.kind.pack(side="right")
        self.kind.bind("<<ComboboxSelected>>",self.reset)
        self.age.bind("<<ComboboxSelected>>",self.reset)
        banner=_ui_frame(self.page,"#E0F1EE")
        banner.grid(row=1,column=0,sticky="ew",pady=(0,9))
        self.preview=None
        self.batchbtn=_ui_button(banner,"임시파일 일괄 정리",self.bulk,"navy",13,padx=11,pady=5)
        self.batchbtn.pack(side="right",padx=5,pady=5)
        # v9: shown only when C:\Windows\Temp could not be read without administrator rights.
        self.adminbtn=_ui_button(banner,"관리자 권한으로 다시 열기",self.elevate,"soft",13,padx=9,pady=5)
        self.protect=_ui_label(banner,"",13,True,_DS_ACC,width=1)
        self.protect.pack(side="left",fill="x",expand=True,padx=11,pady=5)
        self.protect.bind("<Configure>",lambda e:self.protect.configure(wraplength=max(150,e.width-4)))   # v14 (UI): two lines, not cut off
        card=_ui_card(self.page,12)
        card.grid(row=2,column=0,sticky="nsew")
        card.columnconfigure(0,weight=1)
        card.rowconfigure(1,weight=1)
        bar=_ui_frame(card)
        bar.grid(row=0,column=0,sticky="ew",pady=(0,6))
        self.title=_ui_label(bar,"",15,True,width=1)
        self.title.pack(side="left",fill="x",expand=True)
        self.none=_ui_button(bar,"선택 해제",lambda:self.choose(False),"plain",13,padx=10,pady=5)
        self.none.pack(side="right")
        self.some=_ui_button(bar,"이 페이지 선택",lambda:self.choose(True),"plain",13,padx=10,pady=5)
        self.some.pack(side="right")
        self.allbtn=_ui_button(bar,"전체 선택",lambda:self.choose(True,True),"soft",13,padx=12,pady=5)
        self.allbtn.pack(side="right",padx=(0,6))
        table,self.list=_ui_table(card,[("pick","선택",56,False,"center"),("fn","파일명",125,True,"w"),
                    ("ext","형식",80,False,"center"),("size","크기 ↓",106,False,"e"),("date","수정일",114,False,"center")])
        table.grid(row=1,column=0,sticky="nsew")
        self.list.configure(selectmode="none")
        self.list.tag_configure("picked",background="#DBF1EA",foreground="#0A524F")
        self.list.bind("<Button-1>",self.click)
        self.list.bind("<Control-a>",lambda e:self.choose(True,True))
        self.list.bind("<space>",lambda e:self.toggle(self.list.focus()))
        self.list.bind("<Motion>",self.hover)
        self.list.bind("<Leave>",lambda e:self.show_path())
        self.blank=_ui_label(self.list,"",14,False,_DS_NOTE,anchor="center",justify="center",bg="white",wraplength=610)
        self.blank.place(relx=.5,rely=.58,anchor="center")
        info=_ui_frame(card)
        info.grid(row=2,column=0,sticky="ew",pady=(6,0))
        self.fileinfo=_ui_label(info,"",13,False,_DS_NOTE,width=1)
        self.fileinfo.pack(side="left",fill="x",expand=True,padx=(0,5))
        self.pages=_ui_frame(info)
        self.next=_ui_button(self.pages,"다음",lambda:self.turn(1),"soft",13,padx=12,pady=4)
        self.next.pack(side="right")
        self.pagecount=_ui_label(self.pages,"",13,True)
        self.pagecount.pack(side="right",padx=3)
        self.prev=_ui_button(self.pages,"이전",lambda:self.turn(-1),"soft",13,padx=12,pady=4)
        self.prev.pack(side="right")
        actions=_ui_frame(self.page)
        actions.grid(row=3,column=0,sticky="ew",pady=(9,0))
        self.bin=_ui_button(actions,"선택 파일 휴지통으로",self.submit,"navy",14,disabledforeground="#8695A2")
        self.bin.pack(side="right")
        self.totals=_ui_label(actions,"",15,True,_DS_INK,width=1)
        self.totals.pack(side="left",fill="x",expand=True)
        self.note=_ui_label(self.page,"",12,False,_DS_NOTE)
        self.note.grid(row=4,column=0,sticky="ew",pady=(6,0))
        self.reset()
    def reset(self,e=None):
        if self.work or self.busy:return
        self.group=self.kind.current()
        if self.age.current()<0:self.age.current(0)
        self.days=_CL_AGES[self.age.get()]
        self.base=""
        self.rows=[]
        self.scope_for={}
        self.checked.clear()
        self.index=0
        self.list.delete(*self.list.get_children())
        self.pages.pack_forget()
        self.title.configure(text="정리 후보")
        if self.group!=0:self.need_admin(False)
        if self.group==0:
            self.some.pack(side="right")
            self.allbtn.pack(side="right",padx=(0,6))
            self.batchbtn.pack(side="right",padx=5,pady=5)
            self.protect.configure(text=_CL_BANNER)
            self.note.configure(text="전체 선택은 모든 페이지에 적용됩니다. 일괄 정리에서는 목록을 확인한 후 영구 삭제할 수 있습니다.")
        else:
            self.some.pack_forget()
            self.allbtn.pack_forget()
            self.batchbtn.pack_forget()
            self.protect.configure(text="다운로드 폴더에서 불필요한 파일을 직접 선택하세요. 실행·설치 파일과 압축 파일은 제외합니다.")
            self.note.configure(text="허용 형식   PDF · TXT · CSV · JPG · JPEG · PNG · GIF · WEBP · MP3 · MP4 · MOV · WAV    |    하위 폴더 제외")
        self.blank.configure(text="위에서 위치와 기간을 정하고 ‘파일 찾기’를 눌러 주세요.\n파일을 선택하기 전에는 아무 항목도 정리하지 않습니다.")
        self.blank.place(relx=.5,rely=.58,anchor="center")
        self.show_path()
        self.count()
    def show_path(self):
        if not self.group:
            txt="사용자 Temp  ·  Windows Temp  ·  인터넷 임시파일  ·  Chrome, Edge, Firefox 캐시"
            if self.rows:txt="파일을 선택하면 여기에 전체 경로가 표시됩니다."
        else:txt=self.base or "파일 형식 확인을 위해 후보 파일의 앞부분만 읽습니다."
        _ui_clip(self.fileinfo,txt)
    def scan(self):
        if self.busy:return
        if self.work:
            self.work.cancel.set()
            self.scanbtn.configure(state="disabled")
            return
        self.reset()
        kind,days=self.group,self.days
        self.work=_DSWork(lambda stop:_cl_scan(stop,kind,days))
        self.kind.configure(state="disabled")
        self.age.configure(state="disabled")
        self.scanbtn.configure(text="찾기 중지")
        self.batchbtn.configure(state="disabled")
        self.blank.configure(text="정리할 수 있는 파일을 확인하는 중입니다…")
        self.root.after(70,self.ready)
    def ready(self):
        job=self.work
        if not job:return
        if not job.done.is_set():
            self.root.after(90,self.ready)
            return
        self.work=None
        self.kind.configure(state="readonly")
        self.age.configure(state="readonly")
        self.scanbtn.configure(state="normal",text="다시 찾기")
        self.batchbtn.configure(state="normal")
        if job.cancel.is_set() or job.error:
            self.blank.configure(text=job.error or "파일 검색을 중지했습니다.")
            return
        self.base,self.rows,excluded=job.value
        self.scope_for={} if self.group else {r:k for k,r in self.base.rows}
        self.display()
        if self.group:
            self.note.configure(text=f"제외 {excluded:,}개   ·   하위 폴더와 기간·형식 조건을 벗어난 항목은 제외합니다.")
        else:
            msg=f"{self.age.get()}   ·   제외 {excluded:,}개"
            if self.base.running:msg+="   ·   실행 중이거나 확인 불가  "+", ".join(self.base.running)
            if self.base.unavailable:msg+="   ·   경로 확인 불가  "+", ".join(self.base.unavailable)
            self.note.configure(text=msg,wraplength=670)
            self.need_admin(getattr(self.base,"admin",False))
    def need_admin(self,show):
        if show and not _cl_is_admin():
            if not self.adminbtn.winfo_ismapped():self.adminbtn.pack(side="right",padx=(5,0),pady=5,after=self.batchbtn)
            self.protect.configure(text=_CL_BANNER_SHORT)
        else:
            self.adminbtn.pack_forget()
            if self.group==0:self.protect.configure(text=_CL_BANNER)
    def elevate(self):
        if self.busy or self.work or getattr(self.root,"is_testing",False):return
        q=("Windows Temp(Windows 폴더 안의 임시 폴더)는 관리자 권한으로 열어야 확인하고 정리할 수 있습니다.\n\n"
           "관리자 권한으로 프로그램을 다시 열까요? 지금 창은 닫힙니다.")
        if not _ds_mb.askyesno("관리자 권한",q,parent=self.root):return
        try:code=_cl_run_as_admin(self.root.winfo_id())
        except OSError as exc:
            _ds_mb.showwarning("관리자 권한",_ds_display(exc),parent=self.root)
            return
        if code:
            self.note.configure(text="관리자 권한으로 열지 않았습니다. Windows Temp는 건너뛰고 나머지 위치만 정리합니다." if code==5
                                else f"관리자 권한으로 다시 열지 못했습니다. (코드 {code})")
            return
        app=getattr(self.root,"_ss_app",None)
        if app:app.close()
        else:self.root.destroy()
    def count(self):
        n=len(self.checked)
        size=sum(self.rows[k].size for k in self.checked)
        self.totals.configure(text=f"선택한 파일 {n:,}개    ·    {_ds_size(size)}")
        self.bin.configure(state="normal" if n and not self.busy else "disabled",bg=_DS_INK if n else "#E1E7EB")
        self.none.configure(state="normal" if n and not self.busy else "disabled")
        ready=bool(self.rows) and not self.group and not self.busy and not self.work
        self.some.configure(state="normal" if ready else "disabled")
        self.allbtn.configure(state="normal" if ready and n<len(self.rows) else "disabled")
        self.batchbtn.configure(text="선택 항목 일괄 정리" if n and not self.group else "임시파일 일괄 정리")
    def display(self):
        self.list.delete(*self.list.get_children())
        n=len(self.rows)
        self.title.configure(text=f"정리 후보 {n:,}개    ·    {_ds_size(sum(i.size for i in self.rows))}")
        if n:self.blank.place_forget()
        else:
            self.blank.configure(text="현재 조건에 맞는 파일이 없습니다.")
            self.blank.place(relx=.5,rely=.58,anchor="center")
        count=max(1,(n+_DS_PAGE-1)//_DS_PAGE)
        self.index=max(0,min(self.index,count-1))
        start=self.index*_DS_PAGE
        for i in range(start,min(n,start+_DS_PAGE)):
            r=self.rows[i]
            try:date=_ds_time.strftime("%Y-%m-%d",_ds_time.localtime(r.mtime))
            except (ValueError,OverflowError,OSError):date="—"
            label=r.name
            fmt=r.name.rsplit(".",1)[-1].upper()
            if not self.group:
                k=self.scope_for[r]
                if k in _CL_WEB:fmt="캐시"
                label=_CL_BATCH_NAMES[k]+"  ·  "+r.name
            self.list.insert("","end",iid=str(i),values=("✓" if i in self.checked else "□",_ds_display(label),
                  fmt,_ds_size(r.size),date),tags=self.tags(i))
        if count>1:
            self.pages.pack(side="right")
            self.next.configure(state="normal" if self.index+1<count else "disabled")
            self.prev.configure(state="normal" if self.index>0 else "disabled")
            self.pagecount.configure(text=f"{self.index+1} / {count}")
        else:self.pages.pack_forget()
        self.show_path()
        self.count()
    def tags(self,i):
        return ("picked",) if i in self.checked else (("zebra",) if i%2 else ())
    def turn(self,delta):
        self.index+=delta
        self.display()
    def hover(self,event):
        i=self.list.identify_row(event.y)
        if i:_ui_clip(self.fileinfo,self.rows[int(i)].path)
        else:self.show_path()
    def click(self,event):
        if self.list.identify_region(event.x,event.y)=="cell":
            i=self.list.identify_row(event.y)
            if i:
                self.list.focus(i)
                self.list.focus_set()
                self.toggle(i)
            return "break"
    def toggle(self,i):
        if i=="" or self.busy or self.work:return
        ix=int(i)
        if ix in self.checked:self.checked.remove(ix)
        else:self.checked.add(ix)
        self.list.set(i,"pick","✓" if ix in self.checked else "□")
        self.list.item(i,tags=self.tags(ix))
        _ui_clip(self.fileinfo,self.rows[ix].path)
        self.count()
    def choose(self,yes,all_pages=False):
        if self.busy or self.work:return
        if yes:
            if self.group!=0:return
            if all_pages:self.checked=set(range(len(self.rows)))
            else:self.checked.update(int(i) for i in self.list.get_children())
        else:self.checked.clear()
        self.display()
    def bulk(self):
        if self.group!=0 or self.kind.current()!=0 or self.busy or self.work:return
        self.busy=True
        if self.days!=_CL_AGES.get(self.age.get()):self.busy=False;return
        try:self.preview=_UIBatch(self)
        except Exception:
            self.busy=False
            raise
    def submit(self):
        if self.busy or self.work or not self.checked or not self.base:return
        chosen=[self.rows[i] for i in sorted(self.checked)]
        if self.group!=self.kind.current() or self.days!=_CL_AGES.get(self.age.get()):return
        names="\n".join("• "+_ds_display(r.name)[:78] for r in chosen[:5])
        if len(chosen)>5:names+=f"\n외 {len(chosen)-5:,}개"
        q=f"{_CL_GROUPS[self.group]}에서 선택한 {len(chosen):,}개 항목을 휴지통으로 보낼까요?\n총 {_ds_size(sum(item.size for item in chosen))}\n\n{names}\n\n파일이 변경되었거나 보호 대상이면 건너뜁니다.\nWindows에서 영구 삭제를 묻는 경우 취소해 주세요."
        if not _ds_mb.askyesno("선택 파일 확인",q,default="no",icon="warning",parent=self.root):return
        self.busy=True
        self.count()
        for btn in (self.kind,self.age,self.scanbtn,self.batchbtn):btn.configure(state="disabled")
        self.note.configure(text=f"선택한 파일 {len(chosen):,}개의 보호 여부를 확인한 뒤 휴지통으로 보냅니다…")
        base,kind,days,hwnd=self.base,self.group,self.days,self.root.winfo_id()
        job=_DSWork(lambda stop:_cl_send_to_bin(base,chosen,kind,days,hwnd))
        self.root.after(50,lambda:self.bin_done(job,chosen))
    def bin_done(self,job,chosen):
        if not job.done.is_set():
            self.root.after(90,lambda:self.bin_done(job,chosen))
            return
        try:
            if job.error:raise OSError(job.error)
            removed,msg=job.value
            sent=set(removed)
            self.rows=[r for r in self.rows if r not in sent]
            if not self.group:
                self.base.rows=[(k,r) for k,r in self.base.rows if r not in sent]
                self.base.size=sum(r.size for r in self.rows)
                self.scope_for={r:k for k,r in self.base.rows}
            self.checked.clear()
            self.note.configure(text=(f"처리된 파일 {len(sent):,}개   ·   미처리 {len(chosen)-len(sent):,}개   "+msg))
            if sent and self.disk.started:
                self.disk.read_volume()
                if self.disk.scope:
                    self.disk.status.configure(text="정리 후 파일이 변경되었습니다. 다시 분석하면 최신 내역이 표시됩니다.")
        except Exception as exc:
            self.note.configure(text="처리를 마치지 못했습니다. 파일을 다시 검색해 주세요.")
            _ds_mb.showwarning("파일 정리",_ds_display(exc),parent=self.root)
        finally:
            for btn in (self.kind,self.age):btn.configure(state="readonly")
            for btn in (self.scanbtn,self.batchbtn):btn.configure(state="normal")
            self.busy=False
            self.display()
