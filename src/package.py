"""Build the integrated UI for the previously created, tree-branded tester.
Keeps the printer application, its libraries and the Windows bootloader intact.
No execution of the supplied EXE.
"""
import pathlib, struct, zlib, hashlib, sys, ast
from combine import combined
MAGIC=b"MEI\014\013\012\013\016"
COOKIE=struct.Struct("!8sIIII64s")
TOC=struct.Struct("!IIIIBc")
I=lambda x:struct.pack("<i",x)
def mbytes(b): return b"s"+I(len(b))+b
def mstr(s):
    b=s.encode("utf-8")
    return b"u"+I(len(b))+b
def mtup(*members): return b"("+I(len(members))+b"".join(members)
# Actual opcode and inline-cache layout are verified against the attached 3.14
# bootstraps: RESUME, LOAD_NAME, PUSH_NULL, LOAD_CONST, CALL (three cache words),
# POP_TOP, LOAD_CONST, RETURN_VALUE.
CODE314=bytes.fromhex("80 00 5d 00 21 00 52 00 34 01 00 00 00 00 00 00 1f 00 52 01 23 00")
def script_code(source):
    return (b"c"+I(0)+I(0)+I(0)+I(3)+I(0)
            +mbytes(CODE314)+mtup(mstr(source),b"N")+mtup(mstr("exec"))
            +mtup()+mbytes(b"")+mstr("sinsin_touch_bootstrap.py")+mstr("<module>")+mstr("<module>")
            +I(1)+mbytes(b"")+mbytes(b""))
def parse(data):
    cookie_pos=data.rfind(MAGIC)
    assert cookie_pos+COOKIE.size==len(data)
    magic,package_len,tocpos,toclen,pyvers,pylib=COOKIE.unpack_from(data,cookie_pos)
    start=len(data)-package_len
    assert start>=0 and start+tocpos+toclen==cookie_pos
    entries=[]; pos=start+tocpos
    while pos<cookie_pos:
        length,offset,clen,ulen,flag,typ=TOC.unpack_from(data,pos)
        assert length>=TOC.size
        name=data[pos+TOC.size:pos+length].split(b"\0",1)[0].decode("utf-8")
        packed=data[start+offset:start+offset+clen]
        assert len(packed)==clen
        raw=zlib.decompress(packed) if flag else packed
        assert len(raw)==ulen
        entries.append((name,typ,offset,clen,ulen,flag,packed,raw,data[pos:pos+length]))
        pos+=length
    assert pos==cookie_pos
    return start,tocpos,pyvers,pylib,entries
