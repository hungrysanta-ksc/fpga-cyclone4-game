# 대항해시대 K28 그래픽 ROM 읽기 시험

DEBUG 또는 RELEASE 한 가지의 ZIP에서 `sd2snes` 폴더를 SD 루트에 덮어쓰고 기존 대항해시대 K28 한글판을 선택한다. 기존 슬롯을 불러오기 전에 새로 시작해서 오프닝이 나타나는지 확인한다. 이어서 항구 진입과 코어 메뉴의 EXIT TO MENU를 확인한다. DEBUG는 60초, RELEASE는 시간 제한 없이 플레이할 수 있다.

1075 실기에서는 첫 화면 공개 전 154선 dot 256에서 배경 패턴 읽기가 마감을 놓쳤다. 그때 PPU는 여전히 배경을 읽고 있었고 매퍼는 스프라이트 CHR 뱅크를 선택하고 있었다. 1076은 매퍼와 PPU가 같은 스프라이트 읽기 신호를 사용한다. 파일 전체는 헤더 포함 1,310,736바이트이며, 해당 요청 주소는 정상 CHR 범위 안에 있다.

다시 종료되면 DEBUG의 `nes-game-last-debug1076.txt`, `nes-progress-debug1076.txt`, `nes-stop-debug1076.bin`, `nes-frame-debug1076.bin`을 보관한다.
