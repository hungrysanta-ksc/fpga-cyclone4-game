# SPDX-License-Identifier: MIT
"""Bind 1423 archives to the checked AXD driver, RTL, programmer and regression tests."""
import json
import struct
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile
from zlib import crc32

from image_cart1413 import sha,decode
from prepare_fps1423 import OUT,ARM,LAST as PREV,TREE,NAME,RTL,REPO
from prepare_fps1414 import AXD_IDS
from play_boards1344 import GAMES
from arm_cart1413 import GAMES as COMPAT

def load(path):
    return json.loads(path.read_bytes())

def pack(mode,out,blob,proof):
    name=f'NES-1423-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(PREV/'handoff'/name.replace('1423','1422')) as src:
        files={k[8:]:src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
        old=json.loads(src.read('manifest.json'))['files']
        assert old=={n:sha(d) for n,d in files.items()}
    assert len(files)==40 and sum(n.startswith('nes-') for n in files)==35
    assert files[NAME]==(RTL/NAME).read_bytes()
    files[NAME]=blob
    fw=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
    check=crc32(fw[512:])
    assert struct.unpack_from('<III',fw,8)==(len(fw)-512,check,0xffffffff^check)
    assert len(fw)<=212992 and (b'debug1423' in fw)==(mode=='debug') and b'debug1422' not in fw
    assert all(len(fw)==load(ARM/(key+'-check.json'))[mode] for key in COMPAT)
    files['firmware.stm']=fw
    hashes={n:sha(d) for n,d in files.items()}
    assert {n for n in files if hashes[n]!=old[n]}=={'firmware.stm'}
    note=('게임이 시작되면 조작하지 말고 60초 후 자동으로 메뉴에 돌아올 때까지 기다려 주세요.\n'
          '다섯 번 반복한 뒤 debug1423가 들어간 progress, game-last, frame, stop 파일을 회차별로 함께 보관하세요.'
          if mode=='debug' else '배포판은 시간 제한이 없습니다. L+R로 메뉴를 열어 저장과 불러오기, 메뉴 복귀를 확인하세요.')
    guide=f"""NES 1423 {mode}
기존 세이브를 백업한 뒤 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
Contra (U) [!].nes 미국판을 직접 선택하세요. ROM과 세이브는 포함하지 않았습니다.
{note}
11초·38초·49초 근처의 장면 전환과 15~25초·40~45초·57~59초의 이동 중에 화면 깨짐, 끊김, 소리만 나는 증상이 있는지 확인하세요.
"""
    with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for k,d in files.items():z.writestr('sd2snes/'+k,d)
        z.writestr('manifest.json',json.dumps(dict(edition=1423,profile=mode,files=hashes),indent=2))
        z.writestr('README-KO.txt',guide.replace('\n','\r\n').encode('utf-8-sig'))
    with ZipFile(out/name) as z:
        assert z.testzip() is None and len(z.namelist())==len(files)+2
        assert all(z.read('sd2snes/'+n)==d for n,d in files.items())
    proof['archives'][name]=dict(sha256=sha((out/name).read_bytes()),firmware_bytes=len(fw),
        firmware_sha256=hashes['firmware.stm'],nes_images=35,unchanged_nes_images=35)
    return hashes


def summary(rows):
    result=dict(frames=len(rows),periods=sum(r['vb'] for r in rows),
                periods_by_frame=[r['vb'] for r in rows],
                latest_display_line=max(r['line'][0] for r in rows))
    for f in ('ack','tile_last','available','pickup','read_seal','remaining',
              'dma_time','wait_vblank','setup_and_gaps','final_write','pre_bytes'):
        result['sum_'+f]=round(sum(r[f] for r in rows),4)
    for r in rows:
        # The final ACK budget is partitioned, including intervening
        # VBlank edges. Do not add dma_complete (a timestamp) again.
        accounted=sum(r[f] for f in ('available','pickup','read_seal','dma_time',
                                      'wait_vblank','setup_and_gaps','final_write'))
        assert abs(r['ack']-accounted)<0.001
    return result

def compact(x):
    result={k:v for k,v in x.items() if k!='commands'}
    result['oam_ms']=round(sum(c[3] for c in x['commands'] if c[1]==4),4)
    return result

def results():
    from replay_fps1423 import key,PHASES
    data=load(OUT/'evidence.json')
    assert ARM.name=='lead' and all(data['guards-lead'].values()) and data['invalid_bank']
    assert data['probes']==[*range(17,24),9,10,14,41,45]
    data['rgb']=load(OUT/'pixels.json')
    assert {(x['mode'],x['first']) for x in data['rgb']}=={(m,i) for m in ('debug','release') for i in (3454,3455,2311,2312)}
    for x in data['rgb']:
        assert x['frames']==(5 if x['first']<3000 else 32)
        assert x['pixels']==57344*x['frames'] and x['rgb_mismatches']==0
    rgb=data['banked_rgb']=load(OUT/'display.json')
    assert rgb['lead-debug']==rgb['lead-release']
    for k in ('tight-debug','lead-debug','lead-release'):
        assert sum(q['frames'] for q in rgb[k].values())==60
        assert all(q['pixels']==q['frames']*57344 and not q['mismatch'] for q in rgb[k].values())
    for k,n,m in [('tight-debug',26,0),('lead-debug',26,0)]:
        assert rgb[k]['pair']['rows'][2:]==[n]*2 and rgb[k]['wide2332']['rows'][:2]==[m]*2
    for s in ('ten','even','odd','walk','late','closed','wipe','eight'):
        assert data['streams'][s]['lead']==data['streams'][s]['tight']
    data['borrow_faults']=load(OUT/'faults.json')
    for m in ('debug','release'):
        assert data['borrow_faults'][m]==dict(crc=True,token=True,stop=True,cold=True)
    data['inputs']=load(OUT/'inputs.json')
    assert len(data['inputs'])==15
    data['motion']=load(OUT/'motion.json')
    assert len(data['motion'])==10
    data['isolation']=load(OUT/'compare.json')
    iso=data['isolation']
    for phase in (0,1):
        report=iso[f'scroll{phase}']
        ref=report['tight-debug']
        new=report['lead-debug']
        assert new==report['lead-release'] and new['frames']==90-phase
        assert new['pixels']==new['frames']*57344 and new['mismatch']==new['rebased']==0
        assert new['dirty']<=ref['dirty'] and new['e1']<=ref['e1']
    assert iso['early']['tight']==iso['early']['lead']
    data['timing']={}
    for scene in ('beam','wide','ten','even','odd','aligned','fractional'):
        cases=data['timing'][scene]={}
        ids={'beam':'3689a','wide':'3689a','ten':'369','aligned':'345679',
             'fractional':'345679','odd':'3456789','even':'3456789'}[scene]
        for c in ids:
            hold,extra=PHASES[int(c,16)]
            pair=cases[f'{hold}us+{extra}us']={}
            policies=['tight','lead']
            if scene in ('beam','wide') and c in '369':
                policies+=['packed','prime','mix','plain','stable']
            for k in policies:
                rows=load(OUT/(key(scene,k+'_spi',hold,extra)+'.json'))
                chosen=rows[3:5] if scene=='wide' else rows
                r=pair[k]=summary(chosen)
                assert r['latest_display_line']<262
                if scene=='beam':
                    r['periods']=rows[0]['vb_total']
                    r['aligned_ms']=rows[0]['from_anchor_ms']
                if c=='9' and scene in ('beam','wide') or c=='6' and scene=='odd':
                    r['detail']=[compact(x) for x in (chosen[14:20] if scene=='odd' else chosen)]
            assert pair['lead']['periods']<=pair['tight']['periods'],(scene,c)
            if scene in ('beam','wide','ten','fractional'):
                assert pair['lead']==pair['tight'],(scene,c)
    data['model']=('Actual linked ARM packet traces with 5.25 MHz wire including borrowed input. '
        'Conditional setup delays, four credits, one tile receipt barrier and Mesen 65816. '
        'available=modeled SEAL arrival, pickup=until first consumer read, read_seal=until final '
        'byte read (not display ACK), dma_time=post-read DMA commands through first resumed CPU '
        'instruction, wait_vblank=idle intervals up to scanline 225 between those transfers. '
        'setup_and_gaps includes remaining software time to BG1SC. final_write from BG1SC to ACK. '
        'beam aligns first deadline to line 225+16000 master clocks plus hold. wide selects 2 of 6. '
        'banks=[bytes,due,head minus due,retire minus head,retire] in ms from previous ACK. '
        'E8 service unit is one transaction. Early and late PC sequence indices are not board ACKs. '
        'Odd detail starts at reference 3487 with a step of two. Aligned/fractional are short '
        '8-frame timing samples, not all 179 scroll frames. '
        'CHR placeholder in timing replay, real CHR for banked RGB. No measured 1423 FPS.')
    return data

def package():
    from package_boards1320 import paths
    import check_cart_stage1057 as stage
    checked=load(RTL/'verified.json')
    blob=(RTL/NAME).read_bytes()
    assert sha(blob)==checked['image_sha256'] and decode(blob)==(RTL/'fit/board.rbf').read_bytes()
    assert checked['STA_checks']==57 and checked['min_slack_ns']>=0
    now=paths(RTL/'fit')
    assert now==load(REPO/'analysis/nes-fps1422.json')['unconstrained_setup_hold']
    with patch.object(stage,'OUT',ARM):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    proof=dict(edition=1423,hardware_reference=1422,package_base=1422,measured_fps=None,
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
    (REPO/'analysis/nes-fps1423.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('PASS 1423',proof['archives'])

if __name__=='__main__':
    package()
