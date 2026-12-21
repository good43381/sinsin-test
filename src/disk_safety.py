"""v2: read-only classification of an already scanned tree for the disk tab.
It reuses the cleanup tab's own folder and name rules to estimate what that tab could
free. Nothing here opens, moves or deletes a file. Numbers are estimates.
"""
# Folders that hold user profiles. Their own name is protected, but their contents are
# counted by what is inside (profiles are user data, AppData is program data).
_DS_HOME=frozenset(("users","사용자","유저","user profiles","documents and settings","사용자 폴더"))
_DS_SAFE_NAMES=("삭제 금지","확인 필요","정리 가능")
_DS_SAFE_INK=("#B4483C","#A87314","#2D7C58")
_DS_SAFE_FILL=(("#BC5245","#A9483D","#C76457"),
               ("#A97516","#996810","#B5812C"),
               ("#2E7C59","#3A8A66","#256B4C"))
_DS_OTHER_INK="#8796A2"
_DS_FREE_INK="#E3ECEE"
# File types for the type view. Everything else is "기타".
_DS_TYPES=(
    ("영상","#3163A3",frozenset("mp4 avi mkv mov wmv flv webm m4v mpg mpeg ts m2ts 3gp vob asf".split())),
    ("사진","#765BA1",frozenset("jpg jpeg png gif bmp webp heic heif tif tiff raw cr2 nef arw dng svg ico psd".split())),
    ("문서","#397B97",frozenset("pdf doc docx docm xls xlsx xlsm csv ppt pptx pptm hwp hwpx txt rtf odt ods odp md xps".split())),
    ("설치파일","#975928",frozenset("exe msi msix msixbundle appx appxbundle msp msu cab iso img apk dmg".split())),
    ("압축·백업","#445584",frozenset("zip rar 7z gz tgz tar bz2 xz alz egg bak".split())),
)
_DS_TYPE_REST=("기타","#7C8F9A")

def _ds_key(path):
    # Case-insensitive, separator-neutral key used only for matching scanned names.
    return _tp_re.sub(r"/+","/",str(path).replace("\\","/")).rstrip("/").casefold()

def _ds_ext(name):
    low=name.casefold()
    dot=low.rfind(".")
    return low[dot+1:] if 0<=dot<len(low)-1 else ""

def _ds_type_of(name):
    ext=_ds_ext(name)
    for i,(_,_,exts) in enumerate(_DS_TYPES):
        if ext in exts:return i
    return len(_DS_TYPES)

def _ds_types(folder,cancel):
    """Bytes and file counts per file type below one scanned folder."""
    sizes=[0]*(len(_DS_TYPES)+1)
    counts=[0]*(len(_DS_TYPES)+1)
    stack=[folder]
    while stack:
        if cancel.is_set():raise _DSStop()
        node=stack.pop()
        stack.extend(node.dirs)
        for n,(name,size) in enumerate(node.records()):
            if n%1024==0 and cancel.is_set():raise _DSStop()
            t=_ds_type_of(name)
            sizes[t]+=size
            counts[t]+=1
    return sizes,counts

def _ds_clean_dir_ok(name,kind=None):
    # Same folder-name rule the bulk cleanup applies before entering a subfolder.
    low=name.casefold()
    if kind in (0,6,2):return bool(name and name==name.rstrip(" .") and ":" not in name and not low.startswith("_mei"))
    return bool(name and name==name.strip(" .") and ":" not in name and low not in _DS_GUARD
        and not any(tok in low for tok in _CL_DENY) and not low.startswith(("_mei","~","$","msi","wix","is-"))
        and not any(x in _CL_BLOCK for x in low.split(".")))

def _ds_clean_name(kind,name,folder=""):
    if kind==1:return bool(_cl_ext(name,1))
    return bool(_cl_batch_ext(name,kind,folder))

def _ds_cleanup_roots():
    """The cleanup tab's own pinned folders (Windows known folders only)."""
    roots={}
    for kind in (0,1,2,3,4,5,6):
        try:roots[kind]=_cl_root(kind)
        except (OSError,ValueError,AttributeError,TypeError):pass
    return roots

def _ds_child(node,name):
    low=name.casefold()
    for c in node.dirs:
        if c.name.casefold()==low:return c
    return None

