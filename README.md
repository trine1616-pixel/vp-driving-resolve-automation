# VP Driving Resolve Automation

DaVinci Resolve Studio에서 9대 DJI 액션캠 드라이빙 플레이트 작업을 자동화하기 위한 도구입니다.

## 주요 흐름

1. 번호가 붙은 회차 폴더를 선택합니다. 예: `02_`, `03_`, `04_`, `06_`, `08_`, `09_`, `10_`, `12_`, `14_`
2. `Premiere 회차 준비`를 누르면 MP4 내장 타임코드 기준으로 Premiere용 XML을 생성합니다.
3. Premiere에는 `take_sync_master`와 `take_9up_preview` 두 시퀀스가 준비됩니다.
4. Resolve가 필요하면 `Resolve 회차 준비`로 9up 프리뷰 확인용 타임라인을 따로 준비합니다.
5. Resolve에서 사람이 사용 가능한 구간을 찾아 In/Out을 설정하면 앱에서 `현재 In/Out 추가`로 구간을 여러 개 저장할 수 있습니다.
6. 저장된 구간들은 Resolve에서 9up 검수/공유용 프리뷰 렌더 큐로만 사용합니다.

## Premiere 전달

Premiere Pro는 FCPXML을 직접 가져오는 방식보다 Final Cut Pro 7 XML 호환 경로가 안전합니다. `Premiere 회차 준비`는 Resolve 없이 `*_premiere_9up.xml`을 만들고, 가능하면 Premiere Pro 2026으로 바로 엽니다. Premiere에서는 이 XML을 가져온 뒤 실제 사용 구간을 잡고 NotchLC 같은 특수 코덱으로 최종 렌더링합니다.

`Premiere XML 내보내기`는 Resolve에서 이미 만든 타임라인을 Premiere로 넘길 때 사용하는 별도 기능입니다.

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
