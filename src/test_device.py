"""v4·v5·v6 장비확인: model table, code matching, candidates and the copy report. Windows values are mocked."""
import ctypes, unittest
from combine import combined
ctx={"__name__":"device_v4"}
exec(compile(combined(),"sinsin_app.py","exec"),ctx)
# Data v3 (2026-12-18) keeps only measured units; the matching rules are still tested on the full v2 list.
from pathlib import Path
ctx["_di_use"](ctx["_di_parse_doc"]((Path(__file__).resolve().parent/"fixture_devices_v2.json").read_bytes()),"내장")
M=ctx["_DI_MODELS"]
match=ctx["_di_match"]
def model(name):
    return next(m for m in M if m["name"]==name)
def info(**kw):
    base=dict(smbios={"SystemManufacturer":"To be filled by O.E.M.","SystemProductName":"To be filled by O.E.M.",
                      "BaseBoardProduct":"Default string","BIOSVersion":"P2.10 E250"},
              cpu="Intel(R) N97",os="Windows 11 IoT 엔터프라이즈 LTSC 24H2 빌드 26100",
              displays=[(1024,768,True,"Generic PnP Monitor")],com=["COM1","COM2","COM3","COM4"],
              printers=[],devices=[],errors=[])
    base.update(kw)
    return base
SIS=[(r"USB\VID_0457&PID_15C3\X","SiS USB Controller","",r"USB\VID_0457&PID_15C3",""),
     (r"HID\VID_0457&PID_15C3&MI_00\X","HID 규격 터치 스크린","","","HID_DEVICE_UP:000D_U:0004")]
ACDC=[(r"USB\VID_32D7&PID_0001\X","ACDC Touch","","","")]

class Table(unittest.TestCase):
    def test_rows_are_complete_and_unique(self):
        keys=set(ctx["_di_m"]("a","b","c"))
        names=[m["name"] for m in M]
        self.assertEqual(len(names),len(set(names)))
        self.assertGreaterEqual(len([m for m in M if m["maker"]=="아임유"]),40)
        self.assertGreaterEqual(len([m for m in M if m["maker"]=="빅솔론"]),35)
        known=set(ctx["_TP_KNOWN"][v][0] for v in ctx["_TP_KNOWN"])
        for m in M:
            self.assertEqual(set(m),keys,m["name"])
            self.assertTrue(m["source"],m["name"])
            self.assertTrue(set(m["touch"])<=known,m["name"])
            for pair in m["res"]:self.assertGreaterEqual(pair[0],pair[1],m["name"])
            for code in m["codes"]:ctx["_di_code_regex"](code)
            self.assertTrue(ctx["_di_ident"](m))
        # Measured SMBIOS values only come from a real unit (v5: the user's unit; v6: the user said it is a J100).
        for m in M:
            if m["smbios"]:self.assertIn("실측",m["source"],m["name"])
        self.assertEqual(sorted(m["name"] for m in M if m["smbios"]),["250 시리즈 N-250","J100"])
        self.assertEqual(ctx["_TP_KNOWN"]["222A"][0],"ILITEK")
    def test_code_regex(self):
        r=ctx["_di_code_regex"]
        self.assertTrue(r("E-250").search("IMU E250 POS"))
        self.assertTrue(r("E-250").search("E-250"))
        self.assertFalse(r("E-250").search("E-250B"))
        self.assertFalse(r("N-200").search("NA-200"))
        self.assertFalse(r("SRP-350").search("BIXOLON SRP-350III"))
        self.assertTrue(r("SRP-350plusIII").search("BIXOLON SRP-350PLUSIII"))
        self.assertTrue(r("KIO-K21T6").search("KIOK21T6"))
        self.assertTrue(r("SCO15").search("SCO-15"))
        self.assertTrue(ctx["_di_needs_brand"]("P2") and ctx["_di_needs_brand"]("NOVA") and not ctx["_di_needs_brand"]("E-250"))
    def test_display_mode_struct(self):
        # WCHAR is 2 bytes on Windows but 4 here, so rebuild the layout with 2-byte characters.
        def win(cls):
            fields=[]
            for name,typ in cls._fields_:
                if getattr(typ,"_type_",None) is ctypes.c_wchar:typ=ctypes.c_uint16*typ._length_
                elif typ in (ctypes.c_long,ctypes.c_ulong):typ=ctypes.c_int32  # LONG/DWORD are 4 bytes on Windows
                fields.append((name,typ))
            return type("W"+cls.__name__,(ctypes.Structure,),{"_fields_":fields})
        dm=win(ctx["_DI_DEVMODE"])
        self.assertEqual(ctypes.sizeof(dm),220)
        self.assertEqual((dm.dmSize.offset,dm.dmPelsWidth.offset,dm.dmPelsHeight.offset),(68,172,176))
        self.assertEqual(ctypes.sizeof(win(ctx["_DI_DISPLAY_DEVICE"])),840)

