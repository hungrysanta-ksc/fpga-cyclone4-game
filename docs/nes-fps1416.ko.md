# NES 1416 콘트라 전환 수집과 표시 확인

[1415 실기 세 회](nes-fps1415.ko.md)의 60초 평균은 29.42 FPS였다. 실행당 평균 35장의 최종 ACK를 더 받아야 30 FPS에 이른다. [1416 검증 기록](../analysis/nes-fps1416.json)은 구간별 재생 결과다. 1416 실기 측정은 남아 있다.

## 수집과 첫 블록

| 1415 공백 종료 부근 | 직전 ACK부터 첫 D1까지 | 대조한 Mesen 프레임 | 0~231선 CHR 쓰기 수 | 이 구간 마지막 쓰기 |
|---|---:|---:|---:|---:|
| 10.73초 | 134~153ms | 655 | 953 | 231선 dot 333 |
| 38.45초 | 53~68ms | 2325 | 899 | 231선 dot 335 |
| 49.35초 | 169~184ms | 2977 | 972 | 231선 dot 187 |

- 준비 응답에서 D1까지는 9.6µs였다. 실기 로그만으로 개별 수집 시작 시각을 역산할 수 없다. 무입력 Mesen 화면 61장의 유효 영역을 대조했다. CHR을 쓴 25장은 모두 단색이었다. 실기 시각과 프레임의 대응은 근사치다.
- 각 전환의 CHR 쓰기 위치와 시각을 가져와 단색 입력으로 Questa에서 수집기부터 SPI 첫 블록까지 재생했다. 소유권이 비어 있고 코어 정지가 없을 때 0선 dot 0에서 7선 dot 257까지 10,576클록, 232선 dot 1까지 추가 305,876클록이 걸렸다. 1415는 세 번 모두 종료 시점에 CHR 사본이 준비되지 않아 폐기했다. 시작 기회가 매 프레임 한 번이라 폐기할 때마다 다음 기회까지 약 16.64ms가 걸린다.
- 1416은 실제 BG 그룹, OBJ, 예외, 보정 패치가 모두 0일 때만 CHR 충돌을 허용한다. 224행 수, 독립 래스터 검사, 세대, 나머지 유효성 조건은 그대로 둔다. 충돌 시에는 CHR 재사용 증명을 지운다. 세 번 모두 수집 종료 후 227클록(약 10.6µs)에 첫 26B가 준비됐다. 정상 대조군도 같은 값이다. 수집 시작선과 첫 블록 인코딩 시간은 유지하고 폐기 후 재수집을 줄였다.
- 한 픽셀만 다른 시험 화면은 양쪽 모두 폐기했다. ZERO 타일 16B를 생성하면서 CHR 읽기가 없고 소유권이 반환 전까지 유지됨을 검사했다. ARM 시험에서 전환 뒤 정상 화면을 다시 보낼 때 두 판본 모두 강제 재생성과 같은 타일 요청을 냈다(이동 127개, 후반 150개). 단색 화면이 반복되면 표시 수가 늘어도 실제 동작은 그대로일 수 있다.

## 후반부

1415의 45~50초는 137·137·136장(평균 27.33 FPS), 55~60초는 145·145·147장(29.13 FPS)이었다. 앞 구간은 49.35초 공백 외에 49.50초 이후에도 긴 간격이 몰렸다. 뒤 구간은 약 3 VBlank 간격이 매번 9건이었다.

- 표시 이력이 있고 대상 뱅크에 상주 ROM 타일을 전제할 수 없는 경우(`bank_history==1`) SEAL 뒤 첫 표시 확인을 선행 입력 17블록에서 7블록 뒤로 옮겼다. 미완료면 기존처럼 2블록마다 다시 확인한다. 총 40블록 상한과 블록 단위 CRC·반환 확인, 최종 ACK 검사는 유지한다. 게임명과 시각 분기가 없다.
- 후반 장면의 두 번째 SEAL에서 대기 모델이 패킷당 2·8 동작일 때 표시 완료부터 ARM 확인까지 각각 48→18, 24→1 SPI 동작이었다. 8 조건에서 확인 조회는 1→2회다. 지연 40에서는 양쪽 모두 30블록을 선행 수신했다. 이 단위는 SPI 호출 수로, 실제 시간이 아니다.
- 65816의 별도 재생은 4장면 × 5개 큐 공급 간격에서 1415와 ACK·잔여 DMA 결과가 같았다. 팔레트 압축안은 후반 9,000클록 조건의 ACK 간격이 17.68→32.97ms로 늘었고, BG 조기 발행과 OAM 꼬리 압축을 함께 쓴 안은 스크롤 경계에서 한 주기를 더 써 제외했다.
- AXD 핀과 ARM 출력 복원은 1204·3514의 두 장에서 각 57,344픽셀 일치. 두 위상의 소유권과 STOP, 저장 후 재시작과 불러오기, SPI 2,658워드 왕복 및 오류 응답, 두 판본의 라우팅 114건과 잘못된 헤더 39건, 메뉴 복귀를 검사했다. ARM과 FPGA·65816을 한 시간축에서 60초간 실행한 결과는 아니다.

