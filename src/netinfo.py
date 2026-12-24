"""v9: this PC's IPv4 addresses and Windows Firewall state for the printer tab.
Read only. Nothing here changes a network or firewall setting."""
_NI_PROFILES=(("도메인","DomainProfile","DomainProfile"),("개인","StandardProfile","PrivateProfile"),("공용","PublicProfile","PublicProfile"))
_NI_FW_LOCAL=r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy"
_NI_FW_POLICY=r"SOFTWARE\Policies\Microsoft\WindowsFirewall"

def _ni_layout(P=None):
    """IP_ADAPTER_ADDRESSES (iphlpapi.h) up to FirstGatewayAddress. P is the pointer type
    (c_void_p here; tests pass c_uint32 to check the 32-bit Windows offsets)."""
    c=_ds_ct
    P=P or c.c_void_p
    U=c.c_uint32
    class SockAddr(c.Structure):
        _fields_=[("lpSockaddr",P),("iSockaddrLength",c.c_int32)]
    class Unicast(c.Structure):     # also fits IP_ADAPTER_GATEWAY_ADDRESS for the fields read here
        _fields_=[("Length",U),("Flags",U),("Next",P),("Address",SockAddr)]
    class Adapter(c.Structure):
        _fields_=[("Length",U),("IfIndex",U),("Next",P),("AdapterName",P),("FirstUnicastAddress",P),
                  ("FirstAnycastAddress",P),("FirstMulticastAddress",P),("FirstDnsServerAddress",P),
                  ("DnsSuffix",P),("Description",P),("FriendlyName",P),("PhysicalAddress",c.c_ubyte*8),
                  ("PhysicalAddressLength",U),("Flags",U),("Mtu",U),("IfType",U),("OperStatus",c.c_int32),
                  ("Ipv6IfIndex",U),("ZoneIndices",U*16),("FirstPrefix",P),("TransmitLinkSpeed",c.c_uint64),
                  ("ReceiveLinkSpeed",c.c_uint64),("FirstWinsServerAddress",P),("FirstGatewayAddress",P)]
    return SockAddr,Unicast,Adapter

def _ni_v4(sockaddr):
    c=_ds_ct
    if not sockaddr.lpSockaddr or sockaddr.iSockaddrLength<8:return ""
    if c.c_uint16.from_address(sockaddr.lpSockaddr).value!=2:return ""   # AF_INET
    return ".".join(str(b) for b in c.string_at(sockaddr.lpSockaddr+4,4))

def _ni_adapters(api=None):
    """[(adapter name, IPv4, gateway or "")] for adapters that are up. Loopback is left out."""
    c=_ds_ct
    if api is None:
        if _ds_os.name!="nt":return []
        api=c.WinDLL("iphlpapi").GetAdaptersAddresses
        api.argtypes=[c.c_uint32,c.c_uint32,c.c_void_p,c.c_void_p,c.POINTER(c.c_uint32)]
        api.restype=c.c_uint32
    _,Unicast,Adapter=_ni_layout()
    size=c.c_uint32(16384)
    for _ in range(4):
        buf=c.create_string_buffer(size.value)
        # AF_INET; skip anycast, multicast and DNS lists; include gateways.
        rc=api(2,0x0002|0x0004|0x0008|0x0080,None,buf,c.byref(size))
        if rc!=111:break    # ERROR_BUFFER_OVERFLOW: size now holds what is needed
    if rc==232:return []    # ERROR_NO_DATA
    if rc:raise OSError("네트워크 정보를 읽지 못했습니다. (코드 %d)"%rc)
    found=[]
    addr=c.addressof(buf)
    seen=0
    while addr and seen<256:
        seen+=1
        a=Adapter.from_address(addr)
        addr=a.Next
        if a.IfType==24 or a.OperStatus!=1:continue    # loopback, or not connected
        name=c.wstring_at(a.FriendlyName) if a.FriendlyName else ""
        gate=""
        g=a.FirstGatewayAddress
        while g and not gate:
            row=Unicast.from_address(g)
            gate=_ni_v4(row.Address)
            g=row.Next
        u=a.FirstUnicastAddress
        while u:
            row=Unicast.from_address(u)
            ip=_ni_v4(row.Address)
            if ip and not ip.startswith("127."):found.append((name,ip,gate))
            u=row.Next
    return found

def _ni_ip_list():
    try:return _ni_adapters()
    except (AttributeError,OSError,ValueError):pass
    import socket
    try:
        ips=socket.gethostbyname_ex(socket.gethostname())[2]
        return [("",ip,"") for ip in ips if not ip.startswith("127.")]
    except OSError:return []

