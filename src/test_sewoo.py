"""v14 세우 TS400B 블루투스 / TS400W Wi-Fi (MemorySaver 3.05 commands)."""
import unittest
from combine import combined
ctx={"__name__":"sewoo_v14"}
exec(combined(),ctx)

def block(**kw):
    b=bytearray(b" "*1013)
    b[2:14]=b"0011223344AA"
    s=kw.get("ssid",b"SW_1234");b[0x0E:0x0E+len(s)]=s;b[0x0E+len(s):0x10+len(s)]=b"\r\n"
    b[0x30]=ord("1")
    b[0x31:0x39]=b"C0A86401";b[0x39:0x41]=b"FFFFFF00";b[0x41:0x49]=b"C0A86401";b[0x49:0x51]=b"08080808"
    b[0x51]=ord(kw.get("mode","2"));b[0x52:0x54]=b"01";b[0x54]=ord(kw.get("enc","0"));b[0xBF:0xC1]=b"00"
    b[0xC1:0x101]=bytes(64);b[0x101:0x105]=b"238C"
    return bytes(b)

class Bluetooth(unittest.TestCase):
    def test_commands(self):
        bt=ctx["_sw_bt"];fl=ctx["_sw_bt_flag"]
        self.assertEqual(bt(0x80),bytes.fromhex("1b62740180"))
        self.assertEqual(bt(0x81,b"POS-1"),bytes.fromhex("1b62740681")+b"POS-1")
        self.assertEqual(bt(0x90,b"1234"),bytes.fromhex("1b62740590")+b"1234")
        self.assertEqual(bt(0x05),bytes.fromhex("1b62740105"));self.assertEqual(bt(0x06),bytes.fromhex("1b62740106"))
        self.assertEqual(fl(0x0C,1),bytes.fromhex("1b6274020c01"));self.assertEqual(fl(0x0C,0),bytes.fromhex("1b6274020c00"))
        self.assertEqual(fl(0x9A,ord("P")),bytes.fromhex("1b6274029a50"))
        self.assertEqual(fl(0x65,ord("Y")),bytes.fromhex("1b62740265")+b"Y")
    def test_check(self):
        c=ctx["_sw_bt_check"]
        self.assertIsNone(c(name="SEWOO-POS",pin="0000",ble="BLE1"))
        self.assertIn("18",c(name="x"*19));self.assertIn("숫자",c(pin="12a4"));self.assertIn("영문",c(name="한글"))
    def test_read(self):
        sent=[]
        answers={0x80:b"SEWOO_BT\r\n",0x0E:b"00:11:22:33:44:55",0x56:b"on",0x38:b""}
        class Dev:
            def __enter__(s):return s
            def __exit__(s,*a):return False
        real=ctx["_pi_open"];ctx["_pi_open"]=lambda *a,**k:Dev()
        try:out=ctx["_sw_bt_read"]("COM3","19200",ask=lambda dev,cmd,*a,**k:(sent.append(cmd),answers[cmd[4]])[1])
        finally:ctx["_pi_open"]=real
        self.assertEqual(out["name"],"SEWOO_BT");self.assertEqual(out["addr"],"00:11:22:33:44:55");self.assertTrue(out["disc_on"])
        self.assertEqual([c[4] for c in sent],[0x80,0x0E,0x56,0x38])

