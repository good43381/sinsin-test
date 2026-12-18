# 새 버전 올리기

## 장비 목록만 바뀔 때

EXE를 다시 만들 필요가 없습니다. `data/devices.json`을 고치고 `data_version`을 1 올려 커밋하면 끝입니다
(자세한 방법은 README의 “장비 목록 고치기”). 설치된 v7 이상이 켤 때 바로 받아서 씁니다.

## 프로그램이 바뀔 때

1. `src/`를 고치고, `src/updater.py`의 `_UP_VERSION`을 1 올립니다(예: `8` → `9`).
2. 테스트: `cd src && xvfb-run -a python3 -m unittest discover -p "test_*.py"`
3. 빌드 (v8부터 32비트 한 파일, 32·64비트 PC 공용):
   `python tools/build_x86.py <64비트 v7 EXE: v7-release/github/sinsin-test.exe> output/신신엠엔씨-테스트.exe`
   - 64비트 v7 EXE에 지금 src를 넣은 뒤, 실행 부분을 `x86-parts/`의 32비트 부품으로 바꿉니다(출처는 x86-parts/SOURCES.txt).
   - pefile이 있는 Python 3에서 실행합니다. 출력된 SHA256을 `src/package.py`에 `V9="…"`처럼 추가합니다.
   - 64비트 EXE를 다시 올리지 마세요. 32비트 Windows PC는 64비트 파일로는 바뀌지 않고(업데이트가 거부), 실행도 안 됩니다.
4. 릴리스 준비: `python tools/release.py output/신신엠엔씨-테스트.exe v9 "바뀐 점 한 줄" "두 번째 줄"`
   - EXE 안의 버전과 태그가 다르면 멈춥니다. 다르면 켤 때마다 같은 업데이트를 계속 묻게 되기 때문입니다.
   - `dist/sinsin-test.exe`와 `dist/release-notes.md`(맨 끝에 `SHA256: …` 줄)를 만듭니다.
5. 올리기 (둘 중 하나)
   - gh CLI: 같은 명령에 `--publish`를 붙이면 `gh release create`로 올립니다.
   - GitHub 웹: **Releases → Draft a new release** → 태그 `v8`(새로 만들기) → 제목 `v8` →
     설명에 `dist/release-notes.md` 내용을 그대로 붙여 넣기 → `dist/sinsin-test.exe` 첨부 → **Publish release**.
6. 소스 변경(`src/`, `package.py`의 새 해시)도 커밋해서 올립니다.

### 규칙 (업데이트가 동작하려면)

- 첨부 파일 이름은 정확히 `sinsin-test.exe` (GitHub는 한글 파일 이름을 바꿔 버립니다).
- 태그는 `v` + 숫자, 지금 버전보다 큰 번호. Draft·Pre-release는 업데이트에 쓰이지 않습니다.
- 설명에 `SHA256: <64자리>` 줄이 정확히 하나. 받은 파일과 다르면 프로그램이 바꾸지 않습니다.
- 잘못 올린 릴리스는 지우거나 Pre-release로 바꾸면 더는 배포되지 않습니다.

Windows에서 해시 확인: `certutil -hashfile sinsin-test.exe SHA256`
