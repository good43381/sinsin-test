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
#            0xBF WPA auth · 0xC0 WPA encryption · 0xC1 WPA key (64, zero filled; the module gives it back) · 0x101 TCP port (4 hex digits)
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
        if not part:_pi_time.sleep(0.01)                   # a closed network connection returns nothing at once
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
        raise ValueError("Wi-Fi 정보를 읽지 못했습니다(받은 데이터 %d바이트). Wi-Fi 모델(TS400W)인지, 연결이 맞는지 확인해 주세요."%len(raw))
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

def _sw_wifi_key(block):
    return bytes(block[0xC1:0x101]).split(b"\x00")[0].strip()

def _sw_wifi_diff(want,got):
    """Names of the values the printer did not take."""
    a,b=_sw_wifi_parse(want),_sw_wifi_parse(got)
    names=[("ssid","SSID"),("mode","모드"),("enc","보안"),("dhcp","IP 받기"),("port","TCP 포트")]
    if not a["dhcp"]:names+=[("ip","IP 주소"),("mask","서브넷"),("gateway","게이트웨이"),("dns","DNS")]
    out=[name for key,name in names if a[key]!=b[key]]
    if a["enc"]=="3" and _sw_wifi_key(got) and _sw_wifi_key(got)!=_sw_wifi_key(want):out.append("비밀번호")
    return out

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
            # v14: an empty field keeps the password the printer holds, as long as it is still the same network
            keep=not key and was=="3" and bool(_sw_wifi_key(block)) and bytes(b[0x0E:0x30]).split(b"\r")[0]==bytes(block[0x0E:0x30]).split(b"\r")[0] and b[0x51]==block[0x51]
            if not key and not keep and was=="3":raise ValueError("SSID나 모드를 바꿀 때는 비밀번호도 넣어 주세요.")
            if not keep and (not key or not 8<=len(key)<=64):raise ValueError("WPA 비밀번호는 8~63자(또는 16진수 64자)입니다.")
            if keep:pass
            elif module==3:b[0xBF:0xC1]=b"52" if m=="1" else b"32"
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

_SW_USB_HELP=" 계속 안 되면 프린터 세팅의 'USB 모드'를 가상 COM으로 바꿔 COM으로 읽어 주세요."
_SW_IP_HELP=" 무선으로는 답하지 않는 프린터일 수 있습니다. USB로 꽂고 포트에서 USB 프린터를 골라 읽어 주세요."
def _sw_can_read(port,ip=False):
    """The settings are read over USB or COM, never through a driver. ip=True (Wi-Fi, user's request "IP로도 읽게 해줘"):
    also tried over the network; whether a real TS400W answers there is not known."""
    return _pi_can_read(port) and (ip or not _pi_is_ip(port))

# v14 (user: "TS400 정보읽어오기는되는데 설정이안되는데"), measured on a real TS400W: the save is taken, the module restarts and its
# IP answers again after 18..22 s. Reading over USB before that gives 8 bytes, again and again, and TCP 9100 then stays closed.
# So nothing is asked for 30 s; then one read shows whether the values are in.
_SW_RESTART=30.0
def _sw_wifi_save(port,baud,block,usb=None,stop=None):
    """Write and read back: (block now in the printer or None, "" / reason its IP does not answer / None when not tried)."""
    _sw_wifi_write(port,baud,block,usb)
    if _pi_is_ip(port):return None,None                                  # that connection is gone with the restart
    if stop is not None:stop.wait(_SW_RESTART)
    try:got=_sw_wifi_read(port,baud,usb)[1]
    except (OSError,ValueError):return None,None
    v=_sw_wifi_parse(got)
    if v["mode"]!="1" or v["dhcp"] or not v["ip"]:return got,None
    return got,_ps_ip_check(v["ip"],v["port"] or 9100) or ""

def _sw_wifi_read(port,baud,usb=None,ask=None):
    ask=ask or _sw_ask
    with _pi_open(port,baud,1100,usb) as dev:
        module=_sw_module_type(ask(dev,b"\x1b[M\x01",2.0,0.4))
        _pi_time.sleep(0.2)
        raw=ask(dev,_sw_wifi_request(),6.0,1.0,end=b"\r\n\x03")
    try:block=_sw_wifi_answer(raw)
    except ValueError as ex:
        if len(raw)<=16 and module:raise ValueError("프린터 Wi-Fi가 다시 시작하는 중입니다. 30초쯤 기다렸다가 한 번만 다시 눌러 주세요. 계속 안 되면 프린터를 껐다 켜 주세요.")
        raise ValueError(str(ex)+(_SW_USB_HELP if str(port).startswith(_PI_USB_TAG) else _SW_IP_HELP if _pi_is_ip(port) else ""))
    return module,block

def _sw_wifi_write(port,baud,block,usb=None):
    with _pi_open(port,baud,1100,usb) as dev:
        data=_sw_frame(b"00000",block)
        if dev.write(data)!=len(data):raise OSError("일부 데이터만 전송되었습니다.")
        dev.flush()
    return True

