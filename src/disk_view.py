"""Korean disk usage map for the SinSin M&C local equipment tester.
Only metadata is collected. All storage and interaction are in memory.
"""
import os as _ds_os
import stat as _ds_stat
import heapq as _ds_heap
import marshal as _ds_codec
import ctypes as _ds_ct
import time as _ds_time
import threading as _ds_thr
import tkinter as _ds_tk

# v8 (2026-12-18): one 32-bit exe for every PC. On 64-bit Windows it runs under WOW64, where
# C:\Windows\System32 is shown as SysWOW64 unless redirection is turned off for the scanning thread.
def _ds_wow64():
    """True when this 32-bit process runs on 64-bit Windows."""
    if _ds_ct.sizeof(_ds_ct.c_void_p)!=4 or _ds_os.name!="nt":return False
    try:
        k=_ds_ct.windll.kernel32
        flag=_ds_ct.c_int(0)
        return bool(k.IsWow64Process(_ds_ct.c_void_p(k.GetCurrentProcess()),_ds_ct.byref(flag))) and bool(flag.value)
    except Exception:return False

def _ds_os_bits():
    """Windows bitness (64 or 32), not this program's."""
    return 64 if _ds_ct.sizeof(_ds_ct.c_void_p)==8 or _ds_wow64() else 32

def _ds_fsredir_off():
    """Turn file system redirection off for the calling thread only. Returns a token for _ds_fsredir_on."""
    if not _ds_wow64():return None
    try:
        old=_ds_ct.c_void_p()
        if _ds_ct.windll.kernel32.Wow64DisableWow64FsRedirection(_ds_ct.byref(old)):return old
    except Exception:pass
    return None

def _ds_fsredir_on(old):
    if old is None:return
    try:_ds_ct.windll.kernel32.Wow64RevertWow64FsRedirection(old)
    except Exception:pass
from tkinter import ttk as _ds_ttk
from tkinter import messagebox as _ds_mb

_DS_K = 1024
_DS_PAGE = 100
_DS_LIMIT = 200
_DS_MINS = {"전체 크기":0, "10 MB 이상":10*1024**2, "100 MB 이상":100*1024**2, "1 GB 이상":1024**3, "5 GB 이상":5*1024**3}
_DS_INK = "#142D42"
_DS_NOTE = "#536879"
_DS_RULE = "#DCE4EA"
_DS_ACC = "#126B66"
_DS_FG = "#1B3349"
_DS_PALETTE = ("#155C69","#3163A3","#BD594A","#447D65","#765BA1","#975928",
               "#397B97","#A54E73","#445584","#38706A","#885978","#416E45")

def _ds_size(n):
    n = int(n)
    if n < 1024:
        return f"{n:,} B"
    v = float(n)
    u = "B"
    for u in ("KB", "MB", "GB", "TB", "PB", "EB"):
        v /= 1024
        if v < 1024:
            break
    return (f"{v:,.2f}" if v<10 else f"{v:,.1f}").rstrip("0").rstrip(".")+" "+u

def _ds_pct(x,total):
    if not total or not x:
        return "0%"
    t = x / total * 100
    if t < .1:
        return "<0.1%"
    return f"{t:.1f}".rstrip("0").rstrip(".")+"%"

def _ds_display(value):
    # Avoid passing unpaired surrogates or control characters to Tcl on unusual paths.
    return str(value).encode("utf-8", "replace").decode("utf-8").replace("\r"," ").replace("\n"," ").replace("\t"," ")

def _ds_path(path):
    s = _ds_os.path.abspath(path)
    if _ds_os.name == "nt" and not s.startswith("\\\\?\\"):
        return "\\\\?\\UNC\\"+s[2:] if s.startswith("\\\\") else "\\\\?\\"+s
    return s

