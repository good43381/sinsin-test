"""v9 (2026-12-21): temp places of the user's 임시파일삭제 tool, IP printer port typed by hand,
PC IP and firewall state on the printer tab. Windows APIs and registry are mocked."""
import ctypes as c, os, sys, socket, unittest
from types import SimpleNamespace as Obj
from unittest.mock import patch
from combine import combined
ctx={"__name__":"v9"}
exec(compile(combined(),"sinsin_app.py","exec"),ctx)

class Layout(unittest.TestCase):
    def offsets(self,P):
        _,U,A=ctx["_ni_layout"](P)
        return {k:getattr(A,k).offset for k in ("Next","FirstUnicastAddress","FriendlyName","IfType","OperStatus","FirstGatewayAddress")},U.Address.offset
    def test_64bit(self):
        if c.sizeof(c.c_void_p)!=8:self.skipTest("64-bit host only")
        a,u=self.offsets(c.c_uint64)
        self.assertEqual(a,dict(Next=8,FirstUnicastAddress=24,FriendlyName=72,IfType=100,OperStatus=104,FirstGatewayAddress=208))
        self.assertEqual(u,16)
    def test_32bit(self):
        a,u=self.offsets(c.c_uint32)
        self.assertEqual(a,dict(Next=8,FirstUnicastAddress=16,FriendlyName=40,IfType=64,OperStatus=68,FirstGatewayAddress=164))
        self.assertEqual(u,12)

class Adapters(unittest.TestCase):
    def fake(self,rows):
        """Build real IP_ADAPTER_ADDRESSES records in memory, as Windows would."""
        S,U,A=ctx["_ni_layout"]()
        keep=[]
        def sa(ip):
            b=(c.c_ubyte*16)(2,0,0,0,*[int(x) for x in ip.split(".")])
            keep.append(b);return c.addressof(b)
        def chain(ips):
            first=None
            for ip in reversed(ips):
                u=U();u.Address.lpSockaddr=sa(ip);u.Address.iSockaddrLength=16;u.Next=first
                keep.append(u);first=c.addressof(u)
            return first
        recs=[]
        for name,ips,gate,status,kind in rows:
            a=A();n=c.create_unicode_buffer(name);keep.append(n)
            a.FriendlyName=c.addressof(n);a.FirstUnicastAddress=chain(ips);a.FirstGatewayAddress=chain([gate] if gate else [])
            a.OperStatus=status;a.IfType=kind;recs.append(a)
        size=c.sizeof(A)*len(recs)
        def api(fam,flags,res,buf,need):
            if need._obj.value<size:need._obj.value=size;return 111
            base=c.cast(buf,c.c_void_p).value
            for i,a in enumerate(recs):
                a.Next=base+(i+1)*c.sizeof(A) if i+1<len(recs) else None
                c.memmove(base+i*c.sizeof(A),c.addressof(a),c.sizeof(A))
            return 0
        api.keep=keep
        return api
    def test_reads_up_adapters(self):
        api=self.fake([("이더넷",["192.168.0.25"],"192.168.0.1",1,6),("Wi-Fi",["10.0.0.5","10.0.0.6"],"",1,71),
                       ("연결 안 됨",["169.254.3.3"],"",2,6),("Loopback",["127.0.0.1"],"",1,24)])
        self.assertEqual(ctx["_ni_adapters"](api),[("이더넷","192.168.0.25","192.168.0.1"),("Wi-Fi","10.0.0.5",""),("Wi-Fi","10.0.0.6","")])
    def test_no_data_and_error(self):
        self.assertEqual(ctx["_ni_adapters"](lambda *a:232),[])
        with self.assertRaises(OSError):ctx["_ni_adapters"](lambda *a:87)
    def test_fallback(self):
        with patch.dict(ctx,{"_ni_adapters":lambda:(_ for _ in ()).throw(OSError())}),\
             patch.object(socket,"gethostbyname_ex",lambda h:(h,[],["127.0.0.1","192.168.5.5"])):
            self.assertEqual(ctx["_ni_ip_list"](),[("","192.168.5.5","")])
    def test_texts(self):
        t=ctx["_ni_ip_text"]
        self.assertEqual(t([]),"PC IP 연결 없음")
        self.assertEqual(t([("Wi-Fi","10.0.0.5",""),("이더넷","192.168.0.25","192.168.0.1")]),"PC IP 192.168.0.25 외 1")
        self.assertEqual(t([("Wi-Fi","10.0.0.5","")]),"PC IP 10.0.0.5")