class Matching(unittest.TestCase):
    def test_smbios_code_confirms(self):
        res,f=match(info(smbios={"SystemProductName":"KIO-F16E6","SystemManufacturer":"IMU"},cpu="Intel(R) Celeron(R) J6412 @ 2.00GHz",
                         displays=[(1080,1920,True,"x")],com=["COM4","COM6"]))
        self.assertEqual(res[0]["level"],2)
        self.assertEqual(res[0]["model"]["name"],"레인보우 KIO-F16E6")
        state,title,why=ctx["_di_summary"](res)
        self.assertEqual(state,"확인")
        self.assertIn("KIO-F16E6",title)
    def test_bios_version_is_not_a_model_name(self):
        res,f=match(info())
        self.assertFalse([r for r in res if r["level"]==2])
    def test_short_code_needs_brand(self):
        res,f=match(info(smbios={"SystemProductName":"P2"},cpu="Intel(R) Core(TM) i5"))
        self.assertFalse([r for r in res if r["model"]["name"]=="P2 올인원 포스"])
        res,f=match(info(smbios={"SystemManufacturer":"BIXOLON","SystemProductName":"P2"},cpu="Intel(R) Core(TM) i5"))
        self.assertEqual(res[0]["model"]["name"],"P2 올인원 포스")
    def test_candidates_by_cpu_screen_touch(self):
        res,f=match(info(cpu="Intel(R) N95",devices=ACDC,com=["COM%d"%i for i in range(1,7)]))
        top=[r for r in res if r["level"]==1]
        names=[r["model"]["name"] for r in top]
        self.assertIn("200 시리즈 NA-200",names)
        self.assertIn("250 시리즈 NA-250",names)
        self.assertNotIn("NOVA POS N9",[r["model"]["name"] for r in res])  # N97 only
        state,title,why=ctx["_di_summary"](res)
        self.assertEqual(state,"후보")
        self.assertIn("CPU Intel N95",why)
        self.assertIn("터치 IC ACDC",why)
    def test_cpu_mismatch_excludes(self):
        res,f=match(info(cpu="AMD Ryzen 5 5600U",displays=[(1920,1080,True,"x")]))
        self.assertFalse([r for r in res if r["model"]["cpu"]])
        self.assertEqual(ctx["_di_summary"](res)[0],"없음")
    def test_android_never_matches(self):
        res,f=match(info(smbios={"SystemProductName":"AP-100","SystemManufacturer":"IMU"}))
        self.assertFalse([r for r in res if r["model"]["os"]!="Windows"])
    def test_printers(self):
        res,f=match(info(cpu="",printers=[("영수증","BIXOLON SRP-350III","USB001"),("주방","SLK-TS200","COM2")],
                         devices=[(r"USB\VID_1504&PID_0123\X","USB 인쇄 지원","",r"USB\VID_1504&PID_0123","")]))
        names={r["model"]["name"]:r for r in res}
        self.assertEqual(names["SRP-350III"]["level"],2)
        self.assertEqual(names["영수증 프린터 SLK-TS200"]["level"],2)
        self.assertNotIn("SRP-350II",names)
        self.assertNotIn("빅솔론 장치 (모델 미확인)",names)  # named model already confirmed
        res,f=match(info(cpu="",devices=[(r"USB\VID_1504&PID_001F\X","USB 인쇄 지원","",r"USB\VID_1504&PID_001F","")]))
        self.assertEqual(res[0]["model"]["name"],"SRP-350II")
        self.assertEqual(res[0]["level"],2)
        res,f=match(info(cpu="",devices=[(r"USB\VID_1504&PID_0999\X","USB 인쇄 지원","",r"USB\VID_1504&PID_0999","")]))
        self.assertEqual([(r["model"]["name"],r["level"]) for r in res],[("빅솔론 장치 (모델 미확인)",1)])
    def test_second_screen(self):
        res,f=match(info(cpu="",displays=[(1920,1080,True,"a"),(1024,768,False,"b")]))
        self.assertIn("고객모니터 15\" / 9.7\"",[r["model"]["name"] for r in res if r["level"]==1])
    def test_report_has_raw_values(self):
        i=info(devices=SIS,printers=[("영수증","BIXOLON SRP-350III","USB001")])
        res,f=match(i)
        text=ctx["_di_report"](i,res)
        for part in ("본체 모델 (SystemProductName): To be filled by O.E.M.","CPU: Intel(R) N97","화면: 1024×768 (주 화면)",
                     "COM 포트: COM1, COM2, COM3, COM4","터치: SiS VID 0457 PID 15C3","프린터: 영수증 | 드라이버 BIXOLON SRP-350III",
                     "USB/HID: VID 0457 PID 15C3"):
            self.assertIn(part,text)
    def test_collect_survives_missing_windows(self):
        i=ctx["_di_collect"]()
        self.assertTrue(i["errors"])
        res,f=match(i)
        self.assertEqual(ctx["_di_summary"](res)[0],"없음")

