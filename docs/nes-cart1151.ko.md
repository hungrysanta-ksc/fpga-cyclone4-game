# NES 1151 · 드래곤 퀘스트 III 한글판 MMC5

타이니 툰 2 한글판은 1150에서 사용자가 실기 플레이와 퀵로드를 확인했다.

## 실기 확인

NES-1151-RELEASE-SD-ROOT.zip 또는 NES-1151-DEBUG-SD-ROOT.zip 하나를 SD 루트에 풀고 sd2snes 폴더를 병합한다. firmware.stm과 nes-m5s.bi3를 함께 갱신한다. 배포판은 시간 제한이 없고 디버그판은 60초에 종료한다.

드래곤 퀘스트 III 한글판 K1.2 Rev B에서 빈 모험의 서를 만들고 이름 입력, 어머니와의 대화, 방 안 이동을 확인한다. L+R로 SAVE STATE를 선택하고 이동한 뒤 LOAD STATE로 돌아온다. EXIT TO MENU 후 같은 ROM을 선택해서도 슬롯을 불러온다. 일반 저장은 게임 안에서 모험의 서를 기록하고 코어 메뉴의 SRAM 쓰기 후 다시 실행해 확인한다. 문제 발생 시 nes-progress-debug1151.txt, nes-game-last-debug1151.txt, nes-frame-debug1151.bin, nes-stop-debug1151.bin 중 생성된 파일을 보관한다.

## 지원 범위

- NES 2.0 매퍼 5, 서브매퍼 0, PRG ROM 512 KiB, CHR ROM 없음, CHR RAM 8 KiB, 배터리 RAM 8 KiB, 배선 값 2를 보드 B5로 연결한다. 파일명과 CRC는 시험 ROM을 식별할 때만 사용한다. 기존 드퀘 IV 한글판의 1 MiB 경로는 84로 유지한다.
- PRG ROM 주소는 A0–A18을 사용한다. 로더, 독립 읽기 검사와 CPU 공급의 경계는 0x80000이다. A19가 상수로 바뀌어 소스 레지스터가 사라진 두 제약만 정리했다. 퀵세이브는 기존 1 KiB ExRAM 포함 형식인 2,785워드로 저장한다. 크기만으로 분류하면 2,658워드로 잘린다.
- 초반 120초에서 PRG 모드 1, ExRAM 모드 2, CIRAM 0·1 교대와 고정 CHR RAM을 사용했다. MMC5의 확장 속성, 화면 분할, 스캔라인 IRQ, 확장 음원과 대용량 CHR RAM은 이 구성에서 지원하지 않는다.

## 재현과 판정

1. prepare_cart1151.py로 1136의 m5와 1150의 두 ARM 트리에서 생성한다. build_fire1082.ps1 -Edition 1151로 두 링크를 만들고 fit_ff3_display1037.ps1에 -ExportPSRAM -ExportSRAM -KeepInputs를 지정해 m5s를 short-m5s로 빌드한다.
2. play_cart1151.py와 play_cart1151.py screen으로 별도 이름의 임시 ROM에서 Mesen 입력 기록과 화면 해시를 만든다. DB 보정은 끈다. 두 실행에서 초마다 연속한 두 프레임 총 120쌍을 맞춘다. 198,795회 쓰기 중 99,179회가 $5115 전환이다. 재구성한 주소 창 960개를 Mesen의 변환 주소와 대조했다. ExRAM은 쓰기 기록을 저장 배치와 대조했고 SRAM은 Mesen 메모리 덤프와 비교했다.
3. Questa FLOAT 래퍼에서 test_cart1151.ps1을 실행한다. check_cart1151.py 출력을 check.log에 기록하고 package_cart1151.py로 최종 링크와 보드 입력을 대조한 뒤 두 설치본을 만든다. Mesen에서 120초를 진행하고 선택한 NMI부터 RTL로 실행한다. SPI, ARM FAT 저장, 65816 메뉴는 각각 검증한다.

## 결과

- 1·7·29·37·39초의 화면을 비교했다. 다섯 표본에서 각각 57,344픽셀의 기준 화면과 RTL이 일치했고 양쪽 ARM의 복원 결과도 같았다. 37초 장면에서 CHR RAM을 비워 보면 두 판본 모두 44,764픽셀이 달라졌다. 타이니 툰 2·그라디우스 2·드퀘 IV 한글판의 이전 표본 9개도 일치했다.
- 37초 이동 중 SAVE 후 부분 복원 도중 STOP을 걸고 초기화 후 LOAD했다. 계속 진행한 경우와 CPU 읽기 64회 및 61,440픽셀이 일치했다. SPI 2,785워드 왕복과 CRC·STOP, 두 링크의 FAT 재실행 후 22,280바이트 퀵로드와 8,192바이트 SRAM 복원, L+R 메뉴 및 종료를 확인했다.
- 리셋 벡터, 512개 PRG 창 조합, 8,192개 CHR 주소, ExRAM 양끝 및 SRAM 쓰기 보호를 확인했다. 로더의 256 KiB 경계와 마지막 바이트, 범위 초과, 잘못된 응답 주소와 CRC, STOP 후 재시작을 시험했다.
- Quartus Lite 전체 FIT는 15,267 LE, 963/963 LAB, 56 M9K다. STA 57개 검사 최소 여유는 +0.161 ns다. SRAM 경로 186개에서 동작 조건 세 가지의 입력·출력 setup과 hold 보고를 확인했다.
- Flash 212,992바이트 중 디버그판 208,984바이트, 배포판 208,956바이트다. 일곱 폴더의 116개 ROM 중 로더가 승인한 수는 107개에서 108개로 늘었다. 이 수치로 전체 게임 플레이를 보증할 수 없다. 기존 보드 파일은 그대로 유지하고 ROM·저장 파일·RESTORE는 포함하지 않았다.
- 다음 대상은 드래곤 퀘스트 I 한글판의 256 KiB PRG와 64 KiB CHR RAM이다. 주소 선택과 저장 범위를 별도로 검증한다.
