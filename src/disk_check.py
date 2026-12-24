# v10: 디스크. Model, maker, size, SSD/HDD, bus, serial and firmware of each physical disk, and its health from
# S.M.A.R.T. (SATA) or the NVMe health log. Read only: DeviceIoControl queries that read; nothing is written to a disk.
# A disk does not record when it was made, so the age shown is its power-on hours and power cycles.
# Only modules the frozen exe already carries (ctypes, re, struct).
import struct as _hd_struct

_HD_BUS={1:"SCSI",2:"ATAPI",3:"ATA",4:"1394",6:"Fibre",7:"USB",8:"RAID",9:"iSCSI",10:"SAS",11:"SATA",12:"SD 카드",13:"MMC",
         14:"가상",15:"가상",16:"저장소 공간",17:"NVMe",18:"SCM",19:"UFS"}
# Model prefixes -> maker. Only well-known names; others show the vendor field or '확인 불가'.
_HD_MAKERS=(("SAMSUNG","Samsung"),("WDC","Western Digital"),("WD ","Western Digital"),("WESTERN DIGITAL","Western Digital"),
            ("ST","Seagate"),("SEAGATE","Seagate"),("TOSHIBA","Toshiba"),("KIOXIA","KIOXIA"),("HGST","HGST(Hitachi)"),
            ("HITACHI","Hitachi"),("KINGSTON","Kingston"),("SANDISK","SanDisk"),("CRUCIAL","Crucial"),("CT","Crucial"),
            ("MICRON","Micron"),("INTEL","Intel"),("SK HYNIX","SK hynix"),("HFS","SK hynix"),("HFM","SK hynix"),
            ("LITEON","LITE-ON"),("LITE-ON","LITE-ON"),("ADATA","ADATA"),("TRANSCEND","Transcend"),("TS","Transcend"),
            ("LEXAR","Lexar"),("APACER","Apacer"),("NETAC","Netac"),("PHISON","Phison"),("SPCC","Silicon Power"),
            ("PATRIOT","Patriot"),("PNY","PNY"),("FORESEE","FORESEE"),("BIWIN","BIWIN"),("KINGSPEC","KingSpec"),
            ("HIKVISION","Hikvision"),("TEAM","TeamGroup"),("MAXTOR","Maxtor"),("FUJITSU","Fujitsu"),("LENOVO","Lenovo"))
_HD_ATTR={1:"읽기 오류율",3:"회전 시작 시간",4:"시작/정지 횟수",5:"재할당된 섹터",7:"탐색 오류율",9:"사용 시간",10:"회전 재시도",
          12:"전원 켠 횟수",169:"남은 수명",170:"예비 블록",171:"쓰기 실패",172:"지우기 실패",173:"평균 지우기 횟수",
          174:"갑작스런 전원 차단",177:"웨어 레벨링",181:"쓰기 실패 합계",182:"지우기 실패 합계",183:"SATA 속도 낮춤",
          184:"종단 간 오류",187:"수정 불가 오류",188:"명령 시간 초과",190:"공기 온도",191:"충격 감지",192:"비상 정지",
          193:"헤드 로드 횟수",194:"온도",195:"ECC 복구",196:"재할당 이벤트",197:"대기 중 불량 섹터",198:"수정 불가 섹터",
          199:"케이블 CRC 오류",200:"쓰기 오류율",202:"남은 수명(%)",231:"SSD 남은 수명",232:"예비 블록 남음",
          233:"미디어 마모",241:"총 쓰기",242:"총 읽기"}
_HD_LIFE=(231,233,202,169,177)    # SSD life attributes; the normalized value is the percent left
_HD_STATE=("정상","주의","위험","확인 불가")

def _hd_text(raw,offset):
    if not offset or offset>=len(raw):return ""
    end=raw.find(b"\0",offset)
    return raw[offset:end if end>=0 else len(raw)].decode("ascii",errors="replace").strip()

