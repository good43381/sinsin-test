# v4: read what this PC says about itself and compare it with _DI_MODELS.
# Read only: registry values, SetupAPI device list and display settings. Nothing is installed or changed.
import re as _di_re

_DI_SMBIOS_KEYS=("SystemManufacturer","SystemProductName","SystemFamily","SystemSKU","SystemVersion",
                 "BaseBoardManufacturer","BaseBoardProduct","BaseBoardVersion","BIOSVendor","BIOSVersion","BIOSReleaseDate")
# Model codes are looked for only in these; BIOS version strings hold random short tokens.
_DI_SMBIOS_MATCH=("SystemManufacturer","SystemProductName","SystemFamily","SystemSKU","SystemVersion",
                  "BaseBoardManufacturer","BaseBoardProduct")
_DI_SMBIOS_KO={"SystemManufacturer":"본체 제조사","SystemProductName":"본체 모델","SystemFamily":"제품군","SystemSKU":"SKU",
    "SystemVersion":"본체 버전","BaseBoardManufacturer":"메인보드 제조사","BaseBoardProduct":"메인보드 모델",
    "BaseBoardVersion":"메인보드 버전","BIOSVendor":"BIOS 제조사","BIOSVersion":"BIOS 버전","BIOSReleaseDate":"BIOS 날짜"}
_DI_LEVEL={2:"확인",1:"후보",0:"참고"}

def _di_code_regex(code):
    code=code.upper()
    out=[]
    prev=""
    for ch in code:
        if ch in "-_ ":
            if out and out[-1]!="[-_ ]?":out.append("[-_ ]?")
            prev=""
            continue
        if prev and (prev.isdigit()!=ch.isdigit()) and out[-1]!="[-_ ]?":out.append("[-_ ]?")
        out.append(_di_re.escape(ch))
        prev=ch
    return _di_re.compile(r"(?<![0-9A-Z])"+"".join(out)+r"(?![0-9A-Z])")

def _di_needs_brand(code):
    core=_di_re.sub(r"[^0-9A-Z]","",code.upper())
    return len(core)<4 or not any(c.isdigit() for c in core)

def _di_find_code(model,texts,together=False):
    """Return (code, text) when one of the model's codes stands as its own word in one of texts.
    together: the brand may be in any of the texts (SMBIOS fields); otherwise in the same text (a printer name)."""
    brands=_DI_BRAND.get(model["maker"],())
    whole=" | ".join(t or "" for t in texts).upper()
    for text in texts:
        up=(text or "").upper()
        if not up:continue
        context=whole if together else up
        for code in model["codes"]:
            if _di_needs_brand(code) and not any(_di_code_regex(b).search(context) for b in brands):continue
            if _di_code_regex(code).search(up):return code,text
    return None

def _di_pair(w,h):
    w,h=int(w),int(h)
    return (max(w,h),min(w,h))

def _di_facts(info):
    """Turn raw collected info into the values the matcher compares."""
    smb=info.get("smbios") or {}
    records=info.get("devices") or []
    touch=_tp_detect(records) if records else []
    touch_ics={r["ic"] for r in touch if r["known"]}
    usb={}
    names=[]
    for instance,friendly,desc,hardware,compat in records:
        ids=" ".join((instance,hardware)).upper()
        vm,pm=_TP_VID.search(ids),_TP_PID.search(ids)
        label=friendly or desc
        if vm:
            key=(vm.group(1).upper(),pm.group(1).upper() if pm else "")
            usb.setdefault(key,label or instance)
        up=instance.upper()
        if label and (up.startswith(("USB","HID","USBPRINT","SWD\\PRINTENUM","ROOT\\PRINTQUEUE","FTDIBUS","ACPI\\PNP0501"))
                      or "(COM" in label.upper()):
            names.append(label)
    for name,driver,port in info.get("printers") or []:
        names.append(name)
        if driver:names.append(driver)
    cpu=(info.get("cpu") or "").upper()
    return dict(smbios=smb,smbtexts=[smb.get(k,"") for k in _DI_SMBIOS_MATCH],cpu=cpu,
                res={_di_pair(w,h) for w,h,*_ in info.get("displays") or [] if w and h},
                second={_di_pair(w,h) for w,h,primary,*_ in info.get("displays") or [] if w and h and not primary},
                touch=touch,touch_ics=touch_ics,usb=usb,names=names,com=len(info.get("com") or ()))

