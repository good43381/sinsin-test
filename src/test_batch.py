"""Safe fixtures for batch selection and 9600 bps. Only mock devices are used."""
import ctypes,sys,os,threading,tempfile,unittest
from types import SimpleNamespace as Obj
from pathlib import Path
from unittest.mock import patch
from combine import combined
env={"__name__":"qa"}
exec(compile(combined(),"sinsin_app.py","exec"),env)
class BatchTests(unittest.TestCase):
    def setUp(self):
        sandbox=tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.roots=[Path(sandbox.name)/n for n in ("Temp","Downloads","IE","Windows")]
        self.stop=threading.Event()
        for p in self.roots:p.mkdir()
        self.addCleanup(env.__setitem__,"_cl_root",env["_cl_root"])
        env["_cl_root"]=lambda index:str(self.roots[index]) if index<3 else str(self.roots[0].parent/"absent")
        self.batch=env["_CLBatch"]()
    def make(self,index,name,body=b"abc"):
        path=self.roots[index]/name
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(body)
        return path
    def test_recursion(self):
        for i in [0,1,2,3]:
            self.make(i,"child/inside.tmp")
            self.make(i,"child/inside.png",b"\x89PNG\r\n\x1a\n")
            self.make(i,"manual.pdf",b"%PDF-1.4")
            self.make(i,"file.txt")
            self.make(i,"fake.tmp",b"MZ...")
            self.make(i,"software.exe")
            self.make(i,"ve.dll.cache")
            self.make(i,"keep.ps1")
            self.make(i,"setup/deep/installer.tmp")
            self.make(i,"Users/special.cache")
            self.make(i,".hidden/ok.tmp")
            self.make(i,"_MEI301511/a.tmp")
            self.make(i,"archive.zip")
            self.make(i,"user.csv")
        self.make(0,"child/another/latest.TEMP")
        self.make(0,"normal.cache")
        self.batch.collect(self.stop)
        keep={(k,r.name) for k,r in self.batch.rows}
        self.assertEqual(keep,{(0,'inside.tmp'),(0,'latest.TEMP'),(0,'normal.cache'),(2,'inside.png'),(2,'inside.tmp')})
        for kind,row in self.batch.rows:self.assertTrue(self.batch.eligible(kind,row))
        self.assertEqual(set(self.batch.roots),{0,2})
    def test_links(self):
        target=self.make(3,"keep.tmp")
        try:
            (self.roots[0]/"linked").symlink_to(self.roots[3],target_is_directory=True)
            (self.roots[0]/"fake.tmp").symlink_to(target)
            os.link(target,self.roots[0]/"another.tmp")
        except OSError as e:self.skipTest(str(e))
        self.assertFalse(self.batch.collect(self.stop).rows)
    def test_changed_or_moved(self):
        p=self.make(0,"deep/old.tmp")
        self.batch.collect(self.stop)
        kind,row=self.batch.rows[0]
        p.write_bytes(b"MZ altered")
        self.assertFalse(self.batch.eligible(kind,row))
        self.assertFalse(self.batch.eligible(1,row))
        row.path=str(self.make(1,"old.tmp"))
        self.assertFalse(self.batch.eligible(kind,row))
        row.path=str(self.make(3,"old.tmp"))
        self.assertFalse(self.batch.eligible(kind,row))
        env["_cl_root"]=lambda k:str(self.roots[3])
        with self.assertRaises(OSError):self.batch.apply(self.stop)
    def test_abort_filter_and_locked(self):
        self.make(0,"good.tmp")
        self.make(0,"locked.tmp")
        self.make(0,"forged.tmp")
        self.batch.collect(self.stop)
        self.make(0,"forged.tmp",b"MZ")
        marked=[]
        class Fake:
            def finish(self,k,row,base):
                if row.name=="locked.tmp":raise PermissionError()
                marked.append(row.name)
                return True
        with patch.dict(env,{"_CLExclusiveFile":Fake}):
            self.batch.apply(self.stop)
        self.assertEqual(marked,["good.tmp"])
        self.assertEqual((self.batch.count,self.batch.fail),(1,2))
        self.assertTrue((self.roots[0]/'good.tmp').is_file())
        self.stop.set()
        self.assertTrue(self.batch.apply(self.stop).stopped)
        with self.assertRaises(env["_DSStop"]):self.batch.collect(self.stop)
    def test_handle_check(self):
        p=self.make(0,"folder/ok.tmp")
        self.batch.collect(self.stop)
        k,row=self.batch.rows[0]
        cls=env["_CLExclusiveFile"]
        api=cls.__new__(cls)
        attempted=[]
        api.open=lambda path,*flags:os.open(path,os.O_RDONLY)
        api.release=os.close
        api.as_fd=lambda fh,flags:fh
        def resolve(fh,buf,n,flags):
            buf.value=str(p)
            return len(buf.value)
        api.final=resolve
        api.meta=lambda *a:True
        api.disposition=lambda fd,kind,ptr,size:attempted.append((kind,size)) or False
        base=str(self.roots[0])
        self.assertFalse(api.finish(k,row,base))
        self.assertEqual(attempted,[(4,1)])
        api.meta=lambda *a:False
        self.assertFalse(api.finish(k,row,base))
        api.meta=lambda *a:True
        api.final=lambda *a:0
        self.assertFalse(api.finish(k,row,base))
        api.final=resolve
        p.write_bytes(b"MZfake")
        self.assertFalse(api.finish(k,row,base))
        self.assertFalse(api.finish(1,row,base))
        self.assertEqual(len(attempted),1)
        self.assertEqual(p.read_bytes(),b"MZfake")

class PortAndDiskTests(unittest.TestCase):
    def test_serial(self):
        log=[]
        class Port:
            def __init__(self,**kwargs):log.append(kwargs)
            def __enter__(self):return self
            def __exit__(self,*a):log.append('close')
            def reset_output_buffer(self):log.append("reset")
            def write(self,payload):log.append(payload);return len(payload)
            def flush(self):log.append("flush")
        mock=Obj(EIGHTBITS=8,STOPBITS_ONE=1,PARITY_NONE="N",Serial=Port)
        with patch.dict(sys.modules,{"serial":mock}):
            for i in range(1,11):
                port="COM"+str(i)
                log.clear()
                self.assertEqual(env["_ui_send_9600"](port,b"payload"),port)
                self.assertEqual(len(log),5)
                self.assertEqual(log[0]['port'],port)
                self.assertEqual(log[0]['baudrate'],9600)
                self.assertEqual(log[1:],["reset",b"payload","flush","close"])
            with self.assertRaises(ValueError):env["_ui_send_9600"]("COM11",b"payload")
            with patch.object(Port,"write",lambda self,value:0):
                with self.assertRaises(OSError):env["_ui_send_9600"]("COM5",b"payload")
    def test_disk(self):
        for n in ['Users','USERS','Windows','windows.old','Program Files','Program Files (x86)','ProgramData','사용자','System Volume Information','Recovery','EFI','Boot','WindowsApps','AppData','Drivers']:
            entry=env['_DSItem'](n,n,0,env['_DSFolder'](n))
            self.assertTrue(env['_ds_protected'](entry),n)
        for n in ['WindowsHelp','UsersCopy','POS 자료','Downloads']:
            self.assertFalse(env['_ds_protected'](env['_DSItem'](n,n,456,env['_DSFolder'](n))))
if __name__=="__main__":unittest.main(verbosity=2)
