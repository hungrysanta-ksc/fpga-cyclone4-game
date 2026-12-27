# NES 1431 — 드래곤 퀘스트 IV 이무르 마을

PR #196이 합쳐진 master `6c5a7657`에서 출발했다. 빌드 기준은 1430이고 현재 같은 슬롯으로 측정된 실기 기준은 1428의 네 번째 실행이다. 1430과 1431의 실기 FPS는 아직 측정하지 않았다. [검사 결과와 배포 파일 해시](../analysis/nes-fps1431.json)에 실측값과 모의 입력 결과를 구분해 두었다.

## 측정 기준과 기존 로그

`Dragon Quest IV (K1.2).nes`의 CRC32는 `9ac62bb9`다. 제공된 다섯 파일의 헤더와 내용을 확인했다. 0b는 SRAM이고 2a·2b는 슬롯 2다. 슬롯 1에서는 1a가 17세대, 1b가 18세대다. ARM에서 디버그판과 배포판을 각각 실행해 `9ac62bb9-100000-1b-Dragon Que.nsv`를 선택하고 22,280바이트의 상태를 읽어 재개하는 것까지 확인했다. 원본은 변경하지 않았다.

`nes-frame-debug1428 (3).bin`의 DM61 헤더가 슬롯 1, 18세대, 저장 데이터 CRC32 `124ab03d`와 일치한다. 기록 완료, 누락 0건이다. 퀵로드 후 FPGA에 처음 들어온 방향 입력을 0으로 두고 5,500ms 미만에 공개된 화면을 센다. 5.5초 경계를 확인하는 뒤쪽 두 표본은 FPS에서 제외한다. 목표는 165장이다.

| 1428 실기 항목 | 결과 |
| --- | ---: |
| 화면 공개 / 최종 ACK | 85장 / 85장 |
| 고정 구간 표시 FPS | 15.455 |
| 첫 공개 / 구간 내 마지막 공개 | 47.592 / 5,490.200ms |
| 공개 간격 평균 / 95백분위 / 최대 | 64.793 / 67.877 / 82.700ms |
| 추정 3 / 4 / 5 VBlank 간격 | 11 / 71 / 2건 |
| 직전 최종 ACK → 마지막 타일 | 평균 41.452ms |
| 마지막 타일 → SEAL | 평균 10.170ms |
| SEAL → 화면 공개 | 평균 12.960ms |
| 화면 공개 → 최종 ACK | 평균 0.092ms |

첫 구간에는 FPGA 수집, ARM 수신과 계획, 타일 공급이 함께 들어 있다. 84개 간격 중 양쪽 화면 모두 map 변경이 28행 미만인 11건은 평균 49.365ms였다. 한쪽에서 28~29행이 바뀐 73건은 평균 67.118ms였다. 변경 행 수와 실제 전송량은 다를 수 있다. 1431에서는 로그의 남은 104바이트에 직전 ACK → COMMIT과 COMMIT → ACK의 합계·최댓값, map 전송 행 누계, SPI 명령별 횟수와 바이트 수를 기록한다. 이 누계는 첫 번째와 마지막 ARM ACK 사이를 대상으로 하며 뒤쪽 경계 표본도 포함한다.

## 변경과 검증

