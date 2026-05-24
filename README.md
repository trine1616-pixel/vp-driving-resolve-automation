# VP Driving Resolve Automation

DaVinci Resolve Studio에서 9대 DJI 액션캠 드라이빙 플레이트 작업을 자동화하기 위한 도구입니다.

## 주요 흐름

1. 번호가 붙은 회차 폴더를 선택합니다. 예: `02_`, `03_`, `04_`, `06_`, `08_`, `09_`, `10_`, `12_`, `14_`
2. 앱에서 Resolve 타임라인을 준비합니다.
3. Resolve에서 클립을 선택하고 `Clip > Auto Align Clips > Based on Waveform`으로 싱크를 맞춥니다.
4. 앱에서 9up 레이아웃을 적용합니다.
5. Resolve에서 사람이 사용 가능한 구간을 찾아 In/Out을 설정합니다.
6. 앱에서 `현재 In/Out 추가`로 구간을 여러 개 저장합니다.
7. 저장된 구간들을 Resolve 렌더 큐에 등록하고 필요하면 바로 렌더를 시작합니다.

## 실행

```bash
cd sync_analysis
./launch_resolve_automation_gui.command
```

첫 실행 전에는 프로젝트 루트에서 의존성을 설치합니다.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## 버전관리 주의

원본 영상, 프록시, 렌더 결과물은 Git에 올리지 않습니다. `.gitignore`에서 `sync_sample/`, `*.MP4`, `renders/`를 제외합니다.