class Firewall(unittest.TestCase):
    def reg(self,values):
        class Key:
            def __init__(s,path):s.path=path
            def __enter__(s):return s
            def __exit__(s,*a):return False
        def open_key(root,path,res,access):
            self.assertEqual(access&0x0100,0x0100)          # 64-bit view, read only
            self.assertEqual(access&~0x0100,0x20019)        # KEY_READ, nothing that writes
            if path not in values:raise FileNotFoundError(path)
            return Key(path)
        def query(key,name):
            self.assertEqual(name,"EnableFirewall")
            return values[key.path],4
        return Obj(HKEY_LOCAL_MACHINE=0x80000002,KEY_READ=0x20019,REG_DWORD=4,OpenKey=open_key,QueryValueEx=query)
    def test_local_and_policy(self):
        L,Pq=ctx["_NI_FW_LOCAL"]+"\\",ctx["_NI_FW_POLICY"]+"\\"
        fw=ctx["_ni_firewall"](self.reg({L+"DomainProfile":1,L+"StandardProfile":1,L+"PublicProfile":1,Pq+"PublicProfile":0}),service=True)
        self.assertEqual(fw["profiles"],[("도메인",True,False),("개인",True,False),("공용",False,True)])
        self.assertEqual(ctx["_ni_fw_text"](fw),("방화벽 꺼짐: 공용","warn"))
        self.assertIn("공용   꺼짐   (그룹 정책)",ctx["_ni_detail"]([],fw))
    def test_summaries(self):
        f=lambda states,svc=True:ctx["_ni_fw_text"]({"profiles":[(n,s,False) for n,s in zip(("도메인","개인","공용"),states)],"service":svc})
        self.assertEqual(f((True,True,True)),("방화벽 켜짐","ok"))
        self.assertEqual(f((False,False,False)),("방화벽 꺼짐","warn"))
        self.assertEqual(f((True,False,False)),("방화벽 꺼짐: 개인·공용","warn"))
        self.assertEqual(f((None,None,None)),("방화벽 확인 불가","note"))
        self.assertEqual(f((True,True,True),False),("방화벽 서비스 중지","warn"))
    def test_nothing_readable(self):
        fw=ctx["_ni_firewall"](self.reg({}),service=None)
        self.assertEqual(ctx["_ni_fw_text"](fw)[0],"방화벽 확인 불가")
    def test_read_only(self):
        src=open(os.path.join(os.path.dirname(__file__),"netinfo.py"),encoding="utf-8").read()
        for word in ("SetValue","CreateKey","DeleteKey","ChangeServiceConfig","ControlService","netsh","StartService"):
            self.assertNotIn(word,src)

class Port(unittest.TestCase):
    def test_values(self):
        v=ctx["_ui_port_value"]
        for good,n in (("9100",9100),("1",1),("65535",65535),(" 8080 ",8080)):self.assertEqual(v(good),n)
        for bad in ("","0","65536","99999","12a","-1","٣","+80","1e3"):self.assertIsNone(v(bad),bad)

