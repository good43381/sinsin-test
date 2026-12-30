"""v14 '이 IP로 시험 인쇄' on the TS400W Wi-Fi window: the receipt over a real local socket."""
import socket, threading, time, unittest
from combine import combined
ctx={"__name__":"wifi_iptest_v14"}
exec(combined(),ctx)

class IpTest(unittest.TestCase):
    def test_receipt_arrives_whole(self):
        s=socket.socket();s.bind(("127.0.0.1",0));s.listen(1);s.settimeout(5);self.addCleanup(s.close)
        port=s.getsockname()[1];got=[]
        def take():
            c,_=s.accept();c.settimeout(5);data=b""
            while True:
                part=c.recv(4096)
                if not part:break
                data+=part
            c.close();got.append(data)
        t=threading.Thread(target=take,daemon=True);t.start()
        self.assertIsNone(ctx["_sw_ip_test"]("127.0.0.1",port,"2026-12-30 12:00:00"))
        t.join(5)
        self.assertEqual(got,[ctx["_sw_ip_receipt"]("127.0.0.1",port,"2026-12-30 12:00:00")])
        self.assertIn(("127.0.0.1:%d"%port).encode(),got[0]);self.assertIn("시험 인쇄".encode("cp949"),got[0])
    def test_only_prints(self):
        """No setting command (1F 1B, ESC [, ESC b), no drawer pulse (ESC p, DLE DC4); it ends with a cut."""
        p=ctx["_sw_ip_receipt"]("192.168.0.50",9100,"x")
        for bad in (b"\x1f",b"\x1b[",b"\x1bb",b"\x1bp",b"\x10"):self.assertNotIn(bad,p)
        self.assertTrue(p.startswith(b"\x1b@") and p.endswith(b"\x1dV\x42\x00"))
    def test_closed_port_gives_a_reason(self):
        s=socket.socket();s.bind(("127.0.0.1",0));port=s.getsockname()[1];s.close()
        self.assertIn("연결하지 못했습니다",ctx["_sw_ip_test"]("127.0.0.1",port))

class ReadOverIp(unittest.TestCase):
    """정보 읽기 over the network against a local server that answers like a TS400W (or stays silent, or hangs up)."""
    def serve(self,mode):
        from test_usb_read import wifi_block
        s=socket.socket();s.bind(("127.0.0.1",0));s.listen(2);self.addCleanup(s.close);self.block=wifi_block()
        def run():
            while True:
                try:c,_=s.accept()
                except OSError:return
                buf=b""
                try:
                    while True:
                        part=c.recv(4096)
                        if not part:break
                        buf+=part
                        if mode=="hangup":break
                        if buf[:4]==b"\x1b[M\x01":
                            if mode=="ok":c.sendall(b"XYZ INC")
                            buf=buf[4:]
                        if buf[:3]==b"\x1b[\x02" and len(buf)>=1026:
                            if buf[3:8]==b"00000":self.block=buf[10:1023]
                            elif mode=="ok":
                                a=b"\x0211111\r\n"+self.block+b"\r\n\x03"
                                for i in range(0,len(a),300):c.sendall(a[i:i+300]);time.sleep(0.02)
                            buf=buf[1026:]
                except OSError:pass
                c.close()
        threading.Thread(target=run,daemon=True).start()
        return "IP: 127.0.0.1:%d"%s.getsockname()[1]
    def test_read_save_read(self):
        name=self.serve("ok");module,block=ctx["_sw_wifi_read"](name,"9600")
        self.assertEqual((module,ctx["_sw_wifi_parse"](block)["ssid"]),(3,"SW_1234"))
        new=ctx["_sw_wifi_build"](block,module,ssid="StoreAP",mode="1",enc="3",key="secret123",dhcp=True)
        ctx["_sw_wifi_write"](name,"9600",new)
        self.assertEqual(ctx["_sw_wifi_read"](name,"9600")[1],new)
    def test_no_answer_points_to_usb(self):
        t=time.monotonic()
        with self.assertRaises(ValueError) as e:ctx["_sw_wifi_read"](self.serve("silent"),"9600")
        self.assertIn("USB로 꽂고",str(e.exception));self.assertLess(time.monotonic()-t,14)
    def test_hang_up_ends(self):
        t=time.monotonic()
        with self.assertRaises((ValueError,OSError)):ctx["_sw_wifi_read"](self.serve("hangup"),"9600")
        self.assertLess(time.monotonic()-t,14)

if __name__=="__main__":unittest.main()
