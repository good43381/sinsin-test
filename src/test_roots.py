"""Test Windows known-folder path decisions without consulting the local machine."""
import ctypes as c, ntpath, stat, unittest
from types import SimpleNamespace as Obj
from combine import combined

ctx={"__name__":"roots"}
exec(compile(combined(),"sinsin_app.py","exec"),ctx)
class Fn:
    def __init__(self,f):self.f=f
    def __call__(self,*args):return self.f(*args)
class Win:
    def __init__(self,profile=r"C:\Users\POS",kind=3,downloads=None,local=None,link=None,real=None):
        self.profile=profile
        self.kind=kind
        self.link=link
        self.folders={"5E6C858F":profile,"352481E8":profile+r"\AppData\Local\Microsoft\Windows\INetCache","F1B32785":local or profile+r"\AppData\Local",
                      "374DE290":downloads or profile+r"\Downloads"}
        self.paths=Obj(name="nt",stat=self.stat,path=Obj(**{k:getattr(ntpath,k) for k in
             ["dirname","join","normcase","normpath","splitdrive","isabs"]},realpath=lambda root:real or root))
        def getfolder(g,flags,token,out):
            self.space=c.create_unicode_buffer(self.folders[self.uid])
            c.cast(out,c.POINTER(c.c_void_p))[0]=c.addressof(self.space)
            return 0
        def getwin(buf,n):
            buf.value=r"C:\Windows"
            return len(buf.value)
        def getguid(s,g):self.uid=s[1:9];return 0
        self.libs={"shell32":Obj(SHGetKnownFolderPath=Fn(getfolder)),
                   "kernel32":Obj(GetWindowsDirectoryW=Fn(getwin),GetDriveTypeW=Fn(lambda drv:self.kind)),
                   "ole32":Obj(CoTaskMemFree=Fn(lambda p:None),CLSIDFromString=Fn(getguid))}
    def stat(self,p,follow_symlinks):
        assert not follow_symlinks
        return Obj(st_file_attributes=1024 if self.link==p else 0,st_mode=stat.S_IFDIR)
    def __getattr__(self,k):
        if k=="WinDLL":return lambda name,**kw:self.libs[name]
        return getattr(c,k)
class Root(unittest.TestCase):
    def setUp(self):
        self.addCleanup(ctx.__setitem__,"_ds_os",ctx["_ds_os"])
        self.addCleanup(ctx.__setitem__,"_ds_ct",ctx["_ds_ct"])
    def use(self,**kwargs):
        api=Win(**kwargs)
        ctx.update(_ds_os=api.paths,_ds_ct=api)
    def test_standard(self):
        self.use()
        self.assertEqual(ctx["_cl_root"](0),r"C:\Users\POS\AppData\Local\Temp")
        self.assertEqual(ctx["_cl_root"](1),r"C:\Users\POS\Downloads")
        self.assertEqual(ctx["_cl_root"](2),r"C:\Users\POS\AppData\Local\Microsoft\Windows\INetCache")
        self.assertEqual(ctx["_cl_root"](6),r"C:\Windows\Temp")
    def test_windows_temp(self):
        # v9: only the Windows folder's own Temp; anything that does not resolve to it is refused.
        for args in [dict(kind=2),dict(link=r"C:\Windows"),dict(link=r"C:\Windows\Temp"),dict(real=r"D:\Other\Temp")]:
            self.use(**args)
            with self.assertRaises(OSError,msg=str(args)):ctx["_cl_root"](6)
        with self.assertRaises(OSError):ctx["_cl_root"](7)
    def test_browser_paths(self):
        self.use()
        for k,path in [(3,r"Google\Chrome\User Data"),(4,r"Microsoft\Edge\User Data"),(5,r"Mozilla\Firefox\Profiles")]:
            self.assertEqual(ctx["_cl_root"](k),ntpath.join(r"C:\Users\POS\AppData\Local",path))
        self.use(local=r"D:\redirect")
        for k in (3,4,5):
            with self.assertRaises(OSError):ctx["_cl_root"](k)
    def test_protected(self):
        for root in (r"C:\Windows",r"C:\Windows\System32",r"C:\Program Files\MyApp",r"c:\program files (x86)",r"C:\ProgramData",r"C:\$Recycle.Bin",r"\\Server\Shared\POS"):
            self.use(profile=root)
            for k in (0,1,2):
                with self.assertRaises(OSError,msg=root):ctx["_cl_root"](k)
    def test_redirects(self):
        for p in (r"C:\Windows\Temp",r"D:\Downloads",r"C:\Program Files\Test",r"C:\Users\POS\Downloads\Sub"):
            self.use(local=p,downloads=p)
            for k in (0,1):
                with self.assertRaises(OSError,msg=p):ctx["_cl_root"](k)
    def test_reparse_and_nonfixed(self):
        for args in [dict(kind=2),dict(kind=4),dict(link=r"C:\Users"),dict(link=r"C:\Users\POS"),dict(real=r"C:\Windows\Temp")]:
            self.use(**args)
            for k in (0,1):
                with self.assertRaises(OSError):ctx["_cl_root"](k)
if __name__=="__main__":unittest.main(verbosity=2)
