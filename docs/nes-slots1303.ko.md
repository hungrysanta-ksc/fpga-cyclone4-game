# NES 1303 가라가 실기 비교

1302와 같은 가라가 일본판 무입력 60초를 비교합니다. NROM 스프라이트 수집 방식만 바꾸고 SPI 속도와 계측은 유지했습니다. 다른 보드의 동작은 그대로입니다.

1. 전원을 끄고 기존 SD와 저장 파일을 백업합니다. NES-1303-DEBUG-SD-ROOT.zip의 sd2snes 폴더를 SD 루트에 병합합니다. firmware.stm과 nes-nr0.bi3가 모두 교체되어야 합니다.
2. Galaga (J) [p1].nes를 선택하고 START나 L+R을 누르지 않고 자동으로 목록에 복귀할 때까지 기다립니다. 헤더 포함 CRC32는 0602f982입니다.
3. 특히 20–30초의 멈칫거림과 적 기체의 겹침·깜빡임을 살펴봅니다. 같은 판본을 재실행하면 로그가 덮어써지므로 먼저 아래 네 파일을 보관합니다.

- /sd2snes/nes-progress-debug1303.txt
- /sd2snes/nes-game-last-debug1303.txt
- /sd2snes/nes-frame-debug1303.bin
- /sd2snes/nes-stop-debug1303.bin

1302 실기는 전체 16.72 FPS, 20–30초 처리 시작 기준 98장, 최장 표시 간격 570ms였습니다. 1303의 실제 FPS는 이번 측정으로 확인합니다.

시간 제한 없이 플레이할 때는 NES-1303-RELEASE-SD-ROOT.zip을 같은 방식으로 설치합니다. 배포판에는 로그가 없습니다. 첫 스테이지에서 L+R로 코어 메뉴를 열고 빈 슬롯에 저장한 뒤 다시 불러와 진행할 수 있습니다. 두 설치본 모두 ROM과 세이브 및 RESTORE를 포함하지 않습니다.