PREVIOUS="b5754ce03b56bbc5e66396f2d340b9ced1d9751cfc08e34fc7b628f15b4853dd"
EARLY="b1c44623b976fc751b2803ae6b3d3a4c9920eba3c7806b878ca51e0fb887862f"
PREV2="2003980929ddc40b4de87ed104a5722e9806211fed0ba2ca3cf29383a175d6d5"
RELEASE="f7c149ed1268e72747423441182a1ab755be676cb3db79a792ba72d981ccba68"
# v2 (2026-12-18): disk tab summary bar, safety colors, file types, 800x600 window.
V2="1a4a0327ff31aa80c7bd76eb04dd853778aa7b0a358d1b12a052d37fab45bfdb"
# v3 (2026-12-18): Device Manager button opens devmgmt.msc through ShellExecute (UAC prompt).
V3="4d5ee4c6754f3624504beee957ab3d5d030e62b2b86b901a3575b0d4245bd9f0"
# v4 (2026-12-18): 장비확인 tab, built from the V3 exe.
V4="5b0eeb7b9d6031a097579757dd26b5f32a99a29e3c9816fd8a775cbb049cb3e1"
# v5 (2026-12-18): measured J100 / J200 unit (확인) and every 200/250 series model tab, built from the V4 exe.
V5="20843a97739c8fe99d93db3d9fcd895232547be9a56c010c71eed6c9d564bdf3"
# v6 (2026-12-18): measured unit named J100 (user confirmed), every ARC POS and 200B·250B model tab, built from the V5 exe.
V6="49a7ab83169b0d37241aa36f3d180a94cb1b1a7b5c636b67b8ba91e14079eeae"
# v7 (2026-12-18): GitHub updates (program from releases, equipment data from data/devices.json), built from the V6 exe.
V7="44b4609e21c0150d5fcc3967071df2ff8cdc706e5d76664b0dd2ed5d33b54d6a"
# v8 (2026-12-18): one 32-bit exe for every PC, built by tools/build_x86.py from the 64-bit v7 exe.
V8="36383698d37265962ca8d8d617cfc09f8f8af48833fba2f6f170bc9a47bae382"
V9="501e1f53cb187da4593be4a07e75109c5860d78db2bf89e2cef185f14e2509bb"
V10="dc8cb9461e79cd3cc9fab42c12948ec3302ea45578f770a81a43ab7d06fe0568"  # v10: USB 체크 (32-bit, all PCs)
V11="e046a5465837dfa7648ee44452fba5ce7e9c230d21b76063391aa7017cb25bbf"  # v11 final: 로고테스트(프린터 선택), 프린터 세팅, USB 직접, PC 이름, SPP-300 메모리 스위치 (32-bit, all PCs)
V12="31e3d3c0d4b5bb6a08da34654dc5e2804611e41342caf6d886714cbea2fa1b66"  # v12 final: CPP3000 딥스위치 켜기 값 77로 고침 (32-bit, all PCs)
V13="f05bbbe49d1ec2f7a6a39f585cd4cf364dcf7c635168d0b6972f4468f3379d9b"  # v13 test build: 프린터 드라이버(RAW) + EPSON EU-m30 로고(NV 그래픽)·세팅, 장비 데이터 v13 (32-bit, all PCs)
V14="e69970109950ec232205b09eb1d74f59e479aa099b5b728c399321ed720b0b13"  # v14 test build: EU-m30 자동 로고 (FS ( E), 프린터 목록 일반·키오스크, IP 프린터 찾기 9100·5000·15000 (32-bit, all PCs), EU-m30 상태·핸드셰이크·키 코드, COM 10번째 칸 포트 지정, CPP3000 설정 앞 ESC @, 포트 목록 활성 COM·드라이버 묶음, 세팅 스크롤바 넘칠 때만, 장비 목록 더블클릭 자세히·출처 사용자 말 숨김, 포트 지정 두 칸(COM9 자리)·속도 상자·드라이버 이름·출력 테스트, 세우 TS400B 블루투스·TS400W Wi-Fi 설정, BST PR-200 설정, PR-200 블루투스·Wi-Fi, USB 바로 고르기, TS400W 이 IP로 연결
BASE_NAME="신신엠앤씨_프린터_터치패널테스트_나무로고.exe"
NAME="신신엠엔씨-테스트.exe"

def checksum(data):
    # Recalculate the PE optional-header checksum after replacing our extension.
    offset=struct.unpack_from("<I",data,60)[0]+24+64
    padded=data[:offset]+bytes(4)+data[offset+4:]+bytes(len(data)%2)
    if sys.byteorder=="little":
        n=sum(memoryview(padded).cast("H"))
    else:
        n=sum(v[0] for v in struct.iter_unpack("<H",padded))
    while n>>16:n=(n&65535)+(n>>16)
    return offset,n+len(data)

def verify(data):
    start,tocpos,pyvers,pylib,entries=parse(data)
    assert pyvers==314
    addons=[r for r in entries if r[0]=="sinsin_touch_bootstrap"]
    assert len(addons)==1
    code=addons[0][7]
    assert CODE314 in code
    expected=combined()
    # Read the constant using the bootstrap's fixed marshal layout, not executable code.
    offset=1+5*4+5+len(CODE314)+5
    assert code[offset:offset+1]==b"u"
    length=struct.unpack_from("<i",code,offset+1)[0]
    wrapper=code[offset+5:offset+5+length].decode("utf-8")
    assert script_code(wrapper)==code
    tree=ast.parse(wrapper)
    body=tree.body[0].body[0].value.args[0].value
    assert body==expected
    compile(body,"sinsin_app.py","exec")
    return body