def _ds_drives():
    if _ds_os.name != "nt":
        return ["/"]
    roots=[]
    try:
        k = _ds_ct.WinDLL("kernel32", use_last_error=True)
        mask = k.GetLogicalDrives
        mask.argtypes, mask.restype = [], _ds_ct.c_uint32
        kind = k.GetDriveTypeW
        kind.argtypes, kind.restype = [_ds_ct.c_wchar_p], _ds_ct.c_uint
        bits=mask()
        for i in range(26):
            if bits & (1<<i):
                name=chr(65+i)+":\\"
                if kind(name) in (2,3,6):
                    roots.append(name)
    except (AttributeError, OSError):
        pass
    sysdrive=_ds_os.environ.get("SystemDrive","C:").upper()+"\\"
    if sysdrive in roots:
        roots.remove(sysdrive)
        roots.insert(0,sysdrive)
    return roots or [sysdrive]

def _ds_volume(path):
    if _ds_os.name == "nt":
        fn=_ds_ct.WinDLL("kernel32",use_last_error=True).GetDiskFreeSpaceExW
        ptr=_ds_ct.POINTER(_ds_ct.c_ulonglong)
        fn.argtypes=[_ds_ct.c_wchar_p,ptr,ptr,ptr]
        fn.restype=_ds_ct.c_int
        avail, total, free = (_ds_ct.c_ulonglong() for _ in range(3))
        if not fn(_ds_path(path),_ds_ct.byref(avail),_ds_ct.byref(total),_ds_ct.byref(free)):
            raise _ds_ct.WinError(_ds_ct.get_last_error())
        capacity, vacant=total.value,free.value
    else:
        info=_ds_os.statvfs(path)
        capacity=info.f_frsize * info.f_blocks
        vacant=info.f_frsize * info.f_bfree
    return (capacity, max(0,capacity-vacant), min(vacant, capacity))

class _DSStop(Exception):
    pass

class _DSFolder:
    __slots__=("name","dirs","pages","size","count")
    def __init__(self,name):
        self.name=name
        self.dirs=[]
        self.pages=[]
        self.size=self.count=0
    def records(self):
        # Only our own in-memory (filename, size) records. No file data is decoded.
        for page in self.pages:
            yield from _ds_codec.loads(page)

class _DSItem:
    __slots__=("name","path","size","folder","other")
    def __init__(self,name,path,size,folder=None,other=0):
        self.name,self.path,self.size,self.folder,self.other=name,path,size,folder,other

def _ds_reparse(stat):
    return _ds_stat.S_ISLNK(stat.st_mode) or bool(getattr(stat,"st_file_attributes",0)&0x400)

