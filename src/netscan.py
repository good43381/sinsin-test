# v14 (user's request "연결된 ip대역에서 프린터 세팅된거있는지 확인이 가능할까?" → "넣어줘"):
# IP 프린터 찾기. For every IPv4 address of this PC (not 127.x, not 169.254.x) the /24 around it is tried on the
# receipt printer ports 9100, 5000 and 15000 (TCP connect only: nothing is sent, so nothing prints). Many short connects run at once.
# The model is not guessed: the list shows the address and port that answered.
import socket as _ns_socket
import threading as _ns_thr

_NS_PORTS=(9100,5000,15000)     # 06:01 user: "ip프린터찿을때 5000 이랑 15000 포트도 확인같이해줘"
_NS_TIMEOUT=0.35
_NS_WORKERS=128

def _ns_prefixes(ips):
    """'192.168.0' style /24 prefixes of this PC's addresses, in order, without duplicates; own addresses beside."""
    out=[];own=set()
    for row in ips:
        ip=row[1] if isinstance(row,(tuple,list)) else row
        parts=str(ip).split(".")
        if len(parts)!=4 or not all(p.isdigit() and 0<=int(p)<=255 for p in parts):continue
        if parts[0]=="127" or (parts[0]=="169" and parts[1]=="254"):continue
        own.add(".".join(str(int(p)) for p in parts))
        pre=".".join(str(int(p)) for p in parts[:3])
        if pre not in out:out.append(pre)
    return out,own

def _ns_open(ip,port,timeout=_NS_TIMEOUT):
    s=_ns_socket.socket(_ns_socket.AF_INET,_ns_socket.SOCK_STREAM)
    try:
        s.settimeout(timeout)
        return s.connect_ex((ip,port))==0
    except OSError:
        return False
    finally:
        try:s.close()
        except OSError:pass

def _ns_scan(prefixes,own=(),ports=_NS_PORTS,hosts=range(1,255),stop=None,progress=None,timeout=_NS_TIMEOUT,workers=_NS_WORKERS,probe=None):
    """[(ip, port)] that accepted a TCP connection, sorted by address. progress(done, total) is called from the workers."""
    probe=probe or _ns_open
    jobs=[("%s.%d"%(pre,h),p) for pre in prefixes for h in hosts for p in ports if "%s.%d"%(pre,h) not in own]
    total=len(jobs);found=[];lock=_ns_thr.Lock();state={"next":0,"done":0}
    def work():
        while True:
            if stop is not None and stop.is_set():return
            with lock:
                k=state["next"]
                if k>=total:return
                state["next"]=k+1
            ip,port=jobs[k]
            ok=probe(ip,port,timeout)
            with lock:
                if ok:found.append((ip,port))
                state["done"]+=1
                d=state["done"]
            if progress:
                try:progress(d,total)
                except Exception:pass
    threads=[_ns_thr.Thread(target=work,daemon=True) for _ in range(max(1,min(workers,total)))]
    for t in threads:t.start()
    for t in threads:t.join()
    return sorted(found,key=lambda f:(tuple(int(x) for x in f[0].split(".")),f[1]))

def _ns_label(ip,port):
    return "%s:%d"%(ip,port)

