# v14 (user's request "TS400 B 랑 W 따로따로 프린터세팅에 넣어주고 ... 와이파이세팅하는거랑 블루투스 세팅하는거"):
# Bluetooth (SLK-TS400B) and Wi-Fi (SLK-TS400W) settings, the commands MemorySaver 3.05 (SEWOO, native MFC) sends.
# Read from the program (not run):
#   Bluetooth (CBluetoothSet): ESC 'b' 't' n code [data], n = 1 + len(data)
#     read  0x80 device name, 0x0E address, 0x56 discoverable (answer holds "on"), 0x38 BLE name
#     write 0x81 + name (<= 18), 0x90 + PIN (<= 10), 0x05 discoverable on / 0x06 off,
#           02 0C 01/00 iOS auto connection on/off, 02 9A 'Y'/'N'/'P' pairing numeric / simple / PIN code,
#           02 65 'Y'/'N' BLE on/off, 0x39 + BLE name (<= 18)
#   Wi-Fi embedded module (CWiFiConfigDlg): one fixed 1013-byte text block
#     read  ESC '[' 02 "11111" CR LF + 1013 spaces + CR LF 03; answer 02 xxxxx CR LF block CR LF 03
#     write ESC '[' 02 "00000" CR LF + block + CR LF 03 (the printer restarts its module, about 20 s)
#     module ESC '[' 'M' 01 -> answer names the module maker (Sollae 1, QUATECH 2, INC 3, other 4)
#     factory reset ESC '[' 'D' 'S'
#     block: 2 MAC(12) · 0x0E SSID(34, CR LF after it) · 0x30 DHCP '0'/'1' · 0x31 IP · 0x39 netmask · 0x41 gateway ·
#            0x49 DNS (each 8 hex digits) · 0x51 mode '0' ad-hoc '1' infrastructure '2' SoftAP · 0x52 channel (2 digits) ·
#            0x54 encryption '0' none '1' WEP64 '2' WEP128 '3' WPA '4' 802.1x · 0x55 WEP auth · 0x56 key id ·
#            0xBF WPA auth · 0xC0 WPA encryption · 0xC1 WPA key (64, zero filled, write-only) · 0x101 TCP port (4 hex digits)
#     WPA auth/encryption as the tool writes them: module 3 infrastructure '5' '2' (automatic), SoftAP '3' '2' (AUTO, AUTO);
#     module 2 '2' '2' (WPA2-PSK, AES). Other modules: the values already in the printer are kept.
_SW_BT=b"\x1bbt"
_SW_WIFI_LEN=1013

def _sw_bt(code,data=b""):
    data=bytes(data)
    return _SW_BT+bytes((len(data)+1,code))+data

def _sw_bt_flag(code,value):
    return _SW_BT+bytes((2,code))+bytes((value,))

_SW_BT_READ=(("name",0x80),("addr",0x0E),("disc",0x56),("ble",0x38))
_SW_PAIRING=(("Simple Pairing (기본)",b"N"),("Numeric Comparison",b"Y"),("핀코드",b"P"))

def _sw_text(raw):
    raw=bytes(raw).replace(b"\x00",b"").strip(b"\r\n\x03\x02 ")
    for enc in ("ascii","cp949"):
        try:return raw.decode(enc).strip()
        except UnicodeDecodeError:pass
    return raw.decode("latin-1").strip()

def _sw_ask(dev,cmd,wait=2.0,quiet=0.3,end=None,limit=4096):
    """Send cmd and collect the answer: up to wait seconds for the first byte, then until quiet seconds pass
    with nothing new (or end is seen)."""
    dev.reset_input_buffer()
    dev.write(cmd);dev.flush()
    got=b"";start=_pi_time.monotonic();last=None
    while len(got)<limit:
        part=dev.read(256)
        now=_pi_time.monotonic()
        if part:
            got+=part;last=now
            if end and got.endswith(end):break
        elif last is None:
            if now-start>wait:break
        elif now-last>quiet:break
    return got

def _sw_bt_read(port,baud,usb=None,ask=None):
    ask=ask or _sw_ask
    out={}
    with _pi_open(port,baud,8,usb) as dev:
        for key,code in _SW_BT_READ:
            out[key]=_sw_text(ask(dev,_sw_bt(code)))
            _pi_time.sleep(0.1)
    disc=out.get("disc","").lower()
    out["disc_on"]=("on" in disc) if disc else None
    return out

def _sw_bt_check(name="",pin="",ble=""):
    """None when fine, else the reason in Korean."""
    for label,v,n in (("블루투스 이름",name,18),("BLE 이름",ble,18)):
        if len(v)>n:return "%s은(는) %d자까지 됩니다."%(label,n)
        if v and not all(32<=ord(c)<127 for c in v):return "%s은(는) 영문·숫자·기호만 됩니다."%label
    if pin and (len(pin)>10 or not pin.isdigit()):return "핀코드는 숫자 10자리까지 됩니다."
    return None

