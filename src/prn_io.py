# v11: printer connections for 로고테스트 and 프린터 세팅: a COM port (pyserial) or a USB printer written directly
# (the USB printer class interface, the way the vendor setting tools do it when the printer is in 'USB printer' mode).
import ctypes as _pi_ct
import time as _pi_time

_PI_COMS=tuple("COM%d"%n for n in range(1,11))
_PI_USBPRINT=b"\xad\x8f\xd7\x28\x12\x5a\xd1\x11\xae\x5b\x00\x00\xf8\x79\xe1\x5c"   # GUID_DEVINTERFACE_USBPRINT {28d78fad-5a12-11d1-ae5b-0000f879e15c}
_PI_USB_TAG="USB: "
_PI_DRV_TAG="드라이버: "        # v13 (user's request): an installed Windows printer, sent as a RAW print job
_PI_DRV_SKIP=("fax","pdf","xps","onenote","팩스")
_PI_IP_TAG="IP: "               # v14 (user's request): a network printer, 'IP: 192.168.0.50:9100' (raw TCP, as the IP test does)

def _pi_is_com(name):
    """v14: any COM port Windows can have (COM1..COM256), not only the ten on the printer tab."""
    s=str(name)
    return s[:3]=="COM" and s[3:].isdigit() and 1<=int(s[3:])<=256

def _pi_serialcomm():
    return _di_reg_values(r"HARDWARE\DEVICEMAP\SERIALCOMM")

def _pi_active_coms(read=None):
    """v14 (user's request): the COM ports this PC has right now, in number order (the registry SERIALCOMM list,
    the list Device Manager's ports come from). None when it cannot be read, so callers fall back to COM1..COM10."""
    try:vals=(read or _pi_serialcomm)()
    except Exception:return None
    if vals is None:return None
    names={str(v).strip().upper() for v in dict(vals).values()}
    return sorted((n for n in names if _pi_is_com(n)),key=lambda n:int(n[3:]))

def _pi_is_ip(name):
    return str(name).startswith(_PI_IP_TAG)

def _pi_ip_parse(name):
    """'IP: a.b.c.d:port' -> (ip, port); ValueError when it is not one."""
    text=str(name)[len(_PI_IP_TAG):].strip() if _pi_is_ip(name) else str(name).strip()
    host,_,port=text.partition(":")
    parts=host.split(".")
    if len(parts)!=4 or not all(p.isdigit() and 0<=int(p)<=255 for p in parts):raise ValueError("IP 주소가 올바르지 않습니다.")
    port=int(port) if port.isdigit() else 9100
    if not 1<=port<=65535:raise ValueError("포트 번호가 올바르지 않습니다.")
    return ".".join(str(int(p)) for p in parts),port

def _pi_ip_name(ip,port=9100):
    return "%s%s:%d"%(_PI_IP_TAG,ip,port)

class _PIIP:
    """Raw TCP to a network printer. Status is not read (like USB and drivers)."""
    def __init__(self,ip,port,timeout=5):
        import socket
        try:self.s=socket.create_connection((ip,port),timeout=timeout)
        except OSError as exc:
            raise OSError("%s:%d 프린터에 연결하지 못했습니다. IP·포트와 프린터 전원·랜선을 확인해 주세요. (%s)"%(ip,port,exc))
        self.s.settimeout(30)
    def __enter__(self):return self
    def __exit__(self,*a):self.close();return False
    def close(self):
        if self.s:
            try:self.s.close()
            except OSError:pass
            self.s=None
    def reset_input_buffer(self):pass
    def reset_output_buffer(self):pass
    def flush(self):pass
    def read(self,n):
        """v14: a network printer answers status requests over the same connection."""
        import socket
        self.s.settimeout(1.5)
        try:return self.s.recv(n)
        except (socket.timeout,OSError):return b""
        finally:self.s.settimeout(30)
    def write(self,data):
        data=bytes(data)
        self.s.sendall(data)
        return len(data)

def _pi_is_drv(name):
    return str(name).startswith(_PI_DRV_TAG)

def _pi_is_usb(name):
    """True for every connection without a COM speed: a USB printer, a printer driver or (v14) an IP printer."""
    return str(name).startswith(_PI_USB_TAG) or _pi_is_drv(name) or _pi_is_ip(name)

