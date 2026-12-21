# v7: updates from the public GitHub repo.
#   Program: the latest release's sinsin-test.exe replaces this exe after the user says yes.
#            The file must match the SHA256 published with the release, or nothing is changed.
#   Equipment data: data/devices.json from the repo's main branch is used right away when its
#            data_version is higher. It is parsed as JSON and checked field by field (device_data.py); never run.
# Only HTTPS to GitHub's own hosts. Offline or any error: the program keeps running as it is.
import hashlib as _up_hash
import json as _up_json
import os as _up_os
import re as _up_re
import ssl as _up_ssl
import struct as _up_struct
import subprocess as _up_sp
import sys as _up_sys
import threading as _up_thr
import time as _up_time
import urllib.error as _up_urlerr
import urllib.parse as _up_parse
import urllib.request as _up_url
from tkinter import messagebox as _up_mb

_UP_VERSION=9                     # this program's version; a release tag v10 (or 10, v9.1) is newer
_UP_OWNER="good43381"
_UP_REPO="sinsin-test"
_UP_BRANCH="main"
# v8 (2026-12-18): one 32-bit exe for every PC (64-bit Windows runs it too), so there is one asset.
# A downloaded exe is still checked: a 64-bit exe is never put on 32-bit Windows.
_UP_ASSET="sinsin-test.exe"   # release asset name (ASCII; GitHub renames Korean file names)
_UP_API="https://api.github.com/repos/%s/%s/releases/latest"%(_UP_OWNER,_UP_REPO)
_UP_DATA_URL="https://raw.githubusercontent.com/%s/%s/%s/data/devices.json"%(_UP_OWNER,_UP_REPO,_UP_BRANCH)
_UP_PAGE="https://github.com/%s/%s/releases"%(_UP_OWNER,_UP_REPO)
_UP_DL_PATH="/%s/%s/releases/download/"%(_UP_OWNER,_UP_REPO)
_UP_API_HOSTS=("api.github.com",)
_UP_DATA_HOSTS=("raw.githubusercontent.com",)
_UP_DL_HOSTS=("github.com","objects.githubusercontent.com","release-assets.githubusercontent.com")
_UP_EXE_MAX=200*1024*1024
_UP_UA="sinsin-test-updater/%d"%_UP_VERSION
_UP_TIMEOUT=6
_UP_SHA_LINE=_up_re.compile(r"^[\s>*`-]*SHA-?256[\s*`]*[:=][\s*`]*([0-9A-Fa-f]{64})[\s*`]*$",_up_re.M)
# Any hash line, also a stray "SHA256-x86:" one, is kept out of the notes shown to the user.
_UP_ANY_SHA=_up_re.compile(r"^[\s>*`-]*SHA-?256(?:-?x86|-?x64)?[\s*`]*[:=][\s*`]*([0-9A-Fa-f]{64})[\s*`]*$",_up_re.M)
_UP_MACHINES={0x14C:32,0x8664:64}   # IMAGE_FILE_MACHINE_I386, IMAGE_FILE_MACHINE_AMD64

def _up_exe_bits(head):
    """Bitness of a Windows exe from its first bytes, or None."""
    if head[:2]!=b"MZ" or len(head)<64:return None
    pe=_up_struct.unpack_from("<I",head,0x3C)[0]
    if pe+6>len(head) or head[pe:pe+4]!=b"PE\0\0":return None
    return _UP_MACHINES.get(_up_struct.unpack_from("<H",head,pe+4)[0])

class _UPError(Exception):
    """Message is shown to the user as is. kind: 'offline', 'perm', 'hash', 'data', ..."""
    def __init__(self,message,kind="error"):
        super().__init__(message)
        self.kind=kind

def _up_host_ok(url,hosts,path=None):
    try:u=_up_parse.urlsplit(url)
    except ValueError:return False
    host=(u.hostname or "").lower()
    if u.scheme!="https" or host not in hosts or u.username or u.password or u.port not in (None,443):return False
    return path is None or (u.path.startswith(path) and ".." not in u.path)

