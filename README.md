# VP Driving 9up TC Prep

9대 DJI 액션캠 드라이빙 플레이트 클립을 Premiere Pro에서 바로 확인할 수 있도록 준비하는 단일 목적 도구입니다.

## 하는 일

1. 회차 폴더에서 `02_`, `03_`, `04_`, `06_`, `08_`, `09_`, `10_`, `12_`, `14_`로 시작하는 클립을 감지합니다.
2. 각 MP4의 내장 타임코드를 읽고 가장 이른 타임코드를 기준으로 클립 위치를 계산합니다.
3. Premiere용 Final Cut Pro 7 XML을 생성합니다.
4. Premiere XML 안에는 `take_9up_preview` 시퀀스 하나가 들어갑니다.
5. Premiere 시퀀스는 9개 비디오 트랙을 3x3 멀티뷰로 배치하고, 원본 오디오 트랙도 같이 포함합니다.
6. Resolve에서는 같은 회차 폴더로 9up 확인용 타임라인을 만들거나, 현재 타임라인에 9up 레이아웃만 다시 적용할 수 있습니다.
7. Premiere에서 싱크와 In/Out을 잡은 9up 시퀀스를 XML로 내보내면, 카메라별 원본 렌더용 시퀀스 9개를 새 XML로 만들 수 있습니다.

## 9up 배치

| 상단 | 상단 | 상단 |
| --- | --- | --- |
| `10` | `12` | `02` |
| `09` | `14` | `03` |
| `08` | `06` | `04` |

## 사용 방법

이미지 포함 한글 매뉴얼은 [docs/manual.html](docs/manual.html)에 있습니다.

```bash
cd /Users/trine/Documents/vp_driving/sync_analysis
./launch_resolve_automation_gui.command
```

앱에서 다음 순서로 사용합니다.

1. `폴더 선택`으로 회차 폴더를 선택합니다.
2. 누락/중복 카메라가 없는지 확인합니다.
3. 필요하면 시퀀스 해상도를 조정합니다.
4. Resolve에서 확인할 때는 `Resolve 회차 준비` 또는 `9up 적용`을 사용합니다.
5. Premiere로 넘길 때는 `Premiere 9up TC 준비`를 누릅니다.
6. 생성된 XML은 기본적으로 `회차폴더/outputs/{take_name}_premiere_9up.xml`에 저장됩니다.
7. Premiere에서 9up 시퀀스의 싱크를 수정한 뒤 FCP 7 XML로 내보냅니다.
8. 앱의 `원본 렌더` 탭에서 그 XML, 렌더 이름, In/Out 프레임 또는 타임코드를 입력하고 `카메라별 원본 시퀀스 생성`을 누릅니다.

Premiere의 FCP 7 XML은 시퀀스 In/Out 점을 저장하지 않는 경우가 많습니다. 그래서 `원본 렌더` 탭의 In/Out 입력칸을 비우면 XML 전체 구간을 사용합니다.

`원본 렌더` 탭에서 생성되는 시퀀스명은 `카메라번호_렌더 이름`입니다. 예: `02_지정한_이름`. 이 시퀀스들은 9up용 Scale/Position 값을 제거하고, 선택 구간 기준의 원래 싱크 위치와 source in/out을 보존한 원본 클립으로 배치합니다. Premiere 또는 Media Encoder에서 카메라별 렌더를 걸 때 사용합니다.

`생성 후 Premiere Pro 2026으로 열기`가 켜져 있으면 XML 생성 후 Premiere import가 바로 시작됩니다. 자동 열기가 실패하면 `Finder에서 보기`로 XML 위치를 열고 Premiere에서 직접 Import하면 됩니다.

## 설치

첫 실행 전 프로젝트 루트에서 Python 가상환경과 의존성을 준비합니다.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

이 도구는 미디어 정보를 읽기 위해 `ffprobe`를 사용합니다. `ffprobe`가 없다면 Homebrew로 설치합니다.

```bash
brew install ffmpeg
```

## macOS 앱 빌드

다른 Mac에 전달할 `.app`과 zip 파일은 아래 명령으로 만듭니다.

```bash
cd /Users/trine/Documents/vp_driving
scripts/build_macos_app.sh
```

빌드 결과:

- `dist/VP Driving 9up TC Prep.app`
- `dist/VP_Driving_9up_TC_Prep_mac_arm64.zip`

현재 빌드 스크립트는 실행한 Mac의 아키텍처로 앱을 만듭니다. Apple Silicon Mac에서 만들면 `arm64` 앱이 생성됩니다. Intel Mac용 앱이 필요하면 Intel Mac에서 같은 스크립트로 다시 빌드합니다.

## 범위

현재 버전은 한 가지 작업 흐름에 집중합니다.

- Premiere용 9up 레이아웃 XML 생성
- MP4 내장 타임코드 기반 싱크 배치
- 원본 오디오 트랙 포함
- Resolve용 9up 확인 타임라인 준비
- 현재 Resolve 타임라인에 9up 레이아웃 적용
- Premiere용 카메라별 원본 렌더 시퀀스 XML 생성

Resolve In/Out 구간 관리와 Resolve 렌더 큐 기능은 앱 화면에서 제거했습니다.

## 버전관리 주의

원본 영상, 프록시, 렌더/출력 결과물은 Git에 올리지 않습니다. `.gitignore`에서 `sync_sample/`, `*.MP4`, `renders/`, `outputs/`를 제외합니다.
