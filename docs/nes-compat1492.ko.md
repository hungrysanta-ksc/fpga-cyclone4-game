# NES 1492 이후 카트리지 호환성 조사와 샘플 목록

## 먼저 준비할 8개

일본·미국 가정용 원본을 기준으로 삼는다. 기존 파일을 그대로 두고 지역과 개정판을 구분한다. 아래 번호는 찾을 때 참고할 값이다. 실제 헤더가 다르면 바꾸지 않고 그대로 비교한다. 특히 남코 게임의 옛 덤프가 4나 19로 분류되는 경우에는 새 보드의 시험 자료로 바로 쓸 수 없다.

|순서|매퍼|추천 원본|첫 확인 항목|
|---:|---:|---|---|
|1|206|Babel no Tou (Japan)|Namcot 108 기본형, PRG·CHR 전환과 스크롤|
|2|88|Quinty (Japan)|Namcot 108 변형, 배경과 스프라이트의 CHR 상위 비트|
|3|210.1|Family Circuit '91 (Japan)|Namcot 175, 레이스 진입과 메모리 접근|
|4|210.2|Dream Master (Japan)|Namcot 340, 장면 전환과 미러링|
|5|75|Ganbare Goemon! Karakuri Douchuu (Japan)|Konami VRC1, 이동과 화면 전환|
|6|32|Image Fight (Japan)|Irem G-101, 뱅크 배치와 세로 스크롤|
|7|9|Mike Tyson's Punch-Out!! (Japan, USA)|Nintendo MMC2, 배경·선수 애니메이션의 PPU 래치|
|8|119|Pin-Bot (USA)|TQROM, CHR ROM·RAM 혼용과 판면 갱신|

