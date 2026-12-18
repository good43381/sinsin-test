"""Known HTTP cache paths only. Never enumerate other profile contents."""
_CL_WEB={
    3:("Chrome","chrome.exe",("Google","Chrome","User Data"),("Cache","Cache_Data")),
    4:("Edge","msedge.exe",("Microsoft","Edge","User Data"),("Cache","Cache_Data")),
    5:("Firefox","firefox.exe",("Mozilla","Firefox","Profiles"),("cache2","entries")),
}

def _cl_running():
    """Return active browser kinds. Skip all browser caches on enumeration failure."""
    if _ds_os.name!="nt":return set()
    c=_ds_ct
    d=c.c_uint32
    v=c.c_void_p
    class Entry(c.Structure):
        _fields_=[("size",d),("usage",d),("pid",d),("heap",c.c_size_t),("module",d),
            ("threads",d),("parent",d),("priority",c.c_int32),("flags",d),("name",c.c_wchar*260)]
    try:
        k=c.WinDLL("kernel32",use_last_error=True)
        snap=k.CreateToolhelp32Snapshot
        snap.argtypes=[d,d]
        snap.restype=v
        first,nxt=k.Process32FirstW,k.Process32NextW
        for f in (first,nxt):
            f.argtypes=[v,c.POINTER(Entry)]
            f.restype=c.c_int
        k.CloseHandle.argtypes=[v]
        k.CloseHandle.restype=c.c_int
        handle=snap(2,0)
        if not handle or handle==v(-1).value:return set(_CL_WEB)
        try:
            record=Entry()
            record.size=c.sizeof(record)
            active=set()
            names={info[1]:i for i,info in _CL_WEB.items()}
            if not first(handle,c.byref(record)):return set(_CL_WEB)
            while True:
                idx=names.get(record.name.casefold())
                if idx:active.add(idx)
                if not nxt(handle,c.byref(record)):
                    return active if c.get_last_error()==18 else set(_CL_WEB)
        finally:k.CloseHandle(handle)
    except (AttributeError,OSError,ValueError):return set(_CL_WEB)

def _cl_web_profile(kind,name):
    pattern=r"[0-9A-Za-z_-]{6,64}\.[0-9a-zA-Z_.-]{1,100}" if kind==5 else r"(?:Default|Profile [0-9]{1,6})"
    return bool(_tp_re.fullmatch(pattern,name)) and not name.endswith(".") and ".." not in name

def _cl_web_location(kind,root,folder):
    if kind not in _CL_WEB:return False
    p=_ds_os.path
    profile=p.basename(p.dirname(p.dirname(folder)))
    return (_cl_web_profile(kind,profile) and p.join(root,profile,*_CL_WEB[kind][3])==folder
            and _cl_batch_dir(root,folder))

def _cl_web_folders(kind,root):
    folders=[]
    with _ds_os.scandir(root) as profiles:
        for f in profiles:
            if not _cl_web_profile(kind,f.name):continue
            try:
                if not _cl_batch_dir(root,f.path):continue
                middle=_ds_os.path.join(f.path,_CL_WEB[kind][3][0])
                if not _cl_batch_dir(root,middle):continue
                leaf=_ds_os.path.join(middle,_CL_WEB[kind][3][1])
                if _cl_web_location(kind,root,leaf):folders.append(leaf)
            except (OSError,ValueError):pass
    return folders

def _cl_web_name(kind,name):
    if kind==5:return bool(_tp_re.fullmatch(r"[0-9a-fA-F]{40}",name))
    if kind in (3,4):
        return bool(_tp_re.fullmatch(r"(?:[0-9a-fA-F]{16}_[012s]|f_[0-9a-fA-F]{6,8})",name))
    return False

def _cl_free_for_cleanup(path):
    # Non-mutating probe. An open writer or protected file is grounds to skip it.
    if _ds_os.name!="nt":return True
    global _cl_probe
    if _cl_probe is None:
        c=_ds_ct
        k=c.WinDLL("kernel32",use_last_error=True)
        v,d=c.c_void_p,c.c_uint32
        k.CreateFileW.argtypes=[c.c_wchar_p,d,d,v,d,d,v]
        k.CreateFileW.restype=v
        k.CloseHandle.argtypes=[v]
        k.CloseHandle.restype=c.c_int
        _cl_probe=k
    handle=_cl_probe.CreateFileW(path,0x80010000,0,None,3,0x200000,None)
    if not handle or handle==_ds_ct.c_void_p(-1).value:return False
    return bool(_cl_probe.CloseHandle(handle))
_cl_probe=None
