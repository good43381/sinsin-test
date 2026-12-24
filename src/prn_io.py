# v11: printer connections for 로고테스트 and 프린터 세팅: a COM port (pyserial) or a USB printer written directly
# (the USB printer class interface, the way the vendor setting tools do it when the printer is in 'USB printer' mode).
import ctypes as _pi_ct
import time as _pi_time

_PI_COMS=tuple("COM%d"%n for n in range(1,11))
_PI_USBPRINT=b"\xad\x8f\xd7\x28\x12\x5a\xd1\x11\xae\x5b\x00\x00\xf8\x79\xe1\x5c"   # GUID_DEVINTERFACE_USBPRINT {28d78fad-5a12-11d1-ae5b-0000f879e15c}
_PI_USB_TAG="USB: "

def _pi_is_usb(name):
    return str(name).startswith(_PI_USB_TAG)

class _PIUSB:
    """WriteFile to \\\\?\\usb#vid_...#{28d78fad-...}. Reading status is not used over USB."""
    def __init__(self,path):
        k32=_pi_ct.WinDLL("kernel32",use_last_error=True)
        k32.CreateFileW.restype=_pi_ct.c_void_p
        k32.CreateFileW.argtypes=[_pi_ct.c_wchar_p,_pi_ct.c_uint32,_pi_ct.c_uint32,_pi_ct.c_void_p,_pi_ct.c_uint32,_pi_ct.c_uint32,_pi_ct.c_void_p]
        k32.WriteFile.argtypes=[_pi_ct.c_void_p,_pi_ct.c_char_p,_pi_ct.c_uint32,_pi_ct.POINTER(_pi_ct.c_uint32),_pi_ct.c_void_p]
        k32.CloseHandle.argtypes=[_pi_ct.c_void_p]
        self.k32=k32
        h=k32.CreateFileW(path,0xC0000000,3,None,3,0,None)          # read|write, share read|write, OPEN_EXISTING
        if not h or h==_pi_ct.c_void_p(-1).value:
            err=_pi_ct.get_last_error()
            raise OSError("USB 프린터를 열지 못했습니다 (오류 %d). 다른 프로그램이 쓰고 있거나 연결이 바뀌었을 수 있습니다."%err)
        self.h=h
    def __enter__(self):return self
    def __exit__(self,*a):self.close();return False
    def close(self):
        if self.h:self.k32.CloseHandle(self.h);self.h=None
    def reset_input_buffer(self):pass
    def reset_output_buffer(self):pass
    def flush(self):pass
    def read(self,n):return b""
    def write(self,data):
        data=bytes(data);done=0
        while done<len(data):
            part=data[done:done+4096];n=_pi_ct.c_uint32(0)
            if not self.k32.WriteFile(self.h,part,len(part),_pi_ct.byref(n),None) or n.value==0:
                raise OSError("USB 프린터로 보내지 못했습니다 (오류 %d)."%_pi_ct.get_last_error())
            done+=n.value
        return done

