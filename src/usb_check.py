# v10: USB 체크. Lists the USB devices plugged into this PC with their state (Device Manager problem code)
# and driver (provider, version, date, INF). Read only: SetupAPI/CfgMgr32 queries and the driver's
# registry key under Control\Class, opened with KEY_READ. Nothing is installed, enabled or changed.
# Only modules the frozen exe already carries (ctypes, re); no new imports.

_UB_DN_STARTED=0x00000008
_UB_DN_HAS_PROBLEM=0x00000400
# Device Manager problem codes (CM_PROB_*), in the words Device Manager uses.
_UB_PROBLEM={
    1:"장치가 올바르게 구성되지 않았습니다.",
    3:"드라이버가 손상되었거나 메모리가 부족합니다.",
    10:"장치를 시작할 수 없습니다.",
    12:"장치가 쓸 수 있는 리소스가 부족합니다.",
    14:"PC를 다시 시작해야 장치가 동작합니다.",
    18:"드라이버를 다시 설치해야 합니다.",
    19:"레지스트리의 구성 정보가 잘못되었습니다.",
    21:"Windows가 이 장치를 제거하는 중입니다.",
    22:"장치가 사용 안 함으로 설정되어 있습니다.",
    24:"장치가 없거나 설치가 끝나지 않았습니다.",
    28:"이 장치의 드라이버가 설치되지 않았습니다.",
    29:"펌웨어(BIOS)에서 장치를 꺼 두었습니다.",
    31:"Windows가 이 장치의 드라이버를 불러오지 못했습니다.",
    32:"드라이버 서비스가 사용 안 함으로 되어 있습니다.",
    37:"드라이버를 초기화하지 못했습니다.",
    38:"이전 드라이버가 아직 메모리에 있어 새 드라이버를 불러오지 못했습니다.",
    39:"드라이버를 불러오지 못했습니다(손상되었거나 없음).",
    40:"레지스트리의 서비스 정보가 없거나 잘못되었습니다.",
    41:"드라이버는 불러왔지만 장치를 찾지 못했습니다.",
    43:"장치가 문제를 보고해 Windows가 중지했습니다.",
    45:"장치가 연결되어 있지 않습니다.",
    47:"안전하게 제거하기로 꺼진 장치입니다. 다시 꽂아 주세요.",
    48:"시스템 정책 때문에 드라이버가 차단되었습니다.",
    52:"드라이버의 디지털 서명을 확인하지 못했습니다.",
}
# Vendor IDs (usb.ids). Only names we are sure of; others show the bare VID.
_UB_VENDOR={
    "0457":"SiS","32D7":"ACDC","0EEF":"eGalax(EETI)","222A":"ILITEK",
    "067B":"Prolific","0403":"FTDI","1A86":"WCH(CH340)","10C4":"Silicon Labs",
    "1504":"BIXOLON","0519":"Star Micronics","04B8":"EPSON","0C2E":"Honeywell","05E0":"Zebra(Symbol)",
    "046D":"Logitech","045E":"Microsoft","413C":"Dell","04F2":"Chicony","0BDA":"Realtek","8087":"Intel",
    "0781":"SanDisk","0951":"Kingston","090C":"Silicon Motion","058F":"Alcor Micro","05E3":"Genesys Logic",
    "0483":"STMicroelectronics","2109":"VIA Labs","1A40":"Terminus(허브)","04E8":"Samsung","05AC":"Apple",
}
# Device class -> what it is, in the order that decides a USB device's kind.
_UB_KINDS=(("PORTS","COM 포트"),("PRINTER","프린터"),("TOUCH","터치스크린"),("KEYBOARD","키보드"),("MOUSE","마우스"),
           ("DISKDRIVE","저장장치"),("IMAGE","카메라·스캐너"),("CAMERA","카메라"),("MEDIA","오디오"),("NET","네트워크"),
           ("BLUETOOTH","블루투스"),("SMARTCARDREADER","카드 리더"),("BIOMETRIC","지문 인식"),("WPD","휴대 장치"),
           ("HIDCLASS","HID 장치"),("USBDEVICE","USB 장치"),("HUB","USB 허브"),("USB","USB 장치"))