def _di_judge(model,f):
    """Score one model. Returns None when it cannot be this device, else (level, score, reasons)."""
    reasons=[]
    if model["os"]!="Windows":return None
    # Values measured on a real unit: every pair must match, and the rest of the row must agree.
    # A generic board name is used by many makers, so it never decides alone.
    if model["smbios"] and all(f["smbios"].get(k,"").strip().upper()==v.strip().upper() for k,v in model["smbios"]):
        names=dict(model["smbios"])
        board=names.get("SystemProductName") or names.get("BaseBoardProduct") or ""
        reasons=["실측 본체 일치: "+" / ".join(v for k,v in model["smbios"] if k in ("SystemManufacturer","SystemProductName"))]
        differ=[]
        if model["cpu"]:
            if any(t.upper() in f["cpu"] for t in model["cpu"]):reasons.append("CPU "+model["cpu_label"])
            else:differ.append("CPU")
        if model["res"]:
            if f["res"]&set(model["res"]):reasons.append("화면 "+"/".join("%d×%d"%r for r in sorted(f["res"]&set(model["res"]))))
            else:differ.append("화면")
        if model["touch"]:
            hit=f["touch_ics"]&set(model["touch"])
            if hit:reasons.append("터치 IC "+"/".join(sorted(hit)))
            else:differ.append("터치 IC")
        if model["com"] and f["com"]:
            if f["com"]>=model["com"]:reasons.append("COM %d개"%f["com"])
            else:differ.append("COM 개수")
        same=[v for k,v in model["bios"] if f["smbios"].get(k,"").strip().upper()==v.strip().upper()]
        if same and len(same)==len(model["bios"]):reasons.append("BIOS "+" ".join(same)+" 같음")
        if differ:
            return 1,50,reasons+["같은 보드(%s)지만 %s 다름: 다른 업체 장비일 수 있음"%(board,", ".join(differ))]
        if model["verdict"]:reasons.append(model["verdict"])
        return 2,99,reasons
    for vid,pid in model["usb"]:
        hit=[k for k in f["usb"] if k[0]==vid and (not pid or k[1]==pid)]
        if hit:
            vid0,pid0=hit[0]
            if pid:return 2,90,["USB 장치 일치: VID "+vid0+" PID "+pid0]
            reasons.append("USB 제조사 일치: VID "+vid0+(" ("+f["usb"][hit[0]]+")" if f["usb"][hit[0]] else ""))
            return 1,40,reasons
    if model["kind"] in ("프린터","키오스크 프린터","호출기"):
        found=_di_find_code(model,f["names"])
        if found:return 2,80,["장치·프린터 이름에 '"+found[0]+"' 있음: "+found[1]]
        return None
    found=_di_find_code(model,f["smbtexts"],True)
    if found:return 2,95,["본체 정보에 '"+found[0]+"' 있음: "+found[1]]
    if model["kind"]=="보조 화면":
        hit=f["second"]&set(model["res"])
        if hit:
            w,h=sorted(hit)[0]
            reasons.append("보조 화면 %d×%d"%(w,h))
            if f["touch_ics"]&set(model["touch"]):reasons.append("터치 IC "+"/".join(sorted(f["touch_ics"]&set(model["touch"]))))
            return 1,4+len(reasons),reasons
        return None
    score=0
    cpu_hit=False
    if model["cpu"]:
        if not f["cpu"]:pass
        elif any(t.upper() in f["cpu"] for t in model["cpu"]):
            score+=3;cpu_hit=True;reasons.append("CPU "+model["cpu_label"])
        else:return None
    if model["res"]:
        hit=f["res"]&set(model["res"])
        if hit:
            w,h=sorted(hit)[-1];score+=2;reasons.append("화면 %d×%d"%(w,h))
        elif f["res"]:score-=2
    if model["touch"]:
        hit=f["touch_ics"]&set(model["touch"])
        if hit:score+=2;reasons.append("터치 IC "+"/".join(sorted(hit)))
        elif f["touch_ics"]:score-=1
    if model["com"] and f["com"]:
        if f["com"]>=model["com"]:score+=1;reasons.append("COM %d개"%f["com"])
        else:score-=1
    if score>=4 and len(reasons)>=2:return 1,score,reasons
    if cpu_hit:return 0,score,reasons  # same CPU only: shown as 참고
    return None

def _di_match(info,models=None):
    f=_di_facts(info)
    out=[]
    for m in models if models is not None else _DI_MODELS:
        j=_di_judge(m,f)
        if j:out.append(dict(model=m,level=j[0],score=j[1],reasons=j[2]))
    out.sort(key=lambda r:(-r["level"],-r["score"],r["model"]["maker"],r["model"]["name"]))
    # A generic VID row adds nothing once a named model of the same maker is confirmed.
    named={r["model"]["maker"] for r in out if r["level"]==2 and r["model"]["codes"] and r["model"]["kind"] in ("프린터","키오스크 프린터")}
    out=[r for r in out if not (r["model"]["codes"]==() and r["model"]["usb"] and r["model"]["maker"] in named)]
    return out,f

