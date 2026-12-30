"""v14 reading over USB: _PIUSB against a real Windows device handle (a named pipe that answers like a printer)."""
import os, threading, time, unittest
from combine import combined
ctx={"__name__":"usb_read_v14"}
exec(combined(),ctx)

def wifi_block():
    b=bytearray(b" "*1013);b[2:14]=b"0011223344AA";b[0x0E:0x17]=b"SW_1234\r\n";b[0x30]=0x31
    b[0x31:0x51]=b"C0A86401FFFFFF00C0A8640108080808";b[0x51]=0x32;b[0x52:0x54]=b"01";b[0x54]=0x30
    b[0xC1:0x101]=bytes(64);b[0x101:0x105]=b"238C"
    return bytes(b)

class FakePrinter(threading.Thread):
    """TS400B + TS400W + PR-200 in one: answers the read commands in 64-byte packets, stores what is written."""
    def __init__(self,name,silent=False,greeting=b""):
        super().__init__(daemon=True)
        import _winapi as w
        self.w=w;self.path=r"\\.\pipe\%s"%name;self.silent=silent;self.greeting=greeting
        self.block=wifi_block();self.bt={0x80:b"SEWOO_BT",0x0E:b"00:11:22:33:44:55",0x56:b"on",0x38:b"SW_BLE"};self.got=[]
        self.h=w.CreateNamedPipe(self.path,3,0,1,65536,65536,0,0)          # duplex, bytes, blocking
        self.start()
    def say(self,data):
        for i in range(0,len(data),64):self.w.WriteFile(self.h,data[i:i+64]);time.sleep(0.002)
    def take(self,buf):
        """Handle one whole command at the start of buf; the rest comes back."""
        if buf[:3]==b"\x1bbt" and len(buf)>=4 and len(buf)>=4+buf[3]:
            code,data=buf[4],buf[5:4+buf[3]];self.got.append(buf[:4+buf[3]])
            if code in self.bt and not data and not self.silent:self.say(self.bt[code])
            if code==0x81:self.bt[0x80]=data
            return buf[4+buf[3]:]
        if buf[:4]==b"\x1b[M\x01":
            if not self.silent:self.say(b"XYZ INC")
            return buf[4:]
        if buf[:3]==b"\x1b[\x02" and len(buf)>=1026:
            if buf[3:8]==b"00000":self.block=buf[10:1023];self.got.append(buf[:1026])
            elif not self.silent:self.say(b"\x0211111\r\n"+self.block+b"\r\n\x03")
            return buf[1026:]
        if buf[:6]==b"\x1f\x1b\x11\x12\x14\x01":
            if not self.silent:self.say(bytes([6,1,7,1,2,3,1,0,1,2,4]))
            return buf[6:]
        return buf
    def run(self):
        w=self.w
        while True:
            try:w.ConnectNamedPipe(self.h)
            except OSError as ex:
                if ex.winerror!=535:return                                     # 535: already connected
            try:
                if self.greeting:self.say(self.greeting)
                buf=b""
                while True:
                    part,_=w.ReadFile(self.h,4096);buf+=part
                    while buf:
                        rest=self.take(buf)
                        if rest==buf:break
                        buf=rest
            except OSError:pass
            import ctypes
            k=ctypes.WinDLL("kernel32");k.DisconnectNamedPipe.argtypes=[ctypes.c_void_p];k.DisconnectNamedPipe(self.h)

