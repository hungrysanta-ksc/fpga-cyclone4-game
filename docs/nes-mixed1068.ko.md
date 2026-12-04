# NES 1068 실기 시험

패미컴 **MOTHER 한글판**과 **메탈 맥스 한글판**이 대상이다. 두 게임은 같은 화면에 읽기 전용 CHR ROM 타일과 게임이 직접 바꾸는 CHR RAM 타일을 함께 쓴다. 1068은 SD에서 선택한 ROM의 NES 2.0 매퍼와 메모리 구성을 읽어서 해당 보드를 적재한다.

## 설치와 실행

1. DEBUG 또는 RELEASE 압축 하나를 골라 SD 루트에 풀고 기존 `sd2snes` 폴더에 덮어쓴다. 사용하던 ROM과 세이브는 그대로 둔다.
2. SD 메뉴에서 가지고 있는 각 게임의 `.nes`를 선택한다. 디버그판은 60초, 배포판은 시간 제한 없이 실행한다.
3. 타이틀을 지나 첫 플레이 화면에서 이동하며 글자·배경·캐릭터가 제대로 표시되는지 확인한다. L+R+START로 코어 메뉴를 열어 슬롯 1에 저장한다. EXIT TO MENU로 나가 같은 ROM을 다시 열고 슬롯 1을 불러와 위치와 화면이 복구되는지 확인한다. 배터리 세이브는 게임 안에서 저장할 수 있는 지점에서 SRAM WRITE 후 재실행해 확인한다.
4. 두 게임의 디버그 기록은 같은 파일명을 쓴다. 첫 게임을 마치면 `nes-progress-debug1068.txt`, `nes-game-last-debug1068.txt`, `nes-frame-debug1068.bin`, `nes-stop-debug1068.bin` 중 생성된 파일을 게임별 폴더에 복사한 뒤 다음 게임을 실행한다.

## 검증 범위

Quartus Lite 전체 FIT와 STA 57개 그룹에서 MOTHER는 15,312 LE·963 LAB·52 M9K·최저 +0.160ns, 메탈 맥스는 15,274 LE·963 LAB·56 M9K·최저 +0.126ns였다. 각 보드에서 128개 타일 계획의 1,536개 ROM 요청 주소를 대조했고, STOP 후 늦은 응답과 잘못된 주소 응답을 따로 시험했다. 로더 시험에서는 각 게임의 PRG와 CHR 655,360B·786,432B가 PSRAM 핀에 전달되는 순서를 검사했다. 배터리 8,192B 및 슬롯 15,120B·17,168B 복원은 최종 ARM과 모의 SD에서 확인했다. 원본 ROM의 부팅 시험에서 MOTHER는 CPU 읽기 206,926회·CHR ROM 읽기 4,096회, 메탈 맥스는 CPU 읽기 436,930회·CHR ROM 읽기 4,096회·CHR RAM 읽기 2,533회를 기록했다. MOTHER의 부팅 구간에는 CHR RAM 읽기가 없어서 해당 경로는 별도 타일 시험으로 확인했다. 실제 화면·소리·저장 복귀는 이번 실기 시험 항목이다.

## 재현

1067의 원본 ROM 추적과 보드 소스 준비 후 `tools/prepare_mixed_owner1068.py`와 `tools/prepare_mixed_arm1068.py`를 실행한다. 보드별 `lanes-191`·`lanes-192`에 `tools/fit_ff3_display1037.ps1 -Board … -Report … -ExportPSRAM`을 적용한 결과 폴더가 각각 `fit-fields-191`·`fit-fields-192`다. 기존 단일 FLOAT 래퍼에서 `tools/test_mixed_owner1068.ps1`과 `tools/test_mixed_boot1068.ps1`을 순차 실행한다. 부팅 시험은 미정인 전원 직후 OAM에 0을 기록한 뒤 원본 PRG로 CPU·PPU를 실행하고 PSRAM을 타일 읽기와 공유한다.

각 ARM 링크는 `tools/build_nes_trial577.ps1 -SourceRoot …`로 빌드한다. `tools/check_mixed_arm1068.py <debug|release> <191|192>`의 네 조합을 실행한 뒤 `tools/package_mixed1068.py`로 두 보드의 프로그래머 전달 바이트와 SD ZIP의 해시를 검증한다.
