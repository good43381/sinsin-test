"""v7/v8 updater: release check, download + SHA256, exe swap with rollback, restart, equipment data. Network and Windows mocked."""
import ctypes, hashlib, io, json, os, pathlib, shutil, ssl, tempfile, types, unittest, urllib.error
import tkinter as tk
from combine import combined, DATA
ctx={"__name__":"update_v7"}
exec(compile(combined(),"sinsin_app.py","exec"),ctx)
UPError=ctx["_UPError"]
OWNER,REPO=ctx["_UP_OWNER"],ctx["_UP_REPO"]
def pe(machine,body):
    """Smallest header the updater reads: MZ, e_lfanew at 0x3C, PE signature and machine."""
    return b"MZ"+bytes(0x3A)+(0x40).to_bytes(4,"little")+b"PE\0\0"+machine.to_bytes(2,"little")+body
NEW=pe(0x14C,b"new program "*1000)
SHA=hashlib.sha256(NEW).hexdigest()
URL="https://github.com/%s/%s/releases/download/v12/sinsin-test.exe"%(OWNER,REPO)

def release(tag="v12",body=None,assets=None,**kw):
    rel=dict(tag_name=tag,draft=False,prerelease=False,html_url="https://github.com/%s/%s/releases/tag/%s"%(OWNER,REPO,tag),
             body="새 기능 설명\nSHA256: "+SHA if body is None else body,
             assets=[dict(name="sinsin-test.exe",size=len(NEW),browser_download_url=URL)] if assets is None else assets)
    rel.update(kw)
    return rel

def api(rel):
    raw=json.dumps(rel).encode()
    def fetch(url,hosts,accept,limit,sink=None,progress=None,timeout=6):
        assert url==ctx["_UP_API"] and hosts==("api.github.com",)
        return raw,hashlib.sha256(raw).hexdigest(),len(raw)
    return fetch

def download(payload):
    def fetch(url,hosts,accept,limit,sink=None,progress=None,timeout=6):
        assert url==URL and "github.com" in hosts and sink is not None
        sink.write(payload)
        if progress:progress(len(payload),len(payload))
        return None,hashlib.sha256(payload).hexdigest(),len(payload)
    return fetch

class Versions(unittest.TestCase):
    def test_tags(self):
        v=ctx["_up_version_of"]
        self.assertEqual(v("v8"),(8,))
        self.assertEqual(v("7.0"),(7,))
        self.assertEqual(v("v7.1"),(7,1))
        self.assertIsNone(v("release-8"))
        self.assertIsNone(v(""))
        self.assertEqual(ctx["_UP_VERSION"],11)

class Check(unittest.TestCase):
    def test_newer(self):
        info=ctx["_up_check"](api(release()))
        self.assertEqual(info["state"],"newer")
        self.assertEqual((info["tag"],info["url"],info["size"],info["sha256"]),("v12",URL,len(NEW),SHA))
        self.assertEqual(info["notes"],["새 기능 설명"])
        self.assertTrue(info["page"].startswith("https://github.com/%s/%s/releases/"%(OWNER,REPO)))
    def test_same_or_older(self):
        for tag in ("v11","11","v11.0","v10","v9.9"):
            self.assertEqual(ctx["_up_check"](api(release(tag)))["state"],"same",tag)
    def test_prerelease_ignored(self):
        self.assertEqual(ctx["_up_check"](api(release(prerelease=True)))["state"],"same")
    def test_asset_problems(self):
        with self.assertRaises(UPError):ctx["_up_check"](api(release(assets=[])))
        bad=[dict(name="sinsin-test.exe",size=10,browser_download_url="https://github.com/someone/else/releases/download/v12/sinsin-test.exe")]
        with self.assertRaisesRegex(UPError,"저장소"):ctx["_up_check"](api(release(assets=bad)))
        http=[dict(name="sinsin-test.exe",size=10,browser_download_url=URL.replace("https","http"))]
        with self.assertRaises(UPError):ctx["_up_check"](api(release(assets=http)))
    def test_hash_required_and_consistent(self):
        with self.assertRaises(UPError) as c:ctx["_up_check"](api(release(body="설명만")))
        self.assertEqual(c.exception.kind,"hash")
        two="SHA256: "+SHA+"\nSHA256: "+"0"*64
        with self.assertRaises(UPError):ctx["_up_check"](api(release(body=two)))
        a=[dict(name="sinsin-test.exe",size=len(NEW),browser_download_url=URL,digest="sha256:"+"1"*64)]
        with self.assertRaisesRegex(UPError,"달라"):ctx["_up_check"](api(release(assets=a)))
        a[0]["digest"]="sha256:"+SHA
        self.assertEqual(ctx["_up_check"](api(release(assets=a,body="")))["sha256"],SHA)   # GitHub digest alone
    def test_markdown_sha_line(self):
        self.assertEqual(ctx["_up_check"](api(release(body="- **SHA256:** `%s`"%SHA.upper())))["sha256"],SHA)