class _DSScan:
    """Iterative directory walk. Snapshot progress to the UI at bounded intervals."""
    def __init__(self,path):
        self.path=_ds_os.path.abspath(path)
        self.root=_DSFolder(self.path)
        self.cancel=_ds_thr.Event()
        self.n=self.ndirs=self.errors=self.links=self.total=0
        self.progress=(0,0,0,self.path,0,0,())
        self.volume=None
        self.issues=[]
        self._due=0.0
        self._direct=0
        self._finished=[]
        self._focus=None
        self._base=0
    def _issue(self,path,reason,skip=False):
        if skip: self.links+=1
        else: self.errors+=1
        if len(self.issues)<60:
            self.issues.append((path,reason))
    def _publish(self,path,force=False):
        if self.cancel.is_set(): raise _DSStop()
        now=_ds_time.monotonic()
        if not force and self._due>now:return
        self._due=now+.23
        live=list(self._finished)
        if self._focus is not None:
            live.append((self._focus.name,self.total-self._base))
        if self._direct:
            live.append(("최상위 파일 합계",self._direct))
        live.sort(key=lambda e:-e[1])
        if len(live)>18:
            live=live[:17]+[("그 밖의 폴더",sum(k for _,k in live[17:]))]
        self.progress=(self.n,self.ndirs,self.total,path,self.errors,self.links,tuple(live))
    def run(self):
        if self.cancel.is_set():raise _DSStop()
        stat=_ds_os.stat(_ds_path(self.path),follow_symlinks=False)
        if _ds_reparse(stat) or not _ds_stat.S_ISDIR(stat.st_mode):
            raise OSError("링크가 아닌 실제 폴더나 드라이브를 선택해 주세요.")
        try:self.volume=_ds_volume(self.path)
        except OSError:pass
        # A visit event is followed by a finish event to accumulate child totals.
        # Keep no open directory handles when descending to the next directory.
        redir=_ds_fsredir_off()
        try:return self._walk(stat)
        finally:_ds_fsredir_on(redir)
    def _walk(self,stat):
        stack=[(self.root,self.path,False,0)]
        while stack:
            node,path,finish,level=stack.pop()
            if self.cancel.is_set():raise _DSStop()
            if finish:
                for child in node.dirs:
                    node.size+=child.size
                    node.count+=child.count
                if level==1:
                    if node.size:self._finished.append((node.name,node.size))
                    self._focus=None
                continue
            if level==1:
                self._focus=node
                self._base=self.total
            self._publish(path)
            self.ndirs+=1
            batch=[]
            try:
                with _ds_os.scandir(_ds_path(path)) as entries:
                    for i,entry in enumerate(entries):
                        if i%128==0:self._publish(path)
                        try:
                            rec=entry.stat(follow_symlinks=False)
                            mode=rec.st_mode
                            if _ds_reparse(rec) or rec.st_dev!=stat.st_dev and _ds_os.name!="nt":
                                self._issue(_ds_os.path.join(path,entry.name),"연결 경로",True)
                            elif _ds_stat.S_ISDIR(mode):
                                node.dirs.append(_DSFolder(entry.name))
                            elif _ds_stat.S_ISREG(mode):
                                amount=rec.st_size
                                batch.append((entry.name,amount))
                                node.count+=1
                                node.size+=amount
                                self.n+=1
                                self.total+=amount
                                if level==0:self._direct+=amount
                                if len(batch)>=512:
                                    node.pages.append(_ds_codec.dumps(batch,4))
                                    batch.clear()
                            else:
                                self._issue(_ds_os.path.join(path,entry.name),"특수 파일",True)
                        except OSError as exc:
                            self._issue(_ds_os.path.join(path,entry.name),exc.strerror or "정보 조회 실패")
            except OSError as exc:
                if not level:raise
                self._issue(path,exc.strerror or "폴더 접근 실패")
            if batch:node.pages.append(_ds_codec.dumps(batch,4))
            stack.append((node,path,True,level))
            for child in reversed(node.dirs):
                stack.append((child,_ds_os.path.join(path,child.name),False,level+1))
        self._publish(self.path,True)
        return self

def _ds_view(folder,path,large,needle,minimum,cancel,ftype=None):
    """Return current items or the largest matching files below this directory.
    ftype limits large-file results to one file type of the type view (v2)."""
    import fnmatch as _ds_fn
    needle=needle.strip().casefold()
    glob="*" in needle or "?" in needle
    def match(name):
        return not needle or (_ds_fn.fnmatchcase(name.casefold(),needle) if glob else needle in name.casefold())
    def accept(name):
        return match(name) and (ftype is None or _ds_type_of(name)==ftype)
    rows=[]
    count=0
    if not large:
        for c in folder.dirs:
            if cancel.is_set():raise _DSStop()
            if c.size>=minimum and match(c.name):
                rows.append(_DSItem(c.name,_ds_os.path.join(path,c.name),c.size,c))
    stack=[(folder,path)]
    while stack:
        if cancel.is_set():raise _DSStop()
        node,base=stack.pop()
        if large:
            stack.extend((f,_ds_os.path.join(base,f.name)) for f in node.dirs if f.size>=minimum)
        for n,(name,size) in enumerate(node.records()):
            if n%512==0 and cancel.is_set():raise _DSStop()
            if size<minimum or not accept(name):continue
            count+=1
            if large:
                if len(rows)==_DS_LIMIT and size<=rows[0][0]:continue
                v=(size,-count,name,base)
                if len(rows)<_DS_LIMIT:_ds_heap.heappush(rows,v)
                else:_ds_heap.heapreplace(rows,v)
            else:rows.append(_DSItem(name,_ds_os.path.join(base,name),size))
    if large:
        rows=[_DSItem(name,_ds_os.path.join(base,name),amount) for amount,_,name,base in rows]
    rows.sort(key=lambda o:(-o.size,o.name.casefold()))
    return rows, (count if large else len(rows))

