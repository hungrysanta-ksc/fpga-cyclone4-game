# NES 1089 · 파이어 엠블렘 한글판 두 종류

디버그판과 배포판 중 한 가지만 골라 ZIP 안의 `sd2snes` 폴더를 SD 루트에 덮어쓴다. 펌웨어와 새 보드 `nes-m165x.bi3`를 함께 갱신한다. 기존 v43은 계속 `nes-m165.bi3`를 사용한다. 게임 파일과 세이브는 포함하지 않는다.

## 실기 확인 순서

1. `Fire Emblem v0.1.0 (K) by mcpads.nes`에서 먼저 타이틀과 1장 진입을 확인한다. 이 판본은 상위 CHR ROM에서 그래픽을 읽는다.
2. 대화창의 얼굴·한글과 전투 진입을 확인한다. 전투 직전에 `L+R+START`로 빈 슬롯에 저장하고, `LOAD STATE`를 두 번 시도해 같은 장면에서 조작이 이어지는지 확인한다.
3. 중단 저장 후 코어 메뉴에서 SRAM을 저장한다. `EXIT TO MENU`를 선택하고 같은 게임을 다시 실행해 SRAM과 퀵로드를 확인한다.
4. `Fire Emblem (J-K_v1.4_261127).nes`에서도 같은 순서로 확인한다. 두 판본은 내용이 달라 슬롯을 공유하지 않는다.

배포판은 시간 제한 없이 플레이한다. 60초 디버그판을 사용했다면 다음 실행 전에 `nes-progress-debug1089.txt`, `nes-game-last-debug1089.txt`, `nes-frame-debug1089.bin`, `nes-stop-debug1089.bin`을 판본별로 복사한다. 정상 종료되지 않은 경우 남아 있는 파일만 보관한다.

## 지원 범위

NES 2.0 매퍼 165에서 PRG ROM 512 KiB, CHR ROM 256 KiB, CHR RAM 4 KiB, 배터리 RAM 8 KiB 조합을 추가했다. CHR ROM 58~63페이지의 24 KiB가 모두 같은 바이트인지 로딩 중 검사한다. v0.1.0은 00, v1.4는 FF로 채워져 있다. 내용이 다른 경우 실행을 중단한다. 파일명이나 특정 게임의 해시로 이 구성을 선택하지 않는다.

CHR 뱅크 레지스터에 0을 쓰면 쓰기 가능한 페이지를 선택하고, 1~3을 쓰면 읽기 전용 0페이지를 선택한다. 58~63페이지는 같은 데이터를 가진 58페이지에서 읽는다. 내부 59페이지는 RAM과 스냅숏에 사용한다. 나머지 태그는 두 비트면 사이에서 뱅크가 바뀌는 FD 타일에 사용한다. 첫 비트면이 16~31페이지인 조합을 묶고 나머지는 기존 예외 기록을 사용한다. 예외 용량과 화면 독립 검사는 유지한다.

## 검증 재현

1084 보드와 1088 두 ARM 빌드에서 `tools/prepare_cart1089.py`로 입력을 만든다. `build_fire1082.ps1 -Edition 1089`를 debug와 release에 각각 실행하고 `fit_nes_kirby1027.ps1`에서 `-KeepInputs`로 보드 전체를 빌드한다. `reference_cart1089.py`로 두 판본의 PPU 주소 표본을 수집한 뒤 Starter FLOAT 래퍼에서 `test_cart1089.ps1`을 실행한다. `check_cart1089.py`로 ARM·저장·화면을 대조한 뒤 `package_cart1089.py`로 묶는다. 수치는 `analysis/nes-cart1089.json`에 기록한다.