def _hd_parse_descriptor(raw):
    """STORAGE_DEVICE_DESCRIPTOR -> vendor, model, firmware, serial, bus, removable."""
    if len(raw)<36:raise ValueError("짧은 응답")
    removable=bool(raw[10])
    v,p,r,s,bus=_hd_struct.unpack_from("<5I",raw,12)
    vendor=_hd_text(raw,v)
    model=_hd_text(raw,p)
    if vendor and vendor.upper() not in ("ATA","NVME","(STANDARD DISK DRIVES)") and not model.upper().startswith(vendor.upper()):
        model=(vendor+" "+model).strip()
    return dict(vendor=vendor,model=model,firmware=_hd_text(raw,r),serial=_hd_text(raw,s).strip(". "),bus=_HD_BUS.get(bus,"기타(%d)"%bus),
                busno=bus,removable=removable)

def _hd_maker(model,vendor=""):
    up=(model or "").upper().strip()
    for prefix,name in _HD_MAKERS:
        if up.startswith(prefix):
            # 'ST' and 'TS' and 'CT' are short: Seagate ST + digits, Transcend TS + digits, Crucial CT + digits
            if prefix in ("ST","TS","CT") and not _tp_re.match(prefix+r"\d",up):continue
            return name
    v=(vendor or "").strip()
    return v if v and v.upper() not in ("ATA","NVME") else ""

def _hd_parse_ata(data,thresholds=None):
    """SMART READ DATA sector (512 bytes) -> attributes [(id,name,current,worst,threshold,raw)]."""
    thr={}
    if thresholds and len(thresholds)>=362:
        for i in range(30):
            a=2+i*12
            if thresholds[a]:thr[thresholds[a]]=thresholds[a+1]
    out=[]
    if not data or len(data)<362:return out
    for i in range(30):
        a=2+i*12
        aid=data[a]
        if not aid:continue
        cur,worst=data[a+3],data[a+4]
        raw=int.from_bytes(bytes(data[a+5:a+11]),"little")
        out.append((aid,_HD_ATTR.get(aid,"속성 %d"%aid),cur,worst,thr.get(aid),raw))
    return out

def _hd_smart_from_ata(attrs,predict=None):
    by={a[0]:a for a in attrs}
    def raw(i,mask=0xFFFFFFFF):
        return by[i][5]&mask if i in by else None
    temp=None
    for i in (194,190):
        if i in by:
            t=by[i][5]&0xFF
            if 0<t<120:
                temp=t
                break
    life=life_from=None
    for i in _HD_LIFE:
        if i in by and 0<=by[i][2]<=100:
            life,life_from=by[i][2],"속성 %d %s"%(i,_HD_ATTR.get(i,""))
            break
    failing=[a for a in attrs if a[4] and a[2]<=a[4]]
    return dict(source="SMART",attrs=attrs,hours=raw(9),cycles=raw(12),temp=temp,realloc=raw(5),pending=raw(197),
                uncorrect=raw(198) if 198 in by else raw(187),crc=raw(199),life=life,life_from=life_from,
                failing=[a[1]+" (%d≤%d)"%(a[2],a[4]) for a in failing],predict=predict,media_errors=None,crit=None,
                spare=None,spare_thr=None,unsafe=raw(174),thresholds=any(a[4] is not None for a in attrs))

def _hd_smart_from_nvme(log):
    """NVMe SMART / Health Information log page (512 bytes)."""
    if not log or len(log)<192:return None
    def u128(a):return int.from_bytes(bytes(log[a:a+16]),"little")
    kelvin=log[1]|(log[2]<<8)
    used=log[5]
    return dict(source="NVMe",attrs=[],crit=log[0],temp=kelvin-273 if 200<kelvin<500 else None,spare=log[3],spare_thr=log[4],
                life=max(0,100-used),life_from="NVMe 사용률 %d%%"%used,written=u128(48)*512000,read=u128(32)*512000,
                cycles=u128(112),hours=u128(128),unsafe=u128(144),media_errors=u128(160),realloc=None,pending=None,
                uncorrect=None,crc=None,failing=[],predict=None,thresholds=False)