class Fetch(unittest.TestCase):
    def setUp(self):self.saved={k:ctx[k] for k in ("_up_urllib","_up_wininet","_up_os")}
    def tearDown(self):ctx.update(self.saved)
    def test_offline(self):
        def boom(*a):raise urllib.error.URLError(OSError("getaddrinfo failed"))
        ctx["_up_urllib"]=boom
        with self.assertRaises(UPError) as c:ctx["_up_fetch"](ctx["_UP_API"],("api.github.com",),"x",10)
        self.assertEqual(c.exception.kind,"offline")
        ctx["_up_urllib"]=lambda *a:(_ for _ in ()).throw(TimeoutError("timed out"))
        with self.assertRaises(UPError):ctx["_up_fetch"](ctx["_UP_API"],("api.github.com",),"x",10)
    def test_refuses_other_hosts(self):
        with self.assertRaises(UPError):ctx["_up_fetch"]("https://example.com/x",("api.github.com",),"x",10)
        with self.assertRaises(UPError):ctx["_up_fetch"]("http://api.github.com/x",("api.github.com",),"x",10)
        h=ctx["_UPRedirect"](("github.com",))
        req=types.SimpleNamespace(full_url="https://github.com/a")
        with self.assertRaises(UPError):h.redirect_request(req,None,302,"",{},"https://evil.example/x")
        with self.assertRaises(UPError):h.redirect_request(req,None,302,"",{},"http://github.com/x")
    def test_ssl_failure_uses_windows_stack_on_windows(self):
        def tls(*a):raise urllib.error.URLError(ssl.SSLCertVerificationError("unable to get local issuer certificate"))
        ctx["_up_urllib"]=tls
        calls=[]
        ctx["_up_wininet"]=lambda *a:(calls.append(a[0]),(b"ok","h",2))[1]
        ctx["_up_os"]=types.SimpleNamespace(name="nt")
        self.assertEqual(ctx["_up_fetch"](ctx["_UP_API"],("api.github.com",),"x",10)[0],b"ok")
        self.assertEqual(calls,[ctx["_UP_API"]])
        ctx["_up_os"]=types.SimpleNamespace(name="posix")
        with self.assertRaises(UPError):ctx["_up_fetch"](ctx["_UP_API"],("api.github.com",),"x",10)

