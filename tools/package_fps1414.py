# SPDX-License-Identifier: MIT
"""Bind 1414 archives to the checked AXD driver, RTL, programmer and regression tests."""
import json
import struct
import sys
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile
from zlib import crc32

import image_cart1413 as images
from image_cart1413 import sha,decode
from prepare_fps1414 import OUT,RTL,ARM,PREV,TREE,NAME,OLD,REPO,AXD_IDS
from trace_fps1414 import summary
from play_boards1344 import GAMES
from arm_cart1413 import GAMES as COMPAT

def image():
    with patch.object(images,'OUT',OUT),patch.dict(images.TRIALS,{TREE:RTL.name}):
        images.image(TREE,RTL.name,arm=ARM)

def load(path):
    return json.loads(path.read_bytes())

def pack(mode,out,blob,proof):
    name=f'NES-1414-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(PREV/'handoff'/name.replace('1414','1413')) as src:
        files={k[8:]:src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
        old=json.loads(src.read('manifest.json'))['files']
        assert old=={n:sha(d) for n,d in files.items()}
    assert len(files)==40 and sum(n.startswith('nes-') for n in files)==35
    assert files[NAME]==(OLD/NAME).read_bytes()
    files[NAME]=blob
    fw=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
    check=crc32(fw[512:])
    assert struct.unpack_from('<III',fw,8)==(len(fw)-512,check,0xffffffff^check)
    assert len(fw)<=212992 and (b'debug1414' in fw)==(mode=='debug') and b'debug1413' not in fw
    assert all(len(fw)==load(ARM/(key+'-check.json'))[mode] for key in COMPAT)
    files['firmware.stm']=fw
    hashes={n:sha(d) for n,d in files.items()}
    assert {n for n in files if hashes[n]!=old[n]}=={'firmware.stm',NAME}
    note=('게임이 시작되면 조작하지 말고 60초 후 자동으로 메뉴에 돌아올 때까지 기다려 주세요.\n'
          '세 번 반복한 뒤 debug1414가 들어간 progress, game-last, frame, stop 파일을 회차별로 함께 보관하세요.'
          if mode=='debug' else '배포판은 시간 제한이 없습니다. L+R로 메뉴를 열어 저장과 불러오기, 메뉴 복귀를 확인하세요.')
    guide=f"""NES 1414 {mode}
기존 세이브를 백업한 뒤 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
Contra (U) [!].nes 미국판을 직접 선택하세요. ROM과 세이브는 포함하지 않았습니다.
{note}
타이틀에서 데모로 넘어갈 때와 15~25초의 이동 중 화면 깨짐, 끊김, 소리만 나는 증상이 있는지 확인하세요.
"""
    with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for k,d in files.items():z.writestr('sd2snes/'+k,d)
        z.writestr('manifest.json',json.dumps(dict(edition=1414,profile=mode,files=hashes),indent=2))
        z.writestr('README-KO.txt',guide.replace('\n','\r\n').encode('utf-8-sig'))
    with ZipFile(out/name) as z:
        assert z.testzip() is None and len(z.namelist())==len(files)+2
        assert all(z.read('sd2snes/'+n)==d for n,d in files.items())
    proof['archives'][name]=dict(sha256=sha((out/name).read_bytes()),firmware_bytes=len(fw),
        firmware_sha256=hashes['firmware.stm'],nes_images=35,unchanged_nes_images=34)
    return hashes


def passed(root,case,match):
    text=(root/(case+'-vsim.log')).read_text(errors='replace')
    assert '# Errors: 0,' in text and '** Fatal:' not in text,case
    line,=[x[2:] for x in text.splitlines() if x.startswith('# PASS ') and match in x]
    return line

def verify_rtl(root):
    # Game and SPI tests do not instantiate the CHR mirror. They can be
    # reused from the failing overlap experiment only for identical inputs.
    sources=RTL/TREE
    if root!=RTL:
        changes={f.name for f in sources.rglob('*') if f.is_file()
                 and f.read_bytes()!=(root/TREE/f.relative_to(sources)).read_bytes()}
        assert changes=={'nes_chr_snapshot.sv'},changes
    for case in ('contra','replay-1344-contra','checkpoint','cold/contra'):
        log=(root/(case+'-vlog.log')).read_bytes()
        assert b'nes_chr_snapshot' not in log and b'nes_live_joint' not in log
    spi=load(root/'spi1414/result.json')
    for name,digest in spi['sources'].items():
        src=REPO/'tests/nes-functional'/name if name=='spi1277_tb.sv' else sources/name
        assert sha(src.read_bytes())==digest
    assert spi['phases']==[[p,190476 if p<8 else 95238] for p in range(16)]
    assert (root/'contra-gameplay.bin').read_bytes()==(OLD/'contra-gameplay.bin').read_bytes()
    tests={case:passed(root,case,match) for case,match in (
        ('cold-contra','reset vector'),('contra','64 fetches 61440 pixels'),
        ('replay-1344-contra','normal=224'),('contra-checkpoint','2658 words each way'))}
    for phase in (1,2):
        for src in (OLD,OUT/'early',RTL):
            case=f'lease-{src.name}-{phase}'
            tests[case]=passed(RTL,case,'stale END dropping generation 0000'
                              if src.name=='early' else 'PASS axd1414')
            if src.name!='early':
                case=f'steady-{src.name}-{phase}'
                tests[case]=passed(RTL,case,'PASS steady1414')
    return dict(tests=tests,spi=spi)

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
    root=RTL if (RTL/'contra-checkpoint-vsim.log').exists() else OUT/'early'
    proof=dict(edition=1414,hardware_reference=1412,package_base=1413,measured_fps=None,
               fit=checked,unconstrained_setup_hold=now,release_timer_and_reset=True,
               rtl=verify_rtl(root),reference=summary((OUT/'reference/demo.trace').read_bytes()),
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
    (REPO/'analysis/nes-fps1414.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('PASS 1414',proof['archives'])

if __name__=='__main__':
    if sys.argv[1:]==['image']:image()
    else:package()
