"""v10 디스크: descriptor and S.M.A.R.T./NVMe parsing, health judgement, the DeviceIoControl reader (mocked) and the
장비확인 디스크 view. Windows is mocked."""
import struct, types, unittest
import tkinter as tk
from combine import combined
ctx={"__name__":"disk_v10"}
exec(compile(combined(),"sinsin_app.py","exec"),ctx)

def descriptor(vendor,model,firmware,serial,bus,removable=False):
    head=36
    strings=b""
    offs=[]
    for s in (vendor,model,firmware,serial):
        if s is None:
            offs.append(0)
            continue
        offs.append(head+len(strings))
        strings+=s.encode()+b"\0"
    raw=struct.pack("<II4B5II",1,head+len(strings),0,0,int(removable),0,*offs,bus,0)
    return raw+strings

def smart_sector(attrs):
    """attrs: [(id,current,worst,raw)] -> 512-byte SMART READ DATA."""
    b=bytearray(512)
    b[0:2]=struct.pack("<H",16)
    for i,(aid,cur,worst,raw) in enumerate(attrs):
        a=2+i*12
        b[a]=aid
        b[a+3]=cur
        b[a+4]=worst
        b[a+5:a+11]=raw.to_bytes(6,"little")
    return bytes(b)

def threshold_sector(pairs):
    b=bytearray(512)
    for i,(aid,thr) in enumerate(pairs):
        b[2+i*12]=aid
        b[3+i*12]=thr
    return bytes(b)

def nvme_log(crit=0,kelvin=313,spare=100,spare_thr=10,used=3,hours=12000,cycles=850,unsafe=40,media=0,written_units=1000):
    b=bytearray(512)
    b[0]=crit
    b[1:3]=struct.pack("<H",kelvin)
    b[3],b[4],b[5]=spare,spare_thr,used
    for off,val in ((48,written_units),(112,cycles),(128,hours),(144,unsafe),(160,media)):
        b[off:off+16]=val.to_bytes(16,"little")
    return bytes(b)

GOOD_SSD=[(5,100,100,0),(9,99,99,15234),(12,99,99,1203),(177,95,95,40),(194,67,52,33),(199,100,100,0),(231,95,95,95)]
HDD=[(5,100,100,8),(9,80,80,43800),(12,98,98,2400),(194,115,100,0x2D0000002A),(197,100,100,2),(198,100,100,0),(199,200,200,3)]

class Parsing(unittest.TestCase):
    def test_descriptor(self):
        d=ctx["_hd_parse_descriptor"](descriptor("","Samsung SSD 860 EVO 250GB","RVT04B6Q","S3YJNB0K123456A",11))
        self.assertEqual((d["model"],d["firmware"],d["serial"],d["bus"],d["busno"],d["removable"]),
                         ("Samsung SSD 860 EVO 250GB","RVT04B6Q","S3YJNB0K123456A","SATA",11,False))
        d=ctx["_hd_parse_descriptor"](descriptor("SanDisk","Ultra","1.00","4C53",7,True))
        self.assertEqual((d["model"],d["bus"],d["removable"]),("SanDisk Ultra","USB",True))
        d=ctx["_hd_parse_descriptor"](descriptor("NVMe","KINGSTON SNVS250G",None,None,17))
        self.assertEqual((d["model"],d["firmware"],d["serial"]),("KINGSTON SNVS250G","",""))
        with self.assertRaises(ValueError):ctx["_hd_parse_descriptor"](b"\0"*10)
    def test_maker(self):
        m=ctx["_hd_maker"]
        self.assertEqual(m("Samsung SSD 860 EVO"),"Samsung")
        self.assertEqual(m("ST1000DM010-2EP102"),"Seagate")
        self.assertEqual(m("STORAGE DEVICE"),"")
        self.assertEqual(m("TS128GMTS430S"),"Transcend")
        self.assertEqual(m("CT500MX500SSD1"),"Crucial")
        self.assertEqual(m("WDC WD10EZEX-08WN4A0"),"Western Digital")
        self.assertEqual(m("KINGSTON SA400S37120G"),"Kingston")
        self.assertEqual(m("Generic 64GB SSD","BIWIN"),"BIWIN")
        self.assertEqual(m("64GB SATA Flash Drive","ATA"),"")
    def test_ata_attributes_and_thresholds(self):
        attrs=ctx["_hd_parse_ata"](smart_sector(GOOD_SSD),threshold_sector([(5,10),(231,10)]))
        by={a[0]:a for a in attrs}
        self.assertEqual(by[9][5],15234)
        self.assertEqual(by[5][4],10)
        self.assertIsNone(by[9][4])
        self.assertEqual(by[194][1],"온도")
        sm=ctx["_hd_smart_from_ata"](attrs)
        self.assertEqual((sm["hours"],sm["cycles"],sm["temp"],sm["life"],sm["realloc"],sm["crc"]),(15234,1203,33,95,0,0))
        self.assertIn("231",sm["life_from"])
        self.assertTrue(sm["thresholds"])
        hdd=ctx["_hd_smart_from_ata"](ctx["_hd_parse_ata"](smart_sector(HDD)))
        self.assertEqual((hdd["temp"],hdd["pending"],hdd["uncorrect"],hdd["life"]),(42,2,0,None))
        self.assertFalse(hdd["thresholds"])
        self.assertEqual(ctx["_hd_parse_ata"](b"",None),[])
    def test_nvme(self):
        sm=ctx["_hd_smart_from_nvme"](nvme_log())
        self.assertEqual((sm["temp"],sm["life"],sm["hours"],sm["cycles"],sm["media_errors"],sm["unsafe"]),(40,97,12000,850,0,40))
        self.assertEqual(sm["written"],512000000)
        self.assertIsNone(ctx["_hd_smart_from_nvme"](b"\0"*20))