class FakeNet:
    """WinINet stand-in: answers status 200, final URL, content and length."""
    def __init__(self,url,body,status=200):
        self.url,self.body,self.status,self.pos,self.closed=url,body,status,0,0
        o=self
        def fn(f):
            f.argtypes=f.restype=None
            return f
        class F:
            def __init__(s,f):s.f=f;s.argtypes=s.restype=None
            def __call__(s,*a):return s.f(*a)
        def query(h,what,buf,n,idx):
            buf._obj.value=o.status if what&0xFFFF==19 else len(o.body)
            return 1
        def opt(h,what,buf,n):
            buf.value=o.url
            return 1
        def read(h,block,size,got):
            chunk=o.body[o.pos:o.pos+size]
            ctypes.memmove(block,chunk,len(chunk))
            o.pos+=len(chunk)
            got._obj.value=len(chunk)
            return 1
        for name,f in dict(InternetOpenW=lambda *a:1,InternetOpenUrlW=lambda *a:2,InternetSetOptionW=lambda *a:1,
                           HttpQueryInfoW=query,InternetQueryOptionW=opt,InternetReadFile=read,
                           InternetCloseHandle=lambda h:setattr(o,"closed",o.closed+1)).items():
            setattr(self,name,F(f))

class WinInet(unittest.TestCase):
    def run_net(self,net):
        fake=types.SimpleNamespace(**{k:getattr(ctypes,k) for k in ("c_void_p","POINTER","byref","sizeof","create_unicode_buffer","create_string_buffer")})
        fake.WinDLL=lambda name,**k:net
        fake.get_last_error=lambda:12029
        return ctx["_up_wininet"](ctx["_UP_DATA_URL"],("raw.githubusercontent.com",),"application/json",10**6,None,None,6,ct=fake)
    def test_reads_body(self):
        body=b"x"*150000
        net=FakeNet(ctx["_UP_DATA_URL"],body)
        data,sha,size=self.run_net(net)
        self.assertEqual((data,sha,size),(body,hashlib.sha256(body).hexdigest(),len(body)))
        self.assertEqual(net.closed,2)
    def test_wrong_final_host_or_status(self):
        with self.assertRaises(UPError):self.run_net(FakeNet("https://evil.example/devices.json",b"{}"))
        with self.assertRaises(UPError):self.run_net(FakeNet(ctx["_UP_DATA_URL"],b"{}",404))