# v5: 'PC 정보 복사' output from the user's own unit (2026-12-18), exactly as pasted. v6: the user confirmed it is a J100.
USER_J1900_PASTE="""본체 제조사 (SystemManufacturer): O.E.M
본체 모델 (SystemProductName): EIBD-SGA
제품군 (SystemFamily): None
SKU (SystemSKU): None
본체 버전 (SystemVersion): -
메인보드 제조사 (BaseBoardManufacturer): O.E.M
메인보드 모델 (BaseBoardProduct): EIBD-SGA
메인보드 버전 (BaseBoardVersion): -
BIOS 제조사 (BIOSVendor): American Megatrends Inc.
BIOS 버전 (BIOSVersion): 5.6.5
BIOS 날짜 (BIOSReleaseDate): 01/15/2019
CPU: Intel(R) Celeron(R) CPU J1900 @ 1.99GHz
Windows: Windows 10 Enterprise 2016 LTSB 빌드 14393
화면: 1024×768 (주 화면) Generic PnP Monitor
COM 포트: COM1, COM2, COM3, COM4, COM5, COM6
터치: EETI (eGalax) VID 0EEF PID 0001 USB Touchscreen Controller(Universal)
프린터: Fax | 드라이버 Microsoft Shared Fax Driver | 포트 SHRFAX:
프린터: Microsoft Print to PDF | 드라이버 Microsoft Print To PDF | 포트 PORTPROMPT:
프린터: Microsoft XPS Document Writer | 드라이버 Microsoft XPS Document Writer v4 | 포트 PORTPROMPT:
USB/HID: VID 05E3 PID 0610 일반 USB 허브
USB/HID: VID 0EEF PID 0001 USB Touchscreen Controller(Universal)"""
def user_j1900(**kw):
    i=dict(smbios={"SystemManufacturer":"O.E.M","SystemProductName":"EIBD-SGA","SystemFamily":"None","SystemSKU":"None",
                   "BaseBoardManufacturer":"O.E.M","BaseBoardProduct":"EIBD-SGA","BIOSVendor":"American Megatrends Inc.",
                   "BIOSVersion":"5.6.5","BIOSReleaseDate":"01/15/2019"},
           cpu="Intel(R) Celeron(R) CPU J1900 @ 1.99GHz",os="Windows 10 Enterprise 2016 LTSB 빌드 14393",
           displays=[(1024,768,True,"Generic PnP Monitor")],com=["COM%d"%n for n in range(1,7)],
           printers=[("Fax","Microsoft Shared Fax Driver","SHRFAX:"),("Microsoft Print to PDF","Microsoft Print To PDF","PORTPROMPT:"),
                     ("Microsoft XPS Document Writer","Microsoft XPS Document Writer v4","PORTPROMPT:")],
           devices=[(r"USB\VID_05E3&PID_0610\5&1","일반 USB 허브","",r"USB\VID_05E3&PID_0610&REV_9223",""),
                    (r"USB\VID_0EEF&PID_0001\5&2","USB Touchscreen Controller(Universal)","",r"USB\VID_0EEF&PID_0001&REV_0100","")],
           errors=[])
    i.update(kw)
    return i