class WiFi(unittest.TestCase):
    def test_frames(self):
        r=ctx["_sw_wifi_request"]()
        self.assertEqual(len(r),1026);self.assertEqual(r[:10],b"\x1b[\x0211111\r\n");self.assertEqual(r[-3:],b"\r\n\x03")
        b=block();ans=b"\x02ABCDE\r\n"+b+b"\r\n\x03"
        self.assertEqual(ctx["_sw_wifi_answer"](ans),b)
        self.assertEqual(ctx["_sw_wifi_answer"](b"junk"+ans),b)
        with self.assertRaises(ValueError):ctx["_sw_wifi_answer"](b"\x02short")
    def test_parse(self):
        d=ctx["_sw_wifi_parse"](block())
        self.assertEqual(d["ssid"],"SW_1234");self.assertEqual(d["ip"],"192.168.100.1");self.assertEqual(d["mask"],"255.255.255.0")
        self.assertEqual(d["dns"],"8.8.8.8");self.assertTrue(d["dhcp"]);self.assertEqual(d["mode"],"2");self.assertEqual(d["port"],9100)
        self.assertEqual(d["mac"],"0011223344AA");self.assertEqual(d["channel"],1)
    def test_module(self):
        m=ctx["_sw_module_type"]
        self.assertEqual(m(b"Sollae Systems"),1);self.assertEqual(m(b"QUATECH"),2);self.assertEqual(m(b"xx INC"),3);self.assertEqual(m(b""),0)
    def test_build_infra_wpa(self):
        b=block();new=ctx["_sw_wifi_build"](b,3,ssid="StoreAP",mode="1",enc="3",key="secret123",dhcp=False,ip="192.168.0.50",
                                          mask="255.255.255.0",gateway="192.168.0.1",dns="192.168.0.1",port=9100)
        self.assertEqual(len(new),1013)
        self.assertEqual(new[0x0E:0x17],b"StoreAP\r\n");self.assertEqual(new[0x17:0x30],b" "*25)
        self.assertEqual(new[0x30:0x31],b"0");self.assertEqual(new[0x31:0x39],b"C0A80032");self.assertEqual(new[0x41:0x49],b"C0A80001")
        self.assertEqual(new[0x51:0x52],b"1");self.assertEqual(new[0x54:0x55],b"3");self.assertEqual(new[0xBF:0xC1],b"52")
        self.assertEqual(new[0xC1:0xCA],b"secret123");self.assertEqual(new[0xCA:0x101],bytes(55))
        self.assertEqual(new[0x101:0x105],b"238C")
        self.assertEqual(new[:0x0E],b[:0x0E]);self.assertEqual(new[0x105:],b[0x105:]);self.assertEqual(new[0x52:0x54],b"01")
        f=ctx["_sw_frame"](b"00000",new);self.assertEqual(f[:10],b"\x1b[\x0200000\r\n");self.assertEqual(len(f),1026)
    def test_build_rules(self):
        B=ctx["_sw_wifi_build"];b=block()
        self.assertEqual(B(b,3,mode="2",enc="3",key="12345678")[0xBF:0xC1],b"32")
        self.assertEqual(B(b,2,mode="1",enc="3",key="12345678")[0xBF:0xC1],b"22")
        with self.assertRaises(ValueError):B(b,1,mode="1",enc="3",key="12345678")       # Sollae: WPA type not known here
        self.assertEqual(B(block(enc="3"),1,enc="3",key="12345678")[0x54:0x55],b"3")      # already WPA: key only
        with self.assertRaises(ValueError):B(b,3,enc="3",key="short")
        with self.assertRaises(ValueError):B(b,2,mode="2")
        with self.assertRaises(ValueError):B(b,3,ssid="x"*33)
        with self.assertRaises(ValueError):B(b,3,dhcp=False,ip="300.1.1.1")
        with self.assertRaises(ValueError):B(b[:10],3)
        n=B(b,3,enc="0",dhcp=True);self.assertEqual(n[0x54:0x55],b"0");self.assertEqual(n[0x30:0x31],b"1");self.assertEqual(n[0x31:0x39],b[0x31:0x39])

class Devices(unittest.TestCase):
    def test_list(self):
        D=ctx["_PS_DEVICES"]
        self.assertEqual(D["TS400B"]["net"],"bt");self.assertEqual(D["TS400W"]["net"],"wifi")
        self.assertEqual(D["TS400B"]["items"],D["TS"]["items"])
        menu=ctx["_ps_menu"]()
        self.assertEqual(menu[:7],["── 일반 프린터 ──","세우 SLK-TS100 · TS400","세우 SLK-TS400B (블루투스)","세우 SLK-TS400W (Wi-Fi)","CPP3000","BST PR-200","── 키오스크 프린터 ──"])