_UB_LEVEL=("정상","확인 필요","문제")
_UB_COM=_tp_re.compile(r"\((COM\d+)\)",_tp_re.I)
_UB_LOC=_tp_re.compile(r"Port_#0*(\d+)\.Hub_#0*(\d+)",_tp_re.I)
_UB_MS=("MICROSOFT","(표준","(STANDARD","표준 ","STANDARD ")

def _ub_state(node):
    """(level, short text, long text) for one device node."""
    status=node.get("status")
    problem=node.get("problem") or 0
    if status is None:
        return 1,"확인 불가","장치 상태를 읽지 못했습니다."
    if status&_UB_DN_HAS_PROBLEM:
        why=_UB_PROBLEM.get(problem,"장치에 문제가 있습니다.")
        if problem==22:return 1,"사용 안 함","코드 22: "+why
        if problem==28:return 2,"드라이버 없음","코드 28: "+why
        return 2,"오류 %d"%problem,"코드 %d: %s"%(problem,why)
    if not status&_UB_DN_STARTED:
        if not node.get("drv"):return 2,"드라이버 없음","드라이버가 연결되지 않아 장치가 시작되지 않았습니다."
        return 1,"시작 안 됨","드라이버는 있지만 장치가 시작되지 않았습니다."
    return 0,"정상","정상 동작 중입니다."

def _ub_date(text):
    """Driver dates in the registry look like 6-21-2006 (month-day-year)."""
    m=_tp_re.match(r"\s*(\d{1,2})-(\d{1,2})-(\d{4})\s*$",text or "")
    return "%s-%02d-%02d"%(m.group(3),int(m.group(1)),int(m.group(2))) if m else (text or "").strip()

def _ub_driver_text(d):
    if not d:return "드라이버 없음"
    parts=[d.get("provider") or "제공자 미상"]
    if d.get("version"):parts.append(d["version"])
    text=" ".join(parts)
    if d.get("date"):text+=" ("+d["date"]+")"
    return text

def _ub_location(text):
    m=_UB_LOC.search(text or "")
    return "허브 %s · 포트 %s"%(m.group(2),m.group(1)) if m else (text or "").strip()

def _ub_port(node):
    port=(node.get("port") or "").strip().upper()
    if _tp_re.match(r"^(COM|LPT)\d+$",port):return port
    m=_tp_re.search(r"\(((?:COM|LPT)\d+)\)"," ".join((node.get("name") or "",node.get("desc") or "")),_tp_re.I)
    return m.group(1).upper() if m else ""

def _ub_port_key(port):
    m=_tp_re.match(r"^([A-Z]+)(\d+)$",port or "")
    return (m.group(1)!="COM",int(m.group(2))) if m else (True,9999)

def _ub_is_hub(node):
    service=(node.get("service") or "").upper()
    return service in ("USBHUB","USBHUB3","USBHUB3X","USBHUB20") or (node.get("cls") or "").upper()=="USB" and "HUB" in (node.get("desc") or "").upper()

def _ub_kind_key(node):
    cls=(node.get("cls") or "").upper()
    ids=" ".join((node.get("hw") or "",node.get("compat") or "")).upper()
    names=" ".join((node.get("name") or "",node.get("desc") or "")).lower()
    if "HID_DEVICE_UP:000D_U:0004" in ids or "touch screen" in names or "터치 스크린" in names or "터치스크린" in names:
        return "TOUCH"
    if _ub_is_hub(node):return "HUB"
    return cls