def _hd_judge(disk):
    """(state index into _HD_STATE, reasons). Reasons say why, in plain words."""
    sm=disk.get("smart")
    if not sm:
        return 3,[disk.get("why") or "이 하드디스크는 상태 값을 알려 주지 않습니다."]
    bad,warn=[],[]
    if sm.get("predict"):bad.append("하드디스크가 스스로 고장 예측 신호를 보냈습니다.")
    if sm.get("failing"):bad.append("기준값 아래로 떨어진 항목: "+", ".join(sm["failing"]))
    crit=sm.get("crit") or 0
    if crit&~0x02:bad.append("NVMe 경고 신호(값 %d)가 켜져 있습니다."%crit)
    if crit&0x02:warn.append("NVMe 온도 경고가 켜져 있습니다.")
    if sm.get("spare") is not None and sm.get("spare_thr") and sm["spare"]<sm["spare_thr"]:bad.append("예비 공간이 기준보다 적습니다 (%d%%)."%sm["spare"])
    life=sm.get("life")
    if life is not None:
        if life<=10:bad.append("SSD 남은 수명이 %d%%입니다."%life)
        elif life<=30:warn.append("SSD 남은 수명이 %d%%입니다."%life)
    for key,label in (("realloc","재할당된 섹터"),("pending","대기 중 불량 섹터"),("uncorrect","수정 불가 섹터"),("media_errors","미디어 오류")):
        n=sm.get(key)
        if n:
            (bad if key=="pending" and n>=50 or key=="realloc" and n>=100 else warn).append("%s %s개"%(label,format(n,",")))
    t=sm.get("temp")
    if t is not None:
        hot=70 if sm.get("source")=="NVMe" else 60
        if t>=hot+10:bad.append("온도가 %d°C로 높습니다."%t)
        elif t>=hot:warn.append("온도가 %d°C로 높은 편입니다."%t)
    if bad:return 2,bad+warn
    if warn:return 1,warn
    return 0,["확인한 항목에 문제가 없습니다."]

def _hd_size(n):
    if not n:return "-"
    for unit,div in (("TB",1000**4),("GB",1000**3),("MB",1000**2)):
        if n>=div:
            v=n/div
            return ("%.1f %s"%(v,unit)).replace(".0 "," ") if v<100 else "%d %s"%(round(v),unit)
    return "%d B"%n

def _hd_hours(h):
    if h is None:return "확인 불가"
    days=h/24
    if h<24:return "%s시간"%format(h,",")
    span="약 %.1f년"%(days/365) if days>=365 else "약 %d개월"%max(1,round(days/30)) if days>=30 else "약 %d일"%round(days)
    return "%s시간 (24시간 켰다면 %s)"%(format(h,","),span)

def _hd_kind(disk):
    ssd=disk.get("ssd")
    kind="SSD" if ssd else "HDD" if ssd is False else "종류 미상"
    return kind+" ("+disk.get("bus","?")+")"

def _hd_summary(disk):
    letters=disk.get("letters") or []
    where=(", ".join(letters)+(" · Windows" if disk.get("system") else "")) if letters else "드라이브 문자 없음"
    return " · ".join((_HD_STATE[disk["state"]],_hd_kind(disk),_hd_size(disk.get("size")),where))

def _hd_why(disk):
    return " · ".join(r.rstrip(".") for r in disk["reasons"])

