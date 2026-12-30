# v11: 로고테스트 탭. Stores a logo in the printer's NV memory (Bixolon SPP-300, BXL/POS emulation).
# Commands from the SPP-300 command manual (Manual_SPP-300_Command_ENG_V1.00):
#   FS q n [xL xH yL yH d1..dk]  define NV bit image (replaces every NV bit image, then a software reset)
#   FS p n m                    print NV bit image n
#   GS v 0 m xL xH yL yH d..    print a raster image once (nothing is stored)
#   DLE EOT 1                   printer status (real time)
# v13 (user's request) EPSON EU-m30: FS q / FS p are not in its command list (Epson ESC/POS Command Reference, EU-m30),
# so it uses NV graphics instead:
#   GS ( L fn 67  1D 28 4C pL pH 30 43 a=30 kc1 kc2 b=01 xL xH yL yH c=31 d..   define NV graphics (raster), p = 11 + k
#   GS ( L fn 69  1D 28 4C 06 00 30 45 kc1 kc2 01 01                            print NV graphics kc1 kc2 at 1x
#   GS ( L fn 66  1D 28 4C 04 00 30 42 kc1 kc2                                  delete NV graphics kc1 kc2
#   GS ( L fn 65  1D 28 4C 05 00 30 41 'CLR'                                    delete all NV graphics
import zlib as _lg_zlib
import base64 as _lg_b64
import time as _lg_time
import ctypes as _lg_ct

_LG_PAPERS=(("80mm 용지 (576점)",576),("58mm 용지 (384점)",384))
_LG_ALIGNS=("가운데","왼쪽","오른쪽")
_LG_BAUDS=("115200","57600","38400","19200","9600")
_LG_FIND=(115200,9600,38400,19200,57600)
_LG_LIMIT=24000          # bytes of image data. The SPP-300 receive buffer is 30K; no flow control is needed below this.
_LG_WORK=1152            # widest working copy kept after loading (two times the 80mm print width)
_LG_TALL=2304            # FS q allows 288 x 8 dots
_LG_TYPES="{{그림 파일} {.png .jpg .jpeg .bmp .gif}} {{모든 파일} *}"

# ---------- image arithmetic (no Tk, no Windows) ----------
def _lg_fit(w,h,maxw,maxh):
    """Largest size inside maxw x maxh with the same shape, never bigger than the source."""
    if w<=0 or h<=0:raise ValueError("그림 크기를 읽지 못했습니다.")
    s=min(1.0,maxw/w,maxh/h)
    return max(1,int(w*s+0.5)),max(1,int(h*s+0.5))

