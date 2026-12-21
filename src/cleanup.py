"""Conservative cleanup. No integration with disk-map selection or custom paths."""
_CL_GROUPS=("임시파일 전체","다운로드 폴더")
_CL_AGES={"전체 기간":0,"1일 이상":1,"7일 이상":7,"30일 이상":30,"90일 이상":90}
_CL_TEMP=frozenset(("tmp","temp","cache"))
_CL_DATA=frozenset(("pdf","txt","csv","jpg","jpeg","png","gif","webp","mp3","mp4","mov","wav"))
_CL_BLOCK=frozenset(("exe com dll sys msi msp mst msix msixbundle appx appxbundle appinstaller scr ocx "
    "cpl drv acm ax mui inf cat cab msu iso imz img wim esd vhd vhdx bin dat ini config xml manifest "
    "bat cmd ps1 psm1 psd1 ps1xml psc1 psc2 vbs vbe vba wsf wsh ws js jse hta php jar class py pyc pyw "
    "reg lnk url scf application appref-ms msc gadget chm pif sct xll sh bash pl rb apk "
    "zip gz tar rar 7z bz2 xz db mdb accdb sqlite sqlite3 db3 bak sql mdf ldf dbf dbx "
    "xls xlsx xlsm doc docx docm ppt pptx pptm hwp hwpx").split())
_CL_DENY=("setup","installer","uninstall","윈도우설치","설치파일","driverpack","msiexec","windowsupdate")
_CL_BADATTR=0x1|0x2|0x4|0x400|0x1000|0x4000|0x40000|0x400000
def _cl_file_mask(kind):
    # v9: hidden/system files are normal inside the three temp places; read-only, links and cloud files still stay.
    return _CL_BADATTR&~0x6 if kind in (0,6,2) else _CL_BADATTR

def _cl_key(s):
    return _ds_os.path.normcase(_ds_os.path.normpath(s))
