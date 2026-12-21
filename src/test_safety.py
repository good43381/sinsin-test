"""Uses only generated sample data. Never invokes a Windows file operation."""
from pathlib import Path
import os, sys, time, tempfile, threading, math, unittest
from combine import combined
ctx={"__name__":"safety"}
exec(compile(combined(),"sinsin_app.py","exec"),ctx)
class Safety(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dirs=[Path(temp.name)/n for n in ("Temp","Downloads","Windows")]
        for f in self.dirs:
            f.mkdir()
            (f/"Sub").mkdir()
            (f/"Sub"/"nested.tmp").write_bytes(b"cache")
            (f/"Sub"/"nested.pdf").write_bytes(b"%PDF-1.5")
        original=ctx["_cl_root"]
        ctx["_cl_root"]=lambda kind:str(self.dirs[kind]) if kind<2 else str(self.dirs[0].parent/"absent")
        self.addCleanup(ctx.__setitem__,"_cl_root",original)
        self.stop=threading.Event()
    def add(self,k,n,x):
        p=self.dirs[k]/n
        p.write_bytes(x)
        yearago=time.time()-366*86400
        os.utime(p,(yearago,yearago))
        return p
    def scan(self,kind,days=0):
        return ctx["_cl_scan"](self.stop,kind,days)
    def test_types(self):
        for k in [0,1]:
            for ext in ctx["_CL_BLOCK"]:
                name="sample."+ext
                for s in (name,name.upper(),name+".tmp",name+".txt",name+".PDF"):
                    self.assertFalse(ctx["_cl_ext"](s,k),s)
            for nm in ["../bad","C:\\app","a/b","LPT1","con","aux","setup","installer","a\u202eexe","a\0b","a:stream","\\server","a.exe (1)","a.exe ", "bad.exe.config", "a.zip", ".hidden","file?.doc","*"]:
                for ext in ("tmp","pdf"):
                    self.assertFalse(ctx["_cl_ext"](nm+"."+ext,k),nm)
            self.assertFalse(ctx["_cl_ext"]("실행파일.cmd",k))
        self.assertFalse(ctx["_cl_ext"]("invoice.pdf.tmp",0))
        for ext in ctx["_CL_DATA"]:
            self.assertFalse(ctx["_cl_ext"]("file."+ext,0))
            self.assertEqual(ctx["_cl_ext"]("file."+ext,1),ext)
        for ext in ctx["_CL_TEMP"]:
            self.assertFalse(ctx["_cl_ext"]("file."+ext,1))
            self.assertEqual(ctx["_cl_ext"]("file."+ext,0),ext)
    def test_file_headers(self):
        approved={"pdf":b"%PDF-1.5","csv":b"1,2,3","txt":"자료".encode(),"png":b"\x89PNG\r\n\x1a\n","gif":b"GIF89a","jpg":b"\xff\xd8\xff","jpeg":b"\xff\xd8\xff",
                  "webp":b"RIFFabcdWEBP","wav":b"RIFFabcdWAVE","mp3":b"ID3\x04"+bytes(6),"mov":b"xxxxftyp","mp4":b"xxxxftyp"}
        for ext,head in approved.items():
            self.assertTrue(ctx["_cl_allowed_header"](ext,head))
        for ext in ctx["_CL_TEMP"]|ctx["_CL_DATA"]:
            for header in [b"MZ\xff",b"PK\x03\x04",b"MSCF",b"\xff\xfe@\x00e\x00c\x00h\x00o\x00", b"@echo off",b"PE\0\0",b"\x7fELF",b"#!",b"SQLite format 3",b"\xef\xbb\xbf powershell "]:
                self.assertFalse(ctx["_cl_allowed_header"](ext,header),(ext,header))
    def test_real_scan(self):
        for k in [0,1]:
            sample={"ok.tmp":b"x","가나다.TEMP":b"piece","offline.cache":b"", "계약서.pdf":b"%PDF-1.7", "내역.csv":b"1,2","note.txt":b"ok",
                        "run.exe":b"MZ","w.sys":b"sys","w.dll":b"MZ","ie.lnk":b"link","batch.cmd":b"rem", "bad.msi":b"installer",
                        "fake.pdf":b"MZ","fake.tmp":b"MZ","fake.txt":b"MZ","fake.exe.TMP":b"abc", "bad.tmp":b"@echo off","setup.cache":b"x",
                        "driver.sys.cache":b"x", "other.txt":b"PK\x03\x04", "run.zip":b"PK\x03\x04", "driver.dll.tmp":b"x"}
            for n,x in sample.items():
                self.add(k,n,x)
        # v9 (user's decision): user Temp is emptied whole; Downloads keeps its strict rules.
        for k,allowed in [(0,set(sample)|{"nested.tmp","nested.pdf"}),(1,{"계약서.pdf","내역.csv","note.txt"})]:
            base,files,skipped=self.scan(k)
            self.assertEqual({r.name for r in files},allowed)
            self.assertEqual([r.size for r in files],sorted([r.size for r in files],reverse=True))
            if k==1:self.assertGreater(skipped,12)
            self.assertEqual("nested.tmp" in allowed,k==0)
    def test_links(self):
        other=self.add(2,"protected.txt",b"keep")
        try:
            (self.dirs[1]/"outside.txt").symlink_to(other)
            os.link(other,self.dirs[0]/"link.tmp")
        except OSError as e:self.skipTest(str(e))
        self.assertEqual(sorted(r.name for r in self.scan(0)[1]),["nested.pdf","nested.tmp"])   # not the hard link
        self.assertFalse(self.scan(1)[1])
    def test_review(self):
        pdf=self.add(1,"item.pdf",b"%PDF-1.7")
        self.add(1,"ok.txt",b"good")
        base,rows,_=self.scan(1)
        validate=ctx["_cl_validate_selection"]
        self.assertEqual(validate(base,rows,1,0),rows)
        for args in ((base,rows,0,0),(base,rows,2,7),(base,rows,1,-3),(base,rows*2,1,0),(str(self.dirs[2]),rows,1,0),(base,[],1,7)):
            with self.assertRaises(OSError):validate(*args)
        pdf.write_bytes(b"MZxxx")
        self.assertEqual([r.name for r in validate(base,rows,1,0)],["ok.txt"])
        self.add(2,"ok.txt",b"good")
        rows[1].path=str(self.dirs[2]/"ok.txt")
        self.assertFalse(validate(base,rows,1,0))
        self.assertEqual((self.dirs[2]/"ok.txt").read_bytes(),b"good")
    def test_ages_and_cancellation(self):
        (self.dirs[0]/"new.tmp").write_bytes(b"temporary")
        self.assertFalse(self.scan(0,1)[1])
        self.stop.set()
        with self.assertRaises(ctx["_DSStop"]):self.scan(1)
        job=ctx["_DSScan"](str(self.dirs[0]))
        job.cancel.set()
        with self.assertRaises(ctx["_DSStop"]):job.run()
    def test_disk(self):
        p=self.dirs[1]
        for i in range(1,620):(p/"Sub"/f"크기{i:03}.txt").write_bytes(b"1"*i)
        scan=ctx["_DSScan"](str(p)).run()
        total=sum(x.stat().st_size for x in p.rglob("*") if x.is_file())
        self.assertEqual(scan.total,total)
        self.assertEqual(scan.root.size,total)
        self.assertEqual(scan.root.count,621)
        view=lambda mode,q,size:ctx["_ds_view"](scan.root,str(p),mode,q,size,self.stop)
        rows,n=view(True,"*.TXT",0)
        self.assertEqual(n,619)
        self.assertEqual([x.size for x in rows],list(range(619,419,-1)))
        self.assertEqual(view(True,"크기",609)[1],11)
        self.assertEqual(view(False,"",0)[0][0].folder.count,621)
        areas=ctx["_ds_areas"](rows)
        self.assertGreater(areas[-1].other,0)
        self.assertEqual(sum(x.size for x in areas),sum(x.size for x in rows))
        blocks=ctx["_ds_layout"](areas,0,0,683,281)
        self.assertTrue(math.isclose(sum(w*h for _,x,y,w,h in blocks),683*281))
        for r,x,y,w,h in blocks:
            self.assertTrue(math.isclose(w*h/(683*281),r.size/sum(x.size for x in rows)))
        self.stop.set()
        with self.assertRaises(ctx["_DSStop"]):view(True,"",0)
if __name__=="__main__":unittest.main(verbosity=2)
