# NES 1150 · 타이니 툰 2 한글판과 매퍼 85 VRC7b

그라디우스 2 일본판은 1149에서 사용자가 실기 플레이와 퀵로드를 확인했다.

## 실기 확인

NES-1150-RELEASE-SD-ROOT.zip 또는 NES-1150-DEBUG-SD-ROOT.zip 중 하나를 SD 루트에 풀어 sd2snes 폴더를 병합한다. firmware.stm과 nes-vrc7b.bi3를 함께 갱신한다. 배포판에는 시간 제한이 없으며 디버그판은 60초에 종료한다.

타이니 툰 2 한글판에서 놀이공원으로 들어가 오른쪽 롤러코스터를 선택한다. 티켓을 내고 탑승한 뒤 스크롤과 하단 상태창을 확인한다. L+R에서 SAVE STATE로 저장하고 이동한 뒤 LOAD STATE로 돌아온다. EXIT TO MENU 후 같은 게임을 다시 선택해 슬롯을 불러온다. 이상이 있으면 nes-progress-debug1150.txt, nes-game-last-debug1150.txt, nes-frame-debug1150.bin, nes-stop-debug1150.bin 중 생성된 파일을 보관한다.

## 지원 범위

- 보드 ID B4는 PRG ROM과 CHR ROM 각각 256 KiB, 수평 초기 설정, 트레이너와 배터리가 없는 매퍼 85용이다. iNES의 RAM 표기 0·1과 NES 2.0 서브매퍼 1의 RAM 표기 0·7을 받는다. iNES는 이 구성에서 A3 배선을 가정한다. 게임 이름과 CRC는 로더 선택에 사용하지 않는다.
- [NESdev의 VRC7 배선 자료](https://www.nesdev.org/wiki/INES_Mapper_085)와 로컬 Mesen의 Core/NES/Mappers/Konami/VRC7.h 및 VrcIrq.h를 대조했다. VRC7b는 A3으로 홀수 레지스터를 고른다. 이 보드에는 FM에 필요한 발진자가 없다. VRC7a와 라그랑주 포인트의 확장 음원은 이번 지원 범위에 포함하지 않는다.
- 세 개의 8 KiB PRG 창과 고정 마지막 창, 1 KiB CHR 창 8개와 선행 주소, 미러링 4종, 8 KiB 작업 RAM의 접근 제어, 스캔라인 및 CPU 단위 IRQ를 처리한다. 저장 워드 32에 PRG·미러링·IRQ·RAM 허가 상태, 33에 CHR 레지스터를 보관한다.
- 같은 120초 입력에서 매퍼 쓰기 227,973회를 기록했다. 각 NMI에서 Mesen이 표시한 실제 PRG·CHR 주소와 제어값을 쓰기 기록으로 재구성한 값과 대조했다. A3은 239개 표본 전부 일치했다. A4로 재생하면 PRG와 CHR은 각각 239개, 제어값은 238개가 어긋났다. FM 레지스터와 작업 RAM 쓰기는 없었다. 85초의 첫 NMI는 수집되지 않아 연속 두 프레임 비교는 119쌍이다.

## 재현

1. tools/prepare_cart1150.py로 1148의 v23l 보드 및 1149의 두 ARM 트리에서 생성한다. build_fire1082.ps1 -Edition 1150으로 debug와 release를 링크한다. fit_ff3_display1037.ps1에 -ExportPSRAM -ExportSRAM -KeepInputs를 지정해 vrc7b에서 fit-vrc7b를 만든다.
2. play_cart1150.py와 play_cart1150.py screen으로 120초 Mesen 기록과 화면을 준비한다. B 입력은 티켓 창을 취소하므로 초반에는 제외한다. 21초는 롤러코스터 탑승, 38초는 재진입 후 점프하는 표본이다.
3. test_cart1150.ps1을 Questa FLOAT 래퍼에서 실행한다. check_cart1150.py 출력을 check.log에 기록하고 package_cart1150.py로 검증 후 두 판본을 만든다. Mesen의 120초 입력 중 선택한 NMI부터 RTL을 실행하며 화면·저장·메뉴를 각각 시험한다. 실기 전체 구간을 자동으로 실행한 결과는 아니다.

## 결과

- 타이틀 7초, 지도 11초, 탑승 21초, 점프 38초에서 Mesen과 RTL의 표시 영역 각각 57,344픽셀 및 두 ARM 출력 계획이 모두 일치했다. 21초의 검사용 CHR을 비웠을 때 두 판본 모두 36,666픽셀 차이를 검출했다. 1148·1149의 4개 게임에서 가져온 표본 10개도 새 ARM으로 재검증했다.
- 21초 장면에서 SAVE 후 일부만 복원한 상태로 STOP을 걸고 초기화 후 다시 로드했다. 저장 없이 진행한 경우와 CPU 읽기 64회 및 61,440픽셀이 일치했다. SPI 체크포인트 2,658워드의 왕복·CRC·STOP, 양쪽 ARM의 21,264바이트 FAT 재실행 복원, L+R과 메뉴 복귀를 각각 확인했다.
- CHR 2,048개 조합, RAM 허가 전후 주소 각 8,192개, IRQ 분주기 341개 위상, 512 KiB 로더의 읽기·재시작을 통과했다. Quartus Lite에서 15,249 LE, 962/963 LAB, 48 M9K를 사용했고 STA 57개 검사 최소 여유는 +0.108 ns다.
- Flash 212,992바이트 중 디버그판 208,868바이트, 배포판 208,836바이트다. 일곱 폴더의 로더 승인 수는 116개 중 106개에서 107개로 늘었다. 이 수는 각 게임의 플레이 검증 수와 다르다. 두 설치본은 firmware.stm을 갱신하고 nes-vrc7b.bi3를 추가한다. ROM·세이브·RESTORE는 제외한다.
- 다음 조사 대상은 기존 계획 7단계의 드래곤 퀘스트 III 한글판이다. MMC5의 512 KiB PRG, 8 KiB CHR RAM과 저장 RAM 구성을 기존 매퍼 5 보드와 비교한다.