def _ni_firewall(reg=None,service=None):
    """{'profiles':[(name, True/False/None, by group policy)], 'service':True/False/None}"""
    if reg is None:
        if _ds_os.name!="nt":return {"profiles":[(n,None,False) for n,_,_ in _NI_PROFILES],"service":None}
        import winreg as reg
    def read(path):
        try:
            # 64-bit registry view also from the 32-bit program (ignored on 32-bit Windows).
            with reg.OpenKey(reg.HKEY_LOCAL_MACHINE,path,0,reg.KEY_READ|0x0100) as key:
                value,kind=reg.QueryValueEx(key,"EnableFirewall")
            return bool(value) if kind==reg.REG_DWORD else None
        except OSError:return None
    rows=[]
    for name,local,policy in _NI_PROFILES:
        forced=read(_NI_FW_POLICY+"\\"+policy)
        rows.append((name,forced if forced is not None else read(_NI_FW_LOCAL+"\\"+local),forced is not None))
    return {"profiles":rows,"service":_ni_fw_service() if service is None else service}

def _ni_fw_service():
    """True if the Windows Defender Firewall service (MpsSvc) is running. Query only."""
    if _ds_os.name!="nt":return None
    c=_ds_ct
    try:
        adv=c.WinDLL("advapi32",use_last_error=True)
        adv.OpenSCManagerW.argtypes=[c.c_wchar_p,c.c_wchar_p,c.c_uint32]
        adv.OpenSCManagerW.restype=c.c_void_p
        adv.OpenServiceW.argtypes=[c.c_void_p,c.c_wchar_p,c.c_uint32]
        adv.OpenServiceW.restype=c.c_void_p
        adv.QueryServiceStatus.argtypes=[c.c_void_p,c.c_void_p]
        adv.QueryServiceStatus.restype=c.c_int
        adv.CloseServiceHandle.argtypes=[c.c_void_p]
        adv.CloseServiceHandle.restype=c.c_int
        scm=adv.OpenSCManagerW(None,None,0x0001)            # SC_MANAGER_CONNECT
        if not scm:return None
        try:
            svc=adv.OpenServiceW(scm,"MpsSvc",0x0004)        # SERVICE_QUERY_STATUS
            if not svc:return None
            try:
                status=(c.c_uint32*7)()
                if not adv.QueryServiceStatus(svc,status):return None
                return status[1]==4                          # SERVICE_RUNNING
            finally:adv.CloseServiceHandle(svc)
        finally:adv.CloseServiceHandle(scm)
    except (AttributeError,OSError):return None

def _ni_ip_text(ips):
    if not ips:return "PC IP 연결 없음"
    main=[r for r in ips if r[2]] or ips
    more=len(ips)-1
    return "PC IP "+main[0][1]+(" 외 %d"%more if more else "")

def _ni_ip_only(ips):
    """v11: the IP alone, shown after "PC 이름/IP" and the computer's name."""
    t=_ni_ip_text(ips)
    return t[6:] if t.startswith("PC IP ") else t

def _ni_fw_text(fw):
    """Short label and tone: 'ok', 'warn' or 'note'."""
    if fw.get("service") is False:return "방화벽 서비스 중지",'warn'
    rows=fw.get("profiles") or []
    states=[s for _,s,_ in rows]
    if not rows or all(s is None for s in states):return "방화벽 확인 불가",'note'
    off=[n for n,s,_ in rows if s is False]
    if not off:return ("방화벽 켜짐",'ok') if all(states) else ("방화벽 일부 확인 불가",'note')
    if len(off)==len(rows):return "방화벽 꺼짐",'warn'
    return "방화벽 꺼짐: "+"·".join(off),'warn'

def _ni_pc_name():
    """v11 (user's request): this computer's name (Windows GetComputerNameW, else COMPUTERNAME / hostname)."""
    try:
        if _ds_os.name=="nt":
            buf=_ds_ct.create_unicode_buffer(256);size=_ds_ct.c_uint32(256)
            if _ds_ct.windll.kernel32.GetComputerNameW(buf,_ds_ct.byref(size)) and buf.value:return buf.value
    except Exception:
        pass
    name=_ds_os.environ.get("COMPUTERNAME","")
    if not name:
        try:
            import socket
            name=socket.gethostname()
        except Exception:
            name=""
    return name

def _ni_name_text(name):
    if not name:return "확인 불가"
    return name if len(name)<=16 else name[:15]+"…"

def _ni_detail(ips,fw,name=None):
    lines=[]
    if name is not None:lines+=["PC 이름","•  "+(name or "확인 불가"),""]
    lines.append("PC IP 주소")
    if ips:
        for name,ip,gate in ips:
            extra="  (게이트웨이 "+gate+")" if gate else ""
            if ip.startswith("169.254."):extra+="  (자동 할당 주소: 네트워크 연결을 확인해 주세요)"
            lines.append("•  "+(name+"   " if name else "")+ip+extra)
    else:lines.append("•  연결된 네트워크가 없습니다.")
    lines+=["","Windows 방화벽  (확인만 하며 설정은 바꾸지 않습니다)"]
    for name,state,forced in fw.get("profiles") or []:
        word="켜짐" if state else "꺼짐" if state is False else "확인 불가"
        lines.append("•  "+name+"   "+word+("   (그룹 정책)" if forced else ""))
    svc=fw.get("service")
    if svc is False:lines.append("•  방화벽 서비스(MpsSvc)가 실행 중이 아닙니다.")
    return "\n".join(lines)
