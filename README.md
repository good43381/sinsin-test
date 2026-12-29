# 신신엠엔씨-테스트

POS·키오스크 매장 장비를 점검하는 Windows 10/11용 프로그램입니다. v8부터 32비트 프로그램 하나로 32비트·64비트 Windows에서 모두 실행됩니다.

- **프린터:** COM1~10 영수증 프린터 출력 시험, 금전함, IP 프린터(9100/5000·직접 입력), 장치 관리자 열기, 이 PC의 이름·IP·방화벽 상태 확인
- **로고테스트 (v11, 프린터 탭 안 '프린터 테스트' 옆):** 빅솔론 SPP-300 프린터 메모리에 로고 저장(FS q)·저장된 로고 출력(FS p)·저장 없이 한 번 출력(GS v 0)·저장된 로고 지우기(프린터 5종 선택). EPSON EU-m30(v13)은 Epson NV 그래픽(GS ( L, 키 코드 01)으로 저장·출력·지우기. PNG·JPG·BMP·GIF, 흑백·디더링 미리보기, 저장·지우기 전 확인창
- **프린터 세팅 (v11, 로고테스트 옆):** 빅솔론 SPP-300, 세우 TS100·TS400, CPP3000, SCP-380CII, EPSON EU-m30(v13)의 통신 속도·농도·커터 등 설정을 COM, USB 또는 설치된 프린터 드라이버(v13)로 바꿈(적용 전 확인창)
- **장비확인:** 이 PC가 어떤 POS·키오스크인지 판정(실측해서 넣은 장비 목록, data/devices.json), 터치 IC 확인, 전체 화면 터치 테스트, USB 체크(v10: 꽂힌 USB 장치·COM 포트의 상태·오류 코드·드라이버), 하드디스크(v10: 모델·용량·사용 시간·S.M.A.R.T./NVMe 상태; 모두 읽기만 함)
- **디스크:** 용도별 사용량, 안전도 색, 큰 파일·종류별 보기
- **임시파일 정리:** 사용자·Windows Temp, 인터넷 임시파일, 다운로드, 브라우저 캐시 정리(휴지통 또는 일괄 삭제)

## 받기

[Releases](../../releases/latest)에서 `sinsin-test.exe`를 받아 아무 이름으로 저장해 실행하면 됩니다.
설치는 필요 없습니다. 코드 서명이 없어서 Windows SmartScreen이나 백신이 경고할 수 있습니다.

**v6 이하를 쓰고 있거나 32비트 Windows PC라면** 한 번만 직접 최신 EXE로 바꿔 주세요. v7부터는 프로그램이 스스로 업데이트하고, v8부터는 켤 때 바로 한 번 확인합니다.

## 자동 업데이트 (v7부터)

| 무엇 | 어디서 | 언제 반영 |
|---|---|---|
| 프로그램 | 이 저장소의 최신 Release에 있는 `sinsin-test.exe` | 켤 때 확인 → **“업데이트할까요?” 물어본 뒤** 받아서 바꾸고 다시 시작 |
| 장비 목록 | 이 저장소 `main` 브랜치의 [`data/devices.json`](data/devices.json) | 켤 때 확인 → `data_version`이 더 높으면 **묻지 않고 바로** 사용 |

- 받은 EXE는 릴리스 설명의 `SHA256:` 값과 같을 때만 씁니다. 다르면 아무것도 바꾸지 않습니다.
- 지금 EXE는 `이름.exe.old`로 바꿔 두고 새 파일을 넣은 뒤 다시 시작합니다. 실패하면 원래 파일로 되돌립니다.
- 인터넷이 없으면 확인을 건너뛰고 그대로 실행합니다. 마지막으로 받은 장비 목록은
  `%LOCALAPPDATA%\신신엠엔씨-테스트\devices.json`에 저장해 두고 씁니다.
- 장비확인 탭 맨 아래에 프로그램 버전, 장비 데이터 버전과 출처, **업데이트 확인** 버튼이 있습니다.
- 연결하는 곳은 `api.github.com`, `raw.githubusercontent.com`, `github.com`(릴리스 파일)뿐입니다.

## 장비 목록 고치기 (`data/devices.json`)

GitHub에서 [`data/devices.json`](data/devices.json)을 열고 연필 아이콘(Edit)으로 고친 뒤 **Commit changes**를 누르면,
설치된 v7 이상 프로그램이 **다음에 켤 때(또는 ‘업데이트 확인’을 누를 때)** 바로 새 목록으로 판정합니다.
GitHub가 파일을 몇 분 캐시하므로 반영까지 최대 5분쯤 걸릴 수 있습니다.

1. 고친 뒤 맨 위 `"data_version"` 숫자를 **반드시 1 올려 주세요.** 숫자가 같거나 낮으면 프로그램이 받지 않습니다.
2. 모델 하나가 `{ … }` 묶음 하나입니다. 묶음 사이에 쉼표(`,`)가 있어야 합니다.
3. 형식이 틀린 파일은 프로그램이 쓰지 않고 지금 목록을 그대로 씁니다. PC에서 미리 확인하려면 `python tools/check_data.py`.

| 항목 | 뜻 | 예 |
|---|---|---|
| `maker`, `name`, `kind` | 제조사, 모델 이름, 종류 (필수) | `"아임유"`, `"J100"`, `"POS"` |
| `codes` | 본체 정보·프린터 이름에서 찾을 모델 코드 | `["J100"]` |
| `cpu`, `cpu_label` | CPU 이름에 들어 있어야 할 글자 / 화면 표시용 | `["J1900"]`, `"Celeron J1900"` |
| `screen`, `res` | 화면 설명 / 해상도 (긴 변, 짧은 변) | `"15\""`, `[[1024, 768]]` |
| `touch` | 터치 IC (`SiS`, `ACDC`, `EETI (eGalax)`, `ILITEK`) | `["EETI (eGalax)"]` |
| `com` | 시리얼 포트 개수 | `6` |
| `smbios` | 실제 장비에서 잰 본체 정보. 모두 맞아야 ‘확인’ | `[["SystemProductName", "EIBD-SGA"]]` |
| `bios` | 참고용 BIOS 값 | `[["BIOSVersion", "5.6.5"]]` |
| `usb` | USB (VID, PID). PID가 `""`이면 그 제조사 아무 장치 | `[["1504", "001F"]]` |
| `os`, `printer`, `note`, `source`, `verdict` | 기타 설명 | |

장비확인 탭의 **PC 정보 복사** 결과를 보내 주시면 `smbios` 등을 채워 ‘후보’를 ‘확인’으로 바꿀 수 있습니다.
이 파일은 글자 자료로만 읽히고 실행되지 않습니다. 저장소에 쓸 수 있는 사람(주인과 초대한 사람)만 고칠 수 있습니다.

## 새 프로그램 버전 올리기

[RELEASING.md](RELEASING.md)를 보세요. 요약: `src/updater.py`의 `_UP_VERSION`을 올려 빌드하고,
태그 `v8`처럼 더 큰 번호로 Release를 만들어 `sinsin-test.exe`와 `SHA256:` 줄을 올립니다.

## 폴더

| 경로 | 내용 |
|---|---|
| `src/` | 기능 소스(Tkinter)와 단위 테스트(`test_*.py`), 빌드 도구 `package.py`, `combine.py` |
| `data/devices.json` | 장비 목록(빌드할 때 EXE 안에도 들어감) |
| `checks/gui.py` | 화면 검사(가상 데이터, 스크린샷) |
| `tools/` | `release.py`(릴리스 준비), `check_data.py`(장비 목록 검사) |
| `사용안내.txt`, `화면예시/` | 사용 안내와 화면 |

### 빌드 방식

기존 프린터 테스터 부분은 소스가 없고 EXE 안의 바이트코드로만 있습니다. 그래서 EXE는 저장소에 넣지 않고
**Release에만** 올립니다. `src/package.py`가 이전 버전 EXE(PyInstaller, Python 3.14)를 읽어 `src/`의 소스와
`data/devices.json`을 합친 확장 모듈만 바꿔 넣습니다(이전 EXE의 SHA256이 `package.py` 목록에 있어야 함).

```
python src/package.py <이전 EXE> output/신신엠엔씨-테스트.exe
```

테스트(Linux 예: `python3-tk`, `xvfb`):

```
cd src && xvfb-run -a python3 -m unittest discover -p "test_*.py"
xvfb-run -a python3 checks/gui.py            # Pillow, 한글 글꼴 필요
```
