# SPDX-License-Identifier: MIT
"""Match the hardware baseline, board proofs and final SD archives."""
import json,sys
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
from unittest.mock import patch
from prepare_boards1311 import REPO
from prepare_fps1438 import OUT,ARM,BASE,PRIOR,MODES
from package_fps1427 import FIRMWARE,archive,sha
from replay_fps1438 import BOARDS
import image_cart1413 as images

HANDOFF=OUT/'handoff'
GUIDE="""세이브를 백업한 후 같은 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
천지를 먹다 II 한글판 v0.91에서 원래 슬롯 1을 불러오세요.
대사가 보이면 5초 기다린 뒤 약 2초 간격으로 A를 눌러 그림이 나오는 장면까지 진행하세요.
새 글자, 사라진 글자와 얼굴 그림에 이전 화면이 남지 않는지 확인하세요.
L+R에서 다른 빈 슬롯에 저장하고 다시 불러온 뒤 메뉴로 복귀하세요.
디버그판은 frame, stop, progress, game-last 로그 네 개를 회차별로 보관하세요.
"""
def root(tree):
    return ARM if tree=='cool' else OUT/tree

def verify_image(tree):
    with patch.object(images,'OUT',OUT),patch.dict(images.TRIALS,{tree:root(tree).name}):
        images.image(tree,root(tree).name,ARM)

def measurement():
    dl=Path.home()/'Downloads'
    x=(dl/'nes-frame-debug1434.bin').read_bytes()
    assert b'id=bf crc=e0b5fb0c start=1 err=0' in (dl/'nes-game-last-debug1434.txt').read_bytes()
    magic,edition,shows,ticks,stop,errors,_,gen=unpack_from('<8I',x)
    assert (magic,edition,shows,ticks,stop,errors,gen)==(0x3531425a,1434,737,5417,1,0,745)
    windows=[]
    for i in range(11):
        q=unpack_from('<23I',x,464+92*i)
        windows.append(dict(start_s=5*i,shows=q[0],tile_writes=q[11],tile_bytes=q[12],dirty_rows=q[18]))
    assert sum(a['shows'] for a in windows)==shows
    return dict(edition=edition,crc='e0b5fb0c',shows=shows,seconds=ticks/100,fps=shows*100/ticks,
                windows=windows,source_sha256=sha(x))

def package(trees):
    def read(name):
        return json.loads((OUT/(name+'.json')).read_bytes())
    result={'base':measurement(),'synthetic':read('synthetic'),'slot':read('real'),'images':{},'files':{}}
    assert result['slot']['text_fixture']['stale_detected']
    assert result['slot']['images']['bf']['page']['tiles']==[100,100,1,1,1,1,1,1]
    assert len(read('axis')['wire'])==71
    result['dq4']={str(n):read(f'../nes-window{n}/hardware{n}-01')['editions'][str(n)]['summary']
                   for n in (1436,1437)}
    assert read('slots')['user_saves_unchanged']
    checks=read('checks-trial')
    assert checks['same_debug_release'] and read('axis')['same_debug_release']
    for guard in ('receipt','window'):
        assert 'PASS dirty coverage' in (OUT/(guard+'-vsim.log')).read_text(errors='replace')
    result['controls_per_mode']=checks['per_mode_images']
    updates={}
    for tree in trees:
        d=root(tree)
        info=json.loads((d/'verified.json').read_bytes())
        name=f'nes-{tree}.bi3'
        blob=(d/name).read_bytes()
        assert sha(blob)==info['image_sha256'] and info['min_slack_ns']>=0
        assert (d/tree/'nes_chr_snapshot.sv').read_bytes()==(d/'fit/inputs/nes_chr_snapshot.sv').read_bytes()
        result['images'][tree]={k:info[k] for k in ('image_sha256','LE','M9K','LAB','min_slack_ns','STA_checks','sram_pin_paths')}
        updates[name]=blob
    assert 'cool' in trees and set(trees)<=set(BOARDS)
    HANDOFF.mkdir(exist_ok=True)
    for mode in MODES:
        name,h=archive(mode,updates,edition=1438,previous=PRIOR,root=ARM,dest=HANDOFF,instructions=GUIDE)
        with ZipFile(HANDOFF/name) as ar:
            fw=ar.read('sd2snes/firmware.stm')
            if mode=='release':
                assert fw[512:]==(BASE/mode/FIRMWARE).read_bytes()[512:]
            assert fw[:4]==b'STM3' and sha(fw)==checks['firmware'][mode]
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1438' in fw)==(mode=='debug')
            assert all(ar.read('sd2snes/'+k)==b for k,b in updates.items())
        result['files'][mode]=dict(name=name,sha256=h,firmware_bytes=len(fw))
    (HANDOFF/'SHA256.txt').write_bytes(''.join(
        v['sha256']+'  '+v['name']+'\n' for v in result['files'].values()).encode())
    (REPO/'analysis/nes-fps1438.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['files'])

if __name__=='__main__':
    if sys.argv[1]=='image':
        for key in sys.argv[2:]:verify_image(key)
    else:
        assert sys.argv[1]=='package'
        package(sys.argv[2:])