def _hd_items(disk):
    """(label, value) lines shown under a disk."""
    sm=disk.get("smart") or {}
    na="확인 불가"
    rows=[("상태",_HD_STATE[disk["state"]]+" - "+_hd_why(disk)),
          ("제조사",disk.get("maker") or na),("모델",disk.get("model") or na),("용량",_hd_size(disk.get("size"))),
          ("종류·연결",_hd_kind(disk)),("시리얼",disk.get("serial") or na),("펌웨어",disk.get("firmware") or na),
          ("드라이브",", ".join(disk.get("letters") or ())+(" (Windows 설치)" if disk.get("system") else "") if disk.get("letters") else "없음"),
          ("사용 시간",_hd_hours(sm.get("hours"))),
          ("전원 켠 횟수",format(sm["cycles"],",")+"회" if sm.get("cycles") is not None else na),
          ("온도","%d°C"%sm["temp"] if sm.get("temp") is not None else na)]
    if disk.get("ssd") is not False:
        rows.append(("SSD 남은 수명",("약 %d%% (%s)"%(sm["life"],sm["life_from"])) if sm.get("life") is not None else na))
    if sm.get("source")=="NVMe":
        rows.append(("미디어 오류",format(sm["media_errors"],",")+"개"))
        rows.append(("예비 공간","%d%% (기준 %d%%)"%(sm["spare"],sm["spare_thr"])))
        if sm.get("written"):rows.append(("총 쓰기",_hd_size(sm["written"])))
    else:
        for key,label in (("realloc","재할당된 섹터"),("pending","대기 중 불량 섹터"),("uncorrect","수정 불가 섹터"),("crc","케이블 CRC 오류")):
            rows.append((label,format(sm[key],",")+"개" if sm.get(key) is not None else na))
    if sm.get("unsafe") is not None:rows.append(("갑작스런 전원 차단",format(sm["unsafe"],",")+"회"))
    rows.append(("읽은 방법",{"SMART":"S.M.A.R.T."+(" + 기준값" if sm.get("thresholds") else " (기준값은 관리자 권한 필요)"),
                             "NVMe":"NVMe 상태 기록"}.get(sm.get("source"),disk.get("why") or na)))
    return rows

def _hd_detail(disk):
    lines=["하드디스크 %d: %s"%(disk["index"],disk.get("model") or "이름 없음")]
    lines+=["%s: %s"%(a,b) for a,b in _hd_items(disk)]
    attrs=(disk.get("smart") or {}).get("attrs") or []
    if attrs:
        lines.append("")
        lines.append("S.M.A.R.T. 속성 (번호 이름: 현재/최저/기준 · 원래 값)")
        for aid,name,cur,worst,thr,raw in attrs:
            lines.append("  %3d %s: %d/%d/%s · %s"%(aid,name,cur,worst,"-" if thr is None else thr,format(raw,",")))
    return "\n".join(lines)

def _hd_report_lines(disks):
    out=["하드디스크: %d개"%len(disks)]
    for d in disks:
        sm=d.get("smart") or {}
        out.append("  하드디스크 %d | %s | %s | %s | 시리얼 %s | 펌웨어 %s"%(d["index"],d.get("model") or "-",_hd_summary(d),d.get("maker") or "-",
                                                                d.get("serial") or "-",d.get("firmware") or "-"))
        bits=[]
        if sm.get("hours") is not None:bits.append("사용 %s시간"%format(sm["hours"],","))
        if sm.get("cycles") is not None:bits.append("전원 %s회"%format(sm["cycles"],","))
        if sm.get("temp") is not None:bits.append("%d°C"%sm["temp"])
        if sm.get("life") is not None:bits.append("수명 %d%%"%sm["life"])
        for key,label in (("realloc","재할당"),("pending","대기"),("uncorrect","수정불가"),("media_errors","미디어오류")):
            if sm.get(key) is not None:bits.append("%s %d"%(label,sm[key]))
        out.append("      "+(" · ".join(bits) if bits else "상태 값 없음")+" | "+_hd_why(d))
    return out

def _hd_finish(disk):
    disk["maker"]=_hd_maker(disk.get("model"),disk.get("vendor"))
    if disk.get("ssd") is None:
        if disk.get("busno")==17:disk["ssd"]=True
        elif "SSD" in (disk.get("model") or "").upper():disk["ssd"]=True
    disk["state"],disk["reasons"]=_hd_judge(disk)
    return disk

# ---------------- Windows reading ----------------
_HD_IOCTL_QUERY=0x002D1400        # IOCTL_STORAGE_QUERY_PROPERTY
_HD_IOCTL_PREDICT=0x002D1100      # IOCTL_STORAGE_PREDICT_FAILURE
_HD_IOCTL_NUMBER=0x002D1080       # IOCTL_STORAGE_GET_DEVICE_NUMBER
_HD_IOCTL_GEOMETRY=0x000700A0     # IOCTL_DISK_GET_DRIVE_GEOMETRY_EX
_HD_IOCTL_SMART_READ=0x0007C088   # SMART_RCV_DRIVE_DATA (needs a read/write handle: administrator)

