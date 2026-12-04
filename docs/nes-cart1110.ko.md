# NES 1110 · 덕테일즈 2 한글판

배포판은 시간 제한이 없다. 디버그판은 실행 후 60초에 종료하고 진단 기록을 남긴다. 둘 중 하나만 SD 루트에 풀어 기존 sd2snes 폴더에 덮어쓴다. ROM과 기존 세이브 파일은 그대로 둔다.

## 실기 확인

1. 배포판으로 Duck Tales 2 (J-K_v1.0_261026).nes를 선택한다. 나이아가라 폭포 스테이지에 들어가 상단 HP·점수 표시가 한 번만 나오고 아래에 폭포와 캐릭터가 보이는지 확인한다.
2. 직접 이동한 다음 L+R을 눌러 빈 슬롯에 SAVE STATE로 저장한다. 다른 위치에서 LOAD STATE로 돌아와 위치, 배경과 조작을 확인한다.
3. EXIT TO MENU로 나와 같은 ROM을 다시 실행한다. 방금 저장한 슬롯을 불러오고 조금 더 진행한다. 이 카트리지는 배터리 SRAM을 사용하지 않는다.

문제가 있으면 디버그판에서 재현하고 다음 ROM을 실행하기 전에 아래 로그와 해당 슬롯을 복사한다.

- nes-progress-debug1110.txt
- nes-game-last-debug1110.txt
- nes-frame-debug1110.bin
- nes-stop-debug1110.bin

## 지원 범위

매퍼 2, PRG ROM 256 KiB, CHR RAM 8 KiB, 수직 미러링, 배터리 없는 구성을 추가했다. 게임 이름이나 해시로 실행 여부를 결정하지 않는다. 아래쪽 16 KiB는 4비트 레지스터로 바꾸고 위쪽 16 KiB는 마지막 페이지로 고정한다. 퀵세이브에 선택 페이지와 CHR RAM을 함께 기록한다.

iNES의 RAM 표기 0·1과 NES 2.0의 서브매퍼 0·1 중 별도 작업 RAM이 없는 구성을 받는다. 배선이 불명확한 경우 CPU가 쓴 값을 그대로 사용한다. ROM과 CPU 출력의 비트 AND가 명시된 서브매퍼 2는 지원하지 않는다. 시험 ROM의 스테이지 진입까지 관측한 44,556회 쓰기는 모두 ROM 출력과 같은 값이었다.

## 재현

1109 펌웨어와 1092 m1 보드 산출물에서 prepare_cart1110.py를 실행한다. build_fire1082.ps1 -Edition 1110으로 debug와 release를 각각 링크하고 check_cart1110.py로 검사한다. fit_ff3_display1037.ps1에 uorom 보드와 route-uorom 출력 경로, -KeepInputs -ExportPSRAM -ExportSRAM을 지정한다.

test_cart1110.py capture로 Mesen에서 게임 진행 중의 NMI 진입 상태와 다음 화면을 수집한다. 이미 처리한 NMI의 이전 입력을 낮게 설정해 중복 인터럽트를 막는다. 이 보정은 시험용 상태 변환에만 적용한다. Starter FLOAT 래퍼로 test_cart1110.ps1을 실행하고 package_cart1110.py로 보드 입력과 두 설치본을 검사한다. CPU·PPU 복원, 캡처, ARM 파일 처리 및 메뉴를 각각 시험하며 실제 콘솔의 연속 실행은 별도 확인이 필요하다.
