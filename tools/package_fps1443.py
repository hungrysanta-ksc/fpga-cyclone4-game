# SPDX-License-Identifier: MIT
"""Recheck fitted inputs, inherited images and both ARM firmware envelopes."""
import json,re
from unittest.mock import patch
from zipfile import ZipFile
from struct import unpack_from
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_fps1443 import OUT,PRIOR,ARM,MODES,SOURCES
from package_boards1311 import decode
from package_fps1427 import archive,sha
import image_cart1413 as images

GUIDE="""저장 폴더를 백업한 뒤 한 ZIP의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
v1.21 DWYN은 슬롯 1 로드 후 아이템창에서 5초간 기다리고 커서를 움직여 보세요.
창 닫기와 다시 열기, 명령 취소, 전투 종료 후 다음 전투의 스크롤도 확인하세요.
v1.25는 해당 판본으로 첫 던전 보스전에 들어가 상하 스크롤과 캐릭터 표시를 확인하세요.
서로 다른 ROM의 세이브 파일 이름을 바꾸지 마세요. 다른 판본 슬롯은 호환을 보장하지 않습니다.
각 판본에서 L+R로 빈 슬롯에 저장 후 로드하고 메뉴로 복귀하세요.
"""

def read(stem):
    return json.loads((OUT/(stem+'.json')).read_bytes())

def package():
    checks=read('checks-trial')
    assert checks['same_debug_release'] and read('slots')['user_saves_unchanged']
    assert len(read('axis')['wire'])==71 and read('axis')['same_debug_release']
    result=dict(replay=read('replay'),profiles=71,wire=read('wire'),boards={},files={},burst={},physical_fps=None)
    common=read('common')
    assert set(common)==set(read('axis')['wire'])
    assert all(a==b and a>c and c==135 for a,b,c in common.values())
    result.update(reuse_profiles=len(common),guards=read('negative'),per_mode_images=checks['per_mode_images'])
    for key,source in [('boss','boss'),('item','item0')]:
        scene=result['replay'][key]
        assert scene['before']['pixels_sha256']==scene['after']['pixels_sha256']
        assert (result['wire'][source]['before']['D1_payload']+scene['before']['trace'][-1][3] >
                result['wire'][source]['after']['D1_payload']+scene['after']['trace'][-1][3])
    for case in ('m5f0','m5f1','diag0','diag1','retail1'):
        log=(OUT/f'burst-{case}-vsim.log').read_text(errors='replace')
        assert '# Errors: 0,' in log
        tail,writes=map(int,re.search(r'PASS scroll ready=16/16 worst=(\d+) writes=(\d+)',log).groups())
        result['burst'][case]=dict(max_wait_ticks=tail,writes=writes)
    blobs={}
    for tree in SOURCES:
        log=(OUT/f'guard-{tree}-vsim.log').read_text(errors='replace')
        assert '# PASS ' in log and '# Errors: 0,' in log
        with patch.object(images,'OUT',OUT),patch.dict(images.TRIALS,{tree:tree}):
            info=images.image(tree,tree,ARM)
        blobs[tree]=(OUT/tree/f'nes-{tree}.bi3').read_bytes()
        assert sha(blobs[tree])==info['image_sha256'] and info['min_slack_ns']>=0
        result['boards'][tree]={k:info[k] for k in ('LE','LAB','M9K','STA_checks','min_slack_ns','image_sha256')}
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in MODES:
        entries={'nes-m5f.bi3':'m5f','nes-chrram.bi3':'diag' if mode=='debug' else 'retail'}
        with ZipFile(PRIOR/f'handoff/NES-1442-{mode.upper()}-SD-ROOT.zip') as prior:
            for name,tree in entries.items():
                assert decode(prior.read('sd2snes/'+name))==(SOURCES[tree].parent/'board.rbf').read_bytes()
        updates={k:blobs[v] for k,v in entries.items()}
        name,h=archive(mode,updates,edition=1443,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE)
        with ZipFile(dest/name) as ar:
            fw=ar.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and sha(fw)==checks['firmware'][mode]
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1443' in fw)==(mode=='debug')
            assert not any(k.endswith(('.nes','.nsv','.srm')) for k in ar.namelist())
        result['files'][mode]=dict(name=name,sha256=h,firmware_bytes=len(fw))
    (dest/'SHA256.txt').write_bytes(''.join(
        v['sha256']+'  '+v['name']+'\n' for v in result['files'].values()).encode())
    (REPO/'analysis/nes-fps1443.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['files'])

if __name__=='__main__':package()