def judged(**kw):
    d=dict(index=0,model="M",bus="SATA",busno=11,ssd=True,size=256060514304,letters=["C:"],system=True,why="")
    d.update(kw)
    return ctx["_hd_finish"](d)

class Judge(unittest.TestCase):
    def ata(self,attrs,thr=None,predict=None):
        return ctx["_hd_smart_from_ata"](ctx["_hd_parse_ata"](smart_sector(attrs),thr),predict)
    def test_good(self):
        d=judged(smart=self.ata(GOOD_SSD))
        self.assertEqual((d["state"],d["reasons"]),(0,["확인한 항목에 문제가 없습니다."]))
    def test_warnings(self):
        d=judged(smart=self.ata(HDD),ssd=False)
        self.assertEqual(d["state"],1)
        self.assertIn("재할당된 섹터 8개",d["reasons"])
        self.assertIn("대기 중 불량 섹터 2개",d["reasons"])
        d=judged(smart=self.ata([(9,99,99,1),(231,25,25,25)]))
        self.assertEqual((d["state"],d["reasons"]),(1,["SSD 남은 수명이 25%입니다."]))
        d=judged(smart=self.ata([(194,40,40,63)]))
        self.assertEqual(d["state"],1)
    def test_danger(self):
        self.assertEqual(judged(smart=self.ata(GOOD_SSD,predict=True))["state"],2)
        d=judged(smart=self.ata([(5,5,5,3000)],threshold_sector([(5,10)])))
        self.assertEqual(d["state"],2)
        self.assertTrue(any("기준값 아래" in r for r in d["reasons"]))
        self.assertEqual(judged(smart=self.ata([(231,8,8,8)]))["state"],2)
        self.assertEqual(judged(smart=self.ata([(197,100,100,120)]))["state"],2)
        self.assertEqual(judged(smart=ctx["_hd_smart_from_nvme"](nvme_log(crit=4)),busno=17)["state"],2)
        self.assertEqual(judged(smart=ctx["_hd_smart_from_nvme"](nvme_log(spare=5,spare_thr=10)),busno=17)["state"],2)
        self.assertEqual(judged(smart=ctx["_hd_smart_from_nvme"](nvme_log(crit=2,kelvin=350)),busno=17)["state"],1)
    def test_unknown(self):
        d=judged(smart=None,why="S.M.A.R.T. 값을 읽지 못했습니다.")
        self.assertEqual((d["state"],d["reasons"]),(3,["S.M.A.R.T. 값을 읽지 못했습니다."]))
    def test_text(self):
        self.assertEqual(ctx["_hd_size"](256060514304),"256 GB")
        self.assertEqual(ctx["_hd_size"](1000204886016),"1 TB")
        self.assertEqual(ctx["_hd_size"](2000398934016),"2 TB")
        self.assertEqual(ctx["_hd_size"](128035676160),"128 GB")
        self.assertEqual(ctx["_hd_size"](None),"-")
        self.assertEqual(ctx["_hd_hours"](43800),"43,800시간 (24시간 켰다면 약 5.0년)")
        self.assertEqual(ctx["_hd_hours"](720),"720시간 (24시간 켰다면 약 1개월)")
        self.assertEqual(ctx["_hd_hours"](None),"확인 불가")
        d=judged(smart=self.ata(GOOD_SSD),model="Samsung SSD 860 EVO 250GB")
        self.assertEqual(d["maker"],"Samsung")
        self.assertEqual(ctx["_hd_summary"](d),"정상 · SSD (SATA) · 256 GB · C: · Windows")
        items=dict(ctx["_hd_items"](d))
        self.assertEqual(items["사용 시간"],"15,234시간 (24시간 켰다면 약 1.7년)")
        self.assertEqual(items["SSD 남은 수명"],"약 95% (속성 231 SSD 남은 수명)")
        self.assertEqual(items["온도"],"33°C")
        self.assertEqual(items["읽은 방법"],"S.M.A.R.T. (기준값은 관리자 권한 필요)")
        hdd=judged(smart=self.ata(HDD),ssd=False)
        self.assertNotIn("SSD 남은 수명",dict(ctx["_hd_items"](hdd)))
        nv=judged(smart=ctx["_hd_smart_from_nvme"](nvme_log()),busno=17,bus="NVMe")
        self.assertEqual(dict(ctx["_hd_items"](nv))["예비 공간"],"100% (기준 10%)")
        none=judged(smart=None,why="USB로 연결된 디스크는 상태 값을 대부분 알려 주지 않습니다.")
        self.assertEqual(dict(ctx["_hd_items"](none))["사용 시간"],"확인 불가")
        text=ctx["_hd_detail"](d)
        self.assertIn("  9 사용 시간: 99/99/- · 15,234",text)
        lines=ctx["_hd_report_lines"]([d,hdd])
        self.assertEqual(lines[0],"하드디스크: 2개")
        self.assertIn("사용 15,234시간",lines[2])

