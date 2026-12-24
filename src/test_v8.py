"""v8 (2026-12-18): one 32-bit exe for every PC, startup update check shown in the 장비확인 footer. Windows and network mocked."""
import hashlib, os, pathlib, re, shutil, tempfile, unittest
import test_update as U
ctx=U.ctx
SRC=pathlib.Path(__file__).with_name("updater.py").read_text(encoding="utf-8")

class OneAsset(unittest.TestCase):
    def test_single_asset_name(self):
        self.assertEqual(ctx["_UP_ASSET"],"sinsin-test.exe")
        self.assertEqual(ctx["_UP_UA"],"sinsin-test-updater/11")
        for name in ("_UP_X86","_UP_ARCH"):self.assertNotIn(name,ctx)
    def test_stray_x86_line_hidden_but_not_used(self):
        other="b"*64
        body="새 기능 설명\nSHA256: %s\nSHA256-x86: %s"%(U.SHA,other)
        info=ctx["_up_check"](U.api(U.release("v12",body=body)))
        self.assertEqual((info["sha256"],info["notes"]),(U.SHA,["새 기능 설명"]))

class Machine(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.mkdtemp()
        self.exe=os.path.join(self.dir,"신신엠엔씨-테스트.exe")
        pathlib.Path(self.exe).write_bytes(b"MZ old")
    def tearDown(self):shutil.rmtree(self.dir,ignore_errors=True)
    def install(self,payload,os_bits):
        info=dict(ctx["_up_check"](U.api(U.release("v12"))),sha256=hashlib.sha256(payload).hexdigest(),size=len(payload))
        def fetch(url,hosts,accept,limit,sink=None,progress=None,timeout=6):
            sink.write(payload)
            return None,hashlib.sha256(payload).hexdigest(),len(payload)
        return ctx["_up_install"](info,self.exe,fetch=fetch,os_bits=os_bits)
    def test_bits_from_header(self):
        bits=ctx["_up_exe_bits"]
        self.assertEqual(bits(U.pe(0x14C,b"x"*10)),32)
        self.assertEqual(bits(U.pe(0x8664,b"x"*10)),64)
        self.assertIsNone(bits(U.pe(0xAA64,b"x"*10)))                    # ARM64
        self.assertIsNone(bits(b"MZ"+b"\0"*100))
        self.assertIsNone(bits(b"MZ"))
    def test_32bit_exe_goes_on_both(self):
        for os_bits in (32,64):
            new=U.pe(0x14C,b"v12 %d "%os_bits*50)
            self.install(new,os_bits)
            self.assertEqual(pathlib.Path(self.exe).read_bytes(),new)
    def test_64bit_exe_never_on_32bit_windows(self):
        with self.assertRaisesRegex(ctx["_UPError"],"64비트용") as c:self.install(U.pe(0x8664,b"x64 "*50),32)
        self.assertEqual(c.exception.kind,"hash")
        self.assertEqual(pathlib.Path(self.exe).read_bytes(),b"MZ old")
        self.assertEqual(sorted(os.listdir(self.dir)),["신신엠엔씨-테스트.exe"])
        self.install(U.pe(0x8664,b"x64 "*50),64)                       # a 64-bit Windows may take it
    def test_unknown_machine_refused(self):
        with self.assertRaises(ctx["_UPError"]):self.install(U.pe(0xAA64,b"arm "*50),64)
        self.assertEqual(pathlib.Path(self.exe).read_bytes(),b"MZ old")

class Wow64(unittest.TestCase):
    def test_helpers_are_safe_off_windows(self):
        self.assertFalse(ctx["_ds_wow64"]())
        self.assertIn(ctx["_ds_os_bits"](),(32,64))
        self.assertIsNone(ctx["_ds_fsredir_off"]())
        ctx["_ds_fsredir_on"](None)
    def test_registry_reads_use_64bit_view(self):
        dev=pathlib.Path(__file__).with_name("device_id.py").read_text(encoding="utf-8")
        opens=re.findall(r"winreg\.OpenKey\([^)]*\)",dev)
        self.assertTrue(opens)
        for o in opens:self.assertIn("_DI_KEY_VIEW",o)
        self.assertEqual(ctx["_DI_KEY_VIEW"],0x0100)
    def test_scan_still_works(self):
        d=tempfile.mkdtemp()
        try:
            pathlib.Path(d,"a.txt").write_bytes(b"x"*100)
            os.mkdir(os.path.join(d,"sub"));pathlib.Path(d,"sub","b.bin").write_bytes(b"y"*50)
            s=ctx["_DSScan"](d).run()
            self.assertEqual((s.total,s.n),(150,2))
        finally:shutil.rmtree(d,ignore_errors=True)
    def test_no_64bit_only_guard(self):
        self.assertNotIn("64비트에서 실행해","".join(p.read_text(encoding="utf-8") for p in pathlib.Path(__file__).parent.glob("*.py") if p.name!="test_v8.py"))

class Startup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=U.tk.Tk()
        cls.root.withdraw()
    @classmethod
    def tearDownClass(cls):cls.root.destroy()
    setUp=U.UI.setUp
    tearDown=U.UI.tearDown
    run_check=U.UI.run_check
    def test_starts_right_away(self):
        shell=pathlib.Path(__file__).with_name("shell.py").read_text(encoding="utf-8")
        self.assertIn("root.after(300,self.updater.start)",shell)
    def test_result_latest(self):
        base=ctx["_DI_DATA_VERSION"]
        up=self.run_check(U.data_doc(base+1),U.release("v9"),manual=False)
        self.assertEqual(self.msgs,[])
        self.assertRegex(up.result,r"^\d\d:\d\d 확인: 프로그램 최신, 데이터 최신$")
        self.assertEqual(self.changed,[1])                              # new data: the PC is judged again
    def test_result_newer_program(self):
        up=self.run_check(U.data_doc(1),U.release("v12"),manual=False)
        self.assertIn("새 버전 v12 있음",up.result)
        self.assertEqual([m[0] for m in self.msgs],["install"])      # v9: no question
    def test_offline_is_a_quiet_note(self):
        off=ctx["_UPError"]("인터넷에 연결할 수 없습니다.","offline")
        up=self.run_check(off,off,manual=False)
        self.assertEqual(self.msgs,[])
        self.assertIn("인터넷 연결 안 됨",up.result)
    def test_half_failed(self):
        off=ctx["_UPError"]("x","offline")
        up=self.run_check(U.data_doc(1),off,manual=False)
        self.assertIn("프로그램 확인 못 함",up.result)

if __name__=="__main__":unittest.main()
