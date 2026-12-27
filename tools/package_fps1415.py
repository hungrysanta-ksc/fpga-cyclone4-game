# SPDX-License-Identifier: MIT
"""Bind 1415 archives to the checked AXD driver, RTL, programmer and regression tests."""
import json
import struct
import sys
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile
from zlib import crc32

import image_cart1413 as images
from image_cart1413 import sha,decode
from prepare_fps1415 import OUT,ARM,LAST as PREV,TREE,NAME,RTL as OLD,BOARD,FINAL as RTL,REPO
from prepare_fps1414 import AXD_IDS
from package_fps1414 import passed
from play_boards1344 import GAMES
from arm_cart1413 import GAMES as COMPAT

def image():
    with patch.object(images,'OUT',OUT),patch.dict(images.TRIALS,{TREE:RTL.name}):
        images.image(TREE,RTL.name,arm=ARM)

def load(path):
    return json.loads(path.read_bytes())

def pack(mode,out,blob,proof):
    name=f'NES-1415-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(PREV/'handoff'/name.replace('1415','1414')) as src:
        files={k[8:]:src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
        old=json.loads(src.read('manifest.json'))['files']
        assert old=={n:sha(d) for n,d in files.items()}
    assert len(files)==40 and sum(n.startswith('nes-') for n in files)==35
    assert files[NAME]==(OLD/NAME).read_bytes()
    files[NAME]=blob
    fw=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
    check=crc32(fw[512:])
    assert struct.unpack_from('<III',fw,8)==(len(fw)-512,check,0xffffffff^check)
    assert len(fw)<=212992 and (b'debug1415' in fw)==(mode=='debug') and b'debug1414' not in fw
    assert all(len(fw)==load(ARM/(key+'-check.json'))[mode] for key in COMPAT)
    files['firmware.stm']=fw
    hashes={n:sha(d) for n,d in files.items()}
    assert {n for n in files if hashes[n]!=old[n]}=={'firmware.stm',NAME}
    note=('게임이 시작되면 조작하지 말고 60초 후 자동으로 메뉴에 돌아올 때까지 기다려 주세요.\n'
          '세 번 반복한 뒤 debug1415가 들어간 progress, game-last, frame, stop 파일을 회차별로 함께 보관하세요.'
          if mode=='debug' else '배포판은 시간 제한이 없습니다. L+R로 메뉴를 열어 저장과 불러오기, 메뉴 복귀를 확인하세요.')
    guide=f"""NES 1415 {mode}
기존 세이브를 백업한 뒤 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
Contra (U) [!].nes 미국판을 직접 선택하세요. ROM과 세이브는 포함하지 않았습니다.
{note}
타이틀에서 데모로 넘어갈 때와 15~25초에 이동할 때, 58초대에 화면 깨짐, 끊김, 소리만 나는 증상이 있는지 확인하세요.
"""
    with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for k,d in files.items():z.writestr('sd2snes/'+k,d)
        z.writestr('manifest.json',json.dumps(dict(edition=1415,profile=mode,files=hashes),indent=2))
        z.writestr('README-KO.txt',guide.replace('\n','\r\n').encode('utf-8-sig'))
    with ZipFile(out/name) as z:
        assert z.testzip() is None and len(z.namelist())==len(files)+2
        assert all(z.read('sd2snes/'+n)==d for n,d in files.items())
    proof['archives'][name]=dict(sha256=sha((out/name).read_bytes()),firmware_bytes=len(fw),
        firmware_sha256=hashes['firmware.stm'],nes_images=35,unchanged_nes_images=34)
    return hashes


def verify_rtl(root):
    # The separate placement runs only change the loader's address comparator.
    assert {str(q.relative_to(root/TREE)) for q in (root/TREE).rglob('*') if q.is_file()
        and q.read_bytes()!=(RTL/TREE/q.relative_to(root/TREE)).read_bytes()}=={'nes_rom_boot.sv'}
    for k in ('u3517','u1204','checkpoint'):
        assert b'nes_rom_boot.sv' not in (root/(k+'-vlog.log')).read_bytes()
    priors=load(REPO/'analysis/nes-fps1414.json')
    spi=priors['rtl']['spi']
    for name,digest in spi['sources'].items():
        src=REPO/'tests/nes-functional'/name if name=='spi1277_tb.sv' else RTL/TREE/name
        assert sha(src.read_bytes())==digest
    for name in ('nes_capture_lease201.sv','nes_chr_snapshot.sv','nes_plan_batch206.sv'):
        before=(OLD/TREE/name).read_text()
        after=(RTL/TREE/name).read_text()
        if name=='nes_plan_batch206.sv':
            after=after.replace('ramstyle="logic" *) reg [13:0] alternate',
                                'ramstyle="M9K, no_rw_check" *) reg [13:0] alternate')
        assert before==after
    from play_boards1344 import CARTS
    tests={k:passed(RTL,'boot-'+k,'1344 debug and fast boot') for k in CARTS}
    tests['profiles']=passed(RTL,'boundary','dual-clock geometry')
    for k,match in [('u1204','SAVE STOP cold LOAD'),('u3517','pin capture'),
                    ('checkpoint','2658 words each way'),('replay-1415-u1204','normal=224'),
                    ('replay-1415-u3517','normal=224')]:
        tests[k]=passed(root,k,match)
    return dict(tests=tests,unchanged_spi_phases=len(spi['phases']))

def results():
    from verify_fps1415 import SCENES
    data={name:load(OUT/('measurement-'+name+'.json')) for name in
          (*SCENES,'guards','early','last','primary','counts','ablation')}
    assert all(data['guards'].values())
    assert data['counts']['1415-3450']['overflow']==[]
    data['cpu']={}
    for scene in SCENES:
        for v in (1414,1415):
            rows={str(j):load(OUT/f'measurement-{scene}-{v}-{j}.json') for j in range(5000,22000,4000)}
            data['cpu'][f'{scene}-{v}']=rows
    return data

def package():
    from package_boards1320 import paths
    import check_cart_stage1057 as stage
    checked=load(RTL/'verified.json')
    blob=(RTL/NAME).read_bytes()
    assert sha(blob)==checked['image_sha256'] and decode(blob)==(RTL/'fit/board.rbf').read_bytes()
    assert checked['STA_checks']==57 and checked['min_slack_ns']>=0
    now=paths(RTL/'fit')
    assert now==paths(OLD/'fit') and now['Unconstrained Clocks']==[0,0]
    with patch.object(stage,'OUT',ARM):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    root=BOARD
    proof=dict(edition=1415,hardware_reference=1414,package_base=1414,measured_fps=None,
               fit=checked,unconstrained_setup_hold=now,release_timer_and_reset=True,
               rtl=verify_rtl(root),measurements=results(),
               arm={},routes={},archives={})
    for k in GAMES:
        r=load(OUT/f'checked-{k}.json')
        assert r['menu'] and r['both_profiles']
        proof['arm'][k]=r
    assert set(r['board'] for r in proof['arm'].values())==set(AXD_IDS)
    assert load(OUT/'checked-routes.json')==dict(nes8=7,recent=6)
    proof['compat']={}
    for k in COMPAT:
        r=load(ARM/f'{k}-check.json')['retail']
        assert r['menu_released'] and r['sd_writes']==0
        proof['compat'][k]=r['stage_blocks']
    speeds=load(OUT/'checked-debug.json')
    assert speeds==load(OUT/'checked-release.json')
    proof['spi_hz']={k:v for k,v in speeds['hz'].items() if int(k,16) in AXD_IDS}
    proof['spi_commands']=speeds['ops']
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        r=load(ARM/f'{mode}-routes.json')
        assert r['accepted']==114 and not r['changed'] and r['negative_headers']==39
        proof['routes'][mode]=r
        hashes=pack(mode,out,blob,proof)
        if mode=='debug':debug=hashes
        else:assert {k for k in hashes if hashes[k]!=debug[k]}=={'firmware.stm','nes-chrram.bi3'}
    (out/'SHA256.txt').write_text(''.join(d['sha256']+'  '+name+'\n' for name,d in proof['archives'].items()))
    (REPO/'analysis/nes-fps1415.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('PASS 1415',proof['archives'])

if __name__=='__main__':
    if sys.argv[1:]==['image']:image()
    else:package()