class FakeWin:
    """PhysicalDrive0 SATA SSD (predict-failure data), 1 NVMe, 2 USB stick; letters C: D: E:."""
    def __init__(self,admin_ok=True,predict_fails=False):
        self.handles={}
        self.calls=[]
        self.admin_ok=admin_ok
        self.predict_fails=predict_fails
        self.disks={0:dict(desc=descriptor("","Samsung SSD 860 EVO 250GB","RVT04B6Q","S3YJ",11),seek=False,size=250059350016,
                           predict=smart_sector(GOOD_SSD),thr=threshold_sector([(5,10)])),
                    1:dict(desc=descriptor("NVMe","KINGSTON SNVS250G","S8542105","50026B",17),seek=False,size=250059350016,nvme=nvme_log()),
                    2:dict(desc=descriptor("SanDisk","Ultra","1.00","4C53",7,True),seek=None,size=32017047552)}
        self.vol={"C":0,"D":1,"E":2}
    def open(self,path,write=False):
        self.calls.append(("open",path,write))
        if path.startswith("\\\\.\\PhysicalDrive"):
            n=int(path[17:])
            if n not in self.disks:return None
            if write and not self.admin_ok:return None
            h=object()
            self.handles[h]=("disk",n,write)
            return h
        letter=path[4]
        h=object()
        self.handles[h]=("vol",letter,False)
        return h
    def close(self,h):self.handles.pop(h)
    def ioctl(self,h,code,inbuf,outsize):
        kind,key,write=self.handles[h]
        self.calls.append((key,hex(code)))
        if kind=="vol":
            if code==0x2D1080:return struct.pack("<III",7,self.vol[key],1)
            return None
        d=self.disks[key]
        if code==0x2D1400:
            prop=struct.unpack_from("<I",inbuf,0)[0]
            if prop==0:return d["desc"]
            if prop==7:return None if d["seek"] is None else struct.pack("<II?3x",12,12,d["seek"])
            if prop==50:
                if "nvme" not in d:return None
                spec=struct.unpack_from("<10I",inbuf,8)
                assert spec[:6]==(3,2,2,0,40,512),spec
                return struct.pack("<II",48,48)+struct.pack("<10I",3,2,2,0,40,512,0,0,0,0)+d["nvme"]
        if code==0x700A0:return bytes(24)+struct.pack("<q",d["size"])
        if code==0x2D1100:
            if "predict" not in d or self.predict_fails:return None
            return struct.pack("<I",0)+d["predict"]
        if code==0x7C088:
            assert write and len(inbuf)==32 and inbuf[7:10]==b"\x4f\xc2\xa0" and inbuf[10]==0xB0 and inbuf[5:7]==b"\x01\x01"
            if "predict" not in d:return None
            return bytes(16)+(d["predict"] if inbuf[4]==0xD0 else d["thr"])
        return None
    def letters(self):return ["C","D","E"]
    def windows_letter(self):return "C"