def _di_ident(model):
    """How far this program can tell the model, from the table alone."""
    if model["os"]=="Android":return "해당 없음 (Android)"
    if model["os"]!="Windows":return "식별 불가"
    if model["smbios"] or any(pid for vid,pid in model["usb"]):return "확인"
    if model["kind"] in ("프린터","키오스크 프린터","호출기"):return "이름으로 확인" if model["codes"] else ("제조사만" if model["usb"] else "식별 불가")
    if model["cpu"] or model["res"] or model["touch"]:return "후보 / 이름 확인" if model["codes"] else "후보"
    return "이름 있으면 확인" if model["codes"] else "정보 부족"

_DI_HIDE=("사용자 말","사용자 확인")

def _di_source(text):
    """v14 (user's request "사용자말은 안나오도록 지워줘"): the 출처 text without the parts that quote the user
    ('이름은 사용자 말 …', '모델명은 사용자 확인 …'). The data itself is not changed."""
    parts=[p.strip() for p in str(text or "").split(";")]
    return "; ".join(p for p in parts if p and not any(h in p for h in _DI_HIDE))

_DI_FIELD_NAMES=(("SystemManufacturer","본체 제조사"),("SystemProductName","본체 모델"),("BaseBoardManufacturer","보드 제조사"),
                 ("BaseBoardProduct","보드 모델"),("BIOSVendor","BIOS 제조사"),("BIOSVersion","BIOS 버전"),("BIOSReleaseDate","BIOS 날짜"))

def _di_detail(m):
    """v14 (user's request "장비목록에 실측장비더블클릭하면 내용나오도록해주고"): text for one 장비 목록 row."""
    names=dict(_DI_FIELD_NAMES)
    lines=[" ".join(x for x in (m["maker"],m["name"]) if x),
           "종류: "+(m["kind"] or "-"),
           "판정: "+_di_ident(m)]
    if m["codes"]:lines.append("모델명: "+", ".join(m["codes"]))
    if m["cpu_label"] or m["cpu"]:lines.append("CPU: "+(m["cpu_label"] or ", ".join(m["cpu"])))
    if m["screen"]:lines.append("화면: "+m["screen"])
    if m["res"]:lines.append("해상도: "+", ".join("%d×%d"%tuple(r) for r in m["res"]))
    if m["touch"]:lines.append("터치: "+", ".join(m["touch"]))
    if m["com"]:lines.append("COM 포트: %d개"%m["com"])
    if m["os"] and m["os"]!="Windows":lines.append("운영체제: "+m["os"])
    if m["printer"]:lines.append("프린터: "+m["printer"])
    cond=[(names.get(k,k),v) for k,v in tuple(m["smbios"])+tuple(m["bios"])]
    if cond or m["usb"]:
        lines+=["","확인 조건"]
        lines+=["  %s: %s"%(k,v) for k,v in cond]
        lines+=["  USB: %s%s"%(vid,":"+pid if pid else "") for vid,pid in m["usb"]]
    if m["note"]:lines+=["","메모",m["note"]]
    src=_di_source(m["source"])
    if src:lines+=["","출처",src]
    return "\n".join(lines)

def _di_summary(results):
    sure=[r for r in results if r["level"]==2 and r["model"]["kind"] not in ("프린터","키오스크 프린터","호출기","보조 화면")]
    maybe=[r for r in results if r["level"]==1 and r["model"]["kind"] not in ("프린터","키오스크 프린터","호출기","보조 화면")]
    if sure:
        r=sure[0]
        verdict=r["model"].get("verdict","")
        if verdict and verdict in r["reasons"]:
            return "확인",r["model"]["maker"]+" "+r["model"]["name"],verdict+". 근거: "+"; ".join(x for x in r["reasons"] if x!=verdict)
        return "확인",r["model"]["maker"]+" "+r["model"]["name"],"; ".join(r["reasons"])
    if maybe:
        top=maybe[0]["score"]
        best=[r for r in maybe if r["score"]==top]
        names=", ".join(r["model"]["maker"]+" "+r["model"]["name"] for r in best[:3])+(" 외 %d개"%(len(best)-3) if len(best)>3 else "")
        return "후보",names,"본체 정보에 모델명이 없어 추정한 결과입니다 ("+" · ".join(best[0]["reasons"])+"). PC 정보를 복사해 보내 주시면 확인으로 바꿀 수 있습니다."
    return "없음","등록된 본체와 일치하지 않음","아래 'PC 정보'를 복사해 보내 주시면 목록에 추가할 수 있습니다."