def build(original,output):
    if not __debug__: raise RuntimeError("Use a standard python interpreter without -O.")
    if original.resolve()==output.resolve() or output.exists() and original.samefile(output):
        raise ValueError("원본과 다른 출력 경로가 필요합니다.")
    old=original.read_bytes()
    if hashlib.sha256(old).hexdigest() not in (PREVIOUS,EARLY,PREV2,RELEASE,V2,V3,V4,V5,V6,V7,V8,V9,V10,V11,V12,V13,V14):
        raise ValueError("이 배포본의 통합 EXE 또는 기존 나무 로고 버전의 실행 파일을 지정해 주세요.")
    start,tocpos,pyvers,pylib,entries=parse(old)
    prior=[r for r in entries if r[0]=="sinsin_touch_bootstrap"]
    assert len(prior)==1 and prior[0][2]+prior[0][3]==tocpos
    tocpos=prior[0][2]
    entries=[r for r in entries if r[0]!="sinsin_touch_bootstrap"]
    assert max(r[2]+r[3] for r in entries)==tocpos
    assert pyvers==314 and pylib.startswith(b"python314")
    base=next(r for r in entries if r[0]=="pyiboot01_bootstrap")
    main=next(r for r in entries if r[0]=="com_printer_tester")
    # Cross-check the actual interpreter instruction sequence against shipped bytecode.
    assert bytes.fromhex("5d 00 21 00 34 00 00 00 00 00 00 00 1f 00") in base[7]
    assert bytes.fromhex("52 01 23 00") in base[7]
    assert bytes.fromhex("5d 0d 21 00 5e 01 5e 0b 34 02 00 00 00 00 00 00") in main[7]
    assert bytes.fromhex("80 00 5e 00 52 01") in main[7]
    # If any extension import or setup fails, allow the original printer tester to run.
    addon=combined()
    wrapper="try:\n    exec("+repr(addon)+", globals())\nexcept Exception as _sinsin_touch_error:\n    try:\n        import ctypes as _sinsin_ct\n        _sinsin_ct.windll.user32.MessageBoxW(None, '통합 화면을 불러오지 못했습니다. 기존 프린터 기능은 계속 사용할 수 있습니다.\\n'+str(_sinsin_touch_error), '신신엠엔씨-테스트', 0x30)\n    except Exception:\n        pass\n"
    compile(wrapper,"sinsin_touch_bootstrap.py","exec")
    raw=script_code(wrapper)
    assert len(raw)>len(wrapper)
    # Do not inspect co_code via a different Python interpreter: it deoptimizes opcodes
    # using its own opcode map. The raw byte string is the exact 3.14 instruction stream.
    packed=zlib.compress(raw,9)
    name=b"sinsin_touch_bootstrap\0"
    entry_len=(TOC.size+len(name)+15)&~15
    new_entry=TOC.pack(entry_len,tocpos,len(packed),len(raw),1,b"s")+name+b"\0"*(entry_len-TOC.size-len(name))
    toc=b"".join((new_entry if r[0]=="com_printer_tester" else b"")+r[-1] for r in entries)
    new_tocpos=tocpos+len(packed)
    package_len=new_tocpos+len(toc)+COOKIE.size
    new=old[:start+tocpos]+packed+toc+COOKIE.pack(MAGIC,package_len,new_tocpos,len(toc),pyvers,pylib)
    offset,check=checksum(new)
    new=new[:offset]+struct.pack("<I",check)+new[offset+4:]
    verify(new)
    # Verify bootloader and original compressed contents, order and metadata unchanged.
    ns,nt,nv,nlib,new_entries=parse(new)
    assert ns==start and nv==pyvers and nlib==pylib
    assert new[:offset]==old[:offset] and new[offset+4:ns]==old[offset+4:start]
    filtered=[r for r in new_entries if r[0]!="sinsin_touch_bootstrap"]
    assert entries==filtered
    assert next(i for i,r in enumerate(new_entries) if r[0]=="sinsin_touch_bootstrap")+1==next(i for i,r in enumerate(new_entries) if r[0]=="com_printer_tester")
    assert next(r for r in new_entries if r[0]=="sinsin_touch_bootstrap")[7]==raw
    output.write_bytes(new)
    assert output.read_bytes()==new
    print("Original entry count:",len(entries),"retained:",len(filtered))
    print("Original printer bytecode SHA256:",hashlib.sha256(main[7]).hexdigest())
    print("Output bytes:",len(new),"SHA256:",hashlib.sha256(new).hexdigest())
if __name__=="__main__":
    here=pathlib.Path(__file__).resolve().parent.parent
    original=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else (here/NAME if (here/NAME).is_file() else here/BASE_NAME)
    output=pathlib.Path(sys.argv[2]) if len(sys.argv)>2 else here/"output"/NAME
    output.parent.mkdir(parents=True,exist_ok=True)
    build(original,output)