def _lg_resize(gray,w,h,nw,nh):
    """Area average (box filter). gray is w*h bytes, 0 black .. 255 white."""
    if (nw,nh)==(w,h):return bytearray(gray)
    xs=[(i*w//nw,max(i*w//nw+1,(i+1)*w//nw)) for i in range(nw)]
    out=bytearray(nw*nh)
    for j in range(nh):
        y0=j*h//nh
        y1=max(y0+1,(j+1)*h//nh)
        rows=[gray[y*w:(y+1)*w] for y in range(y0,y1)]
        k=j*nw
        for i,(x0,x1) in enumerate(xs):
            t=0
            for r in rows:t+=sum(r[x0:x1])
            out[k+i]=t//((x1-x0)*(y1-y0))
    return out

def _lg_gray_bgra(raw,w,h,stride):
    """32-bit BGRA rows (already drawn on white) to gray."""
    out=bytearray(w*h)
    for y in range(h):
        row=raw[y*stride:y*stride+w*4]
        b,g,r=row[0::4],row[1::4],row[2::4]
        k=y*w
        for i in range(w):
            out[k+i]=(r[i]*77+g[i]*150+b[i]*29)>>8
    return out

def _lg_mono(gray,w,h,level=128,dither=False):
    """1 = print a dot (dark). Floyd-Steinberg when dither is on."""
    if not dither:
        return bytearray(1 if v<level else 0 for v in gray)
    err=[float(v) for v in gray]
    out=bytearray(w*h)
    for y in range(h):
        for x in range(w):
            k=y*w+x
            old=err[k]
            new=0.0 if old<level else 255.0
            out[k]=1 if new==0.0 else 0
            e=old-new
            if x+1<w:err[k+1]+=e*7/16
            if y+1<h:
                if x>0:err[k+w-1]+=e*3/16
                err[k+w]+=e*5/16
                if x+1<w:err[k+w+1]+=e/16
    return out

def _lg_place(bits,w,h,paper,align="가운데"):
    """Put the logo on a full print-width canvas so FS p prints it in place. Height rounds up to 8."""
    if w>paper:raise ValueError("로고가 인쇄 폭보다 넓습니다.")
    W=paper
    H=(h+7)//8*8
    left={"왼쪽":0,"오른쪽":W-w}.get(align,(W-w)//2)
    out=bytearray(W*H)
    for y in range(h):
        out[y*W+left:y*W+left+w]=bits[y*w:(y+1)*w]
    return out,W,H

def _lg_limit_size(w,h,paper):
    """Height that keeps the stored canvas (paper x height) under the data limit."""
    most=(_LG_LIMIT*8//paper)//8*8
    return min(h,most,_LG_TALL)

def _lg_fsq(bits,W,H,n=1):
    """FS q with one image. Data run down each column: d1 is the top 8 dots of column 1, MSB on top."""
    if W%8 or H%8:raise ValueError("가로·세로는 8의 배수여야 합니다.")
    x,y=W//8,H//8
    if not(1<=x<=1023 and 1<=y<=288):raise ValueError("FS q로 저장할 수 없는 크기입니다.")
    data=bytearray()
    for col in range(W):
        for band in range(y):
            v=0
            base=band*8*W+col
            for b in range(8):
                if bits[base+b*W]:v|=0x80>>b
            data.append(v)
    return bytes((0x1C,0x71,n,x&255,x>>8,y&255,y>>8))+bytes(data)

def _lg_rows(bits,W,H):
    """Row bytes, MSB on the left (GS v 0 and the preview PNG)."""
    xb=(W+7)//8
    out=bytearray(xb*H)
    for y in range(H):
        row=bits[y*W:(y+1)*W]
        for i in range(xb):
            v=0
            for b,d in enumerate(row[i*8:i*8+8]):
                if d:v|=0x80>>b
            out[y*xb+i]=v
    return out,xb

def _lg_raster(bits,W,H):
    data,xb=_lg_rows(bits,W,H)
    return b"\x1b\x40"+bytes((0x1D,0x76,0x30,0,xb&255,xb>>8,H&255,H>>8))+bytes(data)+b"\n"+_lg_tail("LOGO TEST (NOT SAVED)")

def _lg_tail(text):
    stamp=_lg_time.strftime("%Y-%m-%d %H:%M")
    return (b"\x1b\x61\x01"+(text+"\n"+stamp+"\n").encode("ascii","replace")+b"\x1b\x61\x00"
            +b"\x1b\x64\x05"+b"\x1b\x69")          # feed 5 lines, partial cut (ESC i)

def _lg_nv_print():
    return b"\x1b\x40"+b"\x1c\x70\x01\x00"+b"\n"+_lg_tail("NV LOGO 1 (FS p 1)")

_LG_DEL_GRAPHICS=b"\x1d\x28\x4c\x05\x00\x30\x41\x43\x4c\x52"   # GS ( L fn 65: delete all NV graphics ('C','L','R')
def _lg_keycode(text):
    text=str(text).strip()
    if len(text)!=2 or not all(32<=ord(c)<=126 for c in text):return None
    return text.encode("ascii")
_LG_EP_KEY=b"01"                 # EU-m30 key code (kc1 kc2 = '0' '1'); a POS program prints it with GS ( L fn 69 "01"
def _lg_ep_define(bits,W,H,key=_LG_EP_KEY):
    """EU-m30: delete this key code, then GS ( L fn 67 one-colour raster (rows top to bottom, MSB on the left)."""
    data,xb=_lg_rows(bits,W,H)
    p=11+len(data)
    if not(1<=W<=8192 and 1<=H<=2304) or p>65535:raise ValueError("NV 그래픽으로 저장할 수 없는 크기입니다.")
    head=bytes((0x1D,0x28,0x4C,p&255,p>>8,0x30,0x43,0x30))+key+bytes((1,W&255,W>>8,H&255,H>>8,0x31))
    return b"\x1d\x28\x4c\x04\x00\x30\x42"+key+head+bytes(data)
def _lg_ep_print(key=_LG_EP_KEY):
    return (b"\x1b\x40"+b"\x1d\x28\x4c\x06\x00\x30\x45"+key+b"\x01\x01"+b"\n"
            +_lg_tail("NV GRAPHICS %s (GS ( L fn 69)"%key.decode("ascii")))
def _lg_blank():
    """FS q with one blank 8x8 image. The manual has no command that deletes an FS q image, and FS q removes
    every earlier NV bit image, so this leaves logo 1 empty (FS p 1 then prints nothing visible)."""
    return _lg_fsq(bytearray(64),8,8,1)

def _lg_png(bits,W,H,scale=1):
    """1-bit PNG for the Tk preview (Tk reads PNG; no Pillow in the exe)."""
    if scale<1:
        sw,sh=max(1,int(W*scale)),max(1,int(H*scale))
        src=bits
        bits=bytearray(sw*sh)
        for y in range(sh):
            sy=min(H-1,int(y/scale))*W
            for x in range(sw):
                bits[y*sw+x]=src[sy+min(W-1,int(x/scale))]
        W,H=sw,sh
    data,xb=_lg_rows(bits,W,H)
    raw=bytearray()
    for y in range(H):
        raw.append(0)
        raw+=bytes(255-v for v in data[y*xb:(y+1)*xb])   # PNG gray: 1 is white
    def chunk(t,d):
        return len(d).to_bytes(4,"big")+t+d+(_lg_zlib.crc32(t+d)&0xFFFFFFFF).to_bytes(4,"big")
    head=W.to_bytes(4,"big")+H.to_bytes(4,"big")+bytes((1,0,0,0,0))
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",head)+chunk(b"IDAT",_lg_zlib.compress(bytes(raw),9))+chunk(b"IEND",b"")

def _lg_status_ok(b):
    """DLE EOT 1 reply: bit 1 and bit 4 are always 1, bit 0 and bit 7 always 0."""
    return len(b)==1 and (b[0]&0x93)==0x12

# ---------- loading a picture ----------
def _lg_load_gdiplus(path,maxw=_LG_WORK,maxh=_LG_TALL):
    """Windows: GDI+ reads BMP, JPG, PNG and GIF. Transparent parts are drawn on white."""
    ct=_lg_ct
    gp=ct.WinDLL("gdiplus")
    class Start(ct.Structure):
        _fields_=[("version",ct.c_uint32),("callback",ct.c_void_p),("nothread",ct.c_int),("nocodecs",ct.c_int)]
    class Rect(ct.Structure):
        _fields_=[("x",ct.c_int),("y",ct.c_int),("w",ct.c_int),("h",ct.c_int)]
    class Data(ct.Structure):
        _fields_=[("w",ct.c_uint),("h",ct.c_uint),("stride",ct.c_int),("fmt",ct.c_int),("scan0",ct.c_void_p),("res",ct.c_size_t)]
    vp=ct.c_void_p
    for name,args in (("GdiplusStartup",[ct.POINTER(ct.c_size_t),ct.POINTER(Start),vp]),("GdiplusShutdown",[ct.c_size_t]),
            ("GdipCreateBitmapFromFile",[ct.c_wchar_p,ct.POINTER(vp)]),("GdipGetImageWidth",[vp,ct.POINTER(ct.c_uint)]),
            ("GdipGetImageHeight",[vp,ct.POINTER(ct.c_uint)]),("GdipCreateBitmapFromScan0",[ct.c_int,ct.c_int,ct.c_int,ct.c_int,vp,ct.POINTER(vp)]),
            ("GdipGetImageGraphicsContext",[vp,ct.POINTER(vp)]),("GdipGraphicsClear",[vp,ct.c_uint32]),
            ("GdipSetInterpolationMode",[vp,ct.c_int]),("GdipDrawImageRectI",[vp,vp,ct.c_int,ct.c_int,ct.c_int,ct.c_int]),
            ("GdipDeleteGraphics",[vp]),("GdipBitmapLockBits",[vp,ct.POINTER(Rect),ct.c_uint,ct.c_int,ct.POINTER(Data)]),
            ("GdipBitmapUnlockBits",[vp,ct.POINTER(Data)]),("GdipDisposeImage",[vp])):
        f=getattr(gp,name)
        f.argtypes=args
        f.restype=ct.c_int if name!="GdiplusShutdown" else None
    token=ct.c_size_t(0)
    start=Start(1,None,0,0)
    if gp.GdiplusStartup(ct.byref(token),ct.byref(start),None):raise OSError("그림 기능(GDI+)을 시작하지 못했습니다.")
    src=vp();dst=vp();g=vp()
    try:
        if gp.GdipCreateBitmapFromFile(path,ct.byref(src)) or not src.value:
            raise ValueError("그림 파일을 열지 못했습니다. PNG, JPG, BMP, GIF 파일인지 확인해 주세요.")
        w=ct.c_uint();h=ct.c_uint()
        gp.GdipGetImageWidth(src,ct.byref(w));gp.GdipGetImageHeight(src,ct.byref(h))
        ow,oh=w.value,h.value
        tw,th=_lg_fit(ow,oh,maxw,maxh)
        if gp.GdipCreateBitmapFromScan0(tw,th,0,0x26200A,None,ct.byref(dst)):raise OSError("그림을 준비하지 못했습니다.")
        if gp.GdipGetImageGraphicsContext(dst,ct.byref(g)):raise OSError("그림을 준비하지 못했습니다.")
        gp.GdipGraphicsClear(g,0xFFFFFFFF)
        gp.GdipSetInterpolationMode(g,7)                    # high quality bicubic
        if gp.GdipDrawImageRectI(g,src,0,0,tw,th):raise OSError("그림을 그리지 못했습니다.")
        gp.GdipDeleteGraphics(g);g=vp()
        rect=Rect(0,0,tw,th);bd=Data()
        if gp.GdipBitmapLockBits(dst,ct.byref(rect),1,0x26200A,ct.byref(bd)):raise OSError("그림을 읽지 못했습니다.")
        try:raw=ct.string_at(bd.scan0,bd.stride*th)
        finally:gp.GdipBitmapUnlockBits(dst,ct.byref(bd))
        return ow,oh,tw,th,_lg_gray_bgra(raw,tw,th,bd.stride)
    finally:
        if g.value:gp.GdipDeleteGraphics(g)
        if dst.value:gp.GdipDisposeImage(dst)
        if src.value:gp.GdipDisposeImage(src)
        gp.GdiplusShutdown(token)

def _lg_load_tk(widget,path,maxw=_LG_WORK,maxh=_LG_TALL):
    """Elsewhere (and if GDI+ fails): Tk reads PNG and GIF."""
    try:img=_ds_tk.PhotoImage(master=widget,file=path)
    except Exception:raise ValueError("그림 파일을 열지 못했습니다. PNG 또는 GIF 파일로 저장해 보세요.")
    try:
        ow,oh=img.width(),img.height()
        rows=widget.tk.splitlist(widget.tk.call(img.name,"data","-background","white"))
        gray=bytearray(ow*oh)
        for y,row in enumerate(rows[:oh]):
            for x,c in enumerate(widget.tk.splitlist(row)[:ow]):
                v=int(c[1:7],16)
                gray[y*ow+x]=(((v>>16)&255)*77+((v>>8)&255)*150+(v&255)*29)>>8
    finally:img.tk.call("image","delete",img.name)
    tw,th=_lg_fit(ow,oh,maxw,maxh)
    return ow,oh,tw,th,_lg_resize(gray,ow,oh,tw,th)

def _lg_load(widget,path):
    if _ds_os.name=="nt":
        try:return _lg_load_gdiplus(path)
        except ValueError:raise
        except Exception:pass
    return _lg_load_tk(widget,path)

# ---------- printer connection (prn_io.py) ----------
_LG_PORTS=_PI_COMS
def _lg_open(port,baud,size=0,usb=None,flow=False):
    return _pi_open(port,baud,size,usb,flow)

def _lg_ask(dev):
    dev.reset_input_buffer()
    dev.write(b"\x10\x04\x01")
    dev.flush()
    return dev.read(1)

def _lg_find_baud(port,stop=None):
    """Try the usual speeds; the first that answers DLE EOT 1 correctly wins.
    A port that cannot be opened at all (busy, missing) stops the search with that error."""
    if _pi_is_usb(port):raise ValueError("USB·프린터 드라이버·IP 연결은 속도를 찾을 필요가 없습니다.")
    for baud in _LG_FIND:
        if stop is not None and stop.is_set():return None
        with _lg_open(port,baud) as dev:
            for _ in range(2):
                try:
                    if _lg_status_ok(_lg_ask(dev)):return baud
                except Exception:
                    break
    return None

def _lg_send(port,baud,payload,stored=False,stop=None,usb=None,flow=False,wait=25):
    """Write the bytes. After FS q, wait until the printer answers again (it resets after storing).
    Over USB or a printer driver the status cannot be read back, so it only waits a few seconds.
    EU-m30 (flow, wait 60): DTR/DSR flow control; Epson gives up to 60 s for an NV graphics write."""
    with _lg_open(port,baud,len(payload),usb,flow) as dev:
        dev.reset_output_buffer()
        if dev.write(payload)!=len(payload):raise OSError("일부 데이터만 전송되었습니다.")
        dev.flush()
        if not stored:return "sent"
        _lg_time.sleep(2.0+len(payload)/4000)
        if _pi_is_usb(port):return "silent"
        end=_lg_time.monotonic()+wait
        while _lg_time.monotonic()<end:
            if stop is not None and stop.is_set():break
            try:
                if _lg_status_ok(_lg_ask(dev)):return "answered"
            except Exception:
                pass
            _lg_time.sleep(0.6)
        return "silent"

def _lg_clear(port,baud,stop=None,usb=None,style="bixolon",flow=False):
    """Delete the stored logo. Every tool the user sent does it with FS q and a blank image;
    for Bixolon GS ( L fn 65 (NV graphics) goes first. EU-m30 (style 'epson') has NV graphics only: fn 65 alone."""
    if style=="epson":
        return _lg_send(port,baud,_LG_DEL_GRAPHICS,True,stop,usb,flow,60)
    if style=="bixolon":
        with _lg_open(port,baud,len(_LG_DEL_GRAPHICS),usb) as dev:
            dev.reset_output_buffer()
            dev.write(_LG_DEL_GRAPHICS)
            dev.flush()
        _lg_time.sleep(2.0)
    return _lg_send(port,baud,_lg_blank(),True,stop,usb)

# ---------- the tab ----------
class _UILogo:
    def __init__(self,root,host):
        self.root=root
        self.job=None
        self.src=None          # (name, original w, original h, work w, work h, gray)
        self.made=None         # (bits, W, H, logo w, logo h, cut)
        self.preview_img=None
        self.redo=None
        page,title=_ui_page(host,"로고테스트")
        self.page=page
        self.title=title
        # v11 (user's request): the printer model comes first; each sent tool stores the logo with FS q.
        self.device=_ds_tk.StringVar(value=_PS_DEVICES["SPP-300"]["name"])
        # v14 (user's choice from the EU-m30 utility guide): the NV graphics key code, two characters (32..126), default 01
        self.key=_ds_tk.StringVar(value=_LG_EP_KEY.decode("ascii"))
        self.keybox=_ui_frame(title)
        self.keys=_ui_combo(self.keybox,["%02d"%n for n in range(1,11)],textvariable=self.key,width=4)
        self.keys.configure(state="normal")
        self.keys.pack(side="right")
        _ui_label(self.keybox,"키 코드",13,True).pack(side="right",padx=(0,6))
        page.rowconfigure(1,weight=1)
        body=_ui_frame(page)
        body.grid(row=1,column=0,sticky="nsew")
        body.columnconfigure(0,weight=4,uniform="logo")
        body.columnconfigure(1,weight=6,uniform="logo")
        body.rowconfigure(0,weight=1)
        gutter=10 if _UI_SHORT else 14
        left=_ui_card(body,16)
        left.grid(row=0,column=0,sticky="nsew",padx=(0,gutter//2))
        left.columnconfigure(1,weight=1)
        r=0
        # v14 (user's request "로고테스트도 프린터세팅처럼 그림파일열기위에 프린터선택창이 오도록해줘")
        _ui_label(left,"프린터",13,True).grid(row=r,column=0,sticky="w",padx=(0,8),pady=(0,2 if _UI_SHORT else 4))
        self.devices=_ui_combo(left,_ps_menu(),textvariable=self.device,width=16)
        self.devices.grid(row=r,column=1,sticky="ew",pady=(0,2 if _UI_SHORT else 4))
        self.last_device=self.device.get()
        self.devices.bind("<<ComboboxSelected>>",lambda e:self.device_changed())
        r+=1
        # v14 (UI): the connection comes right under the printer, in the same place as on 프린터 세팅
        self.conn=_PSConn(self,left,root,r)
        r+=2
        self.port,self.baud=self.conn.port,self.conn.baud
        self.devnote=_ui_label(left,"",12,False,_DS_NOTE)
        self.devnote.grid(row=r,column=1,sticky="w")
        r+=1
        _ui_frame(left,_DS_RULE,height=1).grid(row=r,column=0,columnspan=2,sticky="ew",pady=(3,5) if _UI_SHORT else (5,9))
        r+=1
        self.open=_ui_button(left,"그림 파일 열기",self.pick,"navy",14,padx=8,pady=4)
        self.open.grid(row=r,column=0,columnspan=2,sticky="ew")
        r+=1
        self.fileinfo=_ui_label(left,"PNG · JPG · BMP · GIF",12,False,_DS_NOTE)
        self.fileinfo.grid(row=r,column=0,columnspan=2,sticky="ew",pady=(1,2) if _UI_SHORT else (3,6))
        r+=1
        self.paper=_ds_tk.StringVar(value=_LG_PAPERS[0][0])
        self.align=_ds_tk.StringVar(value=_LG_ALIGNS[0])
        self.width=_ds_tk.IntVar(value=400)
        self.level=_ds_tk.IntVar(value=128)
        self.dither=_ds_tk.BooleanVar(value=False)
        def row(text):
            nonlocal r
            _ui_label(left,text,13,True).grid(row=r,column=0,sticky="w",padx=(0,8),pady=1 if _UI_SHORT else 2)
            r+=1
            return r-1
        y=row("용지")
        self.papers=_ui_combo(left,[p for p,_ in _LG_PAPERS],textvariable=self.paper,width=14)
        self.papers.grid(row=y,column=1,sticky="ew",pady=2)
        self.papers.bind("<<ComboboxSelected>>",lambda e:self.paper_changed())
        y=row("위치")
        self.aligns=_ui_combo(left,_LG_ALIGNS,textvariable=self.align,width=14)
        self.aligns.grid(row=y,column=1,sticky="ew",pady=2)
        self.aligns.bind("<<ComboboxSelected>>",lambda e:self.later())
        def slider(text,lo,hi,step,var,unit):
            y=row(text)
            box=_ui_frame(left)
            box.grid(row=y,column=1,sticky="ew",pady=3 if _UI_SHORT else 5)
            box.columnconfigure(0,weight=1)
            sc=_ds_tk.Scale(box,from_=lo,to=hi,resolution=step,orient="horizontal",variable=var,showvalue=0,
                bg=_DS_ACC,activebackground="#0A524E",troughcolor="#E1E9EE",highlightthickness=0,bd=0,
                width=14 if _UI_SHORT else 16,sliderlength=26,sliderrelief="flat",cursor="hand2",command=lambda v:self.later())
            sc.grid(row=0,column=0,sticky="ew")
            val=_ui_label(box,"",12,True,_DS_INK,width=6,anchor="e")
            val.grid(row=0,column=1,padx=(6,0))
            show=lambda *a:val.configure(text="%d%s"%(var.get(),unit))
            var.trace_add("write",show);show()
            return sc
        self.wscale=slider("너비",64,576,8,self.width,"점")
        self.lscale=slider("진하기",40,220,4,self.level,"")
        self.dith=_ds_tk.Checkbutton(left,text="사진은 점 무늬로 (디더링)",variable=self.dither,command=self.later,
            bg=_UI_WHITE,fg=_DS_INK,activebackground=_UI_WHITE,selectcolor="white",font=_ui_font(13),bd=0,highlightthickness=0)
        self.dith.grid(row=r,column=0,columnspan=2,sticky="w",pady=(0,1) if _UI_SHORT else (2,4))
        r+=1
        right=_ui_card(body,16)
        right.grid(row=0,column=1,sticky="nsew",padx=(gutter//2,0))
        right.columnconfigure(0,weight=1)
        right.rowconfigure(1,weight=1)
        head=_ui_frame(right)
        head.grid(row=0,column=0,sticky="ew")
        _ui_label(head,"미리보기",16,True).pack(side="left")
        self.sizeinfo=_ui_label(head,"",12,True,_DS_NOTE)
        self.sizeinfo.pack(side="right")
        self.canvas=_ds_tk.Canvas(right,bg="#E9EEF1",highlightthickness=0,bd=0,width=300,height=150)
        self.canvas.grid(row=1,column=0,sticky="nsew",pady=(6,0))
        self.canvas.bind("<Configure>",lambda e:self.draw())
        acts=_ui_frame(page)
        acts.grid(row=2,column=0,sticky="ew",pady=(gutter,0))
        for i,wide in enumerate((3,3,3,2)):acts.columnconfigure(i,weight=wide,uniform="logoact")
        self.once=_ui_button(acts,"저장 없이 한 번 출력",self.print_once,"soft",14,padx=4)
        self.once.grid(row=0,column=0,sticky="ew",padx=(0,4))
        self.store=_ui_button(acts,"프린터에 로고 저장",self.save,"primary",14,padx=4)
        self.store.grid(row=0,column=1,sticky="ew",padx=4)
        self.nvprint=_ui_button(acts,"저장된 로고 출력",self.print_nv,"soft",14,padx=4)
        self.nvprint.grid(row=0,column=2,sticky="ew",padx=4)
        self.clearbtn=_ui_button(acts,"저장된 로고 지우기",self.clear,"danger",13,padx=4)      # v14 (UI): apart, and not as loud as 저장
        self.clearbtn.grid(row=0,column=3,sticky="nsew",padx=(18,0))
        self.status=_ui_label(page,"그림 파일을 열면 프린터에 찍힐 모양을 미리 보여 드립니다.",13,False,_DS_NOTE,wraplength=740)
        self.status.grid(row=3,column=0,sticky="ew",pady=(7,0))
        self.status.bind("<Configure>",lambda e:self.status.configure(wraplength=max(150,e.width-5)))
        self.controls=(self.open,self.once,self.store,self.nvprint,self.clearbtn)
        self.device_changed()
        self.update_buttons()

    # ----- picture -----
    def paper_dots(self):
        return dict(_LG_PAPERS).get(self.paper.get(),576)
    def pick(self):
        if self.job:return
        try:
            path=self.root.tk.call("tk_getOpenFile","-parent",self.root,"-title","로고 그림 선택","-filetypes",_LG_TYPES)
        except Exception as exc:
            self.say("파일 선택 창을 열지 못했습니다. "+str(exc),True)
            return
        if path:self.load(str(path))
    def load(self,path):
        self.say("그림을 읽는 중입니다…")
        self.page.update_idletasks()
        try:ow,oh,tw,th,gray=_lg_load(self.page,path)
        except Exception as exc:
            self.say(_ds_display(exc) or "그림을 읽지 못했습니다.",True)
            return
        name=_ds_os.path.basename(path)
        self.src=(name,ow,oh,tw,th,gray)
        self.fileinfo.configure(fg=_DS_INK)
        _ui_clip(self.fileinfo,"%s · %d×%d"%(name,ow,oh))
        self.width.set(min(self.paper_dots(),max(64,(min(ow,self.paper_dots())//8)*8)))
        self.make()
        self.say("모양을 확인한 뒤 '저장 없이 한 번 출력'으로 먼저 찍어 보세요.")
    def paper_changed(self):
        most=self.paper_dots()
        self.wscale.configure(to=most)
        if self.width.get()>most:self.width.set(most)
        self.later()
    def later(self,*_):
        if self.redo:self.page.after_cancel(self.redo)
        self.redo=self.page.after(120,self.make)
    def make(self):
        self.redo=None
        if not self.src:
            self.made=None
            self.draw();self.update_buttons()
            return
        name,ow,oh,tw,th,gray=self.src
        paper=self.paper_dots()
        w=max(8,min(self.width.get(),paper))
        h=max(1,int(th*w/tw+0.5))
        most=_lg_limit_size(w,h,paper)
        cut=most<h
        if cut:
            w=max(8,int(w*most/h));h=most
        small=_lg_resize(gray,tw,th,w,h)
        bits=_lg_mono(small,w,h,self.level.get(),self.dither.get())
        canvas,W,H=_lg_place(bits,w,h,paper,self.align.get())
        self.made=(canvas,W,H,w,h,cut)
        self.sizeinfo.configure(text="로고 %d×%d점 · 저장 %d×%d · %.1fKB"%(w,h,W,H,W*H/8/1024)+("  · 최대 크기로 줄임" if cut else ""),
                                fg=_UI_WARN if cut else _DS_NOTE)
        self.draw()
        self.update_buttons()
    def draw(self):
        c=self.canvas
        c.delete("all")
        cw,ch=max(10,c.winfo_width()),max(10,c.winfo_height())
        if not self.made:
            c.create_text(cw//2,ch//2,text="그림 파일을 열어 주세요",fill=_DS_NOTE,font=_ui_font(14,True))
            return
        bits,W,H=self.made[:3]
        scale=min(1.0,(cw-16)/W,(ch-16)/H)
        try:
            data=_lg_b64.b64encode(_lg_png(bits,W,H,scale)).decode("ascii")
            self.preview_img=_ds_tk.PhotoImage(master=c,data=data)
        except Exception as exc:
            c.create_text(cw//2,ch//2,text="미리보기 오류  "+str(exc),fill=_UI_WARN,font=_ui_font(12))
            return
        pw,ph=self.preview_img.width(),self.preview_img.height()
        x0,y0=(cw-pw)//2,(ch-ph)//2
        c.create_rectangle(x0-1,y0-1,x0+pw,y0+ph,outline="#B9C7CF")
        c.create_image(x0,y0,image=self.preview_img,anchor="nw")

    # ----- printer -----
    def device_changed(self):
        if hasattr(self,"keybox"):
            if self.epson_name(self.device.get()):self.keybox.pack(side="right",padx=(0,4))
            else:self.keybox.pack_forget()
        self.last_device=_ps_pick(self.device,getattr(self,"last_device",_PS_DEVICES["SPP-300"]["name"]))
        dev=_PS_DEVICES[_ps_key(self.device.get())]
        if not _pi_is_usb(self.port.get()):self.baud.set(str(dev["baud"]))
        self.devnote.configure(text=("기본 속도 %d bps" if _UI_SHORT else "기본 속도 %d bps (프린터 설정에 따라 다를 수 있음)")%dev["baud"])
    def where(self):
        port,baud=self.port.get(),self.baud.get()
        return port if _pi_is_usb(port) else "%s · %s bps"%(port,baud)
    def update_buttons(self):
        busy=bool(self.job)
        for b in self.controls:b.configure(state="disabled" if busy else "normal")
        self.devices.configure(state="disabled" if busy else "readonly")
        if hasattr(self,"conn"):self.conn.changed()
        if not busy and not self.made:
            self.once.configure(state="disabled");self.store.configure(state="disabled")
    def say(self,text,bad=False):
        self.status.configure(text=text,fg=_UI_WARN if bad else _DS_NOTE)
    def busy_elsewhere(self):
        r=self.root
        if getattr(r,"is_testing",False):
            self.say("프린터 테스트가 진행 중입니다. 끝난 뒤 다시 눌러 주세요.",True)
            return True
        return bool(self.job)
    def run(self,what,fn,done):
        if self.busy_elsewhere():return
        r=self.root
        r.is_testing=True                  # the printer tab and the updater wait while the port is in use
        self.job=_DSWork(fn)
        self.update_buttons()
        self.say(what)
        def check():
            if not self.job.done.is_set():
                r.after(80,check)
                return
            job,self.job=self.job,None
            r.is_testing=False
            self.update_buttons()
            if job.error:
                self.say(self.where()+"   "+job.error+"\n포트 번호·속도·케이블, 다른 프로그램이 포트를 쓰는지 확인해 주세요.",True)
            else:done(job.value)
        r.after(60,check)
    def find_baud(self):
        port=self.port.get()
        def done(baud):
            if baud:
                self.baud.set(str(baud))
                self.say("%s에서 프린터가 %d bps로 응답했습니다."%(port,baud))
            else:
                self.say(port+"에서 응답이 없습니다. 포트 번호와 케이블을 확인하거나 속도를 직접 골라 주세요. (응답선이 없는 케이블은 찾기가 안 됩니다)",True)
        self.run(port+"에서 프린터 속도를 찾는 중입니다…",lambda stop:_lg_find_baud(port,stop),done)
    def dev(self):
        return _PS_DEVICES[_ps_key(self.device.get())]
    def epson(self):
        return self.dev().get("logo")=="epson"
    def epson_name(self,name):
        for k in _PS_ORDER:
            if _PS_DEVICES[k]["name"]==name:return _PS_DEVICES[k].get("logo")=="epson"
        return False
    def keycode(self):
        """The chosen key code as two bytes, or None when it is not two characters between 32 and 126."""
        return _lg_keycode(self.key.get())
    def print_once(self):
        if not self.made:return
        bits,W,H=self.made[:3]
        payload=_lg_raster(bits,W,H)
        port,baud=self.port.get(),self.baud.get()
        flow=_ps_flow(self.dev())
        self.run("%s로 로고를 한 번 출력합니다 (저장하지 않음)…"%self.where(),lambda stop:_lg_send(port,baud,payload,usb=self.conn.usb,flow=flow),
                 lambda v:self.say("보냈습니다. 영수증 모양이 괜찮으면 '프린터에 로고 저장'을 눌러 주세요."))
    def save(self):
        if not self.made or self.busy_elsewhere():return
        bits,W,H,w,h,cut=self.made
        port,baud=self.port.get(),self.baud.get()
        ep=self.epson()
        key=self.keycode() if ep else None
        if ep and key is None:
            self.say("키 코드는 글자 두 개로 입력해 주세요 (예: 01, 02, LG).",True);return
        if ep:
            what=("· 크기 %d×%d점 (%.1fKB), NV 그래픽 키 코드 %s (GS ( L)\n"
                  "· 같은 키 코드로 저장된 로고만 이 로고로 바뀌고, 다른 키 코드 로고는 그대로 남습니다.\n"
                  "· 저장에 최대 1분쯤 걸릴 수 있습니다. 그동안 전원을 끄거나 다른 출력을 보내지 마세요.\n")%(W,H,W*H/8/1024,key.decode("ascii"))
        else:
            what=("· 크기 %d×%d점 (%.1fKB), 1번 로고 (FS q)\n"
                  "· 프린터에 FS q로 저장된 기존 로고는 모두 지워지고 이 로고로 바뀝니다.\n"
                  "· 저장이 끝나면 프린터가 스스로 다시 시작합니다. 그동안 다른 출력을 보내지 마세요.\n")%(W,H,W*H/8/1024)
        ok=_ds_mb.askyesno("프린터에 로고 저장",
            "%s\n%s 프린터의 메모리에 로고를 저장합니다.\n\n%s"
            "· 메모리는 자주 저장하면 상할 수 있어 꼭 필요할 때만 저장해 주세요.\n\n"
            "저장할까요?"%(self.device.get(),self.where(),what),icon="warning",default="no",parent=self.root)
        if not ok:return
        payload=_lg_ep_define(bits,W,H,key) if ep else _lg_fsq(bits,W,H,1)
        flow=_ps_flow(self.dev())
        def done(state):
            if state=="answered":
                self.say("저장을 마치고 프린터가 다시 응답했습니다. '저장된 로고 출력'으로 확인해 주세요.")
            else:
                self.say("보냈지만 프린터 응답은 확인하지 못했습니다. %s 기다린 뒤 '저장된 로고 출력'으로 확인해 주세요."%("1분쯤" if ep else "10초쯤"))
        self.run("%s로 로고를 저장하는 중입니다. 프린터 전원을 끄지 마세요…"%self.where(),
                 lambda stop:_lg_send(port,baud,payload,True,stop,self.conn.usb,flow,60 if ep else 25),done)
    def print_nv(self):
        port,baud=self.port.get(),self.baud.get()
        ep=self.epson();flow=_ps_flow(self.dev())
        key=self.keycode() if ep else None
        if ep and key is None:
            self.say("키 코드는 글자 두 개로 입력해 주세요 (예: 01, 02, LG).",True);return
        name="키 코드 %s 로고"%key.decode("ascii") if ep else "1번 로고"
        self.run("%s로 저장된 %s를 출력합니다…"%(self.where(),name),
                 lambda stop:_lg_send(port,baud,_lg_ep_print(key) if ep else _lg_nv_print(),usb=self.conn.usb,flow=flow),
                 lambda v:self.say("보냈습니다. 로고가 안 나오면 아직 저장된 로고가 없거나 속도가 다른 것입니다."))
    def clear(self):
        if self.busy_elsewhere():return
        port,baud=self.port.get(),self.baud.get()
        ok=_ds_mb.askyesno("저장된 로고 지우기",
            "%s\n%s 프린터에 저장된 로고를 지웁니다.\n\n"
            "%s"
            "· 지운 뒤에는 POS 영수증에도 로고가 나오지 않습니다.\n"
            "%s"
            "지울까요?"%(self.device.get(),self.where(),
            "· 프린터에 저장된 NV 그래픽이 키 코드와 상관없이 모두 지워집니다. 되돌릴 수 없습니다.\n" if self.epson() else
            "· 프린터 메모리의 로고 그림(FS q 로고와 NV 그래픽)이 모두 지워집니다. 되돌릴 수 없습니다.\n",
            "· 끝날 때까지 다른 출력을 보내지 마세요.\n\n" if self.epson() else
            "· 끝나면 프린터가 스스로 다시 시작합니다. 그동안 다른 출력을 보내지 마세요.\n\n"),
            icon="warning",default="no",parent=self.root)
        if not ok:return
        def done(state):
            if state=="answered":
                self.say("로고를 지우고 프린터가 다시 응답했습니다. '저장된 로고 출력'을 누르면 로고 없이 글자만 나옵니다.")
            else:
                self.say("지우는 명령을 보냈지만 프린터 응답은 확인하지 못했습니다. 10초쯤 기다린 뒤 '저장된 로고 출력'으로 확인해 주세요.")
        self.run("%s로 저장된 로고를 지우는 중입니다. 프린터 전원을 끄지 마세요…"%self.where(),
                 lambda stop,style=self.dev()['clear'],flow=_ps_flow(self.dev()):_lg_clear(port,baud,stop,self.conn.usb,style,flow),done)

def _lg_subnav(pages,active,goto):
    """v11 (user's request): 프린터 테스트 | 로고테스트 inside the printer tab, in place of each page's heading."""
    for k,(title,heading) in enumerate(pages):
        old=title.winfo_children()
        first=old[0] if old else None
        if first is not None and isinstance(first,_ds_tk.Label) and first.cget("text") in ("프린터 테스트","로고테스트","프린터 세팅"):
            first.destroy()
        box=_ui_frame(title,"#DDE6EB",padx=3,pady=3)          # v14 (UI): one strip of real tabs, big enough for a finger
        kids=[w for w in title.winfo_children() if w is not box and w.winfo_manager()=="pack"]   # v14: skip hidden ones (키 코드)
        box.pack(side="left",before=kids[0]) if kids else box.pack(side="left")
        for i,name in enumerate(("프린터 테스트","로고테스트","프린터 세팅")):
            on=i==k
            lab=_ui_label(box,name,16 if _UI_SHORT else 18,True,_DS_ACC if on else _DS_FG,bg=_UI_WHITE if on else "#DDE6EB",
                          padx=18,pady=5 if _UI_SHORT else 7,cursor="" if on else "hand2")
            lab.pack(side="left")
            if not on:
                lab.bind("<Button-1>",lambda e,i=i:goto(i))
                lab.bind("<Enter>",lambda e,l=lab:l.configure(bg="#EDF3F5"))
                lab.bind("<Leave>",lambda e,l=lab:l.configure(bg="#DDE6EB"))
