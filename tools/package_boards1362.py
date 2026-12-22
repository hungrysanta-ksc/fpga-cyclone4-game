# SPDX-License-Identifier: MIT
"""Bind simulation inputs, the fitted VRC board, both links, and the delivered ZIPs."""
import json,sys
from pathlib import Path
from zipfile import ZipFile
from package_boards1311 import passed,sha,decode,package_pair
from package_boards1320 import timing,paths,ports
from check_boards1362 import PREV,TARGET,RETIRED,IMAGE
from play_boards1362 import *
from picture_boards1362 import WATER,KEYS

def read(path):
    return json.loads(path.read_bytes())

def inputs(d):
    return {p.relative_to(d).as_posix():sha(p.read_bytes()) for p in d.rglob('*') if p.is_file()}

def read_setup(summary):
    reports=summary.read_text(errors='replace').split("Type  : ")[1:]
    return min(float(group.split("Slack : ")[1].split()[0]) for group in reports if " Model Setup " in group)

def audit(arm,core,play):
    r=dict(edition=1362,baseline=1361,core_trial=core.name,arm_trial=arm.name,
           installed_images=sorted(TARGET),review=read(OUT/'review.json'),
           fit=read(core/'verified.json'),arm=read(arm/'checks.json'),
           geometry=read(arm/'geometry.json'),recent=read(arm/'recent.json'),reselect=read(arm/'reselect.json'))
    assert all(r['fit'][k]==v for k,v in timing(core/'fit').items())
    assert paths(core/'fit')==paths(FOUR.parent/'fit')
    assert ports(core/'fit')==ports(FOUR.parent/'fit')
    r['unconstrained_setup_hold']=paths(core/'fit')
    now=inputs(core/TREE)
    assert now==inputs(core/'fit/inputs')
    first=inputs(play/TREE)
    delta=[k for k in first.keys()|now.keys() if first.get(k)!=now.get(k)]
    # The M2, IRQ, gameplay checkpoint, ROM loader and collector benches do
    # not instantiate the SPI boot shifter. Repeat its complete suite on the FIT inputs.
    assert delta in ([],['nes_rom_spi.sv'])
    setup=read_setup(play/'fit/board.sta.summary') if delta else None
    if delta:
        assert first==inputs(play/'fit/inputs') and setup==-0.091
    r['fitted_sources']=dict(count=len(now),sha256=sha(json.dumps(now,sort_keys=True).encode()),
        gameplay=play.name,changes_since_gameplay=delta,first_setup_ns=setup)
    if play.name=='trial01' and core.name.startswith('trial') and int(core.name[5:])>=4:
        failed=OUT/'trial02'
        assert 'Fatal: state b1/00 count 40000' in (failed/'boot-v23s-vsim.log').read_text(errors='replace')
        spi=Path(TREE)/'nes_rom_spi.sv'
        assert (failed/spi).read_bytes().replace(b'snapshot[46:39]',b'snapshot[48:41]')==(OUT/'trial03'/spi).read_bytes()
        r['rejected_boot']=dict(trial='trial02',profile='v23s',reason='status byte shifted by two positions')
        assert read_setup(OUT/'trial03/fit/board.sta.summary')==-0.106
        r['rejected_setup']=dict(trial='trial03',setup_ns=-0.106,endpoint='saved_flags[2]')
    r['retired_bytes']={}
    with ZipFile(PRIOR/'handoff'/PREV['archives']['release']['zip']) as z:
        for n,b,rbf in [('v4r',FOUR,FOUR.parent/'fit/board.rbf'),('vrc7b',SEVEN,SEVEN.parent/'board.rbf')]:
            blob=z.read('sd2snes/nes-'+n+'.bi3')
            assert decode(blob)==rbf.read_bytes()
            r['retired_bytes'][n]=len(blob)
            assert (b/'sink-program.hex').read_bytes()==(core/TREE/'sink-program.hex').read_bytes()
    for mode in ('debug','release'):
        assert r['arm'][mode]['routes']==dict(accepted=114,unsupported_headers=3,changed=6,images=29)
        assert r['arm'][mode]['ids']==PREV['arm'][mode]['ids']
        assert r['geometry'][mode]==353 and r['recent'][mode]['recent']
    assert r['arm']['variants']==20
    assert [v['game'] for v in r['reselect']]==['tiny2',*four.GAMES,'tiny2']
    r['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                          if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    r['writes']={n:passed(play,'full-load-'+n,f'{count} writes, address chip lane data and 64 clocks')
                 for n,count in [('v23s',262144),('v23l',524288)]}
    return r

