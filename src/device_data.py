# v4: equipment table for the 장비확인 tab.
# v7: the rows now live in data/devices.json (one object per model). combine.py puts that file into the exe as
#     _DI_BUILTIN_JSON, and updater.py can swap in a newer copy from the GitHub repo at run time (data only, never code).
#     Field meanings below are the same as before; in JSON, tuples are lists and omitted fields take the defaults of _di_m.
#   codes   model names as written by the maker. Matched in SMBIOS (본체 정보), printer names and USB names.
#           Codes shorter than 4 letters/digits, or with no digit, only count when the maker's brand is in the same text.
#   cpu     words that must appear in the Windows CPU name (예: "N97" in "Intel(R) N97").
#   res     screen resolutions as (long side, short side); portrait and landscape count the same.
#   touch   touch IC names, same spelling as _TP_KNOWN in touch_addon ("SiS", "ACDC", "EETI (eGalax)", "ILITEK").
#   com     number of serial ports on the spec sheet.
#   smbios  exact values measured on a real unit, 예: ("SystemProductName", "E250").  Empty = not measured yet.
#           All pairs must match, and cpu/res/touch (when given) must agree too, before the row counts as 확인.
#           Generic boards (예: "O.E.M" / "EIBD-SGA") are sold to many makers, so a board name alone is never enough.
#   bios    measured BIOS values shown as extra evidence only (a BIOS update changes them, so they are not required).
#   verdict one line added to the reasons when the row is confirmed (예: which model of a family it most likely is).
#   usb     (VID, PID) pairs from a real source. PID "" means any device of that VID.
# Values are only filled in where the maker's page, driver list or a public USB ID list states them.
# Sources: imupos.com/kr product pages, lineup, driver list pages 1-8 (2026-12-18);
#          v5: every model tab of the 200series and 250series spec sections, read in a browser (2026-12-18);
#          v6: every model tab of the arcpos and 250b (200B·250B) spec sections, and the 250series tabs re-checked (2026-12-18);
#          bixolonmall.com pos/kiosk/table/peripherals, kr.bixolon.com product lists (2026-12-18);
#          usb.ids (linux-usb.org list, hwdata 2024.03.18) for vendor IDs.


import json as _di_json

_DI_DATA_FORMAT=1          # data/devices.json "format" this program understands
_DI_DATA_MAX=2_000_000     # bytes; anything larger is refused
_DI_STR_FIELDS=("maker","name","kind","os","cpu_label","screen","printer","source","note","verdict")
_DI_LIST_FIELDS=("codes","cpu","touch")
_DI_PAIR_FIELDS={"res":int,"smbios":str,"bios":str,"usb":str}

def _di_m(maker,name,kind,**kw):
    row=dict(maker=maker,name=name,kind=kind,codes=(),os="Windows",cpu=(),cpu_label="",screen="",res=(),
             touch=(),com=0,printer="",smbios=(),bios=(),usb=(),source="",note="",verdict="")
    row.update(kw)
    return row

class _DIDataError(ValueError):
    pass

def _di_text(value,where,limit=2000):
    if not isinstance(value,str) or len(value)>limit:
        raise _DIDataError(where+": 글자(최대 %d자)여야 합니다."%limit)
    return value

