"""Build the 32-bit (x86) EXE of 신신엠엔씨-테스트 from the 64-bit release EXE.

    python tools/build_x86.py <64-bit v7 exe> <output exe>

Nothing is executed. Steps:
 1. src/package.py injects the current src into the 64-bit EXE (as for a normal build).
 2. Every Python bytecode entry (printer module, PyInstaller loader, PYZ, base_library.zip) is kept byte for byte:
    Python bytecode does not depend on 32/64 bit, and the parts below are the same Python 3.14.7.
 3. Every native file is replaced by its 32-bit twin from x86-parts/ (see x86-parts/SOURCES.txt):
    official python.org 3.14.7 x86 (NuGet "pythonx86"), Tcl/Tk 8.6 + _tkinter from python-build-standalone,
    and PyInstaller 6.22.2's 32-bit windowed bootloader (the 64-bit EXE was made with 6.22.2's runw.exe).
 4. The icon and manifest of the 64-bit EXE are copied into the 32-bit bootloader as a new .rsrc section.
Needs pefile (pip install pefile).
"""
import hashlib, os, pathlib, struct, sys, tempfile, zlib
import pefile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
PARTS = ROOT / "x86-parts"
sys.path.insert(0, str(ROOT / "src"))
import package  # noqa: E402

# 64-bit archive name -> 32-bit file in x86-parts/bin (None = drop)
NATIVE = {
    "VCRUNTIME140.dll": "vcruntime140.dll",
    "python314.DLL": "python314.dll",
    "_bz2.pyd": "_bz2.pyd", "_ctypes.pyd": "_ctypes.pyd", "_decimal.pyd": "_decimal.pyd",
    "_hashlib.pyd": "_hashlib.pyd", "_lzma.pyd": "_lzma.pyd", "_socket.pyd": "_socket.pyd",
    "_ssl.pyd": "_ssl.pyd", "_zstd.pyd": "_zstd.pyd", "select.pyd": "select.pyd",
    "unicodedata.pyd": "unicodedata.pyd",
    "libcrypto-3.dll": "libcrypto-3.dll", "libssl-3.dll": "libssl-3.dll", "libffi-8.dll": "libffi-8.dll",
    "_tkinter.pyd": "_tkinter.pyd", "zlib1.dll": "zlib1.dll",
    # Tcl/Tk 9 (64-bit) -> Tcl/Tk 8.6 (32-bit). 8.6 keeps its scripts in folders, added as data below.
    "tcl90.dll": "tcl86t.dll", "tcl9tk90.dll": "tk86t.dll", "libtommath.dll": None,
}
KEEP_TYPES = {b"m", b"s", b"z", b"o"}
KEEP_BINARY = {"base_library.zip"}          # stdlib bytecode, platform independent
DATA_DIRS = (("tcl8.6", "_tcl_data"), ("tk8.6", "_tk_data"), ("tcl8", "tcl8"))
BOOT = PARTS / "runw-x86-pyinstaller-6.22.2.exe"


def machine(data):
    return pefile.PE(data=data, fast_load=True).FILE_HEADER.Machine


# ---------------- resources (icon + manifest) ----------------
def read_resources(exe_bytes):
    pe = pefile.PE(data=exe_bytes)
    out = {}
    for t in pe.DIRECTORY_ENTRY_RESOURCE.entries:
        for n in t.directory.entries:
            for l in n.directory.entries:
                d = l.data.struct
                assert t.id is not None and n.id is not None
                out.setdefault(t.id, {}).setdefault(n.id, {})[l.id] = pe.get_data(d.OffsetToData, d.Size)
    return out


