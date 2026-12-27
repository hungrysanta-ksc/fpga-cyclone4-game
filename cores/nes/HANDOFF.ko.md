# 현재 NES 인계

[PR #195](../../docs/progress/pr-195.md) · [회고](../../docs/nes-pr195-retrospective.ko.md) · [1423 실기와 검증](../../docs/nes-fps1423.ko.md) · [로컬 빌드 자료](../../docs/development/RESUME.ko.md)

콘트라는 1423에서 마쳤다. 60초 4회 모두 최종 ACK 1,781건이다. 디버그판과 배포판은 `nes-window1423/handoff`에 있으며 ARM Flash 여유는 각각 72 B와 80 B다. 저장·로그를 백업하고 사용할 판본의 `sd2snes` 폴더를 SD 루트에 복사한다. 원복할 때는 이전 판본의 펌웨어와 보드 이미지를 함께 복원한다.

병합 확인 뒤 새 브랜치에서 [다음 호환성 9종과 스타솔저](../../docs/nes-fps-candidates1367.ko.md) 순으로 진행한다. `debug1423 (4)`는 ROM CRC32 `54690480`인 스타솔저의 단독 측정이다.

## 앞선 실기 기준과 보존 자료

[PR #194](../../docs/progress/pr-194.md) · [회고](../../docs/nes-pr194-retrospective.ko.md) · [1412 실기](../../docs/nes-hardware1412.ko.md) · [시험 및 설치](../../docs/nes-fps1412.ko.md)

[1414](../../docs/nes-fps1414.ko.md)의 `nes-window1414`에서 fast ARM 링크, early 회귀 시험, edge 최종 보드, reference와 handoff를 보존한다.

캡틴 츠바사 2 실기 기준은 NES 1412다. 캡틴 츠바사 2 KURO7은 60초 4회 모두 29.80 FPS로 마무리했다. PR #194 병합 커밋 `0d3f5e4c`에서 [1413 호환성 작업](../../docs/nes-cart1413.ko.md)을 시작했다. `nes8` 7종의 실기 확인을 마쳤다. 1414부터 [콘트라 1412 기준](../../docs/nes-contra1412.ko.md)과 비교했다. 무입력 60초 2회의 평균은 16.19 FPS다. 캡틴 츠바사 2와 콘트라의 프레임 수는 합산하지 않는다.

1413의 두 ARM 링크는 `nes-window1413/arm02`, 설치본은 `nes-window1413/handoff`에 있다. 디버그와 배포의 Flash 여유는 각각 100 B와 160 B다. 1413은 MXR을 교체하고 4개를 추가해 총 35개다. [시험 방법과 생성 순서](../../docs/nes-cart1413.ko.md)를 따른다.

1412의 두 ARM 링크는 `nes-window1412/packed`에 있다. 로컬 `nes-window1411/paint` 및 1411의 두 SD ZIP, 1410의 보드와 기존 도구가 필요하다. 디버그와 배포의 Flash 여유는 각각 4B와 84B다. 회귀 검사에서 독립 검사·STOP·메뉴 복귀·저장·로드와 기존 31개 이미지의 해시를 확인한다. 실기 로그 원본과 ROM, 세이브, 설치 ZIP은 Git에 넣지 않는다.

## 이전 실험 기록

[1414 당시 인계 원문](HANDOFF-1414.ko.md)은 기존 상대 링크를 보존하기 위해 같은 폴더에 두었다. 과거의 ‘현재’와 ‘다음 작업’은 각 실험 당시의 기록이다. [MMC690 실기](../../docs/nes-hardware691-results.ko.md)의 성공 실행 20.71 FPS는 보존 중인 비교 자료다. 콘트라 측정과는 게임과 구간이 다르다.