def verify(arm,core,play):
    r=audit(arm,core,play)
    r['status']=passed(core,'status','status 1024 coherent flag replies')
    r['boundary']=passed(core,'boundary','dual-clock geometry 45 starts 45 retained resumes 45 revoked restarts')
    r['addresses']=passed(core,'addresses','786432 loader and independent readback offsets')
    r['profiles']={n:dict(debug=arg,release=arg+1,board=CARTS[n][0],
                          boot=passed(core,'boot-'+n,'1362 debug and fast boot'),
                          registers=passed(core,'registers-'+n,'VRC short='),
                          comparison=passed(core,'diff-'+n,'differential 32768 cycles')) for n,arg in BEGIN.items()}
    assert all('341 phases' in item['registers'] for item in r['profiles'].values())
    r['saves']=read(arm/'slot-checks.json')
    r['streams']={}
    r['cases']={}
    previous=read(REPO/'analysis/nes-boards1349.json')
    original=read(REPO/'analysis/nes-cart1150.json')
    for game,scene in SAMPLES.items():
        stream=passed(core if game=='tiny2' else play,'stream-'+game,'VRC stream writes=')
        r['streams'][game]=stream
        saved=r['saves'][game]
        assert saved['bidirectional'] and saved['wrong_geometry_rejected']
        assert saved['gameplay_payload']==sha((play/(scene+'-gameplay.bin')).read_bytes())
        assert saved['gameplay_payload']==(original['gameplay_roundtrips'][0]['saved_sha256'] if game=='tiny2'
                                          else previous['saves'][game]['gameplay_payload'])
        case=dict(cold=passed(play,game,'pin capture'),raster=passed(play,'replay-1349-'+game,'replay'))
        if game in ('tiny2','tmnt','gradius'):
            case.update(restore=passed(play,scene,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                        spi=passed(play,scene+'-checkpoint','cart SPI'))
        else:
            assert (play/(scene+'-pins.txt')).read_bytes()==(four.OUT/'trial01'/(scene+'-pins.txt')).read_bytes()
            case['replayed_from']=1349
        r['cases'][game]=case
    r['mapper_writes']=sum(int(s.split('writes=')[1].split()[0]) for s in r['streams'].values())
    r['snapshots']=sum(int(s.split('snapshots=')[1]) for s in r['streams'].values())
    assert r['snapshots']==1437 and r['mapper_writes']==2767220
    r['pictures']={}
    for key in KEYS:
        row=read(arm/(key+'-picture.json'))
        pic=row['picture']
        assert pic['pin_sha256']==sha((play/(key+'-pins.txt')).read_bytes())
        assert pic['status'] in ('match','reference_diff')
        assert all(v['reconstructed_pixels']==57344 and not v['reconstructed_mismatches'] for v in pic['plans'].values())
        if key in SAMPLES.values() or key==WATER[0]:
            for m in ('debug','release'):
                assert row['ack'][m+'-prior']==row['ack'][m+'-merged']
        r['pictures'][key]=row
    r['edge']=passed(play,'edge-gradius18','replay')
    r['scope']='Mesen mapper writes and sampled states. No IRQ timing inferred between writes. Independent IRQ phase tests. Three fresh gameplay checkpoints and three captured VRC4 slot replays. ARM virtual SD and 65816 fixed tile delivery. Physical test and FPS pending.'
    return r

def pack(arm,core,play):
    r=verify(arm,core,play)
    package_pair(arm,core,r,work=OUT,source=PRIOR,archives=PREV['archives'],retired=RETIRED,
                 target=TARGET,filename=NAME,expected_count=29)
    for mode,item in r['archives'].items():
        assert item['saved_bytes']==sum(r['retired_bytes'].values())-r['fit']['image_bytes']
        with ZipFile(OUT/'handoff'/item['zip']) as z:
            with ZipFile(PRIOR/'handoff'/PREV['archives'][mode]['zip']) as old:
                common=TARGET-{NAME}
                assert len(common)==28 and all(z.read('sd2snes/'+k)==old.read('sd2snes/'+k) for k in common)
            assert not any('RESTORE' in k.upper() for k in z.namelist())
            files=set(json.loads(z.read('manifest.json'))['files'])
            assert not files&RETIRED and sorted(files)==r['arm']['files']
    (REPO/'analysis/nes-boards1362.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])

if __name__=='__main__':
    arm,core,play=[OUT/k for k in sys.argv[1:4]]
    if 'audit' in sys.argv[4:]:print(audit(arm,core,play)['fitted_sources'])
    else:pack(arm,core,play)