def _ds_areas(rows):
    # Only aggregate a long tail of small rectangles. The item list stays complete.
    positives=[r for r in rows if r.size>0]
    total=sum(x.size for x in positives)
    if len(positives)<2:return positives
    stop=len(positives)
    for i,it in enumerate(positives):
        if i>=24 or (i>=3 and it.size*200<total):
            stop=i
            break
    if stop+1>=len(positives):return positives
    rest=positives[stop:]
    return positives[:stop]+[_DSItem(f"기타 {len(rest):,}개","",sum(r.size for r in rest),other=stop)]

def _ds_layout(rows,x,y,w,h):
    # Balanced rectangular treemap, splitting along the longer dimension.
    if not rows or w<=0 or h<=0:return []
    if len(rows)==1:return [(rows[0],x,y,w,h)]
    total=sum(k.size for k in rows)
    if not total:return []
    part=0
    best=total+1
    ix=1
    for i,value in enumerate(rows[:-1],1):
        part+=value.size
        diff=abs(total-2*part)
        if diff<best:best=diff;ix=i
        else:break
    s=sum(v.size for v in rows[:ix])/total
    if w>=h:
        a,b=(x,y,w*s,h),(x+w*s,y,w*(1-s),h)
    else:
        a,b=(x,y,w,h*s),(x,y+h*s,w,h*(1-s))
    return _ds_layout(rows[:ix],*a)+_ds_layout(rows[ix:],*b)

class _DSWork:
    """A worker cannot touch widgets. The Tk thread consumes its finished result."""
    def __init__(self,fn,stop=None):
        self.done=_ds_thr.Event()
        self.cancel=stop or _ds_thr.Event()
        self.value=None
        self.error=""
        def run():
            try:self.value=fn(self.cancel)
            except _DSStop:self.cancel.set()
            except MemoryError:self.error="메모리가 부족합니다. 더 작은 폴더를 선택해 주세요."
            except Exception as exc:self.error=_ds_display(exc) or type(exc).__name__
            finally:self.done.set()
        _ds_thr.Thread(target=run,daemon=True).start()

# Names of Windows root folders and boot files. A label is informational only.
_DS_GUARD=frozenset(("windows","windows.old","winnt","program files","program files (x86)",
    "program files (arm)","program files (arm64)","programfiles","programfiles(x86)","program files(x86)","프로그램파일","user profiles","programdata","program data","users","사용자","유저",
    "프로그램 파일","프로그램 파일 (x86)","사용자 폴더","documents and settings","system volume information",
    "$recycle.bin","$windows.~bt","$windows.~ws","$winreagent","$sysreset","boot","efi","recovery","recycler",
    "config.msi","windowsapps","wpsystem","msocache","system32","syswow64","system","perflogs","intel",
    "drivers","oem","appdata","inetpub","onedrivetemp","windows10upgrade","윈도우","윈도우즈"))
_DS_BOOT=frozenset(("hiberfil.sys","swapfile.sys","pagefile.sys","bootmgr","ntldr","boot.ini",
                    "ntdetect.com","bootmgr.efi","memtest.exe","dumpstack.log.tmp","bootnxt","bootsect.bak"))
def _ds_protected(entry,preview=False):
    if not entry or entry.other:return False
    name=entry.name.casefold().rstrip(" .")
    return ((preview or entry.folder is not None) and name in _DS_GUARD or name in _DS_BOOT)