class Install(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.mkdtemp()
        self.exe=os.path.join(self.dir,"신신엠엔씨-테스트.exe")
        pathlib.Path(self.exe).write_bytes(b"MZ old")
        self.info=ctx["_up_check"](api(release()))
    def tearDown(self):shutil.rmtree(self.dir,ignore_errors=True)
    def files(self):return sorted(os.listdir(self.dir))
    def test_newer_replaces_and_keeps_old(self):
        seen=[]
        old=ctx["_up_install"](self.info,self.exe,fetch=download(NEW),progress=lambda d,t:seen.append(d))
        self.assertEqual(pathlib.Path(self.exe).read_bytes(),NEW)
        self.assertEqual(pathlib.Path(old).read_bytes(),b"MZ old")
        self.assertEqual(self.files(),["신신엠엔씨-테스트.exe","신신엠엔씨-테스트.exe.old"])
        self.assertEqual(seen,[len(NEW)])
        self.assertEqual(ctx["_up_cleanup"](self.exe,wait=0),[])
        self.assertEqual(self.files(),["신신엠엔씨-테스트.exe"])
    def test_bad_hash_changes_nothing(self):
        with self.assertRaises(UPError) as c:ctx["_up_install"](self.info,self.exe,fetch=download(b"MZ"+b"evil program "*923))
        self.assertEqual(c.exception.kind,"hash")
        self.assertEqual(pathlib.Path(self.exe).read_bytes(),b"MZ old")
        self.assertEqual(self.files(),["신신엠엔씨-테스트.exe"])
    def test_not_an_exe(self):
        payload=b"<html>"+NEW[6:]
        info=dict(self.info,sha256=hashlib.sha256(payload).hexdigest())
        with self.assertRaises(UPError):ctx["_up_install"](info,self.exe,fetch=download(payload))
        self.assertEqual(self.files(),["신신엠엔씨-테스트.exe"])
    def test_offline_during_download(self):
        def cut(*a,**k):raise UPError("인터넷에 연결할 수 없습니다.","offline")
        with self.assertRaises(UPError):ctx["_up_install"](self.info,self.exe,fetch=cut)
        self.assertEqual(self.files(),["신신엠엔씨-테스트.exe"])
    def fs(self,fail_at):
        calls=[]
        def replace(a,b):
            calls.append((os.path.basename(a),os.path.basename(b)))
            if len(calls)==fail_at:raise PermissionError(5,"Access is denied")
            os.replace(a,b)
        return types.SimpleNamespace(replace=replace,remove=os.remove,path=os.path,listdir=os.listdir),calls
    def test_rename_failure_running_exe(self):
        fs,calls=self.fs(1)
        with self.assertRaises(UPError):ctx["_up_install"](self.info,self.exe,fetch=download(NEW),fs=fs)
        self.assertEqual(pathlib.Path(self.exe).read_bytes(),b"MZ old")
        self.assertEqual(self.files(),["신신엠엔씨-테스트.exe"])
    def test_second_rename_failure_rolls_back(self):
        fs,calls=self.fs(2)
        with self.assertRaises(UPError) as c:ctx["_up_install"](self.info,self.exe,fetch=download(NEW),fs=fs)
        self.assertEqual(c.exception.kind,"rename")
        self.assertEqual(calls[-1],("신신엠엔씨-테스트.exe.old","신신엠엔씨-테스트.exe"))
        self.assertEqual(pathlib.Path(self.exe).read_bytes(),b"MZ old")
        self.assertEqual(self.files(),["신신엠엔씨-테스트.exe"])
    def test_folder_without_permission(self):
        exe=os.path.join(self.dir,"없는폴더","신신엠엔씨-테스트.exe")   # open() fails like Program Files would
        self.assertFalse(ctx["_up_writable"](exe))
        with self.assertRaises(UPError) as c:ctx["_up_install"](self.info,exe,fetch=download(NEW))
        self.assertEqual(c.exception.kind,"perm")
        self.assertIn("권한",str(c.exception))
        self.assertTrue(ctx["_up_writable"](self.exe))
        self.assertEqual(self.files(),["신신엠엔씨-테스트.exe"])
    def test_restart_fresh_process(self):
        old=ctx["_up_install"](self.info,self.exe,fetch=download(NEW))
        seen=[]
        os.environ["_PYI_APPLICATION_HOME_DIR"]="C:\\temp\\_MEI1"
        try:ctx["_up_restart"](self.exe,old,popen=lambda args,**kw:seen.append((args,kw)))
        finally:del os.environ["_PYI_APPLICATION_HOME_DIR"]
        args,kw=seen[0]
        self.assertEqual(args,[self.exe])
        self.assertEqual(kw["env"]["PYINSTALLER_RESET_ENVIRONMENT"],"1")
        self.assertFalse(any(k.startswith("_PYI") for k in kw["env"]))
    def test_restart_failure_puts_old_back(self):
        old=ctx["_up_install"](self.info,self.exe,fetch=download(NEW))
        def fail(*a,**k):raise OSError(193,"not a valid Win32 application")
        with self.assertRaises(UPError):ctx["_up_restart"](self.exe,old,popen=fail)
        self.assertEqual(pathlib.Path(self.exe).read_bytes(),b"MZ old")

def data_doc(version=2,**kw):
    doc=json.loads(DATA.read_text(encoding="utf-8"))
    doc["data_version"]=version
    doc["models"].append(dict(maker="아임유",name="시험 모델 X1",kind="POS",codes=["X1TEST"],res=[[1024,768]],smbios=[["SystemProductName","X1TEST"]]))
    doc.update(kw)
    return json.dumps(doc,ensure_ascii=False).encode("utf-8")

def raw_fetch(payload):
    def fetch(url,hosts,accept,limit,sink=None,progress=None,timeout=6):
        assert url==ctx["_UP_DATA_URL"] and hosts==("raw.githubusercontent.com",)
        return payload,"",len(payload)
    return fetch

class Data(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.mkdtemp()
        self.cache=os.path.join(self.dir,"devices.json")
    def tearDown(self):
        ctx["_di_use"](ctx["_DI_BUILTIN"],"내장")
        shutil.rmtree(self.dir,ignore_errors=True)
    def test_builtin_is_the_json_file(self):
        self.assertEqual(ctx["_DI_DATA_SOURCE"],"내장")
        self.assertEqual(ctx["_DI_DATA_VERSION"],json.loads(DATA.read_text(encoding="utf-8"))["data_version"])
        self.assertEqual(len(ctx["_DI_MODELS"]),len(json.loads(DATA.read_text(encoding="utf-8"))["models"]))
        self.assertEqual(ctx["_DI_BRAND"]["아임유"],("IMU","IMUPOS","아임유"))
        m=next(m for m in ctx["_DI_MODELS"] if m["name"]=="J100")
        self.assertIn(("SystemProductName","EIBD-SGA"),m["smbios"])
        self.assertEqual(m["res"],((1024,768),))
    def test_download_valid(self):
        parsed,raw=ctx["_up_get_data"](raw_fetch(data_doc(2)))
        self.assertEqual(parsed["version"],2)
        self.assertEqual(parsed["models"][-1]["res"],((1024,768),))
    def test_download_invalid(self):
        bad=[b"<html>not json</html>",data_doc(2,format=2),data_doc(0),data_doc(2,min_app=99),
             json.dumps(dict(format=1,data_version=3,models=[dict(maker="a",name="b",kind="c",com="4")])).encode(),
             json.dumps(dict(format=1,data_version=3,models=[dict(maker="a",name="b",kind="c",res=[["1024","768"]])])).encode(),
             json.dumps(dict(format=1,data_version=3,models=[])).encode(),
             b" "*(ctx["_DI_DATA_MAX"]+1)]
        for payload in bad:
            with self.assertRaises(UPError) as c:ctx["_up_get_data"](raw_fetch(payload))
            self.assertEqual(c.exception.kind,"data")
        self.assertEqual(ctx["_DI_DATA_SOURCE"],"내장")
    def test_cache(self):
        self.assertFalse(ctx["_up_load_cache"](self.cache))                 # none yet
        self.assertTrue(ctx["_up_save_cache"](data_doc(1),self.cache))
        self.assertFalse(ctx["_up_load_cache"](self.cache))                 # not newer than built-in
        newer=ctx["_DI_DATA_VERSION"]+1
        self.assertTrue(ctx["_up_save_cache"](data_doc(newer),self.cache))
        self.assertTrue(ctx["_up_load_cache"](self.cache))
        self.assertEqual((ctx["_DI_DATA_VERSION"],ctx["_DI_DATA_SOURCE"]),(newer,"저장본"))
        self.assertEqual(ctx["_DI_MODELS"][-1]["name"],"시험 모델 X1")
        pathlib.Path(self.cache).write_text("{broken",encoding="utf-8")
        ctx["_di_use"](ctx["_DI_BUILTIN"],"내장")
        self.assertFalse(ctx["_up_load_cache"](self.cache))
    def test_new_data_judges_right_away(self):
        info=dict(smbios={"SystemProductName":"X1TEST","SystemManufacturer":"IMU"},cpu="Intel N97",displays=[(1024,768,True,"m")],com=[],printers=[],devices=[])
        before=[r for r in ctx["_di_match"](info)[0] if r["model"]["name"]=="시험 모델 X1"]
        self.assertEqual(before,[])
        parsed,_=ctx["_up_get_data"](raw_fetch(data_doc(2)))
        ctx["_di_use"](parsed,"최신")
        after=[r for r in ctx["_di_match"](info)[0] if r["model"]["name"]=="시험 모델 X1"]
        self.assertEqual(after[0]["level"],2)

class UI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=tk.Tk()
        cls.root.withdraw()
    @classmethod
    def tearDownClass(cls):cls.root.destroy()
    def setUp(self):
        self.saved={k:ctx[k] for k in ("_up_get_data","_up_check","_up_mb","_up_save_cache")}
        self.msgs=[]
        self.answer=False
        def box(kind):
            def f(title,msg,**kw):
                self.msgs.append((kind,title,msg))
                return self.answer
            return f
        ctx["_up_mb"]=types.SimpleNamespace(showinfo=box("info"),showerror=box("error"),askyesno=box("ask"))
        ctx["_up_save_cache"]=lambda raw,path=None:True
        self.changed=[]
        self.shell=types.SimpleNamespace(touch=types.SimpleNamespace(data_changed=lambda:self.changed.append(1)))
    def tearDown(self):
        ctx.update(self.saved)
        ctx["_di_use"](ctx["_DI_BUILTIN"],"내장")
    def run_check(self,data,rel,manual=True):
        def get_data():
            if isinstance(data,Exception):raise data
            return self.saved["_up_get_data"](raw_fetch(data))
        def check():
            if isinstance(rel,Exception):raise rel
            return self.saved["_up_check"](api(rel))
        ctx["_up_get_data"],ctx["_up_check"]=get_data,check
        up=ctx["_UPUpdater"](self.root,self.shell,auto=False)
        up.install=lambda r:self.msgs.append(("install",r["tag"],""))
        up.start(manual)
        import time
        end=time.time()+5
        while up.work and time.time()<end:
            self.root.update();time.sleep(.02)
        return up
    def test_manual_same_version_and_new_data(self):
        base=ctx["_DI_DATA_VERSION"]
        self.run_check(data_doc(base+2),release("v7"))
        self.assertEqual(self.changed,[1])
        self.assertEqual(ctx["_DI_DATA_SOURCE"],"최신")
        kind,title,msg=self.msgs[0]
        self.assertEqual(kind,"info")
        self.assertIn("최신 버전",msg)
        self.assertIn("v%d에서 v%d로"%(base,base+2),msg)
        self.assertIn("v%d (GitHub 최신"%(base+2),ctx["_up_data_label"]())
    def test_newer_program_installs_without_asking(self):
        # v9: the user chose to switch to a new version right away, without a question.
        up=self.run_check(data_doc(1),release("v12"),manual=False)
        self.assertEqual(self.msgs,[("install","v12","")])
        self.assertEqual(self.changed,[])
        self.msgs.clear()
        self.run_check(data_doc(1),release("v12"),manual=True)
        self.assertEqual(self.msgs,[("install","v12","")])
        up.offer({"tag":"v12","notes":[]})                             # the same start never installs twice
        self.assertEqual(len(self.msgs),1)
    def test_waits_for_printer_test(self):
        waits=[]
        class Root:
            is_testing=True
            def after(s,ms,fn):waits.append(ms)
        up=ctx["_UPUpdater"](Root(),self.shell,auto=False)
        up.manual=False
        up.install=lambda r:self.msgs.append(("install",r["tag"],""))
        up.offer({"tag":"v12","notes":[]})
        self.assertEqual((waits,self.msgs),([5000],[]))
    def test_auto_offline_is_silent(self):
        off=UPError("인터넷에 연결할 수 없습니다.","offline")
        self.run_check(off,off,manual=False)
        self.assertEqual(self.msgs,[])
        self.run_check(off,off,manual=True)
        self.assertEqual(self.msgs[0][0],"info")
        self.assertIn("확인하지 못했습니다",self.msgs[0][2])
    def test_bad_data_keeps_current(self):
        self.run_check(b"{not json",release("v7"),manual=True)
        self.assertEqual(ctx["_DI_DATA_SOURCE"],"내장")
        self.assertIn("쓰지 않았습니다",self.msgs[0][2])

if __name__=="__main__":
    unittest.main()