# ---------- Wi-Fi ----------
def _sw_frame(head,block):
    return b"\x1b[\x02"+head+b"\r\n"+bytes(block)+b"\r\n\x03"

def _sw_wifi_request():
    return _sw_frame(b"11111",b" "*_SW_WIFI_LEN)

def _sw_wifi_answer(raw):
    """The 1013-byte block from the printer's answer, or ValueError."""
    raw=bytes(raw)
    i=raw.find(b"\x02")
    if i<0 or len(raw)<i+8+_SW_WIFI_LEN or raw[i+6:i+8]!=b"\r\n":
        raise ValueError("Wi-Fi 정보를 읽지 못했습니다. Wi-Fi 모델(TS400W)인지, COM 연결과 속도가 맞는지 확인해 주세요.")
    return raw[i+8:i+8+_SW_WIFI_LEN]

def _sw_ip(field):
    t=field.decode("ascii","replace").strip()
    try:return ".".join(str(int(t[k:k+2],16)) for k in range(0,8,2)) if len(t)>=8 else ""
    except ValueError:return ""

def _sw_ip_field(text):
    parts=text.strip().split(".")
    if len(parts)!=4 or not all(p.isdigit() and 0<=int(p)<=255 for p in parts):raise ValueError("IP 형식이 아닙니다: "+text)
    return ("%02X%02X%02X%02X"%tuple(int(p) for p in parts)).encode("ascii")

_SW_MODES={"0":"Ad-hoc","1":"Infrastructure (공유기 연결)","2":"SoftAP (프린터가 AP)"}
_SW_ENCS={"0":"없음","1":"WEP64","2":"WEP128","3":"WPA/WPA2","4":"802.1x"}

def _sw_wifi_parse(block):
    b=bytes(block)
    def ch(o):return chr(b[o]) if 32<=b[o]<127 else ""
    ssid=b[0x0E:0x30].split(b"\r")[0].rstrip(b" \x00")
    try:port=int(b[0x101:0x105].decode("ascii"),16)
    except ValueError:port=None
    try:channel=int(b[0x52:0x54].decode("ascii"))
    except ValueError:channel=None
    return dict(mac=b[2:14].decode("ascii","replace").strip(),ssid=ssid.decode("utf-8","replace"),
                dhcp=ch(0x30)=="1",ip=_sw_ip(b[0x31:0x39]),mask=_sw_ip(b[0x39:0x41]),gateway=_sw_ip(b[0x41:0x49]),
                dns=_sw_ip(b[0x49:0x51]),mode=ch(0x51),channel=channel,enc=ch(0x54),wpa=(ch(0xBF),ch(0xC0)),port=port)

def _sw_module_type(answer):
    t=bytes(answer).upper()
    if b"SOLLAE" in t:return 1
    if b"QUATECH" in t:return 2
    if b"INC" in t:return 3
    return 4 if t.strip() else 0

def _sw_wifi_build(block,module,ssid=None,mode=None,enc=None,key=None,dhcp=None,ip=None,mask=None,gateway=None,dns=None,port=None):
    """The block to write: what was read, with the given fields changed. ValueError for a bad value."""
    b=bytearray(block)
    if len(b)!=_SW_WIFI_LEN:raise ValueError("Wi-Fi 정보를 먼저 읽어 주세요.")
    if ssid is not None:
        s=ssid.encode("utf-8")
        if not s or len(s)>32:raise ValueError("SSID는 1~32자여야 합니다.")
        b[0x0E:0x30]=b" "*0x22
        b[0x0E:0x0E+len(s)]=s;b[0x0E+len(s):0x10+len(s)]=b"\r\n"
    if dhcp is not None:b[0x30]=ord("1" if dhcp else "0")
    for off,v in ((0x31,ip),(0x39,mask),(0x41,gateway),(0x49,dns)):
        if v is not None:b[off:off+8]=_sw_ip_field(v)
    m=mode if mode is not None else chr(b[0x51])
    if mode is not None:
        if mode not in ("1","2"):raise ValueError("Wi-Fi 모드는 Infrastructure나 SoftAP만 고를 수 있습니다.")
        if mode=="2" and module!=3:raise ValueError("이 Wi-Fi 모듈은 SoftAP 설정을 지원하지 않습니다.")
        b[0x51]=ord(mode)
    if enc is not None:
        if enc not in ("0","3"):raise ValueError("보안은 '없음'이나 'WPA/WPA2'만 고를 수 있습니다.")
        was=chr(b[0x54])
        if enc=="3":
            if not key or not 8<=len(key)<=64:raise ValueError("WPA 비밀번호는 8~63자(또는 16진수 64자)입니다.")
            if module==3:b[0xBF:0xC1]=b"52" if m=="1" else b"32"
            elif module==2:b[0xBF:0xC1]=b"22"
            elif was!="3":raise ValueError("이 Wi-Fi 모듈은 보안 방식을 여기서 바꿀 수 없습니다(지금 설정된 WPA만 비밀번호를 바꿀 수 있음).")
        b[0x54]=ord(enc)
    if key is not None and key!="":
        k=key.encode("utf-8")
        if len(k)>64:raise ValueError("WPA 비밀번호가 너무 깁니다.")
        b[0xC1:0x101]=k+bytes(64-len(k))
    if port is not None:
        if not 1<=int(port)<=65535:raise ValueError("TCP 포트는 1~65535입니다.")
        b[0x101:0x105]=("%04X"%int(port)).encode("ascii")
    return bytes(b)

