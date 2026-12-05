# NES 1111 · 13일의 금요일 한글판

배포판은 시간 제한 없이 사용할 수 있다. 디버그판은 60초 후 종료하고 기록을 남긴다. 두 ZIP 중 하나만 SD 루트에 풀어 기존 sd2snes 폴더에 덮어쓴다. ROM과 기존 세이브는 그대로 둔다.

## 실기 확인

1. 배포판에서 Friday the 13th (U-K) (v2.1.0_260918).nes를 선택한다. 오프닝의 실내 장면과 한글 안내, 게임을 시작한 뒤 야외의 집과 캐릭터, 상단 상태창이 제대로 보이는지 확인한다.
2. 야외에서 조금 움직인 다음 L+R로 코어 메뉴를 열고 빈 슬롯에 SAVE STATE로 저장한다. 다른 위치에서 LOAD STATE를 눌러 배경과 캐릭터가 원래 위치로 돌아오는지 확인한다.
3. EXIT TO MENU로 나간 뒤 같은 ROM을 다시 실행한다. 방금 저장한 슬롯을 불러와 이동하고 실내로 들어가 본다. 이 구성은 배터리 SRAM을 사용하지 않는다.

문제가 재현되면 다음 게임을 실행하기 전에 해당 슬롯과 디버그판의 아래 파일을 복사한다.

- nes-progress-debug1111.txt
- nes-game-last-debug1111.txt
- nes-frame-debug1111.bin
- nes-stop-debug1111.bin

## 보드와 시험 범위

NES 2.0 매퍼 3, 서브매퍼 2, 수직 미러링, PRG ROM 32 KiB, CHR ROM 128 KiB, 별도 RAM이 없는 구성에 cn128 보드를 선택한다. 8 KiB 그래픽 뱅크 16개를 선택하며 CPU가 쓴 값과 같은 주소의 ROM 출력에 비트 AND를 적용한다. 선택된 4비트는 퀵세이브에 보존한다. 기존 32 KiB CHR 보드와 저장 파일은 유지한다.

1110 펌웨어와 1102 m3 보드에서 prepare_cart1111.py를 실행한다. build_fire1082.ps1 -Edition 1111로 두 펌웨어를 링크하고 check_cart1111.py로 검사한다. fit_nes_kirby1027.ps1에 cn128 보드와 fit-cn128 출력 경로, -KeepInputs를 지정한다.

test_cart1111.py capture로 Mesen에서 게임 시작 후 야외 장면을 얻는다. Starter FLOAT 래퍼로 test_cart1111.ps1을 실행하고 package_cart1111.py로 검사한 뒤 두 설치본을 만든다. 게임 진행 중 저장과 재시작 후 복원, 화면 캡처, ARM 파일 처리 및 메뉴를 각각 시험한다. 콘솔에서의 연속 플레이와 실제 SD 카드는 별도 확인 대상이다.