class _HDWin:
    """Thin DeviceIoControl wrapper; tests replace it."""
    def __init__(self):
        k=_tp_ct.WinDLL("kernel32",use_last_error=True)
        k.CreateFileW.argtypes=[_tp_wt.LPCWSTR,_tp_wt.DWORD,_tp_wt.DWORD,_tp_ct.c_void_p,_tp_wt.DWORD,_tp_wt.DWORD,_tp_wt.HANDLE]
        k.CreateFileW.restype=_tp_wt.HANDLE
        k.DeviceIoControl.argtypes=[_tp_wt.HANDLE,_tp_wt.DWORD,_tp_ct.c_void_p,_tp_wt.DWORD,_tp_ct.c_void_p,_tp_wt.DWORD,
                                    _tp_ct.POINTER(_tp_wt.DWORD),_tp_ct.c_void_p]
        k.DeviceIoControl.restype=_tp_wt.BOOL
        k.CloseHandle.argtypes=[_tp_wt.HANDLE]
        k.CloseHandle.restype=_tp_wt.BOOL
        k.GetLogicalDrives.restype=_tp_wt.DWORD
        k.GetDriveTypeW.argtypes=[_tp_wt.LPCWSTR]
        k.GetDriveTypeW.restype=_tp_wt.UINT
        self.k=k
    def open(self,path,write=False):
        access=0xC0000000 if write else 0   # GENERIC_READ|GENERIC_WRITE only for SMART commands
        h=self.k.CreateFileW(path,access,3,None,3,0,None)   # share read+write, OPEN_EXISTING
        if h is None or h==_tp_ct.c_void_p(-1).value:return None
        return h
    def close(self,h):self.k.CloseHandle(h)
    def ioctl(self,h,code,inbuf,outsize):
        out=_tp_ct.create_string_buffer(outsize)
        got=_tp_wt.DWORD()
        src=_tp_ct.create_string_buffer(bytes(inbuf),len(inbuf)) if inbuf else None
        ok=self.k.DeviceIoControl(h,code,src,len(inbuf) if inbuf else 0,out,outsize,_tp_ct.byref(got),None)
        return out.raw[:got.value] if ok else None
    def letters(self):
        mask=self.k.GetLogicalDrives()
        return [chr(65+i) for i in range(26) if mask>>i&1 and self.k.GetDriveTypeW(chr(65+i)+":\\") in (2,3)]
    def windows_letter(self):
        buf=_tp_ct.create_unicode_buffer(260)
        _tp_ct.WinDLL("kernel32").GetWindowsDirectoryW(buf,260)
        return (buf.value[:1] or "C").upper()

def _hd_query(win,h,prop,outsize=1024):
    return win.ioctl(h,_HD_IOCTL_QUERY,_hd_struct.pack("<II4x",prop,0),outsize)

def _hd_ata_command(win,h,feature,drive):
    """SMART_RCV_DRIVE_DATA with SENDCMDINPARAMS (pack 1); returns the 512-byte sector or None."""
    regs=bytes((feature,1,1,0x4F,0xC2,0xA0|((drive&1)<<4),0xB0,0))
    inp=_hd_struct.pack("<I",512)+regs+bytes((drive&0xFF,0,0,0))+bytes(16)+b"\0"
    out=win.ioctl(h,_HD_IOCTL_SMART_READ,inp[:32],16+512)
    return out[16:16+512] if out and len(out)>=16+362 else None