def build_rsrc(res, rva):
    """Serialize {type: {id: {lang: bytes}}} (numeric ids only) as an IMAGE_RESOURCE_DIRECTORY tree at `rva`."""
    def dir_size(n): return 16 + 8 * n
    # layout: root dir, type dirs, name dirs, data entries, data blobs
    types = sorted(res)
    off = dir_size(len(types))
    type_off, name_off = {}, {}
    for t in types:
        type_off[t] = off
        off += dir_size(len(res[t]))
    for t in types:
        for n in sorted(res[t]):
            name_off[(t, n)] = off
            off += dir_size(len(res[t][n]))
    entry_off = {}
    for t in types:
        for n in sorted(res[t]):
            for l in sorted(res[t][n]):
                entry_off[(t, n, l)] = off
                off += 16
    blob_off = {}
    for key in entry_off:
        off = (off + 7) & ~7
        blob_off[key] = off
        off += len(res[key[0]][key[1]][key[2]])
    buf = bytearray((off + 7) & ~7)

    def put_dir(at, ids, target):
        struct.pack_into("<IIHHHH", buf, at, 0, 0, 0, 0, 0, len(ids))
        for i, k in enumerate(ids):
            struct.pack_into("<II", buf, at + 16 + 8 * i, k, target(k))
    put_dir(0, types, lambda t: 0x80000000 | type_off[t])
    for t in types:
        put_dir(type_off[t], sorted(res[t]), lambda n, t=t: 0x80000000 | name_off[(t, n)])
        for n in sorted(res[t]):
            put_dir(name_off[(t, n)], sorted(res[t][n]), lambda l, t=t, n=n: entry_off[(t, n, l)])
    for key, at in entry_off.items():
        data = res[key[0]][key[1]][key[2]]
        struct.pack_into("<IIII", buf, at, rva + blob_off[key], len(data), 0, 0)
        buf[blob_off[key]:blob_off[key] + len(data)] = data
    return bytes(buf)