def _sw_wifi_read(port,baud,usb=None,ask=None):
    ask=ask or _sw_ask
    with _pi_open(port,baud,1100,usb) as dev:
        module=_sw_module_type(ask(dev,b"\x1b[M\x01",2.0,0.4))
        _pi_time.sleep(0.2)
        raw=ask(dev,_sw_wifi_request(),6.0,1.0,end=b"\r\n\x03")
    block=_sw_wifi_answer(raw)
    return module,block

def _sw_wifi_write(port,baud,block,usb=None):
    with _pi_open(port,baud,1100,usb) as dev:
        data=_sw_frame(b"00000",block)
        if dev.write(data)!=len(data):raise OSError("일부 데이터만 전송되었습니다.")
        dev.flush()
    return True

# v14 (user's request "PR200도 블루투스 와이파이 되는장비라서 기능추가해줘"): BST PR-200 Bluetooth / Wi-Fi option.
# The PR-200 manual names the option (Bluetooth 5.0+BLE or Wi-Fi 802.11a/b/g/n) but gives no commands, and PR200 Selftest
# v0.91 has no wireless page. The commands are the ones PrinterTest V5.2C (Zywell, native MFC, read only, not run) sends;
# the PR-200 shares that 1F 1B 1F command family (its self test 1F 1B 1F 67 is in both tools).
#   Bluetooth (Bluetooth Setting, button 'Setting'): 1F 1B 1F 'bts' CR LF, then "AT+NAME<name>" CR LF, "AT+PIN<pin>" CR LF CR LF,
#     the optional "BT USER COMMAND" line + CR LF, then 00 00. Nothing is sent when no line is filled in.
#   Network (Net Setting): 1F 1B 1F 22 + 4 IP bytes · B0 + netmask · B1 + gateway · B2 + IP netmask gateway (12) ·
#     Wi-Fi B3 + security index + SSID 00 + key 00 · 'Setting All' B4 + IP netmask gateway + security + SSID 00 + key 00.
#   Security index, in the tool's list order (no sort): 0 NULL 1 WEP64 2 WEP128 3 WPA_AES_PSK 4 WPA_TKIP_PSK 5 WPA_TKIP_AES_PSK
#     6 WPA2_AES_PSK (the tool's default) 7 WPA2_TKIP 8 WPA2_TKIP_AES_PSK 9 WPA_WPA2_MixedMode. Text goes in the PC's ANSI code page.
#   The tool reads nothing back for these, so they are write only.
_PR_NET=b"\x1f\x1b\x1f"
_PR_ENCS=("NULL (보안 없음)","WEP64","WEP128","WPA_AES_PSK","WPA_TKIP_PSK","WPA_TKIP_AES_PSK","WPA2_AES_PSK",
          "WPA2_TKIP","WPA2_TKIP_AES_PSK","WPA_WPA2_MixedMode")
_PR_ENC_DEFAULT=6

def _pr_text(text,what,limit):
    try:raw=text.encode("cp949")
    except UnicodeEncodeError:raise ValueError("%s에 쓸 수 없는 글자가 있습니다."%what)
    if b"\x00" in raw or b"\r" in raw or b"\n" in raw:raise ValueError("%s에 줄바꿈은 넣을 수 없습니다."%what)
    if len(raw)>limit:raise ValueError("%s은(는) %d바이트까지입니다."%(what,limit))
    return raw

def _pr_bt(name="",pin="",user=""):
    """Bluetooth Setting's one command; only the lines that are filled in."""
    body=b""
    if name:body+=b"AT+NAME"+_pr_text(name,"블루투스 이름",20)+b"\r\n"
    if pin:
        if not (pin.isdigit() and len(pin)<=8):raise ValueError("핀코드는 숫자 8자리까지 넣어 주세요.")
        body+=b"AT+PIN"+pin.encode("ascii")+b"\r\n\r\n"
    if user:body+=_pr_text(user,"사용자 명령",200)+b"\r\n"
    if not body:raise ValueError("이름·핀코드·사용자 명령 가운데 하나는 넣어 주세요.")
    return _PR_NET+b"bts\r\n"+body+b"\x00\x00"

def _pr_ip4(text,what="IP"):
    parts=text.strip().split(".")
    if len(parts)!=4 or not all(p.isdigit() and 0<=int(p)<=255 for p in parts):raise ValueError("%s 형식이 아닙니다: %s"%(what,text))
    return bytes(int(p) for p in parts)

