# SPDX-License-Identifier: MIT
"""Ship only the tested ARM change with the 1468 board set."""
from zipfile import ZipFile
import json

from package_fps1427 import archive
from prepare_save1469 import REPO, BASE, OUT

GUIDE = """SD의 기존 펌웨어와 세이브를 PC에 백업한 후 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
게임 내 저장을 옮기려면 새 ROM에서 먼저 저장하고 메뉴로 돌아와 /sd2snes/saves/nes/의 파일명을 확인하세요.
새 ROM의 기존 A/B 파일은 둘 다 SD 밖에 따로 보관하세요. 원본은 남겨 두고 구버전의 복사본만 사용하세요.
새 파일명의 [CRC32-크기]를 사용하고 각 복사본의 .sram-a.nsv 또는 .sram-b.nsv는 유지하세요.
한쪽만 있으면 그 파일 하나로 됩니다. 둘 다 있으면 최신 정상 세대가 선택됩니다.
ROM 크기와 저장 용량이 같아도 게임 내부 저장 형식이 달라졌다면 호환되지 않을 수 있습니다.
게임 내 이어하기로 확인하고 저장 후 다시 실행하세요. 퀵세이브는 기존과 같이 동일 ROM에서만 불러옵니다.
원복 시 이전 펌웨어와 백업한 원래 세이브를 함께 복원하세요."""


def build():
    dest = OUT/'handoff'
    dest.mkdir(exist_ok=True)
    result = dict(edition=1469, physical=False, unchanged_board_images=42, files={})
    for mode in ('debug', 'release'):
        checks = json.loads((OUT/f'{mode}-save.json').read_bytes())
        assert checks['renamed_pair'] and checks['strict_slots'] == [1,2,3,4]
        name, h = archive(mode, {}, edition=1469, previous=BASE, root=OUT/'trial',
                          dest=dest, instructions=GUIDE, prior_images=42)
        with ZipFile(dest/name) as z:
            assert not any(n.lower().endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            fw = z.read('sd2snes/firmware.stm')
            result['files'][name] = dict(sha256=h, firmware_bytes=len(fw), checks=checks)
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in result['files'].items()))
    (REPO/'analysis/nes-save1469.json').write_text(json.dumps(result, indent=2)+'\n', newline='\n')


if __name__ == '__main__':
    build()