def _ub_build(nodes,driver_of):
    """Group present device nodes into USB devices. nodes: dicts from _ub_read_nodes (or tests).
    driver_of(driver_key) -> registry values of the driver, or {}."""
    by_dn={n["dn"]:n for n in nodes if n.get("dn") is not None}
    def usb(n):
        return (n.get("inst") or "").upper().startswith("USB\\")
    def physical(n):
        inst=(n.get("inst") or "").upper()
        return usb(n) and not inst.startswith("USB\\ROOT_HUB") and "&MI_" not in inst.split("\\")[1 if "\\" in inst else 0]
    def owner(n):
        seen=set()
        cur=n
        while cur is not None and cur["dn"] not in seen:
            seen.add(cur["dn"])
            if physical(cur):return cur
            cur=by_dn.get(cur.get("parent"))
        return None
    drivers={}
    def driver(n):
        key=n.get("drv") or ""
        if not key:return None
        if key not in drivers:
            try:v=driver_of(key) or {}
            except Exception:v={}
            drivers[key]=dict(desc=v.get("DriverDesc",""),provider=v.get("ProviderName",""),version=v.get("DriverVersion",""),
                              date=_ub_date(v.get("DriverDate","")),inf=v.get("InfPath",""),section=v.get("InfSection",""),
                              match=v.get("MatchingDeviceId",""),key=key) if v else dict(desc="",provider="",version="",date="",inf="",
                              section="",match="",key=key)
        return drivers[key]
    groups={}
    order=[]
    for n in nodes:
        o=owner(n) if n.get("dn") is not None else (n if physical(n) else None)
        if o is None:continue
        k=o["dn"]
        if k not in groups:
            groups[k]=[]
            order.append(k)
        if n is not o:groups[k].append(n)
    rows=[]
    rank={k:i for i,(k,_) in enumerate(_UB_KINDS)}
    for k in order:
        o=by_dn[k]
        funcs=[]
        for n in [o]+groups[k]:
            level,short,long=_ub_state(n)
            label=n.get("name") or n.get("desc") or n.get("inst")
            funcs.append(dict(name=label,cls=n.get("cls") or "",kindkey=_ub_kind_key(n),level=level,state=short,why=long,
                              instance=n.get("inst") or "",driver=driver(n),service=n.get("service") or "",
                              problem=n.get("problem") or 0,node=n))
        main=min(funcs,key=lambda f:rank.get(f["kindkey"],len(_UB_KINDS)))
        kind=dict(_UB_KINDS).get(main["kindkey"],"USB 장치")
        ports=[]
        for f in funcs:
            if f["kindkey"]=="PORTS" or _UB_COM.search(f["name"]):
                port=_ub_port(f["node"])
                if port and port not in ports:ports.append(port)
        ports.sort(key=_ub_port_key)
        com=", ".join(ports)
        worst=max(funcs,key=lambda f:f["level"])
        with_driver=[f for f in funcs if f["driver"]]
        # The interesting driver is the maker's one, not the generic Microsoft composite/HID driver above it.
        chosen=None
        for f in sorted(with_driver,key=lambda f:(f is not main,)):
            if f["driver"]["provider"] and not f["driver"]["provider"].upper().startswith(_UB_MS):
                chosen=f
                break
        chosen=chosen or (main if main["driver"] else with_driver[0] if with_driver else None)
        ids=(o.get("inst") or "")+" "+(o.get("hw") or "")
        vm,pm=_TP_VID.search(ids),_TP_PID.search(ids)
        vid=vm.group(1).upper() if vm else ""
        pid=pm.group(1).upper() if pm else ""
        name=main["name"] or o.get("inst")
        bus=(o.get("bus") or "").strip()
        if bus and bus.lower() not in name.lower():name+="  ["+bus+"]"
        rows.append(dict(vid=vid,pid=pid,vendor=_UB_VENDOR.get(vid,""),name=name,kind=kind,
                         com=com,onboard=False,level=worst["level"],state=worst["state"],why=worst["why"],hub=main["kindkey"]=="HUB",
                         instance=o.get("inst") or "",location=_ub_location(o.get("loc")),bus=bus,
                         mfg=o.get("mfg") or "",driver=chosen["driver"] if chosen else None,
                         driver_of=chosen["name"] if chosen else "",functions=funcs))
    # v10 (user's request): COM ports that are not USB (on the board, PCI cards, virtual) sit in the same list.
    owned={n["dn"] for k in order for n in [by_dn[k]]+groups[k]}
    for n in nodes:
        if n.get("dn") in owned or (n.get("cls") or "").upper()!="PORTS":continue
        port=_ub_port(n)
        if not port.startswith("COM"):continue
        level,short,long=_ub_state(n)
        inst=n.get("inst") or ""
        where={"ACPI":"본체","PCI":"PCI 카드","ROOT":"가상","SWD":"가상"}.get(inst.split("\\")[0].upper(),"본체 외")
        label=n.get("name") or n.get("desc") or inst
        f=dict(name=label,cls=n.get("cls") or "",kindkey="PORTS",level=level,state=short,why=long,instance=inst,
               driver=driver(n),service=n.get("service") or "",problem=n.get("problem") or 0,node=n)
        rows.append(dict(vid="",pid="",vendor="",name=label,kind="COM 포트",com=port,onboard=True,where=where,level=level,state=short,
                         why=long,hub=False,instance=inst,location=(n.get("loc") or "").strip(),bus="",mfg=n.get("mfg") or "",
                         driver=f["driver"],driver_of=label if f["driver"] else "",functions=[f]))
    # problems first; then USB devices, COM ports (by number), hubs
    rows.sort(key=lambda r:(-r["level"],2 if r["hub"] else 1 if r["onboard"] else 0,
                            _ub_port_key(r["com"].split(",")[0]) if r["onboard"] else (False,0),r["name"].lower()))
    return rows