def _cl_root(kind):
    """Windows known folders only. Do not trust arbitrary TEMP settings or scan targets."""
    if kind not in (0,1,2,3,4,5,6) or _ds_os.name!="nt":raise OSError("이 기능은 Windows에서 사용할 수 있습니다.")
    path=_ds_os.path
    shell=_ds_ct.WinDLL("shell32",use_last_error=True)
    ole=_ds_ct.WinDLL("ole32",use_last_error=True)
    kernel=_ds_ct.WinDLL("kernel32",use_last_error=True)
    void=_ds_ct.c_void_p
    ole.CLSIDFromString.argtypes=[_ds_ct.c_wchar_p,void]
    ole.CLSIDFromString.restype=_ds_ct.c_long
    ole.CoTaskMemFree.argtypes=[void]
    ole.CoTaskMemFree.restype=None
    shell.SHGetKnownFolderPath.argtypes=[void,_ds_ct.c_uint32,void,_ds_ct.POINTER(void)]
    shell.SHGetKnownFolderPath.restype=_ds_ct.c_long
    def get(uid):
        guid=(_ds_ct.c_uint32*4)()
        addr=void()
        if ole.CLSIDFromString("{"+uid+"}",guid)!=0:raise OSError("기본 폴더 확인 실패")
        try:
            if shell.SHGetKnownFolderPath(guid,0,None,_ds_ct.byref(addr)) or not addr.value:
                raise OSError("사용자 기본 폴더를 확인하지 못했습니다.")
            return path.normpath(_ds_ct.wstring_at(addr))
        finally:
            if addr.value:ole.CoTaskMemFree(addr)
    winbuf=_ds_ct.create_unicode_buffer(32768)
    kernel.GetWindowsDirectoryW.argtypes=[_ds_ct.c_wchar_p,_ds_ct.c_uint]
    kernel.GetWindowsDirectoryW.restype=_ds_ct.c_uint
    if not 0<kernel.GetWindowsDirectoryW(winbuf,len(winbuf))<len(winbuf):
        raise OSError("Windows 보호 경로를 확인할 수 없습니다.")
    windir=path.normpath(winbuf.value)
    profile=get("5E6C858F-0E22-4760-9AFE-EA3317B67173")
    if kind==6:
        # v9: the Windows temp folder itself (C:\Windows\Temp), the one place inside Windows that is cleaned.
        root=path.join(windir,"Temp")
    elif kind==0:
        local=get("F1B32785-6FBA-4FCF-9D55-7B8E7F157091")
        root=path.join(local,"Temp")
        if _cl_key(root)!=_cl_key(path.join(profile,"AppData","Local","Temp")):
            raise OSError("기본 사용자 임시 경로만 정리할 수 있습니다.")
    elif kind in _CL_WEB:
        local=get("F1B32785-6FBA-4FCF-9D55-7B8E7F157091")
        if _cl_key(local)!=_cl_key(path.join(profile,"AppData","Local")):
            raise OSError("브라우저의 기본 로컬 캐시 경로를 확인하지 못했습니다.")
        root=path.join(local,*_CL_WEB[kind][2])
    elif kind==2:
        cache=get("352481E8-33BE-4251-BA85-6007CAEDCF9D")
        expected=path.join(profile,"AppData","Local","Microsoft","Windows","INetCache")
        if _cl_key(cache)!=_cl_key(expected):
            raise OSError("기본 인터넷 임시 캐시만 정리할 수 있습니다.")
        # v9: the whole Temporary Internet Files cache (INetCache), not only its IE folder.
        root=cache
    else:
        root=get("374DE290-123F-4565-9164-39C4925E467B")
        if _cl_key(root)!=_cl_key(path.join(profile,"Downloads")):
            raise OSError("이동된 다운로드 경로는 안전을 위해 제외했습니다.")
    drive,tail=path.splitdrive(root)
    kernel.GetDriveTypeW.argtypes=[_ds_ct.c_wchar_p]
    kernel.GetDriveTypeW.restype=_ds_ct.c_uint
    if len(drive)!=2 or drive[-1]!=":" or not path.isabs(root) or kernel.GetDriveTypeW(drive+"\\")!=3:
        raise OSError("로컬 고정 디스크의 사용자 폴더만 정리할 수 있습니다.")
    blocked=[windir]+[path.join(drive+"\\",b) for b in ("Windows","Program Files","Program Files (x86)","ProgramData","$Recycle.Bin","System Volume Information")]
    if kind==6:
        if _cl_key(root)!=_cl_key(path.join(windir,"Temp")) or len(path.splitdrive(windir)[0])!=2:
            raise OSError("Windows 임시 폴더를 확인하지 못했습니다.")
    elif any((_cl_key(root)+"\\").startswith(_cl_key(b)+"\\") for b in blocked):
        raise OSError("보호된 시스템 경로는 처리할 수 없습니다.")
    cur=root
    while cur and path.dirname(cur)!=cur:
        st=_ds_os.stat(cur,follow_symlinks=False)
        if _ds_reparse(st) or not _ds_stat.S_ISDIR(st.st_mode):
            raise OSError("연결된 폴더는 정리 대상에서 제외됩니다.")
        cur=path.dirname(cur)
    if _cl_key(path.realpath(root))!=_cl_key(root):raise OSError("실제 경로가 일치하지 않습니다.")
    return root

