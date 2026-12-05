# NES 1108 · StarTropics 메시지 창

배포판은 시간 제한이 없고 디버그판은 60초 동안 실행한다. 하나만 골라 ZIP을 SD 루트에 풀고 기존 sd2snes 폴더에 덮어쓴다. ROM과 저장 파일은 그대로 둔다. 1107의 퀵세이브를 사용할 수 있다.

## 실기 확인

1. 배포판으로 StarTropics (USA)를 실행하고 L+R로 코어 메뉴를 열어 기존 챕터 1 슬롯을 LOAD STATE로 불러온다.
2. 필드에서 SELECT를 눌러 상단의 검은 창, 흰 테두리, YOU ARE NOW AT CHAPTER 1 문구와 하단 하트·점수를 확인한다. 창을 닫고 이동한다.
3. 마을 사람에게 말을 걸어 첫 글자부터 대사가 표시되는지, 다음 대사와 창 닫기 후에도 화면이 갱신되는지 확인한다. L+R에서 EXIT TO MENU로 복귀한다.

문제가 남으면 디버그판으로 해당 장면을 재현하고 다른 게임을 시작하기 전에 다음 파일을 복사한다.

- nes-progress-debug1108.txt
- nes-game-last-debug1108.txt
- nes-frame-debug1108.bin
- nes-stop-debug1108.bin

## 수정과 재현

HKROM의 화면 캡처에서 배경이 꺼진 줄의 256픽셀이 모두 기존 배경색과 일치하면 팔레트 중간값을 저장하지 않는다. 배경이 다시 켜질 때 팔레트 전체를 비교한다. 첫 팔레트, 줄 중간 변화, 다른 색의 픽셀, 실제 세 번째 팔레트에 대한 검사는 유지한다. 다른 보드와 저장 형식은 그대로다.

1107 산출물에 prepare_cart1108.py를 적용하고 build_fire1082.ps1 -Edition 1108로 두 판을 링크한다. hkrom은 fit_nes_kirby1027.ps1 -KeepInputs로 빌드한다. check_cart1108.py로 기존 슬롯과 두 실행 파일을 검사한다. 원본 ROM과 사용자 슬롯이 있는 로컬 환경에서 test_cart1108.py capture로 Mesen 기준 화면을 얻는다. Starter FLOAT 래퍼에서 test_cart1108.ps1 registers loaders star display npc를 실행한다. package_cart1108.py로 검증 기록과 빌드 입력을 대조하고 두 ZIP을 생성한다.
