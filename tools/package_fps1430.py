# SPDX-License-Identifier: MIT
"""Bind the expanded profiles to their tested ARM, consumer and MN4 image."""
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
import json
import sys

from board_fps1430 import OLD, RTL, TREE, IMAGE, IDS
from metrics_fps1428 import report
from mini_fps1430 import MINI, SERIAL, pack
from nes_cf68_pair_preflight import decode
from package_fps1427 import archive, FIRMWARE, inputs, load, paths, ports, sha
from prepare_fps1428 import REPO
from prepare_fps1430 import ARM, BASE, PACK, MODES, OUT, PRIOR
from ring_fps1430 import ACTIVE
from start_fps1430 import SCENES
from test_fps1427 import pins
from test_boards1365 import OUT as REFERENCE

HANDOFF=OUT/'handoff'
REPORT=REPO/'analysis/nes-fps1430.json'
LIMIT=212992
GUIDE="""세이브를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
기존 폴더를 지우지 말고 firmware.stm과 nes-mn4.bi3를 함께 갱신하세요.
전원을 껐다 켠 뒤 메뉴 표시와 게임 실행, L+R 메뉴에서 EXIT TO MENU 후 재실행을 확인하세요.
각 게임은 빈 슬롯에 저장하고 이동한 뒤 LOAD STATE로 복원하세요. 기존 슬롯은 덮어쓰지 마세요.
MN4는 가라가 일본판, 건낙 한글판, 칩앤데일 2 한글판, 아르마딜로 한글판에서 시작 화면과 이동을 확인하세요.
AXD는 콘트라 미국판의 가로 이동, CS1은 드림마스터에서 화면 전환과 배경 이음새를 확인하세요.
실행 실패나 화면 손상이 있으면 판본과 장면을 적고 디버그판의 같은 회차 로그 4개를 보관하세요.
1429로 되돌릴 때도 해당 판본의 sd2snes 폴더 전체를 덮어쓰세요."""


def flash():
    binaries={}
    ref=load(OUT/'pins-base.json')
    for label,root in (('1429',BASE),('pack',PACK),('1430',ARM)):
        proof=load(root/'pins.json') if root!=BASE else ref
        assert proof['mini_sha256']==MINI
        stats=binaries[label]={}
        for mode in MODES:
            fw=(root/mode/FIRMWARE).read_bytes()
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and size+512==len(fw)<=LIMIT and crc32(fw[512:])==crc==inv^0xffffffff
            ctx=proof['modes'][mode]
            assert ctx['elf_sha256']==sha((root/mode/'link/src/obj-nes-100/sd2snes.elf').read_bytes())
            for case,n in [('normal',1),('retry',2)]:
                assert ctx[case]==ref['modes'][mode][case]
                assert len(ctx[case]['streams'])==n
                for stream in ctx[case]['streams']:
                    assert stream['sha256']==SERIAL and stream['bytes']==153544
            if root==ARM and (OUT/'recheck'/mode/FIRMWARE).is_file():
                retry=(OUT/'recheck'/mode/FIRMWARE).read_bytes()
                # genhdr hashes the build time into the 4-byte version word.
                assert fw[:4]+fw[8:]==retry[:4]+retry[8:]
            stats[mode]=dict(bytes=len(fw),free=LIMIT-len(fw),sha256=sha(fw),elf=ctx['elf_sha256'])
    mini=(BASE/'debug/link/verilog/sd2snes_mini/fpga_mini.bi3').read_bytes()
    table,packed,_=pack(mini[:-1])
    assert sha(mini)==MINI
    return dict(limit=LIMIT,firmware=binaries,mini_bytes=len(mini),packed_bytes=len(table)+len(packed),
                pin_test=load(ARM/'pins.json'))


