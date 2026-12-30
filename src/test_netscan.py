"""v14 IP 프린터 찾기: /24 prefixes, the TCP scan (real sockets on 127.0.0.1), 'IP: a.b.c.d:port' connections."""
import socket, threading, unittest
from combine import combined
ctx={"__name__":"netscan_v14"}
exec(combined(),ctx)

class Prefixes(unittest.TestCase):
    def test_prefixes(self):
        pres,own=ctx["_ns_prefixes"]([("이더넷","192.168.0.25","192.168.0.1"),("Wi-Fi","10.0.0.7",""),("x","169.254.3.4",""),
                                       ("lo","127.0.0.1",""),("y","192.168.0.30",""),("bad","1.2.3","")])
        self.assertEqual(pres,["192.168.0","10.0.0"])
        self.assertEqual(own,{"192.168.0.25","10.0.0.7","192.168.0.30"})

class Scan(unittest.TestCase):
    def test_real_sockets(self):
        srv=socket.socket();srv.bind(("127.0.0.1",0));srv.listen(8)
        port=srv.getsockname()[1]
        closed=socket.socket();closed.bind(("127.0.0.1",0));free=closed.getsockname()[1];closed.close()
        seen=[]
        try:
            found=ctx["_ns_scan"](["127.0.0"],own={"127.0.0.2"},ports=(port,free),hosts=[1,2],progress=lambda d,t:seen.append((d,t)))
        finally:srv.close()
        self.assertEqual(found,[("127.0.0.1",port)])
        self.assertEqual(seen[-1],(2,2))                     # 127.0.0.2 (own) is skipped
    def test_order_and_stop(self):
        ok={"10.0.0.20","10.0.0.3"}
        found=ctx["_ns_scan"](["10.0.0"],hosts=range(1,30),ports=(9100,),probe=lambda ip,p,t:ip in ok)
        self.assertEqual(found,[("10.0.0.3",9100),("10.0.0.20",9100)])
        self.assertEqual(ctx["_NS_PORTS"],(9100,5000,15000))
        found=ctx["_ns_scan"](["10.0.0"],hosts=[7,8],probe=lambda ip,p,t:(ip,p) in {("10.0.0.7",15000),("10.0.0.7",9100),("10.0.0.8",5000)})
        self.assertEqual(found,[("10.0.0.7",9100),("10.0.0.7",15000),("10.0.0.8",5000)])
        self.assertEqual(ctx["_ns_label"]("10.0.0.8",5000),"10.0.0.8:5000")
        stop=threading.Event();stop.set()
        self.assertEqual(ctx["_ns_scan"](["10.0.0"],stop=stop,probe=lambda *a:True),[])

