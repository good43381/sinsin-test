# Shared native widgets for all four tabs. No extra dependencies in the exe.
_UI_BG="#F2F5F7"
_UI_WHITE="#FFFFFF"
_UI_SOFT="#E9F1F2"
_UI_MINT="#DBF2EB"
_UI_WARN="#A73932"
_UI_FONT="맑은 고딕" if _ds_os.name=="nt" else "Noto Sans CJK KR"
_UI_SHORT=False

def _ui_font(size=14,bold=False):
    return (_UI_FONT,-size,"bold" if bold else "normal")

def _ui_frame(parent,color=None,**kw):
    return _ds_tk.Frame(parent,bg=color or parent.cget("bg"),bd=0,highlightthickness=0,**kw)

def _ui_card(parent,pad=14):
    return _ds_tk.Frame(parent,bg=_UI_WHITE,bd=0,highlightthickness=1,highlightbackground=_DS_RULE,
                        padx=pad if not _UI_SHORT else min(pad,9),pady=pad if not _UI_SHORT else min(pad,8))

def _ui_label(parent,text="",size=14,bold=False,fg=_DS_INK,**kw):
    opt=dict(bg=kw["bg"] if "bg" in kw else parent.cget("bg"),fg=fg,bd=0,anchor="w",justify="left",padx=0,pady=0,font=_ui_font(size,bold))
    opt.update(kw)
    return _ds_tk.Label(parent,text=text,**opt)

_UI_OFF="#DFE6EA"          # v14: a filled button that cannot be pressed now is grey, not a paler green or navy
class _UIButton(_ds_tk.Button):
    """A Tk button whose filled colour goes grey while it is disabled (whoever sets the state)."""
    fill=None
    words={}                    # {text the program behind sets: text to show}
    def configure(self,cnf=None,**kw):
        if kw.get("text") in self.words:kw["text"]=self.words[kw["text"]]
        state=kw.get("state",cnf.get("state") if isinstance(cnf,dict) else None)
        if self.fill and state is not None:kw.setdefault("bg",_UI_OFF if str(state)=="disabled" else self.fill)
        return super().configure(cnf,**kw)
    config=configure

def _ui_button(parent,text,callback,kind="soft",size=14,**kw):
    bg,fg,hover={"primary":(_DS_ACC,"#FFFFFF","#0A524E"),
        "navy":(_DS_INK,"#FFFFFF","#233F57"),
        "soft":("#E9EFF3",_DS_FG,"#DCE6EC"),
        "plain":(parent.cget("bg"),_DS_ACC,"#E3EFED"),
        "stop":("#BA473E","#FFFFFF","#A53E36"),
        "danger":("#FBEBE9",_UI_WARN,"#F5D8D5")}[kind]          # v14: a deleting action beside everyday ones
    opts=dict(bg=bg,fg=fg,activeforeground=fg,activebackground=hover,disabledforeground="#92A1AC",
        highlightbackground=bg,highlightcolor="#57ACA5",highlightthickness=0,bd=0,
        relief="flat",overrelief="flat",cursor="hand2",padx=13,pady=5 if _UI_SHORT else 8,
        font=_ui_font(size,True),command=callback,text=text,takefocus=True)
    opts.update(kw)
    obj=_UIButton(parent,**opts)
    if kind in ("primary","navy","stop"):obj.fill=opts["bg"]
    obj.bind("<Return>",lambda ev:obj.invoke())
    return obj