def _hd_nvme_log(win,h):
    """IOCTL_STORAGE_QUERY_PROPERTY, StorageDeviceProtocolSpecificProperty, NVMe health log page 2."""
    spec=_hd_struct.pack("<10I",3,2,2,0,40,512,0,0,0,0)   # NVMe, log page, page 2, offset 40, length 512
    inp=_hd_struct.pack("<II",50,0)+spec+bytes(512)
    out=win.ioctl(h,_HD_IOCTL_QUERY,inp,len(inp))
    if not out or len(out)<48:return None
    version,size=_hd_struct.unpack_from("<II",out,0)
    offset,length=_hd_struct.unpack_from("<II",out,8+16)
    if version!=48 or size!=48 or length<192 or 8+offset+length>len(out):return None
    return out[8+offset:8+offset+length]

def _hd_read_disk(win,index,admin):
    path="\\\\.\\PhysicalDrive%d"%index
    h=win.open(path)
    if h is None:return None
    disk=dict(index=index,ssd=None,size=None,smart=None,letters=[],system=False,why="")
    try:
        raw=_hd_query(win,h,0)
        if not raw:return None
        disk.update(_hd_parse_descriptor(raw))
        pen=_hd_query(win,h,7,12)   # DEVICE_SEEK_PENALTY_DESCRIPTOR
        if pen and len(pen)>=9:disk["ssd"]=not pen[8]
        geo=win.ioctl(h,_HD_IOCTL_GEOMETRY,b"",256)
        if geo and len(geo)>=32:disk["size"]=_hd_struct.unpack_from("<q",geo,24)[0]
        if disk["busno"]==17:
            log=_hd_nvme_log(win,h)
            disk["smart"]=_hd_smart_from_nvme(log) if log else None
            if not disk["smart"]:disk["why"]="NVMe 상태 기록을 읽지 못했습니다"+("." if admin else " (관리자 권한으로 열면 읽힐 수 있습니다).")
        else:
            pf=win.ioctl(h,_HD_IOCTL_PREDICT,b"",516)
            data=thr=None
            predict=None
            if pf and len(pf)>=4+362:
                predict=bool(_hd_struct.unpack_from("<I",pf,0)[0])
                if any(pf[6:6+12*30]):data=pf[4:4+512]
            if admin:
                hw=win.open(path,True)
                if hw is not None:
                    try:
                        # On a PhysicalDrive handle the disk driver sends the command to this disk; target 0.
                        data=_hd_ata_command(win,hw,0xD0,0) or data
                        thr=_hd_ata_command(win,hw,0xD1,0)
                    finally:win.close(hw)
            attrs=_hd_parse_ata(data,thr)
            if attrs:disk["smart"]=_hd_smart_from_ata(attrs,predict)
            elif predict:disk["smart"]=dict(source="SMART",attrs=[],predict=True,failing=[],thresholds=False)
            else:
                disk["why"]=("USB로 연결된 하드디스크는 상태 값을 대부분 알려 주지 않습니다." if disk["busno"]==7 else
                             "S.M.A.R.T. 값을 읽지 못했습니다"+("." if admin else " (관리자 권한으로 열면 읽힐 수 있습니다)."))
    finally:
        win.close(h)
    return disk

def _hd_collect(win=None,admin=None):
    win=win or _HDWin()
    if admin is None:admin=_cl_is_admin()
    disks=[]
    for i in range(32):
        try:d=_hd_read_disk(win,i,admin)
        except Exception as exc:
            d=None
            disks.append(_hd_finish(dict(index=i,model="",ssd=None,smart=None,letters=[],system=False,bus="?",busno=0,
                                         why="읽기 오류: %s"%exc)))
        if d:disks.append(d)
    try:
        sysletter=win.windows_letter()
        for letter in win.letters():
            h=win.open("\\\\.\\%s:"%letter)
            if h is None:continue
            try:num=win.ioctl(h,_HD_IOCTL_NUMBER,b"",12)
            finally:win.close(h)
            if not num or len(num)<12:continue
            dtype,dnum,part=_hd_struct.unpack("<III",num[:12])
            for d in disks:
                if d["index"]==dnum and dtype==7:   # FILE_DEVICE_DISK
                    d["letters"].append(letter+":")
                    if letter==sysletter:d["system"]=True
    except Exception:pass
    for d in disks:_hd_finish(d)
    return disks
