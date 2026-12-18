"""Prepare (and optionally publish) a GitHub release for a built exe.

    python tools/release.py output/신신엠엔씨-테스트.exe v8 "바뀐 점 한 줄" ["두 번째 줄" ...]
    python tools/release.py output/신신엠엔씨-테스트.exe v8 "바뀐 점" --publish     (gh CLI로 바로 올리기)

Checks that the exe holds exactly this repo's source and that its built-in version equals the tag number,
copies it to dist/sinsin-test.exe (the asset name the updater looks for) and writes dist/release-notes.md
with the 'SHA256: …' line the updater checks before replacing anything.
"""
import hashlib, pathlib, re, shutil, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/"src"))
from package import verify
ASSET="sinsin-test.exe"

def main(argv):
    publish="--publish" in argv
    args=[a for a in argv if a!="--publish"]
    if len(args)<2:
        print(__doc__);return 2
    exe,tag,notes=pathlib.Path(args[0]),args[1],args[2:]
    m=re.fullmatch(r"v(\d+)",tag)
    if not m:raise SystemExit("태그는 v8처럼 v와 숫자로 써 주세요.")
    data=exe.read_bytes()
    source=verify(data)                      # the exe must contain exactly this repo's src + data
    ver=re.search(r"^_UP_VERSION=(\d+)",source,re.M)
    if not ver or ver.group(1)!=m.group(1):
        raise SystemExit("EXE 안의 버전(_UP_VERSION=%s)이 태그 %s와 다릅니다. src/updater.py의 _UP_VERSION을 먼저 올리고 다시 빌드해 주세요."
                         %(ver.group(1) if ver else "?",tag))
    sha=hashlib.sha256(data).hexdigest()
    dist=ROOT/"dist"
    dist.mkdir(exist_ok=True)
    shutil.copyfile(exe,dist/ASSET)
    body="\n".join(notes)+("\n\n" if notes else "")+"SHA256: "+sha+"\n"
    (dist/"release-notes.md").write_text(body,encoding="utf-8")
    print("asset :",dist/ASSET,len(data),"bytes")
    print("SHA256:",sha)
    cmd=["gh","release","create",tag,str(dist/ASSET),"--title",tag,"--notes-file",str(dist/"release-notes.md")]
    if publish:
        subprocess.run(cmd,check=True)
        print("published",tag)
    else:
        print("올리려면:"," ".join('"%s"'%c if " " in c else c for c in cmd))
        print("또는 GitHub 웹의 Releases > Draft a new release에서 태그 %s, 파일 %s, 설명에 release-notes.md 내용을 넣어 주세요."%(tag,ASSET))

if __name__=="__main__":
    sys.exit(main(sys.argv[1:]) or 0)