def _di_report(info,results):
    f=_di_facts(info)
    lines=["[신신엠엔씨-테스트 장비확인]"]
    state,title,why=_di_summary(results)
    lines.append("판정: "+state+" - "+title)
    for r in results[:12]:
        lines.append("  "+_DI_LEVEL[r["level"]]+" | "+r["model"]["maker"]+" "+r["model"]["name"]+" | "+"; ".join(r["reasons"]))
    lines.append("")
    for key in _DI_SMBIOS_KEYS:
        lines.append(_DI_SMBIOS_KO[key]+" ("+key+"): "+(f["smbios"].get(key) or "-"))
    lines.append("CPU: "+(info.get("cpu") or "-"))
    lines.append("Windows: "+(info.get("os") or "-"))
    for w,h,primary,name in info.get("displays") or []:
        lines.append("화면: %d×%d%s %s"%(w,h," (주 화면)" if primary else "",name))
    lines.append("COM 포트: "+(", ".join(info.get("com") or ()) or "없음"))
    for r in f["touch"]:
        lines.append("터치: "+r["ic"]+" VID "+r["vid"]+" PID "+r["pid"]+" "+" / ".join(r["names"]))
    for name,driver,port in info.get("printers") or []:
        lines.append("프린터: "+name+" | 드라이버 "+(driver or "-")+" | 포트 "+(port or "-"))
    for (vid,pid),name in sorted(f["usb"].items())[:80]:
        lines.append("USB/HID: VID "+vid+" PID "+(pid or "-")+" "+(name or ""))
    if info.get("usbcheck"):
        lines.append("")
        lines.extend(_ub_report_lines(info["usbcheck"]))
    if info.get("disks"):
        lines.append("")
        lines.extend(_hd_report_lines(info["disks"]))
    for e in info.get("errors") or []:
        lines.append("읽기 오류: "+e)
    return "\n".join(lines)

# ---------------- Windows reading ----------------
class _DI_DISPLAY_DEVICE(_tp_ct.Structure):
    _fields_=[("cb",_tp_wt.DWORD),("DeviceName",_tp_wt.WCHAR*32),("DeviceString",_tp_wt.WCHAR*128),
              ("StateFlags",_tp_wt.DWORD),("DeviceID",_tp_wt.WCHAR*128),("DeviceKey",_tp_wt.WCHAR*128)]

class _DI_DEVMODE(_tp_ct.Structure):
    _fields_=[("dmDeviceName",_tp_wt.WCHAR*32),("dmSpecVersion",_tp_wt.WORD),("dmDriverVersion",_tp_wt.WORD),
              ("dmSize",_tp_wt.WORD),("dmDriverExtra",_tp_wt.WORD),("dmFields",_tp_wt.DWORD),
              ("dmPositionX",_tp_wt.LONG),("dmPositionY",_tp_wt.LONG),("dmDisplayOrientation",_tp_wt.DWORD),
              ("dmDisplayFixedOutput",_tp_wt.DWORD),("dmColor",_tp_ct.c_short),("dmDuplex",_tp_ct.c_short),
              ("dmYResolution",_tp_ct.c_short),("dmTTOption",_tp_ct.c_short),("dmCollate",_tp_ct.c_short),
              ("dmFormName",_tp_wt.WCHAR*32),("dmLogPixels",_tp_wt.WORD),("dmBitsPerPel",_tp_wt.DWORD),
              ("dmPelsWidth",_tp_wt.DWORD),("dmPelsHeight",_tp_wt.DWORD),("dmDisplayFlags",_tp_wt.DWORD),
              ("dmDisplayFrequency",_tp_wt.DWORD),("dmICMMethod",_tp_wt.DWORD),("dmICMIntent",_tp_wt.DWORD),
              ("dmMediaType",_tp_wt.DWORD),("dmDitherType",_tp_wt.DWORD),("dmReserved1",_tp_wt.DWORD),
              ("dmReserved2",_tp_wt.DWORD),("dmPanningWidth",_tp_wt.DWORD),("dmPanningHeight",_tp_wt.DWORD)]

# v8: the 32-bit exe reads the 64-bit registry view on 64-bit Windows (KEY_WOW64_64KEY; ignored on 32-bit Windows).
_DI_KEY_VIEW=0x0100

