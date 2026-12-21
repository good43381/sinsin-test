"""User-initiated bulk action. User temp files and recognized per-user cache entries only.
The downloads filter and the disk map have no path to the permanent action.
"""
# v9: same places as the user's 임시파일삭제 tool: Windows\Temp (6), user Temp (0), Temporary Internet Files (2).
_CL_BATCH_NAMES={0:"사용자 Temp",6:"Windows Temp",2:"인터넷 임시파일",**{i:v[0]+" 캐시" for i,v in _CL_WEB.items()}}
_CL_ADMIN_NOTE="Windows Temp (관리자 권한 필요)"
# v9 (user's decision): these three folders are free to empty, so every file in them is a candidate
# (no name rules). Files in use, read-only files, links and running programs' _MEI folders are still left.
_CL_WHOLE=frozenset((0,6,2))
def _cl_plain_name(name):
    if not name or name!=name.rstrip(" .") or len(name)>250:return False
    if any(ch in name for ch in '/\\:*?"<>|') or any(ord(ch)<32 for ch in name):return False
    first=name.split(".")[0].strip().casefold()
    return not (first in ("con","nul","prn","aux","clock$","conin$","conout$") or _tp_re.fullmatch(r"(?:com|lpt)[0-9¹²³]",first))
def _cl_batch_ext(name,kind,folder=""):
    if kind not in _CL_BATCH_NAMES:return ""
    if kind in _CL_WHOLE:return "file" if _cl_plain_name(name) else ""
    if name.startswith(("~",".")):return ""
    if kind in _CL_WEB:return "cache" if _cl_web_name(kind,name) else ""
    return _cl_ext(name,0)

def _cl_dir_bad(base,st,whole=False):
    # INetCache and its IE folders carry hidden/system/read-only marks by design; temp folders may too.
    last=_tp_re.split(r"[\\/]+",base.rstrip("\\/"))[-1]
    mask=_CL_BADATTR&~0x7 if whole or last.casefold()=="inetcache" else _CL_BADATTR
    return getattr(st,"st_file_attributes",0)&mask

def _cl_batch_dir(base,folder,kind=None):
    # Every directory must be an ordinary directory below the pinned user root.
    whole=kind in _CL_WHOLE
    p=_ds_os.path
    if not p.isabs(base) or not p.isabs(folder):return False
    if p.normpath(folder)!=folder or _cl_key(p.commonpath([base,folder]))!=_cl_key(base):return False
    if _cl_key(p.realpath(folder))!=_cl_key(folder):return False
    here=folder
    while True:
        st=_ds_os.stat(here,follow_symlinks=False)
        if not _ds_stat.S_ISDIR(st.st_mode) or _ds_reparse(st):return False
        if here==base:return True
        if p.dirname(here)==here or _cl_dir_bad(base,st,whole):return False
        part=p.basename(here)
        low=part.casefold()
        if whole:
            # Any folder inside the three temp places, except another running program's unpacked files.
            if not part or part!=part.rstrip(" .") or ":" in part or low.startswith("_mei"):return False
        elif (not part or part!=part.strip(" .") or ":" in part or low in _DS_GUARD
            or any(tok in low for tok in _CL_DENY) or low.startswith(("_mei","~","$","msi","wix","is-"))
            or any(x in _CL_BLOCK for x in low.split("."))):return False
        here=p.dirname(here)

