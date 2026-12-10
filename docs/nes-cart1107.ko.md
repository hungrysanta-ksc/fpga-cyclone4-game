# NES 1107 · StarTropics (USA)

배포판과 디버그판 중 하나를 골라 ZIP을 SD 루트에 풀고 기존 sd2snes 폴더에 덮어쓴다. 기존 ROM과 저장 파일은 그대로 둔다. 배포판은 시간 제한 없이 플레이할 수 있다. 디버그판은 60초 후 종료하며 진단 로그를 남긴다.

## 실기에서 확인할 순서

1. 배포판에서 nes2 폴더의 StarTropics (USA).nes를 실행한다. 빈 파일에 이름을 등록하고 챕터 1의 섬까지 진행한다.
2. 섬에서 움직인 뒤 L+R로 메뉴를 열어 빈 슬롯에 SAVE STATE를 실행한다. 다른 위치로 이동한 뒤 LOAD STATE로 위치와 화면이 돌아오는지, 이어서 움직일 수 있는지 확인한다.
3. 게임 자체의 저장을 마친 뒤 코어 메뉴에서 SRAM을 기록한다. EXIT TO MENU로 나가 같은 ROM을 다시 열고 등록한 이름과 진행 상황을 확인한다. 이후 앞서 만든 퀵세이브도 다시 불러온다.

문제가 있으면 디버그판에서 해당 동작을 반복한 뒤 다른 게임을 시작하기 전에 아래 파일을 복사한다. 로드 문제라면 사용한 슬롯의 .nsv 파일도 보존한다.

- nes-progress-debug1107.txt
- nes-game-last-debug1107.txt
- nes-frame-debug1107.bin
- nes-stop-debug1107.bin

## 지원 범위

NES 2.0 매퍼 4, 서브매퍼 1, PRG 256 KiB, CHR 256 KiB, 배터리 RAM 1 KiB인 이번 HKROM 배선을 추가했다. 선택 기준은 헤더와 실제 파일 크기다. 기존 MMC3 판별과 보드 파일은 유지한다. 서브매퍼가 없는 구형 덤프는 자동으로 MMC6로 추정하지 않는다.

[MMC6 사양](https://www.nesdev.org/wiki/MMC6)에 따라 $7000–$7FFF에서 1 KiB를 반복 매핑한다. $8000의 비트 5를 끄면 두 구역의 권한을 지우고, 꺼진 동안 $A001 기록을 무시한다. 각 512바이트 구역의 읽기와 쓰기 권한을 퀵세이브에서 복구한다. 기존 21,264바이트 슬롯 구조를 유지한다.

## 재현

1106 산출물에서 prepare_cart1107.py를 실행하고 build_fire1082.ps1 -Edition 1107로 두 모드를 링크한다. hkrom을 fit_nes_kirby1027.ps1 -KeepInputs로 빌드한다. check_cart1107.py로 두 ARM 링크와 메뉴 및 로컬 ROM 목록을 검사한다. test_cart1107.py capture로 Mesen의 챕터 1 장면을 얻은 뒤 Starter FLOAT 래퍼로 test_cart1107.ps1을 실행한다. package_cart1107.py가 각 검사 결과와 빌드 입력을 대조하고 두 ZIP을 만든다.

Mesen에서 게임을 진행해 얻은 장면을 RTL에 옮겨 새로 저장하고, 부분 복원 중 STOP 후 재시작해 정상 진행과 비교한다. 보드의 화면 캡처, ARM의 화면 계획, SD 파일 왕복, 코어 메뉴는 구간별로 검증한다. 실기에서의 전체 진행과 저장 유지 여부는 위 순서로 확인한다.
