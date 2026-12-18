"""Check data/devices.json the same way the program does before using it.

    python tools/check_data.py            (기본: data/devices.json)
    python tools/check_data.py 다른파일.json
"""
import pathlib, sys
ROOT=pathlib.Path(__file__).resolve().parent.parent
path=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"data"/"devices.json"
ns={"_DI_BUILTIN_JSON":path.read_text(encoding="utf-8")}
src=(ROOT/"src"/"device_data.py").read_text(encoding="utf-8")
app=int(__import__("re").search(r"^_UP_VERSION=(\d+)",(ROOT/"src"/"updater.py").read_text(encoding="utf-8"),__import__("re").M).group(1))
try:
    exec(compile(src,"device_data.py","exec"),ns)        # parses with the program's own checks
    parsed=ns["_di_parse_doc"](path.read_bytes(),app)
except ValueError as exc:
    raise SystemExit("사용할 수 없는 파일입니다: %s"%exc)
names=[m["name"] for m in parsed["models"]]
dup=sorted({n for n in names if names.count(n)>1})
print("OK  data_version %d, 모델 %d개, 프로그램 v%d 기준"%(parsed["version"],len(names),app))
if dup:print("참고: 이름이 겹치는 모델:",", ".join(dup))
