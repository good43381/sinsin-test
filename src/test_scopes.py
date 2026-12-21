"""Synthetic profiles only. Do not invoke the Windows disposal API."""
import os, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
from combine import combined
e={"__name__":"scope_testing"}
exec(compile(combined(),"sinsin_app.py","exec"),e)
class Scopes(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.roots={i:Path(tmp.name)/str(i) for i in range(7)}
        self.roots[2]=Path(tmp.name)/"2"/"INetCache"   # v9: the whole Temporary Internet Files cache
        for root in self.roots.values():root.mkdir(parents=True)
        self.busy=set()
        self.stop=threading.Event()
        self.ctx=patch.dict(e,{"_cl_root":lambda i:str(self.roots[i]),"_cl_running":lambda:self.busy.copy()})
        self.ctx.start()
        self.addCleanup(self.ctx.stop)
    def make(self,k,name,data=b"cache data"):
        f=self.roots[k]/name
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_bytes(data)
        return f
    def scan(self,days=0):
        return e["_cl_scan"](self.stop,0,days)
    def test_temp_and_cache(self):
        yes={self.make(0,'work/sub/item.tmp'),self.make(0,'today.tmp42'),self.make(0,'today.tmp.2'),self.make(0,'temp.log'),
             self.make(0,'tmp2f3999.log'),self.make(2,'IE/cookie-less/frame.jpg',b'\xff\xd8\xff'),
             self.make(2,'Low/IE/AB12CD34/low.png',b'\x89PNG\r\n\x1a\n'),self.make(2,'Content.Outlook/X1/old.tmp'),
             self.make(6,'old.tmp'),self.make(6,'svc/abc.tmp'),
             self.make(3,'Default/Cache/Cache_Data/f_0f2a3c'),self.make(4,'Profile 9/Cache/Cache_Data/0123456789abcdef_1'),
             self.make(5,'a6d768f0.default-release/cache2/entries/'+'A'*40)}
        for k,name in [(0,'~locked.tmp'),(0,'draft.autosave.tmp'),(0,'real.pdf.tmp1'),(0,'data.exe.tmp.4'),
                       (0,'notes.log'),(0,'report.log'),(0,'report.pdf'),(0,'show.docx'),(0,'update.msi'),
                       (0,'new.crdownload'),(0,'foo.part'),(0,'System32/x.tmp'),(1,'download.tmp'),
                       (2,'image.pdf'),(2,'Content.Outlook/X1/photo.jpg'),(2,'top.png'),(6,'CBS.log'),(6,'setup.exe'),(6,'x.dll.tmp'),(3,'Default/Login Data'),(3,'Default/Cache/Cache_Data/index'),
                       (3,'Default/Cache/Cache_Data/unrelated.tmp'),(3,'Default/Cache/Cache_Data/sub/f_0f2a3c'),
                       (3,'Default/Network/Cookies'),(3,'Default/Code Cache/js/0123456789abcdef_0'),
                       (4,'Default/History'),(4,'Default/Session Storage/0123456789abcdef_0'),
                       (4,'Default/Cache/Cache_Data/Bookmarks'),(5,'profile.default/cache2/entries/places.sqlite'),
                       (5,'profile.default/storage/'+'F'*40)]:
            p=self.make(k,name)
            if k in (0,2,6):yes.add(p)    # v9: the three temp places are emptied whole (user's decision)
        self.make(3,'Default/Cache/Cache_Data/f_00beef',b'MZfake')
        yes.add(self.make(0,'debug.log',b'\x00\x01\x03'))
        self.make(0,'_MEI2231/python314.dll',b'MZ')                    # a running program's files stay
        base,files,_=self.scan()
        self.assertEqual({Path(x.path) for x in files},yes)
        self.assertEqual(e['_cl_validate_selection'](base,files,0,0),files)
        self.assertEqual(len(self.scan(1)[1]),0)
        self.assertEqual(base.size,sum(f.stat().st_size for f in yes))
        self.assertEqual(len(self.scan()[1]),len(yes))
    def test_active_browser_recheck(self):
        self.make(3,'Profile 1/Cache/Cache_Data/f_aaaabb')
        self.make(4,'Default/Cache/Cache_Data/f_abcdef')
        self.make(0,'normal.tmp')
        self.busy.add(3)
        base,files,_=self.scan()
        self.assertEqual(len(files),2)
        self.assertEqual(base.running,['Chrome'])
        self.busy.add(4)
        self.assertEqual([x.name for x in e['_cl_validate_selection'](base,files,0,0)],['normal.tmp'])
        actions=[]
        class Sink:
            def finish(self,k,item,root):
                actions.append(item.name)
                return True
        with patch.dict(e,{"_CLExclusiveFile":Sink}):base.apply(self.stop)
        self.assertEqual(actions,["normal.tmp"])
    def test_not_a_cache_directory(self):
        self.make(3,"Default/Cache/Cache_Data/f_abcd00")
        batch,files,_=self.scan()
        files[0].path=str(self.make(3,"Default/Local Storage/f_abcd00"))
        self.assertFalse(batch.eligible(3,files[0]))
        self.assertFalse(e['_cl_validate_selection'](batch,files,0,0))
        with self.assertRaises(OSError):e['_cl_validate_selection'](batch,files,0,7)
    def test_selection_multiple_pages(self):
        for i in range(241):self.make(0,f"items/{i:03}.tmp")
        batch,files,_=self.scan()
        self.assertEqual(len(files),241)
        selected=set(range(241))-{5,119,231}
        expected=[r for i,r in enumerate(files) if i in selected]
        self.assertEqual(e['_cl_validate_selection'](batch,expected,0,0),expected)
        actions=[]
        class Sink:
            def finish(self,k,item,root):
                actions.append(item)
                return True
        with patch.dict(e,{"_CLExclusiveFile":Sink}):batch.apply(self.stop,selected)
        self.assertEqual(actions,expected)
        self.assertEqual(batch.count,238)
        self.assertEqual(len(list((self.roots[0]/"items").iterdir())),241)
    def test_empty_and_changed(self):
        self.make(0,'one.tmp')
        batch,files,_=self.scan()
        with self.assertRaises(OSError):e['_cl_validate_selection'](batch,[],0,0)
        self.make(0,'one.tmp',b"MZ updated")
        self.assertFalse(e['_cl_validate_selection'](batch,files,0,0))
        batch.apply(self.stop,set())
        self.assertEqual(batch.done,0)
    def test_redirected_cache(self):
        self.make(1,"Cache_Data/f_abc123")
        folder=self.roots[3]/'Default'
        folder.mkdir()
        try:(folder/'Cache').symlink_to(self.roots[1],target_is_directory=True)
        except OSError as ex:self.skipTest(str(ex))
        self.assertFalse(self.scan()[1])
if __name__=="__main__":unittest.main(verbosity=2)