class _PIDriver:
    """One RAW job through the Windows spooler (OpenPrinter, StartDocPrinter 'RAW', WritePrinter).
    The driver's own port (COM, USB, LAN) carries the bytes unchanged; status cannot be read."""
    def __init__(self,printer,doc="신신엠엔씨-테스트"):
        ws=_pi_ct.WinDLL("winspool.drv",use_last_error=True)
        ct=_pi_ct
        class DOC(ct.Structure):
            _fields_=[("name",ct.c_wchar_p),("out",ct.c_wchar_p),("dtype",ct.c_wchar_p)]
        ws.OpenPrinterW.argtypes=[ct.c_wchar_p,ct.POINTER(ct.c_void_p),ct.c_void_p]
        ws.StartDocPrinterW.argtypes=[ct.c_void_p,ct.c_uint32,ct.POINTER(DOC)]
        ws.StartPagePrinter.argtypes=[ct.c_void_p]
        ws.WritePrinter.argtypes=[ct.c_void_p,ct.c_char_p,ct.c_uint32,ct.POINTER(ct.c_uint32)]
        for f in (ws.EndPagePrinter,ws.EndDocPrinter,ws.ClosePrinter):f.argtypes=[ct.c_void_p]
        self.ws=ws;self.h=None;self.doc=False
        h=ct.c_void_p()
        if not ws.OpenPrinterW(printer,ct.byref(h),None) or not h.value:
            raise OSError("프린터 '%s'를 열지 못했습니다 (오류 %d). 프린터 이름이나 스풀러 상태를 확인해 주세요."%(printer,ct.get_last_error()))
        self.h=h.value
        info=DOC(doc,None,"RAW")
        if not ws.StartDocPrinterW(self.h,1,ct.byref(info)):
            err=ct.get_last_error();self.close()
            if err==1804:raise OSError("이 드라이버는 RAW 데이터를 받지 않습니다 (오류 1804). 제조사 드라이버나 'Generic / Text Only' 드라이버를 써 주세요.")
            raise OSError("인쇄 작업을 시작하지 못했습니다 (오류 %d)."%err)
        self.doc=True
        ws.StartPagePrinter(self.h)
    def __enter__(self):return self
    def __exit__(self,*a):self.close();return False
    def close(self):
        if self.h:
            if self.doc:
                self.ws.EndPagePrinter(self.h);self.ws.EndDocPrinter(self.h);self.doc=False
            self.ws.ClosePrinter(self.h);self.h=None
    def reset_input_buffer(self):pass
    def reset_output_buffer(self):pass
    def flush(self):pass
    def read(self,n):return b""
    def write(self,data):
        data=bytes(data);done=0
        while done<len(data):
            part=data[done:done+4096];n=_pi_ct.c_uint32(0)
            if not self.ws.WritePrinter(self.h,part,len(part),_pi_ct.byref(n)) or n.value==0:
                raise OSError("프린터 드라이버로 보내지 못했습니다 (오류 %d)."%_pi_ct.get_last_error())
            done+=n.value
        return done

def _pi_drv_names(enum=None):
    """Installed printers (local and connected), without fax / PDF / XPS / OneNote. Windows only; [] elsewhere."""
    if enum is None:
        try:enum=_pi_drv_enum
        except NameError:return []
    try:names=enum()
    except Exception:return []
    out=[]
    for n in names:
        if n and not any(k in n.lower() for k in _PI_DRV_SKIP) and n not in out:out.append(n)
    return out

def _pi_drv_enum():
    ct=_pi_ct
    try:ws=ct.WinDLL("winspool.drv",use_last_error=True)
    except Exception:return []
    class PI4(ct.Structure):
        _fields_=[("name",ct.c_wchar_p),("server",ct.c_wchar_p),("attr",ct.c_uint32)]
    ws.EnumPrintersW.argtypes=[ct.c_uint32,ct.c_wchar_p,ct.c_uint32,ct.c_void_p,ct.c_uint32,ct.POINTER(ct.c_uint32),ct.POINTER(ct.c_uint32)]
    need=ct.c_uint32(0);cnt=ct.c_uint32(0)
    ws.EnumPrintersW(6,None,4,None,0,ct.byref(need),ct.byref(cnt))      # PRINTER_ENUM_LOCAL | PRINTER_ENUM_CONNECTIONS
    if not need.value:return []
    buf=ct.create_string_buffer(need.value)
    if not ws.EnumPrintersW(6,None,4,buf,need.value,ct.byref(need),ct.byref(cnt)):return []
    arr=ct.cast(buf,ct.POINTER(PI4*cnt.value)).contents
    return [p.name for p in arr if p.name]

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

def _pi_open(port,baud,size=0,usb=None,flow=False):
    """port is COM1..COM10, a 'USB: name' or a '드라이버: name' entry; usb maps those names to device paths / printer names.
    flow=True or "dtr" (EU-m30): DTR/DSR hardware flow control, because its receive buffer is only 4 KB;
    flow="xon" (v14): XON/XOFF, after the EU-m30 handshake was switched to it."""
    if _pi_is_drv(port):
        name=(usb or {}).get(port) or port[len(_PI_DRV_TAG):]
        return _PIDriver(name)
    if _pi_is_ip(port):
        return _PIIP(*_pi_ip_parse(port))
    if _pi_is_usb(port):
        path=(usb or {}).get(port)
        if not path:raise ValueError("USB 프린터를 다시 찾아 주세요 (포트 목록 새로고침).")
        return _PIUSB(path)
    if not _pi_is_com(port):raise ValueError("지원하지 않는 포트입니다.")
    import serial as wire
    return wire.Serial(port=port,baudrate=int(baud),bytesize=wire.EIGHTBITS,parity=wire.PARITY_NONE,
                       stopbits=wire.STOPBITS_ONE,timeout=0.4,dsrdtr=bool(flow) and flow!="xon",xonxoff=flow=="xon",
                       write_timeout=size*10/int(baud)+(90 if flow else 3))

def _pi_send(port,baud,payload,usb=None,pause=0.0,flow=False):
    """Send one or more commands (a list sends each, with a short pause between)."""
    parts=payload if isinstance(payload,(list,tuple)) else [payload]
    with _pi_open(port,baud,sum(len(p) for p in parts),usb,flow) as dev:
        dev.reset_output_buffer()
        for k,p in enumerate(parts):
            if k and pause:_pi_time.sleep(pause)
            if dev.write(p)!=len(p):raise OSError("일부 데이터만 전송되었습니다.")
            dev.flush()
    return "sent"