# v14 (user's request "와이파이설정창에서 해당 ip로 프린터신호를보내볼수있는버튼이 제일하단에"): a short receipt that names the
# address it was sent to, over raw TCP. No setting command and no drawer pulse in it.
def _sw_ip_receipt(ip,port,when):
    t=lambda s:s.encode("cp949")+b"\n"
    return (b"\x1b@\x1c&\x1ba\x01"+b"\x1d!\x11"+t("Wi-Fi 시험 인쇄")+b"\x1d!\x00"+t("-"*32)+
            b"\x1d!\x01"+t("%s:%d"%(ip,port))+b"\x1d!\x00"+t(when)+t("이 IP로 정상 연결되었습니다.")+t("-"*32)+
            b"\x1ba\x00\n\n\n\n\x1dV\x42\x00")

def _sw_ip_test(ip,port,when=None):
    """None when it was sent, else the reason (the window adds what to look at)."""
    try:_pi_send(_pi_ip_name(ip,port),0,_sw_ip_receipt(ip,port,when or _pi_time.strftime("%Y-%m-%d %H:%M:%S")))
    except OSError as ex:return str(ex) or "보내지 못했습니다."
    return None

# v14 (user's request "공유기상관없이 마지막 ip가 190~200번에 신호보내서 사용할수있는지 확인후 사용가능한ip만 뜨도록"): the /24 of every
# network this PC is on (the ones with a router first; the others only when there is none), last number 190..200. The signal is
# an ARP request (SendARP): a device answers it even when its firewall drops ping. No answer takes Windows about 4 s, all at once.
_SW_FREE_HOSTS=range(190,201)

def _sw_arp(ip):
    """True: a device answered. False: nobody did. None: could not be asked (then it is not offered)."""
    c=_ds_ct
    send=c.WinDLL("iphlpapi").SendARP
    send.argtypes=[c.c_uint32,c.c_uint32,c.c_void_p,c.POINTER(c.c_uint32)];send.restype=c.c_uint32
    mac=c.create_string_buffer(8);size=c.c_uint32(6)
    rc=send(int.from_bytes(bytes(int(p) for p in ip.split(".")),"little"),0,mac,c.byref(size))
    return True if rc==0 else (False if rc in (31,67) else None)       # 67 (older Windows 31): no ARP reply

def _sw_free_ips(rows=None,probe=None,hosts=_SW_FREE_HOSTS):
    """(free addresses, {address: router or ""}, prefixes looked at). rows as _ni_ip_list gives them."""
    rows=_ni_ip_list() if rows is None else rows
    probe=probe or _sw_arp
    own=_ns_prefixes(rows)[1]
    pres=_ns_prefixes([r for r in rows if r[2]])[0] or _ns_prefixes(rows)[0]
    gates={r[2].rpartition(".")[0]:r[2] for r in rows if r[2]}
    ips=["%s.%d"%(pre,h) for pre in pres for h in hosts]
    state={}
    def ask(ip):
        try:state[ip]=True if ip in own or ip in gates.values() else probe(ip)
        except Exception:state[ip]=None
    threads=[_ns_thr.Thread(target=ask,args=(ip,),daemon=True) for ip in ips]
    for t in threads:t.start()
    for t in threads:t.join()
    if ips and all(v is None for v in state.values()):raise OSError("이 PC의 네트워크로 확인 신호를 보내지 못했습니다.")
    return [ip for ip in ips if state[ip] is False],{ip:gates.get(ip.rpartition(".")[0],"") for ip in ips},pres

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

def _pr_ip3(ip,mask,gateway):
    return _PR_NET+b"\xb2"+_pr_ip4(ip)+_pr_ip4(mask,"서브넷 마스크")+_pr_ip4(gateway,"게이트웨이")

def _pr_wifi_body(enc,ssid,key):
    if not 0<=enc<len(_PR_ENCS):raise ValueError("보안 방식을 골라 주세요.")
    if not ssid:raise ValueError("SSID를 넣어 주세요.")
    s=_pr_text(ssid,"SSID",32);k=_pr_text(key,"Wi-Fi 비밀번호",64)
    if enc and not k:raise ValueError("보안 방식이 %s이면 비밀번호를 넣어 주세요."%_PR_ENCS[enc])
    return bytes((enc,))+s+b"\x00"+k+b"\x00"

# v14 (user: "BST 프린터가 안되는거같아"): only B4 (everything at once) is sent. On printers of this family 22 / B0 / B1 / B2 / B3 alone
# are often ignored, and Wi-Fi can be changed over USB only (blog.lambda.cx/posts/xprinter-wifi: the same bytes, seen on the wire).
_PR_SELFTEST=_PR_NET+b"\x67"
def _pr_wifi_all(ip,mask,gateway,enc,ssid,key):
    return _pr_ip3(ip,mask,gateway)[:3]+b"\xb4"+_pr_ip3(ip,mask,gateway)[4:]+_pr_wifi_body(enc,ssid,key)

