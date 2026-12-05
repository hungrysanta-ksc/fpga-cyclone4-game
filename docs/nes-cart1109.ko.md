# NES 1109 · Legend of the Ghost Lion (USA)

배포판은 시간 제한 없이 플레이할 수 있다. 디버그판은 60초 후 종료하며 로그를 남긴다. 두 ZIP 중 하나만 SD 루트에 풀어 기존 sd2snes 폴더에 덮어쓴다. ROM과 기존 저장 파일은 그대로 둔다.

## 실기 확인

1. 배포판에서 nes2 폴더의 Legend of the Ghost Lion (U).nes를 선택한다. 오프닝이 지나고 동굴에서 직접 움직일 수 있을 때까지 진행한다.
2. L+R로 코어 메뉴를 열고 빈 슬롯에 SAVE STATE를 실행한다. 다른 위치로 이동한 뒤 LOAD STATE로 돌아와 위치·대화창·조작을 확인한다. EXIT TO MENU로 나가 같은 ROM을 다시 실행한 뒤에도 해당 슬롯을 불러온다.
3. 게임 안에서 진행 상황을 저장할 수 있는 지점에서 저장한다. 코어 메뉴에서 SRAM을 기록한 뒤 메뉴로 나가 게임을 다시 실행한다. 게임 자체의 이어하기로 진행 상황을 확인한다. 퀵세이브와 SRAM은 별개다.

문제가 있으면 디버그판에서 재현한 뒤 다음 게임을 실행하기 전에 아래 로그와 관련 슬롯 파일을 복사한다.

- nes-progress-debug1109.txt
- nes-game-last-debug1109.txt
- nes-frame-debug1109.bin
- nes-stop-debug1109.bin

## 변경 범위와 검증

기존 MMC1B 경로의 PRG ROM 128 KiB, CHR ROM 128 KiB 구성에서 배터리 유무를 헤더에 따라 구분한다. iNES의 RAM 크기 0 또는 1과 NES 2.0의 8 KiB 비휘발성 RAM 표기를 지원한다. 칩앤데일 1처럼 배터리 없는 구성은 SRAM 저장을 계속 차단한다. FPGA, 65816 프로그램, 저장 파일 형식은 유지한다.

1108 산출물과 1104의 s1rom 빌드에서 prepare_cart1109.py를 실행한다. build_fire1082.ps1 -Edition 1109로 양쪽 펌웨어를 링크하고 check_cart1109.py를 실행한다. test_cart1109.py capture로 Mesen의 오프닝 이후 동굴 장면을 얻고 Starter FLOAT 래퍼에서 test_cart1109.ps1을 실행한다. package_cart1109.py는 기존 FPGA 이미지와 해당 빌드 입력, 복원 전후 CPU·픽셀 비교, SPI, 두 펌웨어의 파일 왕복 및 화면 계획을 검사한다. 이 검사는 실기 전체 경로와 게임 자체의 이어하기를 대신하지 않는다.