def _pi_usb_list():
    """[(label, path)] of USB printer interfaces present now. Windows only; empty elsewhere."""
    try:
        sa=_pi_ct.WinDLL("setupapi",use_last_error=True)
    except Exception:
        return []
    ct=_pi_ct
    ptr=ct.sizeof(ct.c_void_p)
    class IFD(ct.Structure):
        _fields_=[("cbSize",ct.c_uint32),("guid",ct.c_byte*16),("flags",ct.c_uint32),("res",ct.c_size_t)]
    class DID(ct.Structure):
        _fields_=[("cbSize",ct.c_uint32),("guid",ct.c_byte*16),("inst",ct.c_uint32),("res",ct.c_size_t)]
    sa.SetupDiGetClassDevsW.restype=ct.c_void_p
    sa.SetupDiGetClassDevsW.argtypes=[ct.c_char_p,ct.c_wchar_p,ct.c_void_p,ct.c_uint32]
    sa.SetupDiEnumDeviceInterfaces.argtypes=[ct.c_void_p,ct.c_void_p,ct.c_char_p,ct.c_uint32,ct.POINTER(IFD)]
    sa.SetupDiGetDeviceInterfaceDetailW.argtypes=[ct.c_void_p,ct.POINTER(IFD),ct.c_void_p,ct.c_uint32,ct.POINTER(ct.c_uint32),ct.POINTER(DID)]
    sa.SetupDiGetDeviceRegistryPropertyW.argtypes=[ct.c_void_p,ct.POINTER(DID),ct.c_uint32,ct.c_void_p,ct.c_void_p,ct.c_uint32,ct.c_void_p]
    sa.SetupDiDestroyDeviceInfoList.argtypes=[ct.c_void_p]
    h=sa.SetupDiGetClassDevsW(_PI_USBPRINT,None,None,0x12)        # DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
    if not h or h==ct.c_void_p(-1).value:return []
    out=[]
    try:
        i=0
        while i<64:
            ifd=IFD();ifd.cbSize=ct.sizeof(IFD)
            if not sa.SetupDiEnumDeviceInterfaces(h,None,_PI_USBPRINT,i,ct.byref(ifd)):break
            i+=1
            need=ct.c_uint32(0);did=DID();did.cbSize=ct.sizeof(DID)
            sa.SetupDiGetDeviceInterfaceDetailW(h,ct.byref(ifd),None,0,ct.byref(need),None)
            if need.value<8:continue
            buf=ct.create_string_buffer(need.value+8)
            ct.c_uint32.from_buffer(buf).value=8 if ptr==8 else 6        # SP_DEVICE_INTERFACE_DETAIL_DATA_W cbSize
            if not sa.SetupDiGetDeviceInterfaceDetailW(h,ct.byref(ifd),buf,need.value,None,ct.byref(did)):continue
            path=ct.wstring_at(ct.addressof(buf)+4)
            name=""
            for prop in (12,0):                                       # SPDRP_FRIENDLYNAME, SPDRP_DEVICEDESC
                nb=ct.create_unicode_buffer(256)
                if sa.SetupDiGetDeviceRegistryPropertyW(h,ct.byref(did),prop,None,nb,ct.sizeof(nb),None) and nb.value:
                    name=nb.value;break
            vid=pid=""
            low=path.lower()
            if "vid_" in low:vid=low.split("vid_",1)[1][:4].upper()
            if "pid_" in low:pid=low.split("pid_",1)[1][:4].upper()
            label=(name or "USB 프린터")+(" (%s:%s)"%(vid,pid) if vid else "")
            out.append((label,path))
    finally:
        sa.SetupDiDestroyDeviceInfoList(h)
    # same names get a number so each entry stays unique
    seen={};res=[]
    for label,path in out:
        seen[label]=seen.get(label,0)+1
        res.append((label if seen[label]==1 else "%s #%d"%(label,seen[label]),path))
    return res

def _pi_open(port,baud,size=0,usb=None):
    """port is COM1..COM10 or a 'USB: name' entry; usb maps those names to device paths."""
    if _pi_is_usb(port):
        path=(usb or {}).get(port)
        if not path:raise ValueError("USB 프린터를 다시 찾아 주세요 (포트 목록 새로고침).")
        return _PIUSB(path)
    if port not in _PI_COMS:raise ValueError("지원하지 않는 포트입니다.")
    import serial as wire
    return wire.Serial(port=port,baudrate=int(baud),bytesize=wire.EIGHTBITS,parity=wire.PARITY_NONE,
                       stopbits=wire.STOPBITS_ONE,timeout=0.4,write_timeout=size*10/int(baud)+3)

def _pi_send(port,baud,payload,usb=None,pause=0.0):
    """Send one or more commands (a list sends each, with a short pause between)."""
    parts=payload if isinstance(payload,(list,tuple)) else [payload]
    with _pi_open(port,baud,sum(len(p) for p in parts),usb) as dev:
        dev.reset_output_buffer()
        for k,p in enumerate(parts):
            if k and pause:_pi_time.sleep(pause)
            if dev.write(p)!=len(p):raise OSError("일부 데이터만 전송되었습니다.")
            dev.flush()
    return "sent"
