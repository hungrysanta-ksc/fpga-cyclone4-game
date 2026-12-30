# SPDX-License-Identifier: MIT
"""Only replace the COOL image and linked firmware of the 1438 packages."""
import json
from struct import unpack_from
from unittest.mock import patch
from zipfile import ZipFile
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_fps1439 import ARM, OUT, PRIOR, MODES
from package_fps1427 import archive, sha
import image_cart1413 as images


GUIDE="""세이브를 백업한 후 같은 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
천지를 먹다 II 한글판 v0.91의 슬롯 1을 불러와 A로 오프닝을 넘기세요.
궁궐 대사창의 글자와 테두리, 인물이 한동안 멎었다가 한꺼번에 바뀌는지 확인하세요.
긴 대화는 배포판으로 확인하세요. 디버그판은 60초가 지나면 자동으로 종료됩니다.
L+R 메뉴에서 빈 슬롯에 저장하고 다시 불러온 뒤 메뉴로 복귀하세요.
"""


def package():
    def read(name):
        return json.loads((OUT/(name+'.json')).read_bytes())
    checks=read('checks-trial')
    assert checks['same_debug_release'] and read('slots')['user_saves_unchanged']
    assert len(read('axis')['wire'])==71 and read('axis')['same_debug_release']
    with patch.object(images,'OUT',OUT):
        images.image('cool','trial',ARM)
    info=read('trial/verified')
    blob=(ARM/'nes-cool.bi3').read_bytes()
    assert sha(blob)==info['image_sha256'] and info['min_slack_ns']>=0
    result=dict(replay=read('replay'),profiles=len(read('axis')['wire']),
                cool={k:info[k] for k in ('LE','LAB','M9K','min_slack_ns','STA_checks','image_sha256')},
                files={})
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in MODES:
        name,h=archive(mode,{'nes-cool.bi3':blob},edition=1439,
                       previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE)
        with ZipFile(dest/name) as ar:
            assert ar.testzip() is None
            fw=ar.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and sha(fw)==checks['firmware'][mode]
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1439' in fw)==(mode=='debug')
            assert ar.read('sd2snes/nes-cool.bi3')==blob
        result['files'][mode]=dict(name=name,sha256=h,firmware_bytes=len(fw))
    (dest/'SHA256.txt').write_bytes(''.join(
        v['sha256']+'  '+v['name']+'\n' for v in result['files'].values()).encode())
    (REPO/'analysis/nes-fps1439.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['cool'],result['files'])


if __name__=='__main__':
    package()