def _ui_style(root):
    style=_ds_ttk.Style(root)
    if "clam" in style.theme_names():style.theme_use("clam")
    style.configure("SS.Treeview",background="white",fieldbackground="white",foreground=_DS_INK,
        font=_ui_font(13),rowheight=29 if _UI_SHORT else 34,borderwidth=0,relief="flat",lightcolor="white",darkcolor="white")
    try:style.layout("SS.Treeview",[("Treeview.treearea",{"sticky":"nswe"})])          # v14: no black frame
    except _ds_tk.TclError:pass
    # v14: the wheel over a closed list box changed its value (and so a printer setting) while the page was scrolled
    for seq in ("<MouseWheel>","<Shift-MouseWheel>","<Button-4>","<Button-5>"):
        try:root.unbind_class("TCombobox",seq)
        except _ds_tk.TclError:pass
    style.map("SS.Treeview",background=[("selected","#DBF1EA")],foreground=[("selected","#0C504C")])
    style.configure("SS.Treeview.Heading",font=_ui_font(13,True),background="#EEF3F6",foreground=_DS_NOTE,
        padding=(6,4),borderwidth=0,relief="flat",lightcolor="#EEF3F6",darkcolor="#EEF3F6")
    style.map("SS.Treeview.Heading",background=[("active","#E6EFF3")])
    style.configure("SS.TEntry",fieldbackground="white",foreground=_DS_INK,padding=(7,6),bordercolor="#C7D3DB",
        lightcolor="white",darkcolor="white",insertcolor=_DS_INK)
    style.configure("SS.TCombobox",fieldbackground="white",background="#F1F5F7",foreground=_DS_INK,
        bordercolor="#C7D3DB",arrowcolor=_DS_INK,arrowsize=14,padding=(6,5))
    style.map("SS.TCombobox",fieldbackground=[("readonly","white"),("disabled","#E5EBED")],
        foreground=[("disabled","#91A0A9"),("readonly",_DS_INK)],selectforeground=[("readonly",_DS_INK)],
        selectbackground=[("readonly","white")])
    style.configure("SS.Vertical.TScrollbar",troughcolor="#F0F4F7",bordercolor="#F0F4F7",
                    background="#C7D4DB",arrowcolor="#516573",arrowsize=13)
    style.configure("SSSmall.TCombobox",fieldbackground="#E4F2EF",background="#E4F2EF",foreground=_DS_ACC,
        bordercolor="#E4F2EF",lightcolor="#E4F2EF",darkcolor="#E4F2EF",arrowcolor=_DS_ACC,arrowsize=11,padding=(2,0))
    style.map("SSSmall.TCombobox",fieldbackground=[("readonly","#E4F2EF"),("disabled","#EEF2F4")],
        foreground=[("disabled","#9AA8B1"),("readonly",_DS_ACC)],selectforeground=[("readonly",_DS_ACC)],
        selectbackground=[("readonly","#E4F2EF")])
    # v14 (user's request): 프린터 세팅's list bar has no arrow buttons, so it has no empty space at its top and bottom
    style.configure("SSBare.Vertical.TScrollbar",troughcolor="#F0F4F7",bordercolor="#F0F4F7",background="#C7D4DB",
                    lightcolor="#C7D4DB",darkcolor="#C7D4DB",gripcount=0,arrowsize=10)
    try:style.layout("SSBare.Vertical.TScrollbar",[("Vertical.Scrollbar.trough",{"sticky":"ns","children":[
                    ("Vertical.Scrollbar.thumb",{"expand":"1","sticky":"nswe"})]})])
    except _ds_tk.TclError:pass
    root.option_add("*TCombobox*Listbox.font",_ui_font(15))
    return style

def _ui_page(parent,heading):
    page=_ui_frame(parent,_UI_BG)
    page.columnconfigure(0,weight=1)
    title=_ui_frame(page)
    title.grid(row=0,column=0,sticky="ew",pady=(0,8 if _UI_SHORT else 14))
    _ui_label(title,heading,20 if _UI_SHORT else 23,True).pack(side="left")
    return page,title

def _ui_combo(parent,values,**kw):
    return _ds_ttk.Combobox(parent,values=tuple(values),font=_ui_font(14),style="SS.TCombobox",
                            state="readonly",**kw)

def _ui_autobar(bar,show,hide):
    """v14: a scroll command for a text box or table that shows its bar only while there is something to scroll."""
    def moved(a,b):
        bar.set(a,b)
        (hide if float(a)<=0 and float(b)>=1 else show)()
    return moved

def _ui_table(parent,cols,tree=False):
    panel=_ui_frame(parent,"white")
    panel.columnconfigure(0,weight=1)
    panel.rowconfigure(0,weight=1)
    table=_ds_ttk.Treeview(panel,columns=[name for name,*_ in cols if name!="#0"],
                show="tree headings" if tree else "headings",height=2,style="SS.Treeview",selectmode="browse")
    for key,name,w,expand,align in cols:
        table.heading(key,text=name,anchor=align)
        table.column(key,width=w,minwidth=35,stretch=expand,anchor=align)
    sb=_ds_ttk.Scrollbar(panel,orient="vertical",command=table.yview,style="SS.Vertical.TScrollbar")
    table.configure(yscrollcommand=_ui_autobar(sb,sb.grid,sb.grid_remove))
    table.tag_configure("zebra",background="#F7F9FA")
    table.grid(row=0,column=0,sticky="nsew")
    sb.grid(row=0,column=1,sticky="ns");sb.grid_remove()
    return panel,table

def _ui_fit(widget,value,font,pixels,middle=False):
    text=_ds_display(value)
    if pixels<=5:return ""
    def width(t):return int(widget.tk.call("font","measure",font,t))
    if width(text)<=pixels:return text
    if width("…")>pixels:return ""
    a,b=0,len(text)-1
    def cut(n):
        if middle and n>=4:return text[:n//3]+"…"+text[-(n-n//3):]
        return text[:n]+"…"
    while a<b:
        mid=(a+b+1)//2
        if width(cut(mid))<=pixels:a=mid
        else:b=mid-1
    return cut(a)

def _ui_clip(label,value):
    label._whole=_ds_display(value)
    if not getattr(label,"_fitted",False):
        label._fitted=True
        label.bind("<Configure>",lambda e:_ui_clip(label,label._whole))
    label.configure(text=_ui_fit(label,label._whole,label.cget("font"),label.winfo_width()-4,True))

def _ui_icon(parent,color,kind):
    im=_ds_tk.PhotoImage(master=parent,width=16,height=16)
    if kind=="folder":
        im.put(color,to=(1,3,8,6))
        im.put(color,to=(1,5,15,14))
        im.put("#FFFFFF",to=(2,6,14,7))
    else:
        im.put(color,to=(3,1,13,15))
        im.put("#FFFFFF",to=(5,6,11,7))
        im.put("#FFFFFF",to=(5,9,10,10))
    return im