class IPConnection(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(ctx["_pi_ip_parse"]("IP: 192.168.0.50:9100"),("192.168.0.50",9100))
        self.assertEqual(ctx["_pi_ip_parse"]("IP: 192.168.000.050"),("192.168.0.50",9100))
        self.assertEqual(ctx["_pi_ip_name"]("10.0.0.5",5000),"IP: 10.0.0.5:5000")
        for bad in ("IP: 300.1.1.1:9100","IP: 1.2.3:9100","IP: 1.2.3.4:70000"):
            with self.assertRaises(ValueError):ctx["_pi_ip_parse"](bad)
        self.assertTrue(ctx["_pi_is_usb"]("IP: 1.2.3.4:9100") and ctx["_pi_is_ip"]("IP: 1.2.3.4:9100"))
    def test_send(self):
        srv=socket.socket();srv.bind(("127.0.0.1",0));srv.listen(1)
        port=srv.getsockname()[1];got=[]
        def serve():
            c,_=srv.accept()
            data=b""
            while True:
                b=c.recv(65536)
                if not b:break
                data+=b
            got.append(data);c.close()
        t=threading.Thread(target=serve);t.start()
        try:ctx["_pi_send"]("IP: 127.0.0.1:%d"%port,"115200",[b"\x1b\x40",b"abc"*5000],None,0.01)
        finally:t.join(5);srv.close()
        self.assertEqual(got,[b"\x1b\x40"+b"abc"*5000])
    def test_read_status_over_ip(self):
        srv=socket.socket();srv.bind(("127.0.0.1",0));srv.listen(1);port=srv.getsockname()[1]
        def serve():
            c,_=srv.accept()
            for reply in (b"\x12",b"\x1e"):
                c.recv(3);c.sendall(reply)
            c.close()
        t=threading.Thread(target=serve);t.start()
        try:got=ctx["_ps_ep_status"]("IP: 127.0.0.1:%d"%port,"9600")
        finally:t.join(5);srv.close()
        self.assertEqual(got,(b"\x12",b"\x1e"))
        self.assertEqual(ctx["_ps_ep_status_text"](*got),"커버 닫힘 · 용지 부족 · 오류 없음")
    def test_refused(self):
        s=socket.socket();s.bind(("127.0.0.1",0));port=s.getsockname()[1];s.close()
        with self.assertRaises(OSError):ctx["_pi_open"]("IP: 127.0.0.1:%d"%port,"9600")

class CustomPort(unittest.TestCase):
    """v14 포트 지정 (the 10th COM cell)."""
    def test_labels_and_send(self):
        com=dict(kind="com",port="COM15",baud="115200",name="")
        drv=dict(kind="drv",port="COM10",baud="9600",name="POS-80")
        self.assertEqual(ctx["_cp_label"](com),"COM15");self.assertEqual(ctx["_cp_label"](drv),"POS-80")
        self.assertEqual(ctx["_cp_label"](dict(drv,name="BIXOLON SRP-350III Receipt Printer")),"BIXOLON SRP-350III Re…")
        self.assertEqual(ctx["_cp_label"](dict(drv,name="")),"드라이버")
        self.assertEqual(ctx["_cp_where"](com),"COM15 · 115200 bps");self.assertEqual(ctx["_cp_where"](drv),"드라이버: POS-80")
        self.assertEqual(len(ctx["_CP_COMS"]),30)
        got=[]
        class Fake:
            def __init__(self,name):got.append(name);self.data=b""
            def __enter__(self):return self
            def __exit__(self,*a):return False
            def write(self,b):got.append(bytes(b));return len(b)
        real=ctx["_PIDriver"];ctx["_PIDriver"]=Fake
        try:self.assertEqual(ctx["_cp_send"](drv,b"\x1b\x40hi"),"드라이버: POS-80")
        finally:ctx["_PIDriver"]=real
        self.assertEqual(got,["POS-80",b"\x1b\x40hi"])
        with self.assertRaises(ValueError):ctx["_cp_send"](dict(com,port="LPT1"),b"x")
        with self.assertRaises(ValueError):ctx["_cp_send"](dict(com,port="COM0"),b"x")
        with self.assertRaises(ValueError):ctx["_cp_send"](com,b"")

class ActivePorts(unittest.TestCase):
    """v14: the port lists show the COM ports this PC has now (SERIALCOMM), in number order."""
    def test_active(self):
        f=ctx["_pi_active_coms"]
        self.assertEqual(f(lambda:{r"\Device\Serial0":"COM1",r"\Device\VCP0":"COM12",r"\Device\Serial1":"COM3","x":"COM3","bad":"LPT1"}),
                         ["COM1","COM3","COM12"])
        self.assertEqual(f(lambda:{}),[])
        def boom():raise ImportError("winreg")
        self.assertIsNone(f(boom))
        self.assertIsNone(f(lambda:None))
        for ok in ("COM1","COM12","COM256"):self.assertTrue(ctx["_pi_is_com"](ok))
        for bad in ("COM0","COM257","COM","LPT1","USB: x","com3"):self.assertFalse(ctx["_pi_is_com"](bad))
    def test_custom_groups(self):
        g=ctx["_cp_groups"]
        self.assertEqual(g(None),[("",list(ctx["_CP_COMS"]))])
        self.assertEqual(g([]),[("",list(ctx["_CP_COMS"]))])
        out=g(["COM3","COM40"])
        self.assertEqual(out[0],("── 연결된 COM 포트 ──",["COM3","COM40"]))
        self.assertEqual(out[1][0],"── 그 밖의 COM 포트 ──");self.assertNotIn("COM3",out[1][1]);self.assertEqual(len(out[1][1]),29)

if __name__=="__main__":unittest.main()