class _CLBatch:
    def __init__(self,days=0):
        if days not in _CL_AGES.values():raise ValueError("기간을 확인해 주세요.")
        self.days=days
        self.running=[]
        self.roots={}
        self.rows=[]
        self.unavailable=[]
        self.admin=False      # v9: Windows Temp could not be listed without administrator rights
        self.skipped=0
        self.seen=0
        self.size=0
        self.done=0
        self.count=0
        self.removed_bytes=0
        self.fail=0
        self.folders=0        # v9: emptied subfolders removed after the files (the folders themselves stay)
        self.stopped=False
    def collect(self,stop):
        now=_ds_time.time()-self.days*86400
        active=_cl_running()
        for kind in _CL_BATCH_NAMES:
            if kind in active:
                self.running.append(_CL_WEB[kind][0])
                continue
            if stop.is_set():raise _DSStop()
            try:base=_cl_root(kind)
            except FileNotFoundError:
                if kind==0:self.unavailable.append(_CL_BATCH_NAMES[kind])
                continue
            except (ValueError,OSError):
                self.unavailable.append(_CL_BATCH_NAMES[kind])
                continue
            try:stack=_cl_web_folders(kind,base) if kind in _CL_WEB else [base]
            except OSError:
                self.unavailable.append(_CL_BATCH_NAMES[kind])
                continue
            if not stack:continue
            self.roots[kind]=base
            while stack:
                if stop.is_set():raise _DSStop()
                folder=stack.pop()
                try:
                    if not _cl_batch_dir(base,folder,kind):
                        self.skipped+=1
                        continue
                    try:files=_ds_os.scandir(folder)
                    except PermissionError:
                        if folder!=base:raise
                        # A standard user may not list C:\Windows\Temp; say so instead of counting it as skipped.
                        if kind==6:
                            self.admin=True
                            self.unavailable.append(_CL_ADMIN_NOTE)
                        else:self.unavailable.append(_CL_BATCH_NAMES[kind])
                        self.roots.pop(kind,None)
                        break
                    with files:
                        for f in files:
                            if stop.is_set():raise _DSStop()
                            self.seen+=1
                            try:
                                if f.is_dir(follow_symlinks=False):
                                    if kind not in _CL_WEB and len(f.path)<245 and not _ds_reparse(f.stat(follow_symlinks=False)):
                                        stack.append(f.path)
                                        continue
                                elif _cl_batch_ext(f.name,kind,folder):
                                    item=_cl_candidate(folder,f.name,kind,now)
                                    if item:
                                        self.rows.append((kind,item))
                                        self.size+=item.size
                                        continue
                            except (ValueError,OSError):pass
                            self.skipped+=1
                except (ValueError,OSError):
                    self.skipped+=1
        self.rows.sort(key=lambda x:-x[1].size)
        return self
    def eligible(self,kind,item):
        if kind not in _CL_BATCH_NAMES or kind not in self.roots:return False
        p=_ds_os.path
        folder=p.dirname(item.path)
        if not _cl_batch_ext(item.name,kind,folder) or p.join(folder,item.name)!=item.path:return False
        if p.basename(item.path)!=item.name:return False
        if kind in _CL_WEB and not _cl_web_location(kind,self.roots[kind],folder):return False
        return _cl_batch_dir(self.roots[kind],folder,kind) and _cl_check(folder,item,kind,self.days)
    def verify_roots(self,scopes):
        for kind in scopes:
            if kind not in _CL_BATCH_NAMES or kind not in self.roots or _cl_root(kind)!=self.roots[kind]:
                raise OSError("사용자 임시 경로가 바뀌었습니다. 다시 검색해 주세요.")
    def apply(self,stop,selection=None):
        # Called only by the explicit confirmation control on the preview dialog.
        if stop.is_set():self.stopped=True;return self
        chosen=self.rows if selection is None else [r for idx,r in enumerate(self.rows) if idx in selection]
        if not chosen:return self
        self.verify_roots({k for k,_ in chosen})
        handle_action=_CLExclusiveFile()
        emptied=set()
        active=_cl_running()
        deadline=_ds_time.monotonic()+0.4
        for kind,row in chosen:
            if stop.is_set():self.stopped=True;break
            if kind in _CL_WEB:
                if _ds_time.monotonic()>=deadline:
                    active.update(_cl_running())
                    deadline=_ds_time.monotonic()+0.4
                if kind in active:
                    self.fail+=1
                    self.done+=1
                    continue
            try:
                if self.eligible(kind,row) and handle_action.finish(kind,row,self.roots[kind]):
                    self.count+=1
                    self.removed_bytes+=row.size
                    if kind in _CL_WHOLE:emptied.add((kind,_ds_os.path.dirname(row.path)))
                else:self.fail+=1
            except (ValueError,OSError):self.fail+=1
            self.done+=1
        if not self.stopped:self.prune(emptied,stop)
        return self
    def prune(self,emptied,stop):
        """Remove subfolders that this cleanup left empty, deepest first. The three roots stay.
        rmdir removes only empty folders, so anything still in use or holding a skipped file stays."""
        p=_ds_os.path
        folders=set()
        for kind,folder in emptied:
            root=self.roots.get(kind)
            if not root:continue
            while folder!=root and _cl_key(p.commonpath([root,folder]))==_cl_key(root) and p.dirname(folder)!=folder:
                folders.add((kind,folder))
                folder=p.dirname(folder)
        for kind,folder in sorted(folders,key=lambda x:-len(x[1])):
            if stop.is_set():break
            try:
                if _cl_batch_dir(self.roots[kind],folder,kind) and not _ds_os.listdir(folder):
                    _ds_os.rmdir(folder)
                    self.folders+=1
            except (ValueError,OSError):pass

