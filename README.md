# VP Driving Resolve Automation

DaVinci Resolve Studio에서 9대 DJI 액션캠 드라이빙 플레이트 작업을 자동화하기 위한 도구입니다.

## 주요 흐름

1. 번호가 붙은 회차 폴더를 선택합니다. 예: `02_`, `03_`, `04_`, `06_`, `08_`, `09_`, `10_`, `12_`, `14_`
2. 앱에서 Resolve 타임라인을 준비합니다.
3. Resolve에서 클립을 선택하고 `Clip > Auto Align Clips > Based on Waveform`으로 싱크를 맞춥니다. 앱이 만드는 타임라인은 후방 카메라 `06`을 기준 트랙으로 먼저 배치합니다.
4. 앱에서 9up 레이아웃을 적용합니다.
5. Premiere에서 실제 클립별 렌더를 할 수 있도록 `Premiere XML 내보내기`로 싱크된 타임라인을 FCP 7 XML로 출력합니다.
6. Resolve에서 사람이 사용 가능한 구간을 찾아 In/Out을 설정합니다.
7. 앱에서 `현재 In/Out 추가`로 구간을 여러 개 저장합니다.
8. 저장된 구간들은 Resolve에서 9up 검수/공유용 프리뷰 렌더 큐로만 사용합니다.

## Premiere 전달

Premiere Pro는 FCPXML을 직접 가져오는 방식보다 Final Cut Pro 7 XML 호환 경로가 안전합니다. 이 도구는 Resolve의 싱크된 타임라인을 `*_premiere_sync.xml`로 내보냅니다. Premiere에서는 이 XML을 가져온 뒤 실제 사용 구간을 잡고 NotchLC 같은 특수 코덱으로 최종 렌더링합니다.

## 싱크 주의

Resolve의 멀티캠 생성 싱크와 타임라인 위 `Auto Align Clips`는 실패 조건이 다릅니다. 멀티캠 싱크가 성공한 클립도 타임라인 Auto Align에서는 기준 클립, 트랙 순서, 선택 상태에 따라 실패할 수 있습니다. 현재 앱은 `06`을 기준 트랙으로 먼저 놓고, 싱크가 끝난 뒤 9up 레이아웃을 적용하는 흐름을 기본값으로 사용합니다.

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

원본 영상, 프록시, 렌더/출력 결과물은 Git에 올리지 않습니다. `.gitignore`에서 `sync_sample/`, `*.MP4`, `renders/`, `outputs/`를 제외합니다.
