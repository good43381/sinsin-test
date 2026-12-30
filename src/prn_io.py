# v11: printer connections for 로고테스트 and 프린터 세팅: a COM port (pyserial) or a USB printer written directly
# (the USB printer class interface, the way the vendor setting tools do it when the printer is in 'USB printer' mode).
import ctypes as _pi_ct
import threading as _pi_thr
import time as _pi_time

_PI_COMS=tuple("COM%d"%n for n in range(1,11))
_PI_USBPRINT=b"\xad\x8f\xd7\x28\x12\x5a\xd1\x11\xae\x5b\x00\x00\xf8\x03\xa8\xc2"   # GUID_DEVINTERFACE_USBPRINT {28d78fad-5a12-11d1-ae5b-0000f803a8c2}
# (v11..v14 had ...f879e15c here, so no USB printer was ever found; checked against a real TS400W's registry entry)
_PI_USB_TAG="USB: "
_PI_USB_ANY="연결된 프린터 (자동)"   # v14 (user's request "포트에 usb선택의경우 고정적으로 넣어줘"): always in the port lists; the printer is looked up when sending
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

def _pi_can_read(name):
    """v14: connections that bring the printer's answer back: COM, a USB printer, IP. A driver (spooler) only sends."""
    return not _pi_is_drv(name)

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

class _PIOV(_pi_ct.Structure):                                    # OVERLAPPED
    _fields_=[("Internal",_pi_ct.c_size_t),("InternalHigh",_pi_ct.c_size_t),("Offset",_pi_ct.c_uint32),("OffsetHigh",_pi_ct.c_uint32),
              ("hEvent",_pi_ct.c_void_p)]
_PI_KEEP=[]                 # buffers of a request Windows did not give back in time: they must stay in memory