class _UPRedirect(_up_url.HTTPRedirectHandler):
    def __init__(self,hosts):
        super().__init__()
        self.hosts=hosts
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        newurl=_up_parse.urljoin(req.full_url,newurl)
        if not _up_host_ok(newurl,self.hosts):
            raise _UPError("허용하지 않은 주소로 이동하려고 해서 멈췄습니다 ("+(_up_parse.urlsplit(newurl).hostname or "?")+").")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def _up_copy(stream,limit,sink,progress,total):
    digest=_up_hash.sha256()
    size=0
    chunks=[]
    while True:
        block=stream(65536)
        if not block:break
        size+=len(block)
        if size>limit:raise _UPError("받는 파일이 예상보다 큽니다.","size")
        digest.update(block)
        if sink is None:chunks.append(block)
        else:sink.write(block)
        if progress:progress(size,total)
    return (b"".join(chunks) if sink is None else None),digest.hexdigest(),size

def _up_urllib(url,hosts,accept,limit,sink,progress,timeout):
    req=_up_url.Request(url,headers={"User-Agent":_UP_UA,"Accept":accept,"Cache-Control":"no-cache"})
    opener=_up_url.build_opener(_UPRedirect(hosts),_up_url.HTTPSHandler(context=_up_ssl.create_default_context()))
    with opener.open(req,timeout=timeout) as resp:
        if resp.status!=200:raise _UPError("서버 응답 %d"%resp.status,"http")
        if not _up_host_ok(resp.geturl(),hosts):raise _UPError("허용하지 않은 주소에서 받은 응답입니다.")
        try:total=int(resp.headers.get("Content-Length") or 0)
        except ValueError:total=0
        return _up_copy(resp.read,limit,sink,progress,total)

def _up_wininet(url,hosts,accept,limit,sink,progress,timeout,ct=None):
    """Windows' own HTTP stack (system proxy and certificate store). Used when Python's TLS check fails,
    for example on an older POS whose root certificate list was never filled in for Python."""
    ct=ct or __import__("ctypes")
    from ctypes import wintypes as wt
    net=ct.WinDLL("wininet",use_last_error=True)
    net.InternetOpenW.restype=net.InternetOpenUrlW.restype=ct.c_void_p
    net.InternetOpenW.argtypes=[wt.LPCWSTR,wt.DWORD,wt.LPCWSTR,wt.LPCWSTR,wt.DWORD]
    net.InternetOpenUrlW.argtypes=[ct.c_void_p,wt.LPCWSTR,wt.LPCWSTR,wt.DWORD,wt.DWORD,ct.c_void_p]
    net.InternetSetOptionW.argtypes=[ct.c_void_p,wt.DWORD,ct.c_void_p,wt.DWORD]
    net.HttpQueryInfoW.argtypes=[ct.c_void_p,wt.DWORD,ct.c_void_p,ct.POINTER(wt.DWORD),ct.POINTER(wt.DWORD)]
    net.InternetQueryOptionW.argtypes=[ct.c_void_p,wt.DWORD,ct.c_void_p,ct.POINTER(wt.DWORD)]
    net.InternetReadFile.argtypes=[ct.c_void_p,ct.c_void_p,wt.DWORD,ct.POINTER(wt.DWORD)]
    net.InternetCloseHandle.argtypes=[ct.c_void_p]
    session=net.InternetOpenW(_UP_UA,0,None,None,0)          # INTERNET_OPEN_TYPE_PRECONFIG
    if not session:raise _UPError("Windows 인터넷 기능을 열지 못했습니다.","offline")
    handle=None
    try:
        ms=wt.DWORD(int(timeout*1000))
        for opt in (2,6,7):                                   # connect / receive / send timeouts
            net.InternetSetOptionW(session,opt,ct.byref(ms),4)
        # SECURE | RELOAD | NO_CACHE_WRITE | NO_COOKIES | NO_UI. https -> http redirects stay refused.
        flags=0x00800000|0x80000000|0x04000000|0x00080000|0x00000200
        head="Accept: %s\r\nCache-Control: no-cache\r\n"%accept
        handle=net.InternetOpenUrlW(session,url,head,len(head),flags,None)
        if not handle:raise _UPError("인터넷에 연결할 수 없습니다 (Windows 오류 %d)."%ct.get_last_error(),"offline")
        code,n=wt.DWORD(0),wt.DWORD(4)
        if not net.HttpQueryInfoW(handle,19|0x20000000,ct.byref(code),ct.byref(n),None) or code.value!=200:
            raise _UPError("서버 응답 %d"%code.value,"http")
        buf=ct.create_unicode_buffer(2048)
        n=wt.DWORD(ct.sizeof(buf))
        if not net.InternetQueryOptionW(handle,34,buf,ct.byref(n)) or not _up_host_ok(buf.value,hosts):   # INTERNET_OPTION_URL
            raise _UPError("허용하지 않은 주소에서 받은 응답입니다.")
        total=wt.DWORD(0)
        n=wt.DWORD(4)
        if not net.HttpQueryInfoW(handle,5|0x20000000,ct.byref(total),ct.byref(n),None):total.value=0   # CONTENT_LENGTH
        block=ct.create_string_buffer(65536)
        def read(size):
            got=wt.DWORD(0)
            if not net.InternetReadFile(handle,block,size,ct.byref(got)):
                raise _UPError("받는 중에 연결이 끊겼습니다 (Windows 오류 %d)."%ct.get_last_error(),"offline")
            return block.raw[:got.value]
        return _up_copy(read,limit,sink,progress,total.value)
    finally:
        if handle:net.InternetCloseHandle(handle)
        net.InternetCloseHandle(session)