class UserUnit(unittest.TestCase):
    def test_mock_is_the_pasted_data(self):
        i=user_j1900()
        text=ctx["_di_report"](i,match(i)[0])
        raw=text.split("\n\n",1)[1]
        self.assertEqual(raw,USER_J1900_PASTE)
    def test_confirmed_as_j100(self):
        i=user_j1900()
        res,f=match(i)
        self.assertEqual((res[0]["model"]["name"],res[0]["level"]),("J100",2))
        state,title,why=ctx["_di_summary"](res)
        self.assertEqual((state,title),("확인","아임유 J100"))
        self.assertNotIn("가능성",why)
        self.assertIn("사용자 확인",model("J100")["source"])
        self.assertNotIn("J200",model("J100")["codes"])
        self.assertIn("EETI",why)
        # No receipt printer is installed on this unit; that is not a mismatch.
        self.assertFalse([r for r in res if r["model"]["kind"] in ("프린터","키오스크 프린터")])
        # NA-250 / NA-200 (N95, also 1024×768 with 6 COM) never match a J1900.
        names=[r["model"]["name"] for r in res]
        self.assertNotIn("250 시리즈 NA-250",names)
        self.assertNotIn("200 시리즈 NA-200",names)
        # No current 200 / 250 series model (N95, N150, N97, Core 13th gen, Android) is shown above 참고.
        self.assertFalse([r for r in res if "시리즈" in r["model"]["name"] and r["level"]>=1])
    def test_board_alone_is_not_enough(self):
        # Same generic board in another maker's machine: other CPU and touch.
        res,f=match(user_j1900(cpu="Intel(R) Celeron(R) J6412 @ 2.00GHz",devices=SIS))
        r=next(r for r in res if r["model"]["name"]=="J100")
        self.assertEqual(r["level"],1)
        self.assertNotEqual(ctx["_di_summary"](res)[0],"확인")
        res,f=match(user_j1900(smbios={"SystemManufacturer":"O.E.M","SystemProductName":"EIBD-SGA"}))
        self.assertNotIn(("J100",2),[(r["model"]["name"],r["level"]) for r in res])
    def test_bios_update_still_confirms(self):
        i=user_j1900()
        i["smbios"]=dict(i["smbios"],BIOSVersion="5.6.6",BIOSReleaseDate="03/01/2021")
        res,f=match(i)
        self.assertEqual((res[0]["model"]["name"],res[0]["level"]),("J100",2))
        self.assertFalse(any("BIOS 5.6.5" in x for x in res[0]["reasons"]))
    def test_other_j1900_is_candidate(self):
        res,f=match(user_j1900(smbios={"SystemManufacturer":"To be filled by O.E.M."}))
        r=next(r for r in res if r["model"]["name"]=="J100")
        self.assertEqual(r["level"],1)
    def test_na250_from_user_spec(self):
        m=model("250 시리즈 NA-250")
        self.assertEqual(m["res"],((1024,768),))
        self.assertEqual(m["com"],6)
        self.assertIn("사용자 제공 사양표",m["source"])
        self.assertEqual(ctx["_di_ident"](m),"후보 / 이름 확인")
        res,f=match(info(cpu="Intel(R) N95",com=["COM%d"%n for n in range(1,7)],devices=ACDC))
        self.assertIn(("250 시리즈 NA-250",1),[(r["model"]["name"],r["level"]) for r in res])