def _di_reg_values(path):
    import winreg
    out={}
    try:key=winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,path,0,winreg.KEY_READ|_DI_KEY_VIEW)
    except OSError:return out
    try:
        i=0
        while True:
            try:name,value,kind=winreg.EnumValue(key,i)
            except OSError:break
            i+=1
            if isinstance(value,(str,int)):out[name]=str(value).strip()
    finally:winreg.CloseKey(key)
    return out

def _di_printers():
    import winreg
    base=r"SYSTEM\CurrentControlSet\Control\Print\Printers"
    out=[]
    try:key=winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,base,0,winreg.KEY_READ|_DI_KEY_VIEW)
    except OSError:return out
    try:
        i=0
        while True:
            try:name=winreg.EnumKey(key,i)
            except OSError:break
            i+=1
            v=_di_reg_values(base+"\\"+name)
            out.append((name,v.get("Printer Driver",""),v.get("Port","")))
    finally:winreg.CloseKey(key)
    return out

def _di_displays():
    u=_tp_ct.WinDLL("user32",use_last_error=True)
    u.EnumDisplayDevicesW.argtypes=[_tp_wt.LPCWSTR,_tp_wt.DWORD,_tp_ct.POINTER(_DI_DISPLAY_DEVICE),_tp_wt.DWORD]
    u.EnumDisplayDevicesW.restype=_tp_wt.BOOL
    u.EnumDisplaySettingsW.argtypes=[_tp_wt.LPCWSTR,_tp_wt.DWORD,_tp_ct.POINTER(_DI_DEVMODE)]
    u.EnumDisplaySettingsW.restype=_tp_wt.BOOL
    out=[]
    for i in range(16):
        dev=_DI_DISPLAY_DEVICE()
        dev.cb=_tp_ct.sizeof(dev)
        if not u.EnumDisplayDevicesW(None,i,_tp_ct.byref(dev),0):break
        if not dev.StateFlags&0x1:continue  # DISPLAY_DEVICE_ATTACHED_TO_DESKTOP
        mode=_DI_DEVMODE()
        mode.dmSize=_tp_ct.sizeof(mode)
        if u.EnumDisplaySettingsW(dev.DeviceName,0xFFFFFFFF,_tp_ct.byref(mode)):  # ENUM_CURRENT_SETTINGS
            mon=_DI_DISPLAY_DEVICE()
            mon.cb=_tp_ct.sizeof(mon)
            label=dev.DeviceString
            if u.EnumDisplayDevicesW(dev.DeviceName,0,_tp_ct.byref(mon),0) and mon.DeviceString:label=mon.DeviceString
            out.append((int(mode.dmPelsWidth),int(mode.dmPelsHeight),bool(dev.StateFlags&0x4),label))
    return out

def _di_collect():
    info=dict(smbios={},cpu="",os="",displays=[],com=[],printers=[],devices=[],usbcheck=[],disks=[],errors=[])
    def part(name,fn):
        try:return fn()
        except Exception as exc:
            info["errors"].append(name+": "+str(exc))
    bios=part("본체 정보",lambda:_di_reg_values(r"HARDWARE\DESCRIPTION\System\BIOS")) or {}
    info["smbios"]={k:bios[k] for k in _DI_SMBIOS_KEYS if bios.get(k)}
    cpu=part("CPU",lambda:_di_reg_values(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")) or {}
    info["cpu"]=" ".join(cpu.get("ProcessorNameString","").split())
    nt=part("Windows",lambda:_di_reg_values(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion")) or {}
    build=nt.get("CurrentBuild","")
    product=nt.get("ProductName","")
    if build.isdigit() and int(build)>=22000:product=product.replace("Windows 10","Windows 11")
    info["os"]=" ".join(x for x in (product,nt.get("DisplayVersion",""),("빌드 "+build) if build else "") if x)
    try:info["os"]=(info["os"]+" · " if info["os"] else "")+"%d비트"%_ds_os_bits()
    except Exception:pass
    info["displays"]=part("화면",_di_displays) or []
    com=part("COM 포트",lambda:_di_reg_values(r"HARDWARE\DEVICEMAP\SERIALCOMM")) or {}
    info["com"]=sorted({v for v in com.values() if v.upper().startswith("COM")},key=lambda c:(len(c),c))
    info["printers"]=part("프린터",_di_printers) or []
    info["devices"]=part("장치 목록",_tp_device_records) or []
    # v10: USB 체크 (state and driver of each plugged-in USB device)
    info["usbcheck"]=part("USB 장치",_ub_collect) or []
    # v10: 디스크 (model, size, health of each physical disk)
    info["disks"]=part("하드디스크",_hd_collect) or []
    return info
