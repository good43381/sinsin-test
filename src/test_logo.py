"""v11 로고테스트: SPP-300 NV logo bytes (FS q / FS p / GS v 0), image arithmetic, serial (mocked), the Tk tab."""
import sys, types, unittest, zlib, threading
from pathlib import Path
from combine import combined
ctx={"__name__":"logo_v11"}
exec(combined(),ctx)
L=lambda n:ctx["_lg_"+n]

def bits_of(w,h,dots):
    b=bytearray(w*h)
    for x,y in dots:b[y*w+x]=1
    return b

class Bytes(unittest.TestCase):
    def test_fsq_header_and_column_order(self):
        b=bits_of(16,16,[(0,0),(1,7),(0,8),(15,15)])
        out=L("fsq")(b,16,16,1)
        self.assertEqual(out[:7],bytes((0x1C,0x71,1,2,0,2,0)))     # x=16/8, y=16/8
        data=out[7:]
        self.assertEqual(len(data),2*2*8)                          # k = x*y*8
        self.assertEqual(data[0],0x80)       # column 0, top band: dot at y=0 is the MSB
        self.assertEqual(data[1],0x80)       # column 0, second band: y=8
        self.assertEqual(data[2],0x01)       # column 1, top band: y=7 is the LSB
        self.assertEqual(data[-1],0x01)      # last column, last band: y=15
    def test_fsq_limits(self):
        with self.assertRaises(ValueError):L("fsq")(bytearray(12*8),12,8)
        with self.assertRaises(ValueError):L("fsq")(bytearray(8*8*289),8,8*289)
    def test_raster(self):
        b=bits_of(16,2,[(0,0),(9,1)])
        out=L("raster")(b,16,2)
        self.assertTrue(out.startswith(b"\x1b\x40\x1d\x76\x30\x00\x02\x00\x02\x00\x80\x00\x00\x40\n"))
        self.assertTrue(out.endswith(b"\x1b\x64\x05\x1b\x69"))
    def test_nv_print(self):
        out=L("nv_print")()
        self.assertTrue(out.startswith(b"\x1b\x40\x1c\x70\x01\x00"))
        self.assertTrue(out.endswith(b"\x1b\x69"))
    def test_clear_bytes(self):
        self.assertEqual(ctx["_LG_DEL_GRAPHICS"],bytes((0x1D,0x28,0x4C,5,0,48,65,67,76,82)))   # GS ( L pL=5 m=48 fn=65 C L R
        self.assertEqual(L("blank")(),bytes((0x1C,0x71,1,1,0,1,0))+bytes(8))
    def test_status(self):
        ok=L("status_ok")
        self.assertTrue(ok(b"\x12"));self.assertTrue(ok(b"\x16"))
        self.assertFalse(ok(b"\x13"));self.assertFalse(ok(b""));self.assertFalse(ok(b"\x92"))