def _ub_counts(rows):
    """(USB devices without hubs, problems, needs a look). COM ports that are not USB are counted by _ub_coms."""
    devices=[r for r in rows if not r["hub"] and not r.get("onboard")]
    return len(devices),sum(1 for r in rows if r["level"]==2),sum(1 for r in rows if r["level"]==1)

def _ub_coms(rows):
    """Every COM number in the list, USB or not, in order."""
    out=[]
    for r in rows:
        for c in (r.get("com") or "").split(", "):
            if c.startswith("COM") and c not in out:out.append(c)
    return sorted(out,key=_ub_port_key)

def _ub_detail(row):
    """Text for the detail window and the copy report."""
    lines=[row["name"],
           "상태: "+row["state"]+(" - "+row["why"] if row["level"] else ""),
           "종류: "+row["kind"],
           ("연결: "+row.get("where","본체")+" (USB 아님)") if row.get("onboard") else
           "VID:PID: "+(row["vid"] or "-")+":"+(row["pid"] or "-")+((" ("+row["vendor"]+")") if row["vendor"] else ""),
           "연결 위치: "+(row["location"] or "-")]
    if row["com"]:lines.append("COM 포트: "+row["com"])
    if row["bus"]:lines.append("장치가 알려 준 이름: "+row["bus"])
    if row["mfg"]:lines.append("제조사(드라이버 기준): "+row["mfg"])
    lines.append("대표 드라이버: "+_ub_driver_text(row["driver"])+((" · "+row["driver_of"]) if row["driver"] else ""))
    lines.append("장치 ID: "+row["instance"])
    lines.append("")
    lines.append("구성 요소 %d개:"%len(row["functions"]))
    for f in row["functions"]:
        d=f["driver"]
        lines.append("- "+f["name"]+" ["+(f["cls"] or "클래스 없음")+"] "+f["state"]+(" ("+f["why"]+")" if f["level"] else ""))
        if d:
            lines.append("    드라이버: "+_ub_driver_text(d)+((" · "+d["desc"]) if d["desc"] and d["desc"]!=f["name"] else ""))
            info=" · ".join(x for x in (d["inf"] and "INF "+d["inf"],f["service"] and "서비스 "+f["service"]) if x)
            if info:lines.append("    "+info)
        else:
            lines.append("    드라이버: 없음")
        lines.append("    장치 ID: "+f["instance"])
    return "\n".join(lines)