class SeriesPages(unittest.TestCase):
    # v5: every model tab on the 200series / 250series pages has its own row with the page's specs.
    def test_every_tab_has_a_row(self):
        for series in ("200","250"):
            for tab in ("NA-%s","NT-%s","N-%s","S-%s(W)RL","N-%sW","A-%s"):
                m=model(series+" 시리즈 "+tab%series)
                self.assertIn(series+"series/",m["source"])
    def test_specs_from_the_tabs(self):
        self.assertEqual(model("200 시리즈 NT-200")["cpu"],("N150",))
        self.assertEqual(model("250 시리즈 N-250W")["res"],((1920,1080),))
        self.assertEqual(model("200 시리즈 S-200(W)RL")["res"],((1024,768),(1920,1080)))
        self.assertEqual(model("250 시리즈 A-250")["os"],"Android")
        for m in M:
            if "시리즈" in m["name"] and m["os"]=="Windows" and "series/" in m["source"]:
                self.assertEqual(m["com"],6,m["name"])
    def test_nt200_candidate(self):
        res,f=match(info(cpu="Intel(R) N150",com=["COM%d"%n for n in range(1,7)],devices=ACDC))
        got=[(r["model"]["name"],r["level"]) for r in res]
        self.assertIn(("200 시리즈 NT-200",1),got)
        self.assertIn(("250 시리즈 NT-250",1),got)
        self.assertNotIn(("200 시리즈 NA-200",1),got)
    def test_core_i5_s250(self):
        res,f=match(info(cpu="13th Gen Intel(R) Core(TM) i5-1335U",com=["COM%d"%n for n in range(1,7)],devices=SIS))
        got=[(r["model"]["name"],r["level"]) for r in res]
        self.assertIn(("250 시리즈 S-250(W)RL",1),got)

