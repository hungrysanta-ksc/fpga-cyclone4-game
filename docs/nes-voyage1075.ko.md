# 대항해시대 K28 첫 화면 표시 시험

DEBUG 또는 RELEASE 중 하나의 ZIP에서 `sd2snes` 폴더를 SD 루트에 덮어쓰고, 기존 대항해시대 K28 한글판을 선택한다. DEBUG는 60초 동안 실행한다. RELEASE는 시간 제한 없이 플레이할 수 있다.

1074에서는 ROM과 첫 캡처 수신에 성공한 뒤 ARM에서 첫 화면의 단색 행을 표시 계획에 넣는 과정이 중단됐다. 1075는 대항해시대 보드가 확인해서 보낸 단색 행을 SNES의 투명 타일과 배경색으로 표시한다.

디버그판에서 단색 시작 화면을 지나 글자나 그림이 나타나는지, 플레이를 시작해 항구에 진입하는지 확인한다. 60초 종료 또는 코어 메뉴의 EXIT TO MENU로 SD 메뉴에 복귀할 수 있다. 중간에 종료되면 `nes-game-last-debug1075.txt`, `nes-progress-debug1075.txt`, `nes-stop-debug1075.bin`과 `nes-frame-debug1075.bin`을 보관한다.
