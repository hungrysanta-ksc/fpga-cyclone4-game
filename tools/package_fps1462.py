# SPDX-License-Identifier: MIT
"""Ship only timing-closed 1462 designs with the original 1458 receiver programs."""
from pathlib import Path
from zipfile import ZipFile
from struct import unpack_from
from zlib import crc32
import json
from prepare_fps1462 import ARM,BASE,OUT,TARGETS
from image_fps1462 import verify,sha,fit_for
from package_fps1427 import archive

GUIDE="""세이브를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요. 저장 형식은 1461과 같습니다.
코코론은 1461과 같은 보드입니다. 비교할 때는 실행 후 패드 입력 없이 60초 동안 기다리세요.
변경된 보드에서는 메트로이드 미국판, 마더 한글판, 저스트 브리드 한글판, 천지를 먹다 II v0.91을 우선 권장합니다.
스크롤과 대화창 전환을 확인하고 L+R로 빈 슬롯에 저장한 뒤 이동해서 다시 로드하세요.
메뉴로 복귀한 뒤 다른 게임으로 전환해 보세요. 깨짐이나 멈춤이 있다면 게임 이름과 해당 회차 로그 4개를 함께 남겨 주세요."""

def package():
    routes=json.loads((OUT/'routes.json').read_bytes())
    assert {k for k,v in routes['paths'].items() if v=='convert'}==set(TARGETS)
    assert len(routes['initial_routes'])==42
    images,boards,checks={},{},{}
    for k in TARGETS:
        info,images[k]=verify(k)
        assert info['STA_checks']==57 and info['min_slack_ns']>=0
        stem='guard-lease' if k=='chrram-debug' else 'lease-'+k
        test=(OUT/(stem+'-vsim.log')).read_text()
        for phase in [1,2]:
            assert f'# PASS {k} early=1 phase={phase} drain owner wrap cold' in test
        info.update(lease_phases=[1,2],fit=fit_for(k).name)
        boards[k]=info
        if k=='chrram-debug':continue
        row=json.loads((ARM/(('mother' if k=='191' else k)+'-check.json')).read_bytes())
        assert row['retail']['menu_released'] and row['debug_begin'][-1]==0x61
        checks[k]=row
    extra=(OUT/'extra.log').read_text()
    assert all('PASS '+k in extra for k in ('startup','ledger','lease','mother','chrram-debug','fk'))
    assert '# PASS mother ' in (OUT/'loader-mother-vsim.log').read_text()
    assert boards['chrram-debug']['source']['nes_checkpoint_spi.sv'] in extra
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    files={}
    for mode in ('debug','release'):
        updates={'nes-'+k+'.bi3':images['chrram-debug' if mode=='debug' and k=='chrram' else k]
                 for k in checks}
        assert len(updates)==15 and 'nes-ms.bi3' not in updates
        name,digest=archive(mode,updates,edition=1462,previous=BASE,root=ARM,dest=dest,
                           instructions=GUIDE,prior_images=42,reuse_release_firmware=True)
        with ZipFile(dest/name) as z:
            assert z.testzip() is None
            fw=z.read('sd2snes/firmware.stm')
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==inv^0xffffffff
            assert all(row[mode]==len(fw) for row in checks.values())
            assert b'/sd2snes/saves/nes/' in fw and b'.slot%lu%c.nsv' in fw
            assert not any(n.lower().endswith(('.nes','.nsv','.srm','.mp4')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') and n.endswith('.bi3') for n in z.namelist())==42
            files[name]=dict(sha256=digest,firmware_sha256=sha(fw),firmware_bytes=len(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    data=dict(edition=1462,prior=1461,boards=42,hardware_verified=False,files=files,
              routes=routes,updated=boards,linked_tests=checks)
    out=Path(__file__).resolve().parents[1]/'analysis/nes-fps1462.json'
    out.write_bytes((json.dumps(data,indent=2)+'\n').encode())
    print(files)

if __name__=='__main__':package()