def _cl_ext(name,kind):
    if kind not in (0,1) or not name or name!=name.strip(" .") or len(name)>238:return ""
    if any(ch in name for ch in '/\\:*?"<>|') or any(ord(ch)<32 or 0x202a<=ord(ch)<=0x202e or 0x2066<=ord(ch)<=0x2069 or ch in "\u200b\u200c\u200d\ufeff" for ch in name):return ""
    lower=name.casefold()
    if kind==0:
        if name.startswith("~") or any(tok in lower for tok in ("autorecover","autosave","recovery","자동저장","복구용")):return ""
        lower=_tp_re.sub(r"\.(tmp|temp|cache)\.?[0-9]{1,6}$",r".\1",lower)
        if _tp_re.fullmatch(r"(?:tmp[_-]?[a-f0-9]{4,20}|debug|temp|cache|tmp)\.log(?:\.[0-9]{1,5})?",lower):
            return "temp-log"
    parts=[x.strip() for x in lower.split(".")]
    if len(parts)<2 or not all(parts):return ""
    if parts[-1] not in (_CL_TEMP if kind==0 else _CL_DATA):return ""
    if kind==0 and any(x in _CL_DATA for x in parts[:-1]):return ""
    if any(tok in lower for tok in _CL_DENY):return ""
    if parts[0] in ("con","nul","prn","aux","clock$","conin$","conout$") or _tp_re.fullmatch(r"(?:com|lpt)[0-9¹²³]",parts[0]):return ""
    if any(x in _CL_BLOCK for x in parts[:-1]):return ""
    if _tp_re.search(r"\.(exe|dll|sys|msi|msix|inf|cab|com|scr|ps1|bat|cmd|lnk)(?:[^0-9a-z]|$)",lower):return ""
    return parts[-1]

def _cl_allowed_header(ext,h):
    if ext=="file":return True    # v9: whole temp folders, any content
    if not h:return ext in _CL_TEMP or ext in ("txt","csv","temp-log")
    if h[:2].upper() in (b"MZ",b"ZM",b"NE",b"LE",b"LX") or h.startswith((b"PE\0\0",b"PK\x03\x04",b"MSCF",b"7z\xbc\xaf",b"Rar!",b"\x7fELF",b"\xd0\xcf\x11\xe0",b"L\0\0\0\x01\x14\x02\0",b"SQLite format 3")):return False
    clean=h.replace(b"\0",b"").lstrip(b"\xef\xbb\xbf\xff\xfe \n\t\r").lower()
    if clean.startswith((b"#!",b"@echo",b"echo off",b"powershell",b"cmd.exe",b"<script",b"windows registry editor",b"regedit4",b"[internetshortcut]",b"mz",b"<?xml",b"@rem")):return False
    if ext=="temp-log":
        return b"\0" not in h and not any(x<9 or 13<x<32 for x in h)
    if ext in _CL_TEMP or ext in ("txt","csv"):
        if ext in ("txt","csv") and b"\0" in h and not h.startswith((b"\xff\xfe",b"\xfe\xff")):return False
        return True
    if ext=="pdf":return h.startswith(b"%PDF-")
    if ext=="png":return h.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in ("jpg","jpeg"):return h.startswith(b"\xff\xd8\xff")
    if ext=="gif":return h.startswith((b"GIF87a",b"GIF89a"))
    if ext=="webp":return h[:4]==b"RIFF" and h[8:12]==b"WEBP"
    if ext=="wav":return h[:4]==b"RIFF" and h[8:12]==b"WAVE"
    if ext=="mp3":
        return ((len(h)>=10 and h.startswith(b"ID3") and h[3] in (2,3,4) and not any(x&128 for x in h[6:10]))
                or (len(h)>=4 and h[0]==255 and h[1] in (0xfb,0xfa,0xf3,0xf2,0xe3,0xe2)
                    and (h[2]>>4) not in (0,15) and (h[2]&12)!=12))
    if ext in ("mov","mp4"):return h[4:8]==b"ftyp"
    return False

class _CLFile:
    __slots__=("name","path","identity","size","mtime")
    def __init__(self,name,path,identity,mtime):
        self.name=name
        self.path=path
        self.identity=identity
        self.size=identity[2]
        self.mtime=mtime

def _cl_identity(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,getattr(s,"st_birthtime_ns",None),s.st_ctime_ns)