def _up_fetch(url,hosts,accept,limit,sink=None,progress=None,timeout=_UP_TIMEOUT):
    """Returns (bytes or None when sink is given, sha256 hex, size). Raises _UPError."""
    if not _up_host_ok(url,hosts):raise _UPError("허용하지 않은 주소입니다.")
    try:
        return _up_urllib(url,hosts,accept,limit,sink,progress,timeout)
    except _UPError:
        raise
    except _up_urlerr.HTTPError as exc:
        raise _UPError("서버 응답 %d"%exc.code,"http")
    except (_up_urlerr.URLError,OSError,ValueError) as exc:
        reason=getattr(exc,"reason",exc)
        if isinstance(reason,_UPError):raise reason
        if isinstance(reason,_up_ssl.SSLError) and _up_os.name=="nt":
            if sink is not None:
                sink.seek(0)
                sink.truncate()
            try:return _up_wininet(url,hosts,accept,limit,sink,progress,timeout)
            except _UPError:raise
            except Exception as exc2:raise _UPError("인터넷에 연결할 수 없습니다 ("+str(exc2)+").","offline")
        raise _UPError("인터넷에 연결할 수 없습니다 ("+str(reason)+").","offline")

def _up_version_of(tag):
    m=_up_re.fullmatch(r"\s*[vV]?(\d{1,6}(?:\.\d{1,6}){0,3})\s*",tag or "")
    if not m:return None
    parts=[int(x) for x in m.group(1).split(".")]
    while len(parts)>1 and parts[-1]==0:parts.pop()
    return tuple(parts)

def _up_check(fetch=None):
    """Ask GitHub for the latest release. dict(state='same'|'newer', tag, ...). Raises _UPError."""
    raw,_,_=(fetch or _up_fetch)(_UP_API,_UP_API_HOSTS,"application/vnd.github+json",2_000_000)
    try:rel=_up_json.loads(raw.decode("utf-8"))
    except (ValueError,UnicodeDecodeError):raise _UPError("릴리스 정보를 읽지 못했습니다.")
    if not isinstance(rel,dict):raise _UPError("릴리스 정보를 읽지 못했습니다.")
    tag=rel.get("tag_name") if isinstance(rel.get("tag_name"),str) else ""
    ver=_up_version_of(tag)
    if ver is None:raise _UPError("릴리스 번호(%s)를 읽을 수 없습니다."%tag[:30])
    info=dict(state="same",tag=tag,version=ver)
    if ver<=(_UP_VERSION,) or rel.get("draft") or rel.get("prerelease"):return info
    assets=[a for a in rel.get("assets") or () if isinstance(a,dict) and a.get("name")==_UP_ASSET]
    if len(assets)!=1:raise _UPError("새 릴리스 %s에 %s 파일이 없습니다."%(tag,_UP_ASSET))
    a=assets[0]
    url=a.get("browser_download_url")
    if not isinstance(url,str) or not _up_host_ok(url,("github.com",),_UP_DL_PATH):
        raise _UPError("릴리스 파일 주소가 이 저장소가 아닙니다.")
    size=a.get("size")
    if type(size) is not int or not 0<size<=_UP_EXE_MAX:raise _UPError("릴리스 파일 크기가 올바르지 않습니다.")
    body=rel.get("body") if isinstance(rel.get("body"),str) else ""
    found={h.lower() for h in _UP_SHA_LINE.findall(body)}
    if len(found)>1:raise _UPError("릴리스 설명에 SHA256 값이 여러 개 있어 업데이트하지 않습니다.","hash")
    digest=a.get("digest")
    gh=digest[7:].lower() if isinstance(digest,str) and digest.lower().startswith("sha256:") else ""
    if gh and not _up_re.fullmatch(r"[0-9a-f]{64}",gh):gh=""
    sha=next(iter(found),"") or gh
    if not sha:raise _UPError("릴리스에 SHA256 값이 없어 업데이트하지 않습니다.","hash")
    if gh and gh!=sha:raise _UPError("릴리스 설명의 SHA256과 GitHub가 계산한 값이 달라 업데이트하지 않습니다.","hash")
    notes=[l.strip() for l in body.splitlines() if l.strip() and not _UP_ANY_SHA.match(l)]
    page=rel.get("html_url")
    if not isinstance(page,str) or not _up_host_ok(page,("github.com",),"/%s/%s/releases/"%(_UP_OWNER,_UP_REPO)):page=_UP_PAGE
    info.update(state="newer",url=url,size=size,sha256=sha,notes=[l[:120] for l in notes[:8]],page=page)
    return info