class TempPlaces(unittest.TestCase):
    def test_whole_folders(self):
        # v9 (user's decision): any ordinary file name in the three temp places; Downloads keeps its rules.
        ext=ctx["_cl_batch_ext"]
        for kind in (0,2,6):
            for name in ("a.png","setup.exe","~WRL0001.tmp",".lock","report.pdf","noext","데이터.bin"):
                self.assertEqual(ext(name,kind),"file",(kind,name))
            for name in ("con.txt","bad.","a\x01b","a:b","",'x?.tmp'):
                self.assertEqual(ext(name,kind),"",(kind,name))
        self.assertEqual(ext("a.tmp",1),"")
        self.assertTrue(ctx["_cl_allowed_header"]("file",b"MZ\x90"))
        self.assertEqual(ctx["_cl_file_mask"](0)&0x6,0)
        self.assertEqual(ctx["_cl_file_mask"](0)&0x401,0x401)          # read-only and links still stay
        self.assertEqual(ctx["_cl_file_mask"](1),ctx["_CL_BADATTR"])
    def test_folder_marks(self):
        bad=ctx["_cl_dir_bad"]
        hidden=Obj(st_file_attributes=0x2|0x4|0x1)
        self.assertFalse(bad(r"C:\U\AppData\Local\Microsoft\Windows\INetCache",hidden))
        self.assertTrue(bad(r"C:\U\AppData\Local\Temp",hidden))
        self.assertFalse(bad(r"C:\U\AppData\Local\Temp",hidden,True))
        self.assertTrue(bad(r"C:\U\INetCache",Obj(st_file_attributes=0x400)))    # links never
    def test_names(self):
        self.assertEqual(list(ctx["_CL_BATCH_NAMES"])[:3],[0,6,2])
        self.assertEqual(ctx["_CL_BATCH_NAMES"][6],"Windows Temp")

class Elevate(unittest.TestCase):
    def test_runas(self):
        calls=[]
        env={"PATH":"x","_PYI_APPLICATION_HOME_DIR":"y","_MEIPASS2":"z"}
        fake_os=Obj(name="nt",environ=env,path=os.path)
        def shell(hwnd,verb,exe,params,folder,show):
            calls.append((verb,exe,params,dict(fake_os.environ)))
            return 42
        with patch.dict(ctx,{"_ds_os":fake_os}),patch.object(sys,"frozen",True,create=True),patch.object(sys,"executable",r"C:\POS\sinsin-test.exe"):
            self.assertEqual(ctx["_cl_run_as_admin"](7,shell),0)
            self.assertEqual(ctx["_cl_run_as_admin"](7,lambda *a:5),5)
        verb,exe,params,seen=calls[0]
        self.assertEqual((verb,exe,params),("runas",r"C:\POS\sinsin-test.exe",None))
        self.assertEqual(seen,{"PATH":"x","PYINSTALLER_RESET_ENVIRONMENT":"1"})
        self.assertEqual(env,{"PATH":"x","_PYI_APPLICATION_HOME_DIR":"y","_MEIPASS2":"z"})   # put back afterwards
    def test_not_frozen(self):
        with patch.dict(ctx,{"_ds_os":Obj(name="nt",environ={},path=os.path)}):
            with self.assertRaises(OSError):ctx["_cl_run_as_admin"](1,lambda *a:42)
class CheckedTime(unittest.TestCase):
    def test_saved_and_loaded(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            path=os.path.join(t,"sub","checked.txt")
            self.assertEqual(ctx["_up_load_checked"](path),"")
            self.assertTrue(ctx["_up_save_checked"]("2026-12-21 14:52",path))
            self.assertEqual(ctx["_up_load_checked"](path),"2026-12-21 14:52")
            open(path,"w").write("garbage\nmore")
            self.assertEqual(ctx["_up_load_checked"](path),"")
    def test_poll_records_time_only_when_github_answered(self):
        saved=[]
        class Root:
            def after(self,ms,fn):pass
        with patch.dict(ctx,{"_up_save_checked":lambda s,p=None:saved.append(s),"_up_load_checked":lambda p=None:"2026-12-20 08:00"}):
            up=ctx["_UPUpdater"](Root(),Obj(touch=Obj(data_changed=lambda:None)),auto=False)
            self.assertEqual(up.checked,"2026-12-20 08:00")         # last run's time, also when offline now
            done=Obj(is_set=lambda:True)
            up.manual=False
            up.work=Obj(done=done,value={"data_error":ctx["_UPError"]("x","data"),"release_error":ctx["_UPError"]("y","net")},error="")
            up.poll()
            self.assertEqual((up.checked,saved),("2026-12-20 08:00",[]))
            parsed=ctx["_di_parse_doc"](ctx["_DI_BUILTIN_JSON"].encode())
            up.work=Obj(done=done,value={"data":(parsed,b""),"release":{"state":"same","tag":"v9"}},error="")
            up.poll()
            self.assertRegex(up.checked,r"^\d{4}-\d\d-\d\d \d\d:\d\d$")
            self.assertEqual(saved,[up.checked])
if __name__=="__main__":unittest.main(verbosity=2)
