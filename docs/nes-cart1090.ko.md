# NES 1090 · 파이널 판타지 II 한글판

디버그판과 배포판 중 하나를 골라 ZIP의 `sd2snes` 폴더를 SD 루트에 덮어쓴다. 펌웨어와 `nes-sx16.bi3`를 함께 갱신한다. 기존 FF1 단독판과 FF1&2 합본은 각각 이전 보드를 계속 사용한다. 게임과 세이브 파일은 포함하지 않는다.

## 실기 확인 순서

1. 배포판에서 `Final Fantasy II (J-K_v1.01_261012) (rel.quitDream).nes`를 직접 선택한다. 타이틀과 새 게임의 첫 전투에서 배경, 인물, 한글 대사를 확인한다.
2. 조작할 수 있는 장면에서 L+R+START로 메뉴를 열고 빈 슬롯에 SAVE STATE를 실행한다. 이동 후 같은 슬롯으로 LOAD STATE를 두 번 실행한다. 위치와 화면, 조작이 돌아오는지 확인한다.
3. 게임 내 저장이 가능한 곳에서 저장하고 코어 메뉴에서 SRAM을 기록한다. EXIT TO MENU로 나갔다가 같은 ROM을 다시 선택한다. 게임의 이어하기와 퀵로드를 각각 확인한다.

배포판에는 60초 제한이 없다. 오류가 있으면 60초 디버그판에서 해당 장면을 재현하고 다음 실행 전 남아 있는 파일을 복사한다. 로그 이름은 `nes-progress-debug1090.txt`, `nes-game-last-debug1090.txt`, `nes-frame-debug1090.bin`, `nes-stop-debug1090.bin`이다.

## 범위와 검증

NES 2.0의 매퍼 1, 서브매퍼 0, PRG ROM 512 KiB, CHR ROM 없음, CHR RAM 16 KiB, 배터리 RAM 32 KiB 조합을 판별한다. 선택에는 게임 이름과 CRC를 사용하지 않는다. CHR 레지스터 비트 1을 그래픽 주소 A13에 연결한다. 4 KiB 모드에서는 PPU A12에 따라 두 레지스터를 선택하고 8 KiB 모드에서는 첫 레지스터만 사용한다.

내부 RAM에 그래픽 16 KiB를 보관한다. 외부 SRAM의 $74000–$77FFF에는 화면 복사본을, $78000–$7FFFF에는 배터리 데이터를 둔다. CPU의 12클록 중 위상 2에서 복사나 읽기를 허가하고 위상 6 전에 버스를 반환한다. 한쪽 8 KiB에 쓰면 양쪽의 대응 페이지를 캐시에서 함께 무효화한다. 퀵세이브 본문은 6,754워드, 54,032바이트다.

1065의 SXROM과 1085의 SUROM 보드, 1089의 두 ARM 링크에서 `prepare_cart1090.py`를 실행한다. `build_fire1082.ps1 -Edition 1090`으로 두 모드를 빌드한다. Quartus Lite에서 `fit_ff3_display1037.ps1 -ExportPSRAM -ExportSRAM -KeepInputs`로 route를 생성한다. 임시 FLOAT 실행기에서 `test_cart1090.ps1`과 `test_pins1090.ps1`을 차례로 실행한다. 후자는 1085의 FF2 참조 기록을 사용한다. `check_cart1090.py`와 `package_cart1090.py`로 최종 링크와 묶음을 검증한다.

참조 기록에 나타나지 않은 상위 8 KiB는 별도 패턴으로 검사한다. CPU 재개 후 복사본 대조 중에는 추가 패턴 쓰기를 막는다. 회로 시뮬레이션과 가상 SD 시험으로 확인한 범위는 실제 카트리지에서의 화면·음향·장시간 플레이와 구분한다.