# ---------------- replacing the running exe ----------------
def _up_target():
    if not getattr(_up_sys,"frozen",False):raise _UPError("EXE 파일로 실행할 때만 업데이트할 수 있습니다.")
    return _up_os.path.abspath(_up_sys.executable)

def _up_perm_message(folder):
    return ("이 폴더에 쓸 권한이 없어 업데이트할 수 없습니다.\n"+folder+"\n\n"
            "프로그램을 바탕화면이나 C:\\신신 같은 일반 폴더로 옮겨서 실행하거나, "
            "릴리스 페이지에서 새 EXE를 받아 직접 바꿔 주세요.")

def _up_writable(exe):
    """Create and remove the .new file once, so a folder without permission is reported before downloading."""
    path=exe+".new"
    try:
        with open(path,"wb"):pass
        _up_os.remove(path)
        return True
    except OSError:
        return False

def _up_install(info,exe,fetch=None,progress=None,fs=None,os_bits=None):
    """Download to <exe>.new, check SHA256, then <exe> -> <exe>.old and <exe>.new -> <exe>.
    Returns the .old path. Any failure leaves <exe> as it was and raises _UPError."""
    fs=fs or _up_os
    new,old=exe+".new",exe+".old"
    folder=_up_os.path.dirname(exe)
    try:sink=open(new,"wb")
    except OSError:raise _UPError(_up_perm_message(folder),"perm")
    try:
        with sink:
            _,sha,size=(fetch or _up_fetch)(info["url"],_UP_DL_HOSTS,"application/octet-stream",
                                            min(_UP_EXE_MAX,info["size"]+1),sink=sink,progress=progress,timeout=30)
        if size!=info["size"]:raise _UPError("받은 파일 크기가 릴리스와 다릅니다. 다시 시도해 주세요.","hash")
        if sha!=info["sha256"]:
            raise _UPError("받은 파일의 SHA256 값이 릴리스에 적힌 값과 달라서 바꾸지 않았습니다.\n받은 값: "+sha,"hash")
        with open(new,"rb") as f:head=f.read(4096)
        if head[:2]!=b"MZ":raise _UPError("받은 파일이 Windows 실행 파일이 아닙니다.","hash")
        bits=_up_exe_bits(head)
        if bits is None:raise _UPError("받은 파일이 이 PC에서 실행할 수 있는 Windows 프로그램이 아니라서 바꾸지 않았습니다.","hash")
        if bits>(os_bits or _ds_os_bits()):
            raise _UPError("받은 파일은 64비트용이라 이 32비트 Windows에서는 실행되지 않습니다. 바꾸지 않았습니다.","hash")
    except BaseException:
        try:fs.remove(new)
        except OSError:pass
        raise
    if fs.path.exists(old):
        try:fs.remove(old)
        except OSError:old=exe+".old%d"%int(_up_time.time())   # an older copy may still be running
    try:
        fs.replace(exe,old)
    except OSError as exc:
        try:fs.remove(new)
        except OSError:pass
        if isinstance(exc,PermissionError):raise _UPError(_up_perm_message(folder),"perm")
        raise _UPError("지금 실행 파일의 이름을 바꾸지 못해 업데이트하지 않았습니다 ("+str(exc)+").","rename")
    try:
        fs.replace(new,exe)
    except OSError as exc:
        try:fs.replace(old,exe)                                # roll back
        except OSError:
            raise _UPError("새 파일로 바꾸지 못했습니다. 원래 파일은 "+old+" 이름으로 남아 있으니 "
                           "이름 끝의 .old를 지워 되돌려 주세요.","rename")
        try:fs.remove(new)
        except OSError:pass
        raise _UPError("새 파일로 바꾸지 못해 원래 버전을 그대로 둡니다 ("+str(exc)+").","rename")
    return old