class _CLExclusiveFile:
    """Open an existing file, reject sharing and reparse points, verify its
    actual pathname, ID and header, and use this same handle for disposition."""
    def __init__(self):
        if _ds_os.name!="nt" or _ds_ct.sizeof(_ds_ct.c_void_p) not in (4,8):raise OSError("Windows에서 실행해 주세요.")
        import msvcrt
        self.as_fd=msvcrt.open_osfhandle
        c=_ds_ct
        k=c.WinDLL("kernel32",use_last_error=True)
        v,d,b=c.c_void_p,c.c_uint32,c.c_int
        def api(f,r,*args):
            f.argtypes=list(args)
            f.restype=r
            return f
        self.open=api(k.CreateFileW,v,c.c_wchar_p,d,d,v,d,d,v)
        self.final=api(k.GetFinalPathNameByHandleW,d,v,c.c_wchar_p,d,d)
        self.meta=api(k.GetFileInformationByHandleEx,b,v,b,v,d)
        self.disposition=api(k.SetFileInformationByHandle,b,v,b,v,d)
        self.release=api(k.CloseHandle,b,v)
    def finish(self,kind,row,base):
        ext=_cl_batch_ext(row.name,kind,_ds_os.path.dirname(row.path))
        p=_ds_os.path
        if not ext or p.basename(row.path)!=row.name or not _cl_batch_dir(base,p.dirname(row.path),kind):
            return False
        if kind in _CL_WEB and not _cl_web_location(kind,base,p.dirname(row.path)):return False
        c=_ds_ct
        # GENERIC_READ | DELETE, sharing disabled, OPEN_EXISTING, OPEN_REPARSE_POINT.
        fh=self.open(row.path,0x80010000,0,None,3,0x00200000,None)
        if not fh or fh==c.c_void_p(-1).value:return False
        fd=None
        try:
            buf=c.create_unicode_buffer(32768)
            n=self.final(fh,buf,len(buf),0)
            if not 0<n<len(buf):return False
            actual=buf.value
            if actual.startswith("\\\\?\\"):actual=actual[4:]
            if _cl_key(actual)!=_cl_key(row.path):return False
            attrs=(c.c_uint32*2)()    # FILE_ATTRIBUTE_TAG_INFO
            if not self.meta(fh,9,c.byref(attrs),c.sizeof(attrs)) or attrs[0]&(_cl_file_mask(kind)|0x10):return False
            fd=self.as_fd(fh,_ds_os.O_RDONLY|getattr(_ds_os,"O_BINARY",0))
            st=_ds_os.fstat(fd)
            if (not _ds_stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or not st.st_ino
                or _cl_identity(st)[:4]!=row.identity[:4]):return False
            if not _cl_allowed_header(ext,_ds_os.read(fd,512)):return False
            flag=c.c_ubyte(1)  # FILE_DISPOSITION_INFO, FileDispositionInfo = 4
            if not self.disposition(fh,4,c.byref(flag),c.sizeof(flag)):return False
        finally:
            if fd is None:self.release(fh)
            else:_ds_os.close(fd)
        try:_ds_os.stat(row.path,follow_symlinks=False)
        except FileNotFoundError:return True
        return False