def _di_row(obj,i):
    where="models[%d]"%i
    if not isinstance(obj,dict):raise _DIDataError(where+": { } 묶음이어야 합니다.")
    for k in ("maker","name","kind"):
        if not isinstance(obj.get(k),str) or not obj[k].strip():
            raise _DIDataError(where+": \"%s\" 값이 필요합니다."%k)
    row=_di_m(obj["maker"],obj["name"],obj["kind"])
    where+=" ("+obj["name"][:40]+")"
    for k,v in obj.items():
        if k in _DI_STR_FIELDS:row[k]=_di_text(v,where+"."+k)
        elif k in _DI_LIST_FIELDS:
            if not isinstance(v,list) or len(v)>50:raise _DIDataError(where+"."+k+": [ ] 목록이어야 합니다.")
            row[k]=tuple(_di_text(x,where+"."+k,200) for x in v)
        elif k in _DI_PAIR_FIELDS:
            kind=_DI_PAIR_FIELDS[k]
            if not isinstance(v,list) or len(v)>50:raise _DIDataError(where+"."+k+": [[값, 값], …] 목록이어야 합니다.")
            pairs=[]
            for p in v:
                if not isinstance(p,list) or len(p)!=2:raise _DIDataError(where+"."+k+": 두 값씩 묶어야 합니다.")
                if kind is int:
                    if not all(type(x) is int and 0<x<=20000 for x in p):raise _DIDataError(where+"."+k+": 해상도는 숫자 두 개입니다.")
                else:
                    for x in p:_di_text(x,where+"."+k,200)
                pairs.append(tuple(p))
            row[k]=tuple(pairs)
        elif k=="com":
            if type(v) is not int or not 0<=v<=64:raise _DIDataError(where+".com: 0~64 숫자여야 합니다.")
            row[k]=v
        # Unknown keys are ignored so a newer file can carry extra fields for later versions.
    return row

def _di_parse_doc(raw,app_version=None):
    """raw: bytes or str of data/devices.json. Returns a dict or raises _DIDataError. Never executes anything."""
    if isinstance(raw,(bytes,bytearray)):
        if len(raw)>_DI_DATA_MAX:raise _DIDataError("파일이 너무 큽니다.")
        try:raw=bytes(raw).decode("utf-8-sig")
        except UnicodeDecodeError:raise _DIDataError("UTF-8 글자가 아닙니다.")
    if len(raw)>_DI_DATA_MAX:raise _DIDataError("파일이 너무 큽니다.")
    try:doc=_di_json.loads(raw)
    except ValueError as exc:raise _DIDataError("JSON 형식 오류: "+str(exc))
    if not isinstance(doc,dict):raise _DIDataError("맨 바깥이 { } 묶음이어야 합니다.")
    if doc.get("format")!=_DI_DATA_FORMAT:raise _DIDataError("format 값이 %d이 아닙니다."%_DI_DATA_FORMAT)
    ver=doc.get("data_version")
    if type(ver) is not int or ver<1:raise _DIDataError("data_version은 1 이상의 숫자여야 합니다.")
    need=doc.get("min_app",0)
    if type(need) is not int:raise _DIDataError("min_app은 숫자여야 합니다.")
    if app_version is not None and need>app_version:
        raise _DIDataError("프로그램 v%d 이상이 필요한 데이터입니다."%need)
    brands=doc.get("brands",{})
    if not isinstance(brands,dict):raise _DIDataError("brands는 { } 묶음이어야 합니다.")
    brand={}
    for k,v in brands.items():
        if not isinstance(v,list) or not v:raise _DIDataError("brands."+k+": [ ] 목록이어야 합니다.")
        brand[_di_text(k,"brands",100)]=tuple(_di_text(x,"brands."+k,100) for x in v)
    models=doc.get("models")
    if not isinstance(models,list) or not models or len(models)>5000:raise _DIDataError("models 목록이 비어 있거나 너무 깁니다.")
    rows=[_di_row(m,i) for i,m in enumerate(models)]
    updated=doc.get("updated","")
    return dict(version=ver,min_app=need,updated=updated if isinstance(updated,str) else "",brands=brand,models=rows)

def _di_use(parsed,source):
    """Switch the live table in place (device_id and device_tab read these same objects)."""
    global _DI_DATA_VERSION,_DI_DATA_SOURCE,_DI_DATA_UPDATED
    _DI_MODELS[:]=parsed["models"]
    _DI_BRAND.clear()
    _DI_BRAND.update(parsed["brands"])
    _DI_DATA_VERSION=parsed["version"]
    _DI_DATA_UPDATED=parsed["updated"]
    _DI_DATA_SOURCE=source

_DI_MODELS=[]
_DI_BRAND={}
_DI_DATA_VERSION=0
_DI_DATA_UPDATED=""
_DI_DATA_SOURCE=""
_DI_BUILTIN=_di_parse_doc(_DI_BUILTIN_JSON)
_di_use(_DI_BUILTIN,"내장")