def _up_restart(exe,old,popen=None,fs=None):
    """Start the new exe as a fresh PyInstaller process. On failure, put the old exe back and raise."""
    fs=fs or _up_os
    env={k:v for k,v in _up_os.environ.items() if not k.startswith("_PYI") and k not in ("_MEIPASS2","_MEIPASS")}
    env["PYINSTALLER_RESET_ENVIRONMENT"]="1"
    flags=getattr(_up_sp,"DETACHED_PROCESS",0)|getattr(_up_sp,"CREATE_NEW_PROCESS_GROUP",0)
    try:
        (popen or _up_sp.Popen)([exe],cwd=_up_os.path.dirname(exe),env=env,close_fds=True,creationflags=flags)
    except OSError as exc:
        try:
            fs.replace(exe,exe+".new")
            fs.replace(old,exe)
        except OSError:
            raise _UPError("새 버전을 시작하지 못했습니다. 프로그램을 직접 다시 실행해 주세요.","restart")
        raise _UPError("새 버전을 시작하지 못해 원래 버전으로 되돌렸습니다 ("+str(exc)+").","restart")

def _up_cleanup(exe,fs=None,tries=8,wait=1.5):
    """Remove <exe>.old / .new left by an update. The old process may still be closing, so retry a few times."""
    fs=fs or _up_os
    folder,base=_up_os.path.split(exe)
    try:names=[n for n in fs.listdir(folder) if n.startswith(base+".old") or n==base+".new"]
    except OSError:return []
    left=[]
    for n in names:
        path=_up_os.path.join(folder,n)
        for i in range(tries):
            try:
                fs.remove(path)
                break
            except FileNotFoundError:
                break
            except OSError:
                if i==tries-1:left.append(path)
                else:_up_time.sleep(wait)
    return left

# ---------------- equipment data ----------------
def _up_cache_path():
    base=_up_os.environ.get("LOCALAPPDATA")
    return _up_os.path.join(base,"신신엠엔씨-테스트","devices.json") if base else None

def _up_load_cache(path=None):
    """Use the saved copy from an earlier download when it is newer than the built-in data."""
    path=path or _up_cache_path()
    if not path:return False
    try:
        with open(path,"rb") as f:raw=f.read(_DI_DATA_MAX+1)
        parsed=_di_parse_doc(raw,_UP_VERSION)
    except (OSError,_DIDataError):
        return False
    if parsed["version"]<=_DI_DATA_VERSION:return False
    _di_use(parsed,"저장본")
    return True

def _up_checked_path():
    cache=_up_cache_path()
    return _up_os.path.join(_up_os.path.dirname(cache),"checked.txt") if cache else None

def _up_load_checked(path=None):
    """v9: when GitHub was last reached (shown in the 장비확인 footer, also on an offline start)."""
    path=path or _up_checked_path()
    if not path:return ""
    try:
        with open(path,"r",encoding="utf-8") as f:text=f.read(40).strip()
    except (OSError,ValueError):return ""
    return text if _up_re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d",text) else ""

def _up_save_checked(stamp,path=None):
    path=path or _up_checked_path()
    if not path:return False
    try:
        _up_os.makedirs(_up_os.path.dirname(path),exist_ok=True)
        with open(path,"w",encoding="utf-8") as f:f.write(stamp)
        return True
    except OSError:return False

