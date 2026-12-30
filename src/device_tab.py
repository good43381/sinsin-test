# v4: 장비확인 tab (was 터치패널). Reads this PC, compares it with _DI_MODELS, keeps the touch IC list
# and the full-screen touch test.
_DI_MODES=("판정 근거","PC 정보","터치 IC","장비 목록","USB 체크","하드디스크")  # v10: USB 체크, 하드디스크 (user named it 08:26)
_DI_TONE={"확인":("#DBF2EB","#0C6B4F"),"후보":("#FFF1D6","#8A5A00"),"없음":("#E9EFF3","#4B5D6B"),"검색":("#E9EFF3","#4B5D6B")}

class _UIDevice:
    def __init__(self,root,host):
        self.root=root
        self.full=None
        self.work=None
        self.info=None
        self.results=[]
        self.rows=[]
        self.usb=[]
        self.disks=[]
        self.mode=0
        self.page,bar=_ui_page(host,"장비확인")
        _ui_button(bar,"전체 화면 터치 테스트",self.start,"primary").pack(side="right")
        self.refresh=_ui_button(bar,"다시 검색",self.scan)
        self.refresh.pack(side="right",padx=8)
        self.cp=_ui_button(bar,"PC 정보 복사",self.copy,"plain",13,padx=4)
        self.cp.pack(side="right")
        p=self.page
        p.rowconfigure(3,weight=1)
        card=_ui_card(p,12)
        card.grid(row=1,column=0,sticky="ew")
        card.columnconfigure(1,weight=1)
        self.badge=_ui_label(card,"검색",13,True,"#4B5D6B",bg="#E9EFF3",padx=9,pady=3,anchor="center")
        self.badge.grid(row=0,column=0,sticky="w",padx=(0,9))
        self.title=_ui_label(card,"이 PC 정보를 읽는 중…",17,True,width=1)
        self.title.grid(row=0,column=1,sticky="ew")
        self.why=_ui_label(card,"",13,False,_DS_NOTE,wraplength=700)
        self.why.grid(row=1,column=0,columnspan=2,sticky="ew",pady=(5,0))
        card.bind("<Configure>",lambda e:self.why.configure(wraplength=max(200,e.width-30)))
        nav=_ui_frame(p)
        nav.grid(row=2,column=0,sticky="ew",pady=(8 if _UI_SHORT else 12,0))
        self.tabs=[]
        for i,name in enumerate(_DI_MODES):
            f=_ui_frame(nav)
            f.pack(side="left",padx=(0,4))
            b=_ui_button(f,name,lambda i=i:self.setmode(i),"plain",14,padx=10,pady=4)
            line=_ui_frame(f,_UI_BG,height=3)
            line.pack(side="bottom",fill="x")
            b.pack()
            self.tabs.append((b,line))
        self.count=_ui_label(nav,"",13,False,_DS_NOTE)
        self.count.pack(side="right")
        # v10: some disk values need administrator rights; offered only on the 디스크 view when they are missing.
        self.adminbtn=_ui_button(nav,"관리자 권한으로 열기",self.elevate,"plain",12,padx=4,pady=1)
        box=_ui_frame(p,"white")
        box.grid(row=3,column=0,sticky="nsew")
        box.columnconfigure(0,weight=1)
        box.rowconfigure(0,weight=1)
        self.tables=[]
        for cols in ([("lv","판정",62,False,"center"),("maker","제조사",66,False,"center"),("model","모델",250,True,"w"),("why","근거",330,True,"w")],
                     [("item","항목",170,False,"w"),("value","값",520,True,"w")],
                     [("kind","터치 IC",150,False,"w"),("vid","VID",80,False,"center"),("pid","PID",80,False,"center"),("device","장치명",300,True,"w")],
                     [("maker","제조사",58,False,"center"),("kind","종류",78,False,"w"),("model","모델",200,True,"w"),
                      ("spec","CPU · 화면 · 터치",200,True,"w"),("how","식별",124,False,"w")],
                     # v10: USB 체크. A device is a row; its parts (interfaces, HID, COM port, printer) open under it.
                     [("#0","장치",214,True,"w"),("state","상태",84,False,"w"),("kind","종류",80,False,"w"),
                      ("com","COM",62,False,"center"),("id","VID:PID",78,False,"center"),("driver","드라이버",190,True,"w")],
                     # v10: 디스크. A disk is a row; its details (maker, serial, hours, health) open under it.
                     [("#0","하드디스크 / 항목",280,True,"w"),("value","값",430,True,"w")]):
            frame,tree=_ui_table(box,cols,tree=cols[0][0]=="#0")
            frame.grid(row=0,column=0,sticky="nsew")
            tree.bind("<<TreeviewSelect>>",lambda e:self.selected())
            self.tables.append((frame,tree))
        self.tree=self.tables[2][1]
        self.usbtree=self.tables[4][1]
        self.usbtree.tag_configure("bad",foreground="#B42318")
        self.usbtree.tag_configure("warn",foreground="#8A5A00")
        self.usbtree.tag_configure("part",foreground=_DS_NOTE)
        self.usbtree.bind("<Double-1>",lambda e:self.usb_detail())
        self.usbtree.bind("<Return>",lambda e:self.usb_detail())
        self.disktree=self.tables[5][1]
        for tag,color in (("bad","#B42318"),("warn","#8A5A00"),("unknown",_DS_NOTE)):self.disktree.tag_configure(tag,foreground=color)
        self.disktree.tag_configure("head",font=_ui_font(13,True))
        self.disktree.bind("<Double-1>",lambda e:self.disk_detail())
        self.cattree=self.tables[3][1]                 # v14: 장비 목록 — double-click shows the whole row
        self.cattree.bind("<Double-1>",lambda e:self.model_detail())
        self.cattree.bind("<Return>",lambda e:self.model_detail())
        self.disktree.bind("<Return>",lambda e:self.disk_detail())
        self.empty=_ui_label(box,"",14,False,_DS_NOTE,justify="center",anchor="center",bg="white")
        self.note=_ui_label(p,"",13,False,_DS_NOTE,width=1)
        self.note.grid(row=4,column=0,sticky="ew",pady=(7,0))
        # v9: the check runs by itself at every start; versions and the last update time sit bottom right.
        foot=_ui_frame(p)
        foot.grid(row=5,column=0,sticky="ew",pady=(6,0))
        self.verinfo=_ui_label(foot,"",13,True,_DS_INK)
        self.verinfo.pack(side="right")
        self.upbtn=_ui_button(foot,"다시 확인",lambda:self.updater and self.updater.start(True),"plain",12,pady=1,padx=4)
        self.upbtn.pack(side="left")
        self.datainfo=_ui_label(foot,"",12,False,_DS_NOTE,width=1)
        self.datainfo.pack(side="left",fill="x",expand=True,padx=(4,10))
        self.updater=None
        self.show_versions()
        self.fill_catalog()
        self.setmode(0)
    # ---------- data ----------
    def scan(self):
        if self.work:return
        self.refresh.configure(state="disabled")
        self.set_head("검색","이 PC 정보를 읽는 중…","본체·CPU·화면·USB·프린터 정보와 USB 장치 상태·드라이버를 읽고 있습니다. 설치나 변경은 하지 않습니다.")
        self.work=_DSWork(lambda cancel:_di_collect())
        self.root.after(65,self.poll)
    def poll(self):
        if not self.work.done.is_set():
            self.root.after(65,self.poll)
            return
        job,self.work=self.work,None
        self.refresh.configure(state="normal")
        self.info=job.value or dict(errors=[job.error or "정보를 읽지 못했습니다."])
        try:
            self.results,facts=_di_match(self.info)
        except Exception as exc:
            self.results,facts=[],dict(touch=[])
            self.info.setdefault("errors",[]).append("판정 오류: "+str(exc))
        self.rows=facts.get("touch") or []
        state,title,why=_di_summary(self.results)
        if self.info.get("errors") and not self.info.get("smbios") and not self.info.get("cpu"):
            why="정보를 읽지 못했습니다. "+" / ".join(self.info["errors"][:2])
        self.set_head(state,title,why)
        self.fill_results()
        self.fill_info()
        self.fill_touch()
        self.fill_usb()
        self.fill_disks()
        self.setmode(self.mode)
    def set_head(self,state,title,why):
        bg,fg=_DI_TONE.get(state,_DI_TONE["없음"])
        self.badge.configure(text=state,bg=bg,fg=fg)
        _ui_clip(self.title,title)
        self.why.configure(text=why)
    def fill_results(self):
        t=self.tables[0][1]
        t.delete(*t.get_children())
        for i,r in enumerate(self.results):
            m=r["model"]
            t.insert("","end",iid=str(i),values=(_DI_LEVEL[r["level"]],m["maker"],m["name"]+"  ("+m["kind"]+")","; ".join(r["reasons"])),
                     tags=("zebra",) if i%2 else ())
    def fill_info(self):
        t=self.tables[1][1]
        t.delete(*t.get_children())
        info=self.info or {}
        smb=info.get("smbios") or {}
        rows=[(_DI_SMBIOS_KO[k],smb.get(k) or "-") for k in _DI_SMBIOS_KEYS]
        rows+=[("CPU",info.get("cpu") or "-"),("Windows",info.get("os") or "-")]
        for w,h,primary,name in info.get("displays") or []:
            rows.append(("화면"+(" (주)" if primary else ""),"%d × %d   %s"%(w,h,name)))
        rows.append(("COM 포트",", ".join(info.get("com") or ()) or "없음"))
        for name,driver,port in info.get("printers") or []:
            rows.append(("프린터",name+"   ·   "+(driver or "-")+"   ·   "+(port or "-")))
        try:usb=_di_facts(info)["usb"]
        except Exception:usb={}
        rows.append(("USB/HID 장치","%d종 (복사하면 전체 목록이 들어갑니다)"%len(usb)))
        if "usbcheck" in info:
            n,bad,warn=_ub_counts(info.get("usbcheck") or [])
            coms=_ub_coms(info.get("usbcheck") or [])
            rows.append(("USB 체크","USB 장치 %d개 · COM %s · 문제 %d개 · 확인 필요 %d개 (USB 체크 탭에서 자세히)"%(n,", ".join(coms) or "없음",bad,warn)))
        for d in info.get("disks") or []:
            rows.append(("하드디스크 %d"%d["index"],(d.get("model") or "-")+"   ·   "+_hd_summary(d)))
        for e in info.get("errors") or []:rows.append(("읽기 오류",e))
        for i,(a,b) in enumerate(rows):
            t.insert("","end",iid=str(i),values=(a,b),tags=("zebra",) if i%2 else ())
    def fill_touch(self):
        t=self.tree
        t.delete(*t.get_children())
        for i,d in enumerate(self.rows):
            t.insert("","end",iid=str(i),values=(d["ic"],d["vid"],d["pid"]," / ".join(d["names"])),tags=("zebra",) if i%2 else ())
        if self.rows:t.selection_set("0")
    def fill_usb(self):
        t=self.usbtree
        t.delete(*t.get_children())
        self.usb=list((self.info or {}).get("usbcheck") or [])
        kinds=dict(_UB_KINDS)
        for i,r in enumerate(self.usb):
            tags=["bad"] if r["level"]==2 else ["warn"] if r["level"]==1 else []
            if i%2:tags.append("zebra")
            iid="u%d"%i
            t.insert("","end",iid=iid,text=r["name"],open=bool(r["level"]),tags=tuple(tags),
                     values=(r["state"],r["kind"],r["com"] or "",r.get("where","본체") if r.get("onboard") else (r["vid"] or "-")+":"+(r["pid"] or "-"),
                             _ub_driver_text(r["driver"])))
            if len(r["functions"])<2:continue
            for j,f in enumerate(r["functions"]):
                ftags=("bad",) if f["level"]==2 else ("warn",) if f["level"]==1 else ("part",)
                t.insert(iid,"end",iid="%s.%d"%(iid,j),text=f["name"],tags=ftags,
                         values=(f["state"],kinds.get(f["kindkey"],f["cls"] or "-"),_ub_port(f["node"]) if f["kindkey"]=="PORTS" else "","",
                                 _ub_driver_text(f["driver"])))
        kids=t.get_children()
        if kids:
            t.selection_set(kids[0])
            t.focus(kids[0])
    def fill_disks(self):
        t=self.disktree
        t.delete(*t.get_children())
        self.disks=list((self.info or {}).get("disks") or [])
        for i,d in enumerate(self.disks):
            tag=("","warn","bad","unknown")[d["state"]]
            iid="d%d"%i
            # Open the Windows disk and any disk that needs a look; the rest show their one-line summary.
            opened=d.get("system") or d["state"] in (1,2) or len(self.disks)==1
            t.insert("","end",iid=iid,text="하드디스크 %d · %s"%(d["index"],d.get("model") or "이름 없음"),open=bool(opened),
                     values=(_hd_summary(d),),tags=tuple(x for x in (tag,"head") if x))
            for j,(a,b) in enumerate(_hd_items(d)):
                t.insert(iid,"end",iid="%s.%d"%(iid,j),text=a,values=(b,),tags=(tag,) if j==0 and tag else ())
        kids=t.get_children()
        if kids:
            t.selection_set(kids[0])
            t.focus(kids[0])
    def disk_pick(self):
        sel=self.disktree.selection()
        if not sel:return None
        try:return self.disks[int(sel[0][1:].partition(".")[0])]
        except (ValueError,IndexError):return None
    def disk_missing(self):
        return any(not d.get("smart") or (d["smart"].get("source")=="SMART" and not d["smart"].get("thresholds")) for d in self.disks
                   if d.get("busno")!=7)
    def disk_detail(self):
        d=self.disk_pick()
        if d:return self.show_text("하드디스크 정보",_hd_detail(d))
    def elevate(self):
        if getattr(self.root,"is_testing",False):return
        q=("일부 하드디스크 상태 값(S.M.A.R.T. 기준값 등)은 관리자 권한으로 열어야 읽을 수 있습니다.\n\n"
           "관리자 권한으로 프로그램을 다시 열까요? 지금 창은 닫힙니다.")
        if not _ds_mb.askyesno("관리자 권한",q,parent=self.root):return
        try:code=_cl_run_as_admin(self.root.winfo_id())
        except OSError as exc:
            _ds_mb.showwarning("관리자 권한",_ds_display(exc),parent=self.root)
            return
        if code:
            self.why.configure(text="관리자 권한으로 열지 않았습니다. 읽을 수 있는 값만 보여 줍니다." if code==5 else "관리자 권한으로 다시 열지 못했습니다. (코드 %s)"%code)
            return
        app=getattr(self.root,"_ss_app",None)
        if app:app.close()
        else:self.root.destroy()
    def usb_pick(self):
        sel=self.usbtree.selection()
        if not sel:return None,None
        head,_,part=sel[0][1:].partition(".")
        try:r=self.usb[int(head)]
        except (ValueError,IndexError):return None,None
        f=r["functions"][int(part)] if part and int(part)<len(r["functions"]) else None
        return r,f
    def usb_detail(self):
        r,f=self.usb_pick()
        if r:return self.show_text("USB 장치 정보",_ub_detail(r))
    def model_detail(self):
        sel=self.cattree.selection()
        if sel and int(sel[0])<len(_DI_MODELS):
            return self.show_text("장비 정보",_di_detail(_DI_MODELS[int(sel[0])]),"장비 목록에 등록된 내용입니다. 이 PC의 설정은 바꾸지 않습니다.")
    def show_text(self,title,text,note="확인만 합니다. 장치나 하드디스크의 설정은 바꾸지 않습니다."):
        win=_ds_tk.Toplevel(self.root)
        win.title(title)
        win.configure(bg=_UI_BG)
        w,h=min(700,self.root.winfo_screenwidth()-40),min(480,self.root.winfo_screenheight()-80)
        win.geometry("%dx%d"%(w,h))
        win.transient(self.root)
        box=_ds_tk.Text(win,wrap="word",font=_ui_font(13),bd=0,padx=12,pady=10,bg="white",fg=_DS_INK,highlightthickness=0)
        bar=_ui_frame(win)
        bar.pack(side="bottom",fill="x",padx=12,pady=10)
        box.pack(side="top",fill="both",expand=True,padx=12,pady=(12,0))
        box.insert("1.0",text)
        box.configure(state="disabled")
        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            done.configure(text="복사했습니다.")
        _ui_button(bar,"닫기",win.destroy,"soft",13).pack(side="right")
        _ui_button(bar,"복사",copy,"primary",13).pack(side="right",padx=8)
        done=_ui_label(bar,note,12,False,_DS_NOTE)
        done.pack(side="left")
        win.bind("<Escape>",lambda e:win.destroy())
        self.usbwin=win
        return win
    def attach_updater(self,updater):
        self.updater=updater
        updater.listeners.append(self.show_versions)
        self.show_versions()
    def show_versions(self):
        up=self.updater
        when=up.checked if up and up.checked else "기록 없음"
        self.verinfo.configure(text="프로그램 v%d · 장비 데이터 v%d · 갱신 %s"%(_UP_VERSION,_DI_DATA_VERSION,when))
        src={"내장":"프로그램 내장","저장본":"전에 받은 최신본","최신":"GitHub 최신"}.get(_DI_DATA_SOURCE,_DI_DATA_SOURCE)
        if up and up.work:text="업데이트 확인 중…"
        elif up and up.result:text=up.result
        else:text="켤 때마다 자동으로 확인합니다"
        _ui_clip(self.datainfo,text+" · 데이터 "+src)
        self.upbtn.configure(state="disabled" if self.updater and (self.updater.work or self.updater.busy) else "normal")
    def data_changed(self):
        """New equipment data from GitHub: refill the list and judge this PC again."""
        self.fill_catalog()
        self.show_versions()
        if self.info and not self.work:self.scan()
        else:self.setmode(self.mode)
    def fill_catalog(self):
        t=self.tables[3][1]
        t.delete(*t.get_children())
        for i,m in enumerate(_DI_MODELS):
            spec=" · ".join(x for x in (m["cpu_label"],m["screen"],"/".join(m["touch"]),m["os"] if m["os"]!="Windows" else "") if x)
            t.insert("","end",iid=str(i),values=(m["maker"],m["kind"],m["name"],spec or "-",_di_ident(m)),tags=("zebra",) if i%2 else ())
    # ---------- view ----------
    def setmode(self,index):
        self.mode=index
        for i,(b,line) in enumerate(self.tabs):
            b.configure(fg=_DS_ACC if i==index else _DS_NOTE)
            line.configure(bg=_DS_ACC if i==index else _UI_BG)
        for i,(frame,tree) in enumerate(self.tables):
            if i==index:frame.grid()
            else:frame.grid_remove()
        tree=self.tables[index][1]
        n=len(tree.get_children())
        if index==5 and self.info:
            n=len(self.disks)
            bad=sum(1 for d in self.disks if d["state"]==2)
            warn=sum(1 for d in self.disks if d["state"]==1)
            self.count.configure(text="하드디스크 %d개"%n+(" · 위험 %d"%bad if bad else "")+(" · 주의 %d"%warn if warn else ""))
        elif index==4 and self.info:
            dev,bad,warn=_ub_counts(self.usb)
            coms=len(_ub_coms(self.usb))
            self.count.configure(text="USB %d개 · COM %d개"%(dev,coms)+(" · 문제 %d"%bad if bad else "")+(" · 확인 %d"%warn if warn else ""))
        else:self.count.configure(text=("등록 %d종"%n) if index==3 else ("%d개"%n if self.info else ""))
        empty={0:"등록된 장비와 일치하는 항목이 없습니다." if self.info else "검색 중…",
               1:"검색 중…",5:"하드디스크를 찾지 못했습니다." if self.info else "검색 중…",4:"연결된 USB 장치와 COM 포트를 찾지 못했습니다." if self.info else "검색 중…",2:"등록된 터치 IC를 찾지 못했습니다.\n목록에 없어도 전체 화면 테스트는 할 수 있습니다." if self.info else "검색 중…"}.get(index)
        if n or not empty:self.empty.place_forget()
        else:
            self.empty.configure(text=empty)
            self.empty.place(relx=.5,rely=.55,anchor="center")
            self.empty.lift()
        self.selected()
    def record(self):
        sel=self.tree.selection()
        if sel and int(sel[0])<len(self.rows):return self.rows[int(sel[0])]
    def selected(self):
        tree=self.tables[self.mode][1]
        sel=tree.selection()
        text="목록 출처: 아임유·빅솔론 홈페이지와 아임유 드라이버 목록. 본체 정보에 모델명이 없으면 후보로만 표시합니다."
        show=self.mode==5 and bool(self.info) and self.disk_missing() and not _cl_is_admin()
        if show and not self.adminbtn.winfo_ismapped():self.adminbtn.pack(side="right",padx=(0,8),before=self.count)
        elif not show and self.adminbtn.winfo_ismapped():self.adminbtn.pack_forget()
        if self.mode==5:
            d=self.disk_pick()
            if not d:text="하드디스크 상태는 읽기만 합니다. 하드디스크에 아무것도 쓰지 않습니다."
            else:text=_hd_why(d)+" · 더블클릭하면 S.M.A.R.T. 전체 값"
        elif self.mode==4:
            r,f=self.usb_pick()
            if not r:text="USB 장치와 COM 포트입니다. 정상·드라이버 없음·오류 코드는 장치 관리자와 같은 기준이고, 설정은 바꾸지 않습니다."
            else:
                item=f or r
                d=item["driver"]
                bits=[item["why"] if item["level"] else ""]
                if not f and r.get("onboard"):bits.append(r["com"]+" · "+r.get("where","본체")+" COM 포트(USB 아님)")
                elif not f:bits+=[r["com"] and r["com"]+" 사용",r["vendor"] and "제조사 "+r["vendor"],r["location"] and "위치 "+r["location"]]
                if d:bits.append(" · ".join(x for x in (d["inf"],f and f["service"] and "("+f["service"]+")") if x))
                bits.append("더블클릭하면 자세히")
                text=" · ".join(x for x in bits if x)
        elif self.mode==2:
            r=self.record()
            text=("권장 프로그램: "+r["utility"]) if r else "전체 화면에서 짧게 누르면 원, 움직이면 선이 남습니다.  R 초기화  F2 메뉴 이동  Esc 종료"
        elif sel and self.mode in (0,3):
            i=int(sel[0])
            m=(self.results[i]["model"] if self.mode==0 and i<len(self.results) else _DI_MODELS[i] if self.mode==3 else None)
            why="근거 "+"; ".join(self.results[i]["reasons"]) if self.mode==0 and i<len(self.results) else ""
            src=_di_source(m["source"]) if m else ""
            if m:text=" · ".join(x for x in (why,m["note"],m["printer"] and "프린터 "+m["printer"],src and "출처 "+src,self.mode==3 and "더블클릭하면 자세히") if x)
        _ui_clip(self.note,text)
    def copy(self):
        if not self.info:
            self.why.configure(text="아직 PC 정보를 읽지 못했습니다. 다시 검색을 눌러 주세요.")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(_di_report(self.info,self.results))
        self.why.configure(text="PC 정보를 복사했습니다. 메신저에 붙여 보내 주시면 장비 목록에 실측값을 추가할 수 있습니다.")
    def start(self):
        if self.full and not self.full.closed:self.full.window.lift()
        else:self.full=_TP_Fullscreen(self.root)
