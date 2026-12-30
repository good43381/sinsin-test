# v11: 프린터 세팅 — printer models the user sent setting tools for, and the commands those tools send.
# The bytes come from reading the vendor tools (not running them):
#   TS100/TS400  Configuration Utility (SLK-TS, .NET) and MemorySaver 3.05: 1F 1B 1F ... commands
#   CPP3000      佳博设置工具 1.0.1.3 (GP80SettingTool, .NET): soft DIP 1F 1B 1F A1 ..., density 1F 1B 1F A9 ...
#   SCP-380CII   NvImage_PrtSet (T4T6, native): 02 00 81 00 ... packets, ESC c 3, 1F 43 n
#   SPP-300      BIXOLON Utility (native): memory switches with GS ( E — enter 1D 28 45 03 00 01 'IN',
#                set 1D 28 45 0A 00 03 n + 8 characters bit 8..bit 1 ('1' on, '0' off, '2' keep), end 1D 28 45 04 00 02 'OUT';
#                the bit tables are the SPP-300 user manual's (Manual_User_SPP-300_KOR_V1.00).
#   (SAM4S GIANT-100 was taken off the list at the user's request.)
#   EU-m30       (v13, user's request) Epson ESC/POS Command Reference, EU-m30 command list: user setting mode GS ( E fn 1
#                'IN' / fn 2 'OUT' (ends the mode with a software reset), customized values fn 5 [a nL nH]
#                (a=3 paper width 2/6, a=5 density 65530..6 = 70..130%, a=6 speed 1..13, a=100 autocut on cover close 0/1),
#                USB class fn 15 a=1 d=48 vendor / 49 printer, serial speed fn 11 a=1 + ASCII digits (the EU-m30 Developer's
#                Guide rev D 3.5.2 (5) names fn 11; the reference's fn 11 tables list EU-m30 with a=1..4, default "115200").
#                v14 (user's request) automatic top / bottom logo, FS ( E (kept in NV, no user setting mode):
#                fn 62 1C 28 45 06 00 3E 02 kc1 kc2 a n (top: key, justification 48/49/50, n lines fed after),
#                fn 63 1C 28 45 05 00 3F 02 kc1 kc2 a (bottom), fn 60 1C 28 45 06 00 3C 02 c 'CLR' (c 48 top / 49 bottom: cancel).
#                fn 65 (enable/disable) is RAM only (lost at power-off), so on/off uses fn 62/63 and fn 60.
_PS_TSP=b"\x1f\x1b\x1f"
def _ps_ts(group,item,value=None):
    return _PS_TSP+bytes((0,0,1,group,item))+(bytes((value,)) if value is not None else b"")
_PS_SCP_HEAD=bytes((2,0,0x81,0))+bytes(8)
def _ps_scp(pre,mid,tail):
    return bytes((2,0,pre,0))+bytes(8)+bytes((mid[0],0,mid[1],0))+bytes(tail)

_PS_BXL_IN=b"\x1d\x28\x45\x03\x00\x01IN"
_PS_BXL_OUT=b"\x1d\x28\x45\x04\x00\x02OUT"
def _ps_bxl(sw,on):
    """One Bixolon memory switch change: on maps bit number (1..8) to 1/0; other bits are kept ('2')."""
    chars="".join("2" if b not in on else ("1" if on[b] else "0") for b in range(8,0,-1))
    return [_PS_BXL_IN,b"\x1d\x28\x45\x0a\x00\x03"+bytes((sw,))+chars.encode("ascii"),_PS_BXL_OUT]
def _ps_bits(sw,names,rows):
    """rows: (label, string of bits as the manual prints them, highest bit first) for the bit numbers in names."""
    return [(label,_ps_bxl(sw,{b:int(v) for b,v in zip(names,pattern)})) for label,pattern in rows]

def _ps_ep(a,n):
    """EU-m30 customized value (GS ( E fn 5) inside user setting mode. n is 0..65535 (negative density wraps)."""
    n&=0xFFFF
    return [_PS_BXL_IN,b"\x1d\x28\x45\x04\x00\x05"+bytes((a,n&255,n>>8)),_PS_BXL_OUT]
def _ps_ep_baud(bps):
    digits=str(bps).encode("ascii")
    return [_PS_BXL_IN,bytes((0x1d,0x28,0x45,2+len(digits),0,0x0b,1))+digits,_PS_BXL_OUT]
def _ps_ep_usb(d):
    return [_PS_BXL_IN,b"\x1d\x28\x45\x03\x00\x0f\x01"+bytes((d,)),_PS_BXL_OUT]
_PS_EP_JUST=(("가운데",49),("왼쪽",48),("오른쪽",50))
def _ps_ep_logo(bottom,just=None,key=None):
    """Automatic logo with the 로고테스트 key code (default '01'; just=None: off). ESC @ first so it starts at the beginning of a line."""
    key=key or _LG_EP_KEY
    if just is None:
        return b"\x1b\x40"+b"\x1c\x28\x45\x06\x00\x3c\x02"+bytes((0x31 if bottom else 0x30,))+b"CLR"
    if bottom:return b"\x1b\x40"+b"\x1c\x28\x45\x05\x00\x3f\x02"+key+bytes((just,))
    return b"\x1b\x40"+b"\x1c\x28\x45\x06\x00\x3e\x02"+key+bytes((just,0))
def _ps_ep_just(label):
    """The justification byte of an automatic logo choice label, None for 끄기."""
    return dict(("켜기 · "+n,j) for n,j in _PS_EP_JUST).get(label)
def _ps_ep_hand(d):
    """v14 (user's EU-m30 활용 자료, Epson GS ( E fn 11 a=3): handshake d 48 = DTR/DSR, 49 = XON/XOFF.
    The slide writes '... 0B 03 48 / 49' with the decimal values; the bytes are 30 / 31."""
    return [_PS_BXL_IN,bytes((0x1d,0x28,0x45,0x03,0x00,0x0b,0x03,d)),_PS_BXL_OUT]

# v14: how this PC talks to an EU-m30 over COM. It follows the handshake set from here and is kept between runs.
def _ps_flow_path():
    try:
        cache=_up_cache_path()
        return _ds_os.path.join(_ds_os.path.dirname(cache),"eu-m30-handshake.txt") if cache else None
    except Exception:return None
def _ps_flow_load(path=None):
    path=path or _ps_flow_path()
    if not path:return "dtr"
    try:
        with open(path,"r",encoding="utf-8") as f:v=f.read(8).strip()
    except (OSError,ValueError):return "dtr"
    return v if v in ("dtr","xon") else "dtr"
def _ps_flow_save(v,path=None):
    path=path or _ps_flow_path()
    if not path or v not in ("dtr","xon"):return False
    try:
        _ds_os.makedirs(_ds_os.path.dirname(path),exist_ok=True)
        with open(path,"w",encoding="utf-8") as f:f.write(v)
        return True
    except OSError:return False
_PS_EP_FLOW=[None]
def _ps_flow(dev):
    """False for printers without flow control; 'dtr' or 'xon' for the EU-m30."""
    if not dev.get("flow"):return False
    if _PS_EP_FLOW[0] is None:_PS_EP_FLOW[0]=_ps_flow_load()
    return _PS_EP_FLOW[0]

# v14: EU-m30 status (Epson DLE EOT, as in the user's EU-m30 활용 자료): n=2 offline cause, n=4 roll paper sensor.
def _ps_ep_status_text(off,paper):
    if len(off)!=1 or (off[0]&0x93)!=0x12 or len(paper)!=1 or (paper[0]&0x93)!=0x12:
        return None
    o,p=off[0],paper[0]
    cover="열림" if o&0x04 else "닫힘"
    if (p&0x60)==0x60:roll="없음"
    elif (p&0x0C)==0x0C:roll="부족"
    else:roll="있음"
    err="있음" if o&0x40 else "없음"
    extra=" · 용지 없어 멈춤" if o&0x20 else ""
    return "커버 %s · 용지 %s · 오류 %s%s"%(cover,roll,err,extra)
def _ps_ep_status(port,baud,usb=None,flow=False):
    with _pi_open(port,baud,6,usb,flow) as dev:
        dev.reset_input_buffer()
        dev.write(b"\x10\x04\x02");dev.flush();off=dev.read(1)
        dev.write(b"\x10\x04\x04");dev.flush();paper=dev.read(1)
    return off,paper