- 1430 두 판본에 들어 있는 M5U 이미지가 1338 trial02와 같은지 확인하고 해당 FIT 입력에서 시작했다. 타일 계획이 닫히고 읽기가 끝나며 소유 세대가 맞으면 CHR 사본을 먼저 반환한다. 직전 종료 신호가 남아 있어도 다음 수집을 취소하지 않는다. 표시 완료와 다음 COMMIT의 기존 최종 승인 조건은 유지한다.
- 같은 M5U를 쓰는 두 구성 `84`와 `B5`의 D0~D3, E0·E1, E8~EA에 SPI 5.25MHz를 적용했다. 기존 2.625MHz 대비 전송률이 두 배다. 70·73·EB는 유지했다. 두 판본, 두 버전, 열 가지 보드 설정, 열두 명령의 링크된 ARM 경로를 비교했다. SD 루트에서 달라진 파일은 `firmware.stm`과 `nes-m5u.bi3` 두 개다.
- Quartus Lite 전체 FIT에서 LE 15,304/15,408, LAB 963/963, M9K 56/56을 사용했다. STA 57개 검사에서 최저 여유는 +0.161ns다. 제약이 없는 포트·경로 수는 종전과 같다. 실기 배선과 전기적 타이밍은 추가 확인 대상이다.
- Questa에서 두 위상의 기존·신규 수집 조건을 변경 및 무변경 상태로 나눠 8건, SPI 위상 16건을 검증했다. 드퀘4 1b를 복원한 뒤 왼쪽 입력으로 진행하고 다시 저장했다. 원래 시험은 NMI 진입점에서 저장했다는 가정 때문에 첫 명령 검사에 실패했다. 실제 슬롯은 JSR 도중이었다. 고정 PRG 뱅크의 명령과 목적지를 읽어 첫 실행 주소와 데이터를 대조한 뒤 통과했다.
- 드퀘4와 드퀘3에서 STOP 후 재로드, CPU 읽기 64건, 화면 61,440픽셀과 체크포인트 SPI 왕복을 확인했다. 두 버전과 두 판본의 ARM이 재구성한 표시 영역은 각 57,344픽셀에서 불일치 0건이다. FatFS 카드 모형에서 1430 ↔ 1431 교차 저장·복원, 메뉴 복귀와 잘못된 보드 ID 거부도 확인했다. ARM 기록기 검사는 합성 입력으로 실행했다. 게임 전체 5.5초의 실기 처리량은 아래 절차로 측정한다.

## 실기 확인

1. 세이브를 백업하고 디버그판의 `sd2snes` 폴더 전체를 적용한다. 전원을 다시 켜고 게임을 실행한다.
2. L+R 메뉴에서 슬롯 1을 불러온다. 방향키를 떼고 마을이 보인 뒤 1초 기다린다. 기존 로그에는 왼쪽 70장, 아래 15장이 기록됐다. 아래 방향이 처음 기록된 공개 시각은 4.607초다. 왼쪽 약 4.6초 후 아래로 1초 이상 움직인다.
3. 첫 입력에서 7초 이상 지난 후 60초 제한 전에 L+R → EXIT TO MENU로 종료한다. 슬롯 1을 덮어쓰지 않고 세 번 반복하며 매회 frame, stop, game-last, progress를 남긴다.
4. `python tools/metrics_fps1431.py <로그1.bin> <로그2.bin> <로그3.bin>`으로 세대와 방향, 공개 수, 간격, COMMIT 전후 및 전송량을 확인한다. 인수 없이 실행하면 기존 1428 기록을 읽는다.

## 개발 환경 재현

로컬 1338 FIT 입력과 드퀘3 캡처, 1430 motion·handoff, 해당 ROM·저장 파일·1428 로그가 필요하다. 저장소에는 사용자 파일을 포함하지 않는다. 기존 시험 결과는 보존하고 새 작업 디렉터리에서 실행한다. PowerShell 7에서 프로젝트 Python과 기존 ARM 패키지 경로를 사용한다.

```powershell
$env:PYTHONUTF8='1'
$env:PYTHONPATH=(Resolve-Path '../.tools/arm259-python').Path
$r='../probes/nes-window1431'
python tools/prepare_fps1431.py board
python tools/prepare_fps1431.py arm
./tools/fit_ff3_display1037.ps1 -Board "$r/close/m5u" -Report "$r/close/fit" -ExportPSRAM -ExportSRAM -KeepInputs
foreach ($m in 'debug','release') {
    ./tools/build_nes_hybrid1275.ps1 -Mode $m -Trial motion -Edition 1431
}
python tools/check_fps1431.py image
python tools/check_fps1431.py
python tools/slots_fps1431.py > "$r/slots-base.json"
python tools/slots_fps1431.py --motion "$r/motion" > "$r/slots.json"
python tools/metrics_fps1431.py --self-test
python tools/metrics_fps1431.py > "$r/prior.json"
python tools/trace_fps1431.py > "$r/trace.json"
../probes/questa-license/probe_float.ps1 -RunOnly -AfterSmokeScript (Resolve-Path tools/test_fps1431.ps1).Path -QuestaBin C:/altera_standard/25.1std/questa_fse/win64
python tools/check_fps1431.py slots
python tools/package_fps1431.py pixels
python tools/package_fps1431.py
python tools/package_fps1431.py verify
```
