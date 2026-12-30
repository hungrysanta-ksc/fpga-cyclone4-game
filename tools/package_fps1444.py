# SPDX-License-Identifier: MIT
"""Firmware-only upgrade. Keep both sets of 1443 FPGA images unchanged."""
import json
from zipfile import ZipFile
from struct import unpack_from
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_fps1444 import OUT,PRIOR,ARM,MODES
from prepare_fps1433 import ACTIVE,WAVE
from package_fps1427 import archive,sha

GUIDE="""저장 폴더를 백업하고 한 ZIP의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
파이널판타지 III v1.21 DWYN 슬롯 1의 아이템창에서 10초 정도 기다리세요.
창 왼쪽에 다른 명령이 섞이는지 확인하고 아이템창을 닫고 열어 보세요.
명령창에서 창 위치가 캐릭터 쪽으로 튀거나 아래에 줄이 생기는지도 확인하세요.
v1.25에서는 공격 명령으로 적을 선택한 뒤 B로 돌아가는 동작을 10회 정도 반복하세요.
전투 돌입 스크롤과 창 하단의 배경 노출, 커서 위치를 확인하세요.
기존 슬롯을 덮어쓰지 말고 빈 슬롯에서 L+R 저장·로드와 메뉴 복귀를 확인하세요.
"""
def read(key):
    return json.loads((OUT/(key+'.json')).read_bytes())

def package():
    checks=read('checks-trial')
    common=read('common')
    assert checks['same_debug_release'] and read('slots')['user_saves_unchanged']
    assert len(read('axis')['wire'])==71 and read('axis')['same_debug_release']
    assert read('abort')['cold_replay'] and read('abort')['firmware']==checks['firmware']
    assert set(common)=={f'{board:02x}' for board in ACTIVE} and all(v[2]==135 for v in common.values())
    result=dict(profiles=len(ACTIVE),excluded_wave=[hex(b) for b in WAVE],
                split=read('split'),fallback=read('fallback'),target=read('target'),
                firmware=checks['firmware'],images_per_mode=checks['per_mode_images'],files={},
                physical_video_verified=False)
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in MODES:
        name,h=archive(mode,{},edition=1444,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE)
        with ZipFile(dest/name) as ar:
            fw=ar.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and sha(fw)==checks['firmware'][mode]
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1444' in fw)==(mode=='debug')
            assert not any(k.endswith(('.nes','.nsv','.srm')) for k in ar.namelist())
        result['files'][mode]=dict(name=name,sha256=h,firmware_bytes=len(fw))
    (dest/'SHA256.txt').write_bytes(''.join(
        v['sha256']+'  '+v['name']+'\n' for v in result['files'].values()).encode())
    (REPO/'analysis/nes-fps1444.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['files'])

if __name__=='__main__':package()
