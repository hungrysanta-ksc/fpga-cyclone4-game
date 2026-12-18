# 1298 수신기와 짧은 DMA 묶음

1297 six의 두 ARM 링크를 그대로 사용했다. 두 위상에 공통으로 적용하는 수신기는 idlemapbatch2다. 배포와 디버그 모두 최종 ACK가 빨라졌고 보호한 일곱 화면이 2회를 유지했다. 30 FPS 기준인 68간격 합 136회에는 미달해 실기판으로 올리지 않았다.

| 링크와 위상 | 첫 스테이지 VBlank | 공개 시각 기준 FPS | 975 최종 ACK 단축 | 타이틀 VBlank |
|---|---:|---:|---:|---:|
| 배포 1 | 145 → 141 | 28.1784 → 28.9815 | 83.5091 ms | 76 → 71 |
| 배포 2 | 147 → 146 | 27.7967 → 27.9873 | 33.2744 ms | 73 → 70 |
| 디버그 1 | 143 → 139 | 28.5713 → 29.3975 | 83.5371 ms | 74 → 72 |
| 디버그 2 | 146 → 143 | 27.9875 → 28.5754 | 66.5554 ms | 71 → 69 |

### 첫 VBlank에 더 보낸 범위

section 2의 map 복사가 끝나면 해당 패킷의 토큰을 보유한 채 비활성 뱅크로 선행 DMA를 시도한다. 기존 section 5와 같은 경로로 STOP을 확인한 뒤 큐에 반환한다. 빈 큐를 조회할 때 가시선에서는 DMA 목록 탐색을 건너뛰고 OAM 대조를 계속한다. HDMA 검사는 같은 행의 세 표를 X 기준으로 비교하며 행 길이, 모드, 값, 화면 높이, raw 합, 종료와 길이 필드를 검사한다. OAM은 8 B씩 대조하고 기존 32 B마다 제어를 돌려준다.

| 배포 위상 1 | 첫 VBlank 전송량 | 표시 간격 | 공개 선 |
|---|---:|---:|---:|
| 914 | 80 → 208 B | 3 → 2 | 246 |
| 922 | 80 → 208 B | 3 → 2 | 246 |
| 937 | 0 → 256 B | 3 → 2 | 245 |
| 939 | 0 → 992 B | 3 → 2 | 240 |

922·937·939는 SEAL 선택이 종전보다 늦어도 선행 전송 덕분에 2회에 끝났다. 네 건을 회복했지만 909 등 다른 화면에서 추가 대기가 생길 수 있다. 931·938·947·955·963·970·971은 네 실행 모두 2회였다.

### 952의 두 번째 VBlank

SEAL 뒤 짧은 일반 DMA에 할당된 384 B와 설정 비용 96 B 이내에서 연속 항목을 선택한다. 각 항목에 길이와 96 B를 모두 부과하고 묶음 직전에 VBlank와 STOP을 다시 읽는다. 기존 긴 묶음과 특수 전송 처리를 유지한다. 비교는 같은 DMA 포트와 길이가 같은 순서로 이어진 최장 공통 부분에서 직전 종료부터 다음 시작까지를 합산했다. 주소 정보는 이 로그에 없다.

| 배포 | 시작 선 | 공통 간격 수 | 대기 합계(마스터 클록) | 다음 VBlank로 이월 |
|---|---:|---:|---:|---:|
| 위상 1 | 229 → 225 | 9 | 24,000 → 4,894 | 754 → 114 B |
| 위상 2 | 242 → 239 | 4 | 10,608 → 7,768 | 1,202 → 786 B |

위상 1은 팔레트 2 B와 OAM 112 B가 남았다. 위상 2는 SEAL을 213선에 선택해도 첫 DMA가 239선이다. 다음에는 두 번째 VBlank 시작 시점에 검사와 목록 준비가 어디까지 끝났는지 나누고 두 위상 모두 3회인 915·957·962도 함께 추적한다.

### 대조와 검증 범위

- 행 검사와 OAM·PPU 코드만 바꾸면 배포 145 / 149회, map 선행까지 허용하면 140 / 148회로 위상 2의 970이 밀렸다. 가시선 조회를 줄인 idlemap2는 배포 139 / 145회였지만 952 위상 2의 공통 대기가 10,624클록으로 늘었다. 짧은 묶음을 켠 idlemapgroup도 139 / 145회지만 디버그 위상 1의 938이 3회였다. 두 배치의 조회 루틴 주소가 1 B 다르고 부팅 시 압축 복원 비용에 민감했다. 잘못된 정렬을 거부하는 분기의 마지막 바이트와 겹쳤던 초기 시안은 폐기했다.
- ARM은 Unicorn CPI 3, SPI와 큐는 모델, ROM 허가는 1294의 주기적 warm 기록, 65816은 Mesen에서 실행했다. 타이틀 21장과 첫 스테이지 71장 중 후자 속도는 초기 2장을 제외했다. ACK는 공통 부팅 시점부터 비교했다. 화면별 PPU 해시와 ROM 허가 수가 같고 늦어도 246선에 공개했다. 12개 화면은 map 행 집합과 ACK 식별자를 대조했다. 일부 화면은 기존 열 전송과 1,536 B 행 전송의 선택이 달라져 전송량이 달랐다.
- 압축 수신기 4,822 B, 여유 4 B. ARM 배포 212,828 B, 디버그 212,940 B. 각 CRC 532건, coverage·token·ACK·식별자 검사, 두 링크 두 위상에서 취소 화면 공개 차단과 양쪽 map 4,096 B씩 복구를 확인했다. 배포 위상 1은 931·971 map 요청 도중 및 1,152 B 전송 직후 STOP을 주입해 이후 소비·DMA·공개가 없었다. 메뉴 재개·로드·연사·종료와 SD 반환을 확인했다. 새 수신기를 넣은 FPGA 합성과 실기 측정은 수행하지 않았다.

### 재현

[1297](nes-slots1297.ko.md)의 링크와 재생 결과 및 1294의 ROM 허가 기록을 사용한다. [결과와 해시](../../analysis/nes-window1298.json)

```powershell
foreach ($name in 'row','map','idlemap2','idlemapgroup','idlemapbatch2') {
    python tools/receiver_nes_slots1298.py $name
    python tools/run_nes_slots1298.py $name release stage
}
python tools/run_nes_slots1298.py idlemapgroup debug stage
python tools/run_nes_slots1298.py idlemapbatch2 debug stage
foreach ($mode in 'release','debug') {
    python tools/run_nes_slots1298.py idlemapbatch2 $mode title
}
python tools/run_nes_slots1298.py idlemapbatch2 guards safety01
foreach ($scene in 'map','progress','pause_map','pause_progress') {
    python tools/run_nes_slots1298.py idlemapbatch2 stop $scene
}
python tools/report_nes_slots1298.py analysis/nes-window1298.json
```