class _NSDialog:
    """The window that 'IP 프린터 찾기' opens: scans, lists what answered, and puts the chosen address in the IP field."""
    def __init__(self,root,pick):
        self.root=root;self.pick=pick;self.stop=_ns_thr.Event();self.found=[];self.job=None
        w=self.win=_ds_tk.Toplevel(root)
        w.title("IP 프린터 찾기");w.configure(bg=_UI_WHITE);w.transient(root)
        w.geometry("440x360");w.minsize(360,300)
        w.columnconfigure(0,weight=1);w.rowconfigure(2,weight=1)
        self.head=_ui_label(w,"",13,True,bg=_UI_WHITE,wraplength=400,justify="left")
        self.head.grid(row=0,column=0,sticky="ew",padx=14,pady=(12,4))
        _ui_label(w,"프린터 포트(9100 · 5000 · 15000)가 열린 장비를 포트와 함께 보여 줍니다. 아무것도 출력하지 않습니다. 모델 이름은 나오지 않습니다.",
                  11,False,_DS_NOTE,bg=_UI_WHITE,wraplength=400,justify="left").grid(row=1,column=0,sticky="ew",padx=14)
        self.list=_ds_tk.Listbox(w,font=_ui_font(14,True),activestyle="none",bd=1,relief="solid",highlightthickness=0,
                                 selectbackground=_DS_ACC,selectforeground="white")
        self.list.grid(row=2,column=0,sticky="nsew",padx=14,pady=8)
        self.list.bind("<Double-Button-1>",lambda e:self.use())
        acts=_ui_frame(w,_UI_WHITE);acts.grid(row=3,column=0,sticky="ew",padx=14,pady=(0,12))
        for i in range(3):acts.columnconfigure(i,weight=1,uniform="ns")
        self.usebtn=_ui_button(acts,"이 IP 사용",self.use,"primary",13,padx=4);self.usebtn.grid(row=0,column=0,sticky="ew",padx=(0,4))
        self.again=_ui_button(acts,"다시 찾기",self.start,"soft",13,padx=4);self.again.grid(row=0,column=1,sticky="ew",padx=4)
        _ui_button(acts,"닫기",self.close,"plain",13,padx=4).grid(row=0,column=2,sticky="ew",padx=(4,0))
        w.protocol("WM_DELETE_WINDOW",self.close)
        self.start()
    def start(self):
        if self.job and not self.job.done.is_set():return
        try:ips=_ni_ip_list()
        except Exception:ips=[]
        pres,own=_ns_prefixes(ips)
        self.list.delete(0,"end");self.found=[]
        if not pres:
            self.head.configure(text="이 PC에 연결된 네트워크(IP)가 없습니다. 랜선이나 Wi-Fi를 확인해 주세요.",fg=_UI_WARN)
            self.update_buttons();return
        self.where=", ".join(p+".1~254" for p in pres)
        self.count=[0,len(pres)*254*len(_NS_PORTS)]
        self.head.configure(text="%s 에서 찾는 중…"%self.where,fg=_DS_INK)
        self.stop=_ns_thr.Event()
        def prog(d,t):self.count=[d,t]
        self.job=_DSWork(lambda stop:_ns_scan(pres,own,stop=self.stop,progress=prog),self.stop)
        self.update_buttons()
        self.win.after(100,self.poll)
    def poll(self):
        if not self.win.winfo_exists():return
        if not self.job.done.is_set():
            d,t=self.count
            self.head.configure(text="%s 에서 찾는 중… %d%%"%(self.where,int(d*100/max(1,t))))
            self.win.after(150,self.poll);return
        if self.job.error:
            self.head.configure(text="찾지 못했습니다. "+self.job.error,fg=_UI_WARN)
        else:
            self.found=self.job.value or []
            for ip,port in self.found:self.list.insert("end","  "+_ns_label(ip,port))
            if self.found:
                self.list.selection_set(0)
                self.head.configure(text="%s 에서 %d대가 응답했습니다. 고른 뒤 '이 IP 사용'을 누르세요."%(self.where,len(self.found)),fg=_DS_ACC)
            else:
                self.head.configure(text="%s 에서 9100·5000·15000 포트가 열린 장비가 없습니다. 프린터 전원·랜선·IP 대역을 확인해 주세요."%self.where,fg=_UI_WARN)
        self.root.found_printers=list(self.found)
        self.update_buttons()
    def update_buttons(self):
        busy=bool(self.job) and not self.job.done.is_set()
        self.again.configure(state="disabled" if busy else "normal")
        self.usebtn.configure(state="normal" if (self.found and not busy) else "disabled")
    def use(self):
        sel=self.list.curselection()
        if not sel or not self.found:return
        ip,port=self.found[sel[0]]
        self.pick(ip,port)
        self.close()
    def close(self):
        self.stop.set()
        try:self.win.destroy()
        except Exception:pass