def image():
    before=inputs(OLD/'fit/inputs')
    after=inputs(RTL/'fit/inputs')
    assert before.keys()==after.keys() and after==inputs(RTL/TREE)
    changes={name for name in before if before[name]!=after[name]}
    assert changes=={'sink-program.hex','rtl/nes.v','nes_rom_service.sv'}
    assert ports(OLD/'fit')==ports(RTL/'fit') and paths(OLD/'fit')==paths(RTL/'fit')
    item=load(RTL/'verified.json')
    blob=(RTL/IMAGE).read_bytes()
    raw=(RTL/'fit/board.rbf').read_bytes()
    assert sha(blob)==item['image_sha256'] and sha(raw)==item['rbf_sha256'] and decode(blob)==raw
    assert item['STA_checks']==57 and item['min_slack_ns']>=0
    marker=load(RTL/'marker.json')
    spi=load(RTL/'spi1414/result.json')
    assert marker['phases']==16 and len(spi['phases'])==16 and spi['board']==TREE
    for name,digest in (marker['sources']|spi['sources']).items():
        file=REPO/'tests/nes-functional'/name if name=='spi1277_tb.sv' else RTL/TREE/name
        assert sha(file.read_bytes())==digest
    return dict(fit=item,changed={f:after[f] for f in sorted(changes)},unconstrained=paths(RTL/'fit'),
                marker=marker,spi=spi)