def add_rsrc(boot_bytes, res):
    pe = pefile.PE(data=boot_bytes)
    assert pe.FILE_HEADER.Machine == 0x14C, "32-bit bootloader expected"
    assert not hasattr(pe, "DIRECTORY_ENTRY_RESOURCE")
    oh = pe.OPTIONAL_HEADER
    sa, fa = oh.SectionAlignment, oh.FileAlignment
    last = pe.sections[-1]
    table_end = pe.sections[-1].get_file_offset() + 40
    assert table_end + 40 <= oh.SizeOfHeaders, "no room for a new section header"
    assert len(boot_bytes) == last.PointerToRawData + last.SizeOfRawData, "unexpected overlay in bootloader"
    rva = (last.VirtualAddress + last.Misc_VirtualSize + sa - 1) // sa * sa
    blob = build_rsrc(res, rva)
    raw_size = (len(blob) + fa - 1) // fa * fa
    raw_ptr = len(boot_bytes)
    data = bytearray(boot_bytes)
    # section header
    hdr = struct.pack("<8sIIIIIIHHI", b".rsrc", len(blob), rva, raw_size, raw_ptr, 0, 0, 0, 0, 0x40000040)
    data[table_end:table_end + 40] = hdr
    fh = pe.FILE_HEADER.get_file_offset()
    struct.pack_into("<H", data, fh + 2, pe.FILE_HEADER.NumberOfSections + 1)
    ohoff = oh.get_file_offset()
    struct.pack_into("<I", data, ohoff + 56, (rva + len(blob) + sa - 1) // sa * sa)          # SizeOfImage (PE32)
    struct.pack_into("<I", data, ohoff + 8, oh.SizeOfInitializedData + raw_size)              # SizeOfInitializedData
    dd = ohoff + 96 + 8 * 2                                                                  # DataDirectory[RESOURCE]
    struct.pack_into("<II", data, dd, rva, len(blob))
    data += blob + bytes(raw_size - len(blob))
    out = bytes(data)
    check = pefile.PE(data=out)
    got = read_resources(out)
    assert got == res, "resource round trip failed"
    assert check.OPTIONAL_HEADER.SizeOfImage == (rva + len(blob) + sa - 1) // sa * sa
    return out


# ---------------- archive ----------------
def toc_entry(offset, packed, raw_len, flag, typ, name):
    nb = name.encode("utf-8")
    length = package.TOC.size + len(nb) + 1
    length += (-length) % 16
    return package.TOC.pack(length, offset, len(packed), raw_len, flag, typ) + nb + b"\0" * (length - package.TOC.size - len(nb))


def build(src64, output):
    output = pathlib.Path(output)
    with tempfile.TemporaryDirectory() as tmp:
        mid = pathlib.Path(tmp) / "x64.exe"
        package.build(pathlib.Path(src64), mid)        # current src into the 64-bit exe (verified there)
        data64 = mid.read_bytes()
    start, tocpos, pyvers, pylib, entries = package.parse(data64)
    assert pyvers == 314 and pylib.split(b"\0")[0] == b"python314.DLL"
    boot64 = data64[:start]
    blob = bytearray()
    toc = []
    seen = set()

    def add(name, typ, raw, packed=None, flag=1):
        if packed is None:
            packed = zlib.compress(raw, 9) if flag else raw
        toc.append(toc_entry(len(blob), packed, len(raw), flag, typ, name))
        blob.extend(packed)

    def add_data():
        for src, dest in DATA_DIRS:
            base = PARTS / "tcl" / src
            for path in sorted(p for p in base.rglob("*") if p.is_file()):
                rel = path.relative_to(base).as_posix().replace("/", "\\")
                add(dest + "\\" + rel, b"x", path.read_bytes())

    for name, typ, offset, clen, ulen, flag, packed, raw, rawtoc in entries:
        if typ == b"o":
            add_data()                                  # data files go before the options, as PyInstaller does
        if typ in KEEP_TYPES or (typ == b"b" and name in KEEP_BINARY):
            add(name, typ, raw, packed, flag)
            continue
        assert typ == b"b", (name, typ)
        assert name in NATIVE, "unknown native file in the 64-bit exe: " + name
        assert machine(raw) == 0x8664, name
        repl = NATIVE[name]
        seen.add(name)
        if repl is None:
            continue
        data = (PARTS / "bin" / repl).read_bytes()
        assert machine(data) == 0x14C, repl + " is not 32-bit"
        # keep the archive name for python314.DLL (the cookie names it); Tcl/Tk get their own names
        add(name if name.lower() == repl.lower() else repl, b"b", data)
    assert seen == set(NATIVE), set(NATIVE) - seen
    tocb = b"".join(toc)
    archive = bytes(blob) + tocb
    package_len = len(archive) + package.COOKIE.size
    archive += package.COOKIE.pack(package.MAGIC, package_len, len(blob), len(tocb), pyvers, pylib)

    boot = add_rsrc(BOOT.read_bytes(), read_resources(boot64))
    new = boot + archive
    offset, check = package.checksum(new)
    new = new[:offset] + struct.pack("<I", check) + new[offset + 4:]
    verify(new, data64)
    output.write_bytes(new)
    return hashlib.sha256(new).hexdigest()


def verify(new, data64):
    package.verify(new)                                  # our src inside, Python 3.14 cookie
    pe = pefile.PE(data=new, fast_load=True)
    assert pe.FILE_HEADER.Machine == 0x14C
    assert pe.OPTIONAL_HEADER.Subsystem == 2            # windowed, like the 64-bit exe
    _, _, _, _, e64 = package.parse(data64)
    _, _, _, _, e32 = package.parse(new)
    by64 = {r[0]: r for r in e64}
    names32 = [r[0] for r in e32]
    assert len(names32) == len(set(names32))
    for r in e32:
        if r[1] in KEEP_TYPES or r[0] in KEEP_BINARY:
            assert r[7] == by64[r[0]][7] and r[1] == by64[r[0]][1], "bytecode entry changed: " + r[0]
        elif r[1] == b"b":
            assert machine(r[7]) == 0x14C, r[0]
        else:
            assert r[1] == b"x", r
    # order: bootstrap modules first, PYZ last, our addon right before the printer module
    assert names32[-1] == "PYZ.pyz"
    assert names32.index("sinsin_touch_bootstrap") + 1 == names32.index("com_printer_tester")
    for need in ("python314.DLL", "_tkinter.pyd", "tcl86t.dll", "tk86t.dll", "zlib1.dll", "VCRUNTIME140.dll",
                 "_tcl_data\\init.tcl", "_tk_data\\tk.tcl"):
        assert need in names32, need
    assert "tcl90.dll" not in names32 and "libtommath.dll" not in names32


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print("SHA256", build(sys.argv[1], sys.argv[2]))