def _pr_ip(kind,text):
    code={"ip":0x22,"mask":0xB0,"gateway":0xB1}[kind]
    return _PR_NET+bytes((code,))+_pr_ip4(text,{"ip":"IP","mask":"서브넷 마스크","gateway":"게이트웨이"}[kind])

def _pr_ip3(ip,mask,gateway):
    return _PR_NET+b"\xb2"+_pr_ip4(ip)+_pr_ip4(mask,"서브넷 마스크")+_pr_ip4(gateway,"게이트웨이")

def _pr_wifi_body(enc,ssid,key):
    if not 0<=enc<len(_PR_ENCS):raise ValueError("보안 방식을 골라 주세요.")
    if not ssid:raise ValueError("SSID를 넣어 주세요.")
    s=_pr_text(ssid,"SSID",32);k=_pr_text(key,"Wi-Fi 비밀번호",64)
    if enc and not k:raise ValueError("보안 방식이 %s이면 비밀번호를 넣어 주세요."%_PR_ENCS[enc])
    return bytes((enc,))+s+b"\x00"+k+b"\x00"

def _pr_wifi(enc,ssid,key):
    return _PR_NET+b"\xb3"+_pr_wifi_body(enc,ssid,key)

def _pr_wifi_all(ip,mask,gateway,enc,ssid,key):
    return _pr_ip3(ip,mask,gateway)[:3]+b"\xb4"+_pr_ip3(ip,mask,gateway)[4:]+_pr_wifi_body(enc,ssid,key)