def _ds_locate(root,base,target):
    """Nodes from the scan root down to target, or None if target was not scanned."""
    b,t=_ds_key(base),_ds_key(target)
    if t==b:return [root]
    if not t.startswith(b+"/"):return None
    chain=[root]
    for part in t[len(b)+1:].split("/"):
        if not part:continue
        nxt=_ds_child(chain[-1],part)
        if nxt is None:return None
        chain.append(nxt)
    return chain

class _DSSafety:
    """Per-scan classification: system (삭제 금지), user data (확인 필요), cleanable (정리 가능)."""
    def __init__(self,root,path,roots=None):
        self.root=root
        self.path=path
        self.roots=dict(roots or {})
        self.clean={}      # folder node -> estimated cleanable bytes at or below it
        self.zones={}      # key of a cleanup folder -> cleanup kind
        self.parts={}      # cleanup kind -> estimated bytes
        self.system=0
        self.total=root.size
        self.ready=False
    def _add(self,chain,amount):
        for node in chain:self.clean[node]=self.clean.get(node,0)+amount
    def _tally(self,node,path,kind,stop,top):
        # Bulk temp cleanup walks subfolders; downloads and browser caches do not.
        own=0
        for n,(name,size) in enumerate(node.records()):
            if n%1024==0 and stop.is_set():raise _DSStop()
            if _ds_clean_name(kind,name,path):own+=size
        self.zones[_ds_key(path)]=kind
        if kind in (0,2,6):
            for child in node.dirs:
                if _ds_clean_dir_ok(child.name,kind):
                    own+=self._tally(child,_ds_os.path.join(path,child.name),kind,stop,False)
        if not top:self.clean[node]=self.clean.get(node,0)+own
        return own
    def _place(self,chain,path,kind,stop):
        amount=self._tally(chain[-1],path,kind,stop,True)
        self._add(chain,amount)
        self.parts[kind]=self.parts.get(kind,0)+amount
    def build(self,stop):
        for kind,base in sorted(self.roots.items()):
            chain=_ds_locate(self.root,self.path,base)
            if not chain:continue
            if kind in _CL_WEB:
                for profile in chain[-1].dirs:
                    if not _cl_web_profile(kind,profile.name):continue
                    middle=_ds_child(profile,_CL_WEB[kind][3][0])
                    leaf=middle and _ds_child(middle,_CL_WEB[kind][3][1])
                    if leaf:
                        where=_ds_os.path.join(base,profile.name,middle.name,leaf.name)
                        self._place(chain+[profile,middle,leaf],where,kind,stop)
            else:self._place(chain,base,kind,stop)
        # Topmost protected folders count as system, minus any cleanable part inside.
        for name,size in self.root.records():
            if name.casefold() in _DS_BOOT:self.system+=size
        stack=[self.root]
        seen=0
        while stack:
            node=stack.pop()
            for child in node.dirs:
                seen+=1
                if seen%4096==0 and stop.is_set():raise _DSStop()
                low=child.name.casefold().rstrip(" .")
                if low in _DS_GUARD and low not in _DS_HOME:
                    self.system+=child.size-self.clean.get(child,0)
                else:stack.append(child)
        self.ready=True
        return self
    @property
    def cleanable(self):
        return sum(self.parts.values())
    @property
    def userdata(self):
        return max(0,self.total-self.system-self.cleanable)
    def kind_of(self,item):
        """0 삭제 금지, 1 확인 필요, 2 정리 가능, None for the aggregated '기타' tile."""
        if item.other:return None
        if _ds_protected(item):return 0
        if not item.path:return 1
        if item.folder is not None:
            return 2 if _ds_key(item.path) in self.zones else 1
        kind=self.zones.get(_ds_key(_ds_os.path.dirname(item.path)))
        folder=_ds_os.path.dirname(item.path)
        return 2 if kind is not None and _ds_clean_name(kind,item.name,folder) else 1
    def inside(self,item):
        return self.clean.get(item.folder,0) if item.folder is not None else 0
    def whole_drive(self):
        return bool(_tp_re.fullmatch(r"(?:[a-z]:)?",_ds_key(self.path)))
    def segments(self,volume):
        """Bar segments for the drive: (category, bytes). Widths are scaled to the drive."""
        total,used,free=volume
        whole=self.whole_drive()
        parts=[(0,self.system),(1,self.userdata),(2,self.cleanable)]
        rest=max(0,used-self.total)
        parts.append(("rest" if whole else "outside",rest))
        parts.append(("free",free))
        return parts

def _ds_safety_for(root,path,stop,roots=None):
    return _DSSafety(root,path,_ds_cleanup_roots() if roots is None else roots).build(stop)