def _cl_candidate(base,name,kind,cutoff):
    ext=_cl_ext(name,1) if kind==1 else _cl_batch_ext(name,kind,base)
    if not ext:return None
    path=_ds_os.path.join(base,name)
    if len(path.encode("utf-16-le",errors="surrogatepass"))>=500:return None
    st=_ds_os.stat(path,follow_symlinks=False)
    if (_ds_reparse(st) or not _ds_stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or
        getattr(st,"st_file_attributes",0)&_cl_file_mask(kind) or st.st_mtime>cutoff or
        getattr(st,"st_birthtime",0)>cutoff or not st.st_ino):return None
    if _cl_key(_ds_os.path.realpath(path))!=_cl_key(path):return None
    if kind!=1 and not _cl_free_for_cleanup(path):return None
    with open(path,"rb",buffering=0) as inp:
        same=_ds_os.fstat(inp.fileno())
        if (same.st_dev,same.st_ino,same.st_size,same.st_mtime_ns)!=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns):return None
        if same.st_nlink!=1 or _ds_reparse(same) or not _ds_stat.S_ISREG(same.st_mode):return None
        if not _cl_allowed_header(ext,inp.read(512)):return None
    if _cl_identity(_ds_os.stat(path,follow_symlinks=False))!=_cl_identity(st):return None
    return _CLFile(name,path,_cl_identity(st),st.st_mtime)

def _cl_scan(stop,kind,days):
    if kind not in (0,1) or days not in _CL_AGES.values():raise OSError("정리 범위를 확인해 주세요.")
    if kind==0:
        batch=_CLBatch(days).collect(stop)
        return batch,[r for k,r in batch.rows],batch.skipped
    base=_cl_root(kind)
    cutoff=_ds_time.time()-days*86400
    rows=[]
    omitted=0
    with _ds_os.scandir(base) as entries:
        for entry in entries:
            if stop.is_set():raise _DSStop()
            try:r=_cl_candidate(base,entry.name,kind,cutoff)
            except (OSError,ValueError):r=None
            if r:rows.append(r)
            else:omitted+=1
    rows.sort(key=lambda r:(-r.size,r.name.casefold()))
    return base,rows,omitted

def _cl_check(base,item,kind,days):
    try:
        if _cl_key(_ds_os.path.dirname(item.path))!=_cl_key(base) or _ds_os.path.basename(item.path)!=item.name:return False
        reviewed=_cl_candidate(base,item.name,kind,_ds_time.time()-days*86400)
        return bool(reviewed and reviewed.identity==item.identity and reviewed.path==item.path)
    except (OSError,ValueError):return False

def _cl_validate_selection(base,selected,kind,days):
    if not selected or kind not in (0,1) or days not in _CL_AGES.values():
        raise OSError("정리 범위를 다시 확인해 주세요.")
    if kind==0:
        if not isinstance(base,_CLBatch) or days!=base.days:raise OSError("임시파일을 다시 찾아 주세요.")
        scopes={row:k for k,row in base.rows}
        if any(item not in scopes for item in selected):raise OSError("검색 결과에 없는 파일입니다.")
        base.verify_roots({scopes[x] for x in selected})
        busy=_cl_running()
        checked=[]
        for item in selected:
            where=scopes[item]
            if where in busy:continue
            try:
                if base.eligible(where,item):checked.append(item)
            except (OSError,ValueError):pass
        if len(checked)!=len({_cl_key(r.path) for r in checked}):raise OSError("중복 항목을 확인해 주세요.")
        return checked
    actual=_cl_root(kind)
    if actual!=base:raise OSError("폴더 경로가 바뀌었습니다. 다시 검색해 주세요.")
    checked=[item for item in selected if _cl_check(actual,item,kind,days)]
    if len(checked)!=len({_cl_key(r.path) for r in checked}):raise OSError("중복 항목을 확인해 주세요.")
    return checked

