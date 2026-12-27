# SPDX-License-Identifier: MIT
"""Bind 1421 archives to the checked AXD driver, RTL, programmer and regression tests."""
import json
import struct
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile
from zlib import crc32

from image_cart1413 import sha,decode
from prepare_fps1421 import OUT,ARM,LAST as PREV,TREE,NAME,RTL,REPO
from prepare_fps1414 import AXD_IDS
from play_boards1344 import GAMES
from arm_cart1413 import GAMES as COMPAT

def load(path):
    return json.loads(path.read_bytes())

def pack(mode,out,blob,proof):
    name=f'NES-1421-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(PREV/'handoff'/name.replace('1421','1420')) as src:
        files={k[8:]:src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
        old=json.loads(src.read('manifest.json'))['files']
        assert old=={n:sha(d) for n,d in files.items()}
    assert len(files)==40 and sum(n.startswith('nes-') for n in files)==35
    assert files[NAME]==(RTL/NAME).read_bytes()
    files[NAME]=blob
    fw=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
    check=crc32(fw[512:])
    assert struct.unpack_from('<III',fw,8)==(len(fw)-512,check,0xffffffff^check)
    assert len(fw)<=212992 and (b'debug1421' in fw)==(mode=='debug') and b'debug1420' not in fw
    assert all(len(fw)==load(ARM/(key+'-check.json'))[mode] for key in COMPAT)
    files['firmware.stm']=fw
    hashes={n:sha(d) for n,d in files.items()}
    assert {n for n in files if hashes[n]!=old[n]}=={'firmware.stm'}
    note=('게임이 시작되면 조작하지 말고 60초 후 자동으로 메뉴에 돌아올 때까지 기다려 주세요.\n'
          '네 번 반복한 뒤 debug1421가 들어간 progress, game-last, frame, stop 파일을 회차별로 함께 보관하세요.'
          if mode=='debug' else '배포판은 시간 제한이 없습니다. L+R로 메뉴를 열어 저장과 불러오기, 메뉴 복귀를 확인하세요.')
    guide=f"""NES 1421 {mode}
기존 세이브를 백업한 뒤 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
Contra (U) [!].nes 미국판을 직접 선택하세요. ROM과 세이브는 포함하지 않았습니다.
{note}
11초·38초·49초 근처의 장면 전환과 15~25초·57~59초의 이동 중에 화면 깨짐, 끊김, 소리만 나는 증상이 있는지 확인하세요.
"""
    with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for k,d in files.items():z.writestr('sd2snes/'+k,d)
        z.writestr('manifest.json',json.dumps(dict(edition=1421,profile=mode,files=hashes),indent=2))
        z.writestr('README-KO.txt',guide.replace('\n','\r\n').encode('utf-8-sig'))
    with ZipFile(out/name) as z:
        assert z.testzip() is None and len(z.namelist())==len(files)+2
        assert all(z.read('sd2snes/'+n)==d for n,d in files.items())
    proof['archives'][name]=dict(sha256=sha((out/name).read_bytes()),firmware_bytes=len(fw),
        firmware_sha256=hashes['firmware.stm'],nes_images=35,unchanged_nes_images=35)
    return hashes


def summary(rows,ten):
    result=dict(frames=len(rows),periods=sum(r['vb'] for r in rows),
                over_two=sum(r['vb']>2 for r in rows),
                latest_display_line=max(r['line'][0] for r in rows))
    for f in ('ack','tile_last','seal','dma_start','pre_bytes','remaining','vram','after_seal','seal_to_first_upload'):
        result['sum_'+f]=round(sum(r[f] for r in rows),4)
    if ten:
        assert len(rows)==10
        result['periods_by_frame']=[r['vb'] for r in rows]
        result['cumulative_ack_ms']=[round(sum(r['ack'] for r in rows[:n]),4) for n in range(1,11)]
    return result


def results():
    from replay_fps1421 import key,PHASES
    data=load(OUT/'evidence.json')
    assert ARM.name=='steady' and all(data['guards-steady'].values()) and data['invalid_bank']
    assert data['probes']==[*range(17,27),10,14]
    data['rgb']=load(OUT/'pixels.json')
    assert {(x['mode'],x['first']) for x in data['rgb']}=={(m,i) for m in ('debug','release') for i in (3454,3455,2311,2312)}
    for x in data['rgb']:
        assert x['frames']==(5 if x['first']<3000 else 32)
        assert x['pixels']==57344*x['frames'] and x['rgb_mismatches']==0
    for s,r in data['streams'].items():
        for metric in ('map_bytes','tiles','bulk','frames'):
            assert r['fixed'][metric]==r['steady'][metric]
    data['borrow_faults']=load(OUT/'faults.json')
    for m in ('debug','release'):
        assert data['borrow_faults'][m]==dict(crc=True,token=True,stop=True,cold=True)
    data['loans']=load(OUT/'loans.json')
    for s in ('ten','entry','mid','mid2'):
        for policy in ('fixed','ordinary','steady'):
            assert all(x==[0,0,0] for x in data['loans'][s+'-200-8'][policy])
    for idx in (0,1):
        row=data['loans']['ten-0-2']
        assert row['fixed'][idx]==row['ordinary'][idx]==[1,8,2040]
        assert row['steady'][idx]==[3,10,2550]
    data['timing']={}
    for scene in ('ten','entry','mid','mid2','even','odd'):
        cases=data['timing'][scene]={}
        late=scene in ('even','odd')
        for i in (range(7) if late else (0,1,2,3,8,9,10)):
            hold,overhead=PHASES[i]
            pair=cases[f'{hold}us+{overhead}us']={}
            keys=['fixed','steady']
            if scene in ('ten','entry'):keys+=['ordinary','fence']
            if i in ((3,4,6) if late else (2,3,9)):keys+=['fixed_spi','steady_spi']
            if late and 'steady_spi' in keys:keys+=['cuts_spi']
            for k in keys:
                path=OUT/(key(scene,k,hold,overhead)+'.json')
                if k=='fixed' and not path.exists():path=PREV/path.name
                rows=load(path)
                assert len(rows)==data['streams'][scene]['steady']['frames']
                assert all(r['tile_last']<r['seal']<r['display_ms']<r['ack'] for r in rows)
                pair[k]=summary(rows,scene=='ten')
                if i==9 and not late and k.endswith('_spi'):
                    pair[k]['first_three']=rows[:3]
                assert pair[k]['sum_vram']==pair['fixed']['sum_vram']
            assert pair['steady']['periods']<=pair['fixed']['periods'],(scene,i)
            if 'steady_spi' in pair:
                assert pair['steady_spi']['periods']<=pair['fixed_spi']['periods'],(scene,i)
    assert data['timing']['ten']['33000us+16us']['steady_spi']['periods']==30
    data['model']=('Mesen 65816 sink, ARM ELF transactions, 5.25 MHz, four credits and a tile return barrier. '
                   'Setup hold and transaction overhead swept. _spi also charges all input wire between BEGIN and SEAL '
                   'without discounting the next hold. CPU cost, actual collector and phase are not measured. '
                   'VBlank estimates use ACK intervals. Loans = [D2 before SEAL, D2 before EA, D1 wire bytes] for the following frame.')
    return data

def package():
    from package_boards1320 import paths
    import check_cart_stage1057 as stage
    checked=load(RTL/'verified.json')
    blob=(RTL/NAME).read_bytes()
    assert sha(blob)==checked['image_sha256'] and decode(blob)==(RTL/'fit/board.rbf').read_bytes()
    assert checked['STA_checks']==57 and checked['min_slack_ns']>=0
    now=paths(RTL/'fit')
    assert now==load(REPO/'analysis/nes-fps1420.json')['unconstrained_setup_hold']
    with patch.object(stage,'OUT',ARM):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    proof=dict(edition=1421,hardware_reference=1420,package_base=1420,measured_fps=None,
               fit=checked,same_unconstrained_ports=True,unconstrained_setup_hold=now,release_timer_and_reset=True,
               reused_fpga=1418,measurements=results(),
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
    (REPO/'analysis/nes-fps1421.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('PASS 1421',proof['archives'])

if __name__=='__main__':
    package()