class _SWNetDialog:
    """블루투스 설정 (TS400B) / Wi-Fi 설정 (TS400W), from 프린터 세팅."""
    def __init__(self,owner,kind):
        self.owner=owner;self.kind=kind;self.block=None;self.module=0
        root=owner.root
        w=self.win=_ds_tk.Toplevel(root)
        w.title({"bt":"블루투스 설정 (SLK-TS400B)","wifi":"Wi-Fi 설정 (SLK-TS400W)"}.get(kind,"블루투스·Wi-Fi 설정 (BST PR-200)"))
        w.configure(bg=_UI_WHITE);w.transient(root);w.resizable(False,False)
        w.columnconfigure(1,weight=1);w.columnconfigure(3,weight=1)
        self.vars={}
        self.row=0
        self.head=_ui_label(w,"",12,False,_DS_NOTE,bg=_UI_WHITE,wraplength=420,justify="left")
        self.head.grid(row=0,column=0,columnspan=4,sticky="ew",padx=14,pady=(12,6));self.row=1
        if kind=="bt":self.build_bt()
        elif kind=="wifi":self.build_wifi()
        else:self.build_pr()
        self.msg=_ui_label(w,"",12,False,_DS_NOTE,bg=_UI_WHITE,wraplength=420,justify="left")
        self.msg.grid(row=self.row,column=0,columnspan=4,sticky="ew",padx=14,pady=(8,4));self.row+=1
        acts=_ui_frame(w,_UI_WHITE);acts.grid(row=self.row,column=0,columnspan=4,sticky="ew",padx=14,pady=(4,12))
        _ui_button(acts,"닫기",self.close,"plain",12,padx=10).pack(side="right")
        w.protocol("WM_DELETE_WINDOW",self.close)
        w.bind("<Escape>",lambda e:self.close())
        port,baud,usb=owner.conn.get()
        where=port if _pi_is_usb(port) else "%s · %s bps"%(port,baud)
        if kind=="pr":
            self.head.configure(text="연결: %s. 프린터가 값을 알려 주지 않아 보내기만 합니다. 블루투스 또는 Wi-Fi 옵션이 있는 PR-200에서만 바뀝니다."%where)
        else:
            self.head.configure(text="연결: %s. 읽기는 COM(또는 USB 가상 COM) 연결에서만 됩니다."%where)
    # ---------- layout helpers ----------
    def field(self,label,key,value="",width=22,show=None,col=0,advance=True,span=3):
        """An entry; col=2 puts it in the right half of the row (Wi-Fi addresses, two to a row)."""
        _ui_label(self.win,label,12,True,bg=_UI_WHITE).grid(row=self.row,column=col,sticky="w",padx=(14 if col==0 else 10,8),pady=0 if _UI_SHORT else 2)
        v=_ds_tk.StringVar(value=value);self.vars[key]=v
        e=_ds_ttk.Entry(self.win,textvariable=v,width=width,font=_ui_font(12 if _UI_SHORT else 13),style="SS.TEntry",show=show or "")
        e.grid(row=self.row,column=col+1,columnspan=1 if col or not advance else span,sticky="ew",pady=0 if _UI_SHORT else 2,padx=(0,14 if col else 0))
        if advance:self.row+=1
        return e
    def combo(self,label,key,values,button=None):
        _ui_label(self.win,label,12,True,bg=_UI_WHITE).grid(row=self.row,column=0,sticky="w",padx=(14,8),pady=2)
        v=_ds_tk.StringVar(value=values[0]);self.vars[key]=v
        c=_ui_combo(self.win,values,textvariable=v,width=20);c.grid(row=self.row,column=1,columnspan=2 if button else 3,sticky="ew",pady=0 if _UI_SHORT else 2)
        if button:
            _ui_button(self.win,button[0],button[1],"soft",11,padx=6,pady=1).grid(row=self.row,column=3,padx=(6,14),pady=2)
        self.row+=1
        return c
    def rowbutton(self,text,cmd,style="soft"):
        b=_ui_button(self.win,text,cmd,style,12,padx=8,pady=2)
        b.grid(row=self.row,column=0,columnspan=4,sticky="ew",padx=14,pady=(6,2));self.row+=1
        return b
    def say(self,text,warn=False):
        self.msg.configure(text=text,fg=_UI_WARN if warn else _DS_NOTE)
        self.owner.say(text,warn)
    # ---------- Bluetooth ----------
    def build_bt(self):
        self.rowbutton("블루투스 정보 읽기",self.bt_read)
        self.addr=_ui_label(self.win,"블루투스 주소: -",12,False,_DS_NOTE,bg=_UI_WHITE)
        self.addr.grid(row=self.row,column=0,columnspan=4,sticky="w",padx=14,pady=(4,2));self.row+=1
        self.field("블루투스 이름","name",span=2);self.mkbtn("이름 저장",self.bt_name)
        self.field("핀코드","pin",width=12,span=2);self.mkbtn("핀코드 저장",self.bt_pin)
        self.combo("검색 허용","disc",["켜기","끄기"],("저장",self.bt_disc))
        self.combo("iOS 자동 연결","ios",["켜기","끄기"],("저장",self.bt_ios))
        self.combo("페어링 방식","pair",[n for n,_ in _SW_PAIRING],("저장",self.bt_pair))
        self.combo("BLE","bleon",["켜기","끄기"],("저장",self.bt_bleon))
        self.field("BLE 이름","ble",span=2);self.mkbtn("BLE 이름 저장",self.bt_blename)
    def mkbtn(self,text,cmd):
        _ui_button(self.win,text,cmd,"soft",11,padx=6,pady=1).grid(row=self.row-1,column=3,padx=(6,14),pady=2)
    def send(self,what,label,payload,after=None):
        port,baud,usb=self.owner.conn.get()
        lines=["· %s"%label,"· 보내는 명령: "+_ps_hex(payload)]
        if not self.owner.confirm(what,lines):return
        def done(v):
            self.say("%s을(를) 보냈습니다. 블루투스 정보 읽기로 바뀌었는지 확인해 주세요."%what if self.kind=="bt" else what)
            if after:after()
        self.owner.run("%s을(를) 보내는 중입니다…"%what,lambda stop:_pi_send(port,baud,payload,usb,0.3),done)
    def bt_read(self):
        port,baud,usb=self.owner.conn.get()
        if _pi_is_usb(port):
            self.say("블루투스 정보 읽기는 COM 연결에서만 됩니다. 저장은 USB·드라이버로도 보낼 수 있습니다.",True);return
        def done(v):
            if not any(v.get(k) for k in ("name","addr","disc","ble")):
                self.say("프린터가 답하지 않았습니다. 블루투스 모델(TS400B)인지, 포트·속도를 확인해 주세요.",True);return
            self.vars["name"].set(v.get("name",""));self.vars["ble"].set(v.get("ble",""))
            self.addr.configure(text="블루투스 주소: "+(v.get("addr") or "-"))
            if v.get("disc_on") is not None:self.vars["disc"].set("켜기" if v["disc_on"] else "끄기")
            self.say("블루투스 정보를 읽었습니다. 핀코드는 프린터가 알려 주지 않아 비워 둡니다.")
        self.owner.run("블루투스 정보를 읽는 중입니다…",lambda stop:_sw_bt_read(port,baud,usb),done)
    def bt_name(self):
        v=self.vars["name"].get().strip();bad=_sw_bt_check(name=v) or (not v and "블루투스 이름을 넣어 주세요.")
        if bad:self.say(bad,True);return
        self.send("블루투스 이름","블루투스 이름 → "+v,_sw_bt(0x81,v.encode("ascii")))
    def bt_pin(self):
        v=self.vars["pin"].get().strip();bad=_sw_bt_check(pin=v) or (not v and "핀코드를 넣어 주세요.")
        if bad:self.say(bad,True);return
        self.send("블루투스 핀코드","핀코드 → "+v,_sw_bt(0x90,v.encode("ascii")))
    def bt_disc(self):
        on=self.vars["disc"].get()=="켜기"
        self.send("블루투스 검색 허용","검색 허용 → "+("켜기" if on else "끄기"),_sw_bt(0x05 if on else 0x06))
    def bt_ios(self):
        on=self.vars["ios"].get()=="켜기"
        self.send("iOS 자동 연결","iOS 자동 연결 → "+("켜기" if on else "끄기"),_sw_bt_flag(0x0C,1 if on else 0))
    def bt_pair(self):
        name=self.vars["pair"].get();code=dict(_SW_PAIRING).get(name,b"N")
        self.send("페어링 방식","페어링 방식 → "+name,_sw_bt_flag(0x9A,code[0]))
    def bt_bleon(self):
        on=self.vars["bleon"].get()=="켜기"
        self.send("BLE","BLE → "+("켜기" if on else "끄기"),_sw_bt_flag(0x65,ord("Y" if on else "N")))
    def bt_blename(self):
        v=self.vars["ble"].get().strip();bad=_sw_bt_check(ble=v) or (not v and "BLE 이름을 넣어 주세요.")
        if bad:self.say(bad,True);return
        self.send("BLE 이름","BLE 이름 → "+v,_sw_bt(0x39,v.encode("ascii")))
    # ---------- Wi-Fi ----------
    def build_wifi(self):
        self.rowbutton("Wi-Fi 정보 읽기",self.wifi_read)
        self.info=_ui_label(self.win,"먼저 Wi-Fi 정보를 읽어 주세요. 읽은 값에서 바꾼 항목만 저장합니다.",12,False,_DS_NOTE,bg=_UI_WHITE,
                            wraplength=420,justify="left")
        self.info.grid(row=self.row,column=0,columnspan=4,sticky="ew",padx=14,pady=(4,4));self.row+=1
        self.field("SSID","ssid")
        self.combo("Wi-Fi 모드","mode",[_SW_MODES["1"],_SW_MODES["2"]])
        self.combo("보안","enc",[_SW_ENCS["3"],_SW_ENCS["0"]])
        self.field("비밀번호","key",show="*")
        self.combo("IP 받기","dhcp",["자동 (DHCP)","직접 입력"])
        # two to a row, so the window fits an 800x600 screen
        self.field("IP 주소","ip",width=14,advance=False);self.field("서브넷","mask",width=14,col=2)
        self.field("게이트웨이","gateway",width=14,advance=False);self.field("DNS","dns",width=14,col=2)
        self.field("TCP 포트","port",width=8,advance=False);self.row+=1
        self.savebtn=self.rowbutton("Wi-Fi 설정 저장",self.wifi_save,"primary")
        # v14 (user's request "이 ip로연결버튼도 추가해줘"): use the IP that was read (or typed) as this window's connection
        acts=_ui_frame(self.win,_UI_WHITE);acts.grid(row=self.row,column=0,columnspan=4,sticky="ew",padx=14,pady=(6,2));self.row+=1
        acts.columnconfigure(0,weight=1,uniform="wf");acts.columnconfigure(1,weight=1,uniform="wf")
        self.ipbtn=_ui_button(acts,"이 IP로 연결",self.wifi_connect,"soft",12,padx=8,pady=2)
        self.ipbtn.grid(row=0,column=0,sticky="ew",padx=(0,3));self.ipbtn.configure(state="disabled")
        _ui_button(acts,"Wi-Fi 공장 초기화",self.wifi_reset,"stop",12,padx=8,pady=2).grid(row=0,column=1,sticky="ew",padx=(3,0))
    def wifi_read(self):
        port,baud,usb=self.owner.conn.get()
        if _pi_is_usb(port):
            self.say("Wi-Fi 정보 읽기는 COM(또는 USB 가상 COM) 연결에서만 됩니다.",True);return
        def done(v):
            self.module,self.block=v
            d=_sw_wifi_parse(self.block)
            self.vars["ssid"].set(d["ssid"])
            self.vars["mode"].set(_SW_MODES.get(d["mode"],_SW_MODES["1"]) if d["mode"] in ("1","2") else _SW_MODES["1"])
            self.vars["enc"].set(_SW_ENCS["3"] if d["enc"]=="3" else _SW_ENCS["0"])
            self.vars["dhcp"].set("자동 (DHCP)" if d["dhcp"] else "직접 입력")
            for k in ("ip","mask","gateway","dns"):self.vars[k].set(d[k])
            self.vars["port"].set(str(d["port"] or 9100));self.vars["key"].set("")
            maker={1:"Sollae",2:"QUATECH",3:"INC"}.get(self.module,"알 수 없음")
            self.info.configure(text="MAC %s · 모듈 %s · 지금 모드 %s · 보안 %s · 채널 %s"%(d["mac"] or "-",maker,_SW_MODES.get(d["mode"],"?"),
                                                                      _SW_ENCS.get(d["enc"],"?"),d["channel"] or "-"))
            self.read_dhcp=bool(d["dhcp"]);self.read_mode=d["mode"]
            self.ipbtn.configure(state="normal")
            self.say("Wi-Fi 정보를 읽었습니다. 비밀번호는 프린터가 알려 주지 않아 비워 둡니다. '이 IP로 연결'로 바로 무선 연결할 수 있습니다.")
        self.owner.run("Wi-Fi 정보를 읽는 중입니다…",lambda stop:_sw_wifi_read(port,baud,usb),done)
    def wifi_connect(self):
        g=lambda k:self.vars[k].get().strip()
        try:
            port=int(g("port") or 9100)
            ip,port=_pi_ip_parse("%s:%d"%(g("ip"),port))
        except ValueError as ex:
            self.say(str(ex)+" IP 주소와 TCP 포트를 확인해 주세요.",True);return
        root=self.owner.root
        found=list(getattr(root,"found_printers",[]) or [])
        if (ip,port) not in found:found.insert(0,(ip,port))
        root.found_printers=found
        conn=self.owner.conn;conn.refresh()
        name=_pi_ip_name(ip,port)
        conn.port.set(name);conn.last_port=name;conn.changed()
        self.head.configure(text="연결: %s. 이제 무선으로 보냅니다. 읽기는 COM(또는 USB 가상 COM) 연결에서만 됩니다."%name)
        notes=[]
        if getattr(self,"read_dhcp",False) and g("dhcp").startswith("자동"):
            notes.append("IP를 자동(DHCP)으로 받는 설정이라 실제 IP가 다를 수 있습니다. 연결되지 않으면 셀프 테스트의 IP로 바꿔 주세요.")
        if getattr(self,"read_mode","")=="2" and g("mode")==_SW_MODES["2"]:
            notes.append("SoftAP 모드라 이 PC가 프린터 Wi-Fi(%s)에 연결되어 있어야 합니다."%(g("ssid") or "-"))
        self.say(" ".join(["포트를 '%s'(으)로 바꿨습니다."%name]+notes),bool(notes))
    def wifi_save(self):
        if self.block is None:self.say("먼저 'Wi-Fi 정보 읽기'를 눌러 주세요. 읽은 값에서 바꾼 항목만 저장합니다.",True);return
        g=lambda k:self.vars[k].get().strip()
        mode="2" if g("mode")==_SW_MODES["2"] else "1"
        enc="3" if g("enc")==_SW_ENCS["3"] else "0"
        dhcp=g("dhcp").startswith("자동")
        try:
            port=int(g("port")) if g("port") else None
            block=_sw_wifi_build(self.block,self.module,ssid=g("ssid"),mode=mode,enc=enc,key=self.vars["key"].get() if enc=="3" else None,
                                 dhcp=dhcp,ip=None if dhcp else g("ip"),mask=None if dhcp else g("mask"),
                                 gateway=None if dhcp else g("gateway"),dns=None if dhcp else g("dns"),port=port)
        except ValueError as ex:
            self.say(str(ex),True);return
        lines=["· SSID → "+g("ssid"),"· 모드 → "+g("mode"),"· 보안 → "+g("enc"),"· IP → "+("자동 (DHCP)" if dhcp else g("ip")),
               "· 저장하면 Wi-Fi 모듈이 다시 시작합니다(약 20초). 값이 틀리면 공유기에 연결되지 않을 수 있습니다."]
        if not self.owner.confirm("Wi-Fi 설정 저장",lines):return
        p,baud,usb=self.owner.conn.get()
        def done(v):
            self.block=block
            self.say("Wi-Fi 설정을 보냈습니다. 약 20초 뒤 'Wi-Fi 정보 읽기'로 확인하고, 셀프 테스트에서 IP를 확인해 주세요.")
        self.owner.run("Wi-Fi 설정을 보내는 중입니다…",lambda stop:_sw_wifi_write(p,baud,block,usb),done)
    def wifi_reset(self):
        lines=["· Wi-Fi 설정을 공장 값으로 되돌립니다: SoftAP, 보안 없음, SSID SW_XXXX, IP 192.168.100.1",
               "· 보내는 명령: "+_ps_hex(b"\x1b[DS")]
        if not self.owner.confirm("Wi-Fi 공장 초기화",lines):return
        p,baud,usb=self.owner.conn.get()
        self.owner.run("Wi-Fi 공장 초기화를 보내는 중입니다…",lambda stop:_pi_send(p,baud,b"\x1b[DS",usb,0.3),
                       lambda v:self.say("Wi-Fi 공장 초기화를 보냈습니다. 약 20초 뒤 다시 읽어 확인해 주세요."))
    # ---------- BST PR-200 ----------
    def section(self,text):
        _ui_label(self.win,text,13,True,bg=_UI_WHITE).grid(
            row=self.row,column=0,columnspan=4,sticky="w",padx=14,pady=(8 if self.row>1 else 2,2))
        self.row+=1
    def build_pr(self):
        self.section("블루투스")
        self.field("블루투스 이름","name","Printer001",span=3)
        self.field("핀코드","pin","",width=12,advance=False);self.field("사용자 명령","user",width=14,col=2)
        self.rowbutton("블루투스 설정 저장",self.pr_bt,"primary")
        self.section("Wi-Fi")
        self.field("SSID","ssid")
        self.field("비밀번호","key",show="*")
        self.combo("보안 방식","enc",list(_PR_ENCS))
        self.vars["enc"].set(_PR_ENCS[_PR_ENC_DEFAULT])
        self.rowbutton("Wi-Fi 설정 저장",self.pr_wifi,"primary")
        self.section("네트워크 IP")
        self.field("IP 주소","ip","192.168.123.100",width=14,advance=False);self.field("서브넷","mask","255.255.255.0",width=14,col=2)
        self.field("게이트웨이","gateway","192.168.123.1",width=14,advance=False);self.row+=1
        acts=_ui_frame(self.win,_UI_WHITE);acts.grid(row=self.row,column=0,columnspan=4,sticky="ew",padx=14,pady=(6,2));self.row+=1
        for i,(t,c) in enumerate((("IP만",lambda:self.pr_ip1("ip")),("서브넷만",lambda:self.pr_ip1("mask")),
                                   ("게이트웨이만",lambda:self.pr_ip1("gateway")),("셋 다 저장",self.pr_ip3))):
            acts.columnconfigure(i,weight=1,uniform="pr")
            _ui_button(acts,t,c,"soft",11,padx=4,pady=1).grid(row=0,column=i,sticky="ew",padx=(0 if i==0 else 4,0))
        self.rowbutton("IP와 Wi-Fi 모두 저장",self.pr_all)
    def pr_enc(self):
        v=self.vars["enc"].get()
        return _PR_ENCS.index(v) if v in _PR_ENCS else -1
    def pr_send(self,what,lines,payload,note):
        lines=list(lines)+["· 보내는 명령: "+_ps_hex(payload)]
        if not self.owner.confirm(what,lines):return
        port,baud,usb=self.owner.conn.get()
        self.owner.run("%s을(를) 보내는 중입니다…"%what,lambda stop:_pi_send(port,baud,payload,usb,0.3),
                       lambda v:self.say("%s을(를) 보냈습니다. %s"%(what,note)))
    def pr_bt(self):
        g=lambda k:self.vars[k].get().strip()
        try:payload=_pr_bt(g("name"),g("pin"),g("user"))
        except ValueError as ex:self.say(str(ex),True);return
        lines=[x for x in ("· 블루투스 이름 → "+g("name") if g("name") else "","· 핀코드 → "+g("pin") if g("pin") else "",
                           "· 사용자 명령 → "+g("user") if g("user") else "") if x]
        self.pr_send("블루투스 설정",lines,payload,"프린터를 껐다 켠 뒤 휴대폰·PC에서 새 이름으로 검색해 확인해 주세요.")
    def pr_wifi(self):
        g=lambda k:self.vars[k].get().strip()
        try:payload=_pr_wifi(self.pr_enc(),g("ssid"),self.vars["key"].get())
        except ValueError as ex:self.say(str(ex),True);return
        self.pr_send("Wi-Fi 설정",["· SSID → "+g("ssid"),"· 보안 방식 → "+g("enc")],payload,
                     "프린터를 껐다 켠 뒤 셀프 테스트로 Wi-Fi 연결과 IP를 확인해 주세요.")
    def pr_ip_note(self):
        port,_,_=self.owner.conn.get()
        return "지금 IP로 연결해 있으니 바꾼 뒤에는 새 IP로 다시 연결해야 합니다. " if _pi_is_ip(port) else ""
    def pr_ip1(self,kind):
        v=self.vars[kind].get().strip()
        try:payload=_pr_ip(kind,v)
        except ValueError as ex:self.say(str(ex),True);return
        name={"ip":"IP 주소","mask":"서브넷 마스크","gateway":"게이트웨이"}[kind]
        self.pr_send(name,["· %s → %s"%(name,v)],payload,self.pr_ip_note()+"셀프 테스트로 확인해 주세요.")
    def pr_ip3(self):
        g=lambda k:self.vars[k].get().strip()
        try:payload=_pr_ip3(g("ip"),g("mask"),g("gateway"))
        except ValueError as ex:self.say(str(ex),True);return
        self.pr_send("네트워크 IP",["· IP → "+g("ip"),"· 서브넷 → "+g("mask"),"· 게이트웨이 → "+g("gateway")],payload,
                     self.pr_ip_note()+"셀프 테스트로 확인해 주세요.")
    def pr_all(self):
        g=lambda k:self.vars[k].get().strip()
        try:payload=_pr_wifi_all(g("ip"),g("mask"),g("gateway"),self.pr_enc(),g("ssid"),self.vars["key"].get())
        except ValueError as ex:self.say(str(ex),True);return
        self.pr_send("IP와 Wi-Fi 설정",["· IP → "+g("ip"),"· 서브넷 → "+g("mask"),"· 게이트웨이 → "+g("gateway"),
                                       "· SSID → "+g("ssid"),"· 보안 방식 → "+g("enc")],payload,
                     self.pr_ip_note()+"프린터를 껐다 켠 뒤 셀프 테스트로 확인해 주세요.")
    def close(self):
        try:self.win.destroy()
        except _ds_tk.TclError:pass