class Picture(unittest.TestCase):
    def test_place_center_and_round(self):
        out,W,H=L("place")(bytearray([1]*10*5),10,5,32,"가운데")
        self.assertEqual((W,H),(32,8))
        self.assertEqual(out[0:11],bytearray(11));self.assertEqual(out[11:21],bytearray([1]*10))
        out,W,H=L("place")(bytearray([1]*10),10,1,32,"오른쪽")
        self.assertEqual(out[22:32],bytearray([1]*10))
        with self.assertRaises(ValueError):L("place")(bytearray(40),40,1,32)
    def test_limit(self):
        self.assertEqual(L("limit_size")(576,1000,576),328)
        self.assertLessEqual(576*328//8,ctx["_LG_LIMIT"])
        self.assertEqual(L("limit_size")(384,100,384),100)
    def test_fit(self):
        self.assertEqual(L("fit")(4000,2000,1152,2304),(1152,576))
        self.assertEqual(L("fit")(300,100,1152,2304),(300,100))
    def test_resize_average(self):
        g=bytearray([0,255,0,255, 0,255,0,255])
        self.assertEqual(L("resize")(g,4,2,2,1),bytearray([127,127]))
        self.assertEqual(len(L("resize")(bytearray(9),3,3,7,5)),35)
    def test_mono(self):
        g=bytearray([10,200,127,128])
        self.assertEqual(L("mono")(g,4,1,128),bytearray([1,0,1,0]))
        d=L("mono")(bytearray([128]*400),20,20,128,True)
        self.assertTrue(150<sum(d)<250)
    def test_gray_bgra(self):
        raw=bytes([0,0,0,255, 255,255,255,255, 0,0,255,255, 0,0,0,0])   # black, white, red, padding
        self.assertEqual(L("gray_bgra")(raw,3,1,16),bytearray([0,255,76]))
    def test_png(self):
        b=bits_of(16,3,[(0,0),(15,2)])
        png=L("png")(b,16,3)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        idat=png[png.index(b"IDAT")+4:png.index(b"IEND")-8]
        raw=zlib.decompress(idat)
        self.assertEqual(raw,bytes([0,0x7F,0xFF, 0,0xFF,0xFF, 0,0xFF,0xFE]))
        small=L("png")(bytearray(64*64),64,64,0.5)
        self.assertEqual(small[16:24],(32).to_bytes(4,"big")*2)

class FakeSerial:
    log=[];speed=115200;answer=b"\x12"
    def __init__(self,port,baudrate,**kw):
        self.baud=baudrate;self.kw=kw;self.inbox=b""
        FakeSerial.log.append(("open",port,baudrate))
    def __enter__(self):return self
    def __exit__(self,*a):FakeSerial.log.append(("close",));return False
    def reset_input_buffer(self):self.inbox=b""
    def reset_output_buffer(self):pass
    def write(self,data):
        FakeSerial.log.append(("write",bytes(data)))
        if data==b"\x10\x04\x01" and self.baud==FakeSerial.speed:self.inbox=FakeSerial.answer
        return len(data)
    def flush(self):pass
    def read(self,n):
        out,self.inbox=self.inbox[:n],self.inbox[n:]
        return out

class Serial(unittest.TestCase):
    def setUp(self):
        mod=types.ModuleType("serial")
        mod.Serial=FakeSerial;mod.EIGHTBITS=8;mod.PARITY_NONE="N";mod.STOPBITS_ONE=1
        self.old=sys.modules.get("serial");sys.modules["serial"]=mod
        FakeSerial.log=[];FakeSerial.speed=115200;FakeSerial.answer=b"\x12"
        ctx["_lg_time"]=types.SimpleNamespace(sleep=lambda s:None,monotonic=__import__("time").monotonic,strftime=__import__("time").strftime)
    def tearDown(self):
        ctx["_lg_time"]=__import__("time")
        if self.old is None:sys.modules.pop("serial",None)
        else:sys.modules["serial"]=self.old
    def test_find(self):
        FakeSerial.speed=9600
        self.assertEqual(L("find_baud")("COM6"),9600)
        self.assertEqual([e[2] for e in FakeSerial.log if e[0]=="open"],[115200,9600])
        FakeSerial.speed=1
        self.assertIsNone(L("find_baud")("COM6"))
        with self.assertRaises(ValueError):L("find_baud")("LPT1")     # v14: COM11 and up are fine now (active ports)
    def test_send_store_waits_for_answer(self):
        payload=b"\x1c\x71"+b"x"*100
        self.assertEqual(L("send")("COM6","115200",payload,True),"answered")
        writes=[e[1] for e in FakeSerial.log if e[0]=="write"]
        self.assertEqual(writes[0],payload);self.assertEqual(writes[1],b"\x10\x04\x01")
    def test_clear(self):
        self.assertEqual(L("clear")("COM6","115200"),"answered")
        writes=[e[1] for e in FakeSerial.log if e[0]=="write"]
        self.assertEqual(writes[0],ctx["_LG_DEL_GRAPHICS"]);self.assertEqual(writes[1],L("blank")())
    def test_send_silent(self):
        FakeSerial.answer=b""
        t=__import__("time")
        clock=[0.0]
        def mono():
            clock[0]+=5;return clock[0]
        ctx["_lg_time"]=types.SimpleNamespace(sleep=lambda s:None,monotonic=mono,strftime=t.strftime)
        self.assertEqual(L("send")("COM6","115200",b"abc",True),"silent")
        self.assertEqual(L("send")("COM6","115200",b"abc"),"sent")

class Settings(unittest.TestCase):
    """Bytes read from the vendor tools the user sent."""
    D=ctx["_PS_DEVICES"]
    def ch(self,dev,key,label):
        it=[i for i in self.D[dev]["items"] if i["key"]==key][0]
        return dict(it["choices"])[label]
    def test_scp(self):
        self.assertEqual(self.ch("SCP","baud","115200"),bytes.fromhex("020081000000000000000000010082000404"))
        self.assertEqual(self.ch("SCP","baud","9600"),bytes.fromhex("020081000000000000000000010082000000"))
        self.assertEqual(self.ch("SCP","cols","42자"),bytes.fromhex("0200920000000000000000000300930" "00d01f8f4"))
        self.assertEqual(self.ch("SCP","buzzer","사용 안 함"),bytes.fromhex("02008200000000000000000002008200e100e1"))
        self.assertEqual(self.ch("SCP","cut","부분 절단"),bytes.fromhex("020092000000000000000000020092000c010d"))
        self.assertEqual(self.ch("SCP","feed","7mm"),b"\x1f\x43\x07")
    def test_bixolon(self):
        IN,OUT=bytes.fromhex("1d284503000149 4e"),bytes.fromhex("1d28450400024f5554")
        b=self.ch("SPP-300","baud","9600")
        self.assertEqual(b,[IN,b"\x1d\x28\x45\x0a\x00\x03\x08"+b"2100 2222".replace(b" ",b""),OUT])   # MSW 8: bit7 on, bits 6 5 off
        self.assertEqual(self.ch("SPP-300","baud","19200")[1][7:],b"20112222")
        self.assertEqual(self.ch("SPP-300","speed","200mm/s")[1][6:],b"\x0122222001")                   # MSW 1 bit 1 on
        self.assertEqual(self.ch("SPP-300","density","110%")[1][6:],b"\x01" b"101" b"22222")          # bits 8 and 6 on
        self.assertEqual(self.ch("SPP-300","cut","전체 절단")[1][6:],b"\x05222222" b"01")
        self.assertEqual(self.ch("SPP-300","font2","한글 (KS5601)")[1][6:],b"\x0c222" b"00001")
        self.assertNotIn("GIANT",ctx["_PS_ORDER"])
    def test_ts(self):
        self.assertEqual(self.ch("TS","baud","9600"),bytes.fromhex("1f1b1f000001ff04"))
        self.assertEqual(self.ch("TS","cut","사용 안 함"),bytes.fromhex("1f1b1f000001ff0000"))
        self.assertEqual(self.ch("TS","density","3단계"),bytes.fromhex("1b4202031f1b1f13140003"))
        self.assertEqual(self.ch("TS","codepage","한국어 (949)"),[bytes.fromhex("1f1b1fff0000"),bytes.fromhex("1f1b1f000001fe02")])
        self.assertEqual(self.ch("TS","usbmode","가상 COM"),bytes.fromhex("1f1b1fb813140100"))
    def test_cpp_dip(self):
        keys={"dip1":0,"dip2":0,"dip3":0,"dip4":0,"dip5":0,"dip6":0,"dipbaud":1}      # every DIP box unchecked (all on), 19200
        self.assertEqual(ctx["_ps_dip_byte"](keys),0xFF)
        keys.update(dip1=1,dipbaud=0)                                                # cutter off (DIP1 checked), 9600 (DIP7 checked)
        self.assertEqual(ctx["_ps_dip_byte"](keys),0xBE)
        p=ctx["_ps_dip_payload"](keys)
        self.assertEqual(p[0],bytes.fromhex("1b40"))
        self.assertEqual(p[1],bytes.fromhex("1f1b1fc015141312111077"))      # the tool's 'Enable DIP Setting'
        self.assertEqual(p[2],bytes.fromhex("1f1b1fa1101112131415be"))
        self.assertEqual(p[3],bytes.fromhex("1f1b1f0909060666"))
        self.assertEqual(self.ch("CPP3000","density","1"),[b"\x1b\x40",bytes.fromhex("1f1b1fa906050403020116")])
        self.assertEqual(self.ch("CPP3000","usbmode","가상 COM (VCOM)"),[b"\x1b\x40",bytes.fromhex("1f1b1fa3161718191817 67")])   # like the tool: ESC @ first
        self.assertEqual(self.ch("CPP3000","usbmode","USB 프린터 (UTP)")[1][-1],0x76)
    def test_driver_names(self):
        names=ctx["_pi_drv_names"](lambda:["BIXOLON SRP-350III","Microsoft Print to PDF","Fax","OneNote (Desktop)","Microsoft XPS Document Writer","팩스","BIXOLON SRP-350III",""])
        self.assertEqual(names,["BIXOLON SRP-350III"])
        self.assertEqual(ctx["_pi_drv_names"](lambda:1/0),[])
        self.assertTrue(ctx["_pi_is_usb"]("드라이버: X") and ctx["_pi_is_drv"]("드라이버: X") and not ctx["_pi_is_drv"]("USB: X"))
    def test_driver_open(self):
        made=[]
        class Fake:
            def __init__(self,name):made.append(name)
        real=ctx["_PIDriver"];ctx["_PIDriver"]=Fake
        try:
            ctx["_pi_open"]("드라이버: POS 80",9600,0,{"드라이버: POS 80":"POS 80"})
            ctx["_pi_open"]("드라이버: Other",9600,0,{})
        finally:ctx["_PIDriver"]=real
        self.assertEqual(made,["POS 80","Other"])
    def test_usb_list_elsewhere(self):
        self.assertEqual(ctx["_pi_usb_list"](),[]) if __import__("os").name!="nt" else None
        with self.assertRaises(ValueError):ctx["_pi_open"]("USB: 없음",9600,0,{})

class EpsonEUm30(unittest.TestCase):
    """v13: EPSON EU-m30 has no FS q / FS p; NV graphics (GS ( L fn 65/66/67/69) and GS ( E settings."""
    D=ctx["_PS_DEVICES"]
    def ch(self,key,label):
        it=[i for i in self.D["EU-m30"]["items"] if i["key"]==key][0]
        return dict(it["choices"])[label]
    def test_define(self):
        b=bits_of(16,2,[(0,0),(9,1)])
        out=L("ep_define")(b,16,2)
        self.assertEqual(out[:9],bytes.fromhex("1d284c0400304230 31"))            # fn 66: delete key '01' first
        k=2*2
        self.assertEqual(out[9:],bytes.fromhex("1d284c")+bytes((11+k,0))+bytes.fromhex("3043 30 3031 01 1000 0200 31")+bytes.fromhex("8000 0040"))
    def test_define_limits(self):
        with self.assertRaises(ValueError):L("ep_define")(bytearray(8*2305),8,2305)
        out=L("ep_define")(bytearray(576*328),576,328)              # the biggest logo the tab makes
        p=out[12]+out[13]*256
        self.assertEqual(p,11+72*328)
    def test_print_and_clear(self):
        out=L("ep_print")()
        self.assertTrue(out.startswith(bytes.fromhex("1b40 1d284c0600304530310101")))
        self.assertTrue(out.endswith(b"\x1b\x69"))
        sent=[]
        real=ctx["_lg_send"]
        ctx["_lg_send"]=lambda *a,**k:(sent.append(a),"answered")[1]
        try:self.assertEqual(L("clear")("COM1",115200,None,None,"epson",True),"answered")
        finally:ctx["_lg_send"]=real
        self.assertEqual(sent[0][2],ctx["_LG_DEL_GRAPHICS"])         # fn 65 only, no FS q
        self.assertEqual(sent[0][6:8],(True,60))
    def test_device(self):
        d=self.D["EU-m30"]
        self.assertIn("EU-m30",ctx["_PS_ORDER"])
        self.assertEqual((d["baud"],d["clear"],d["logo"],d["flow"]),(115200,"epson","epson",True))
        self.assertIn("PS20 키오스크 (EPSON EU-m30)",ctx["_ps_names"]())
    def test_settings(self):
        IN,OUT=bytes.fromhex("1d2845030001494e"),bytes.fromhex("1d28450400024f5554")
        self.assertEqual(self.ch("density","70%"),[IN,bytes.fromhex("1d284504000505faff"),OUT])   # 65530
        self.assertEqual(self.ch("density","100% (기본)")[1],bytes.fromhex("1d2845040005050000"))
        self.assertEqual(self.ch("density","130%")[1],bytes.fromhex("1d2845040005050600"))
        self.assertEqual(len(dict(self.D["EU-m30"]["items"][1]["choices"])),13)
        self.assertEqual(self.ch("speed","1단계 (가장 느림)")[1],bytes.fromhex("1d2845040005060100"))
        self.assertEqual(self.ch("speed","13단계 (가장 빠름·기본)")[1],bytes.fromhex("1d2845040005060d00"))
        self.assertEqual(self.ch("width","58mm")[1],bytes.fromhex("1d2845040005030200"))
        self.assertEqual(self.ch("width","80mm (기본)")[1],bytes.fromhex("1d2845040005030600"))
        self.assertEqual(self.ch("cover","사용 안 함")[1],bytes.fromhex("1d2845040005640000"))
        self.assertEqual(self.ch("usbmode","벤더 클래스"),[IN,bytes.fromhex("1d28450300 0f 01 30"),OUT])
        self.assertEqual(self.ch("baud","9600"),[IN,bytes.fromhex("1d284506000b01")+b"9600",OUT])          # fn 11 a=1 "9600"
        self.assertEqual(self.ch("baud","115200 (기본)")[1],bytes.fromhex("1d284508000b01")+b"115200")
    def test_groups(self):
        menu=ctx["_ps_menu"]()
        self.assertEqual(menu[0],"── 일반 프린터 ──")
        self.assertEqual(menu[1:3],[self.D[k]["name"] for k in ("TS","CPP3000")])
        self.assertEqual(menu[3],"── 네트워크 프린터 ──")
        self.assertEqual(menu[4:7],[self.D[k]["name"] for k in ("TS400B","TS400W","PR-200")])
        self.assertEqual(menu[6],"BST PR-200 (Wi-Fi·블루투스)")
        self.assertEqual(menu[7],"── 키오스크 프린터 ──")
        self.assertEqual(menu[8:],["K1 키오스크 (빅솔론 SPP-300)","T4 · T6 (SCP-380CII)","PS20 키오스크 (EPSON EU-m30)"])
        class Var:
            def __init__(self,v):self.v=v
            def get(self):return self.v
            def set(self,v):self.v=v
        v=Var("── 키오스크 프린터 ──")
        self.assertEqual(ctx["_ps_pick"](v,"x"),"K1 키오스크 (빅솔론 SPP-300)");self.assertEqual(v.v,"K1 키오스크 (빅솔론 SPP-300)")
        v=Var("PS20 키오스크 (EPSON EU-m30)");self.assertEqual(ctx["_ps_pick"](v,"x"),"PS20 키오스크 (EPSON EU-m30)")
        v=Var("아무거나");self.assertEqual(ctx["_ps_pick"](v,"CPP3000"),"CPP3000")
    def test_auto_logo(self):
        self.assertEqual(self.ch("toplogo","켜기 · 가운데"),bytes.fromhex("1b40 1c284506003e02 3031 31 00"))
        self.assertEqual(self.ch("toplogo","켜기 · 왼쪽")[-2],0x30)
        self.assertEqual(self.ch("toplogo","끄기"),bytes.fromhex("1b40 1c284506003c02 30 434c52"))
        self.assertEqual(self.ch("bottomlogo","켜기 · 오른쪽"),bytes.fromhex("1b40 1c284505003f02 3031 32"))
        self.assertEqual(self.ch("bottomlogo","끄기"),bytes.fromhex("1b40 1c284506003c02 31 434c52"))
    def test_handshake_and_status(self):
        IN,OUT=bytes.fromhex("1d2845030001494e"),bytes.fromhex("1d28450400024f5554")
        self.assertEqual(self.ch("handshake","XON/XOFF"),[IN,bytes.fromhex("1d284503000b0331"),OUT])
        self.assertEqual(self.ch("handshake","DTR/DSR (기본)")[1],bytes.fromhex("1d284503000b0330"))
        t=ctx["_ps_ep_status_text"]
        self.assertEqual(t(b"\x12",b"\x12"),"커버 닫힘 · 용지 있음 · 오류 없음")
        self.assertEqual(t(b"\x16",b"\x1e"),"커버 열림 · 용지 부족 · 오류 없음")
        self.assertEqual(t(b"\x72",b"\x72"),"커버 닫힘 · 용지 없음 · 오류 있음 · 용지 없어 멈춤")
        self.assertIsNone(t(b"",b"\x12"));self.assertIsNone(t(b"\x13",b"\x12"))
        import tempfile,os
        p=os.path.join(tempfile.mkdtemp(),"sub","f.txt")
        self.assertEqual(ctx["_ps_flow_load"](p),"dtr")
        self.assertTrue(ctx["_ps_flow_save"]("xon",p));self.assertEqual(ctx["_ps_flow_load"](p),"xon")
        self.assertFalse(ctx["_ps_flow_save"]("bad",p))
        self.assertEqual(ctx["_lg_keycode"]("02"),b"02");self.assertIsNone(ctx["_lg_keycode"]("1"));self.assertIsNone(ctx["_lg_keycode"]("가나"))
        self.assertEqual(ctx["_ps_ep_logo"](True,49,b"LG"),bytes.fromhex("1b40 1c284505003f02")+b"LG1")
    def test_serial_flow(self):
        made=[]
        fake=types.ModuleType("serial")
        fake.EIGHTBITS,fake.PARITY_NONE,fake.STOPBITS_ONE=8,"N",1
        fake.Serial=lambda **k:made.append(k)
        old=sys.modules.get("serial");sys.modules["serial"]=fake
        try:
            ctx["_pi_open"]("COM3",115200,24000,None,True)
            ctx["_pi_open"]("COM3",115200,10)
            ctx["_pi_open"]("COM3",115200,10,None,"xon")
        finally:
            if old is None:sys.modules.pop("serial",None)
            else:sys.modules["serial"]=old
        self.assertTrue(made[0]["dsrdtr"]);self.assertGreater(made[0]["write_timeout"],60)
        self.assertFalse(made[1]["dsrdtr"]);self.assertLess(made[1]["write_timeout"],5)
        self.assertTrue(made[2]["xonxoff"]);self.assertFalse(made[2]["dsrdtr"]);self.assertFalse(made[0]["xonxoff"])

class PCName(unittest.TestCase):
    def test_name(self):
        self.assertEqual(ctx["_ni_name_text"]("POS-01"),"POS-01")
        self.assertEqual(ctx["_ni_name_text"](""),"확인 불가")
        self.assertEqual(ctx["_ni_ip_only"]([]),"연결 없음")
        self.assertEqual(ctx["_ni_ip_only"]([("Wi-Fi","10.0.0.5",""),("이더넷","192.168.0.25","192.168.0.1")]),"192.168.0.25 외 1")
        self.assertEqual(ctx["_ni_name_text"]("A"*20),"A"*15+"…")
        self.assertTrue(ctx["_ni_pc_name"]())                     # hostname here, GetComputerNameW on Windows
        self.assertTrue(ctx["_ni_detail"]([],{"profiles":[],"service":None},name="POS-01").startswith("PC 이름\n•  POS-01\n"))

class Tab(unittest.TestCase):
    def test_tab_flow(self):
        tk=ctx["_ds_tk"]
        try:root=tk.Tk()
        except Exception as exc:self.skipTest("no display: %s"%exc)
        try:
            root.selected_port=tk.StringVar(root,"COM6");root.is_testing=False
            host=tk.Frame(root);host.pack(fill="both",expand=True)
            host.columnconfigure(0,weight=1);host.rowconfigure(0,weight=1)
            ui=ctx["_UILogo"](root,host)
            ui.page.grid(row=0,column=0,sticky="nsew")
            root.geometry("800x560");root.update()
            self.assertEqual(ui.port.get(),"COM6")
            self.assertEqual(str(ui.store.cget("state")),"disabled")
            img=tk.PhotoImage(master=root,width=300,height=100)
            img.put("#000000",to=(20,20,280,80))
            path=Path(__file__).with_name("_logo_test.png")
            img.write(str(path),format="png")
            try:ui.load(str(path))
            finally:path.unlink()
            root.update()
            bits,W,H,w,h,cut=ui.made
            self.assertEqual((W,w,h),(576,296,99))
            self.assertEqual(H,104)
            self.assertEqual(str(ui.store.cget("state")),"normal")
            ui.paper.set(ctx["_LG_PAPERS"][1][0]);ui.paper_changed();ui.make()
            self.assertEqual(ui.made[1],384)
            root.is_testing=True
            ui.print_nv();self.assertIsNone(ui.job)              # waits for a running printer test
        finally:root.destroy()

if __name__=="__main__":unittest.main()
