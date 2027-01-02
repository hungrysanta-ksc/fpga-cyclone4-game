# 현재 NES 인계

[PR #198](../../docs/progress/pr-198.md) · [1492 설치 및 검증](../../docs/nes-fps1492.ko.md) · [로컬 빌드 자료](../../docs/development/RESUME.ko.md)

설치본은 저장소 옆 `probes/nes-window1492/handoff`에 있다. 저장과 설정을 백업하고 한 판본의 `sd2snes` 폴더 전체를 SD 루트에 복사한 뒤 전원을 다시 켠다. 일반 게임은 배포판을 사용한다. 60초 디버그판은 닌자거북이 3종 전용이다. [SRAM 이관과 백업](../../docs/nes-save1469.ko.md)을 참고한다.

닌자거북이는 1492 실기 측정으로 마무리했다. PR 병합을 확인한 뒤 새 브랜치에서 [미지원 매퍼와 샘플](../../docs/nes-compat1492.ko.md)을 대조한다. ARM 여유는 배포판 144바이트다. 라그랑주 포인트 한글판의 VRC7E는 별도 메모리 설계가 필요해 보류한다.

[콘트라 1423](../../docs/progress/pr-195.md)은 60초 실기 4회 모두 최종 ACK 1,781건으로 마무리했다.

## 앞선 실기 기준과 보존 자료

[PR #194](../../docs/progress/pr-194.md) · [회고](../../docs/nes-pr194-retrospective.ko.md) · [1412 실기](../../docs/nes-hardware1412.ko.md) · [시험 및 설치](../../docs/nes-fps1412.ko.md)

[1414](../../docs/nes-fps1414.ko.md)의 `nes-window1414`에서 fast ARM 링크, early 회귀 시험, edge 최종 보드, reference와 handoff를 보존한다.

캡틴 츠바사 2 실기 기준은 NES 1412다. 캡틴 츠바사 2 KURO7은 60초 4회 모두 29.80 FPS로 마무리했다. PR #194 병합 커밋 `0d3f5e4c`에서 [1413 호환성 작업](../../docs/nes-cart1413.ko.md)을 시작했다. `nes8` 7종의 실기 확인을 마쳤다. 1414부터 [콘트라 1412 기준](../../docs/nes-contra1412.ko.md)과 비교했다. 무입력 60초 2회의 평균은 16.19 FPS다. 캡틴 츠바사 2와 콘트라의 프레임 수는 합산하지 않는다.

1413의 두 ARM 링크는 `nes-window1413/arm02`, 설치본은 `nes-window1413/handoff`에 있다. 디버그와 배포의 Flash 여유는 각각 100 B와 160 B다. 1413은 MXR을 교체하고 4개를 추가해 총 35개다. [시험 방법과 생성 순서](../../docs/nes-cart1413.ko.md)를 따른다.

1412의 두 ARM 링크는 `nes-window1412/packed`에 있다. 로컬 `nes-window1411/paint` 및 1411의 두 SD ZIP, 1410의 보드와 기존 도구가 필요하다. 디버그와 배포의 Flash 여유는 각각 4B와 84B다. 회귀 검사에서 독립 검사·STOP·메뉴 복귀·저장·로드와 기존 31개 이미지의 해시를 확인한다. 실기 로그 원본과 ROM, 세이브, 설치 ZIP은 Git에 넣지 않는다.

## 이전 실험 기록

[1414 당시 인계 원문](HANDOFF-1414.ko.md)은 기존 상대 링크를 보존하기 위해 같은 폴더에 두었다. 과거의 ‘현재’와 ‘다음 작업’은 각 실험 당시의 기록이다. [MMC690 실기](../../docs/nes-hardware691-results.ko.md)의 성공 실행 20.71 FPS는 보존 중인 비교 자료다. 콘트라 측정과는 게임과 구간이 다르다.
