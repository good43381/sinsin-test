"""Pure mock of the COM boundary. No Windows DLL is loaded or executed."""
from combine import combined
import unittest, ctypes as c
from types import SimpleNamespace as Obj

ctx={"__name__":"check"}
exec(compile(combined(),"sinsin_app.py","exec"),ctx)
class Routine:
    def __init__(self,fn):self.fn=fn
    def __call__(self,*args):return self.fn(*args)
class Fake:
    def __init__(self,fail=False,abort=False):
        self.calls=[]
        self.names=[]
        self.abort=abort
        self.keep=[]
        self.flags=0
        self.tbl=(c.c_void_p*23)()
        self.ptr=c.cast(self.tbl,c.POINTER(c.c_void_p))
        self.obj=c.cast(c.pointer(self.ptr),c.c_void_p)
        self.stage=c.c_int32(0)
        v=c.c_void_p
        for index,args in [(2,()),(5,(c.c_uint32,)),(9,(v,)),(18,(v,v)),(21,()),(22,(c.POINTER(c.c_int32),))]:
            def method(this,*params,index=index):
                self.calls.append(index)
                if index==5:self.flags=params[0]
                if index==18 and fail:return -1
                if index==22:params[0][0]=int(self.abort)
                return 0
            f=c.CFUNCTYPE(c.c_int32,v,*args)(method)
            self.keep.append(f)
            self.tbl[index]=c.cast(f,v)
        def assign(out):
            c.cast(out,c.POINTER(v))[0]=self.obj
            return 0
        def queue(path,b,uid,out):
            self.names.append(path)
            return assign(out)
        self.ole=Obj(CoInitializeEx=Routine(lambda p,n:0),CoUninitialize=Routine(lambda:self.calls.append('end')),
                    CLSIDFromString=Routine(lambda s,g:0),CoCreateInstance=Routine(lambda a,b,d,e,out:assign(out)))
        self.shell=Obj(SHCreateItemFromParsingName=Routine(queue))
    def __getattr__(self,k):
        if k=="WINFUNCTYPE":return c.CFUNCTYPE
        if k=="WinDLL":return lambda name,**opts:{"ole32":self.ole,"shell32":self.shell}[name]
        return getattr(c,k)
class TestRecycle(unittest.TestCase):
    def setUp(self):
        self.rows=[Obj(path=r"C:\Mock\Downloads\내역.pdf"),Obj(path=r"C:\Mock\Downloads\사진.png")]
        self.addCleanup(ctx.__setitem__,"_ds_ct",ctx["_ds_ct"])
    def setup_case(self,**kw):
        self.api=Fake(**kw)
        ctx["_ds_ct"]=self.api
    def run_call(self,valid=True):
        def review():
            self.api.calls.append("review")
            return valid
        return ctx["_cl_recycle"](self.rows,1234,review)
    def test_selected_only(self):
        self.setup_case()
        self.assertEqual(self.run_call(),"")
        self.assertEqual(self.api.names,[r.path for r in self.rows])
        self.assertEqual(self.api.calls,[5,9,18,2,18,2,"review",21,22,2,"end"])
        self.assertTrue(self.api.flags&0x80000)
        self.assertTrue(self.api.flags&0x4000)
        self.assertFalse(self.api.flags&0x10)
    def test_review_failure(self):
        self.setup_case()
        with self.assertRaises(OSError):self.run_call(False)
        self.assertNotIn(21,self.api.calls)
        self.assertEqual(self.api.calls[-2:],[2,"end"])
    def test_rejected(self):
        self.setup_case(fail=True)
        with self.assertRaises(OSError):self.run_call()
        self.assertNotIn(21,self.api.calls)
        self.assertEqual(self.api.calls[-2:],[2,"end"])
    def test_cancel(self):
        self.setup_case(abort=True)
        self.assertIn("중지",self.run_call())
        self.assertEqual(self.api.calls.count(21),1)
if __name__=="__main__":unittest.main(verbosity=2)
