# 악마성 전설 일본판 실기 시험 · 1078

ZIP 하나를 골라 안의 `sd2snes` 폴더를 SD 루트에 복사하고, SD 메뉴에서 `Akumajou Densetsu.nes`를 직접 선택한다. 대상 원본의 전체 파일 CRC32는 `871fd397`이다. 디버그판은 60초 동안 실행한 뒤 메뉴로 복귀하고 배포판은 직접 종료할 때까지 실행한다.

1. 오프닝과 타이틀이 표시되는지 보고, START를 눌러 첫 스테이지의 배경과 캐릭터를 확인한다. 타이틀과 스테이지에서 음악이 끊기거나 특정 성부가 빠지는지도 들어본다.
2. 배포판에서 음악이 나오는 도중 L+R+START로 코어 메뉴를 열고 **SAVE STATE**로 빈 슬롯에 저장한다. **EXIT TO MENU**로 나간 뒤 같은 ROM을 다시 선택해 **LOAD STATE**로 불러온다. 화면과 음악이 이어지고 캐릭터를 움직일 수 있는지 확인한다.
3. 오류가 보이면 어느 장면인지와 소리·화면·입력 중 어떤 것이 계속됐는지를 기록한다. 디버그판의 로그에는 `debug1078`이 붙는다.

## 적용 범위

1078은 VRC6a의 A0·A1 배선, 256KiB PRG ROM과 128KiB CHR ROM, 배터리 없는 구성을 지원 대상으로 추가한다. 이 게임의 저장은 퀵세이브 슬롯을 사용한다. 확장 음원은 두 펄스와 톱니파를 기존 APU와 함께 DAC 경로로 보낸다. 실제 카트리지와의 음량비는 청취 비교가 남았다.

보드 공간에 맞춰 VRC6용 map 전송은 기존 D1 형식의 리터럴 묶음을 사용한다. 원래 셀 순서, 복원 CRC, 패킷 CRC와 큐 반환 절차를 유지한다. 적용 전후 표시 FPS는 아직 실기에서 측정하지 않았다.

## 비교 근거

매퍼 레지스터와 뱅크 주소는 같은 ROM을 사용한 Mesen의 VRC6a 실행 기록을 기준으로 삼았다. 테스트 ROM이나 게임 데이터는 설치본에 들어가지 않는다. [Mesen VRC6 매퍼](https://github.com/SourMesen/Mesen2/blob/master/Core/NES/Mappers/Konami/VRC6.h) · [Mesen VRC6 음원](https://github.com/SourMesen/Mesen2/blob/master/Core/NES/Mappers/Audio/Vrc6Audio.h)
