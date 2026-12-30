# SPDX-License-Identifier: MIT
"""Build the SD handoff after both boards pass RAM, capture and save checks."""
import json
from struct import unpack_from
from unittest.mock import patch
from zipfile import ZipFile
from zlib import crc32

import image_cart1413 as images
from prepare_boards1311 import REPO
from prepare_fps1442 import ARM, OUT, PRIOR, MODES, SOURCES
from package_fps1427 import archive, sha
from play_fps1442 import GAMES, rtl, arm, REF
from package_boards1311 import decode


GUIDE="""세이브를 백업하고 한 ZIP의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
여신전생 2 한글 v29는 타이틀부터 소리가 끊기거나 틱틱거리는지 확인하세요.
파이널판타지 III 한글 v1.25에서 첫 던전 보스전의 상하 분할 스크롤을 확인하세요.
다른 ROM에서 만든 슬롯은 목록에 나타나지 않을 수 있습니다. 원래 저장할 때 쓴 ROM에서 불러오세요.
각각 L+R로 빈 슬롯에 SAVE STATE를 하고 이동하거나 명령을 선택하세요.
LOAD STATE로 같은 장면을 복원하고 조작이 이어지는지 확인하세요.
EXIT TO MENU로 나온 뒤 같은 게임을 다시 실행해 저장한 슬롯을 불러오세요.
"""


def read(name):
    return json.loads((OUT/(name+'.json')).read_bytes())


def check_sources(game, tree, key):
    played=OUT/'play'
    for suffix in ('-gameplay.bin','-pins.txt'):
        assert (played/(key+suffix)).read_bytes()==(REF/('sim3' if game=='dds2' else 'sim2')/(key+suffix)).read_bytes()
    src=OUT/tree/tree
    differences=[]
    for f in src.rglob('*'):
        if not f.is_file():
            continue
        old=(played/tree/f.relative_to(src)).read_bytes()
        if old==f.read_bytes():
            continue
        assert game=='dds2' and f.name=='cart_nrom.sv'
        probe="assign audio={1'b0,audio_in[15:1]}+{1'b0,~wave_level,7'd0};"
        final="""// 225 * 96 / (10475 / 2) gives 12.3 dB for one full square.
wire [9:0] level3={1'b0,~wave_level,1'b0}+{2'b0,~wave_level};
assign audio={1'b0,audio_in[15:1]}+{1'b0,level3,5'd0};"""
        assert old.replace(probe.encode(),final.encode())==f.read_bytes()
        differences.append('output gain 128 to 96')
    return differences


def package():
    checks=read('checks-trial')
    assert checks['same_debug_release'] and read('slots')['user_saves_unchanged']
    assert len(read('axis')['wire'])==71 and read('axis')['same_debug_release']
    result=dict(replay=read('replay'),profiles=71,boards={},files={})
    updates={}
    for game,(stamp,key) in GAMES.items():
        tree=rtl.GAMES[game][1]
        assert tree in SOURCES
        result.setdefault('post_play_adjustments',{})[tree]=check_sources(game,tree,key)
        ref='ref/'+game+stamp
        for f in ('state','events'):
            assert (OUT/ref/f).read_bytes()==(OUT/'mesen'/ref/f).read_bytes()
        assert read('trial/'+game+'-check')['retail']['menu_released']
        with patch.object(arm,'OUT',OUT):
            arm.saves(ARM,game,'play/'+key)
        guard=(OUT/f'capture/guard-{tree}-vsim.log').read_text(errors='replace')
        assert '# PASS ' in guard and '# Errors: 0,' in guard
        with patch.object(images,'OUT',OUT):
            info=images.image(tree,tree,ARM)
        name=f'nes-{tree}.bi3'
        blob=(OUT/tree/name).read_bytes()
        with ZipFile(PRIOR/'handoff/NES-1441-RELEASE-SD-ROOT.zip') as z:
            assert decode(z.read('sd2snes/'+name))==(SOURCES[tree].parent/'board.rbf').read_bytes()
        assert sha(blob)==info['image_sha256'] and info['min_slack_ns']>=0
        updates[name]=blob
        result['boards'][tree]={k:info[k] for k in ('LE','LAB','M9K','STA_checks','min_slack_ns','image_sha256')}
    for tree in ('n163','n19r'):
        log=(OUT/('sound-'+tree+'-vsim.log')).read_text(errors='replace')
        assert 'PASS N163 active channels 4' in log and 'new=0' in log
    assert 'PASS scroll ready=16/16' in (OUT/'scroll-new-vsim.log').read_text()
    tree='n163'
    with patch.object(images,'OUT',OUT),patch.dict(images.TRIALS,{'n163':'n163'}):
        info=images.image(tree,tree,ARM)
    name=f'nes-{tree}.bi3'
    with ZipFile(PRIOR/'handoff/NES-1441-RELEASE-SD-ROOT.zip') as z:
        assert decode(z.read('sd2snes/'+name))==(OUT.parent/'nes-cart1101/fit02/board.rbf').read_bytes()
    updates[name]=(OUT/tree/name).read_bytes()
    result['boards'][tree]={k:info[k] for k in ('LE','LAB','M9K','STA_checks','min_slack_ns','image_sha256')}
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in MODES:
        name,h=archive(mode,updates,edition=1442,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE)
        with ZipFile(dest/name) as ar:
            fw=ar.read('sd2snes/firmware.stm')
            if mode=='release':
                with ZipFile(PRIOR/'handoff'/name.replace('1442','1441')) as prior:
                    assert fw[512:]==prior.read('sd2snes/firmware.stm')[512:]
            assert fw[:4]==b'STM3' and sha(fw)==checks['firmware'][mode]
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1442' in fw)==(mode=='debug')
            assert not any(k.endswith(('.nes','.nsv','.srm')) for k in ar.namelist())
        result['files'][mode]=dict(name=name,sha256=h,firmware_bytes=len(fw))
    (dest/'SHA256.txt').write_bytes(''.join(
        v['sha256']+'  '+v['name']+'\n' for v in result['files'].values()).encode())
    (REPO/'analysis/nes-fps1442.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['boards'],result['files'])


if __name__=='__main__':
    package()