def simulation():
    tests={}
    assert '# PASS epoch 5 shapes' in (RTL/'epoch-vsim.log').read_text(errors='replace')
    for phase in (1,2):
        folder=RTL/f'phase{phase}'
        assert inputs(folder/TREE)==inputs(RTL/'fit/inputs')
        tests[phase]={}
        for chip,key in SCENES.items():
            row=load(folder/(key+'-stats.json'))
            assert row['profile']==f'{chip:02x}' and 0<row['visible']<=row['grants']
            assert row['max_cycles']<=7 and 0<=row['grants']-row['replies']<=1
            for name,val in pins(key,folder,REFERENCE/'trial04').items():
                assert row[name]==val
            for tag,marker in ((key,'# PASS SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                               (key+'-checkpoint','# PASS cart SPI 2658 words each way')):
                log=(folder/(tag+'-vsim.log')).read_text(errors='replace')
                assert marker in log and '# Errors: 0,' in log
            tests[phase][key]=row
    return tests


def boot():
    start=load(ARM/'start/handshake.json')
    consumer=load(ARM/'start/consumer.json')
    assert consumer['runs']==32
    for chip in IDS:
        key=f'{chip:02x}'
        assert start['1430'][key]['cold']['resume_at']==[65]
        assert start['1429'][key]['cold']['resume_at']==[0]
        for label,row in consumer['boards'][key].items():
            old=label=='old-0'
            assert row['release_line']==(None if old else 76)
            assert row['ready_line']==(146 if old else 236)
            assert [a[-1] for a in row['ack']]==[1,2]
    return dict(conditions={k:sum(map(len,v.values())) for k,v in start.items()},consumer=consumer)


def cost():
    data=load(ARM/'maps.json')
    assert sum(row['frames'] for row in data['crossings'])==384
    assert all(r['old']==r['new'] for r in data['crossings'])
    assert sum(r['count'] for r in data['controls'])==80
    contra=[]
    for b in data['contra']:
        assert b['prior']==b['shared']
        contra.append(dict(frames=b['prior']['frames'],initial=b['absolute']['map_wire'],
                           baseline=b['prior']['map_wire'],selected=b['shared']['map_wire']))
    traffic=load(ARM/'traffic.json')
    assert set(traffic)=={f'{b:02x}' for b in ACTIVE}
    totals={}
    for k,rows in traffic.items():
        assert len(rows)==8 and sum(row['count'] for row in rows)==192
        totals[k]={tag:[sum(row[tag]['map'] for row in rows[i:i+2]) for i in range(0,8,2)]
                   for tag in ('prior','after')}
        a,b=totals[k].values()
        assert a==b if k in ('81','a7') else sum(b)<sum(a)
    return dict(identical_star_forward_and_reverse=384,controls=80,contra=contra,
                same_input_map_bytes_per_window=totals,
                note='4 Star Soldier windows replayed on each profile. Warm after two banks per parity. No hardware FPS inference.')


def evidence():
    old=load(REPO/'analysis/nes-fps1429.json')
    for name,digest in old['archives'].items():
        assert sha((PRIOR/'handoff'/name).read_bytes())==digest
    real=report(Path.home()/'Downloads',1429,range(3))
    assert json.loads(json.dumps(real))==load(PRIOR/'metrics-real1429.json')
    for r in real['runs']:
        del r['groups']
    arm=load(ARM/'verified.json')
    assert len(arm['routes'])==10 and all(v['return_to_menu'] for v in arm['routes'].values())
    assert arm['cs1_hz']==old['arm']['cs1_hz'] and arm['slot']==old['arm']['slot']
    scenes=load(ARM/'scenes.json')['summary']
    assert scenes['newly_eligible']==14 and not scenes['changed_pixels'] and not scenes['changed_maps']
    ring=load(ARM/'ring.json')
    assert set(ring['active'])==ACTIVE and ring['equal_modes']
    reentry=ring['reentry']={k:sum(row['reentry'][k] for row in ring['profiles'].values()
                                      if 'reentry' in row) for k in ('frames','fallback','verified_after')}
    assert reentry==dict(frames=308,fallback=44,verified_after=132)
    sizes=flash()
    for m in MODES:
        fw=sizes['firmware']['1430'][m]
        assert fw['bytes']==arm['firmware'][m] and fw['elf']==ring['links']['motion-'+m]
    return dict(edition=1430,base=1429,hardware_1429=real,hardware_1430=None,
                flash=sizes,arm=arm,scenes=scenes,ring={k:v for k,v in ring.items() if k!='profiles'},
                transfer=cost(),boot=boot(),board=image(),simulation=simulation())


def verify():
    info=load(REPORT)
    for name,digest in info['archives'].items():
        assert sha((HANDOFF/name).read_bytes())==digest
        with ZipFile(HANDOFF/name) as z,ZipFile(PRIOR/'handoff'/name.replace('1430','1429')) as prev:
            m=json.loads(z.read('manifest.json'))
            assert m['edition']==1430 and z.testzip() is None
            assert not any(x.startswith('/') or '..' in x.split('/') or
                           x.lower().endswith(('.nes','.nsv','.srm','.sav')) for x in z.namelist())
            assert set(z.namelist())==set(prev.namelist())
            changed={x for x in m['files'] if z.read('sd2snes/'+x)!=prev.read('sd2snes/'+x)}
            assert changed=={'firmware.stm',IMAGE}
            assert z.read('sd2snes/'+IMAGE)==(RTL/IMAGE).read_bytes()
            for path,h in m['files'].items():
                assert sha(z.read('sd2snes/'+path))==h
            mode=m['profile']
            debug=mode=='debug'
            assert debug==('DEBUG' in name)
            fw=z.read('sd2snes/firmware.stm')
            assert fw==(ARM/mode/FIRMWARE).read_bytes()
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and size+512==len(fw)<=212992 and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'/sd2snes/nes-%s-debug1430%s.%s' in fw)==debug
            src=ARM/mode/'link/src'
            if debug:
                log=(src/'nes_checkpoint112.c').read_text()
                assert '{"progress","game-last","stop","frame"}' in log and '" (%u)"' in log
            ticks=6000 if debug else 0
            assert f'native_service165,NULL,{ticks},&work.resident' in (src/'nes_runtime_board165.inc').read_text()
            print('PASS',name,digest)


def package():
    result=evidence()
    HANDOFF.mkdir(exist_ok=True)
    updates={IMAGE:(RTL/IMAGE).read_bytes()}
    hashes=dict(archive(m,updates,edition=1430,previous=PRIOR,root=ARM,dest=HANDOFF,
                        instructions=GUIDE) for m in MODES)
    (HANDOFF/'SHA256.txt').write_bytes(''.join(f'{h}  {n}\n' for n,h in hashes.items()).encode())
    result['archives']=hashes
    REPORT.write_bytes((json.dumps(result,indent=2,ensure_ascii=False)+'\n').encode())
    verify()


if __name__=='__main__':
    if sys.argv[1:]==['image']:
        from package_fps1427 import program
        program(ARM,RTL,tree=TREE,filename=IMAGE)
    elif sys.argv[1:]==['verify']:
        verify()
    else:
        package()