def _ps_ep_density():
    order=[100]+[p for p in range(70,135,5) if p!=100]
    return [("%d%%%s"%(p," (기본)" if p==100 else ""),_ps_ep(5,(p-100)//5)) for p in order]

# choice lists: (label, bytes or list of bytes)
_PS_DEVICES={
  "SPP-300":dict(name="K1 키오스크 (빅솔론 SPP-300)",baud=115200,clear="bixolon",
      note="BIXOLON Utility와 같은 가상 메모리 스위치 명령입니다. 적용하면 프린터가 다시 시작하고, 매뉴얼대로 전원을 껐다 켜면 확실히 반영됩니다.",
      items=[
        dict(key="baud",label="통신 속도",baud=True,choices=_ps_bits(8,(7,6,5),[("115200","000"),("57600","001"),("38400","010"),
             ("19200","011"),("9600","100"),("4800","101"),("2400","110")])),
        dict(key="speed",label="인쇄 속도",choices=_ps_bits(1,(3,2,1),[("250mm/s","000"),("230mm/s","010"),("200mm/s","001"),("170mm/s","011"),
             ("150mm/s","100"),("130mm/s","101"),("120mm/s","110"),("100mm/s","111")])),
        dict(key="density",label="인쇄 농도",choices=_ps_bits(1,(8,7,6),[("100%","000"),("105%","100"),("110%","101"),("95%","001"),("90%","010")])),
        dict(key="cut",label="오토 커터",choices=_ps_bits(5,(2,1),[("부분 절단","00"),("전체 절단","01"),("명령대로","10"),("절단 안 함","11")])),
        dict(key="cols",label="한 줄 칼럼 (폰트 A)",choices=_ps_bits(10,(8,7),[("48칼럼","00"),("42칼럼","01"),("44칼럼","10")])),
        dict(key="width",label="인쇄 폭",choices=_ps_bits(7,(1,),[("3인치 (80mm)","0"),("2인치 (58mm)","1")])),
        dict(key="font2",label="2바이트 폰트",choices=_ps_bits(12,(5,4,3,2,1),[("한글 (KS5601)","00001"),("STD (코드페이지)","00000")])),
      ]),
  "TS":dict(name="세우 SLK-TS100 · TS400",baud=19200,clear="blank",
      note="Configuration Utility·MemorySaver와 같은 명령입니다. 속도를 바꾸면 바로 새 속도로 다시 연결해야 합니다.",
      items=[
        dict(key="baud",label="통신 속도",baud=True,choices=[("9600",_ps_ts(0xFF,4)),("19200",_ps_ts(0xFF,5)),("38400",_ps_ts(0xFF,6)),
             ("115200",_ps_ts(0xFF,7)),("57600",_ps_ts(0xFF,8))]),
        dict(key="density",label="인쇄 농도",choices=[("%d단계"%n,b"\x1b\x42\x02\x03"+_PS_TSP+bytes((0x13,0x14,0,n))) for n in range(1,9)]),
        dict(key="cut",label="오토 커터",choices=[("사용",_ps_ts(0xFF,0,1)),("사용 안 함",_ps_ts(0xFF,0,0))]),
        dict(key="buzzer",label="부저",choices=[("사용",_ps_ts(0xFF,1,1)),("사용 안 함",_ps_ts(0xFF,1,0))]),
        dict(key="cpl",label="한 줄 글자 수",choices=[("48자",_ps_ts(0xFF,2,0)),("42자",_ps_ts(0xFF,2,1))]),
        dict(key="drawer",label="절단 시 돈통 열기",choices=[("사용",_ps_ts(0xFF,3,1)),("사용 안 함",_ps_ts(0xFF,3,0))]),
        dict(key="codepage",label="코드페이지",choices=[("한국어 (949)",[_PS_TSP+b"\xff\x00\x00",_ps_ts(0xFE,2)]),
             ("PC437",_ps_ts(0xFE,4)),("PC850",_ps_ts(0xFE,6))]),
        dict(key="usbmode",label="USB 모드",usb=True,choices=[("USB 프린터",_PS_TSP+b"\xb8\x13\x14\x00\x01"),("가상 COM",_PS_TSP+b"\xb8\x13\x14\x01\x00")]),
      ]),
  "CPP3000":dict(name="CPP3000",baud=19200,clear="blank",
      note="딥스위치 설정 8개는 한 번에 적용되고 프린터가 다시 켜집니다(소프트 딥스위치를 켬).",
      dip=True,
      items=[
        dict(key="dip1",label="커터",dip=0,choices=[("사용",0),("사용 안 함",1)]),
        dict(key="dip2",label="부저",dip=1,choices=[("사용",0),("사용 안 함",1)]),
        dict(key="dip3",label="농도 (딥스위치)",dip=2,choices=[("연하게",0),("진하게",1)]),
        dict(key="dip4",label="문자 방식",dip=3,choices=[("2바이트 (한글·중문)",0),("1바이트 (영문)",1)]),
        dict(key="dip5",label="한 줄 글자 수",dip=4,choices=[("48자",0),("42자",1)]),
        dict(key="dip6",label="커터·돈통 (주문 알림)",dip=5,choices=[("사용",0),("사용 안 함",1)]),
        dict(key="dipbaud",label="통신 속도",baud=True,dipbaud=True,choices=[("9600",(1,0)),("19200",(0,0)),("38400",(1,1)),("115200",(0,1))]),
        dict(key="density",label="인쇄 농도 (단계)",choices=[(str(n),_PS_TSP+bytes((0xA9,6,5,4,3,2,1,v))) for n,v in
             zip(range(1,11),(0x16,0x61,1,2,3,4,5,6,7,8))]),
        dict(key="width",label="인쇄 폭",choices=[("80mm",_PS_TSP+bytes((0xA4,1,2,3,0x11,0x12,0x13,0x55))),("58mm",_PS_TSP+bytes((0xA4,1,2,3,0x11,0x12,0x13,0x33)))]),
        dict(key="cover",label="커버 닫으면 절단",choices=[("사용",_PS_TSP+bytes((0xB0,4,6,8,8,6,4,0x56))),("사용 안 함",_PS_TSP+bytes((0xB0,4,6,8,8,6,4,0x65)))]),
        dict(key="usbmode",label="USB 모드",usb=True,choices=[("USB 프린터 (UTP)",_PS_TSP+bytes((0xA3,0x16,0x17,0x18,0x19,0x18,0x17,0x76))),
             ("가상 COM (VCOM)",_PS_TSP+bytes((0xA3,0x16,0x17,0x18,0x19,0x18,0x17,0x67)))]),
      ]),
  "SCP":dict(name="T4 · T6 (SCP-380CII)",baud=9600,clear="blank",
      note="NvImage 툴의 SCP-380CII Setting과 같은 명령입니다.",
      items=[
        dict(key="baud",label="통신 속도",baud=True,choices=[("9600",_ps_scp(0x81,(1,0x82),(0,0))),("19200",_ps_scp(0x81,(1,0x82),(1,1))),
             ("115200",_ps_scp(0x81,(1,0x82),(4,4)))]),
        dict(key="cols",label="한 줄 글자 수",choices=[("42자",_ps_scp(0x92,(3,0x93),(0x0D,1,0xF8,0xF4))),("48자",_ps_scp(0x92,(3,0x93),(0x0D,0,0,0x0D)))]),
        dict(key="buzzer",label="부저",choices=[("사용",_ps_scp(0x82,(2,0x82),(0xE5,0,0xE5))),("사용 안 함",_ps_scp(0x82,(2,0x82),(0xE1,0,0xE1)))]),
        dict(key="near",label="용지 거의 없음 센서",choices=[("사용",b"\x1b\x63\x33\x01"),("사용 안 함",b"\x1b\x63\x33\x00")]),
        dict(key="cut",label="커터 방식",choices=[("명령대로",_ps_scp(0x92,(2,0x92),(0x0C,0,0x0C))),("전체 절단",_ps_scp(0x92,(2,0x92),(0x0C,2,0x0E))),
             ("부분 절단",_ps_scp(0x92,(2,0x92),(0x0C,1,0x0D)))]),
        dict(key="jam",label="용지 걸림 센서",choices=[("사용",_ps_scp(0x92,(2,0x92),(0x84,1,0x85))),("사용 안 함",_ps_scp(0x92,(2,0x92),(0x84,0,0x84)))]),
        dict(key="feed",label="절단 후 이송",choices=[("%dmm"%n,bytes((0x1F,0x43,n))) for n in (0,3,5,7,10,15,20)]),
      ]),
}
_PS_DEVICES["EU-m30"]=dict(name="PS20 키오스크 (EPSON EU-m30)",baud=115200,clear="epson",logo="epson",flow=True,pause=0.5,
      note="EU-m30 매뉴얼과 Epson 명령 자료의 사용자 설정 명령(GS ( E)입니다. 적용하면 프린터가 다시 시작합니다(자동 로고는 제외).",
      items=[
        dict(key="baud",label="통신 속도",baud=True,choices=[("%d%s"%(b," (기본)" if b==115200 else ""),_ps_ep_baud(b))
             for b in (115200,57600,38400,19200,9600,4800,2400)]),
        dict(key="density",label="인쇄 농도",choices=_ps_ep_density()),
        dict(key="speed",label="인쇄 속도",choices=[("%d단계%s"%(n," (가장 빠름·기본)" if n==13 else (" (가장 느림)" if n==1 else "")),_ps_ep(6,n))
             for n in range(13,0,-1)]),
        dict(key="width",label="용지 폭",choices=[("80mm (기본)",_ps_ep(3,6)),("58mm",_ps_ep(3,2))],
             warn="58mm로 쓰려면 58mm 용지 가이드를 먼저 끼워야 합니다. Epson 안내로는 58mm로 쓴 뒤 80mm로 되돌리면 안 됩니다(헤드·커터 손상)."),
        dict(key="cover",label="커버 닫으면 자동 절단",choices=[("사용 (기본)",_ps_ep(100,1)),("사용 안 함",_ps_ep(100,0))]),
        dict(key="handshake",label="핸드셰이크",flowset=True,choices=[("DTR/DSR (기본)",_ps_ep_hand(0x30)),("XON/XOFF",_ps_ep_hand(0x31))],
             warn="적용하면 이 프로그램도 이 PC에서 같은 방식으로 EU-m30에 보냅니다. POS 프로그램·드라이버의 흐름 제어도 같게 맞춰 주세요."),
        dict(key="toplogo",label="자동 위 로고",keyed="top",choices=[("켜기 · "+n,_ps_ep_logo(False,j)) for n,j in _PS_EP_JUST]+[("끄기",_ps_ep_logo(False))],
             warn="로고테스트에서 고른 키 코드의 로고를 영수증을 자를 때 다음 영수증 맨 위에 찍습니다. 프린터는 다시 시작하지 않습니다."),
        dict(key="bottomlogo",label="자동 아래 로고",keyed="bottom",choices=[("켜기 · "+n,_ps_ep_logo(True,j)) for n,j in _PS_EP_JUST]+[("끄기",_ps_ep_logo(True))],
             warn="로고테스트에서 고른 키 코드의 로고를 영수증을 자르기 전에 맨 아래에 찍습니다. 프린터는 다시 시작하지 않습니다."),
        dict(key="usbmode",label="USB 모드",usb=True,choices=[("프린터 클래스 (기본)",_ps_ep_usb(49)),("벤더 클래스",_ps_ep_usb(48))],
             warn="벤더 클래스로 바꾸면 Windows USB 프린터 목록과 일반 드라이버로는 연결되지 않고 Epson 전용 드라이버가 필요합니다."),
      ])
# v14 (user's request "프린터란에 일반프린터랑 키오스크 프린터랑 나눠서 보이게해줘", "세우프린터는 일반프린터야"):
# the 프린터 lists show groups, each under a heading line that cannot be chosen.
# v14 (user's request "TS400 B 랑 W 따로따로 프린터세팅에 넣어주고"): the Bluetooth and Wi-Fi TS400 models, each with the
# TS settings and its own 블루투스 설정 / Wi-Fi 설정 window (sewoo_net.py, MemorySaver 3.05 commands).
for _k,_n,_net,_what in (("TS400B","세우 SLK-TS400B (블루투스)","bt","블루투스"),("TS400W","세우 SLK-TS400W (Wi-Fi)","wifi","Wi-Fi")):
    _PS_DEVICES[_k]=dict(_PS_DEVICES["TS"],name=_n,net=_net,
        note="Configuration Utility·MemorySaver와 같은 명령입니다. %s 설정은 아래 '%s 설정'에서 합니다(MemorySaver 3.05와 같은 명령)."%(_what,_what))
del _k,_n,_net,_what
# v14 (user's request "BST PR-200 모델도 추가해서 만들어줘", "일반프린터에넣으면되고"): BST PR-200, from its setting tool
# PR200_Selftest_kr v0.91 (POS Printer Utility, native MFC; read, not run). All settings go together in one frame:
#   read  1F 1B 11 12 14 01 -> 10 (older firmware) or 11 bytes, write 1F 1B 11 12 14 02 + the same bytes
#   (16 bytes when the printer answered 10 values, else 17), self test 1F 1B 1F 67.
#   order: density 1..8, USB 0 printer / 1 virtual COM, speed 3..7 = 9600..115200, drawer 0/1, melody 0..3,
#   volume 1..5, paper-not-taken alarm 0/1, barcode height, line feed, line space 0..3 (100/50/70/90%), bottom margin 0..4 (0..20mm).
#   The tool's 설정 초기화 sends 06 00 03 00 00 02 00 00 00 00 [01].
_PS_PR_HEAD=b"\x1f\x1b\x11\x12\x14"
def _ps_pr_payload(values,count=11):
    return _PS_PR_HEAD+b"\x02"+bytes(values[:count])
def _ps_pr_read(port,baud,usb=None):
    with _pi_open(port,baud,6,usb) as dev:
        dev.reset_input_buffer()
        dev.write(_PS_PR_HEAD+b"\x01");dev.flush()
        got=b"";end=_pi_time.monotonic()+2.5
        while len(got)<11 and _pi_time.monotonic()<end:
            part=dev.read(11-len(got))
            if part:got+=part
            elif len(got)>=10:break
    return got
def _ps_pr_read_wait(port,baud,usb=None,expect=None,limit=12):
    """v14 (user: "BST 프린터가 안되는거같아"): a real PR-200 takes the save but answers nothing for about 6 s afterwards, so keep asking.
    expect: the values just saved; ends when they are read, else gives the last answer there was."""
    end=_pi_time.monotonic()+limit;best=b""
    while True:
        try:
            got=_ps_pr_read(port,baud,usb)
            if len(got)>=10:
                best=got
                if expect is None or got==bytes(expect[:len(got)]):return got
        except OSError:
            if _pi_time.monotonic()>=end and not best:raise
        if _pi_time.monotonic()>=end:return best
        _pi_time.sleep(0.3)
def _ps_pr_save(port,baud,payload,usb=None,expect=None):
    """Send the settings frame; with expect, read them back (None: not read)."""
    _pi_send(port,baud,payload,usb,0.3)
    if expect is None:return None
    try:return _ps_pr_read_wait(port,baud,usb,expect)
    except OSError:return b""
_PS_PR_PCT=[("100% (기본)",0),("50%",1),("70%",2),("90%",3)]
_PS_DEVICES["PR-200"]=dict(name="BST PR-200 (Wi-Fi·블루투스)",baud=9600,clear="blank",whole=True,net="pr",   # 01:28 "PR200도 블루투스 와이파이 되는장비라서"
    note="BST POS Printer Utility(PR200 Selftest v0.91)와 같은 명령입니다. 모든 설정이 한 번에 저장되므로 먼저 '현재 설정 읽기'를 눌러 주세요(USB·COM·IP 연결). 블루투스·Wi-Fi 옵션 모델은 아래 버튼으로 설정합니다.",
    items=[
        dict(key="density",label="인쇄 농도",choices=[("%d단계%s"%(n," (기본)" if n==6 else ""),n) for n in range(1,9)],default=5),
        dict(key="usbmode",label="USB 통신 모드",usb=True,choices=[("USB 프린터 (기본)",0),("가상 COM",1)]),
        dict(key="baud",label="통신 속도",baud=True,choices=[("9600 (기본)",3),("19200",4),("38400",5),("57600",6),("115200",7)]),
        dict(key="drawer",label="돈통 열림 (외장벨)",choices=[("사용 안 함 (기본)",0),("사용",1)]),
        dict(key="melody",label="멜로디",choices=[("끄기 (기본)",0),("멜로디 A",1),("멜로디 B",2),("멜로디 C",3)]),
        dict(key="volume",label="멜로디 음량",choices=[("%d%s"%(n," (기본)" if n==2 else ""),n) for n in range(1,6)],default=1),
        dict(key="alarm",label="용지 미제거 알람",choices=[("사용 안 함 (기본)",0),("사용",1)]),
        dict(key="barcode",label="바코드 높이",choices=_PS_PR_PCT),
        dict(key="linefeed",label="줄 공백 (Line Feed)",choices=_PS_PR_PCT),
        dict(key="linespace",label="줄 간격 (Line Space)",choices=_PS_PR_PCT),
        dict(key="margin",label="하단 여백",choices=[("%dmm%s"%(n*5," (기본)" if n==1 else ""),n) for n in range(5)],default=1),
    ])
# v14 (user's request "BST프린터도 우측에 와이파이/블루투스 내용적어주고 네트워크프린터와 일반프린터 구분해줘"): the models with Wi-Fi or Bluetooth
_PS_GROUPS=(("일반 프린터",("TS","CPP3000")),("네트워크 프린터",("TS400B","TS400W","PR-200")),("키오스크 프린터",("SPP-300","SCP","EU-m30")))   # 05:49 "SCP-380Cll 모델 은 T4 T6키오스크에거라 위치옮기고"
# v14 (user: "프린터드라이버에 cpp3000 연결시 usb모드 가상com포트 전환이안되서"): the Gprinter tool sends ESC @ ('cls')
# before every setting (PTtestDemo.Form1: SendData_Printer(cls) then the command, e.g. button37 USB mode A3 .. 76/67),
# also through a printer driver (SendToDriver: one RAW job per send). The single CPP3000 settings now do the same.
for _it in _PS_DEVICES["CPP3000"]["items"]:
    if "dip" in _it or _it.get("dipbaud"):continue
    _it["choices"]=[(c,[b"\x1b\x40",p] if isinstance(p,bytes) else p) for c,p in _it["choices"]]
    if _it["key"]=="usbmode":
        _it["warn"]=("USB 모드는 적용한 뒤 프린터 전원을 껐다 켜야 바뀝니다. 가상 COM으로 바꾸면 이 PC에 프린터 VCOM(USB 직렬) 드라이버가 있어야 "
                     "장치 관리자에 COM 포트가 생기고, 지금 쓰는 프린터 드라이버(USB001 등)로는 더 보낼 수 없습니다. 되돌릴 때는 새 COM 포트로 연결해 'USB 프린터'를 적용하세요.")
del _it
_PS_ORDER=tuple(k for _,keys in _PS_GROUPS for k in keys)
def _ps_names():return [_PS_DEVICES[k]["name"] for k in _PS_ORDER]
def _ps_head(title):return "── %s ──"%title
def _ps_menu():
    """Combobox values: each group's heading, then its printers (indented names would not match _ps_key)."""
    out=[]
    for title,keys in _PS_GROUPS:
        out.append(_ps_head(title))
        out+= [_PS_DEVICES[k]["name"] for k in keys]
    return out
def _ps_pick(var,last):
    """A heading was chosen: move to the first printer of that group (or back to last). Returns the printer name."""
    name=var.get()
    for title,keys in _PS_GROUPS:
        if name==_ps_head(title):
            name=_PS_DEVICES[keys[0]]["name"];var.set(name);return name
    if name not in _ps_names():
        var.set(last);return last
    return name
def _ps_key(name):
    for k in _PS_ORDER:
        if _PS_DEVICES[k]["name"]==name:return k
    return "SPP-300"

def _ps_dip_byte(picks):
    """CPP3000 soft DIP: bit k is 1 when DIP k+1 is OFF (the tool's unchecked box). picks: key -> choice index."""
    dev=_PS_DEVICES["CPP3000"]
    on=[False]*8
    for it in dev["items"]:
        if "dip" in it:on[it["dip"]]=bool(it["choices"][picks.get(it["key"],0)][1])
        if it.get("dipbaud"):
            d7,d8=it["choices"][picks.get(it["key"],0)][1]
            on[6],on[7]=bool(d7),bool(d8)
    return sum(1<<k for k in range(8) if not on[k])

def _ps_dip_payload(picks):
    """The Gprinter tool's main window: 'Enable DIP Setting' (开启DIP设置) sends C0 15..10 77 and restarts;
    'Set DIP' sends ESC @, A1 10..15 + byte and restarts. (C0 .. AA is the other window's '硬件 DIP 开关 开启', i.e.
    the printer goes back to its hardware switches, so the soft values were ignored.) Both in one go, one restart."""
    return [b"\x1b\x40",
            _PS_TSP+bytes((0xC0,0x15,0x14,0x13,0x12,0x11,0x10,0x77)),      # use the soft DIP values
            _PS_TSP+bytes((0xA1,0x10,0x11,0x12,0x13,0x14,0x15,_ps_dip_byte(picks))),
            _PS_TSP+bytes((0x09,0x09,0x06,0x06,0x66))]                  # restart the printer

def _ps_hex(payload):
    parts=payload if isinstance(payload,(list,tuple)) else [payload]
    return " | ".join(" ".join("%02X"%b for b in p) for p in parts)

def _ps_wired(it):
    """v14 (user's request "무선연결의경우 연결시 설정가능한부분만 나오도록해줘"): settings of the cable only (COM speed, handshake, USB
    mode) are hidden while the port is an IP. The CPP3000's speed stays: it goes out with its other DIP switches and cannot be read."""
    return bool((it.get("baud") or it.get("usb") or it.get("flowset")) and not it.get("dipbaud"))

def _ps_ip_check(ip,port):
    """None when the printer takes a connection (nothing is sent), else the reason."""
    try:
        with _PIIP(ip,port):return None
    except OSError as ex:return str(ex)

class _PSConn:
    """Port (COM1..10, USB printers and printer drivers) and speed with 찾기, shared by 로고테스트 and 프린터 세팅."""
    def __init__(self,owner,parent,root,row0):
        self.owner=owner;self.root=root
        self.usb={}
        self.groups=[]
        self.port=_ds_tk.StringVar(value=root.selected_port.get() if _pi_is_com(root.selected_port.get()) else "COM1")
        self.last_port=self.port.get()
        self.baud=_ds_tk.StringVar(value="115200")
        _ui_label(parent,"포트",13,True).grid(row=row0,column=0,sticky="w",padx=(0,8),pady=2)
        box=_ui_frame(parent);box.grid(row=row0,column=1,sticky="ew",pady=2);box.columnconfigure(0,weight=1)
        self.ports=_ui_combo(box,_PI_COMS,textvariable=self.port,width=8)
        self.ports.grid(row=0,column=0,sticky="ew")
        self.ports.bind("<<ComboboxSelected>>",lambda e:self.picked())
        self.ports.bind("<Button-1>",lambda e:self.refresh(),add="+")
        _ui_label(parent,"속도",13,True).grid(row=row0+1,column=0,sticky="w",padx=(0,8),pady=2)
        sp=_ui_frame(parent);sp.grid(row=row0+1,column=1,sticky="ew",pady=2);sp.columnconfigure(0,weight=1)
        self.bauds=_ui_combo(sp,_LG_BAUDS,textvariable=self.baud,width=7)
        self.bauds.grid(row=0,column=0,sticky="ew")
        self.find=_ui_button(sp,"속도 찾기",owner.find_baud,"soft",13,padx=8,pady=4)
        self.find.grid(row=0,column=1,padx=(5,0))
        self.seen=None;self.paths={}
        self.refresh()
        # v14 (user's request "기존 와이파이프린터연결시 USB로 바로인식하는기능이 필요해서", answer "1번 바로 고르기"):
        # every 2 s look for a USB printer or COM port that was not there before; a new one is picked at once
        self.after_id=None
        self.ports.bind("<Destroy>",lambda e:self.stop_poll(),add="+")
        self.schedule()
    def schedule(self):
        try:self.after_id=self.root.after(2000,self.poll)
        except Exception:self.after_id=None
    def stop_poll(self):
        if self.after_id:
            try:self.root.after_cancel(self.after_id)
            except Exception:pass
        self.after_id=None
    def plugged(self):
        """(USB printer labels, COM ports) present now; cheap enough to run every 2 s (no printer driver list)."""
        try:found=_pi_usb_list()
        except Exception:found=[]
        if self.rename(found):self.refresh()
        usb={label for label,_ in found}
        if not self.owner.job and not getattr(self.root,"is_testing",False):
            for path in _pi_usb_unnamed(found)[:1]:_pi_thr.Thread(target=_pi_usb_ask,args=(path,),daemon=True).start()
        try:coms=set(_pi_active_coms() or [])
        except Exception:coms=set()
        return usb,coms
    def rename(self,found):
        """v14: the same printer under a new name (it has said who it is): the chosen port follows, nothing counts as plugged in."""
        now={path:label for label,path in found}
        moved={old:now[path] for old,path in self.paths.items() if now.get(path,old)!=old}
        self.paths=dict(found)
        if not moved:return False
        if self.seen is not None:self.seen=({moved.get(n,n) for n in self.seen[0]},self.seen[1])
        line=getattr(self.owner,"status",None)                    # "…를 골랐습니다" said the old name a moment ago
        for old,new in moved.items():
            if line is not None and "'%s%s'"%(_PI_USB_TAG,old) in line.cget("text"):line.configure(text=line.cget("text").replace(_PI_USB_TAG+old,_PI_USB_TAG+new))
        port=self.port.get()
        if port[len(_PI_USB_TAG):] in moved and port.startswith(_PI_USB_TAG):self.port.set(_PI_USB_TAG+moved[port[len(_PI_USB_TAG):]])
        return True
    def poll(self,again=True):
        try:
            now=self.plugged()
            if self.seen is not None and not self.owner.job:
                new=[_PI_USB_TAG+n for n in sorted(now[0]-self.seen[0])]+sorted(now[1]-self.seen[1],key=lambda c:int(c[3:]))
                gone=(self.seen[0]-now[0]) or (self.seen[1]-now[1])
                if new or gone:
                    keep=self.port.get();self.refresh()
                    entries=[v for head,items in self.groups for v in items]
                    pick=next((n for n in new if n in entries),None)
                    if pick and self.port.get()==_PI_USB_TAG+_PI_USB_ANY and pick.startswith(_PI_USB_TAG):     # several: not chosen for the user
                        self.owner.say("USB 프린터 '%s'이(가) 연결됐습니다."%pick[len(_PI_USB_TAG):])        # the fixed entry finds it by itself
                    elif pick:
                        self.port.set(pick);self.last_port=pick;self.changed()
                        self.owner.say("USB로 새로 연결된 프린터를 찾아 포트를 '%s'(으)로 골랐습니다."%pick)
                    elif keep not in entries:
                        self.owner.say("쓰던 포트 '%s'이(가) 빠져서 '%s'(으)로 바꿨습니다."%(keep,self.port.get() or "-"),True)
            self.seen=now
        except _ds_tk.TclError:
            self.after_id=None;return                          # the window is gone
        except Exception:
            pass
        if again:self.schedule()
    def only_usb(self):
        """The one USB printer present now, or None (none or several)."""
        found=[n for n in self.usb if n.startswith(_PI_USB_TAG) and n!=_PI_USB_TAG+_PI_USB_ANY]
        return found[0] if len(found)==1 else None
    def name_usb(self):
        """v14: the fixed USB entry gives way to 'USB: name' while exactly one USB printer is connected."""
        if self.port.get()==_PI_USB_TAG+_PI_USB_ANY and self.only_usb():self.port.set(self.only_usb())
    def refresh(self):
        try:found=_pi_usb_list()
        except Exception:found=[]
        self.rename(found)
        self.usb={_PI_USB_TAG+_PI_USB_ANY:""}                     # v14: the fixed entry; its path is looked up when sending
        self.usb.update({_PI_USB_TAG+label:path for label,path in found})
        self.usb.update({_PI_DRV_TAG+name:name for name in _pi_drv_names()})      # v13: installed printer drivers
        # v14: IP printers — the ones 'IP 프린터 찾기' found, and the address typed on the printer tab
        ips=[_pi_ip_name(ip,port) for ip,port in getattr(self.root,"found_printers",[])]
        try:
            typed=self.root.ip_address.get().strip()
            port=self.root.ip_port.get().strip()
            if not port.isdigit():                       # '직접 입력' on the printer tab: the typed port
                port=getattr(self.root,"ip_custom",None)
                port=port.get().strip() if port is not None else ""
            if typed:
                name=_pi_ip_name(*_pi_ip_parse("%s:%s"%(typed,port if port.isdigit() else "9100")))
                if name not in ips:ips.insert(0,name)
        except Exception:pass
        self.usb.update({n:n for n in ips})
        # v14 (user's request "포트확인할때 현재 활성포트+프린터드라이버가 나오고 프린터구분한거처럼 구분되서나오도록해줘"):
        # only the COM ports this PC has now, then USB printers, printer drivers and IP printers, each under a heading
        coms=_pi_active_coms()
        if coms is None:coms=list(_PI_COMS)            # the list could not be read: the old COM1..COM10
        self.groups=[(_ps_head(t),items) for t,items in (
            ("COM 포트",coms),
            ("USB 프린터",[n for n in self.usb if n.startswith(_PI_USB_TAG)]),
            ("프린터 드라이버",[n for n in self.usb if _pi_is_drv(n)]),
            ("IP 프린터",[n for n in self.usb if _pi_is_ip(n)])) if items]
        values=[v for head,items in self.groups for v in [head]+list(items)]
        self.ports.configure(values=values)
        entries=[v for head,items in self.groups for v in items]
        if self.port.get() not in entries:                        # a USB printer that is gone: stay on USB with the fixed entry
            self.port.set(_PI_USB_TAG+_PI_USB_ANY if self.port.get().startswith(_PI_USB_TAG) else entries[0])
        self.name_usb()
        self.last_port=self.port.get()
        self.changed()
    def picked(self):
        """A heading was chosen: move to the first port under it (or back to the last port)."""
        name=self.port.get()
        for head,items in self.groups:
            if name==head:self.port.set(items[0]);break
        else:
            if not any(name in items for head,items in self.groups):self.port.set(self.last_port)
        self.name_usb()
        self.last_port=self.port.get()
        self.changed()
    def changed(self):
        usb=_pi_is_usb(self.port.get())
        state="disabled" if usb else "readonly"
        self.bauds.configure(state=state)
        self.find.configure(state="disabled" if usb or self.owner.job else "normal")
    def get(self):return self.port.get(),self.baud.get(),self.usb

class _UIPrinterSet:
    def __init__(self,root,host,logo):
        self.root=root;self.logo=logo;self.job=None
        page,title=_ui_page(host,"프린터 세팅")
        self.page=page;self.title=title
        page.rowconfigure(1,weight=1)
        body=_ui_frame(page);body.grid(row=1,column=0,sticky="nsew")
        body.columnconfigure(0,weight=4,uniform="pset");body.columnconfigure(1,weight=6,uniform="pset");body.rowconfigure(0,weight=1)
        gutter=10 if _UI_SHORT else 14
        left=_ui_card(body,16);left.grid(row=0,column=0,sticky="nsew",padx=(0,gutter//2));left.columnconfigure(1,weight=1)
        _ui_label(left,"프린터",13,True).grid(row=0,column=0,sticky="w",padx=(0,8),pady=2)
        self.device=_ds_tk.StringVar(value=_PS_DEVICES["TS"]["name"])
        self.devices=_ui_combo(left,_ps_menu(),textvariable=self.device,width=16)
        self.last_device=self.device.get()
        self.devices.grid(row=0,column=1,sticky="ew",pady=2)
        self.devices.bind("<<ComboboxSelected>>",lambda e:self.device_changed())
        self.conn=_PSConn(self,left,root,1)
        self.note=_ui_label(left,"",12,False,_DS_NOTE,wraplength=240)
        self.note.grid(row=3,column=0,columnspan=2,sticky="ew",pady=(8,0))
        left.bind("<Configure>",lambda e:self.note.configure(wraplength=max(120,e.width-30)))
        # v14: EU-m30 only — cover and paper status (USB, COM or IP; a driver cannot read the answer)
        self.statbtn=_ui_button(left,"상태 확인 (커버·용지)",self.check_status,"soft",13,padx=6,pady=6)
        self.statbtn.grid(row=4,column=0,columnspan=2,sticky="ew",pady=(8,0))
        # v14: TS400B / TS400W — the Bluetooth or Wi-Fi window (same row as 상태 확인, which is EU-m30 only)
        self.netbtn=_ui_button(left,"",self.open_net,"soft",13,padx=6,pady=6)
        self.netbtn.grid(row=4,column=0,columnspan=2,sticky="ew",pady=(8,0));self.netbtn.grid_remove()
        self.netwin=None
        self.flowlabel=_ui_label(left,"",11,False,_DS_NOTE)
        self.flowlabel.grid(row=5,column=0,columnspan=2,sticky="w",pady=(4,0))
        # v14 (user's request "이아이피로연결 기능은 밖으로빼서 ip무선연결후 설정할수있는기능으로 따로빼줘"): type the IP (the Wi-Fi
        # window fills it in), connect, and every setting on this page goes over the network
        wl=_ui_frame(left);wl.grid(row=6,column=0,columnspan=2,sticky="ew",pady=(10 if _UI_SHORT else 16,0));wl.columnconfigure(0,weight=1)
        _ui_frame(wl,_DS_RULE,height=1).grid(row=0,column=0,columnspan=2,sticky="ew",pady=(0,6 if _UI_SHORT else 10))
        _ui_label(wl,"무선 연결 (IP)",13,True,_DS_ACC).grid(row=1,column=0,columnspan=2,sticky="w",pady=(0,3))
        self.iptext=_ds_tk.StringVar(value="")
        self.ipentry=_ds_ttk.Entry(wl,textvariable=self.iptext,width=14,font=_ui_font(13),style="SS.TEntry")
        self.ipentry.grid(row=2,column=0,sticky="ew");self.ipentry.bind("<Return>",lambda e:self.ip_connect())
        self.ipbtn=_ui_button(wl,"IP로 연결",self.ip_connect,"primary",13,padx=12,pady=5)
        self.ipbtn.grid(row=2,column=1,padx=(6,0))
        self.ipstate=_ui_label(wl,"",12,False,_DS_NOTE,wraplength=240)
        self.ipstate.grid(row=3,column=0,columnspan=2,sticky="ew",pady=(4,0))
        wl.bind("<Configure>",lambda e:self.ipstate.configure(wraplength=max(120,e.width-4)))
        self.conn.port.trace_add("write",lambda *_:self.ip_state());self.ip_state()
        right=_ui_card(body,16);right.grid(row=0,column=1,sticky="nsew",padx=(gutter//2,0))
        right.columnconfigure(0,weight=1);right.rowconfigure(1,weight=1)
        _ui_label(right,"설정",16,True).grid(row=0,column=0,sticky="w")
        # the list scrolls: CPP3000 has more rows than an 800x600 window shows
        holder=_ui_frame(right,_UI_WHITE);holder.grid(row=1,column=0,sticky="nsew",pady=(6,0))
        holder.columnconfigure(0,weight=1);holder.rowconfigure(0,weight=1)
        self.canvas=_ds_tk.Canvas(holder,bg=_UI_WHITE,highlightthickness=0,bd=0,width=300,height=200)
        # v14 (user's request "위아래로 여백을없애고 내용이넘어갈때만나오도록해줘"): no arrow buttons, and the bar
        # shows only while the rows are taller than the box
        self.bar=bar=_ds_ttk.Scrollbar(holder,orient="vertical",command=self.canvas.yview,style="SSBare.Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=bar.set)
        self.canvas.grid(row=0,column=0,sticky="nsew");bar.grid(row=0,column=1,sticky="ns",padx=(4,0));bar.grid_remove()
        self.rows=_ui_frame(self.canvas,_UI_WHITE)
        self.inner=self.canvas.create_window(0,0,window=self.rows,anchor="nw")
        self.rows.bind("<Configure>",lambda e:self.fit_bar())
        self.canvas.bind("<Configure>",lambda e:(self.canvas.itemconfigure(self.inner,width=e.width),self.fit_bar()))
        for w in (self.canvas,self.rows):
            w.bind("<MouseWheel>",self.wheel);w.bind("<Button-4>",self.wheel);w.bind("<Button-5>",self.wheel)
        self.status=_ui_label(page,"프린터를 고르고, 바꿀 설정 옆의 '적용'을 누르세요. 적용 전에 확인창이 나옵니다.",13,False,_DS_NOTE,wraplength=740)
        self.status.grid(row=2,column=0,sticky="ew",pady=(7,0))
        self.status.bind("<Configure>",lambda e:self.status.configure(wraplength=max(150,e.width-5)))
        self.vars={};self.buttons=[]
        self.device_changed()
    def overflow(self):
        return self.rows.winfo_reqheight()>self.canvas.winfo_height()+1
    def fit_bar(self):
        self.canvas.configure(scrollregion=(0,0,1,max(1,self.rows.winfo_reqheight())))
        if self.overflow():
            if not self.bar.winfo_ismapped():self.bar.grid()
        else:
            self.bar.grid_remove();self.canvas.yview_moveto(0)
    def wheel(self,e):
        if not self.overflow():return
        step=-1 if getattr(e,"num",0)==4 or getattr(e,"delta",0)>0 else 1
        self.canvas.yview_scroll(step*2,"units")
    def key(self):return _ps_key(self.device.get())
    def device_changed(self):
        self.last_device=_ps_pick(self.device,getattr(self,"last_device",_PS_DEVICES["TS"]["name"]))
        dev=_PS_DEVICES[self.key()]
        if not _pi_is_usb(self.conn.port.get()):self.conn.baud.set(str(dev["baud"]))
        self.note.configure(text=dev["note"])
        one=None
        if hasattr(self,"statbtn"):
            if self.key()=="EU-m30":
                self.statbtn.grid();self.flowlabel.grid()
                self.flowlabel.configure(text="COM 흐름 제어: "+("XON/XOFF" if _ps_flow(dev)=="xon" else "DTR/DSR"))
            else:
                self.statbtn.grid_remove();self.flowlabel.grid_remove()
            net=dev.get("net")
            # v14: a Wi-Fi / Bluetooth model that is plugged in by USB is picked at once (one USB printer, not already on USB / driver / IP)
            one=self.conn.only_usb() if net else None
            if one and not _pi_is_usb(self.conn.port.get()):
                self.conn.port.set(one);self.conn.last_port=one;self.conn.changed()
            else:one=None
            if net:self.netbtn.configure(text={"bt":"블루투스 설정 (이름·핀코드·BLE)","wifi":"Wi-Fi 설정 (SSID·비밀번호·IP)"}.get(net,"블루투스·Wi-Fi 설정 (옵션 모델)"));self.netbtn.grid()
            else:self.netbtn.grid_remove()
        if hasattr(self,"status"):
            if hasattr(self,"statbtn") and one:self.say("USB로 연결된 프린터를 찾아 포트를 '%s'(으)로 골랐습니다."%one)
            else:self.say("프린터를 고르고, 바꿀 설정 옆의 '적용'을 누르세요. 적용 전에 확인창이 나옵니다.")
        for w in self.rows.winfo_children():w.destroy()
        self.vars={};self.buttons=[];self.wired=[];self.pr_raw=None
        self.rows.columnconfigure(1,weight=1)
        if not dev["items"]:
            _ui_label(self.rows,"이 프린터는 여기서 바꿀 설정이 없습니다.",13,False,_DS_NOTE,bg=_UI_WHITE).grid(row=0,column=0,columnspan=3,sticky="w")
        items=dev["items"]
        if dev.get("dip"):
            group=[it for it in items if "dip" in it or it.get("dipbaud")]
            items=group+[None]+[it for it in items if it not in group]
        if dev.get("whole"):                                   # v14 PR-200: read first, then everything in one frame
            self.pr_count=None
            items=["read"]+list(items)+["whole"]
        for r,it in enumerate(items):
            if it=="read":
                b=_ui_button(self.rows,"현재 설정 읽기",self.pr_read,"soft",13,padx=8,pady=4)
                b.grid(row=r,column=0,columnspan=3,sticky="ew",pady=(0,8));self.buttons.append(b)
                continue
            if it=="whole":
                b=_ui_button(self.rows,"설정 한 번에 저장",self.pr_apply,"primary",13,padx=8,pady=5)
                b.grid(row=r,column=0,columnspan=3,sticky="ew",pady=(10,2));self.buttons.append(b)
                b=_ui_button(self.rows,"설정 초기화 (공장 값)",lambda:self.pr_apply(reset=True),"danger",13,padx=8,pady=4)
                b.grid(row=r+1,column=0,columnspan=3,sticky="ew",pady=(4,2));self.buttons.append(b)
                continue
            if it is None:
                b=_ui_button(self.rows,"딥스위치 설정 한 번에 적용",self.apply_dip,"primary",13,padx=8,pady=5)
                b.grid(row=r,column=0,columnspan=3,sticky="ew",pady=(4,10));self.buttons.append(b)
                continue
            row=[_ui_label(self.rows,it["label"],13,True,bg=_UI_WHITE)]
            row[0].grid(row=r,column=0,sticky="w",padx=(0,8),pady=1 if _UI_SHORT else 2)
            if _ps_wired(it):self.wired.append(row)
            v=_ds_tk.StringVar(value=it["choices"][it.get("default",0)][0]);self.vars[it["key"]]=v
            row.append(_ui_combo(self.rows,[c for c,_ in it["choices"]],textvariable=v,width=12));row[1].grid(row=r,column=1,sticky="ew",pady=2)
            if "dip" in it or it.get("dipbaud") or dev.get("whole"):continue   # CPP3000 DIP rows / PR-200 go out together
            b=_ui_button(self.rows,"적용",lambda it=it:self.apply(it),"soft",13,padx=16,pady=4)
            b.grid(row=r,column=2,padx=(8,0),pady=2);self.buttons.append(b);row.append(b)
        for w in self.rows.winfo_children():
            w.bind("<MouseWheel>",self.wheel,add="+");w.bind("<Button-4>",self.wheel,add="+");w.bind("<Button-5>",self.wheel,add="+")
        self.canvas.yview_moveto(0)
        self.ip_state()
        self.update_buttons()
    def pick(self,it):
        names=[c for c,_ in it["choices"]]
        val=self.vars[it["key"]].get()
        return names.index(val) if val in names else 0
    def update_buttons(self):
        busy=bool(self.job)
        for b in self.buttons:b.configure(state="disabled" if busy else "normal")
        if hasattr(self,"statbtn"):
            port=self.conn.port.get()
            readable=_pi_can_read(port)
            self.statbtn.configure(state="normal" if readable and not busy else "disabled")
        if hasattr(self,"netbtn"):self.netbtn.configure(state="disabled" if busy else "normal")
        if hasattr(self,"ipbtn"):self.ipbtn.configure(state="disabled" if busy else "normal")
        self.devices.configure(state="disabled" if busy else "readonly")
        self.conn.changed()
    def ip_state(self):
        port=self.conn.port.get()
        wired=getattr(self,"wired",[])
        for w in [w for row in wired for w in row]:              # hidden, not rebuilt: the values chosen stay
            if _pi_is_ip(port):w.grid_remove()
            else:w.grid()
        if _pi_is_ip(port):self.ipstate.configure(text="무선 사용 중  "+port[len(_PI_IP_TAG):]+("\n케이블용 설정은 숨겼습니다." if wired else "")+
                                                  "\n끊으려면 위 포트에서 USB나 COM을 고르세요.",fg=_DS_ACC)
        else:self.ipstate.configure(text="연결하면 오른쪽 설정을 케이블 없이 보냅니다.",fg=_DS_NOTE)
    def ip_connect(self):
        text=self.iptext.get().strip()
        host,_,num=text.partition(":")
        try:
            if not text:raise ValueError("프린터 IP를 넣어 주세요. 예: 192.168.0.192")
            if num and not num.isdigit():raise ValueError("포트 번호가 올바르지 않습니다. 예: 192.168.0.192:9100")
            ip,port=_pi_ip_parse(text)
        except ValueError as ex:self.say(str(ex),True);return
        def done(error):
            if error:
                self.say("%s:%d에 연결하지 못했습니다. 프린터 전원과, 이 PC가 프린터와 같은 네트워크인지 확인해 주세요. 포트는 바꾸지 않았습니다."%(ip,port),True);return
            root=self.root;found=list(getattr(root,"found_printers",[]) or [])
            if (ip,port) not in found:found.insert(0,(ip,port))
            root.found_printers=found
            conn=self.conn;conn.refresh();name=_pi_ip_name(ip,port)
            conn.port.set(name);conn.last_port=name;conn.changed();self.update_buttons()
            self.say("%s:%d에 무선으로 연결했습니다. 이제 오른쪽 설정이 무선으로 전송됩니다."%(ip,port))
        self.run("%s:%d에 연결하는 중입니다…"%(ip,port),lambda stop:_ps_ip_check(ip,port),done)
    def say(self,text,bad=False):
        self.status.configure(text=text,fg=_UI_WARN if bad else _DS_NOTE)
        if getattr(self,"netwin",None) is not None:self.netwin.show(text,bad)      # progress and errors belong in the open settings window too
    def run(self,what,fn,done):
        r=self.root
        if getattr(r,"is_testing",False) or self.job or self.logo.job:
            self.say("다른 프린터 작업이 진행 중입니다. 끝난 뒤 다시 눌러 주세요.",True);return
        r.is_testing=True
        self.job=_DSWork(fn);self.update_buttons();self.say(what)
        def check():
            if not self.job.done.is_set():r.after(80,check);return
            job,self.job=self.job,None
            r.is_testing=False;self.update_buttons()
            if job.error:self.say(job.error+"\n포트·속도·케이블과 다른 프로그램이 포트를 쓰는지 확인해 주세요.",True)
            else:done(job.value)
        r.after(60,check)
    def find_baud(self):
        port,baud,usb=self.conn.get()
        def done(b):
            if b:self.conn.baud.set(str(b));self.say("%s에서 프린터가 %d bps로 응답했습니다."%(port,b))
            else:self.say(port+"에서 응답이 없습니다. 포트와 케이블을 확인하거나 속도를 직접 골라 주세요.",True)
        self.run(port+"에서 프린터 속도를 찾는 중입니다…",lambda stop:_lg_find_baud(port,stop),done)
    def confirm(self,title,lines):
        port,baud,usb=self.conn.get()
        where=port if _pi_is_usb(port) else "%s · %s bps"%(port,baud)
        return _ds_mb.askyesno(title,"%s\n%s 프린터 설정을 바꿉니다.\n\n%s\n\n적용할까요?"%(self.device.get(),where,"\n".join(lines)),
                               icon="warning",default="no",parent=self.root)
    def open_net(self):
        net=_PS_DEVICES[self.key()].get("net")
        if not net:return
        if self.netwin is not None:self.netwin.close()
        self.netwin=_SWNetDialog(self,net)
        if net!="bt":self.netwin.free_find(True)               # after netwin is set: its progress shows in that window
    def check_status(self):
        port,baud,usb=self.conn.get()
        if not _pi_can_read(port):
            self.say("드라이버로는 프린터 응답을 읽지 못합니다. 포트에서 USB 프린터나 COM·IP를 골라 주세요.",True);return
        flow=_ps_flow(_PS_DEVICES[self.key()])
        def done(v):
            text=_ps_ep_status_text(*v)
            if text is None:self.say("프린터가 상태에 답하지 않았습니다. 포트·속도·케이블(응답선)을 확인해 주세요.",True)
            else:self.say("EU-m30 상태: "+text,"열림" in text or "없음 ·" in text.replace("오류 없음",""))
        self.run("프린터 상태를 확인하는 중입니다…",lambda stop:_ps_ep_status(port,baud,usb,flow),done)
    def apply(self,it):
        choice,payload=it["choices"][self.pick(it)]
        if it.get("keyed"):                                   # v14: the key code chosen on 로고테스트
            key=self.logo.keycode()
            if key is None:
                self.say("로고테스트의 키 코드가 올바르지 않습니다(글자 두 개).",True);return
            payload=_ps_ep_logo(it["keyed"]=="bottom",_ps_ep_just(choice),key)
            if _ps_ep_just(choice) is not None:choice+=" · 키 코드 "+key.decode("ascii")
        lines=["· %s → %s"%(it["label"],choice)]
        if it.get("baud"):lines.append("· 적용하면 지금 속도로는 연결이 끊깁니다. 새 속도 %s bps로 다시 연결해야 합니다."%choice.split()[0])
        if it.get("usb"):lines.append("· USB 연결 방식이 바뀝니다. USB를 다시 꽂거나 드라이버가 달라질 수 있습니다.")
        if it.get("warn"):lines.append("· "+it["warn"])
        lines.append("· 보내는 명령: "+_ps_hex(payload))
        if not self.confirm(it["label"],lines):return
        port,baud,usb=self.conn.get()
        def done(v):
            msg="%s을(를) %s(으)로 보냈습니다."%(it["label"],choice)
            if it.get("baud") and not _pi_is_usb(port):
                self.conn.baud.set(choice.split()[0]);msg+=" 이제 %s bps로 연결합니다. 안 되면 프린터를 껐다 켠 뒤 '속도 찾기'를 눌러 주세요."%choice.split()[0]
            else:msg+=" 셀프 테스트나 시험 출력으로 바뀌었는지 확인해 주세요."
            if it.get("flowset"):
                _PS_EP_FLOW[0]="xon" if choice.startswith("XON") else "dtr";_ps_flow_save(_PS_EP_FLOW[0])
                self.flowlabel.configure(text="COM 흐름 제어: "+("XON/XOFF" if _PS_EP_FLOW[0]=="xon" else "DTR/DSR"))
                msg+=" 이 프로그램도 이제 %s로 보냅니다."%("XON/XOFF" if _PS_EP_FLOW[0]=="xon" else "DTR/DSR")
            self.say(msg)
        dev=_PS_DEVICES[self.key()]
        self.run("%s 설정을 보내는 중입니다…"%it["label"],
                 lambda stop,flow=_ps_flow(dev):_pi_send(port,baud,payload,usb,dev.get("pause",0.3),flow),done)
    def pr_read(self):
        port,baud,usb=self.conn.get()
        if not _pi_can_read(port):
            self.say("드라이버로는 프린터 응답을 읽지 못합니다. 포트에서 USB 프린터나 COM·IP를 골라 주세요.",True);return
        dev=_PS_DEVICES[self.key()]
        def done(got):
            if len(got)<10:
                self.say("프린터가 설정 값에 답하지 않았습니다. PR-200인지, 포트·속도(기본 9600)를 확인해 주세요.",True);return
            self.pr_count=10 if len(got)==10 else 11;self.pr_raw=bytes(got)
            bad=[]
            for it,val in zip(dev["items"],got):
                names=[c for c,v in it["choices"] if v==val]
                if names:self.vars[it["key"]].set(names[0])
                else:bad.append(it["label"])
            self.say("PR-200 설정 값 %d개를 읽었습니다%s."%(self.pr_count," (하단 여백이 없는 펌웨어)" if self.pr_count==10 else "")+
                     (" 알 수 없는 값: "+", ".join(bad) if bad else ""),bool(bad))
        self.run("PR-200 설정 값을 읽는 중입니다…",lambda stop:_ps_pr_read_wait(port,baud,usb),done)
    def pr_apply(self,reset=False):
        dev=_PS_DEVICES[self.key()]
        count=getattr(self,"pr_count",None) or 11
        wireless=_pi_is_ip(self.conn.port.get())
        if reset:
            values=[6,0,3,0,0,2,0,0,0,0,1]
            lines=["· 모든 설정을 공장 값으로 되돌립니다: 농도 6단계, USB 프린터, 9600 bps, 돈통·멜로디·알람 끄기, 음량 2, 100%, 하단 여백 5mm"]
        else:
            values=[it["choices"][self.pick(it)][1] for it in dev["items"]]
            lines=["· %s → %s"%(it["label"],it["choices"][self.pick(it)][0]) for it in dev["items"][:count]]
            if wireless:                                       # the hidden ones go back exactly as they were read
                if self.pr_raw is None:
                    self.say("무선에서는 먼저 '현재 설정 읽기'를 눌러 주세요. 숨긴 통신 속도·USB 모드를 읽은 값 그대로 보내기 위해서입니다.",True);return
                for k,it in enumerate(dev["items"][:count]):
                    if _ps_wired(it):values[k]=self.pr_raw[k];lines[k]="· %s → 그대로"%it["label"]
        if getattr(self,"pr_count",None) is None:
            lines.append("· 현재 설정을 읽지 않았습니다. 화면에 보이는 값이 모두 저장됩니다.")
        payload=_ps_pr_payload(values,count)
        newbaud={3:"9600",4:"19200",5:"38400",6:"57600",7:"115200"}.get(values[2],"?")
        if not wireless:lines.append("· 통신 속도가 지금과 다르면 지금 속도로는 연결이 끊깁니다(새 속도 %s bps)."%newbaud)
        lines.append("· 보내는 명령: "+_ps_hex(payload))
        if not self.confirm("PR-200 설정 초기화" if reset else "PR-200 설정 저장",lines):return
        port,baud,usb=self.conn.get()
        # read back where the same connection still answers: not a driver, not after a new COM speed or virtual COM mode
        check=_pi_can_read(port) and (_pi_is_usb(port) or newbaud==str(baud)) and not (values[1]==1 and str(port).startswith(_PI_USB_TAG))
        def done(v):
            if not _pi_is_usb(port):self.conn.baud.set(newbaud)
            if v is not None and len(v)>=10:
                bad=[it["label"] for it,a,b in zip(dev["items"],v,values) if a!=b]
                if bad:self.say("보냈지만 프린터에서 바뀌지 않은 값이 있습니다: "+", ".join(bad),True)
                else:
                    self.pr_count=10 if len(v)==10 else 11;self.pr_raw=bytes(v)
                    for it,a in zip(dev["items"],v):
                        for c,x in it["choices"]:
                            if x==a:self.vars[it["key"]].set(c)
                    self.say("PR-200 %s했습니다. 프린터에서 다시 읽어 확인했습니다."%("설정을 초기화" if reset else "설정을 저장"))
                return
            self.say("PR-200 %s을(를) 보냈습니다. 부저가 울리면 반영된 것이고, 셀프 테스트로 확인해 주세요.%s"%("초기화" if reset else "설정","" if wireless else " 통신 속도는 %s bps입니다."%newbaud))
        self.run("PR-200 설정을 보내고 확인하는 중입니다… (약 6초)" if check else "PR-200 설정을 보내는 중입니다…",lambda stop:_ps_pr_save(port,baud,payload,usb,values if check else None),done)
    def apply_dip(self):
        dev=_PS_DEVICES["CPP3000"]
        picks={it["key"]:self.pick(it) for it in dev["items"] if "dip" in it or it.get("dipbaud")}
        payload=_ps_dip_payload(picks)
        lines=["· %s → %s"%(it["label"],it["choices"][picks[it["key"]]][0]) for it in dev["items"] if it["key"] in picks]
        lines.append("· 8개 딥스위치 설정이 한 번에 바뀌고 프린터가 다시 켜집니다(소프트 딥스위치 사용).")
        lines.append("· 통신 속도가 지금과 다르면 지금 속도로는 연결이 끊깁니다.")
        lines.append("· 보내는 명령: "+_ps_hex(payload))
        if not self.confirm("딥스위치 설정",lines):return
        port,baud,usb=self.conn.get()
        newbaud=[it for it in dev["items"] if it.get("dipbaud")][0]
        newbaud=newbaud["choices"][picks[newbaud["key"]]][0]
        def done(v):
            if not _pi_is_usb(port):self.conn.baud.set(newbaud)
            self.say("딥스위치 설정을 보냈습니다. 프린터가 다시 켜진 뒤 셀프 테스트로 확인해 주세요. 통신 속도는 %s bps입니다."%newbaud)
        self.run("딥스위치 설정을 보내는 중입니다…",lambda stop:_pi_send(port,baud,payload,usb,0.5),done)