class Reader(unittest.TestCase):
    def test_collect_user(self):
        w=FakeWin()
        disks=ctx["_hd_collect"](w,admin=False)
        self.assertEqual([d["index"] for d in disks],[0,1,2])
        a,b,c=disks
        self.assertEqual((a["maker"],a["ssd"],a["size"],a["letters"],a["system"],a["state"]),("Samsung",True,250059350016,["C:"],True,0))
        self.assertEqual(a["smart"]["hours"],15234)
        self.assertFalse(a["smart"]["thresholds"])
        self.assertFalse(any(call[0]=="open" and call[2] for call in w.calls))   # no write handle without admin
        self.assertEqual((b["maker"],b["bus"],b["smart"]["source"],b["letters"],b["state"]),("Kingston","NVMe","NVMe",["D:"],0))
        self.assertEqual((c["bus"],c["ssd"],c["state"]),("USB",None,3))
        self.assertIn("USB",c["reasons"][0])
        self.assertTrue(all(not h for h in [w.handles]))
    def test_collect_admin_reads_thresholds(self):
        w=FakeWin(predict_fails=True)
        a=ctx["_hd_collect"](w,admin=True)[0]
        self.assertTrue(a["smart"]["thresholds"])
        self.assertEqual(dict(a["smart"]["attrs"] and [(x[0],x[4]) for x in a["smart"]["attrs"]])[5],10)
        self.assertEqual(dict(ctx["_hd_items"](a))["읽은 방법"],"S.M.A.R.T. + 기준값")
    def test_no_data_without_admin(self):
        w=FakeWin(predict_fails=True)
        a=ctx["_hd_collect"](w,admin=False)[0]
        self.assertEqual(a["state"],3)
        self.assertIn("관리자 권한",a["reasons"][0])
    def test_read_error_is_kept(self):
        w=FakeWin()
        def boom(h,code,inbuf,outsize):raise OSError("고장")
        w.ioctl=boom
        disks=ctx["_hd_collect"](w,admin=False)
        self.assertEqual(len(disks),3)
        self.assertTrue(all(d["state"]==3 and "읽기 오류" in d["reasons"][0] for d in disks))

class Tab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=tk.Tk()
        cls.root.geometry("800x600")
        ctx["_ui_style"](cls.root)
        host=ctx["_ui_frame"](cls.root)
        host.pack(fill="both",expand=True)
        cls.tab=ctx["_UIDevice"](cls.root,host)
        cls.tab.page.pack(fill="both",expand=True)
    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
    def test_disk_view(self):
        t=self.tab
        disks=ctx["_hd_collect"](FakeWin(),admin=False)
        disks[1]["smart"]=ctx["_hd_smart_from_nvme"](nvme_log(used=80))
        ctx["_hd_finish"](disks[1])
        t.work=types.SimpleNamespace(done=types.SimpleNamespace(is_set=lambda:True),
            value=dict(smbios={},cpu="x",os="y",displays=[],com=[],printers=[],devices=[],usbcheck=[],disks=disks,errors=[]),error=None)
        t.poll()
        self.assertEqual(ctx["_DI_MODES"][5],"하드디스크")
        t.setmode(5)
        self.root.update()
        tree=t.disktree
        self.assertEqual(len(tree.get_children()),3)
        self.assertEqual(t.count.cget("text"),"하드디스크 3개 · 주의 1")
        first=tree.get_children()[0]
        self.assertEqual(tree.item(first,"text"),"하드디스크 0 · Samsung SSD 860 EVO 250GB")
        self.assertEqual(tree.item(first,"values")[0],"정상 · SSD (SATA) · 250 GB · C: · Windows")
        kids=[tree.item(i,"text") for i in tree.get_children(first)]
        self.assertEqual(kids[:4],["상태","제조사","모델","용량"])
        self.assertIn("warn",tree.item(tree.get_children()[1],"tags"))
        self.assertNotIn("bad",tree.item(first,"tags"))
        self.assertNotIn("bad",tree.item(first+".0","tags"))
        self.assertIn("unknown",tree.item(tree.get_children()[2],"tags"))
        self.assertTrue(tree.item(first,"open") and tree.item(tree.get_children()[1],"open"))
        self.assertFalse(tree.item(tree.get_children()[2],"open"))
        ctx["_cl_is_admin"]=lambda:False
        t.setmode(5)
        self.root.update()
        self.assertTrue(t.adminbtn.winfo_ismapped())     # thresholds need administrator rights
        tree.selection_set(first+".8")
        t.selected()
        self.assertIn("확인한 항목에 문제가 없습니다",t.note._whole)
        win=t.disk_detail()
        self.root.update()
        body=next(w for w in win.winfo_children() if isinstance(w,tk.Text)).get("1.0","end")
        self.assertIn("S.M.A.R.T. 속성",body)
        win.destroy()
        t.setmode(1)
        self.root.update()
        self.assertFalse(t.adminbtn.winfo_ismapped())
        info=[tuple(t.tables[1][1].item(i,"values")) for i in t.tables[1][1].get_children()]
        self.assertIn(("하드디스크 0","Samsung SSD 860 EVO 250GB   ·   정상 · SSD (SATA) · 250 GB · C: · Windows"),info)
        report=ctx["_di_report"](t.info,[])
        self.assertIn("하드디스크: 3개",report)
        t.setmode(0)

if __name__=="__main__":
    unittest.main()