class PR200(unittest.TestCase):
    def test_frames(self):
        D=ctx["_PS_DEVICES"]["PR-200"]
        self.assertTrue(D["whole"]);self.assertEqual(len(D["items"]),11)
        v=[it["choices"][it.get("default",0)][1] for it in D["items"]]
        self.assertEqual(v,[6,0,3,0,0,2,0,0,0,0,1])                     # the tool's 설정 초기화 values
        self.assertEqual(ctx["_ps_pr_payload"](v,11),bytes.fromhex("1f1b11121402 0600030000020000000001"))
        self.assertEqual(len(ctx["_ps_pr_payload"](v,10)),16)
        self.assertEqual([c for c,_ in D["items"][2]["choices"]][0],"9600 (기본)")
    def test_read(self):
        sent=[]
        class Dev:
            def __init__(s):s.buf=bytes([6,1,7,1,2,3,1,0,1,2,4])
            def __enter__(s):return s
            def __exit__(s,*a):return False
            def reset_input_buffer(s):pass
            def flush(s):pass
            def write(s,b):sent.append(bytes(b));return len(b)
            def read(s,n):out,s.buf=s.buf[:n],s.buf[n:];return out
        real=ctx["_pi_open"];ctx["_pi_open"]=lambda *a,**k:Dev()
        try:got=ctx["_ps_pr_read"]("COM1","9600")
        finally:ctx["_pi_open"]=real
        self.assertEqual(sent,[bytes.fromhex("1f1b11121401")]);self.assertEqual(len(got),11)

class PR200Net(unittest.TestCase):
    """PR-200 Bluetooth / Wi-Fi option (PrinterTest V5.2C commands)."""
    def test_device(self):
        self.assertEqual(ctx["_PS_DEVICES"]["PR-200"]["net"],"pr")
    def test_bt(self):
        f=ctx["_pr_bt"]
        self.assertEqual(f("Printer001","123456"),b"\x1f\x1b\x1fbts\r\nAT+NAMEPrinter001\r\nAT+PIN123456\r\n\r\n\x00\x00")
        self.assertEqual(f("","1234"),b"\x1f\x1b\x1fbts\r\nAT+PIN1234\r\n\r\n\x00\x00")
        self.assertEqual(f("A","","AT+ROLE0"),b"\x1f\x1b\x1fbts\r\nAT+NAMEA\r\nAT+ROLE0\r\n\x00\x00")
        for bad in (("","",""),("","12a"),("","123456789"),("x"*21,""),("a\nb","")):
            with self.assertRaises(ValueError):f(*bad)
    def test_ip(self):
        self.assertEqual(ctx["_pr_ip"]("ip","192.168.0.50"),bytes.fromhex("1f1b1f22 c0a80032"))
        self.assertEqual(ctx["_pr_ip"]("mask","255.255.255.0"),bytes.fromhex("1f1b1fb0 ffffff00"))
        self.assertEqual(ctx["_pr_ip"]("gateway","192.168.0.1"),bytes.fromhex("1f1b1fb1 c0a80001"))
        self.assertEqual(ctx["_pr_ip3"]("192.168.0.50","255.255.255.0","192.168.0.1"),bytes.fromhex("1f1b1fb2 c0a80032 ffffff00 c0a80001"))
        with self.assertRaises(ValueError):ctx["_pr_ip"]("ip","192.168.0.256")
    def test_wifi(self):
        E=ctx["_PR_ENCS"];self.assertEqual(len(E),10);self.assertEqual(E[ctx["_PR_ENC_DEFAULT"]],"WPA2_AES_PSK")
        self.assertEqual(ctx["_pr_wifi"](6,"StoreAP","pass1234"),b"\x1f\x1b\x1f\xb3\x06StoreAP\x00pass1234\x00")
        self.assertEqual(ctx["_pr_wifi"](0,"Open",""),b"\x1f\x1b\x1f\xb3\x00Open\x00\x00")
        self.assertEqual(ctx["_pr_wifi_all"]("192.168.0.50","255.255.255.0","192.168.0.1",6,"AP","k"),
                         bytes.fromhex("1f1b1fb4 c0a80032 ffffff00 c0a80001 06")+b"AP\x00k\x00")
        for bad in ((6,"",""),(6,"AP",""),(10,"AP","k"),(0,"x"*33,"")):
            with self.assertRaises(ValueError):ctx["_pr_wifi"](*bad)

if __name__=="__main__":unittest.main()