class _PIUSB:
    """\\\\?\\usb#vid_...#{28d78fad-...}: WriteFile to the printer and (v14, user's request "usb연결에맞게 와이파이랑
    블루투스설정하는것도 가능하게해줘") ReadFile for its answer. Both are overlapped: a plain ReadFile waits for ever
    when the printer has nothing to say. One read stays open between read() calls, so no answer is lost by cancelling."""
    SIZE=4096               # always ask for whole USB packets; a shorter buffer than the packet is an error
    def __init__(self,path,write_wait=60.0):
        ct=_pi_ct
        k32=ct.WinDLL("kernel32",use_last_error=True)
        ptr=ct.POINTER(_PIOV);num=ct.POINTER(ct.c_uint32)
        k32.CreateFileW.restype=ct.c_void_p
        k32.CreateFileW.argtypes=[ct.c_wchar_p,ct.c_uint32,ct.c_uint32,ct.c_void_p,ct.c_uint32,ct.c_uint32,ct.c_void_p]
        k32.WriteFile.argtypes=[ct.c_void_p,ct.c_char_p,ct.c_uint32,num,ptr]
        k32.ReadFile.argtypes=[ct.c_void_p,ct.c_void_p,ct.c_uint32,num,ptr]
        k32.CreateEventW.restype=ct.c_void_p
        k32.CreateEventW.argtypes=[ct.c_void_p,ct.c_int,ct.c_int,ct.c_wchar_p]
        k32.WaitForSingleObject.argtypes=[ct.c_void_p,ct.c_uint32]
        k32.GetOverlappedResult.argtypes=[ct.c_void_p,ptr,num,ct.c_int]
        k32.CancelIoEx.argtypes=[ct.c_void_p,ptr]
        k32.CloseHandle.argtypes=[ct.c_void_p]
        self.k32=k32;self.h=None;self.buf=b"";self.pending=None;self.write_wait=write_wait
        with _PI_NAMING:                                               # a printer being asked for its name is let finish (about 0.3 s)
            h=k32.CreateFileW(path,0xC0000000,3,None,3,0x40000000,None)    # read|write, share read|write, OPEN_EXISTING, OVERLAPPED
            if h and h!=ct.c_void_p(-1).value:_PI_USB_USE[0]+=1
        if not h or h==ct.c_void_p(-1).value:
            err=ct.get_last_error()
            raise OSError("USB 프린터를 열지 못했습니다 (오류 %d). 다른 프로그램이 쓰고 있거나 연결이 바뀌었을 수 있습니다."%err)
        self.h=h
    def __enter__(self):return self
    def __exit__(self,*a):self.close();return False
    def start(self,call,data,size):
        """Begin one ReadFile / WriteFile. Returns (overlapped, data) or raises OSError with the Windows error number."""
        ov=_PIOV();ov.hEvent=self.k32.CreateEventW(None,1,0,None)
        if not call(self.h,data,size,None,_pi_ct.byref(ov)):
            err=_pi_ct.get_last_error()
            if err!=997:                                              # ERROR_IO_PENDING
                self.k32.CloseHandle(ov.hEvent);raise OSError(err,"usb")
        return ov,data
    def finish(self,job,wait):
        """Bytes moved, or None when it is still running after wait seconds. OSError(number) when it failed."""
        ov=job[0]
        if self.k32.WaitForSingleObject(ov.hEvent,max(0,int(wait*1000))):return None
        n=_pi_ct.c_uint32(0)
        ok=self.k32.GetOverlappedResult(self.h,_pi_ct.byref(ov),_pi_ct.byref(n),0);err=_pi_ct.get_last_error()
        self.k32.CloseHandle(ov.hEvent)
        if not ok:raise OSError(err,"usb")
        return n.value
    def cancel(self,job):
        self.k32.CancelIoEx(self.h,_pi_ct.byref(job[0]))
        try:
            if self.finish(job,2.0) is None:_PI_KEEP.append(job)
        except OSError:pass
    def close(self):
        if self.h:
            if self.pending:self.cancel(self.pending);self.pending=None
            self.k32.CloseHandle(self.h);self.h=None;_PI_USB_USE[0]-=1
    def reset_input_buffer(self):
        """Throw away what the printer said before the question."""
        end=_pi_time.monotonic()+1.0
        self.buf=b""
        while self.more(0.05) and _pi_time.monotonic()<end:self.buf=b""
        self.buf=b""
    def reset_output_buffer(self):pass
    def flush(self):pass
    def more(self,wait):
        """Wait up to wait seconds for more bytes in self.buf."""
        end=_pi_time.monotonic()+wait
        while True:
            left=max(0.0,end-_pi_time.monotonic())
            try:
                if not self.pending:self.pending=self.start(self.k32.ReadFile,_pi_ct.create_string_buffer(self.SIZE),self.SIZE)
                n=self.finish(self.pending,left)
                if n is None:return False
                data=self.pending[1].raw[:n];self.pending=None
            except OSError as exc:
                self.pending=None
                if exc.errno in (6,22,433,1167):raise OSError("USB 프린터 연결이 끊겼습니다. 전원과 USB 케이블을 확인해 주세요.")
                _pi_time.sleep(left);return False                     # this printer cannot be read (one-way USB)
            if data:self.buf+=data;return True
            if _pi_time.monotonic()>=end:return False
            _pi_time.sleep(0.02)                                     # an empty packet: nothing to say yet
    def read(self,n,wait=0.5):
        if not self.buf:self.more(wait)
        out,self.buf=self.buf[:n],self.buf[n:]
        return out
    def write(self,data):
        data=bytes(data);done=0
        while done<len(data):
            part=data[done:done+4096]
            try:
                job=self.start(self.k32.WriteFile,part,len(part))
                n=self.finish(job,self.write_wait)
            except OSError as exc:
                raise OSError("USB 프린터로 보내지 못했습니다 (오류 %s)."%exc.errno)
            if n is None:
                self.cancel(job)
                raise OSError("USB 프린터가 데이터를 받지 않습니다. 용지·커버·전원을 확인해 주세요.")
            if not n:raise OSError("USB 프린터로 보내지 못했습니다.")
            done+=n
        return done

def _pi_usb_portname(path):
    """The model a USB printer reported to Windows (the interface's 'Port Description'), or ""."""
    try:
        import winreg as reg
        guid=path[path.rindex("{"):]
        key=r"SYSTEM\CurrentControlSet\Control\DeviceClasses\%s\%s\#\Device Parameters"%(guid,path.replace("\\","#"))
        with reg.OpenKey(reg.HKEY_LOCAL_MACHINE,key) as k:return str(reg.QueryValueEx(k,"Port Description")[0])
    except (ImportError,OSError,ValueError):return ""

