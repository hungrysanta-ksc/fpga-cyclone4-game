# SPDX-License-Identifier: MIT
"""Bind Star Soldier checks to the linked firmware and only replace CS1 and firmware."""
import json
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

import movie_cart1425 as movie
import package_cart1425 as prior
import scene_fps1427 as scenes
from check_cart1426 import FIRMWARE
from check_cart_state1059 import state
from measure_fps1427 import emit
from package_boards1311 import image as program, sha
from package_boards1320 import paths, ports
from package_boards1362 import inputs
from package_cart1426 import star_baseline, load
from plan_cart1106 import fields
from prepare_fps1427 import OUT, OLD, NEW, FINAL, BASE, REPO, TREE, IMAGE
from sequence_fps1427 import check_rtl
from supply_fps1427 import compare
from test_fps1427 import pins

ARM=OUT/'scroll'
PRIOR=BASE.parent
HANDOFF=OUT/'handoff'
MODES=('debug','release')


def archive(mode, updates, *, edition=1427, previous=PRIOR, root=ARM, dest=HANDOFF, instructions=None, new_files=(), prior_images=37, reuse_release_firmware=False, debug_only_images=()):
    name = f'NES-{edition}-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(previous/'handoff'/name.replace(str(edition), str(edition-1))) as src:
        data = {k[8:]: src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
        prior = json.loads(src.read('manifest.json'))['files']
        assert prior == {n: sha(d) for n, d in data.items()}
    data.update(updates)
    fw = (root/mode/FIRMWARE).read_bytes()
    assert len(fw) <= 212992
    if mode == 'debug':
        assert all((p+str(edition)).encode() in fw for p in ('debug','DEBUG'))
    data['firmware.stm'] = fw
    hashes = {n: sha(d) for n, d in data.items()}
    assert hashes.keys()-prior.keys()==set(new_files) and not prior.keys()-hashes.keys()
    assert sum(n.startswith('nes-') for n in prior) == prior_images
    assert sum(n.startswith('nes-') for n in hashes) == prior_images+len(new_files)
    expected = set(updates)
    if mode != 'release' or not reuse_release_firmware:
        expected.add('firmware.stm')
    else:
        assert hashes['firmware.stm'] == prior['firmware.stm']
    assert {n for n in hashes if hashes[n] != prior.get(n)} == expected
    if mode == 'release':
        with ZipFile(dest/name.replace('RELEASE','DEBUG')) as z:
            debug = json.loads(z.read('manifest.json'))['files']
        assert {n for n in hashes if hashes[n] != debug[n]} == {'firmware.stm','nes-chrram.bi3',*debug_only_images}
    note = (f'디버그판은 60초에 자동 종료됩니다. 종료 후 debug{edition} 로그 네 개를 확인하세요.'
            if mode == 'debug' else '배포판에는 60초 제한과 진단 로그 기록이 없습니다.')
    guide = f"""NES {edition} {mode}
{note}
세이브를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
Star Soldier (Japan).nes를 선택하고 60초 동안 패드를 건드리지 마세요.
디버그판은 메뉴로 돌아오면 같은 과정을 3회 이상 반복해 주세요. 네 로그를 회차별로 보관하세요.
16초 이상 54초 미만의 최종 표시 ACK 수와 긴 공백을 비교합니다. 처음 로고와 마지막 전환은 따로 봅니다.
배포판은 데모 중 배경 이음새와 잔상, 적과 탄의 표시를 확인하세요.
직접 플레이 중 L+R로 메뉴를 열어 빈 슬롯에 저장하고 이동한 뒤 불러오세요.
EXIT TO MENU로 나가서 다시 실행한 뒤 같은 슬롯을 확인하세요.
"""
    if instructions:
        guide = f"NES {edition} {mode}\n{note}\n{instructions}\n"
    with ZipFile(dest/name, 'w', ZIP_DEFLATED, compresslevel=9) as z:
        for n, blob in data.items():
            z.writestr('sd2snes/'+n, blob)
        z.writestr('manifest.json', json.dumps(dict(edition=edition, profile=mode, files=hashes), indent=2))
        z.writestr('README-KO.txt', guide.replace('\n','\r\n').encode('utf-8-sig'))
    with ZipFile(dest/name) as z:
        assert z.testzip() is None and len(z.namelist()) == len(data)+2
        for n, blob in data.items():
            assert z.read('sd2snes/'+n) == blob
    return name, sha((dest/name).read_bytes())


def image():
    selected=inputs(FINAL/TREE)
    base=inputs(OLD/TREE)
    assert base.keys()==selected.keys() and selected==inputs(FINAL/'fit/inputs')
    changed={n for n in selected if selected[n]!=base[n]}
    assert changed=={'rtl/nes.v','nes_native_arbiter165.sv','nes_rom_service.sv','nes_rom_loader.sv',
                     'nes_screen_status151.sv','fxpak_nes_screen137_top.sv','cdc576.sdc',
                     'initial576.sdc','fitter-guidance.sdc'},changed
    assert (FINAL/TREE/'board.sdc').read_bytes()==(OLD/TREE/'board.sdc').read_bytes()
    port_audit()
    # The additional loader guard has its own boot and readback bench.
    # All PPU, frame, arbiter and SPI inputs must match the selected image.
    for root in (NEW,NEW/'phase1',NEW/'phase2'):
        sim=inputs(root/TREE)
        assert selected.keys()==sim.keys()
        assert {n for n in selected if sim[n]!=selected[n]}=={'nes_rom_loader.sv'}
    return program(ARM,FINAL,tree=TREE,filename=IMAGE)


def port_audit():
    # No newly unconstrained pins. READY no longer has the redundant reset
    # cone. Require the same setup and input totals and fewer hold paths.
    before=paths(OLD/'fit')
    after=paths(FINAL/'fit')
    assert ports(FINAL/'fit')==ports(OLD/'fit')
    assert before['Unconstrained Output Port Paths']==[2830,2993]
    assert after==dict(before,**{'Unconstrained Output Port Paths':[2830,2957]})
    return {'base':before,'selected':after}


def consumer():
    with patch.object(movie,'ARM',ARM):
        r=movie.consume(scenes.NEW,1427,['star1600','star2439','star1600'],
                        FINAL/TREE,0x81,OUT/'sink')
    (OUT/'sink/verified.json').write_text(json.dumps(r,indent=2))
    return r


def restore():
    folder=NEW/'phase1'
    log=(folder/'star1600-vsim.log').read_text(errors='replace')
    assert '# PASS SAVE STOP cold LOAD 64 fetches 61440 pixels' in log and '# Errors: 0,' in log
    log=(folder/'checkpoint-vsim.log').read_text(errors='replace')
    assert '# PASS cart SPI 2658 words each way' in log and '# Errors: 0,' in log
    slot=(folder/'star1600-gameplay.bin').read_bytes()
    raw=scenes.ROM.read_bytes()
    assert len(slot)==21264 and not raw[6]&2
    for mode in MODES:
        assert state(0x81,scenes.CRC,len(raw)-16,len(slot),root=ARM,mode=mode,
                     battery_bytes=8192,has_battery=False,header_battery=False,
                     check_lengths=True,gameplay=slot)==slot
    return dict(bytes=len(slot),spi_words=2658,cold_load_fetches=64,pixels=61440,
                linked_state=list(MODES))


def verify_maps(stride):
    rows=load(OUT/f'map{stride}.json')
    assert len(rows)==2*stride
    assert all(x['1426']==x['fast'] and x['scroll']['map']<x['1426']['map'] for x in rows.values())
    totals={trial:{name:sum(r[trial][name] for r in rows.values()) for name in sample}
            for trial,sample in next(iter(rows.values())).items()}
    assert totals['scroll']['warm_frames']==80-4*stride
    return dict(windows_nmi=[[1580,1620],[2419,2459]],stride=stride,frames=80,profiles=list(MODES),
                pixels_each_trial=80*57344,mismatches=0,warm_wire_totals=totals)


def analyze():
    result={}
    for k in (1600,2439):
        key='star'+str(k)
        trace={}
        for phase in ('phase1','phase2'):
            root=NEW/phase
            trace[phase]=pins(key,root)
            log=(root/f'replay-1427-{key}-vsim.log').read_text(errors='replace')
            assert '# PASS replay' in log and '# Errors: 0,' in log
            assert fields(key,OUT=root,edition=1427)==fields(key,OUT=scenes.NEW,edition=1427)
        schedules={}
        for step in (0,2,5):
            keys=[k] if step==0 else [k-2*step,k-step,k]
            tx=list(emit(ARM,'release',keys))[-1][0]
            data=compare(key,tx)
            for item in data['calendars'].values():
                assert item['replies']>0
            baseline=data['calendars']['baseline']
            for phase in ('phase1','phase2'):
                trial=data['calendars'][phase]
                assert trial['replies']>baseline['replies']
                assert all(x['service_clocks']<y['service_clocks']
                           for x,y in zip(trial['starts'],baseline['starts'],strict=True))
            schedules['cold' if not step else 'warm_stride_'+str(step)]=data
        result[key]=dict(words=check_rtl(k),pins=trace,service=schedules)
    (OUT/'supply.json').write_text(json.dumps(result,indent=2))
    return result


def loader():
    result={}
    for case in ('boot-m3','boundary','readback','full-load-ser32'):
        log=(FINAL/(case+'-vsim.log')).read_text(errors='replace')
        assert '# Errors: 0,' in log
        result[case]=next(line[7:] for line in log.splitlines() if line.startswith('# PASS '))
    choices={k:set(v['arguments']) for k,v in load(FINAL/'begin.json').items()}
    assert choices['cs1']==choices['cdx']|choices['s1u'] and len(choices['cs1'])==56
    result['cold_commands']=768
    return result


def package():
    arm=load(ARM/'verified.json')
    assert len(arm['routes'])==10 and arm['spi']['debug']==arm['spi']['release']
    assert all(r['return_to_menu'] and r['debug_and_release'] for r in arm['routes'].values())
    assert all(arm['firmware'][m]==(ARM/m/FIRMWARE).stat().st_size for m in MODES)
    spi=load(NEW/'spi1414/result.json')
    assert len(spi['phases'])==16
    for name,digest in spi['sources'].items():
        if name!='spi1277_tb.sv':assert sha((FINAL/TREE/name).read_bytes())==digest
    pic=load(scenes.OUT/'verified.json')
    assert len(pic)==2 and all(r['status']=='match' and not r['reference_diff'] for r in pic.values())
    sink=load(OUT/'sink/verified.json')
    assert sink['debug']==sink['release'] and len(sink['debug']['final'])==3
    slot=restore()
    supply=analyze()
    maps=[verify_maps(stride) for stride in (2,5)]
    assert load(FINAL/'verified.json')['image_sha256']==sha((FINAL/IMAGE).read_bytes())
    with patch.object(prior,'TRIALS',{TREE:FINAL}):
        updates,checks=prior.verify_boards()
    assert set(updates)=={IMAGE}
    guards=loader()
    HANDOFF.mkdir(exist_ok=True)
    hashes=dict(archive(mode,updates) for mode in MODES)
    (HANDOFF/'SHA256.txt').write_text(''.join(f'{h}  {n}\n' for n,h in hashes.items()))
    info=dict(edition=1427,base=1426,hardware_reference=star_baseline(),hardware_1427=None,
              arm=arm['firmware'],routes=arm['routes'],linked_hz=arm['spi']['debug']['1427']['81'],
              rtl_spi=spi,board=checks,port_audit=port_audit(),loader=guards,slot=slot,pictures=pic,sink=sink,maps=maps,
              supply=supply,archives=hashes)
    (REPO/'analysis/nes-fps1427.json').write_bytes((json.dumps(info,indent=2)+'\n').encode())
    print(hashes)


if __name__=='__main__':
    import sys
    for step in sys.argv[1:] or ['package']:
        {'image':image,'consumer':consumer,'package':package}[step]()
