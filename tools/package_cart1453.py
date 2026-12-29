# SPDX-License-Identifier: MIT
"""Verify both ARM binaries and retain all board images from 1452."""
import json
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_cart1453 import ARM, OUT, PRIOR, MODES, GAMES
from package_boards1311 import sha
from package_fps1427 import archive

GUIDE="""기존 저장 폴더를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
1452에서 펌웨어만 바뀌었습니다. 41개 보드 이미지는 그대로입니다.
저스트 브리드 v1.6 한글판은 슬롯 1에서 세로와 가로로 번갈아 이동하며 화면과 소리, 메뉴, 다른 슬롯 저장 및 복원을 확인하세요.
천지를 먹다 2 (K)는 전투 중 저장한 슬롯 1에서 A를 반복해 적에게 세 번 이상 피격될 때 대사창과 전장 경계를 봐 주세요.
디버그판은 60초 뒤 자동으로 돌아옵니다. 배포판은 시간 제한이 없습니다."""

def load(path):
    return json.loads(path.read_bytes())

def package():
    metrics=load(OUT/'mixed.json')
    from report_cart1453 import verify
    regression=verify()
    routes={mode:load(ARM/f'{mode}-routes.json') for mode in MODES}
    retained=load(ARM/'retained.json')
    assert len(retained)==14 and all(row['accepted']==116 and not row['changed'] for row in routes.values())
    ff=load(OUT/'ff.json')
    dq=load(OUT/'dq.json')
    assert all(not ff[k]['scene']['changed_pixels'] for k in ('item','menu','boss'))
    assert [dq[k]['frames'] for k in ('north','turn')]==[6,12]
    updates={}
    jbr=load(OUT/'jbr-turn.json')
    assert jbr['frames']==14 and jbr['strips']
    checks={}
    for k,(chip,name,words) in GAMES.items():
        arm=load(ARM/f'{k}-check.json')
        assert arm['retail']['menu_released']
        saves=[load(ARM/(n+'-save.json')) for n in {'gim':['gima','gimb'],'lag':['laga'],'jbr':['jbra'],'jbk':['jbk']}[k]]
        assert all(slot['bytes']==words*8 and list(MODES)==slot['modes'] for slot in saves)
        if k=='jbk':
            state=Path.home()/'Downloads/5106b981-100000-1a-Just Breed.nsv'
            assert saves[0]['payload_sha256']==sha(state.read_bytes()[36:])
        checks[k]=dict(id=hex(chip),menu=arm,saves=saves)
    for k in ('cool','m5u'):
        save=load(ARM/f'{k}-save.json')
        assert list(MODES)==save['modes']
        checks[k]=save
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    files={}
    for mode in MODES:
        name,h=archive(mode,updates,edition=1453,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE,prior_images=41)
        with ZipFile(dest/name) as z:
            assert z.testzip() is None
            with ZipFile(PRIOR/'handoff'/name.replace('1453','1452')) as prior:
                assert set(z.namelist())==set(prior.namelist())
                changed={n for n in z.namelist() if n.startswith('sd2snes/') and z.read(n)!=prior.read(n)}
                assert changed=={'sd2snes/firmware.stm'},changed
            fw=z.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and (b'debug1453' in fw)==(mode=='debug')
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert not any(n.endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') for n in z.namelist())==41
        files[name]=dict(sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1453,prior=1452,arm_base=1452,files=files,images=41,retained=retained,routes=routes,
                checks=checks,ff3=ff,dq4=dq,jbr=jbr,metrics=metrics,regression=regression,physical_verified=False)
    (REPO/'analysis/nes-cart1453.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(files)

if __name__=='__main__':package()
