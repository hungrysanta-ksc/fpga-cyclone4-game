# NES 1469 게임 내 저장 이관

1468의 보드 이미지 42개와 파일명 규칙을 유지한다. ARM의 NSV 후보 검사와 재개방 시 같은 헤더 검사 함수를 사용한다. 게임 내 저장인 슬롯 0은 이전 ROM의 CRC32와 현재 ROM의 CRC32가 달라도 읽는다. 이 규칙은 공통 배터리 저장 경로의 `.sram-*.nsv`에 적용된다. 퀵세이브 1~4는 ROM CRC32가 일치해야 한다.

파일 탐색에는 여전히 대상 ROM의 CRC32와 크기를 쓴다. 다른 버전의 파일을 자동으로 찾지 않는다. NSV 식별자와 형식 버전, ROM 크기, 슬롯, 저장 용량, 파일 길이, 헤더와 내용의 CRC32 검사를 유지한다. 다음 저장 시 현재 ROM의 CRC32와 증가한 세대 번호를 반대편 파일에 기록한다.

## 이관 방법

1. 원본과 대상의 A/B 파일을 모두 PC에 백업한다. 새 ROM에서 게임 내 저장을 한 번 하고 메뉴로 돌아와 `/sd2snes/saves/nes/`에 생성된 이름을 확인한다.
2. 대상의 기존 A/B 파일은 SD 밖으로 옮긴다. 구버전 파일의 **복사본**에 새 ROM의 파일명과 `[CRC32-크기]`를 쓰고 `.sram-a.nsv`와 `.sram-b.nsv`는 각각 유지한다. 한쪽만 있으면 하나만 옮긴다.
3. 새 ROM에서 이어하기를 확인하고 게임 내 저장 후 다시 실행한다. 게임 자체의 저장 형식과 체크섬이 달라졌다면 호환되지 않을 수 있다. 원복할 때는 이전 펌웨어와 백업한 원래 파일을 함께 복원한다.

## 검증과 재현

1468의 로컬 `trial/{debug,release}/link`와 `handoff`가 필요하다. 저장 파일이나 게임 ROM은 필요 없다.

```powershell
python tools/prepare_save1469.py
./tools/build_nes_hybrid1275.ps1 -Edition 1469 -Trial trial -Mode debug
./tools/build_nes_hybrid1275.ps1 -Edition 1469 -Trial trial -Mode release
python tools/check_save1469.py
python tools/package_save1469.py
```

두 판본의 링크된 ARM 코드와 FatFS를 가상 FAT16에서 실행했다. 긴 파일명의 CRC 한 자리만 바꾼 8 KiB 게임 내 저장을 1468은 거부하고 1469는 바이트 단위로 복원했다. 이름 변경 전 미탐색, A/B 이관과 손상 복구, 쓰기 중 중단, 크기 및 슬롯 불일치 거부, 퀵세이브 네 슬롯의 동일 ROM 로드와 다른 ROM 거부를 확인했다. 실기와 특정 번역판 간 저장 호환성은 미확인이다. ZIP 해시 및 판본별 결과는 [검증 기록](../analysis/nes-save1469.json)에 있다.