class V6Pages(unittest.TestCase):
    # v6: every model tab on the arcpos and 250b pages has its own row with the page's specs.
    def test_250b_tabs(self):
        for tab in ("N-250B","N-200B","S-250BRL","S-200BRL","E-250B","E-200B"):
            m=model("200B·250B "+tab)
            self.assertIn("250b/",m["source"])
            self.assertEqual((m["res"],m["com"],m["os"]),(((1920,1080),),6,"Windows"),tab)
            self.assertEqual(m["codes"],(tab,))
        self.assertEqual(model("200B·250B E-200B")["cpu"],("J6412",))
        self.assertEqual(model("200B·250B S-250BRL")["cpu"],("I3-1315U","I5-1335U","I7-1355U"))
        self.assertFalse([m for m in M if "사양표 없음" in m["note"] and "250b/" in m["source"]])
    def test_arc_tabs(self):
        for name in ("ARC POS ARC-V(M) + CUBE (세로 화면)","ARC POS ARC-H(M) + CUBE (가로 화면)","ARC POS CUBE (본체)",
                     "ARC POS ARC-H(A) (Android형)","ARC POS IHUB 100 (ARC HUB)"):
            self.assertIn("arcpos/",model(name)["source"])
        self.assertEqual(model("ARC POS ARC-V(M) + CUBE (세로 화면)")["res"],((1920,1200),))
        self.assertEqual(model("ARC POS ARC-H(A) (Android형)")["os"],"Android")
        self.assertEqual(ctx["_di_ident"](model("ARC POS IHUB 100 (ARC HUB)")),"식별 불가")
    def test_250b_name_in_smbios(self):
        res,f=match(info(smbios={"SystemManufacturer":"IMU","SystemProductName":"E-250B"},cpu="Intel(R) Celeron(R) J6412 @ 2.00GHz"))
        self.assertEqual((res[0]["model"]["name"],res[0]["level"]),("200B·250B E-250B",2))
        self.assertNotIn("250 시리즈 E-250",[r["model"]["name"] for r in res if r["level"]==2])
    def test_j6412_fhd_candidates(self):
        res,f=match(info(cpu="Intel(R) Celeron(R) J6412 @ 2.00GHz",displays=[(1920,1080,True,"Generic PnP Monitor")],
                         com=["COM%d"%n for n in range(1,7)]))
        got=[(r["model"]["name"],r["level"]) for r in res]
        self.assertIn(("200B·250B E-250B",1),got)
        self.assertIn(("200B·250B E-200B",1),got)
        self.assertNotIn(("200B·250B N-250B",1),got)
    def test_arc_cube_candidate(self):
        res,f=match(info(cpu="Intel(R) Celeron(R) J6412 @ 2.00GHz",displays=[(1200,1920,True,"Generic PnP Monitor")],
                         com=["COM1","COM2","COM3"]))
        got=[(r["model"]["name"],r["level"]) for r in res]
        self.assertIn(("ARC POS ARC-V(M) + CUBE (세로 화면)",1),got)

if __name__=="__main__":
    unittest.main()

class UserUnitN250(unittest.TestCase):
    """Second measured unit (2026-12-18): user says it is the 아임유 250 시리즈 N-250."""
    SIS=[(r"HID\VID_0457&PID_15BD&COL03\6&3","HID 규격 터치 스크린","",r"HID\VID_0457&PID_15BD&REV_0100",""),
         (r"USB\VID_0457&PID_15BD\5&3","USB 입력 장치","",r"USB\VID_0457&PID_15BD&REV_0100",""),
         (r"USB\VID_05E3&PID_0608\5&4","일반 USB 허브","",r"USB\VID_05E3&PID_0608&REV_6060","")]
    def info(self,**kw):
        i=dict(smbios={"SystemManufacturer":"BIOSTAR Group","SystemProductName":"EIN97-SIC","BaseBoardManufacturer":"Default string",
                       "BaseBoardProduct":"Default string","BIOSVendor":"American Megatrends International, LLC.",
                       "BIOSVersion":"5.27","BIOSReleaseDate":"06/20/2024"},
               cpu="Intel(R) N97",os="Windows 10 IoT Enterprise LTSC 2021 21H2 빌드 19044",
               displays=[(1024,768,True,"Generic PnP Monitor")],com=["COM%d"%n for n in range(1,7)],
               printers=[("TSC TDP-247","TSC TDP-247","USB001")],devices=self.SIS,errors=[])
        i.update(kw)
        return i
    def test_confirmed_as_n250(self):
        res,f=match(self.info())
        self.assertEqual((res[0]["model"]["name"],res[0]["level"]),("250 시리즈 N-250",2))
        state,title,why=ctx["_di_summary"](res)
        self.assertEqual((state,title),("확인","아임유 250 시리즈 N-250"))
        self.assertIn("SiS",why)
        self.assertIn("사용자 확인",model("250 시리즈 N-250")["source"])
    def test_same_board_other_machine(self):
        res,f=match(self.info(cpu="Intel(R) Celeron(R) J6412",devices=self.SIS[2:]))
        self.assertNotEqual(ctx["_di_summary"](res)[0],"확인")
