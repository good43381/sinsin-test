# 신신엠엔씨-테스트 구조 분석 (2026-12-18, v1 배포본 기준)

원본 파일: `/mnt/project-files/sinsin-test/v1-release/` (ZIP 압축 해제본 + 신신엠엔씨-테스트.exe)

## 한눈에
- Windows 10/11 64비트용 Tkinter GUI. PyInstaller(onefile) EXE, 내장 Python **3.14** (python314.dll).
- EXE SHA256 `f7c149ed…ba68` = package.py의 `RELEASE` 상수와 일치.
- EXE 안 `sinsin_touch_bootstrap` 모듈 내용이 ZIP의 src 결합본(combine.py)과 **완전히 일치**함을 package.verify()로 확인.
- 코드 서명 없음.

## 빌드 방식 (중요)
- 기존 프린터 테스터(`com_printer_tester`, 바이트코드만 존재, 소스 없음)는 손대지 않음.
- package.py가 EXE의 PyInstaller 아카이브(CArchive, MEI 쿠키/TOC)를 직접 파싱해서
  `sinsin_touch_bootstrap` 항목을 `com_printer_tester` 바로 앞에 삽입/교체하고 PE 체크섬을 다시 계산.
- 삽입되는 코드는 Python 3.14 바이트코드를 손으로 조립한 래퍼: `exec(<결합 소스 문자열>, globals())`.
  실제 기능 코드는 **소스 문자열 그대로** 들어가므로 3.14에서 실행 시 컴파일됨.
  → 기능 추가는 src/*.py만 고치고 `python src/package.py` 실행하면 됨(빌드 PC의 Python 버전은 무관, 문법 검사만 함).
  안내문엔 3.12라고 되어 있으나 실제 요구사항은 아님. 단 3.14 이후 문법은 쓰지 말고, 3.14에서 제거된 문법도 피할 것.
- 입력 EXE는 해시 4종(PREVIOUS, EARLY, PREV2, RELEASE) 중 하나여야 함. 새 빌드 결과는 해시가 달라지므로
  다음 버전 빌드 시 RELEASE 상수를 새 해시로 갱신(또는 목록에 추가)해야 함.
- 통합 화면 로딩이 실패하면 메시지박스 후 기존 프린터 화면으로 동작(폴백).
- 결합 순서(combine.py): touch_addon → (_UI_ICON_B64) → disk_view, ui_shared, fastprint, tabs, disk_tab,
  cache_scope, cleanup, batch_temp, batch_ui, clean_tab, shell. 전부 하나의 네임스페이스로 exec됨.
  → 새 파일 추가 시 combine.py 목록에 넣어야 하고, 이름 충돌 방지를 위해 접두어 규칙 유지(_ui_, _ds_, _cl_, _tp_).
- shell.py가 `tk.Tk.mainloop`을 가로채서 기존 프린터 창 위젯을 숨기고 4탭 통합 화면(_UIShell)을 띄움.
  프린터 기능은 기존 root의 속성/메서드(refresh_ports, start_test, start_all_test, start_ip_test,
  make_payload, mark_port_success/failed, selected_port, open_cash_drawer, status_text, result_text,
  is_testing, open_device_manager 등)를 그대로 호출. 이 이름들은 바이너리 쪽에 정의되어 있으므로 변경 불가.

## 파일별 역할
| 파일 | 역할 |
|---|---|
| shell.py | 메인 창, 상단 4탭(프린터/터치패널/디스크/임시파일 정리), Ctrl+1~4, F5 새로고침, 작은 화면(_UI_SHORT) 판정 |
| ui_shared.py | 공용 위젯/색/폰트(맑은 고딕), 버튼 스타일(primary/navy/soft/plain/stop), 표(Treeview) |
| tabs.py | _UIPrinter(COM1~10 그리드, 포트별 9600 버튼, 금전함 체크, IP 프린터 9100/5000, 결과 로그), _UITouch(장치 목록) |
| fastprint.py | 9600bps 단일 출력(pyserial, 8N1). COM1~COM10만 허용 |
| touch_addon.py | 터치 IC 식별(SetupAPI 열거, VID 0457=SiS, 32D7=ACDC, 0EEF=EETI), 전체화면 터치 테스트(8×6 격자, WM_TOUCH, R/F2/Esc) |
| disk_view.py | 디스크 스캔 엔진(_DSScan), 트리맵 레이아웃, 크기 포맷, 보호 폴더 이름 목록(_DS_GUARD, _DS_BOOT), 백그라운드 작업(_DSWork) |
| disk_tab.py | 디스크 탭 UI: 드라이브/폴더 선택, 지도+목록, 큰 파일 검색(최대 200개, 100개/페이지), 위치 열기, 복사 |
| cleanup.py | 임시파일 후보 판정(확장자·차단 확장자·파일 헤더·속성), 기간 필터(_CL_AGES), 휴지통 보내기(SHFileOperation 계열) |
| cache_scope.py | Chrome/Edge/Firefox 캐시 경로, 브라우저 실행 여부 확인(실행 중이면 건너뜀) |
| batch_temp.py | 일괄 영구 삭제 엔진(_CLBatch), 파일 독점 열기 후 삭제 |
| batch_ui.py | 일괄 정리 미리보기/확인 창 |
| clean_tab.py | 임시파일 정리 탭 UI(검색, 페이지, 전체/페이지 선택, 휴지통, 일괄 정리) |
| package.py / combine.py | 빌드(위 참고) |
| test_*.py, checks/gui.py | 모의 Windows 단위 테스트, GUI 스크린샷 검사(Pillow+한글 폰트) |

## 정리 대상 kind 번호
0 사용자 Temp, 1 다운로드(휴지통만, 일괄삭제 없음), 2 IE INetCache\IE, 3 Chrome, 4 Edge, 5 Firefox.
경로는 SHGetKnownFolderPath로만 구하고 프로필 기준 기대 경로와 다르면 거부.

## 검증 한계
- 이 클라우드 환경엔 tkinter가 없어 단위 테스트를 아직 실행하지 못함(테스트들이 결합 소스를 exec하며 tkinter import 필요).
- 실물 Windows/프린터/터치패널/휴지통 동작은 원 제작 시에도 미검증으로 안내됨.

## 기능 추가 시 체크리스트
1. src만 수정, 접두어 규칙 유지, 새 파일은 combine.py에 추가.
2. 바이너리 쪽 root 속성 이름에 의존하는 부분은 tabs.py/fastprint.py 참고.
3. 테스트 갱신 후 실행(Tk 필요), 가능하면 checks/gui.py로 화면 확인.
4. `python src/package.py <이전 exe> <출력 exe>` → package.py 해시 목록에 이전 버전 해시가 있어야 함.
5. 새 결과 해시를 다음 빌드를 위해 기록.

## v2 (2026-12-18) 변경 내역
작업 폴더 `v2-work/`(v1-release는 그대로 둠), 배포물 `v2-release/`(EXE, ZIP, 화면 2장).
- v2 EXE SHA256 `1a4a0327…bfdb` → package.py에 `V2` 상수로 추가. v2 EXE를 입력으로 다시 빌드하면 같은 결과가 나옴(결정적).
- **창 크기(shell.py):** 기본 800×600, 화면이 작으면 `min(800,sw)`×`min(600,sh-70)`. 항상 `_UI_SHORT`(작은 화면 배치). minsize 760×500.
- **새 파일 disk_safety.py**(combine 순서: disk_view 다음): `_DSSafety`가 스캔 트리를 읽기 전용으로 분류.
  - 시스템 = 보호 이름(_DS_GUARD) 최상위 폴더(사용자 컨테이너 `_DS_HOME` 제외, 대신 그 안의 AppData는 시스템) + 스캔 루트의 부팅 파일, 내부의 정리 가능분은 뺌.
  - 정리 가능 = `_cl_root(kind)` 위치(0 Temp·2 IE는 하위 폴더 포함, `_cl_batch_dir`와 같은 폴더 이름 규칙 / 1 다운로드 최상위만 / 3·4·5 브라우저 프로필 캐시 폴더)에서 `_cl_batch_ext`·`_cl_ext(…,1)` 이름 규칙에 맞는 파일 합계. 헤더·속성·사용 중·기간 검사는 안 하므로 **상한 추정치**("최대 약").
  - `kind_of(item)` 0 삭제 금지 / 1 확인 필요 / 2 정리 가능, `inside(item)` 폴더 안 정리 가능 바이트, `segments(vol)` 막대 구간.
  - `_ds_types(folder)` 확장자별 6분류(영상, 사진, 문서, 설치파일, 압축·백업, 기타). `_ds_view(..., ftype)` 큰 파일을 종류로 거름.
- **disk_tab.py:** 상단 막대 = 용도별 누적 막대 + 범례 + "정리하면 최대 약 ○ 확보" + `정리하러 가기`(shell이 `disk.goto_clean`으로 탭 3 선택). 지도·목록 색 = 안전도(`_DS_SAFE_FILL`), 초록 배지 "정리 가능", 폴더 안 정리분 태그. 표 열 "보호"→"구분". 모드 2 "종류별"(지도 영역 전체에 막대, 누르면 모드 1+tfilter).
- 분류는 스캔 워커에서 s.run() 직후 실행. 실패하면 `safety=False`로 두고 스캔 결과는 그대로 보여줌. 디스크 탭에서 삭제 경로는 추가하지 않음.
- 테스트: `src/test_disk_v2.py`(7개) 추가, `checks/gui.py`에 v2 검사(사용자 프로필 가상 데이터, 정리 예상, 종류별, 창 크기) 추가.

## 테스트 환경 메모 (이 클라우드 컨테이너)
- `apt-get update && apt-get install python3-tk python3-pil fonts-noto-cjk` → 시스템 python3.12 + Tk 8.6(한글 렌더 OK). `xvfb-run`으로 실행.
- `uv python install 3.14` → Tk 9.0 포함(Xft 없음, 한글 깨짐). 로직·런타임 호환 확인용. Pillow는 venv에 pip 설치.
- v2 기준 단위 테스트 7종 + test_touch + checks/gui.py(3.12, 3.14, 패키지 EXE 소스 검증 포함) 모두 통과. 실제 Windows 실행은 미검증.

## v3 (2026-12-18) 변경 내역 — 장치 관리자 버튼
작업 폴더 `v3-work/`(v2-work를 복사), 배포물 `v3-release/`(EXE, ZIP). v1·v2 폴더는 그대로.
- v3 EXE SHA256 `4d5ee4c6…d9f0` → package.py에 `V3` 상수로 추가(입력 허용 목록에도 추가). v2 EXE 입력으로 다시 빌드하면 같은 결과(결정적).
- **원인(바이트코드 확인):** 바이너리의 `PrinterTester.open_device_manager`는 `subprocess.Popen(["mmc.exe","devmgmt.msc"])`, OSError면
  `messagebox.showerror("장치 관리자","장치 관리자를 열 수 없습니다. Windows에서 다시 시도해 주세요.")`. Windows 11에서 mmc.exe는 승격이
  필요해 CreateProcess가 740(ERROR_ELEVATION_REQUIRED)로 실패하는 것으로 추정. 바이너리 안 참조는 build_ui의 버튼 하나뿐(숨겨진 기존 화면).
  디스어셈블은 uv의 python 3.14로 marshal.loads + dis만 함(실행 안 함).
- **새 파일 devmgr.py**(combine 순서: fastprint 다음, tabs 앞, 접두어 `_dm_`): `_dm_shell_execute`가 워커 스레드에서
  CoInitializeEx(STA|DISABLE_OLE1DDE) 후 ShellExecuteExW("open","devmgmt.msc", SEE_MASK_NOASYNC|FLAG_NO_UI)를 호출, 0 또는 오류 코드 반환.
  ctypes 실패 시 os.startfile로 대체. `_dm_open(root)`는 Tk 스레드에서 상태 문구 표시 → 스레드 시작 → after(150)로 결과 확인.
  1223(승인 취소)은 상태 문구만, 그 외 실패는 Win+X 안내·PC 정책 언급 메시지박스(오류 코드 포함). 진행 중 재클릭 무시(`root._dm_busy`).
  `_dm_install(root)`가 클래스 메서드(있을 때)와 인스턴스 속성을 둘 다 교체. shell.py `_ui_mainloop`에서 _UIShell 생성 전에 호출.
  tabs.py 버튼은 `lambda:root.open_device_manager()`(늦은 바인딩).
- 테스트: `src/test_devmgr.py`(7개, ShellExecuteExW·ole32 모의, SHELLEXECUTEINFOW 크기 112 확인), `checks/gui.py`에 버튼 검사 추가.
  3.12(Tk 8.6)와 3.14 모두 통과, 기존 테스트·gui.py(소스 및 패키지 EXE) 통과. 실제 Windows 11 실행은 미검증.

## v4 (2026-12-18) 변경 내역 — 장비확인 탭
작업 폴더 `v4-work/`(v3-work를 복사), 배포물 `v4-release/`(EXE, ZIP, 화면 1장). v1~v3 폴더는 그대로.
- 사용자 요청: 터치패널 탭을 '장비확인' 탭으로 바꾸고, 아임유(imupos.com)와 빅솔론(kr.bixolon.com/mall) 장비를 목록에 넣어 현재 PC가 어떤 장비인지 표시.
- v4 EXE SHA256 `5b0eeb7b9d6031a097579757dd26b5f32a99a29e3c9816fd8a775cbb049cb3e1` → package.py `V4` 상수. v3 EXE 입력으로 다시 빌드하면 같은 결과(결정적).
- **새 파일** (combine 순서: devmgr, device_data, device_id, tabs, device_tab, …, 접두어 `_di_`)
  - `device_data.py`: `_DI_MODELS` 89개(아임유 POS·키오스크·주변기기, 빅솔론 몰 POS·키오스크, 빅솔론 프린터). 필드: codes, os, cpu, screen, res, touch(VID), com, printer, smbios, usb, source, note.
    **smbios는 전부 비어 있음**(실측값이 없어서 만들지 않음). 사양 출처는 각 행 source에 기록. 조사 메모: `.task-notes/cmsg_016Ni…/working-notes.md`.
  - `device_id.py`: `_di_collect()` = 레지스트리(HARDWARE\DESCRIPTION\System\BIOS, CentralProcessor\0, Windows NT\CurrentVersion, DEVICEMAP\SERIALCOMM, Control\Print\Printers) + EnumDisplayDevicesW/EnumDisplaySettingsW + SetupAPI 장치 기록(`_tp_device_records`). 부분마다 try/except, 오류는 info["errors"].
    `_di_match(info)` 판정: SMBIOS에 모델 코드(짧은 코드·숫자 없는 코드는 브랜드 토큰 필요) → 2 확인. USB VID+PID → 2, VID만 → 1. 프린터 종류는 Windows 프린터 이름의 모델 코드로 2. 그 외 본체는 점수(CPU +3·불일치 제외, 해상도 ±2, 터치 VID +2/−1, COM 개수 ±1)로 4점 이상·근거 2개 이상이면 1 후보. Android(os≠Windows)는 판정 안 함.
    `_di_report()`가 복사용 원래 값 텍스트를 만듦.
  - `device_tab.py`: `_UIDevice`(shell의 `self.touch` 이름 유지). 결과 카드 + 보기 4개(판정 근거, PC 정보, 터치 IC, 장비 목록) + 전체 화면 터치 테스트·다시 검색·PC 정보 복사.
- **수정:** tabs.py `_UITouch` 제거, shell.py 탭 이름·클래스, touch_addon.py `_tp_device_records()` 분리 및 `_TP_KNOWN`에 `222A` ILITEK(아임유 드라이버 목록 근거) 추가, combine.py 순서, package.py V4.
- 테스트: `src/test_device.py`(13개; 구조체 크기 DEVMODE 220/DISPLAY_DEVICE 840은 Windows 크기로 재구성해 확인), `checks/gui.py`에 장비확인 탭 검사(가상 PC 정보). 3.12(Tk 8.6) 전체 통과, 3.14 컴파일·test_device 통과, 패키지 EXE 소스 검증 통과. 실제 Windows·실물 장비는 미검증.
- **다음 개선 포인트:** 사용자가 실제 장비에서 'PC 정보 복사' 값을 보내 주면 해당 행 `smbios`(SystemManufacturer/SystemProductName 등)와 `usb`를 채워 '확인'으로 바꿀 수 있음.

## v5 (2026-12-18) 변경 내역 — 실측 J100 / J200, 200·250 시리즈 모델별 사양
작업 폴더 `v5-work/`(v4-work를 복사), 배포물 `v5-release/`(EXE, ZIP, 화면 1장). v1~v4 폴더는 그대로.
- v5 EXE SHA256 `20843a97739c8fe99d93db3d9fcd895232547be9a56c010c71eed6c9d564bdf3` → package.py `V5` 상수. v4 EXE 입력으로 빌드, v5 EXE로 다시 빌드해도 같은 결과.
- **실측 장비(사용자가 보낸 'PC 정보 복사', 사용자 말 "J100 이나 J200")**: SMBIOS O.E.M / EIBD-SGA(제조사·제품·보드), BIOS American Megatrends 5.6.5 01/15/2019,
  CPU Celeron J1900, Windows 10 Enterprise 2016 LTSB, 1024×768, COM1–6, 터치 EETI 0EEF:0001. `device_data.py`의 "J100 / J200" 행에 smbios·bios·cpu·res·touch·com 모두 넣음.
  **판정 규칙 변경(device_id.py)**: smbios 행은 모든 쌍 일치 + cpu/res/touch/com 일치여야 2 확인. 보드만 맞고 나머지가 다르면 1 후보와
  "같은 보드(...)지만 ... 다름: 다른 업체 장비일 수 있음"(EIBD-SGA는 범용 보드일 수 있어서). 영수증 프린터 드라이버 없음은 불일치로 보지 않음.
  `verdict` 필드를 요약 맨 앞에 표시.
- **J100 vs J200 결론**: J100 가능성이 높음(중간 정도 확신). 근거는 아임유 드라이버 목록뿐: "[J100] eGalaxTouch"(EETI) vs "[J200] SiWTouchDaemon"(SiS 정전식).
  T100도 eGalax. 200·250 시리즈 페이지(브라우저로 사양 탭 확인)에는 J100·J200·J1900 모델이 없음(현재 N95·N150·N97·Core 13세대·RK3288) → 이전 모델.
- **200·250 시리즈**: 페이지의 모델별 사양 탭을 행 하나씩으로 교체: NA/NT/N/S(W)RL/N-W/A-200, NA/NT/N/S(W)RL/N-W/A-250, 드라이버 목록 근거 E-200/E-250.
  NA-250은 사용자 사양표도 출처. 터치 IC는 사양표에 없어 드라이버 목록 기준(ACDC, S 시리즈 SiS). 모두 smbios 없음 → 후보까지만. 총 94개(아임유 53).
- 테스트: `test_device.py` 23개(사용자 붙여넣기 원문 그대로 모의, J1900 장비에 시리즈 행이 후보로 안 걸리는지, 시리즈 사양·후보 판정), `checks/gui.py`에 실측 장비 '확인' 단계.
  3.12 전체 통과, 3.14 컴파일(빌드 중) 통과. 실제 Windows·실물 장비 재검증은 안 함.
- 다음: 200·250 시리즈 실물의 'PC 정보 복사' 값이 오면 해당 행 smbios를 채워 '확인'으로. J100인지 J200인지는 실물 라벨이나 터치 드라이버로 확정 가능.

## v6 (2026-12-18)
- 작업: `v6-work/` (v5-work 복사), 배포: `v6-release/`. v5 EXE에서 빌드, SHA256 49a7ab83169b0d37241aa36f3d180a94cb1b1a7b5c636b67b8ba91e14079eeae (package.py `V6`). v5 EXE·v6 EXE 어느 쪽에서 다시 빌드해도 같은 해시.
- **실측 장비 = J100 (사용자 확인, 02:28 메시지 "아까 실측정보는 J100으로")**: "J100 / J200" 행 이름을 "J100"으로, codes는 J100만, source에 "사용자 확인" 기록, J100/J200 추정 verdict 삭제.
  드라이버 목록만 있던 별도 "J100" 행은 이 행에 합침(이름 중복 방지). "J200 / J250 시리즈" 드라이버 행은 그대로. 판정 규칙은 v5와 같음.
- **ARC POS (arcpos 사양 탭 5개)**: ARC-V(M)+CUBE(1200×1920 세로), ARC-H(M)+CUBE(1920×1200 가로), CUBE 본체(J6412, RS232×3), ARC-H(A)(Android, RK3568), IHUB 100(허브, os 기타).
  ARC-V(M)·H(M)는 모니터만 있어서 CPU·COM은 CUBE 값(J6412, 3). 해상도는 (긴 변, 짧은 변)이라 V(M)·H(M)는 판정상 구분 안 됨(모델명이 본체 정보에 있으면 확인).
- **200B·250B (250b 사양 탭 6개)**: N-250B/N-200B(N97), S-250BRL/S-200BRL(Core i3-1315U/i5-1335U/i7-1355U), E-250B/E-200B(J6412). 공통 21.5" 1920×1080, PCAP 10, 시리얼 6.
  '250'은 스탠드 앞 공간형(524×262×390), '200'은 524×251×386. 터치 IC는 사양표에 없어 비워 둠. smbios 없음 → 후보까지만.
- **250 시리즈**: 사양 탭 6개(NA/NT/N/S(W)RL/N-250W/A-250) 다시 확인, v5에 모두 있음. 변경 없음.
- 총 99개(아임유 58, 빅솔론 41). `test_device.py` 28개(V6Pages 5개 추가), `checks/gui.py` J100 단계. python3.12 + xvfb 전체 통과. 실제 Windows·실물 재검증 안 함.

## v7 (2026-12-18) — GitHub 자동 업데이트, 장비 목록 JSON
작업 `v7-work/`(v6-work 복사), 배포 `v7-release/`(EXE, ZIP, 화면 1장, `github/`에 릴리스용 sinsin-test.exe·release-notes.md).
저장소에 올릴 파일은 `github-repo/`(git은 공유 폴더에서 소유권 오류가 나서 올릴 때 /home 쪽에 복사해 커밋).
- v7 EXE SHA256 `44b4609e21c0150d5fcc3967071df2ff8cdc706e5d76664b0dd2ed5d33b54d6a` → package.py `V7`. v6·v7 EXE 어느 쪽에서 빌드해도 같은 해시.
- **장비 목록 → `data/devices.json`** (format 1, data_version 1, min_app 7, brands, models 99개; 기본값 필드는 생략). combine.py가 이 파일을
  `_DI_BUILTIN_JSON` 문자열로 넣고, device_data.py가 `_di_parse_doc`(타입·길이·크기 2MB 검사, 모르는 키 무시, 실행 안 함)로 읽어
  `_di_use(parsed, source)`가 `_DI_MODELS`/`_DI_BRAND`를 제자리 교체. v6 Python 행과 완전히 같음을 확인.
- **새 파일 updater.py**(combine 순서: clean_tab 다음, shell 앞, 접두어 `_up_`). `_UP_VERSION=7`, 저장소 `good43381/sinsin-test`(main), 자산 이름 `sinsin-test.exe`.
  - 받기: urllib + 기본 SSL, 허용 호스트만(리다이렉트도 검사). Windows에서 SSL 오류면 WinINet(ctypes)으로 재시도(오래된 루트 인증서 대비).
  - 프로그램: releases/latest → 태그 숫자 비교 → 묻기(askyesno) → `<exe>.new`로 받기 → 크기·SHA256(릴리스 설명 `SHA256:` 줄, GitHub `digest`와 교차)·MZ 확인 →
    `<exe>`→`.old`, `.new`→`<exe>`(실패 시 되돌림) → `PYINSTALLER_RESET_ENVIRONMENT=1`로 새로 실행 → 다음 실행 때 .old 삭제(재시도).
    쓰기 권한 없으면 안내 후 릴리스 페이지 열기 제안. 프린터 테스트 중에는 묻지 않고 기다림. 자동 확인은 frozen+Windows에서만, 켜고 1.5초 뒤.
  - 장비 데이터: raw.githubusercontent.com의 data/devices.json, data_version이 높으면 묻지 않고 바로 `_di_use` + 장비확인 탭 다시 판정,
    `%LOCALAPPDATA%\신신엠엔씨-테스트\devices.json`에 저장(다음 실행 때 내장보다 높으면 `_up_load_cache`가 먼저 씀).
- **UI:** 제목 옆 `v7`, 장비확인 탭 맨 아래 “프로그램 v7 · 장비 데이터 v1 (프로그램 내장)” + `업데이트 확인` 버튼(프로그램+데이터 즉시 확인, 결과 창).
- **tools/**: `release.py`(EXE 소스 검증, 내장 버전=태그 확인, dist/sinsin-test.exe + release-notes.md, `--publish`면 gh), `check_data.py`.
- 테스트: `src/test_update.py` 30개(새 버전/같음/오프라인/해시 불일치/이름 바꾸기 실패/되돌림/권한/재시작/정리/WinINet/데이터·캐시/UI), `checks/gui.py` v7 단계.
  python3.12+Tk 8.6 전체 131개 통과, 3.14 test_update·test_device 통과, 패키지 EXE 소스 검증 통과. 실제 Windows에서 업데이트 교체·재시작은 미검증.
- 이 클라우드의 프록시는 붙이지 않은 저장소의 api.github.com 요청을 403으로 막음(코드 문제 아님). 저장소를 만든 뒤 실제 릴리스로 확인할 것.

### v7 배포 결과 (2026-12-18)
- 공개 저장소 good43381/sinsin-test (main 27c8961, 55개 파일), 릴리스 v7 (자산 sinsin-test.exe, SHA256 44b4609e…4d6a).
- 실제 저장소로 확인: 장비 데이터 v1(99개) 받기, v6 기준 업데이트 "newer" 판정, 실제 다운로드와 SHA256 일치.
- 이 작업 환경에서는 저장소 생성과 릴리스 생성이 막혀 있어 사용자가 웹에서 직접 만듦. 다음 릴리스도 웹에서 만들고, 자산 이름이 sinsin-test.exe인지 꼭 확인(채팅에서 받은 파일은 .bin으로 저장될 수 있음).
- 업데이트 시험용 파일 (2026-12-18): v7-updatetest/업데이트시험용-v6표시.exe (v7과 같고 _UP_VERSION=6만 다름, SHA256 10677977…1398). 실제 Windows에서 v7 릴리스로 바뀌는지 보는 용도. 릴리스로 올리면 안 됨(tools/release.py가 거부).
- 장비 데이터 v2 (2026-12-18, 저장소 커밋 e6563a3): 실측 장비 아임유 250 시리즈 N-250 (BIOSTAR Group / EIN97-SIC, BIOS 5.27 06/20/2024, N97, 1024×768, COM 6, SiS 터치 0457:15BD). 데이터만 바뀜, v7 이상은 켤 때 반영. v7-work/data에도 반영돼 다음 빌드에 내장됨.

## 장비 데이터 v3 (2026-12-18) — 실측 장비만 남김
- 사용자 요청("기존등록된 장비데이터는 다제거해줘 실측하고 하나씩넣으려고해"): 저장소 data/devices.json을 v3으로, 실측 2개(아임유 J100, 250 시리즈 N-250)만 남기고 97개 삭제. 커밋 abf15f7(데이터), 2616fb6(테스트). 프로그램 빌드 없음.
- 확인: v7 EXE 실제 소스로 v3을 받으면 목록이 2개로 바뀌고 캐시 저장, 다음 실행 때 캐시가 내장 99개보다 먼저 쓰임. 실제 raw.githubusercontent.com에서 v3 받기 확인. 인터넷에 한 번도 안 붙은 v7 PC는 그때까지 내장 99개를 씀.
- v7은 models가 빈 목록이면 거부함 → 2개까지 지우려면 v8 빌드가 필요(빈 목록 허용).
- 테스트: 판정 규칙 테스트(test_device)와 checks/gui.py는 이전 전체 목록 src/fixture_devices_v2.json으로 확인. test_update는 data 파일 개수 기준. v7-work·github-repo 반영.
- v8-work/: 장비 이름 등록 기능 시안. 사용자가 취소("따로 기능으로넣지말고") — 쓰지 않음, 빌드·릴리스 안 함.
- 장비 데이터 v4 (2026-12-18, 커밋 d188614): 사용자 실측 "빅솔론 키오스크"(모델명 미확인) 추가 → maker 빅솔론, name 키오스크(화면에 '빅솔론 키오스크'). 일반 보드(OEM / Default string)라 smbios에 SystemVersion 1.0·BIOSVendor·BIOSReleaseDate 04/11/2023까지 넣어 확인 조건으로 씀 + J4125, 1920×1080(세로), ACDC, COM 6. usb는 안 넣음(ACDC 32D7:0001은 다른 장비도 씀). BIOS 업데이트되거나 CPU 다르면 후보. v7 EXE 소스+실제 저장소로 확인: 사용자 보고서 확인, J100·N-250 그대로 확인, To-be-filled N95 PC는 없음.
- 사용자 화면의 '0개'는 판정 근거 탭의 일치 개수(장비 목록 탭은 '등록 N종'), 버그 아님.
- 장비 데이터 v5 (2026-12-18, 커밋 7f97327): 사용자 말 모델명 'K1키오스크' → 빅솔론 키오스크 이름을 'K1 키오스크'로(판정 조건 그대로). test_update.py 캐시 테스트는 내장 버전+1로 시험하게 바꿈(내장 데이터가 v5가 되며 고정값 5가 깨짐). 실제 저장소 받기로 확인.
- 장비 데이터 v6 (2026-12-18, 커밋 577e149): 사용자 실측 '빅솔론 K1키오스크 신버전' → 'K1 키오스크 (신버전)' 추가. smbios Default string/MiniPC/AMI International/BIOS 날짜 06/11/2025, N100, 세로 1080×1920, ACDC, COM6. BIOS 버전 5.27은 N-250과 같지만 본체·CPU·날짜가 달라 서로 확인으로 섞이지 않음(N-250 보드+N100, 신버전 보드+N97, 옛 K1 값+N100 모두 후보). 실제 저장소 받기로 확인.

## v7 32비트판 (2026-12-18) — 32비트 Windows(J-200S, Win10 LTSB 2016 32비트)용
작업 `v7-x86-work/`(v7-work 복사 + 아래 변경), 배포 `v7-x86-release/`(신신엠엔씨-테스트-32비트.exe, ZIP). 64비트 v7 폴더는 그대로.
- 32비트 EXE SHA256 `49472ef806efa46667917e29e608bdf22ce1d77deb886585fdf10853d8e2b7b1` (10,693,299 바이트).
- **만드는 법:** `python tools/build_x86.py <64비트 v7 exe> <출력>` (pefile 필요, uv 3.14 venv 사용). package.build로 지금 src를 넣은 64비트 EXE를 만든 뒤,
  바이트코드 항목(프린터 모듈·PyInstaller 로더·PYZ·base_library.zip)은 그대로 두고 네이티브 파일만 `x86-parts/`의 32비트 파일로 바꿈.
  부품: NuGet pythonx86 3.14.7(공식, tkinter 없음) + python-build-standalone 3.14.6 i686의 _tkinter·Tcl/Tk 8.6.14(데이터 `_tcl_data`·`_tk_data`·`tcl8`)
  + PyInstaller 6.22.2 32비트 runw.exe(64비트 v7이 6.22.2 runw.exe임을 섹션 해시로 확인). 아이콘·매니페스트는 64비트 EXE에서 새 .rsrc 섹션으로 복사. 출처·해시 `x86-parts/SOURCES.txt`.
  python.org는 이 환경에서 막힘. Tk 9 → 8.6으로 바뀜(로직 테스트는 원래 3.12+Tk 8.6에서 돌림).
- **src 변경(64비트 동작은 그대로):** updater.py `_UP_X86`(포인터 4바이트), 32비트면 자산 `sinsin-test-x86.exe`와 설명의 `SHA256-x86:` 줄만 씀(없으면 GitHub digest). 64비트 v7이 쓰는 정규식은 `SHA256-x86:` 줄을 무시함(테스트로 확인).
  제목 옆 "v7 · 32비트", 장비확인 아래 "프로그램 v7 (32비트)". cleanup.py·batch_temp.py의 "64비트에서 실행해 주세요" 검사를 32비트도 허용(호출하는 COM·파일 API는 32비트에서도 구조가 같음; SHFILEOPSTRUCT 같은 pack(1) 구조체는 안 씀).
  ctypes 점검: SetupAPI SP_DEVINFO_DATA(28), SHELLEXECUTEINFOW(60), TOUCHINPUT, PROCESSENTRY32W, DEVMODE 모두 32비트에서 자연 정렬로 맞음. SetWindowLongPtrW 없으면 SetWindowLongW로 대체(기존 코드).
- 테스트: `src/test_x86.py` 7개 추가, 전체 110개 통과(python3.12+Tk 8.6), checks/gui.py를 32비트 EXE 소스로 통과, 32비트 표시 화면 확인.
  Wine은 이 컨테이너에서 시작하자마자 죽어서 실제 실행 시험 못 함. **실제 32비트 Windows에서는 미검증.**
- 지금 릴리스 v7에는 x86 자산이 없으므로 32비트판은 프로그램 업데이트를 안내하지 않음(장비 데이터는 바로 받음).
- **다음 릴리스(v8) 제안(코디네이터 확인 필요):** 자산 두 개 `sinsin-test.exe`(64비트) + `sinsin-test-x86.exe`(32비트), 설명에 `SHA256: <64비트>`와 `SHA256-x86: <32비트>` 줄. tools/release.py에 x86 지원 추가 필요.

## v8 (2026-12-18): 32비트 한 파일로 모든 PC
- 위 'v7 32비트판'의 두 자산 안(sinsin-test-x86.exe)은 폐기. 사용자 요청 "32비트나 64비트나 확인하고 바로실행되면 좋을거같고 프로그램실행시 장비확인에 업데이트 확인은 바로한번 진행되도록해줘".
- 작업: v8-32bit-work/ (v7-x86-work 복사). 빌드 `python tools/build_x86.py v7-release/github/sinsin-test.exe output/신신엠엔씨-테스트.exe` (pefile 필요).
- 배포: v8-release/. SHA256 3981c179…5068097 (package.py V8). 자산 이름 그대로 sinsin-test.exe.
- 변경: updater _UP_VERSION=8·자산 하나·`_up_exe_bits`로 받은 파일 machine 검사, disk_view `_ds_wow64/_ds_os_bits/_ds_fsredir_off`(스캔 스레드만),
  device_id `_DI_KEY_VIEW=0x0100`·info["os"] 끝에 "· N비트", shell 켤 때 300ms 뒤 확인, updater.result를 장비확인 아래 표시.
- 테스트: src/test_v8.py 추가, test_x86.py 삭제, test_update v9 기준. 118 OK, gui.py PASS. 실제 Windows(32/64) 미검증.
- 장비 데이터 v7 (2026-12-18, 커밋 2cfa4f7): 사용자 실측 'J200기반 15인치 키오스크 J200' + '키오스크 버전으로 해줘' → maker 'J200', name '(키오스크 버전)'(화면 'J200 (키오스크 버전)'; 제조사 미확인이라 제조사 칸에 J200). O.E.M/ADMB-9100P, J1900, AMI 5.6.5 09/23/2021, 1024×768, COM6, 32비트 Windows. J100(EIBD-SGA)과 CPU·BIOS 번호·화면 같아 보드 이름으로 구분(날짜는 조건에 안 넣음). 터치 29BD:4101은 터치 IC 목록에 없어 조건에서 뺌. v7·v8 EXE 소스로 실제 저장소 받기 확인(v8 소스는 /tmp에서 v8-release EXE에서 추출).
- 장비 데이터 v8 (2026-12-18, 커밋 ec5c9e1): 사용자 말 '제조사는 아임유' → J200 maker 아임유, name 'J200 (키오스크 버전)'(화면 '아임유 J200 (키오스크 버전)'). 판정 조건 그대로. v7·v8 실제 저장소 받기 확인.

## v9 (2026-12-21): 임시파일 위치 추가, IP 포트 직접 입력, PC IP·방화벽
- 사용자 요청 4개: 참고 프로그램 임시파일삭제.exe(참고-임시파일삭제/분석.md)와 같은 위치를 임시파일 탭에, IP 프린터 포트 직접 입력(목록 아래), 장치 관리자 버튼 가운데 + 오른쪽 PC IP, IP 오른쪽 방화벽 상태(확인만).
- 작업 v9-work/(v8-32bit-work 복사), 배포 v9-release/. 빌드 `python tools/build_x86.py ../v7-release/github/sinsin-test.exe output/신신엠엔씨-테스트.exe` (pefile 있는 python3.13 venv로 함; uv python 설치는 프록시에 막힘). SHA256 0fbe7f29…cf722 (package.py V9), 다시 빌드해도 같음. _UP_VERSION=9, 장비 데이터 v8 내장.
- 임시파일: kind 6 = Windows\Temp(_cl_root는 GetWindowsDirectoryW+"Temp"와 정확히 같을 때만, 나머지 Windows 경로는 계속 막음). kind 2 루트 = INetCache 전체(예전 INetCache\IE). 이미지(png/jpg/gif/webp)는 `_cl_ie_folder`(INetCache\IE, \Low\IE, \Content.IE5) 안에서만. `_cl_batch_ext(name,kind,folder)`로 폴더 인자 추가. INetCache 하위 폴더는 숨김·시스템·읽기전용 속성 허용(`_cl_dir_bad`). Windows Temp 목록 읽기 PermissionError → batch.admin=True, unavailable에 'Windows Temp (관리자 권한 필요)', 탭에 '관리자 권한으로 다시 열기'(ShellExecuteW runas, PyInstaller 환경변수 정리, 거절 코드 5면 안내만). 이름 규칙·사용 중 검사 등은 그대로(참고 프로그램처럼 전부 지우지 않음). disk_safety도 kind 6 반영.
- 프린터 모듈 바이트코드(xdis 6.3, magic 3627): start_ip_test는 `port=int(self.ip_port.get())`만, 범위 검사 없음, ip_port는 StringVar. → tabs.py `ip_print`가 '직접 입력'이면 1~65535 검사 후 ip_port에 숫자를 넣고 start_ip_test 호출, 바로 '직접 입력'으로 되돌림. 입력 칸은 숫자 5자리까지만 받음.
- 새 netinfo.py(접두어 _ni_, combine 순서 devmgr 다음): GetAdaptersAddresses(구조체 오프셋 32/64비트 테스트), 켜진 어댑터 IPv4·게이트웨이, 실패 시 socket 대체. 방화벽은 레지스트리 FirewallPolicy\{Domain,Standard,Public}Profile\EnableFirewall + 정책 키 우선(64비트 보기, KEY_READ만), MpsSvc 상태는 QueryServiceStatus. 클릭하면 자세히. 프린터 탭 열 때·F5에 새로 읽음.
- 테스트 136개(test_v9.py 16개 추가, test_batch/scopes/roots/update/v8 수정) OK, checks/gui.py 소스·EXE 소스 PASS. 실제 Windows 미검증.
- 저장소: 커밋 bdffffe(로컬)는 push 못 함(이 세션 git 프록시 403, add_repo가 auto mode에 거부). v9-release/v9-커밋.bundle·.patch에 보관.
- v9 수정 (2026-12-21 01:27, 사용자 말 "이번에 추가된 3개폴더는 지워도 상관없는폴더라 지우는걸로해주면되"): kind 0·6·2(`_CL_WHOLE`)는 이름 규칙 없이 모든 파일이 후보(`_cl_batch_ext`→"file", `_cl_plain_name`만 검사, 헤더 검사 없음). 파일 속성은 숨김·시스템 허용, 읽기 전용·링크·클라우드는 제외(`_cl_file_mask`). 하위 폴더는 이름 규칙 없이 들어가되 `_MEI*`(실행 중 PyInstaller, 이 프로그램 포함)와 링크는 제외(`_cl_batch_dir(base,folder,kind)`). 일괄 정리 후 비게 된 하위 폴더를 깊은 순서로 rmdir(`_CLBatch.prune`, 루트는 남김, 요약에 '빈 폴더 N개'). 사용 중 검사·기간 필터·확인창은 그대로. 다운로드·브라우저 캐시는 예전 규칙. `_cl_ie_folder`·캐시 이미지 규칙은 지움. 디스크 탭 추정도 같은 규칙.
- 다시 빌드 SHA256 7909327ef4ed2f8ab9d6be04b9962ea78e1ec385d0c315a35106e6fd2ecdd895 (package.py V9 교체; 이전 0fbe7f29… 빌드는 게시 안 됨). 테스트 138개 OK, gui.py 소스·EXE 소스 PASS. 로컬 커밋 4d6a12d(amend), push 안 함(사용자 "나중에올릴거야"), v9-release/v9-커밋.bundle·.patch 갱신.
- v9 추가 (2026-12-21 05:52, 사용자 말 "장비확인의경우 업데이트 확인버튼 프로그램 실행시마다 따로안눌러도 자동으로 적용하고 우측하단 버전정보랑 갱신시간 나오도록해줘"): 켤 때 자동 확인·데이터 즉시 적용은 v8부터 있음(frozen+Windows). 장비확인 아래 줄을 바꿈: 오른쪽 `verinfo` "프로그램 v9 · 장비 데이터 vN · 갱신 YYYY-MM-DD HH:MM"(없으면 '기록 없음'), 왼쪽 '다시 확인' 버튼 + 결과/데이터 출처. 갱신 시각 = GitHub 장비 데이터를 받은 마지막 시각, `%LOCALAPPDATA%\신신엠엔씨-테스트\checked.txt`(`_up_load_checked/_up_save_checked`)에 저장해 오프라인 시작에도 보임. 새 프로그램 버전 설치는 여전히 물어봄(사용자에게 묻는 중). 빌드 SHA256 6a174cf56ee7898cf68b972512fc8f8043bb4f8f9df98b7f38cb9bb8249a2891 (V9 교체), 테스트 140개 OK, gui.py 소스·EXE PASS. 로컬 커밋 e3d7bcf(amend), bundle·patch 갱신, push 안 함.
- v9 추가 (2026-12-21 05:58, 사용자 말 "바로 변경하는걸로해줘"): `_UPUpdater.offer`에서 askyesno 없앰 → 새 버전이면 바로 install(받기·크기·SHA256·32/64비트 확인·교체·재시작). 프린터 시험 중이면 5초마다 기다림, 같은 실행에서 같은 태그는 한 번만. 쓰기 권한이 없을 때만 여전히 '릴리스 페이지를 열까요?' 물음. v8은 v9를 받을 때 한 번 물음. 빌드 SHA256 b71bccf529f2a1de7941434431c16e20a5eedcc3eaa5921bea11d77167829710 (V9 교체), 테스트 141개 OK, gui.py 소스·EXE PASS. 로컬 커밋(amend), bundle·patch 갱신, push 안 함.
- v9 최종 (2026-12-21 06:10): 다른 스레드가 저장소에 장비 데이터 v9·v10을 올려서(b324cda, PS 키오스크 → PS플러스) v9-work/data/devices.json을 v10으로 바꾸고 다시 빌드. SHA256 501e1f53cb187da4593be4a07e75109c5860d78db2bf89e2cef185f14e2509bb (V9 교체). 로컬 커밋을 origin/main(b324cda) 위로 rebase → a1ee941, bundle은 b324cda..main. 테스트 141개 OK, gui.py 소스·EXE PASS.
- v9 소스 push 완료 (2026-12-21 06:17, 사용자 말 "v9 릴리즈해줘"): add_repo(push) 허용됨 → main b324cda..a1ee941. 릴리스 생성 API는 "not permitted for this session type"(403) → 사용자가 웹에서 직접 게시해야 함(태그 v9, 대상 main, 자산 sinsin-test.exe, 설명 = v9-release/github/release-notes.md).

## v10 (2026-12-21): 장비확인 안에 USB 체크 보기
- 사용자 요청(06:53): "장비확인에 usb 체크 탭을따로만들고 연결되어있는 usb장치에대한 정보를 띄워죠". 상태·드라이버 이름·제조사·버전·날짜, 확인만(설정 변경 없음). 예전에 꽂았다 뺀 장치는 넣지 않음(사용자는 '연결되어 있는' 장치를 말함).
- 작업 v10-work/(v9-work 복사), 배포 v10-release/(EXE, ZIP, 화면 2장, github/에 sinsin-test.exe·release-notes.md). 빌드 `/tmp/bvenv/bin/python tools/build_x86.py ../v7-release/github/sinsin-test.exe output/신신엠엔씨-테스트.exe`(pefile venv는 매 세션 새로 만들어야 함). SHA256 57f15191717260863367b1bb93fd830365d42efba43ccc5ac9a00bd90e276a6a (package.py V10, 입력 허용 목록에도 추가; 이전 빌드 9687cc2f…·e4a81841…·1d7cbf40…는 버림), 다시 빌드해도 같음. 32비트(0x14C), _UP_VERSION=10, 장비 데이터 v10 내장.
- **새 파일 usb_check.py**(접두어 `_ub_`, combine 순서 device_id 다음·tabs 앞). 새 import 없음(frozen EXE에 없는 모듈을 쓰면 통합 화면이 통째로 실패하므로 uuid 대신 바이트 상수).
  - `_ub_read_nodes()`: SetupDiGetClassDevsW(PRESENT|ALLCLASSES)로 모든 장치 노드, SPDRP 0/1/2/4/7/9/11/12/13, SetupDiGetDevicePropertyW(DEVPKEY_Device_BusReportedDeviceDesc, 없으면 생략), cfgmgr32 CM_Get_DevNode_Status(상태·문제 코드)·CM_Get_Parent.
  - `_ub_build(nodes,driver_of)`: 부모를 따라 올라가 가장 가까운 'USB\' 물리 장치(&MI_ 인터페이스·ROOT_HUB 제외)에 묶음 → 장치 한 줄 + 구성 요소(인터페이스·HID·USBPRINT·USBSTOR·볼륨). 종류는 구성 요소 클래스 우선순위(COM 포트>프린터>터치>키보드>마우스>저장장치…>허브). 상태는 가장 나쁜 구성 요소(DN_HAS_PROBLEM: 28 드라이버 없음·22 사용 안 함·그 외 '오류 N', 시작 안 됨). 드라이버는 Control\Class\<SPDRP_DRIVER 키>의 ProviderName·DriverVersion·DriverDate(M-D-YYYY→YYYY-MM-DD)·InfPath를 `_di_reg_values`(KEY_READ|64비트 보기)로 읽고, 대표 드라이버는 Microsoft·표준이 아닌 제공자 우선. 정렬: 문제 → 확인 필요 → 정상, 허브는 맨 뒤. VID 이름표 `_UB_VENDOR`(확실한 것만).
  - `_ub_detail`(자세히 창·복사), `_ub_report_lines`(PC 정보 복사에 추가), `_ub_counts`(허브 뺀 장치 수, 문제, 확인 필요).
- `_di_collect`에 `info["usbcheck"]=part("USB 장치",_ub_collect)`(실패해도 나머지 판정은 그대로, 읽기 오류 줄에 남음). `_di_report` 끝에 USB 체크 줄.
- device_tab.py: 보기 5번째 'USB 체크'(트리 표: USB 장치 / 상태 / 종류 / VID:PID / 드라이버, ▶로 구성 요소 펼침, 문제 장치는 펼친 채 빨강, 사용 안 함 주황), 선택 시 아래 줄에 제조사·위치(허브 N · 포트 N)·INF, 더블클릭/Enter → 자세히 창(Text, 복사·닫기). 오른쪽 위 '장치 N개 · 문제 N · 확인 N'. PC 정보 보기에 'USB 체크' 요약 줄.
- 테스트: src/test_v10.py 16개(노드 묶기·종류·상태·드라이버 선택·날짜·위치·리포트, setupapi/cfgmgr32 모의로 리더 확인, 실제 Tk 탭), test_update·test_v8 버전 기대값 v10/v11로. 전체 157개 OK(python3.12+Tk 8.6), checks/gui.py 소스·EXE 소스 PASS(USB 단계 추가, 화면 bigdeviceusb*.png). 실제 Windows(32/64)와 실제 USB 장치로는 미검증.
- 남은 일: 소스 push와 릴리스 v10 게시는 사용자가 말할 때까지 안 함(v9 게시 여부도 아직 모름). 저장소 소스는 v9(a1ee941) 기준.
- v10 추가 (07:05, 사용자 말 "금전함 열기 버튼이 COM프린터 탭옆으로 가면좋겠어"): tabs.py에서 '출력 시 금전함 열기' Checkbutton을 페이지 제목 줄 오른쪽에서 COM 프린터 카드 제목 줄('COM 프린터' 바로 오른쪽, 새로고침은 그대로 오른쪽 끝)로 옮김, 글자 13 굵게. 변수·root.cash_drawer_check 연결은 그대로. checks/gui.py에 위치·토글 검사 추가.
- v10 추가 (07:38, 사용자 말 "USB 체크에 COM 포트 연결된부분도 같이나오도록 해줘"): `_ub_port`(Enum\<inst>\Device Parameters\PortName을 `_ub_read_nodes`에서 Ports 클래스만 읽음, 없으면 이름의 '(COMn)'), USB 행에 com(여러 개면 'COM4, COM5'), USB에 속하지 않는 Ports 노드(COM만, LPT 제외)는 onboard 행(where: ACPI→본체, PCI→PCI 카드, ROOT/SWD→가상, 그 외 본체 외). 정렬: 문제 → USB → COM(번호순) → 허브. 표에 'COM' 열, VID:PID 칸에 where. 개수 'USB N개 · COM N개', `_ub_coms`. 리포트·자세히·PC 정보 줄에도 COM. 테스트 160개 OK(ComPorts 3개 추가), gui.py 소스·EXE PASS(본체 COM1~6 표본), 화면 bigdeviceusb_com.png.
- v10 추가 (08:14, 사용자 말 "장비정보에 하드디스크 년식이랑 제조사등 상세정보 띄우는거랑 현재 하드디스크 상태 체크가 가능할까?" → "v10에 같이해줘"): 새 파일 disk_check.py(접두어 `_hd_`, combine 순서 usb_check 다음, import struct만 추가 — updater가 이미 씀). 장비확인 6번째 보기 '디스크'(트리: 디스크 줄 + 항목/값, Windows 디스크와 주의·위험 디스크만 펼침, 더블클릭 = S.M.A.R.T. 전체 표).
  - 읽기: \\.\PhysicalDrive0~31을 접근 권한 0으로 열기 → IOCTL_STORAGE_QUERY_PROPERTY(0 장치 설명: 모델·펌웨어·시리얼·버스, 7 seek penalty → SSD/HDD), IOCTL_DISK_GET_DRIVE_GEOMETRY_EX(용량, 오프셋 24). SATA: IOCTL_STORAGE_PREDICT_FAILURE(권한 0, 516바이트, 오프셋 4부터 SMART 데이터 섹터) + 관리자면 GENERIC_READ|WRITE 핸들로 SMART_RCV_DRIVE_DATA(0x7C088, SENDCMDINPARAMS 32바이트, 0xD0 데이터·0xD1 기준값, target 0). NVMe: 속성 50(ProtocolSpecific) NVMe 로그 페이지 2(입력 8+40+512, 출력 Version/Size 48, 데이터 8+ProtocolDataOffset). 드라이브 문자: \\.\X: + IOCTL_STORAGE_GET_DEVICE_NUMBER(DeviceType 7). 디스크에 쓰는 명령 없음.
  - 판정 `_hd_judge`: 위험 = 고장 예측, 기준값 이하 속성, NVMe critical warning(온도 비트 제외), 예비 공간 < 기준, 수명 ≤10%, 대기 섹터 ≥50, 재할당 ≥100, 온도 기준+10. 주의 = 재할당/대기/수정불가/미디어오류 >0, 수명 ≤30%, 온도 ≥60(SATA)/70(NVMe), NVMe 온도 경고. 값이 없으면 '확인 불가'(이유: USB, 관리자 권한 필요 등). 수명은 속성 231→233→202→169→177의 현재값, NVMe는 100-사용률. 사용 시간 = 속성 9 원래 값 하위 32비트 / NVMe power on hours. 제조사는 모델 접두어 표(_HD_MAKERS).
  - 관리자 아님 + (SMART 없음 또는 기준값 없음) 디스크가 있으면 디스크 보기 오른쪽 위에 '관리자 권한으로 열기'(clean_tab의 _cl_run_as_admin 재사용).
  - `_di_collect`에 info["disks"], `_di_report` 끝에 디스크 줄, PC 정보 보기에 '디스크 N' 줄. 테스트 src/test_disk_check.py 14개(설명자·SMART·기준값·NVMe 바이트 직접 만들어 확인, DeviceIoControl 모의로 일반/관리자/실패, 실제 Tk 보기). 전체 174 OK, gui.py 소스·EXE PASS(화면 bigdevicedisk*.png). 실제 Windows·실제 디스크로는 미검증 — 특히 PREDICT_FAILURE가 권한 0 핸들에서 SMART 데이터를 주는지, NVMe 질의가 LTSB 2016에서 되는지 확인 필요.
- v10 추가 (08:26, 사용자 말 "디스크 적혀있는부분 하드디스크로 명칭변경해줘"): 장비확인 새 보기와 그 안의 표기(보기 이름, 표 제목, 줄 이름, 개수, 자세히 창, 리포트 '하드디스크: N개', PC 정보 줄, 안내 문구)를 '하드디스크'로. 위쪽 큰 탭 '디스크'(용량 보기, disk_tab.py)는 사용자가 말하지 않아 그대로. 이름 열 280.

## v11 (2026-12-24): 로고테스트 탭 (빅솔론 SPP-300 NV 로고)
- 사용자 요청: K1 키오스크 프린터 SPP-300(3인치, 오토커터, Serial, BXL/POS)에 로고를 프린터 메모리에 저장(전원 꺼도 남고 POS 영수증에도 찍힘). "프린터 테스트옆에 로고테스트 탭을만들고 여기에넣어줘", "v11로만들어줘".
- 작업 v11-work/(v10-work 복사, v10 폴더는 그대로), 배포 v11-release/(EXE, ZIP, 화면 2장, github/). 빌드 `/tmp/bvenv/bin/python tools/build_x86.py ../v7-release/github/sinsin-test.exe output/신신엠엔씨-테스트.exe`. SHA256 69f54d175e0c2e3c955c08ae562facd1ded3592122f95bcbf46a05b7979a4c14 (package.py V11, 입력 목록에도), 다시 빌드해도 같음, 32비트 0x14C, _UP_VERSION=11.
- 명령 출처: 빅솔론 공식 Manual_SPP-300_Command_ENG_V1.00.pdf(bixolon.com 다운로드 idx=235), 사용자 매뉴얼 Manual_User_SPP-300_KOR_V1.00.pdf(기본 115200 8N1 DTR/DSR, 203dpi, 80mm→576점, 수신 버퍼 30KB).
  FS q n [xL xH yL yH d]: x·y 단위 8점, 1≤x≤1023, 1≤y≤288, 데이터는 열 단위(d1 = 1열 위 8점, MSB 위), 기존 NV 비트 이미지 전부 지움, 끝나면 소프트웨어 리셋. FS p n m 출력. 쓰기 횟수 숫자는 매뉴얼에 없음("자주 쓰면 NV 메모리 손상"만).
- **새 파일 logo.py**(접두어 `_lg_`, combine 순서 tabs 다음). 새 import: zlib(내장), base64(PYZ에 있음). PYZ에 tkinter.filedialog 없음 → Tcl `tk_getOpenFile` 직접.
  - 그림 읽기: Windows는 GDI+ ctypes(GdipCreateBitmapFromFile → 흰 바탕 32bpp 비트맵에 고품질 축소, 최대 1152×2304), 실패(ValueError 아님)하면 Tk PhotoImage(PNG/GIF, `data -background white`).
  - 처리: 면적 평균 축소 `_lg_resize`, 흑백 `_lg_mono`(기준값, Floyd-Steinberg 선택), 용지 폭 캔버스에 위치 맞춤 `_lg_place`(높이 8 배수), 데이터 ≤24000바이트(`_LG_LIMIT`, 80mm에서 높이 328).
  - 명령: `_lg_fsq`(FS q 1장, n=1), `_lg_nv_print`(ESC @, FS p 1 0, 글자, ESC d 5, ESC i), `_lg_raster`(GS v 0, 저장 없음), `_lg_status_ok`(DLE EOT 1 응답 &0x93==0x12).
  - 직렬: pyserial 8N1 흐름제어 없음, write_timeout=크기·속도 기준. `_lg_find_baud` 115200→9600→38400→19200→57600에 DLE EOT 1. 저장 후 2초+크기/4000초 기다린 뒤 25초까지 DLE EOT로 응답 확인("answered"/"silent").
  - UI `_UILogo`: 그림 열기, 용지 80/58mm, 위치, 너비·진하기 슬라이더(값 표시), 디더링, 포트·속도·찾기, 미리보기(1비트 PNG를 직접 만들어 Tk에 표시), 버튼 3개(저장 없이 한 번 출력 / 프린터에 로고 저장(askyesno 기본 아니요) / 저장된 로고 출력). 작업 중 root.is_testing=True(업데이터·프린터 탭이 기다림), 다른 테스트 중이면 거절.
- shell.py: 탭 5개(프린터, 로고테스트, 장비확인, 디스크, 임시파일 정리), 인덱스 +1(disk on_show 3, goto_clean 4, F5), Ctrl+1~5, 탭 버튼은 고정 너비 대신 padx(800px에서 다 보이게), 닫기 시 logo.job이면 안 닫음.
- 테스트: src/test_logo.py 16개(FS q 열 순서·한계, GS v 0, FS p, 상태, 위치, 크기 한계, 축소, 흑백·디더링, BGRA, PNG, 직렬 모의 찾기·저장 응답·무응답, Tk 탭). test_update/test_v8 기대값 v11/v12. 전체 190 OK(python3.12+Tk 8.6). checks/gui.py에 로고 단계(탭 위치, 미리보기, 확인창 아니요면 안 보냄, 예면 FS q, FS p, GS v 0) + 인덱스 수정, Pillow 없으면 ImageMagick import로 화면 캡처. 소스·EXE 소스 PASS.
- 실제 SPP-300·실제 Windows GDI+로는 미검증. 소스 push·릴리스 안 함.
- v11 수정 (2026-12-24 01:51, 사용자 말 "프린터옆에 로고테스트탭말고 프린터탭안에 프린터테스트 옆에 로고테스트넣어줘", "로고에 들어가있는이미지 제거도 넣어줘"):
  - 위쪽 탭은 v10처럼 4개(shell.py를 v10에서 다시 가져와 최소 변경). 프린터 탭 제목 자리에 `_lg_subnav`: '프린터 테스트 | 로고테스트'(활성은 진한 색, 다른 쪽은 회색·누르면 전환). shell `self.sub`(0/1), `printer_sub(k)`, select(0)에서 sub에 따라 printer.page/logo.page 중 하나만 grid. 다른 탭 갔다 와도 sub 유지. F5는 sub 0일 때만 포트 새로고침. tabs.py `self.title` 추가.
  - 지우기: 매뉴얼에 FS q 이미지 지우는 명령 없음(GS ( L fn 65/66은 fn 67 NV 그래픽 대상이라고만 적힘, 공유 여부 안 적힘) → `_lg_clear`: GS ( L fn 65(1D 28 4C 05 00 30 41 43 4C 52) 보내고 2초 뒤 FS q 1번을 빈 8×8로(`_lg_blank`, FS q는 이전 NV 비트 이미지 전부 지움) + 응답 기다림. 버튼 '저장된 로고 지우기'(stop 색, 확인창 기본 아니요). 실제 프린터에서 fn 65가 FS q 이미지까지 지우는지는 미확인.
  - 테스트 192 OK, gui.py(로고 단계: 4탭, 제목 전환, 저장·지우기 확인창, sub 유지) 소스·EXE PASS. SHA256 9db9c0deaac87b5055091327d15ec95b11e99ba85938b101555c7d3a945197e9 (V11 교체, 이전 69f54d17…는 버림), 다시 빌드해도 같음. v11-release/ 갱신.
- v11 시험판 (2026-12-24 02:3x, 사용자 말 "로고테스트옆에 프린터 세팅칸만들고", "내가지금 넣어주는 장비들 선택하면 해당장비 설정할수있는걸로 만들어줘"(zip 5개 + MemorySaver 3.05: "메모리서버는 ts시리즈 툴이야"), "usb나 시리얼연결시 프린터에 설정을 변경할수있는지도 알아봐줘", "프로그램내부에 로고기능있는것들은 로고테스트에 프린터 선택란 추가하고 넣어주면되", "테스트버전 만들어주고 실연결테스트하고알려줄게"):
  - 자료(실행 안 함, /tmp/up에 풀어 읽음; ilspycmd로 .NET 디컴파일, capstone으로 네이티브 분석 — 세션마다 사라짐):
    TS100 Configuration Utility(.NET, P038_ODM): 1F1B1F 00 00 01 FF item val(0 커터,1 부저,2 42/48(0=48),3 절단 돈통), 속도 1F1B1F 00 00 01 FF n(UI 순서 9600,19200,38400,115200,57600 → 4..8, 미확인), 농도 1B 42 02 03 1F1B1F 13 14 00 n(1~8), 코드페이지 1F1B1F 00 00 01 FE b(≤3이면 먼저 1F1B1F FF 00 00), USB 모드 1F1B1F B8 13 14 00 01(USB)/01 00(VCOM), 로고 FS q(열 단위)+지우기 FS q 빈 8×8. MemorySaver도 같은 1F1B1F 계열.
    CPP3000(佳博 GP80SettingTool .NET): 소프트 DIP 1F1B1F A1 10..15 + 바이트(체크 안 된 DIP k → bit k-1), DIP7/8 속도(9600:7만, 38400:둘 다, 19200:없음, 115200:8만), 켜기 1F1B1F C0 15..10 AA, 재시작 1F1B1F 09 09 06 06 66, 농도 A9 06..01 v, 폭 A4 ... 55/33, 커버 B0 ... 56/65, USB A3 ... 76/67. 로고 FS q.
    SCP-380CII(NvImage_PrtSet 네이티브, 함수별 스택 버퍼 복원): 02 00 PP 00 + 0×8 + MM 00 NN 00 + 꼬리(속도 81/82 00 00·01 01·04 04 등), ESC c 3 n, 1F 43 n(mm).
    GIANT-100: 사용 설명서상 속도는 딥스위치(Gcube만 프로그램), User Setup.dll은 GS ( E 계열(미구현).
  - 새 파일 prn_io.py(_pi_: COM은 pyserial, USB는 GUID_DEVINTERFACE_USBPRINT 인터페이스 CreateFile/WriteFile, 32비트 detail cbSize 6), prn_set.py(_ps_: 장비 표 _PS_DEVICES, _PSConn 포트·속도 공용, _UIPrinterSet 스크롤 목록·적용 확인창에 보내는 명령 hex 표시, CPP DIP 한 번에). combine 순서 tabs, prn_io, logo, prn_set.
  - 로고테스트: 제목 오른쪽 '프린터' 선택(기본 속도 바뀜), 포트 목록에 USB 프린터, 지우기는 빅솔론만 GS ( L fn 65 + 빈 FS q, 나머지는 빈 FS q. USB는 상태 응답을 못 읽어 저장 후 응답 확인 안 함.
  - 테스트 196 OK, gui.py 소스·EXE PASS(프린터 세팅 단계: TS 속도 확인창·명령, CPP DIP 바이트 0x7D 예시). SHA256 48ac39b16c67f7c84874e4c563467c8db373bc704b8f33785e66152022beb931(V11 교체). 실제 장비 미검증 — 사용자가 실연결 시험 후 알려 주기로 함.
- v11 시험판 추가 (2026-12-24 03:57, 사용자 말 "프린터 탭에 pc ip나오는곳 좌측에 현재컴퓨터 이름 나오도록해줘"): netinfo `_ni_pc_name`(GetComputerNameW → COMPUTERNAME → hostname), `_ni_name_text`(이름만, 16자 넘으면 자름), `_ni_detail(...,name=)` 맨 위에 PC 이름. tabs.py 결과 줄 오른쪽 묶음: 이름(강조색) · PC IP · 방화벽, 세 글자 크기 11(15자 Windows 이름에서도 '장치 관리자' 가운데 유지, gui.py가 DESKTOP-ABCD123으로 겹침·가운데 검사). 테스트 197 OK. SHA256 2db53fe4ba3e865f890219d6b06a90501ea7e2b8589c9da8956ef6a8c09b1653 (V11 교체).
- v11 시험판 추가 (2026-12-24 04:27, 사용자 말 "빅솔론프린터 유틸리티고 SAM4S 자이언트100은 목록에서빼줘", BIXOLON_Utility.zip 첨부): GIANT-100 장비 표에서 삭제(4종). BIXOLON Utility.exe(네이티브 32비트 MFC) 읽음: 메모리 스위치는 GS ( E — 시작 1D 28 45 03 00 01 49 4E, 설정 1D 28 45 0A 00 03 n + 문자 8개(첫 글자=비트8 … 끝=비트1, '1' 켬 '0' 끔 '2' 그대로; 함수 0x4db650이 구조체 +4=비트1 → 문자 [0xe]로 채움), 끝 1D 28 45 04 00 02 4F 55 54. 비트 표는 SPP-300 사용자 매뉴얼(원문 열 순서 내림차순으로 다시 확인): 속도 MSW8 비트7·6·5(000=115200, 001=57600, 010=38400, 011=19200, 100=9600, 101=4800, 110=2400), 인쇄 속도 MSW1 3·2·1, 농도 MSW1 8·7·6, 커터 MSW5 2·1, 칼럼 MSW10 8·7, 폭 MSW7 1, 2바이트 폰트 MSW12 5..1(한글 00001). prn_set `_ps_bxl`/`_ps_bits`. 흐름 제어(MSW9)는 원문 순서가 애매해 뺌. 테스트 198 OK, gui.py SPP-300 속도 9600 명령 검사. SHA256 2596d41b8b6659d2da14d423493d1e6b464c37f8c7ce9b656d5c484802cf96a5 (V11 교체).
- v11 최종 (2026-12-24 04:45~05:0x): 사용자 말 "pc이름앞에 pc 이름/ip 이렇게 넣고 이름과 아이피가 순서대로보이도록해줘" → tabs.py 결과 줄 왼쪽부터 `nametitle`('PC 이름/IP', 회색) · `namelabel`(이름) · `iplabel`(IP만, netinfo `_ni_ip_only`: "192.168.0.25 외 1"/"연결 없음") · 방화벽. 이름 없을 때 '확인 불가'. 사용자 말(04:48) "최종버전 올려줘" → 장비 데이터를 저장소 최신 v12로 맞추고 다시 빌드. SHA256 e046a5465837dfa7648ee44452fba5ce7e9c230d21b76063391aa7017cb25bbf (package.py V11 교체), 다시 빌드해도 같음. 테스트 198 OK, gui.py 소스·EXE PASS. 소스 push 완료 main 8a39d78..d4cc911. 릴리스는 사용자가 웹에서 게시(태그 v11, 자산 sinsin-test.exe, 설명 v11-release/github/release-notes.md). x86-parts/runw-x86-pyinstaller-6.22.2.exe는 .gitignore(*.exe)라 저장소에 없음(예전부터 같음).

## v12 시험판 (2026-12-24 08:2x) — CPP3000 딥스위치 고침
- 사용자 말 "cpp3000에 딥스위치설정해봤는데 안되면 어떤거 확인해봐야될까?" (v11 릴리스는 2026-12-24 05:08 사용자가 게시함, e046a546…).
- 원인 후보(코드): 佳博 툴 메인 창(PTtestDemo.Form1) '开启DIP设置 / Enable DIP Setting' = 1F1B1F C0 15 14 13 12 11 10 **77** + 재시작, 'Set DIP' = ESC @ + 1F1B1F A1 10..15 + 바이트 + 재시작(1F1B1F 09 09 06 06 66). v11은 C0 … **AA**를 보냄 — AA는 Form4의 'DIP开关 开启'(하드웨어 딥스위치 사용)로 보여서 소프트 값이 무시됐을 수 있음. 툴 COM 설정: 8N1, XOnXOff, RTS on, 보내기 사이 50ms.
- v12-work/(v11-work 복사): `_ps_dip_payload` = [ESC @, C0…77, A1…바이트, 재시작] 한 번에(재시작 한 번; 켜기 후 따로 재시작하면 속도가 소프트 값으로 바뀌어 두 번째 전송이 실패할 수 있어서). _UP_VERSION=12. SHA256 31e3d3c0d4b5bb6a08da34654dc5e2804611e41342caf6d886714cbea2fa1b66 (package.py V12). 테스트 198 OK, gui.py 소스·EXE PASS. 시험판 v12-test/신신엠엔씨-테스트-v12시험판.exe. push·릴리스 안 함. v11-work는 게시된 v11과 같게 되돌림.
- 2026-12-24 08:35 사용자 말 "정상작동되는거 확인" → v12 시험판(31e3d3c0…)으로 실제 CPP3000 딥스위치 설정 동작 확인. 저장소 push·릴리스는 아직 안 함.
- v12 최종 (2026-12-24 08:4x, 사용자 말 "v12 올려줘"): 시험판과 같은 EXE(31e3d3c0…1b66). 사용안내 v12 절 추가. 소스 push main d4cc911..9b1e215. 릴리스 파일 v12-release/github/(sinsin-test.exe, release-notes.md SHA256 줄 포함). 게시는 사용자가 웹에서(태그 v12).

## v13 시험판 (2026-12-24 08:5x) — 프린터 드라이버로 보내기
- 사용자 말 "추가로 프린터 드라이버 도 선택해서 신호보낼수있도록해줘" (v12는 이미 push 9b1e215).
- v13-work/(v12-work 복사). prn_io.py: `_PI_DRV_TAG="드라이버: "`, `_pi_is_drv`, `_pi_is_usb`는 USB·드라이버 둘 다 True(속도·찾기 끔, 응답 안 읽음). `_PIDriver`: winspool OpenPrinterW → StartDocPrinterW(DOC_INFO_1, "RAW") → StartPagePrinter → WritePrinter 4KB씩 → EndPage/EndDoc/Close. 오류 1804(RAW 거부)는 안내 문구. `_pi_drv_enum` EnumPrintersW(LOCAL|CONNECTIONS, level 4), `_pi_drv_names`는 fax/pdf/xps/onenote/팩스 빼고 중복 제거. `_PSConn.refresh`가 USB 목록 뒤에 드라이버 항목 추가(usb dict 이름→프린터 이름). 로고테스트도 같은 포트 목록.
- _UP_VERSION=13. SHA256 0fb4177ce412929a7fc18c6c4fcdcc8027cc7e4c6156b2cba34033a53dbc14f7 (package.py V13). 테스트 200 OK, gui.py 소스·EXE PASS. v13-test/신신엠엔씨-테스트-v13시험판.exe. 실제 Windows 스풀러로는 미검증. push·릴리스 안 함.

## v13 시험판 추가 (2026-12-29) — EPSON EU-m30 로고·세팅
- 사용자 말 "EPSON EU-m30 프린터 로고 기능넣을수있을까", "만들고주면되", "동일하게 세팅용도만들어주면되는데 따로 프로그램이필요할까?", "유틸리티는못구했고 메뉴얼이라 확인한번해주면되"(EU-m30 Developer's Guide rev D 첨부).
- 근거: Epson ESC/POS Command Reference의 EU-m30 명령 목록(eum30.html): FS q·FS p 없음, GS ( L fn 48·50·51·52·64·65·66·67·69·80~83·85·112, GS v 0(구식이지만 있음), GS ( E fn 1~6·15·16, FS ( E fn 60~65. fn 11은 EU-m30 목록에는 없지만 fn 11 페이지 표에 EU-m30(a=1~4, 기본 "115200")이 있고 매뉴얼 3.5.2 (5)가 fn 11을 씀 → 넣음.
  매뉴얼: 203dpi, 80mm 576점·58mm 420점, NV 그래픽 384KB(기본), 수신 버퍼 4KB, 직렬 기본 115200 8N1 DTR/DSR, USB 기본 프린터 클래스, 58mm로 쓴 뒤 80mm로 되돌리지 말 것.
- logo.py: `_lg_ep_define`(GS ( L fn 66 키 '01' 지우고 fn 67 a=30 b=01 c=31, p=11+k, 래스터 행 순서 MSB 왼쪽), `_lg_ep_print`(fn 69 '01' 1×1), 지우기 style 'epson' = fn 65만, 저장·지우기 응답 대기 60초. 장비 표 logo="epson".
- prn_io.py: `_pi_open(...,flow)` → pyserial dsrdtr, write_timeout +90초 (EU-m30만). `_pi_send(...,flow)`.
- prn_set.py: _PS_DEVICES["EU-m30"](baud 115200, flow, pause 0.5): 통신 속도 fn 11 a=1 ASCII, 인쇄 농도 fn 5 a=5(70~130% → 65530..6), 속도 a=6 1~13, 용지 폭 a=3(6=80, 2=58, 경고), 커버 닫으면 절단 a=100(1 사용), USB 모드 fn 15 a=1(49 프린터, 48 벤더, 경고). 모두 IN … OUT(fn 2 재시작). 항목 'warn'은 확인창에 표시. 속도 라벨 '115200 (기본)'은 split()[0]로 숫자만.
- 장비 데이터 내장본 v13(G250)로 갱신. 테스트 206 OK, gui.py 소스·EXE PASS. SHA256 f05bbbe49d1ec2f7a6a39f585cd4cf364dcf7c635168d0b6972f4468f3379d9b (package.py V13 교체; 이전 0fb4177c…는 v13-test/이전_드라이버만_v13시험판.exe.old). 시험판 v13-test/신신엠엔씨-테스트-v13시험판-EUm30.exe. 실제 EU-m30 미검증, push·릴리스 안 함.
- 확인 필요(실기): fn 67 래스터 순서(행·MSB 왼쪽 가정), 같은 키 덮어쓰기(fn 66 먼저 보냄), DTR/DSR 케이블, POS 쪽 자동 로고는 사용자 말 "프로그램에서 온오프하는거있어서 따로안넣어도되"로 넣지 않음.
- 2026-12-29 03:10 사용자 말 "아 확인했어 데이터가늦게들어간거같아": 실제 EU-m30에 NV 로고 저장 확인(저장 직후엔 아직 없음으로 보일 수 있음). 세팅 항목은 아직 실기 미확인.
- v13 최종 (2026-12-29 03:3x, 사용자 말 "올려줘"): 시험판과 같은 EXE(f05bbbe4…9d9b). 사용안내 v13 절·README EU-m30 추가. 소스 push main 73bc05b..95887d6 (add_repo push 후). 릴리스 파일 v13-release/github/(sinsin-test.exe, release-notes.md SHA256 줄 포함). 게시는 사용자가 웹에서(태그 v13).

## v14 시험판 (2026-12-29 03:4x) — EU-m30 자동 위·아래 로고
- 사용자 말 "프린터세팅칸에 자동 로고 설정 끄고키는거 넣어줘". GitHub 최신 릴리스는 아직 v11(v12·v13 게시 안 됨, 확인 03:3x).
- v14-work/(v13-work 복사). prn_set EU-m30 항목 '자동 위 로고'·'자동 아래 로고'(켜기 가운데/왼쪽/오른쪽, 끄기): ESC @ + FS ( E fn 62(1C 28 45 06 00 3E 02 '01' a 00) / fn 63(1C 28 45 05 00 3F 02 '01' a) / 끄기 fn 60(1C 28 45 06 00 3C 02 c 'CLR', c 30 위·31 아래). NV 저장, 사용자 설정 모드 아님. fn 65는 RAM만이라 안 씀. 키 코드는 logo.py `_LG_EP_KEY`.
- _UP_VERSION=14, test_update/test_v8 기대값 v15. 테스트 207 OK, gui.py 소스·EXE PASS. SHA256 8d20ac7c81b7bb5b45e3d98c54f5464c2690721ee9e316a61194fabf79ba9fb2 (package.py V14). 시험판 v14-test/신신엠엔씨-테스트-v14시험판.exe. 실제 EU-m30 미검증, push·릴리스 안 함.
- v14 추가 (2026-12-29 05:4x, 사용자 말 "프린터란에 일반프린터랑 키오스크 프린터랑 나눠서 보이게해줘", "세우프린터는 일반프린터야"): prn_set `_PS_GROUPS`(일반: TS·CPP3000·SCP / 키오스크: SPP-300·EU-m30), `_ps_menu()`(묶음 제목 '── 일반 프린터 ──' 등 + 이름), `_ps_pick`(제목을 고르면 그 묶음 첫 프린터, 모르는 값이면 이전 값). 로고테스트·프린터 세팅 둘 다. 테스트 208 OK, gui.py 소스·EXE PASS. SHA256 02e6bb79ddae60e20ec0fbb266f8ef4bbe08fb808cd64152ff0bcf7b658b9263 (V14 교체; 이전 8d20ac7c…는 v14-test/이전_자동로고만_v14시험판.exe.old). push·릴리스 안 함.
- v14 추가 (2026-12-29 05:5x): 사용자 말 "cpp3000 옆에 가보설정툴 지우고 SCP-380Cll 모델 은 T4 T6키오스크에거라 위치옮기고 앱손프린터는 ps20키오스크라고 옆에 표시해줘" → 이름 'CPP3000', 'EPSON EU-m30 (PS20 키오스크)', 묶음 일반: TS·CPP3000 / 키오스크: SPP-300·SCP·EU-m30.
  사용자 말 "연결된 ip대역에서 프린터 세팅된거있는지 확인이 가능할까?" → "넣어줘": 새 netscan.py(_ns_, combine 순서 netinfo 다음). `_ns_prefixes`(이 PC IPv4의 /24, 127·169.254 제외, 자기 IP 제외), `_ns_scan`(스레드 64개, TCP connect만 0.35초, 9100), `_NSDialog`(목록·이 IP 사용·다시 찾기, root.found_printers 저장). 프린터 테스트 IP 카드 제목 오른쪽 'IP 프린터 찾기' → IP 칸·포트 채움. prn_io `_PI_IP_TAG "IP: "`, `_PIIP`(create_connection·sendall, 상태 안 읽음), `_pi_is_usb`가 IP도 True. `_PSConn.refresh`가 찾은 IP와 입력된 IP를 'IP: a.b.c.d:port'로 목록에 넣음. 서브넷 길이는 /24로 가정(어댑터 prefix 길이는 안 읽음).
  테스트 214 OK(test_netscan.py 6개, 127.0.0.1 실제 소켓), gui.py 소스·EXE PASS. SHA256 3b21b811322d99f57c99c742497def3d29ca3af9183e347e6d90330da6f6b991 (V14 교체; 이전 02e6bb79…는 v14-test/이전_묶음만_v14시험판.exe.old). push·릴리스 안 함.
- v14 추가 (2026-12-29 06:0x): 사용자 말 "ip프린터찿을때 5000 이랑 15000 포트도 확인같이해줘" → `_NS_PORTS=(9100,5000,15000)`, 스레드 128개, 찾은 항목은 'IP:포트', 15000은 프린터 테스트 '직접 입력' 칸에 들어감(root.ip_custom을 프린터 세팅 IP 항목이 읽음). "키오스크프린터에 괄호부분이 앞으로오고 괄호안내용은 지금 앞에내용으로 넣어줘" → 'K1 키오스크 (빅솔론 SPP-300)', 'T4 · T6 (SCP-380CII)', 'PS20 키오스크 (EPSON EU-m30)'. "로고테스트도 프린터세팅처럼 그림파일열기위에 프린터선택창이 오도록해줘" → 로고테스트 왼쪽 카드 맨 위 '프린터' 줄(제목 오른쪽에서 옮김), 짧은 화면은 여백 줄임. 테스트 214 OK, gui.py 소스·EXE PASS. SHA256 c1d701f3640c1aa7a2e50a25d644ba1b0eab1d4ef89a516259a0f7229edba1ed (V14 교체; 이전 3b21b811…는 v14-test/이전_IP9100만_v14시험판.exe.old). push·릴리스 안 함.
- v14 추가 (2026-12-29 08:4x): 사용자가 EU-m30 자료 4개(제품 교육, 활용 데이터 정리, 시리얼 속도 변경, 로고 삽입 방법)를 보내 "추가할기능있는지" → 세 가지 제안, 사용자 말 "셋 다 넣어줘".
  - 상태 확인: prn_set `_ps_ep_status`(DLE EOT 2 → 1바이트, DLE EOT 4 → 1바이트), `_ps_ep_status_text`(둘 다 &0x93==0x12여야; 커버 0x04, 오류 0x40, 용지없어 멈춤 0x20 / 용지 없음 &0x60==0x60, 부족 &0x0C==0x0C). 프린터 세팅 왼쪽 '상태 확인 (커버·용지)' 버튼, EU-m30만 보임, COM·IP만(USB·드라이버 끔). `_PIIP.read`가 이제 recv(1.5초).
  - 핸드셰이크: 항목 'handshake' = IN + 1D 28 45 03 00 0B 03 30(DTR/DSR)/31(XON/XOFF) + OUT. 활용 자료 슬라이드는 끝 바이트를 십진 48/49로 적음. 적용하면 `_PS_EP_FLOW`와 %LOCALAPPDATA%\신신엠엔씨-테스트\eu-m30-handshake.txt('dtr'/'xon') 저장, `_ps_flow(dev)`가 로고·세팅 COM 열 때 dsrdtr 또는 xonxoff. 왼쪽에 'COM 흐름 제어: …' 표시.
  - 키 코드: 로고테스트 제목 오른쪽 '키 코드'(EU-m30일 때만, 01~10 목록·직접 입력, `_lg_keycode` 글자 두 개 32..126). 저장·출력에 사용, 프린터 세팅 자동 위·아래 로고도 `self.logo.keycode()`. 지우기는 fn 65(전체). `_lg_subnav`는 숨긴 위젯을 건너뛰고 pack.
  - 넣지 않음: ARP(자료에 한국 시장용은 미지원), 쿠폰·전자저널(한국에서 거의 안 씀). 자료 속 연락처는 옮기지 않음.
  - 테스트 216 OK, gui.py 소스·EXE PASS. SHA256 ede549cd45361e688f4cc9524d5dcf56712c00851801552ec966111278464472 (V14 교체; 이전 c1d701f3…는 v14-test/이전_자료반영전_v14시험판.exe.old). push·릴리스 안 함.
- v14 추가 (2026-12-29 09:0x, 사용자 말 "컴포트 10번자리에 컴포트 지정 +프린터드라이버 지정해서 신호보낼수있는포트 만들어줘"): 새 custport.py(_cp_, combine 순서 prn_io 다음). 프린터 테스트 COM 그리드 10번째 칸 = '포트 지정'(위 버튼, 기본 COM10·9600) + '보내기'(아래, speed_buttons["지정"]). `_CPDialog`: COM1~COM30 + 속도 9600~115200, 또는 `_pi_drv_names()` 드라이버. `_cp_send`: COM은 pyserial 8N1, 드라이버는 `_PIDriver` RAW. 영수증은 root.make_payload(COM 이름 또는 'COM10', 속도, 금전함). 바이트코드가 port_buttons["COM10"]을 칠하므로 숨긴 Radiobutton을 남겨 둠. '선택 포트 테스트'·'COM1~COM10 전체 테스트'는 원래대로(바이트코드). 테스트 217 OK, gui.py 소스·EXE PASS. SHA256 e112fc470d86eeb84c691ba5c081434b646a1d7775db3ee4b676663d4324f00e (V14 교체; 이전 ede549cd…는 v14-test/이전_포트지정전_v14시험판.exe.old). push·릴리스 안 함.
- v14 추가 (2026-12-29 09:2x, 사용자 말 "추가로 프린터드라이버에 cpp3000 연결시 usb모드 가상com포트 전환이안되서 내용확인해줘"): 저장된 첨부(uploads/hearth/df1d9414…, 佳博设置工具 1.0.1.3)를 ilspycmd로 다시 봄. PTtestDemo.Form1.button37(USB Mode, 콤보 "UTP","VCOM") = SendData_Printer(cls=ESC @) → 1F1B1F A3 16 17 18 19 18 17 76(UTP)/67(VCOM), 재시작 명령 없음, 메시지 없음. 드라이버 연결도 SendToDriver.SendBytesToPrinter(RAW, 보내기마다 작업 하나) — 우리 방식과 같음. 다른 점은 ESC @ 하나 → CPP3000 단일 설정(농도·폭·커버·USB 모드) 모두 [ESC @, 명령]으로. USB 모드 경고: 적용 후 전원 껐다 켜야 바뀜, VCOM 드라이버 필요, 바뀐 뒤엔 지금 드라이버(USB001)로 못 보냄. 실제 전환은 미검증. 테스트 217 OK, gui.py 소스·EXE PASS. SHA256 b1411e5c06444cb291e77ea3445778dd8dc35e9541b20d831b92a438fa67906c (V14 교체; 이전 e112fc47…는 v14-test/이전_CPP수정전_v14시험판.exe.old).

### v14 추가 (2026-12-30)
- 사용자 말 "세팅은정상적으로되는거확인했는데 포트확인할때 현재 활성포트+프린터드라이버가 나오고 프린터구분한거처럼 구분되서나오도록해줘": 프린터 세팅 실기 정상 확인. `_PSConn.refresh`가 `_pi_active_coms()`(SERIALCOMM, `_di_reg_values`)로 지금 있는 COM만, 제목 '── COM 포트 / USB 프린터 / 프린터 드라이버 / IP 프린터 ──'으로 묶음. 빈 묶음 생략, 읽기 실패 시 COM1~10. 제목 고르면 `picked()`가 첫 항목으로. `_pi_is_com`(COM1~256)으로 `_pi_open`·`_cp_send` 검사 변경. 포트 지정 창도 `_cp_groups`(연결된 COM 먼저).
- 사용자 말 "프린터세팅에 우측에 위아래로 움직이는바가있는데 위아래로 여백을없애고 내용이넘어갈때만나오도록해줘": 스타일 SSBare.Vertical.TScrollbar(화살표 없음, ui_shared), `fit_bar()`로 넘칠 때만 grid. TS·EU-m30은 안 보이고 CPP3000만 보임(800×600).
- 사용자 말 "장비목록에 실측장비더블클릭하면 내용나오도록해주고 사용자말은 안나오도록 지워줘": `_di_detail`, `_di_source`(';' 조각 중 '사용자 말'·'사용자 확인' 포함 조각 제외), 장비 목록 Double-1/Return → `model_detail()`. devices.json은 그대로(구버전은 여전히 보임 → 데이터 정리·push는 사용자 확인 후).
- 테스트 222 OK, gui 소스·EXE PASS, 결정적 빌드, 32비트. SHA256 dfffe451…c3be (package.py V14 교체). 이전 빌드는 v14-test/이전_포트묶음전_v14시험판.exe.old.
- 사용자 말 "포트지정버튼을 com9번까지 자리를늘려주고", "지정시 컴포트는보이는데 프린터드라이버도 이름보이도록해주고 보내기버튼을 출력테스트로 수정해줘", "com9번자리밑에 9600에 속도지정할수있는걸로 해주면되", "1번두칸짜리하나로해줘": COM 그리드 COM9·COM10 자리를 두 칸짜리 '포트 지정' 하나로(columnspan=2). COM9·COM10 숨은 Radiobutton은 port_buttons에 남김(원래 코드·전체 테스트용). 칸 글자 `_cp_label`: COM이면 포트, 드라이버면 이름(22자 넘으면 …). 아래 왼쪽 속도 상자 `speedbox`(SSSmall.TCombobox, 드라이버면 꺼짐, quick_controls가 잠금), 오른쪽 '출력 테스트'. Tk grid가 columnspan 칸 쪽 열을 넓히는 문제 → grid <Configure>에서 다섯 열 minsize를 같게. 빌드 eb39d890…3713 (package.py V14 교체), 이전 빌드 v14-test/이전_포트지정한칸_v14시험판.exe.old.
- 사용자 말 "TS400 B 랑 W 따로따로 프린터세팅에 넣어주고 내가준자료에보면 와이파이세팅하는거랑 블루투스 세팅하는거있을건데 기능넣어줄수있을까?": 자료 = MemorySaver 3.05(uploads d442fec3…, 네이티브 MFC, capstone 정적 분석). 새 파일 sewoo_net.py(combine에서 custport 다음).
  - 블루투스(CBluetoothSet 대화상자 164): ESC b t n code [data], n=1+len(data). 읽기 80 이름, 0E 주소, 56 검색(답에 "on"), 38 BLE 이름. 쓰기 81 이름(≤18), 90 핀(≤10), 05/06 검색 켬/끔, 02 0C 01/00 iOS 자동 연결, 02 9A 'Y'/'N'/'P'(콤보 순서 Numeric/Simple/Pincode), 02 65 'Y'/'N' BLE(플래그 0x612ec0 있으면; 없으면 ESC #sewoo 02 B 01/00 — 뒤 형식은 안 씀), 39 BLE 이름.
  - Wi-Fi 내장 모듈(대화상자 176): 1013바이트 텍스트 묶음. 읽기 ESC [ 02 "11111" CRLF + 공백 1013 + CRLF 03 → 답 02 xxxxx CRLF 묶음 CRLF 03. 쓰기 ESC [ 02 "00000" CRLF + 묶음 + CRLF 03. 모듈 ESC [ M 01(답 Sollae 1, QUATECH 2, INC 3). 초기화 ESC [ D S. 위치: 2 MAC12, 0x0E SSID34(뒤 CRLF), 0x30 DHCP, 0x31/0x39/0x41/0x49 IP·마스크·게이트웨이·DNS(%02X×4), 0x51 모드(0 adhoc 1 infra 2 SoftAP), 0x52 채널%02d, 0x54 보안(0 없음 1 WEP64 2 WEP128 3 WPA 4 802.1x), 0x55 WEP 인증, 0x56 키 ID, 0x57~ WEP 키 4×26, 0xBF/0xC0 WPA 인증·암호, 0xC1 WPA 키 64(0 채움), 0x101 TCP 포트 %04X. 툴 저장 규칙: 모듈 3 infra는 '5''2', SoftAP는 인덱스(+1); 모듈 2 인증 idx+1·암호 idx(+1). 프로그램은 읽은 묶음에서 바꾼 항목만 바꿔 다시 보냄. 모듈 1·4는 WPA 형식 미확인이라 이미 WPA인 것만 비밀번호 변경.
- 사용자 말 "BST PR-200 모델도 추가해서 만들어줘", "일반프린터에넣으면되고", 자료 PR200_Selftest_kr_ver0_91.exe·PrinterTestV5.2C.exe·PR200_Manual_rev0.3 (/mnt/user-data/uploads/, 실행 안 함): POS Printer Utility v0.91(MFC 대화상자 102). 읽기 1F 1B 11 12 14 01 → 10/11바이트, 저장 1F 1B 11 12 14 02 + 같은 순서(답 10개면 16바이트, 아니면 17): 농도 1~8, USB 0/1, 속도 3~7(9600~115200), 돈통 0/1, 멜로디 0~3, 음량 1~5, 알람 0/1, 바코드 높이·줄 공백·줄 간격 0~3(100/50/70/90%), 하단 여백 0~4(0~20mm). 초기화 06 00 03 00 00 02 00 00 00 00 [01]. 셀프 테스트 1F 1B 1F 67(넣지 않음). prn_set `_ps_pr_*`, 장비 whole=True(읽기·한 번에 저장·초기화 버튼). PrinterTestV5.2C(LAN IP 변경 NetTool)는 분석 안 함.
- 테스트 233 OK, gui 소스·EXE PASS, 결정적, 32비트. SHA256 4757c8b7…5938 (package.py V14 교체). 실기 미검증.
- 사용자 말 "PR200도 블루투스 와이파이 되는장비라서 기능추가해줘": PR-200 매뉴얼은 옵션(Bluetooth 5.0+BLE 또는 Wi-Fi)만 적고 명령 없음, PR200 Selftest에도 없음 → PrinterTestV5.2C.exe(Zywell, MFC, 정적 분석; 같은 1F 1B 1F 명령 계열, 셀프 테스트 1F1B1F67 공통). Bluetooth Setting(대화상자 187, 버튼 0x4bc→0x405900): 1F 1B 1F 'bts' CRLF + "AT+NAME%s" CRLF + "AT+PIN%s" CRLF CRLF + 사용자 명령 CRLF + 00 00(툴은 이름·핀 둘 다 이름 체크로 묶는 버그). Net Setting(186): 22 IP4 · B0 마스크 · B1 게이트웨이 · B2 셋 · B3 보안idx SSID 00 KEY 00 · B4(모두) IP·마스크·게이트웨이·보안·SSID 00·KEY 00. 보안 목록(정렬 없음) NULL WEP64 WEP128 WPA_AES_PSK WPA_TKIP_PSK WPA_TKIP_AES_PSK WPA2_AES_PSK(기본 6) WPA2_TKIP WPA2_TKIP_AES_PSK WPA_WPA2_MixedMode. 텍스트는 ANSI(cp949). 읽기 명령 없음. sewoo_net `_pr_*`, `_SWNetDialog` kind "pr".
- 사용자 말 "기존 와이파이프린터연결시 USB로 바로인식하는기능", 고른 답 "1번 바로 고르기": `_PSConn.poll` 2초마다 USB 프린터·COM 목록 비교, 새로 생긴 것 바로 선택(작업 중엔 안 함), 빠지면 목록 갱신. 무선 모델(net 있음) 고를 때 USB 프린터 하나면 선택. 사용자 말 "이 ip로연결버튼도 추가해줘" → TS400W Wi-Fi 창 '이 IP로 연결'(found_printers에 넣고 포트 바꿈, DHCP·SoftAP 안내). PR-200은 IP 읽기 명령이 없어 해당 없음.
- 테스트 237 OK, gui 소스·EXE PASS, 결정적. SHA256 147e46d7…bf4c (package.py V14 교체). 실기 미검증.
- 사용자 말 "com포트와 프린터 드라이버를 검색해서 선택하는부분에 USB 연결 칸하나따로만들어줘" → 별도 USB 칸을 만들었다가, 사용자 말 "실제 데이터로는 찿기가 안되는거같아 포트에 USB로 신호잡는거를 넣고 찿기는따로안넣어줘도될거같아"로 뺌(중간 빌드 3f778122…, 릴리스 안 함).
  - **원인: prn_io.py `_PI_USBPRINT`의 끝자리가 틀림**(…0000f879e15c). 맞는 값은 {28d78fad-5a12-11d1-ae5b-0000f803a8c2}. v11부터 USB 프린터가 한 번도 잡힐 수 없었음(v11·v13 릴리스 포함). TS400W(0525:A700)를 꽂았던 PC의 등록 정보로 확인: 새 값은 'Generic  POS Printer (0525:A700)'를 찾고 옛 값은 0개.
  - 로고테스트·프린터 세팅의 포트 목록에는 원래의 'USB 프린터' 묶음과 2초 자동 고르기를 그대로 씀. 포트 지정 창은 '포트 (COM · USB)' 한 목록(열 때마다 다시 읽음)과 '프린터 드라이버' 둘로 나눔, kind "usb"로 `_cp_send`가 `_PIUSB`에 씀.
- 사용자 말 "화면사이즈는 동일하게두고 전체적으로 편하게쓸수있는 ui개편을한번해줘": 창 800×600(작은 화면 800×530) 그대로.
  - 하위 탭을 한 줄 탭 모양으로(`_lg_subnav`), 작은 버튼 키움, 로고테스트 연결 칸을 프린터 아래로, 지우기·초기화는 새 종류 "danger", IP 카드의 찾기·테스트를 아래에 나란히, 결과 줄은 PC 이름이 길면 '장치 관리자'가 비켜 줌.
  - `_UIButton`: 채운 버튼은 못 누를 때 회색. `_ui_autobar`: 스크롤바는 넘칠 때만. 표의 검은 테두리 제거. TCombobox의 휠 바인딩 제거(스크롤 중 설정값이 바뀌던 문제).
- 사용자 말 "전체 테스트 앞에 com1~com10 문구 지워주고 포트에 usb선택의경우 고정적으로 넣어줘": 버튼은 '전체 테스트'(원래 프로그램이 끝날 때 되돌리는 문구는 `_UIButton.words`로 바꿔 보여 줌, 시험 대상은 그대로 COM1~COM10). 포트 목록 셋에 `_PI_USB_ANY` 'USB: 연결된 프린터 (자동)'이 늘 있음 — 보낼 때 `_pi_usb_path`로 찾음(0대·2대 이상이면 보내지 않고 안내). 고른 USB 프린터가 빠지면 COM이 아니라 이 항목으로 감.
- 사용자 말 "usb연결에맞게 와이파이랑 블루투스설정하는것도 가능하게해줘": `_PIUSB`는 쓰기만 했고(read가 늘 b"") 읽기 버튼도 USB를 막아서, 읽기가 먼저인 TS400W Wi-Fi 저장은 USB로 할 수 없었음. 이제 OVERLAPPED로 열어 ReadFile도 함: 읽기 하나를 read() 사이에 걸어 두고(취소로 답을 잃지 않게) 닫을 때 CancelIoEx, 항상 4096바이트로 읽음(USB 패킷보다 짧으면 오류), 쓰기는 60초 안에 안 받으면 오류. `_pi_can_read`(드라이버만 불가: PR-200 읽기·EU-m30 상태), `_sw_can_read`(USB·COM). MemorySaver가 USB에서 읽는지와 실제 TS400의 USB 응답은 미확인 — 답이 없으면 받은 바이트 수와 '가상 COM' 안내를 보여 줌.
- 사용자 말 "와이파이설정ui도 좀깔끔하게 다듬어주고": `_SWNetDialog`를 연결 띠(포트를 바꾸면 따라 바뀜)+묶음 제목+아래 버튼 줄로 다시 짬. DHCP면 서브넷·게이트웨이·DNS, 보안 없음이면 비밀번호 칸이 잠김(IP는 '이 IP로 연결'에 쓰므로 열어 둠). 진행·오류는 `_UIPrinterSet.say`가 열린 설정 창에도 보여 줌(전에는 뒤의 본 화면에만 나옴).
- 사용자 말 "와이파이설정창에서 해당 ip로 프린터신호를보내볼수있는버튼이 제일하단에 추가되면좋겠어": TS400W 창 맨 아래 '이 IP로 시험 인쇄'(`_sw_ip_test`, `_sw_ip_receipt`: 설정·돈통 명령 없음). 포트는 안 바꿈. 연결 실패면 모드·DHCP에 맞는 안내.
- 사용자 말 "설정창에서 ip주소하단에 사용가능한 ip인지 확인하는기능… 공유기상관없이 마지막 ip가 190~200번에 신호보내서 … 사용가능한ip만 뜨도록": `_sw_free_ips`(게이트웨이가 있는 어댑터의 /24, 없으면 전부; 이 PC·공유기 IP 제외), 신호는 SendARP(핑을 막은 기기도 답함). 답 없음 67·31만 비었다고 보고, 다른 코드는 모름으로 빼 둠. 실제 LAN에서 약 4.2초. 고르면 직접 입력·IP·서브넷 255.255.255.0·게이트웨이.
- 사용자 말 "이아이피로연결 기능은 밖으로빼서 ip무선연결후 설정할수있는기능으로 따로빼줘": Wi-Fi 창의 버튼은 없애고 프린터 세팅 왼쪽 '무선 연결 (IP)'(`ip_connect`, `_ps_ip_check`는 연결만 해 봄). 연결된 때만 포트를 'IP: …'로 바꿈.
- 사용자 말 "BST프린터도 우측에 와이파이/블루투스 내용적어주고 네트워크프린터와 일반프린터 구분해줘": 이름 'BST PR-200 (Wi-Fi·블루투스)', `_PS_GROUPS` 일반(TS·CPP3000)·네트워크(TS400B·TS400W·PR-200)·키오스크.
- 사용자 말 "IP로도 읽게 해줘": TS400W 정보 읽기를 IP에서도 시도(`_sw_can_read(port,ip=True)`), 답이 없으면 USB 안내(`_SW_IP_HELP`). IP로 저장하면 연결이 끊긴다고 확인창에 표시. 실제 TS400W가 네트워크로 답하는지는 미확인.
- 사용자 말 "무선연결의경우 연결시 설정가능한부분만 나오도록해줘": 포트가 IP면 `_ps_wired` 항목(통신 속도·USB 모드·핸드셰이크)을 grid_remove(값은 유지). CPP3000 dipbaud는 딥스위치 한 묶음이고 읽을 수 없어 남김. PR-200은 읽은 뒤에만 저장, 숨긴 값은 `pr_raw` 그대로.
- 사용자 말 "USB연결시 나오는이름은  USB: 프린터이름 으로해주면되": `_pi_usb_label`은 FriendlyName, 없으면 인터페이스의 Port Description(`_pi_usb_portname`), VID:PID는 뺌(같은 이름은 #2). 한 대만 꽂혀 있으면 고정 항목 대신 이름이 골라짐(`name_usb`). 이 PC에 꽂힌 실제 프린터에서 'USB: EML POS-80C' 확인(인쇄 안 함); TS400W는 'Generic POS Printer'로 등록되어 있음.
- 사용자 말 "E250으로 등록해줘"(장비확인 결과 붙여넣음): data/devices.json v14에 아임유 E250(Realbom / WKU-J6412, J6412, 1024×768, SiS, COM 6) 추가. 제조사 아임유는 G250과 같은 WKU 보드·E-250B 사양(J6412) 근거. 사용자 말 "main에 올려줘"로 이 파일만 main에 push(11647f7).
- 사용자 말 "TS400 은 설정잘되는거확인했는데 BST 프린터가 안되는거같아 확인해줘": TS400 실기 확인됨. BST PR-200은 이 PC USB에서 확인(VID_0483&PID_5743, 'EML POS-80C'; GS I = _8.00 ESC/POS·_EPSON·_TM-T88III): 읽기 명령에 11바이트 답, 저장도 실제로 바뀜(음량 4→3→4). **저장 뒤 약 5.7초 동안 읽기에 답하지 않음** → `_ps_pr_read_wait`(12초까지 다시 물음), `_ps_pr_save`가 저장 뒤 다시 읽어 확인.
  - Wi-Fi: 같은 계열 분석 글(blog.lambda.cx/posts/xprinter-wifi)이 바이트는 우리와 같고, 따로 보내는 명령(22·B0·B1·B2·B3)은 잘 안 먹으며 B4(전부)를 USB로 보낼 때만 된다고 함 → 창에 'Wi-Fi·IP 저장'(B4) 하나만 남기고 IP 연결에서는 막음. '설정값 인쇄'(1F 1B 1F 67) 추가. 실기 Wi-Fi 저장은 미확인.
- 사용자 말 "BST프린터의경우 … 기본설정은 현재포스 ip값에 190~200번사이로 해줘": 창을 열 때 `free_find(True)`가 빈 IP 첫 번째를 넣음(그사이 입력한 값은 유지).
- 사용자 말 "와이파이프린터 설정시에사용가능한ip찿기는 두개다 동일하게 세팅해줘": TS400W 창도 열 때 `free_find(True)`. `free_default()`가 기본 IP를 넣는 규칙(빈 칸 / 처음 읽은 값이 DHCP·다른 네트워크 / SoftAP→공유기 모드로 바꿀 때; 이 네트워크의 고정 IP·IP로 연결 중·두 번째 읽기부터는 프린터 값 유지). 찾기는 owner.run이 아닌 별도 작업이라 그동안 읽기·저장 가능.
- 사용자 말 "TS400 정보읽어오기는되는데 설정이안되는데 뭐가문제일까?": **실제 TS400W(USB, 모듈 WIFI_INC)로 확인**(사용자 승인): 저장 명령(00000)은 정상, IP .199→.192→.199 변경·연결 확인. 문제는 둘: (1) 읽은 뒤 비밀번호 칸이 비어 있어 저장 거부(실제로는 모듈이 키를 돌려줌) → 같은 SSID·모드면 비워도 유지. (2) 저장 뒤 IP는 18~22초에 살아나는데 그 전에 USB로 읽으면 8바이트만 오고 계속 읽으면 9100이 닫힌 채로 남음 → `_sw_wifi_save`가 30초 아무것도 묻지 않고 한 번 읽어 `_sw_wifi_diff`로 비교, 이어서 IP 연결 확인. 쓴 '5''2'는 '2''1'로, 16진수는 소문자로 읽힘(정상).
  - 사용자 확인(2026-12-30): "TS400 설정되는건 확인했어".
- 사용자 말 "둘 다 바꿔줘 TS400은 'SLK SERIES'로 답할 때만, BST는 USB 번호로 바꿉니다": `_pi_usb_label`이 0483:5743 → 'BST PR-200', 0525:A700(공용 번호)은 GS I 67 답에 'SLK SERIES'가 있을 때만 '세우 SLK-TS400'. `_pi_usb_ask`는 별도 스레드, USB 프린터가 열려 있거나 작업 중이면 묻지 않음, 무응답 5번까지. 이름이 바뀌어도 고른 포트 유지(`_PSConn.rename`), 저장된 옛 이름도 인식(`_PI_USB_WAS`).
- 추가 테스트: test_wifi_iptest.py(6, 실제 로컬 소켓), test_free_ip.py(5).
- 테스트: test_usb_port.py(6), test_ui_v14.py(4), test_usb_read.py(7, 프린터처럼 답하는 이름 있는 파이프로 진짜 ReadFile·WriteFile·취소를 시험, Windows 전용) 추가. 실제 Windows(Python 3.14, Tk 9)에서 gui.py 전체를 800×600·800×530으로 통과(PIL 대신 창 캡처, 시리얼·USB·정리는 가짜). USB 프린터 실기 미검증.
- Windows에서 원래부터 실패하는 테스트: test_collect_survives_missing_windows, test_tab_flow(COM6 없는 PC), test_no_windows_never_raises(장치 관리자가 실제로 열림) — 리눅스 전제.
- Windows에서 빌드: v7 릴리스 EXE + PyPI pyinstaller 6.22.2 win32의 runw.exe. Windows용 Python 3.14는 zlib-ng라 해시가 다르게 나옴. Python의 DLLs\zlib1.dll(1.3.2)로 압축하고 Tcl/Tk 파일을 대소문자 구분 순서로 넣으면 변경 전 소스에서 147e46d7…이 그대로 재현됨(소스는 LF로 꺼내야 함).
- 새 시험판 EXE SHA256 0208837df72049c595d5918a747e2239c70922cd34545f59958c82db04e9edad (릴리스 안 함, 바로 앞 빌드 4c7af76d…). package.py V14(147e46d7…)는 이 변경들 전 빌드이고 아직 바꾸지 않음.