## 실기판 범위와 타이밍

공통 ARM 코드와 AXD 이미지(매퍼 2·7의 5개 구성)를 교체했다. 나머지 NES 이미지 34개는 각 판본의 1415와 같다. 다른 FPGA 이미지에 적용할 때도 원본 데이터가 필요한 행이나 패치가 없다는 검사와 재사용 증명 무효화가 함께 필요하다.

초기 구성에서는 ROM 검증 주소 경로가 0.087ns 부족해 검증 읽기를 한 클록 보관했다. 이후 관찰용 버스 구동 신호에 0.005ns가 부족해 리셋과 방향 신호를 따로 동기화했다. 기존 구동 신호에도 간접 리셋 경로가 남아 두 첫 단계에 동일한 11.904ns 제약을 적용했다. 기존 제약은 유지했다. 최종 구성은 구동 관찰 샘플 1,024건과 5개 부트 구성을 검사했다.

Quartus Lite 최종 FIT는 15,189 LE, 960 LAB, M9K 56개다. STA 57항목 최소 여유는 +0.149ns이며 PSRAM 검사와 SRAM 핀 경로 186건을 확인했다. 미제약 클록은 0개다. 미제약 I/O 포트는 1415와 이름까지 대조해 동일했다. 입력 setup/hold는 62/62개, 출력은 59/78개이며 미제약 출력 hold 경로 수만 3,052→3,051개다. 모든 외부 I/O의 타이밍을 보장하는 결과로 해석할 수 없다.

## 재현 순서

1415의 검증 산출물과 로컬 ROM을 유지한 상태에서 실행한다.

```powershell
python tools/prepare_fps1416.py backdrop admit final monitor warm pace credit
foreach ($trial in 'warm','pace','credit') {
  foreach ($mode in 'debug','release') {
    & ./tools/build_nes_hybrid1275.ps1 -Mode $mode -Trial $trial -Edition 1416
  }
}
python tools/capture_fps1416.py
python tools/reference_fps1416.py
python tools/check_fps1416.py
$board='../probes/nes-window1416/monitor'
& ./tools/fit_ff3_display1037.ps1 -Board "$board/axd" -Report "$board/fit" -ExportPSRAM -ExportSRAM -KeepInputs
```

기존 Questa Starter FLOAT 래퍼의 AfterSmokeScript에 tools/test_fps1416.ps1 절대 경로를 지정한다. NES1416_CASES는 `before selected lease scene-u3514 scene-u1204 checkpoint status final`이다. 수집 및 저장 시험에는 admit을 사용하며, 최종 monitor와의 차이는 버스 상태 관찰부와 해당 동기화 제약뿐이다. 관찰부와 부트 시험은 monitor로 실행한다.

```powershell
python tools/verify_fps1416.py compare scroll warm pace credit
python tools/verify_fps1416.py cpu scroll warm pace credit
python tools/verify_fps1416.py receipts scroll credit
python tools/verify_fps1416.py guards credit
python tools/verify_fps1416.py resume credit
python tools/verify_fps1416.py pixels credit
python tools/package_fps1416.py image
python tools/package_fps1416.py
python tools/metrics_fps1414.py --edition 1416 --indices 0 1 2
```

미국판 콘트라 CRC c50a8304를 무입력으로 세 번 실행한다. 60초에 1,800장 이상인지, 10·38·49초 전환과 55~60초의 긴 간격이 줄었는지, 15~25초가 유지되는지 따로 판정한다.