def _up_save_cache(raw,path=None):
    path=path or _up_cache_path()
    if not path:return False
    try:
        _up_os.makedirs(_up_os.path.dirname(path),exist_ok=True)
        tmp=path+".tmp"
        with open(tmp,"wb") as f:f.write(raw)
        _up_os.replace(tmp,path)
        return True
    except OSError:
        return False

def _up_get_data(fetch=None):
    """Download and check data/devices.json. Returns (parsed, raw). Raises _UPError."""
    raw,_,_=(fetch or _up_fetch)(_UP_DATA_URL,_UP_DATA_HOSTS,"application/json",_DI_DATA_MAX+1)
    try:return _di_parse_doc(raw,_UP_VERSION),raw
    except _DIDataError as exc:raise _UPError("GitHub의 장비 데이터를 쓰지 않았습니다: "+str(exc),"data")

def _up_data_label():
    src={"내장":"프로그램 내장","저장본":"전에 받은 최신본","최신":"GitHub 최신"}.get(_DI_DATA_SOURCE,_DI_DATA_SOURCE)
    return "장비 데이터 v%d (%s%s)"%(_DI_DATA_VERSION,src,", "+_DI_DATA_UPDATED if _DI_DATA_UPDATED else "")

# ---------------- UI glue ----------------
class _UPJob:
    """Like _DSWork, but keeps the message's line breaks for the dialog."""
    def __init__(self,fn):
        self.done=_up_thr.Event()
        self.value=None
        self.error=""
        def run():
            try:self.value=fn()
            except _UPError as exc:self.error=str(exc)
            except Exception as exc:self.error=type(exc).__name__+": "+str(exc)
            finally:self.done.set()
        _up_thr.Thread(target=run,daemon=True).start()

