"""v2 disk tab logic: safety classes, cleanup estimate and file types. Sample data only."""
from pathlib import Path
import os, tempfile, threading, unittest
from combine import combined
ctx={"__name__":"disk_v2"}
exec(compile(combined(),"sinsin_app.py","exec"),ctx)
MB=1024*1024
class DiskV2(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.top=Path(temp.name)/"drive"
        files={
            "Windows/System32/kernel.dll":5*MB,
            "Program Files/App/app.exe":3*MB,
            "Users/pos/AppData/Local/Temp/a1b2.tmp":2*MB,
            "Users/pos/AppData/Local/Temp/debug.log":1*MB,
            "Users/pos/AppData/Local/Temp/~lock.tmp":1*MB,
            "Users/pos/AppData/Local/Temp/keep.docx.tmp":1*MB,
            "Users/pos/AppData/Local/Temp/sub/b.tmp":1*MB,
            "Users/pos/AppData/Local/Temp/setup_x/c.tmp":1*MB,
            "Users/pos/AppData/Local/Temp/_MEI12345/python314.dll":1*MB,
            "Users/pos/AppData/Local/Google/Chrome/User Data/Default/Cache/Cache_Data/0123456789abcdef_0":1*MB,
            "Users/pos/AppData/Local/Google/Chrome/User Data/Default/Cache/Cache_Data/index":1*MB,
            "Users/pos/AppData/Roaming/set.ini":1*MB,
            "Users/pos/Downloads/안내.pdf":2*MB,
            "Users/pos/Downloads/tool.exe":2*MB,
            "Users/pos/Downloads/old/영상.mp4":1*MB,
            "Users/pos/Documents/매출.xlsx":4*MB,
            "POS_Backup/backup.zip":6*MB,
            "pagefile.sys":3*MB,
        }
        for name,size in files.items():
            p=self.top/name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(b"\0"*size)
        local=self.top/"Users/pos/AppData/Local"
        self.roots={0:str(local/"Temp"),1:str(self.top/"Users/pos/Downloads"),
                    3:str(local/"Google/Chrome/User Data"),4:str(local/"Microsoft/Edge/User Data")}
        self.scan=ctx["_DSScan"](str(self.top)).run()
        self.stop=threading.Event()
        self.safe=ctx["_ds_safety_for"](self.scan.root,str(self.top),self.stop,self.roots)
    def item(self,rel):
        path=self.top/rel
        node=self.scan.root
        for part in Path(rel).parts:
            nxt=ctx["_ds_child"](node,part)
            if nxt is None:return ctx["_DSItem"](path.name,str(path),path.stat().st_size)
            node=nxt
        return ctx["_DSItem"](path.name,str(path),node.size,node)
    def test_estimate_uses_cleanup_rules(self):
        # v9: everything in Temp (7 MB) except a running program's _MEI folder.
        self.assertEqual(self.safe.parts[0],7*MB)
        self.assertEqual(self.safe.parts[1],2*MB)       # 안내.pdf only, top level only
        self.assertEqual(self.safe.parts[3],1*MB)       # recognized cache entry only
        self.assertNotIn(4,self.safe.parts)             # not scanned: no guess
        self.assertEqual(self.safe.cleanable,10*MB)
    def test_system_and_user(self):
        appdata=self.item("Users/pos/AppData").size
        self.assertEqual(self.safe.system,5*MB+3*MB+3*MB+appdata-8*MB)
        self.assertEqual(self.safe.userdata,self.scan.root.size-self.safe.system-10*MB)
        self.assertTrue(self.safe.whole_drive() is False)
    def test_kinds(self):
        k=lambda rel:self.safe.kind_of(self.item(rel))
        self.assertEqual(k("Windows"),0)
        self.assertEqual(k("Users"),0)
        self.assertEqual(k("pagefile.sys"),0)
        self.assertEqual(k("Users/pos"),1)
        self.assertEqual(k("POS_Backup"),1)
        self.assertEqual(k("Users/pos/AppData/Local/Temp"),2)
        self.assertEqual(k("Users/pos/AppData/Local/Temp/sub"),2)
        self.assertEqual(k("Users/pos/AppData/Local/Temp/setup_x"),2)
        self.assertEqual(k("Users/pos/AppData/Local/Temp/_MEI12345"),1)
        self.assertEqual(k("Users/pos/AppData/Local/Temp/a1b2.tmp"),2)
        self.assertEqual(k("Users/pos/AppData/Local/Temp/~lock.tmp"),2)
        self.assertEqual(k("Users/pos/Downloads"),2)
        self.assertEqual(k("Users/pos/Downloads/tool.exe"),1)
        self.assertEqual(k("Users/pos/Downloads/old"),1)
        self.assertEqual(self.safe.inside(self.item("Users")),10*MB)
        self.assertEqual(self.safe.inside(self.item("Users/pos/AppData/Local")),8*MB)
        self.assertEqual(self.safe.inside(self.item("POS_Backup")),0)
        self.assertIsNone(self.safe.kind_of(ctx["_DSItem"]("기타 3개","",1,other=2)))
    def test_segments(self):
        vol=(100*MB,40*MB,60*MB)
        parts=dict(self.safe.segments(vol))
        self.assertEqual(parts["free"],60*MB)
        self.assertEqual(parts["outside"],max(0,40*MB-self.scan.root.size))
        drive=ctx["_DSSafety"](self.scan.root,"C:\\",{})
        self.assertTrue(drive.whole_drive())
    def test_no_roots(self):
        safe=ctx["_ds_safety_for"](self.scan.root,str(self.top),self.stop,{})
        self.assertEqual(safe.cleanable,0)
        self.assertEqual(safe.kind_of(self.item("Users/pos/AppData/Local/Temp")),1)
    def test_types_and_filter(self):
        sizes,counts=ctx["_ds_types"](self.scan.root,self.stop)
        self.assertEqual(sum(sizes),self.scan.root.size)
        self.assertEqual(sum(counts),self.scan.n)
        self.assertEqual((sizes[0],counts[0]),(1*MB,1))          # 영상
        self.assertEqual(sizes[2],2*MB+4*MB)                      # 문서: pdf, xlsx
        self.assertEqual(sizes[3],2*MB+3*MB)                      # 설치파일: exe x2
        self.assertEqual(sizes[4],6*MB)                           # 압축·백업
        rows,n=ctx["_ds_view"](self.scan.root,str(self.top),True,"",0,self.stop,3)
        self.assertEqual(sorted(r.name for r in rows),["app.exe","tool.exe"])
        rows,n=ctx["_ds_view"](self.scan.root,str(self.top),True,"tool",0,self.stop,3)
        self.assertEqual([r.name for r in rows],["tool.exe"])
        self.stop.set()
        with self.assertRaises(ctx["_DSStop"]):ctx["_ds_types"](self.scan.root,self.stop)
    def test_cleanup_root_failure_is_quiet(self):
        original=ctx["_cl_root"]
        def boom(kind):raise OSError("no")
        ctx["_cl_root"]=boom
        try:self.assertEqual(ctx["_ds_cleanup_roots"](),{})
        finally:ctx["_cl_root"]=original
if __name__=="__main__":unittest.main(verbosity=2)