def _cl_recycle(checked,hwnd,review):
    # IFileOperation in the cleanup worker's single-threaded apartment.
    # Only explicit IShellItems are queued. There is no permanent-delete fallback.
    c=_ds_ct
    v,u,h=c.c_void_p,c.c_uint32,c.c_int32
    pv=c.POINTER(v)
    ole=c.WinDLL("ole32",use_last_error=True)
    shell=c.WinDLL("shell32",use_last_error=True)
    def proto(f,t,args):
        f.restype=t
        f.argtypes=args
        return f
    def ensure(hr):
        if hr<0:raise OSError(f"Windows 휴지통 작업을 진행할 수 없습니다. (0x{hr&0xffffffff:08X})")
    def guid(s):
        g=(u*4)()
        ensure(ole.CLSIDFromString("{"+s+"}",g))
        return g
    def call(obj,slot,args=(),params=()):
        if not obj.value:raise OSError("Windows 작업 개체를 확인할 수 없습니다.")
        table=c.cast(obj,c.POINTER(pv))[0]
        method=c.WINFUNCTYPE(h,v,*args)(table[slot])
        return method(obj,*params)
    init=proto(ole.CoInitializeEx,h,[v,u])
    finish=proto(ole.CoUninitialize,None,[])
    proto(ole.CLSIDFromString,h,[c.c_wchar_p,v])
    create=proto(ole.CoCreateInstance,h,[v,v,u,v,pv])
    item_at=proto(shell.SHCreateItemFromParsingName,h,[c.c_wchar_p,v,v,pv])
    op=v()
    ensure(init(None,2))
    try:
        cls=guid("3AD05575-8857-4850-9277-11B85BDB8E09")
        iid=guid("947AAB5F-0A5C-4C13-B4D6-4BF7836FC9F8")
        shellitem=guid("43826D1E-E718-42EE-BC55-A1E261C37BFE")
        ensure(create(cls,None,1,iid,c.byref(op)))
        # FOFX_RECYCLEONDELETE | FOFX_ADDUNDORECORD | FOF_WANTNUKEWARNING
        # | FOF_NO_CONNECTED_ELEMENTS | FOF_NORECURSION | FOF_FILESONLY
        flags=0x00080000|0x20000000|0x4000|0x2000|0x1000|0x80
        ensure(call(op,5,(u,),(flags,)))
        ensure(call(op,9,(v,),(hwnd,)))
        for row in checked:
            item=v()
            try:
                ensure(item_at(row.path,None,shellitem,c.byref(item)))
                if not item.value:raise OSError("선택한 파일을 확인할 수 없습니다.")
                ensure(call(op,18,(v,v),(item,None)))   # DeleteItem, queued only
            finally:
                if item.value:call(item,2)  # IUnknown.Release
        if not review():raise OSError("파일이나 경로가 바뀌어 작업을 중단했습니다. 다시 검색해 주세요.")
        hr=call(op,21)  # PerformOperations
        aborted=h(0)
        ensure(call(op,22,(c.POINTER(h),),(c.byref(aborted),)))
        return ("작업을 중지했습니다." if aborted.value else
                "Windows에서 일부 파일을 처리하지 못했습니다." if hr<0 else "")
    finally:
        if op.value:call(op,2)
        finish()

def _cl_send_to_bin(base,selected,kind,days,hwnd):
    if _ds_os.name!="nt" or _ds_ct.sizeof(_ds_ct.c_void_p) not in (4,8):raise OSError("Windows에서 실행해 주세요.")
    checked=_cl_validate_selection(base,selected,kind,days)
    if not checked:return [],"파일이 변경되었거나 보호 대상이어서 모두 건너뛰었습니다."
    def review():
        return (_cl_validate_selection(base,checked,kind,days)==checked and (kind==0 or _cl_root(kind)==base))
    msg=_cl_recycle(checked,hwnd,review)
    removed=[]
    for r in checked:
        try:_ds_os.stat(r.path,follow_symlinks=False)
        except FileNotFoundError:removed.append(r)
        except OSError:pass
    return removed,msg