처음에는 1~4만 있어도 된다. [Mesen 2의 MapperFactory](https://github.com/SourMesen/Mesen2/blob/master/Core/NES/MapperFactory.cpp)는 206·88·76·95·154를 Namco108 계열로 구분하고 210에 Namco163 구현을 재사용한다. [210의 두 배선](https://www.nesdev.org/wiki/INES_Mapper_210)은 같은 번호여도 따로 시험한다. [VRC1](https://www.nesdev.org/wiki/VRC1)과 [TQROM](https://www.nesdev.org/wiki/INES_Mapper_119)도 기존 VRC·MMC3 계열의 일부를 재사용할 후보다. 현행 10번 MMC4가 9번 MMC2까지 보장하지 않는다.

## 조사 범위와 판단 방법

1492 배포판에는 42개 이미지와 76개 선택 설정이 있다. 헤더의 매퍼 번호만 세면 37개다. 입력 크기와 회로 배선에 대한 추가 조건이 있으므로 매퍼 번호 하나가 모든 게임 지원을 뜻하지 않는다. [선택기와 외부 목록 비교 데이터](../analysis/nes-cart1492.json)에 번호·입력 해시·검사 결과를 보관했다.

[MAME NES 소프트웨어 목록](https://github.com/mamedev/mame/blob/master/hash/nes.xml)의 일본·미국·World 표기 항목에서 PRG와 CHR의 CRC를 순서대로 결합하고, 같은 값이 있는 [Nestopia 카트리지 DB](https://github.com/0ldsk00l/nestopia/blob/master/NstDatabase.xml)의 Famicom·NES-NTSC 매퍼를 대조했다. Mesen 2에 해당 번호의 분기가 있고 현재 선택기에는 없는 경우가 **48개 번호, 193개 목록 항목**이었다. 이 중 206은 45건, 210은 12건, 80과 87은 각각 8건, 32는 7건, 75는 6건이다.

이 수에는 개정판, 같은 게임의 다른 기판, 당시 비라이선스 상업작과 특수 주변기기용 소프트가 섞인다. 정식 게임 193종이 실패했다는 뜻으로 해석할 수 없다. 제목에 명시된 해킹판·홈브류·시제품·해적판은 후보 추출에서 제외했고, 두 DB의 덤프가 다르거나 헤더가 수정된 판본은 교집합에서 빠질 수 있다. 82/552와 157처럼 개별 확인한 항목은 따로 적었다. FDS·VS·PlayChoice·PAL 전용과 현대 홈브류는 이번 우선순위에서 제외했다.

## 이미 있는 파일로 확인할 두 건

개인 ROM 폴더의 .nes 156개에 배포판의 헤더 선택 함수를 적용해 154개가 후보를 반환했다. 파일 전체 검사와 실제 플레이는 별도다. 원본 폴더는 읽기만 했다.

|파일|검사 결과와 다음 작업|
|---|---|
|Lagrange Point (K1.3).nes|85.2 VRC7. 일본판은 PRG 512 KiB, CHR RAM 8 KiB로 선택된다. 이 한글판은 PRG 1 MiB, CHR RAM 128 KiB로 선언되어 거부된다. 일본판과 주소선, RAM 뱅크, 저장 형식을 먼저 비교한다.|
|Dragon Ball 3 - Gokuu Den (K1.1).nes|90 J.Y. Company. PRG 256 KiB, CHR ROM 1 MiB. 해당 매퍼 선택 경로가 없다. 한글판 전용 확장 사례로 원판 작업과 분리한다.|

## 두 번째 묶음

원본과 번역판이 서로 다른 매퍼인 예가 있다. 보유한 여신전생 K_v54는 195이고 일본 원본은 76이다. 보유한 Alien Syndrome (U)는 118이며 DB에 158이 별도로 있다. 게임 이름만 보고 중복으로 제외하지 않는다.

|계열|매퍼와 샘플|검증할 차이|
|---|---|---|
|Namcot 108 변형|76 Megami Tensei - Digital Devil Story (Japan), 95 Dragon Buster (Japan), 154 Devil Man (Japan)|CHR 뱅크 단위, 네임테이블, 미러링 선택. [95](https://www.nesdev.org/wiki/INES_Mapper_095)와 [154](https://www.nesdev.org/wiki/INES_Mapper_154)|
|Taito|80 Kyonshiizu 2 (Japan), 207 Fudou Myouou Den (Japan), 82 또는 552 SD Keiji - Blader (Japan)|X1-005와 X1-017의 내장 RAM 및 미러링. [X1-017의 옛 덤프와 새 배선](https://github.com/mamedev/mame/blob/master/src/devices/bus/nes/taito.cpp)은 PRG 순서 확인 필요|
|Sunsoft|184 Atlantis no Nazo (Japan), 89 Tenka no Goikenban - Mito Koumon (Japan), 93 Shanghai (Japan), 67 Fantasy Zone II - Opa-Opa no Namida (Japan), 68 After Burner II (Japan)|[Sunsoft 1](https://www.nesdev.org/wiki/Sunsoft_1)부터 [Sunsoft 4](https://www.nesdev.org/wiki/Sunsoft_4)까지. 현행 69와 별도|
|Irem·Jaleco|77 Napoleon Senki (Japan), 78 Holy Diver (Japan)와 Uchuusen - Cosmo Carrier (Japan), 97 Kaiketsu Yanchamaru (Japan)|[78의 하위 번호 3과 1](https://www.nesdev.org/wiki/INES_Mapper_078)은 미러링 회로가 달라 둘 다 필요|
|Jaleco|87 The Goonies (Japan), 140 Bio Senshi Dan (Japan), 72 Pinball Quest (Japan), 86 Moero!! Pro Yakyuu (Japan), 92 Moero!! Pro Soccer (Japan)|단순 CHR 전환부터 시험하고 별도 음성 하드웨어 사용 여부 확인|
|단순 뱅크 전환|34 Deadly Towers (USA), 70 Kamen Rider Club (Japan), 94 Senjou no Ookami (Japan), 152 GeGeGe no Kitarou 2 (Japan), 180 Crazy Climber (Japan), 185 B-Wings (Japan)|BNROM과 NINA-001은 34로 같이 표기될 수 있다. 주소·배선 차이를 보드 선택으로 구분|
|기존 계열의 변형|47 Super Spike V'Ball / Nintendo World Cup (USA), 155 The Money Game (Japan)|멀티카트 외부 뱅크와 MMC1A RAM 동작 확인|

### 기존 매퍼에서 크기만 다른 샘플

아래는 일반 iNES 헤더에서 수평·수직, 배터리 유무, RAM 바이트 0·1의 8조건을 합성해 검사했다. 해당 크기는 모두 거부됐다. 비교용 MMC1 128/128과 AxROM 256/0은 통과했다. 실제 파일을 받으면 정확한 기판과 하위 번호를 다시 대조한다. 표의 0은 CHR ROM이 없다는 뜻이다.

|매퍼|PRG / CHR ROM KiB|확인용 원본|
|---|---|---|
|7 AxROM|128 / 0, 64 / 0|Cabal (USA), R.C. Pro-Am (USA)|
|1 MMC1|32 / 32, 64 / 128, 256 / 128|Adventures of Lolo (USA), Knight Rider (USA), Goal! (USA)|
|4 MMC3|128 / 64, 256 / 0, 512 / 128|Legacy of the Wizard (USA), Shuffle Fight (Japan), Advanced Dungeons & Dragons - Pool of Radiance (USA)|
|5 MMC5|512 / 128|Uncharted Waters (USA)|

용량만 달라 보이는 경우에도 헤더 허용부터 넓히면 안 된다. 로더의 크기 검증, FPGA 주소선과 RAM 배치, 퀵로드 복원을 같은 입력으로 묶어 확인한다.

### 나중에 따로 확인할 범위

- 당시 상업용 비라이선스와 특수 유통판도 대상으로 삼을 경우 64 Klax (USA), 158 Alien Syndrome (USA), 13 Videomation (USA), 79 Blackjack (USA), 144 Death Race (USA), 232 Quattro Adventure (USA) 등으로 넓힌다. 41·46·113·148·228·234는 합본이나 지역·유통 구분이 필요한 후보라 당장 준비하지 않아도 된다.
- 주변기기 또는 이벤트용으로 96 Oeka Kids, 105 Nintendo World Championships 1990, 188 Karaoke Studio, [157 Datach](https://www.nesdev.org/wiki/INES_Mapper_157)가 있다. 기본 패드와 카트리지 지원만으로 전체 동작을 확인하기 어렵다.

## 구현 순서와 보드 통합

1. 보유한 VRC7 확장판과 AxROM·MMC1 크기 차이부터 기존 이미지의 주소·RAM 범위를 확인한다. 신규 칩셋 첫 순위는 206이다.
2. 206·88·76·95·154는 공통 레지스터와 보드별 배선을 분리해 묶을 수 있는지 확인한다. 210은 기존 19 계열과 대조한다. IRQ와 음원 유무, 복원 레지스터는 개별 검사한다.
3. VRC1·G-101·MMC2·TQROM 순으로 대표 게임을 확인한다. 부분적인 레지스터 유사성만으로 보드를 합치지 않는다. 기존 게임 회귀, 자원과 타이밍 여유, STOP과 SRAM·퀵로드 확인 후 확정한다.

재현하려면 tools/audit_cart1492.py의 ROOT에 위 세 공개 자료를 MapperFactory.cpp, nes.xml, NstDatabase.xml로 저장한다. 1492 배포판 링크 소스와 MSVC x64 개발 환경에서 실행한다. 개인 게임 목록과 XML 원본은 저장소 밖에 둔다. 이 조사는 지원 후보를 찾는 단계이며 신규 매퍼는 1492에 추가하지 않았다.
