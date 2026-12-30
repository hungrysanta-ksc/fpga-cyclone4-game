# NES 개발 현황

**NES는 진행 중이며 추가 완료 코어가 아니다.** [전체 현황](../../docs/PROJECT-STATUS.ko.md) · [현재 인계](HANDOFF.ko.md) · [새 PC 재개](../../docs/development/RESUME.ko.md)

## 현재 게임 실기 기준

[PR #197](../../docs/progress/pr-197.md)에서 드래곤퀘스트 IV 이무르 마을 이동, 천지를 먹다 II 대화, 파이널 판타지 III 전투창을 개선했다. [1458](../../docs/nes-cart1458.ko.md)에서는 여신전생으로 확인한 복원 보호를 41개 보드로 확대했다. 새 저장 경로와 분할 화면은 실기 확인 중이다.

[스타솔저 일본판 1429](../../docs/nes-fps1430.ko.md)의 16~54초 실기 3회는 모두 30.05 FPS였다. [1430](../../docs/progress/pr-196.md)에서 6종의 실기 플레이와 퀵세이브·퀵로드를 확인했다.

[콘트라 미국판 1423](../../docs/nes-fps1423.ko.md)은 무입력 60초 4회 모두 29.68 FPS로 마무리했다. [판본별 결과와 한계](../../docs/nes-pr195-retrospective.ko.md)

[캡틴 츠바사 2 KURO7 1412](../../docs/nes-hardware1412.ko.md)는 60초 4회 모두 29.80 FPS였다. [가라가 1310](../../docs/progress/pr-191.md)은 별도의 회귀 대조군이다.

### 이전 게임별 기록

60초 무입력 성능 시험의 실기 기준은 모험도 4 MMC955다. 같은 게임·구간 안에서 오프닝 1–30초와 데모 30–60초의 표시 FPS를 비교한다. 커비·이카리 III·요괴도중기는 추가 시험 대상이며, 게임별 로더·보드 지원 상태를 따로 기록한다. [무입력 데모 목록과 재현 절차](../../docs/nes-demos968-results.ko.md) · [모험도 4 MMC966 실측](../../docs/nes-hardware966-results.ko.md)

### SMB3 실기 기록

MMC807의 SMB3 첫 레벨은 5–40초 19.03 fps, 40–55초 18.47 fps다. MMC808은 중간 성 다음 스테이지를 통과했고 139선에서 스프라이트 항목 33개가 겹친 화면을 한 번 건너뛴 뒤 직접 종료로 메뉴에 복귀했다. [실기 판정과 다음 작업](../../docs/progress/pr-162.md#mmc807808-실기-결과)

### 이전 대조 기록

PR155 병합 후 개발 기준은 MMC690이며, 다음 수치는 보존 대조군 MMC666의 기록이다. 실기에서 60.32초에 1,221화면(20.24fps)을 표시하고 메뉴로 복귀했다. 5–40초 19.63fps, 40–55초 19.33fps, 5–55초 19.54fps다. MMC662보다 초반은 소폭 상승하고 후반은 하락했으나 map·OBJ 작업량이 크게 달라 구현만의 개선·회귀를 확정하지 않는다. [실기 비교](../../docs/nes-hardware667-results.ko.md)

실기 비교 기준은 완료 시각 5–40초·40–55초다. 시작 실패 로그는 따로 쌓고 NROM476 문양 시험(23.84fps)은 별도 회귀로 보존한다. [MMC666 설치](../../docs/nes-mmc666-trial.ko.md)

## 소스와 기록

- 연결 RTL/firmware: `src/nes`, SNES: `snes/video_probe`, 생성/분석 도구: `tools`.
- 실제 선택 소스와 로컬 입력은 [재현 범위](REPRODUCING.ko.md)에 구분한다. `src/nes`를 임의로 모아 현재 보드 이미지를 만들지 않는다.
- [PR별 진척](../../docs/progress/README.md) · [이전 문서 원문](../../docs/progress/archive/README.md). 과거 Current/NEXT는 당시 기록이다.

재개 시 수신·출력/SEAL의 실제 바이트와 이미 존재하는 capture/export/표시 중첩을 확인한다. MCU_RDY를 source-ready IRQ로 가정하지 않는다. 자세한 예산·보존·완료 조건은 현재 인계에서 관리한다.