ANY="USB: 연결된 프린터 (자동)"
COUNT=[0]
@unittest.skipUnless(os.name=="nt","Windows only")
class Reading(unittest.TestCase):
    def printer(self,**kw):
        COUNT[0]+=1;p=FakePrinter("sinsin-test-%d-%d"%(os.getpid(),COUNT[0]),**kw)
        real=ctx["_pi_usb_list"];ctx["_pi_usb_list"]=lambda:[("TS400",p.path)]
        self.addCleanup(lambda:ctx.__setitem__("_pi_usb_list",real))
        # unlike a USB printer, a pipe takes the next connection only after it has noticed the last one closing
        cls=ctx["_PIUSB"]
        class Dev(cls):
            def __init__(s,path,*a,**k):p.w.WaitNamedPipe(path,3000);cls.__init__(s,path,*a,**k)
        ctx["_PIUSB"]=Dev;self.addCleanup(lambda:ctx.__setitem__("_PIUSB",cls))
        return p
    def test_wifi_read_change_save(self):
        p=self.printer()
        module,block=ctx["_sw_wifi_read"](ANY,"9600",{ANY:""})
        self.assertEqual((module,block),(3,wifi_block()))
        new=ctx["_sw_wifi_build"](block,module,ssid="StoreAP",mode="1",enc="3",key="secret123",dhcp=True)
        ctx["_sw_wifi_write"](ANY,"9600",new,{ANY:""})
        module,again=ctx["_sw_wifi_read"](ANY,"9600",{ANY:""})                 # read back from the printer
        self.assertEqual(again,new);self.assertEqual(ctx["_sw_wifi_parse"](again)["ssid"],"StoreAP")
        self.assertEqual(p.got[-1][:10],b"\x1b[\x0200000\r\n")
    def test_bluetooth(self):
        self.printer()
        v=ctx["_sw_bt_read"](ANY,"9600",{ANY:""})
        self.assertEqual((v["name"],v["addr"],v["disc_on"],v["ble"]),("SEWOO_BT","00:11:22:33:44:55",True,"SW_BLE"))
        ctx["_pi_send"](ANY,"9600",ctx["_sw_bt"](0x81,b"POS-01"),{ANY:""})
        self.assertEqual(ctx["_sw_bt_read"](ANY,"9600",{ANY:""})["name"],"POS-01")
    def test_pr200(self):
        self.printer()
        self.assertEqual(ctx["_ps_pr_read"](ANY,"9600",{ANY:""}),bytes([6,1,7,1,2,3,1,0,1,2,4]))
    def test_old_bytes_are_dropped(self):
        p=self.printer(greeting=b"left over")
        with ctx["_PIUSB"](p.path) as dev:
            time.sleep(0.2);dev.reset_input_buffer()
            dev.write(b"\x1bbt\x01\x80");self.assertEqual(dev.read(3),b"SEW");self.assertEqual(dev.read(99),b"OO_BT")
    def test_silent_printer_ends(self):
        """A printer that says nothing must not hang the program, and closing must give the open read back."""
        p=self.printer(silent=True);t=time.monotonic()
        with self.assertRaises(ValueError) as e:ctx["_sw_wifi_read"](ANY,"9600",{ANY:""})
        self.assertIn("가상 COM",str(e.exception));self.assertLess(time.monotonic()-t,12)
        v=ctx["_sw_bt_read"](ANY,"9600",{ANY:""});self.assertFalse(v["name"] or v["addr"] or v["disc"] or v["ble"])
        self.assertEqual(ctx["_PI_KEEP"],[])
    def test_write_that_is_not_taken(self):
        import _winapi as w
        path=r"\\.\pipe\sinsin-test-full-%d"%os.getpid();h=w.CreateNamedPipe(path,3,0,1,64,64,0,0)      # nobody reads
        try:
            with ctx["_PIUSB"](path,write_wait=0.3) as dev:
                with self.assertRaises(OSError) as e:dev.write(b"x"*9000)
            self.assertIn("받지 않습니다",str(e.exception));self.assertEqual(ctx["_PI_KEEP"],[])
        finally:w.CloseHandle(h)

class Rules(unittest.TestCase):
    def test_which_ports_read(self):
        r,s=ctx["_pi_can_read"],ctx["_sw_can_read"]
        for port,a,b in (("COM3",True,True),(ANY,True,True),("USB: X",True,True),("IP: 1.2.3.4:9100",True,False),("드라이버: X",False,False)):
            self.assertEqual((r(port),s(port)),(a,b),port)
            self.assertEqual(s(port,True),a,port)                     # Wi-Fi settings: over IP too

if __name__=="__main__":unittest.main()