class _UPUpdater:
    """Owned by _UIShell. Background checks never touch widgets; the Tk thread polls their result."""
    def __init__(self,root,shell,auto=None):
        self.root=root
        self.shell=shell
        self.auto=getattr(_up_sys,"frozen",False) and _up_os.name=="nt" if auto is None else auto
        self.work=None
        self.asked=set()
        self.busy=False
        self.listeners=[]
        self.result=""                  # v8: last check's outcome, shown in the 장비확인 footer
        self.checked=_up_load_checked()  # v9: last time GitHub answered ("YYYY-MM-DD HH:MM"), kept between runs
        if self.auto:
            try:_up_thr.Thread(target=_up_cleanup,args=(_up_target(),),daemon=True).start()
            except Exception:pass
    def notify(self):
        for fn in self.listeners:
            try:fn()
            except Exception:pass
    def start(self,manual=False):
        """Data first (applied silently), then the release check."""
        if self.work or self.busy:
            if manual:_up_mb.showinfo("업데이트 확인","이미 확인하고 있습니다. 잠시 후 다시 눌러 주세요.",parent=self.root)
            return
        self.manual=manual
        def job(cancel):
            out={}
            try:out["data"]=_up_get_data()
            except _UPError as exc:out["data_error"]=exc
            try:out["release"]=_up_check()
            except _UPError as exc:out["release_error"]=exc
            return out
        self.work=_DSWork(job)
        self.notify()
        self.root.after(200,self.poll)
    def poll(self):
        if not self.work.done.is_set():
            self.root.after(200,self.poll)
            return
        job,self.work=self.work,None
        out=job.value or {"release_error":_UPError(job.error or "확인하지 못했습니다.")}
        data_msg=self.apply_data(out)
        if "data" in out:
            self.checked=_up_time.strftime("%Y-%m-%d %H:%M")
            _up_save_checked(self.checked)
        rel=out.get("release")
        self.result=self.summary(out,rel)
        self.notify()
        if rel and rel["state"]=="newer":
            self.offer(rel,data_msg)
        elif self.manual:
            lines=[]
            if rel:lines.append("프로그램 v%d은 최신 버전입니다."%_UP_VERSION)
            else:lines.append("프로그램 업데이트를 확인하지 못했습니다.\n"+str(out.get("release_error")))
            lines.append(data_msg)
            _up_mb.showinfo("업데이트 확인","\n\n".join(lines),parent=self.root)
    def summary(self,out,rel):
        """One short footer note; offline stays a quiet note, never a popup."""
        stamp=_up_time.strftime("%H:%M")
        if not rel and "data" not in out:return "%s 확인: 인터넷 연결 안 됨"%stamp
        parts=[]
        if rel:parts.append("새 버전 %s 있음"%rel["tag"] if rel["state"]=="newer" else "프로그램 최신")
        else:parts.append("프로그램 확인 못 함")
        if "data" in out:parts.append("데이터 최신" if out["data"][0]["version"]<=_DI_DATA_VERSION else "데이터 확인됨")
        else:parts.append("데이터 확인 못 함")
        return "%s 확인: %s"%(stamp,", ".join(parts))
    def apply_data(self,out):
        if "data" in out:
            parsed,raw=out["data"]
            if parsed["version"]>_DI_DATA_VERSION:
                old=_DI_DATA_VERSION
                _di_use(parsed,"최신")
                _up_save_cache(raw)
                try:self.shell.touch.data_changed()
                except Exception:pass
                return "장비 데이터를 v%d에서 v%d로 바꿨습니다."%(old,parsed["version"])
            if parsed["version"]==_DI_DATA_VERSION:return "장비 데이터 v%d은 최신입니다."%_DI_DATA_VERSION
            return "장비 데이터 v%d을 씁니다 (GitHub은 v%d)."%(_DI_DATA_VERSION,parsed["version"])
        return "장비 데이터는 확인하지 못해 지금 데이터(v%d)를 씁니다.\n%s"%(_DI_DATA_VERSION,out.get("data_error",""))
    def offer(self,rel,data_msg=""):
        if not self.manual and rel["tag"] in self.asked:return
        if getattr(self.root,"is_testing",False):           # never interrupt a printer test
            self.root.after(5000,lambda:self.offer(rel,data_msg))
            return
        self.asked.add(rel["tag"])
        # v9 (user's decision "바로 변경하는걸로해줘"): no question; download, swap and restart right away.
        # Still waits while a printer test runs, and still checks size, SHA256 and 32/64-bit before swapping.
        self.install(rel)
    def open_page(self,url):
        try:_up_os.startfile(url)
        except Exception:pass
    def install(self,rel):
        try:exe=_up_target()
        except _UPError as exc:
            _up_mb.showinfo("프로그램 업데이트",str(exc),parent=self.root)
            return
        if not _up_writable(exe):
            if _up_mb.askyesno("프로그램 업데이트",_up_perm_message(_up_os.path.dirname(exe))+"\n\n릴리스 페이지를 열까요?",parent=self.root):
                self.open_page(rel["page"])
            return
        self.busy=True
        self.notify()
        win=_ds_tk.Toplevel(self.root)
        win.title("프로그램 업데이트")
        win.transient(self.root)
        win.resizable(False,False)
        win.configure(bg="white",padx=22,pady=18)
        win.protocol("WM_DELETE_WINDOW",lambda:None)
        _ui_label(win,rel["tag"]+" 받는 중…",16,True,bg="white").pack(anchor="w")
        state=_ui_label(win,"연결 중…",13,False,_DS_NOTE,bg="white",width=34)
        state.pack(anchor="w",pady=(6,0))
        try:win.grab_set()
        except Exception:pass
        seen=[0,rel["size"]]
        def progress(done,total):seen[0]=done
        work=_UPJob(lambda:_up_install(rel,exe,progress=progress))
        def tick():
            mb=1024*1024
            state.configure(text="%.1f / %.1f MB"%(seen[0]/mb,seen[1]/mb))
            if not work.done.is_set():
                self.root.after(150,tick)
                return
            if work.value:
                state.configure(text="바꿨습니다. 새 버전을 시작합니다…")
                win.update()
                try:
                    _up_restart(exe,work.value)
                except _UPError as exc:
                    self.busy=False
                    self.notify()
                    win.destroy()
                    _up_mb.showerror("프로그램 업데이트",str(exc),parent=self.root)
                    return
                self.root.after(300,self.root.destroy)
                return
            self.busy=False
            self.notify()
            win.destroy()
            _up_mb.showerror("프로그램 업데이트","업데이트하지 못했습니다. 지금 버전을 그대로 씁니다.\n\n"+(work.error or "알 수 없는 오류"),parent=self.root)
        self.root.after(150,tick)