def _ub_report_lines(rows):
    n,bad,warn=_ub_counts(rows)
    coms=_ub_coms(rows)
    out=["USB 체크: USB 장치 %d개 (허브 제외) · COM %s · 문제 %d · 확인 필요 %d"%(n,", ".join(coms) or "없음",bad,warn)]
    for r in rows[:60]:
        out.append("  "+r["state"]+" | "+r["kind"]+(" "+r["com"] if r["com"] else "")+" | "+
                   (r.get("where","본체")+"(USB 아님)" if r.get("onboard") else (r["vid"] or "-")+":"+(r["pid"] or "-"))+" | "+r["name"]+
                   " | 드라이버 "+_ub_driver_text(r["driver"])+((" "+r["driver"]["inf"]) if r["driver"] and r["driver"]["inf"] else "")+
                   " | "+(r["location"] or "-"))
        if r["level"]:out.append("      "+r["why"])
    return out

# ---------------- Windows reading ----------------
class _UB_DEVPROPKEY(_tp_ct.Structure):
    _fields_=[("fmtid",_tp_ct.c_ubyte*16),("pid",_tp_wt.DWORD)]

def _ub_read_nodes():
    """Every present device node with the properties _ub_build needs."""
    api=_tp_ct.WinDLL("setupapi",use_last_error=True)
    cm=_tp_ct.WinDLL("cfgmgr32",use_last_error=True)
    handle=_tp_wt.HANDLE
    pd=_tp_ct.POINTER(_TP_DEVINFO)
    p_dword=_tp_ct.POINTER(_tp_wt.DWORD)
    api.SetupDiGetClassDevsW.argtypes=[_tp_ct.c_void_p,_tp_wt.LPCWSTR,_tp_wt.HWND,_tp_wt.DWORD]
    api.SetupDiGetClassDevsW.restype=handle
    api.SetupDiEnumDeviceInfo.argtypes=[handle,_tp_wt.DWORD,pd]
    api.SetupDiEnumDeviceInfo.restype=_tp_wt.BOOL
    api.SetupDiGetDeviceInstanceIdW.argtypes=[handle,pd,_tp_wt.LPWSTR,_tp_wt.DWORD,p_dword]
    api.SetupDiGetDeviceInstanceIdW.restype=_tp_wt.BOOL
    api.SetupDiGetDeviceRegistryPropertyW.argtypes=[handle,pd,_tp_wt.DWORD,p_dword,_tp_ct.c_void_p,_tp_wt.DWORD,p_dword]
    api.SetupDiGetDeviceRegistryPropertyW.restype=_tp_wt.BOOL
    api.SetupDiDestroyDeviceInfoList.argtypes=[handle]
    api.SetupDiDestroyDeviceInfoList.restype=_tp_wt.BOOL
    getprop=getattr(api,"SetupDiGetDevicePropertyW",None)
    if getprop is not None:
        getprop.argtypes=[handle,pd,_tp_ct.POINTER(_UB_DEVPROPKEY),p_dword,_tp_ct.c_void_p,_tp_wt.DWORD,p_dword,_tp_wt.DWORD]
        getprop.restype=_tp_wt.BOOL
    cm.CM_Get_DevNode_Status.argtypes=[_tp_ct.POINTER(_tp_wt.ULONG),_tp_ct.POINTER(_tp_wt.ULONG),_tp_wt.DWORD,_tp_wt.ULONG]
    cm.CM_Get_DevNode_Status.restype=_tp_wt.DWORD
    cm.CM_Get_Parent.argtypes=[_tp_ct.POINTER(_tp_wt.DWORD),_tp_wt.DWORD,_tp_wt.ULONG]
    cm.CM_Get_Parent.restype=_tp_wt.DWORD
    # DEVPKEY_Device_BusReportedDeviceDesc: the product name the device itself reports.
    busdesc=_UB_DEVPROPKEY()
    busdesc.fmtid[:]=list(bytes.fromhex("7e940b54408bbc45a8a26a0b894cbda2"))  # {540b947e-8b40-45bc-a8a2-6a0b894cbda2}, little-endian
    busdesc.pid=4
    h=api.SetupDiGetClassDevsW(None,None,None,0x02|0x04)  # DIGCF_PRESENT | DIGCF_ALLCLASSES
    if h is None or h==_tp_ct.c_void_p(-1).value:
        raise OSError("장치 목록을 열 수 없습니다 (오류 %s)."%_tp_ct.get_last_error())
    def text(raw):
        return " ".join(x for x in raw.decode("utf-16-le",errors="replace").split("\0") if x).strip()
    def prop(info,num):
        buf=_tp_ct.create_string_buffer(4096)
        kind,size=_tp_wt.DWORD(),_tp_wt.DWORD()
        if not api.SetupDiGetDeviceRegistryPropertyW(h,_tp_ct.byref(info),num,_tp_ct.byref(kind),buf,len(buf),_tp_ct.byref(size)):
            if _tp_ct.get_last_error()!=122 or not 0<size.value<=1024*1024:return ""
            buf=_tp_ct.create_string_buffer(size.value)
            if not api.SetupDiGetDeviceRegistryPropertyW(h,_tp_ct.byref(info),num,_tp_ct.byref(kind),buf,len(buf),_tp_ct.byref(size)):return ""
        return text(buf.raw[:size.value])
    def bus(info):
        if getprop is None:return ""
        buf=_tp_ct.create_string_buffer(1024)
        kind,size=_tp_wt.DWORD(),_tp_wt.DWORD()
        try:
            if not getprop(h,_tp_ct.byref(info),_tp_ct.byref(busdesc),_tp_ct.byref(kind),buf,len(buf),_tp_ct.byref(size),0):return ""
        except Exception:return ""
        if kind.value!=0x12:return ""  # DEVPROP_TYPE_STRING
        return text(buf.raw[:min(size.value,len(buf))])
    nodes=[]
    try:
        index=0
        while True:
            info=_TP_DEVINFO()
            info.cbSize=_tp_ct.sizeof(info)
            if not api.SetupDiEnumDeviceInfo(h,index,_tp_ct.byref(info)):
                err=_tp_ct.get_last_error()
                if err==259:break  # ERROR_NO_MORE_ITEMS
                raise OSError("장치 조회 오류: %s"%err)
            index+=1
            instance=_tp_ct.create_unicode_buffer(1024)
            if not api.SetupDiGetDeviceInstanceIdW(h,_tp_ct.byref(info),instance,len(instance),None):continue
            dn=int(info.DevInst)
            status,problem=_tp_wt.ULONG(),_tp_wt.ULONG()
            ok=cm.CM_Get_DevNode_Status(_tp_ct.byref(status),_tp_ct.byref(problem),dn,0)==0
            parent=_tp_wt.DWORD()
            has_parent=cm.CM_Get_Parent(_tp_ct.byref(parent),dn,0)==0
            nodes.append(dict(inst=instance.value,dn=dn,parent=int(parent.value) if has_parent else None,
                              name=prop(info,12),desc=prop(info,0),hw=prop(info,1),compat=prop(info,2),service=prop(info,4),
                              cls=prop(info,7),drv=prop(info,9),mfg=prop(info,11),loc=prop(info,13),bus=bus(info),
                              status=int(status.value) if ok else None,problem=int(problem.value) if ok else 0))
            if nodes[-1]["cls"].upper()=="PORTS":
                try:nodes[-1]["port"]=_di_reg_values("SYSTEM\\CurrentControlSet\\Enum\\"+instance.value+"\\Device Parameters").get("PortName","")
                except Exception:nodes[-1]["port"]=""
    finally:
        api.SetupDiDestroyDeviceInfoList(h)
    return nodes

def _ub_driver_values(key):
    return _di_reg_values("SYSTEM\\CurrentControlSet\\Control\\Class\\"+key)

def _ub_collect():
    return _ub_build(_ub_read_nodes(),_ub_driver_values)