class _SWNetDialog:
    """블루투스 설정 (TS400B) / Wi-Fi 설정 (TS400W) / 블루투스·Wi-Fi 설정 (PR-200), from 프린터 세팅.
    v14 (user's request "와이파이설정ui도 좀깔끔하게 다듬어주고"): the connection and 정보 읽기 on top, the fields in titled
    groups on one grid, the actions in one row at the bottom."""
    WIDTH=452
    def __init__(self,owner,kind):
        self.owner=owner;self.kind=kind;self.block=None;self.module=0
        root=owner.root
        w=self.win=_ds_tk.Toplevel(root);w.withdraw()
        w.title({"bt":"블루투스 설정 (SLK-TS400B)","wifi":"Wi-Fi 설정 (SLK-TS400W)"}.get(kind,"블루투스·Wi-Fi 설정 (BST PR-200)"))
        w.configure(bg=_UI_WHITE);w.transient(root);w.resizable(False,False)
        self.vars={};self.fields={};self.traces=[];self.row=0
        gap=self.gap=2 if _UI_SHORT else 3
        # top: what it is connected to (follows the port on 프린터 세팅) and the read button
        top=_ui_frame(w,_UI_SOFT);top.pack(fill="x")
        box=_ui_frame(top);box.pack(fill="x",padx=16,pady=7 if _UI_SHORT else 11);box.columnconfigure(0,weight=1)
        self.head=_ui_label(box,"",13,True);self.head.grid(row=0,column=0,sticky="ew")
        self.hint=_ui_label(box,"",12,False,_DS_NOTE,wraplength=self.WIDTH-(0 if kind=="pr" else 120));self.hint.grid(row=1,column=0,sticky="ew",pady=(1,0))
        if kind!="pr":
            self.readbtn=_ui_button(box,"정보 읽기",self.bt_read if kind=="bt" else self.wifi_read,"navy",13,padx=16,pady=6)
            self.readbtn.grid(row=0,column=1,rowspan=2,padx=(12,0))
        self.body=_ui_frame(w,_UI_WHITE);self.body.pack(fill="x",padx=16,pady=(4 if _UI_SHORT else 8,0))
        self.body.columnconfigure(1,weight=1);self.body.columnconfigure(3,weight=1)
        _ui_frame(w,_UI_WHITE,width=self.WIDTH+32,height=1).pack()         # the same width for all three windows
        self.acts=_ui_frame(w,_UI_WHITE)
        if kind=="bt":self.build_bt()
        elif kind=="wifi":self.build_wifi()
        else:self.build_pr()
        foot=_ui_frame(w,_UI_WHITE);foot.pack(fill="x",padx=16,pady=(gap*2+2,0));foot.rowconfigure(0,minsize=36)   # room for two lines
        self.msg=_ui_label(foot,"",12,False,_DS_NOTE,wraplength=self.WIDTH)
        self.msg.grid(row=0,column=0,sticky="nw")
        self.acts.pack(fill="x",padx=16,pady=(gap*2,10 if _UI_SHORT else 14))
        _ui_button(self.acts,"닫기",self.close,"plain",13,padx=12,pady=5).pack(side="right")
        if kind!="bt":                                                   # the last row of the window
            self.iptest=_ui_button(w,"이 IP로 시험 인쇄",self.wifi_iptest,"navy",13,padx=12,pady=5)
            self.iptest.pack(fill="x",padx=16,pady=(0,10 if _UI_SHORT else 14))
            for key in ("ip","port"):
                if key in self.vars:self.vars[key].trace_add("write",lambda *_:self.iptest_text())
            self.iptest_text()
        w.protocol("WM_DELETE_WINDOW",self.close)
        w.bind("<Escape>",lambda e:self.close())
        for var in (owner.conn.port,owner.conn.baud):self.traces.append((var,var.trace_add("write",lambda *_:self.show_port())))
        self.show_port()
        w.update_idletasks()
        x=root.winfo_rootx()+(root.winfo_width()-w.winfo_reqwidth())//2;y=root.winfo_rooty()+max(0,(root.winfo_height()-w.winfo_reqheight())//2-15)
        w.geometry("+%d+%d"%(x,y));w.deiconify()
    def show_port(self):
        port,baud,usb=self.owner.conn.get()
        where=port if _pi_is_usb(port) else "%s · %s bps"%(port,baud)
        self.head.configure(text=_ui_fit(self.head,"연결  "+where,self.head.cget("font"),self.WIDTH-(0 if self.kind=="pr" else 120)))
        if self.kind=="pr":text="보내기만 됩니다(읽기 없음). "+("Wi-Fi 저장은 USB로 꽂아야 됩니다." if _pi_is_ip(port) else "블루투스·Wi-Fi 옵션 모델에서만 바뀝니다.")
        elif _sw_can_read(port,self.kind=="wifi"):text="정보를 읽고, 바꿀 값을 고쳐 저장하세요."
        elif self.kind=="wifi" and self.block is None:text="드라이버로는 못 읽습니다. 포트에서 USB·COM·IP를 고르세요."
        else:text="저장만 됩니다. 읽기는 %s 연결에서 됩니다."%("USB·COM·IP" if self.kind=="wifi" else "USB나 COM")
        self.hint.configure(text=text)
    # ---------- layout helpers ----------
    def label(self,text,col):
        _ui_label(self.body,text,13,True).grid(row=self.row,column=col,sticky="w",padx=(0 if col==0 else 14,10),pady=self.gap)
    def section(self,text,button=None):
        """A group title with a thin line (or the group's save button) on its right."""
        line=_ui_frame(self.body);line.grid(row=self.row,column=0,columnspan=4,sticky="ew",pady=((3 if _UI_SHORT else 9) if self.row else 0,self.gap))
        line.columnconfigure(1,weight=1)
        _ui_label(line,text,14,True,_DS_ACC).grid(row=0,column=0,sticky="w")
        _ds_tk.Frame(line,bg=_DS_RULE,height=1).grid(row=0,column=1,sticky="ew",padx=(10,0))
        if button:_ui_button(line,button[0],button[1],"primary",12,padx=12,pady=2 if _UI_SHORT else 4).grid(row=0,column=2,padx=(10,0))
        self.row+=1
        return line
    def field(self,label,key,value="",width=12,show=None,col=0,advance=True,span=3):
        """An entry; col=2 puts it in the right half of the row."""
        self.label(label,col)
        v=_ds_tk.StringVar(value=value);self.vars[key]=v
        e=_ds_ttk.Entry(self.body,textvariable=v,width=width,font=_ui_font(13),style="SS.TEntry",show=show or "")
        e.grid(row=self.row,column=col+1,columnspan=1 if col or not advance else span,sticky="ew",pady=self.gap)
        self.fields[key]=e
        if advance:self.row+=1
        return e
    def combo(self,label,key,values,col=0,advance=True,span=3):
        self.label(label,col)
        v=_ds_tk.StringVar(value=values[0]);self.vars[key]=v
        c=_ui_combo(self.body,values,textvariable=v,width=10);c.configure(font=_ui_font(13))
        c.grid(row=self.row,column=col+1,columnspan=1 if col or not advance else span,sticky="ew",pady=self.gap)
        self.fields[key]=c
        if advance:self.row+=1
        return c
    def secret(self,label,key):
        """A password entry with 보기."""
        e=self.field(label,key,show="*",span=2)
        self.peekbox(self.body,e).grid(row=self.row-1,column=3,sticky="w",padx=(10,0))
        return e
    def peekbox(self,parent,e):
        self.peek=_ds_tk.BooleanVar(value=False)
        return _ds_tk.Checkbutton(parent,text="비밀번호 보기",variable=self.peek,font=_ui_font(12),bg=_UI_WHITE,fg=_DS_INK,activebackground=_UI_WHITE,
                             selectcolor=_UI_WHITE,bd=0,highlightthickness=0,pady=0,cursor="hand2",command=lambda:e.configure(show="" if self.peek.get() else "*"))
    def show(self,text,warn=False):
        try:self.msg.configure(text=text,fg=_UI_WARN if warn else _DS_NOTE)
        except _ds_tk.TclError:pass
    def say(self,text,warn=False):self.owner.say(text,warn)            # comes back through show()
    # ---------- Bluetooth ----------
    def build_bt(self):
        self.body.columnconfigure(3,weight=0,minsize=72)
        self.info=_ui_label(self.body,"블루투스 주소: -",12,False,_DS_NOTE)
        self.info.grid(row=0,column=0,columnspan=4,sticky="w",pady=self.gap);self.row=1
        on=["켜기","끄기"]
        self.section("블루투스")
        self.field("이름","name",span=2);self.savebtn(self.bt_name)
        self.field("핀코드","pin",span=2);self.savebtn(self.bt_pin)
        self.combo("페어링 방식","pair",[n for n,_ in _SW_PAIRING],span=2);self.savebtn(self.bt_pair)
        self.combo("검색 허용","disc",on,span=2);self.savebtn(self.bt_disc)
        self.combo("iOS 자동 연결","ios",on,span=2);self.savebtn(self.bt_ios)
        self.section("BLE (저전력 블루투스)")
        self.combo("BLE 사용","bleon",on,span=2);self.savebtn(self.bt_bleon)
        self.field("BLE 이름","ble",span=2);self.savebtn(self.bt_blename)
    def savebtn(self,cmd):
        """저장 beside the row that was just added; each Bluetooth value goes out on its own."""
        _ui_button(self.body,"저장",cmd,"soft",13,padx=8,pady=4).grid(row=self.row-1,column=3,sticky="ew",padx=(10,0),pady=self.gap)
    def send(self,what,label,payload,after=None):
        port,baud,usb=self.owner.conn.get()
        lines=["· %s"%label,"· 보내는 명령: "+_ps_hex(payload)]
        if not self.owner.confirm(what,lines):return
        def done(v):
            self.say("%s을(를) 보냈습니다. '정보 읽기'로 바뀌었는지 확인해 주세요."%what if self.kind=="bt" else what)
            if after:after()
        self.owner.run("%s을(를) 보내는 중입니다…"%what,lambda stop:_pi_send(port,baud,payload,usb,0.3),done)
    def bt_read(self):
        port,baud,usb=self.owner.conn.get()
        if not _sw_can_read(port):
            self.say("정보 읽기는 USB나 COM 연결에서 됩니다. 프린터 세팅의 포트에서 USB 프린터를 골라 주세요.",True);return
        def done(v):
            if not any(v.get(k) for k in ("name","addr","disc","ble")):
                self.say("프린터가 답하지 않았습니다. 블루투스 모델(TS400B)인지, 연결을 확인해 주세요."+
                         (_SW_USB_HELP if str(port).startswith(_PI_USB_TAG) else ""),True);return
            self.vars["name"].set(v.get("name",""));self.vars["ble"].set(v.get("ble",""))
            self.info.configure(text="블루투스 주소: "+(v.get("addr") or "-"))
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
        self.info=_ui_label(self.body,"먼저 '정보 읽기'를 눌러 주세요.\n읽은 값에서 바꾼 항목만 저장합니다.",12,False,_DS_NOTE)
        self.info.grid(row=0,column=0,columnspan=4,sticky="ew",pady=self.gap);self.row=1
        line=self.section("Wi-Fi 연결")
        self.combo("모드","mode",[_SW_MODES["1"],_SW_MODES["2"]]).bind("<<ComboboxSelected>>",lambda e:self.free_default())
        self.field("SSID","ssid")
        self.combo("보안","enc",[_SW_ENCS["3"],_SW_ENCS["0"]],advance=False)
        self.peekbox(line,self.field("비밀번호","key",show="*",col=2)).grid(row=0,column=2,padx=(10,0))
        self.section("IP 주소")
        self.combo("IP 받기","dhcp",["자동 (DHCP)","직접 입력"],advance=False);self.field("TCP 포트","port",col=2)
        self.field("IP 주소","ip",advance=False);self.field("서브넷","mask",col=2)
        self.free_row()
        self.field("게이트웨이","gateway",advance=False);self.field("DNS","dns",col=2)
        # a value that is not used cannot be typed in: the addresses with DHCP, the password without security
        # (the IP itself stays open: '이 IP로 시험 인쇄' uses it, and with DHCP the real one may have to be typed)
        for key in ("dhcp","enc"):self.vars[key].trace_add("write",lambda *_:self.wifi_fields())
        self.wifi_fields()
        self.savewifi=_ui_button(self.acts,"설정 저장",self.wifi_save,"primary",13,padx=18,pady=5);self.savewifi.pack(side="left")
        _ui_button(self.acts,"공장 초기화",self.wifi_reset,"danger",13,padx=12,pady=5).pack(side="left",padx=(6,0))
    def free_row(self):
        """v14: addresses nobody answers on, right under the IP address."""
        self.free=self.combo("빈 IP","free",["아직 찾지 않음"],advance=False);self.free.configure(state="disabled")
        self.free.bind("<<ComboboxSelected>>",lambda e:self.free_pick(True))
        self.freebtn=_ui_button(self.body,"사용 가능한 IP 찾기",self.free_find,"soft",12,padx=8,pady=3)
        self.freebtn.grid(row=self.row,column=2,columnspan=2,sticky="ew",padx=(14,0),pady=self.gap);self.row+=1
        self.gates={};self.frees=[];self.pres=[];self.picked="";self.finding=None
    def wifi_fields(self):
        fixed=self.vars["dhcp"].get()=="직접 입력"
        for k in ("mask","gateway","dns"):self.fields[k].configure(state="normal" if fixed else "disabled")
        self.fields["key"].configure(state="normal" if self.vars["enc"].get()==_SW_ENCS["3"] else "disabled")
    def wifi_info(self):
        """What the printer holds now, above the fields."""
        d=_sw_wifi_parse(self.block);maker={1:"Sollae",2:"QUATECH",3:"INC"}.get(self.module,"알 수 없음")
        self.info.configure(text="지금 설정: %s · 보안 %s · 채널 %s\nIP %s · MAC %s · 모듈 %s"%(_SW_MODES.get(d["mode"],"?"),
                            _SW_ENCS.get(d["enc"],"?"),d["channel"] or "-","자동" if d["dhcp"] else d["ip"] or "-",d["mac"] or "-",maker))
    def wifi_read(self):
        port,baud,usb=self.owner.conn.get()
        if not _sw_can_read(port,True):
            self.say("드라이버로는 정보를 읽지 못합니다. 프린터 세팅의 포트에서 USB 프린터나 COM·IP를 골라 주세요.",True);return
        def done(v):
            first=self.block is None
            self.module,self.block=v
            d=_sw_wifi_parse(self.block)
            self.vars["ssid"].set(d["ssid"])
            self.vars["mode"].set(_SW_MODES.get(d["mode"],_SW_MODES["1"]) if d["mode"] in ("1","2") else _SW_MODES["1"])
            self.vars["enc"].set(_SW_ENCS["3"] if d["enc"]=="3" else _SW_ENCS["0"])
            self.vars["dhcp"].set("자동 (DHCP)" if d["dhcp"] else "직접 입력")
            for k in ("ip","mask","gateway","dns"):self.vars[k].set(d[k])
            self.vars["port"].set(str(d["port"] or 9100));self.vars["key"].set("")
            self.wifi_info();self.wifi_share()
            if first and self.free_default():return
            self.say("Wi-Fi 정보를 읽었습니다. 비밀번호 칸은 비워 두면 지금 비밀번호를 그대로 씁니다.")
        self.owner.run("Wi-Fi 정보를 읽는 중입니다…",lambda stop:_sw_wifi_read(port,baud,usb),done)
    def free_find(self,first=False):
        """Look for free addresses beside everything else: the printer is not asked, so its buttons stay usable.
        first (both Wi-Fi windows, on opening): the free one becomes the default IP."""
        if self.finding:return
        tell=lambda text,warn=False:self.owner.job or self.say(text,warn)     # does not talk over a read or a save
        job=self.finding=_DSWork(lambda stop:_sw_free_ips());root=self.owner.root
        self.freebtn.configure(state="disabled",text="찾는 중…")
        tell("이 PC의 네트워크에서 190~200번에 신호를 보내는 중입니다… (약 5초)")
        def check():
            if not self.win.winfo_exists():return                 # closed meanwhile
            if not job.done.is_set():root.after(80,check);return
            self.finding=None;self.freebtn.configure(state="normal",text="사용 가능한 IP 찾기")
            self.frees,self.gates,self.pres=free,_,pres=job.value or ([],{},[])
            where=", ".join(p+".190~200" for p in pres)
            self.free.configure(values=free,state="readonly" if free else "disabled")
            self.vars["free"].set("%d개 찾음 · 고르기"%len(free) if free else "없음")
            if job.error:tell(job.error+" 랜선이나 Wi-Fi 연결을 확인해 주세요.",True)
            elif not pres:tell("이 PC에 연결된 네트워크가 없습니다. 매장 공유기에 연결한 뒤 다시 눌러 주세요.",True)
            elif not free:tell("%s은 모두 사용 중입니다."%where,True)
            elif not (first and self.free_default()):
                tell("%s 중 응답이 없는 IP %d개입니다. '빈 IP'에서 골라 주세요. 꺼져 있는 기기의 IP도 비어 보일 수 있습니다."%(where,len(free)))
        root.after(60,check)
    def free_default(self):
        """v14 (user: "와이파이프린터 설정시에사용가능한ip찿기는 두개다 동일하게 세팅해줘"): the default IP is a free one on this PC's network.
        Goes into an empty IP field; after the TS400W was read also in place of DHCP or an address of another network.
        Kept as read: a printer that already has a fixed address here, one that is its own access point, one reached over IP."""
        ip=self.picked or (self.frees[0] if self.frees else "");now=self.vars["ip"].get().strip()
        if not ip:return False
        if self.kind=="wifi" and self.block is not None:
            if self.vars["mode"].get()!=_SW_MODES["1"] or _pi_is_ip(self.owner.conn.get()[0]):return False
            if not (self.picked or self.vars["dhcp"].get().startswith("자동") or now.rpartition(".")[0] not in self.pres):return False
        elif now:return False
        self.vars["free"].set(ip);self.free_pick();return True
    def free_pick(self,byhand=False):
        """The chosen address becomes a fixed IP, with the router and subnet of that network."""
        ip=self.vars["free"].get()
        if ip not in self.gates:return
        if byhand:self.picked=ip                                  # kept when the printer is read afterwards
        gate=self.gates[ip]
        if "dhcp" in self.vars:self.vars["dhcp"].set("직접 입력")
        self.vars["ip"].set(ip);self.vars["mask"].set("255.255.255.0")
        if gate:self.vars["gateway"].set(gate)
        if self.owner.job:return
        if self.kind=="pr":then="SSID와 비밀번호를 넣고 'Wi-Fi·IP 저장'을 누르세요."
        elif self.block is None:then="'정보 읽기'를 누른 뒤 SSID와 비밀번호를 넣고 '설정 저장'을 누르세요."
        else:then="'설정 저장'을 눌러야 프린터에 들어갑니다."
        self.say("이 PC와 같은 네트워크의 빈 IP %s(으)로 채웠습니다. %s%s"%(ip,"" if gate else "게이트웨이는 직접 확인해 주세요. ",then))
    def wifi_target(self):
        """(ip, port) typed or read in this window; ValueError with a Korean reason."""
        ip,port=self.vars["ip"].get().strip(),(self.vars["port"].get().strip() if "port" in self.vars else "") or "9100"
        if not ip:raise ValueError("IP 주소가 비어 있습니다.")
        if not port.isdigit():raise ValueError("TCP 포트는 숫자로 넣어 주세요.")
        return _pi_ip_parse("%s:%s"%(ip,port))
    def wifi_share(self):
        """The address goes into 무선 연결 (IP) on 프린터 세팅, ready to connect there."""
        try:ip,port=self.wifi_target()
        except ValueError:return
        self.owner.iptext.set(ip if port==9100 else "%s:%d"%(ip,port))
    def iptest_text(self):
        try:text="이 IP로 시험 인쇄  ·  %s:%d"%self.wifi_target()
        except ValueError:text="이 IP로 시험 인쇄"
        self.iptest.configure(text=text)
    def wifi_iptest(self):
        """Print over the network at the IP in this window; the port chosen on 프린터 세팅 (USB) stays as it is."""
        try:ip,port=self.wifi_target()
        except ValueError as ex:
            self.say(str(ex)+(" 'Wi-Fi·IP 저장'에 쓴 IP를 넣어 주세요." if self.kind=="pr" else " '정보 읽기'로 읽거나 IP 주소 칸에 직접 넣어 주세요."),True);return
        def done(error):
            if not error:
                self.wifi_share()
                self.say("%s:%d로 시험 인쇄를 보냈습니다. 프린터에서 종이가 나오는지 확인해 주세요."%(ip,port));return
            if self.kind=="pr":why="프린터를 껐다 켰는지, SSID·비밀번호가 맞는지, 이 PC가 같은 공유기에 있는지 확인해 주세요."
            elif self.vars["mode"].get()==_SW_MODES["2"]:why="이 PC가 프린터 Wi-Fi(%s)에 연결되어 있어야 합니다."%(self.vars["ssid"].get().strip() or "SW_XXXX")
            elif self.vars["dhcp"].get().startswith("자동"):why="자동(DHCP)이라 실제 IP가 다를 수 있으니 셀프 테스트의 IP를 넣어 보세요."
            else:why="이 PC와 프린터가 같은 공유기에 있는지 확인해 주세요."
            self.say("%s:%d에 연결하지 못했습니다. %s 방금 저장했다면 20초 뒤 다시 눌러 주세요."%(ip,port,why),True)
        self.owner.run("%s:%d로 시험 인쇄를 보내는 중입니다…"%(ip,port),lambda stop:_sw_ip_test(ip,port),done)
    def wifi_save(self):
        if self.block is None:self.say("먼저 '정보 읽기'를 눌러 주세요. 읽은 값에서 바꾼 항목만 저장합니다.",True);return
        g=lambda k:self.vars[k].get().strip()
        mode="2" if g("mode")==_SW_MODES["2"] else "1"
        enc="3" if g("enc")==_SW_ENCS["3"] else "0"
        dhcp=g("dhcp").startswith("자동")
        try:
            port=int(g("port")) if g("port") else None
            block=_sw_wifi_build(self.block,self.module,ssid=g("ssid"),mode=mode,enc=enc,key=self.vars["key"].get() if enc=="3" else None,          # empty: kept
                                 dhcp=dhcp,ip=None if dhcp else g("ip"),mask=None if dhcp else g("mask"),
                                 gateway=None if dhcp else g("gateway"),dns=None if dhcp else g("dns"),port=port)
        except ValueError as ex:
            self.say(str(ex),True);return
        lines=["· SSID → "+g("ssid"),"· 모드 → "+g("mode"),"· 보안 → "+g("enc"),"· IP → "+("자동 (DHCP)" if dhcp else g("ip")),
               "· 저장하면 Wi-Fi 모듈이 다시 시작합니다(약 20초). 값이 틀리면 공유기에 연결되지 않을 수 있습니다."]
        p,baud,usb=self.owner.conn.get()
        if _pi_is_ip(p):lines.append("· 지금 무선으로 연결되어 있어 저장하면 연결이 끊깁니다. 값이 틀리면 USB로 꽂아 고쳐야 합니다.")
        if not self.owner.confirm("Wi-Fi 설정 저장",lines):return
        def done(v):
            got,net=v;want=_sw_wifi_parse(block)
            if not self.win.winfo_exists():return
            self.block=got or block;self.picked="";self.wifi_info();self.wifi_share()
            if got:
                self.vars["key"].set("");bad=_sw_wifi_diff(block,got)
                if bad:self.say("보냈지만 프린터에서 바뀌지 않은 값이 있습니다: "+", ".join(bad),True)
                elif net:self.say("저장된 것은 확인했지만 %s에 아직 연결되지 않습니다. SSID·비밀번호와 이 PC가 같은 공유기인지 확인해 주세요."%want["ip"],True)
                elif net=="":self.say("저장됐습니다. 프린터에서 다시 읽어 확인했고, %s로 연결도 됩니다."%want["ip"])
                else:self.say("저장됐습니다. 프린터에서 다시 읽어 확인했습니다."+(" 받은 IP는 셀프 테스트에서 확인해 주세요." if want["dhcp"] else ""))
            elif _pi_is_ip(p):self.say("Wi-Fi 설정을 보냈습니다. 약 20초 뒤 이 창을 닫고 '무선 연결 (IP)'에서 새 IP로 다시 연결해 주세요.")
            else:self.say("Wi-Fi 설정을 보냈지만 다시 읽지 못했습니다. 프린터를 껐다 켜고 1분 뒤 '정보 읽기'로 확인해 주세요.",True)
        self.owner.run("저장하고 프린터 Wi-Fi가 다시 시작하기를 기다리는 중입니다… (약 35초, 프린터를 끄지 마세요)",
                       lambda stop:_sw_wifi_save(p,baud,block,usb,stop),done)
    def wifi_reset(self):
        lines=["· Wi-Fi 설정을 공장 값으로 되돌립니다: SoftAP, 보안 없음, SSID SW_XXXX, IP 192.168.100.1",
               "· 보내는 명령: "+_ps_hex(b"\x1b[DS")]
        if not self.owner.confirm("Wi-Fi 공장 초기화",lines):return
        p,baud,usb=self.owner.conn.get()
        self.owner.run("Wi-Fi 공장 초기화를 보내고 다시 시작하기를 기다리는 중입니다… (약 30초)",
                       lambda stop:(_pi_send(p,baud,b"\x1b[DS",usb,0.3),stop.wait(_SW_RESTART)),
                       lambda v:self.say("Wi-Fi 공장 초기화를 보냈습니다. '정보 읽기'로 확인해 주세요."))
    # ---------- BST PR-200 ----------
    def build_pr(self):
        self.section("블루투스",("블루투스 저장",self.pr_bt))
        self.field("이름","name","Printer001",advance=False);self.field("핀코드","pin",col=2)
        self.field("사용자 명령","user")
        line=self.section("Wi-Fi")
        self.field("SSID","ssid")
        self.combo("보안 방식","enc",list(_PR_ENCS),advance=False);self.vars["enc"].set(_PR_ENCS[_PR_ENC_DEFAULT])
        self.peekbox(line,self.field("비밀번호","key",show="*",col=2)).grid(row=0,column=2,padx=(10,0))
        self.section("IP 주소")
        self.field("IP 주소","ip",advance=False);self.field("서브넷","mask","255.255.255.0",col=2)
        self.free_row()
        self.field("게이트웨이","gateway")
        _ui_button(self.acts,"Wi-Fi·IP 저장",self.pr_all,"primary",13,padx=16,pady=5).pack(side="left")
        _ui_button(self.acts,"설정값 인쇄",self.pr_selftest,"soft",13,padx=12,pady=5).pack(side="left",padx=(6,0))
    def pr_enc(self):
        v=self.vars["enc"].get()
        return _PR_ENCS.index(v) if v in _PR_ENCS else -1
    def pr_selftest(self):
        """The printer's own self test page: the only way to see its Wi-Fi / Bluetooth values."""
        port,baud,usb=self.owner.conn.get()
        self.owner.run("셀프 테스트를 보내는 중입니다…",lambda stop:_pi_send(port,baud,_PR_SELFTEST,usb,0.3),
                       lambda v:self.say("셀프 테스트를 보냈습니다. 나온 종이에서 Wi-Fi·블루투스와 IP를 확인해 주세요."))
    def pr_send(self,what,lines,payload,note,after=None):
        lines=list(lines)+["· 보내는 명령: "+_ps_hex(payload)]
        if not self.owner.confirm(what,lines):return
        port,baud,usb=self.owner.conn.get()
        self.owner.run("%s을(를) 보내는 중입니다…"%what,lambda stop:_pi_send(port,baud,payload,usb,0.3),
                       lambda v:(after and after(),self.say("%s을(를) 보냈습니다. %s"%(what,note))))
    def pr_bt(self):
        g=lambda k:self.vars[k].get().strip()
        try:payload=_pr_bt(g("name"),g("pin"),g("user"))
        except ValueError as ex:self.say(str(ex),True);return
        lines=[x for x in ("· 블루투스 이름 → "+g("name") if g("name") else "","· 핀코드 → "+g("pin") if g("pin") else "",
                           "· 사용자 명령 → "+g("user") if g("user") else "") if x]
        self.pr_send("블루투스 설정",lines,payload,"프린터를 껐다 켠 뒤 휴대폰·PC에서 새 이름으로 검색해 확인해 주세요.")
    def pr_all(self):
        if _pi_is_ip(self.owner.conn.get()[0]):
            self.say("BST의 Wi-Fi·IP는 무선으로는 바뀌지 않습니다. USB로 꽂고 포트에서 USB 프린터를 골라 저장해 주세요.",True);return
        g=lambda k:self.vars[k].get().strip()
        try:payload=_pr_wifi_all(g("ip"),g("mask"),g("gateway"),self.pr_enc(),g("ssid"),self.vars["key"].get())
        except ValueError as ex:self.say(str(ex),True);return
        self.pr_send("Wi-Fi·IP 설정",["· IP → "+g("ip"),"· 서브넷 → "+g("mask"),"· 게이트웨이 → "+g("gateway"),
                                       "· SSID → "+g("ssid"),"· 보안 방식 → "+g("enc")],payload,
                     "프린터를 껐다 켜고 20초 뒤 '이 IP로 시험 인쇄'를 눌러 확인해 주세요.",self.wifi_share)
    def close(self):
        for var,name in self.traces:
            try:var.trace_remove("write",name)
            except _ds_tk.TclError:pass
        self.traces=[]
        if self.owner.netwin is self:self.owner.netwin=None
        try:self.win.destroy()
        except _ds_tk.TclError:pass
