# NES 1081 · 파이어 엠블렘 한글판

## 설치와 실기 확인

디버그판과 배포판 중 하나를 골라 ZIP 안의 `sd2snes` 폴더를 SD 루트에 덮어쓴다. SD 파일 메뉴에서 평소처럼 `Fire Emblem v43 (K).nes`를 직접 선택한다. 배포판에는 게임 시간 제한이 없다.

1. 처음 화면에서 타이틀까지 기다린 뒤 게임을 시작한다. 한글 글자와 캐릭터 타일이 함께 표시되는지 확인한다.
2. 첫 맵에서 유닛을 움직인 뒤 `L+R+START`로 코어 메뉴를 열고 `SAVE STATE`로 저장한다. 저장 위치를 알아볼 수 있게 유닛이나 커서를 옮긴다.
3. `LOAD STATE`로 위치와 화면이 복구되고 조작되는지 확인한다. `EXIT TO MENU`로 나간 뒤 같은 ROM을 다시 선택해 같은 슬롯을 불러온다. 게임 자체의 저장을 한 경우에는 코어 메뉴의 SRAM 저장도 확인할 수 있다.
4. 와이와이월드 2는 기존 슬롯을 두 번 연속 불러온 뒤 조작과 메뉴 복귀를 확인한다.

디버그판에서 멈추면 다음 게임을 실행하기 전에 SD의 `sd2snes/nes-progress-debug1081.txt`를 복사한다. 정상 종료했다면 같은 폴더의 `nes-game-last-debug1081.txt`, `nes-frame-debug1081.bin`, `nes-stop-debug1081.bin`도 함께 보관한다.

## 적용 범위

이 한글판은 매퍼 165(Waixing SH2), PRG ROM 512 KiB, CHR ROM 128 KiB, CHR RAM 4 KiB와 배터리 RAM 8 KiB를 사용한다. 이전 ARM은 헤더를 읽은 직후 이 조합을 거절했다. 새 ARM은 헤더와 메모리 구성으로 전용 보드를 선택한다. PPU가 특정 패턴 주소를 읽으면 해당 절반의 뱅크를 다음 읽기부터 바꾼다. 퀵세이브에는 두 절반의 선택 상태와 CHR RAM을 함께 저장한다.

와이와이월드 2의 VRC4 보드에서는 퀵로드용 STOP을 받으면 검증된 ROM 길이를 보존한다. 일반 종료와 새 ROM 적재에서는 재사용 자격을 해제한다. 악마성 전설은 1080에서 사용자가 스테이지 진행과 퀵로드를 확인했다.

`Final Fantasy III (Japan).nes`의 NES 2.0 헤더도 기존 FF3 보드를 선택한다. 비교한 iNES 일본판과 실제 PRG 512 KiB가 전부 일치했다. 저장 파일은 기존처럼 헤더를 포함한 ROM 식별자로 찾으므로 각 판본에서 만든 슬롯을 해당 판본으로 불러온다.

## 개발 검증

같은 ROM으로 무입력과 START·A 입력을 각각 3,600필드 재생했다. Mesen에서 무입력은 타이틀과 유닛 소개로, 입력한 쪽은 1장 지도와 대화·유닛 메뉴로 진행됐다. 보드의 CPU·PPU 부팅 시험은 별도로 첫 표시와 슬롯 복원 뒤 명령 읽기를 확인한다. 매퍼 동작의 기준은 [Mesen2 MMC3_165 소스](https://github.com/SourMesen/Mesen2/blob/master/Core/NES/Mappers/Mmc3Variants/MMC3_165.h)에 있다.

보드 생성기는 `tools/prepare_sh21081.py`와 `tools/prepare_vrc4_stop1081.py`다. `tools/prepare_fire1081_arm.py`로 두 ARM 프로필을 생성·검사하고 `verify-vrc4`로 와이와이월드 2의 기존 슬롯 경로를 확인한다. `tools/test_fire1081.py`의 `reference`, `start-route`, `chapter-trace`, `boot`, `pixels`는 참조 실행·1장 매퍼 추적·RTL 부팅·두 최종 링크의 화면 대조에 사용한다. Questa 시험은 프로젝트의 Starter FLOAT 래퍼로 순차 실행한다. 설치본 검증과 재생성은 `tools/package_fire1081.py`, 수치와 설치본 해시는 `analysis/nes-fire1081.json`에서 확인할 수 있다.