# v14 (user: "둘 다 바꿔줘 TS400은 'SLK SERIES'로 답할 때만, BST는 USB 번호로 바꿉니다"): names people know instead of what the two printers
# report ('Generic POS Printer', 'EML POS-80C'). 0525:A700 is shared by many makers, so that one is asked first (GS I 67, prints nothing).
_PI_USB_BST=("vid_0483&pid_5743","BST PR-200")
_PI_USB_SEWOO=("vid_0525&pid_a700","세우 SLK-TS400")
_PI_NAMED={}                    # path -> True / False (its answer), or how often it was asked without one
_PI_USB_WAS={}                  # path -> the name Windows has, still accepted when a saved port uses it
_PI_NAMING=_pi_thr.RLock()      # held while a printer is asked
_PI_USB_USE=[0]                 # USB printers open now

def _pi_usb_label(friendly,path,portname=None):
    """v14 (user's request "USB연결시 나오는이름은  USB: 프린터이름 으로해주면되"): the printer's name alone, no USB numbers."""
    name=_PI_USB_WAS[path]=" ".join((friendly or (portname or _pi_usb_portname)(path)).split()) or "USB 프린터"
    low=path.lower()
    if _PI_USB_BST[0] in low:return _PI_USB_BST[1]
    if _PI_USB_SEWOO[0] in low and _PI_NAMED.get(path) is True:return _PI_USB_SEWOO[1]
    return name

def _pi_usb_unnamed(found):
    """Paths that may be a TS400 and have not answered yet; five tries each. A printer that is gone is asked again when it is back."""
    here={p for _,p in found}
    for p in [p for p in _PI_NAMED if p not in here]:del _PI_NAMED[p]
    return [p for _,p in found if _PI_USB_SEWOO[0] in p.lower() and _PI_NAMED.get(p) is not True and _PI_NAMED.get(p) is not False and _PI_NAMED.get(p,0)<5]

def _pi_usb_ask(path):
    """Ask one printer who it is; never while any USB printer is in use."""
    if not _PI_NAMING.acquire(False):return
    try:
        if _PI_USB_USE[0]:return
        _PI_NAMED[path]=_PI_NAMED.get(path,0)+1
        with _PIUSB(path,3.0) as dev:got=_sw_ask(dev,b"\x1dI\x43",1.0,0.1,end=b"\x00",limit=64)
        if len(got)>4:_PI_NAMED[path]=b"SLK SERIES" in got.upper()
    except OSError:pass
    finally:_PI_NAMING.release()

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
            nb=ct.create_unicode_buffer(256)                          # SPDRP_FRIENDLYNAME (the description is only "USB printing support")
            if sa.SetupDiGetDeviceRegistryPropertyW(h,ct.byref(did),12,None,nb,ct.sizeof(nb),None):name=nb.value
            out.append((_pi_usb_label(name,path),path))
    finally:
        sa.SetupDiDestroyDeviceInfoList(h)
    # same names get a number so each entry stays unique
    seen={};res=[]
    for label,path in out:
        seen[label]=seen.get(label,0)+1
        res.append((label if seen[label]==1 else "%s #%d"%(label,seen[label]),path))
    return res

def _pi_usb_path(label):
    """The device path of a USB printer present now: by its name, or the only one there is for _PI_USB_ANY."""
    found=_pi_usb_list()
    if label!=_PI_USB_ANY:
        if label==_PI_USB_SEWOO[1] and label not in dict(found):          # a saved port, before that printer was asked
            for p in _pi_usb_unnamed(found):_pi_usb_ask(p)
            found=_pi_usb_list()
        path=dict(found).get(label) or next((p for n,p in found if _PI_USB_WAS.get(p)==label),None)
        if not path:raise OSError("USB 프린터 '%s'이(가) 연결되어 있지 않습니다. 전원과 USB 케이블을 확인해 주세요."%label)
        return path
    if not found:raise OSError("연결된 USB 프린터가 없습니다. 전원과 USB 케이블을 확인해 주세요. 가상 COM 모드인 프린터는 COM 포트로 고르세요.")
    if len(found)>1:raise OSError("USB 프린터가 %d대 연결되어 있습니다. 포트 목록에서 보낼 프린터를 골라 주세요."%len(found))
    return found[0][1]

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
        path=_pi_usb_path(_PI_USB_ANY) if port==_PI_USB_TAG+_PI_USB_ANY else (usb or {}).get(port)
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
