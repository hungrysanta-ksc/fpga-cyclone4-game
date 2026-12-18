# NES 1300 · 슈퍼마리오 3 일본판 실기 후보

[테스트 가이드](../nes-slots1300.ko.md) · [빌드·검사 결과와 ZIP 해시](../../analysis/nes-window1300.json) · [1299의 변경과 대조군](nes-slots1299.ko.md)

1160 설치본의 73개 파일 중 firmware.stm과 nes-m4b.bi3만 교체했다. ARM은 1299 sense, 보드는 1294 warm에 1299 column 수신기를 내장했다. 디버그판은 종료 후 상세 통계를 저장할 보드 ID를 0xb7에서 0x95로 옮겼다. 플레이 도중 추가 조회는 없다. 첫 내부 빌드에서는 기존 조건 때문에 슈퍼마리오 3에서 상세 통계가 빠지므로 final의 재검증본만 전달했다.

## 확인한 경계

- Quartus Lite 25.1 전체 컴파일 성공. 15,240 LE, 962 LAB, 48 M9K. 제약된 경로의 setup +0.176 ns, hold +0.131 ns. 외부 입력 54/54개, 출력 55/56개 배선은 setup/hold 제약이 없어 실기 확인이 필요하다. 65816 HEX 입력, SOF, RBF와 최종 압축 이미지의 일치를 확인했다. 구형 검사기가 참조하던 host04 FatFS 사본이 없어 양쪽 최종 링크 소스의 FatFS와 프로그래머를 대조하고 호스트에서 510,856 B를 복원했다. 핀은 모델이다.
- 디버그 212,976 B, 배포 212,844 B. Flash 여유는 각각 16 B와 148 B. 실제 두 링크로 ROM 헤더 판정, CRC·token·coverage·ACK 오류, STOP 시 미공개 및 두 뱅크 4 KiB씩 재작성, SD 메뉴 반환을 확인했다. 배포판 시간 제한 해제와 직접 GPIO 읽기를 사용하는 리셋도 검사했다.
- 첫 스테이지와 타이틀의 두 시작 위상에서 1299의 총 8개 재생 결과가 일치했다. 1-1은 69장에 136 VBlank, 30.0442–30.0484 FPS이며 1298 대비 마지막 ACK가 66.72–166.69 ms 빨랐다. 타이틀 21장 재생은 67/68 VBlank다. 최대 공개선은 246이다. 실제 ARM 링크를 명령당 3클록으로 실행하고 1294의 ROM 허가 일정, SPI·큐 모델과 Mesen 65816을 사용했다. 실기 FPS는 미측정이다.
- 1-1의 NMI 1440 시점부터 Questa로 실제 보드 입력의 코어를 실행하고 SAVE, STOP, cold LOAD 후 CPU 읽기 64회와 61,440픽셀을 대조했다. 양쪽 ARM에서 같은 21,264 B를 FAT 저장 후 재시작해 복원했다. SD 메뉴, 보드, 화면 구간은 분리 시험이다.
- 실기 후 nes-game-last의 w1/29, w2/30과 nes-frame의 5초 단위 bins를 대조한다. 1300의 M4B는 32비트 리틀엔디언 워드 116부터 12×23개 카운터가 있다. 구간은 프레임 시작 시각 기준이며 한 틱은 10 ms다. 다른 게임·실기 연속 구동은 미검증이다.

## 재현 순서

보존한 1160·1275·1294·1298·1299 입력을 사용한다. 이전 실행과 겹치지 않는 출력 폴더에서 시작한다. 게임플레이 검사는 프로젝트의 임시 FLOAT 래퍼로만 실행한다.

```powershell
python tools/stage_nes_slots1300.py fit
python tools/stage_nes_slots1300.py receiver
foreach ($mode in 'debug','release') {
    python tools/stage_nes_slots1300.py sense $mode
    & ./tools/build_nes_hybrid1275.ps1 -Edition 1300 -Trial final/sense/credit/front/row/literal/paced/merge/B03 -Mode $mode
    foreach ($scene in 'stage','title') {
        python tools/run_nes_slots1300.py sense_column $mode $scene
    }
}
python tools/run_nes_slots1300.py sense_column guards safety01
foreach ($scene in 'map','progress','pause_map','pause_progress') {
    python tools/run_nes_slots1300.py sense_column stop $scene
}
$job = (Resolve-Path tools/test_nes_slots1300.ps1).Path
if ([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port -contains 18000) {throw 'Port occupied'}
& ../probes/questa-license/probe_float.ps1 -RunOnly -AfterSmokeScript $job -QuestaBin C:/altera_standard/25.1std/questa_fse/win64
python tools/image_nes_slots1300.py
python tools/package_nes_slots1300.py
```
