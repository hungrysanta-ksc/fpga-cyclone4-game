"""Verify display-only changes on the stage-2 controls before SD packaging."""
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile
import check_cart_stage1057 as stage
from package_boards1311 import image,package_pair,passed,timing
from package_boards1313 import save_pair,check,menu,REPO,PROBES
from test_boards1315 import stable,monitor
from test_boards1316 import OUT,BASE,PRIOR,NEW,OLD
from test_boards1312 import rom
from check_boards1316 import frame,physical
from package_boards1313 import controls


def verify(arm,core):
    sim=OUT/'trial01'
    prior=json.loads((REPO/'analysis/nes-boards1315.json').read_bytes())
    report=dict(edition=1316,baseline=1315,arm=json.loads((arm/'checks.json').read_bytes()),
                fit=json.loads((core/'verified.json').read_bytes()),installed_images=prior['installed_images'])
    assert all(report['fit'][k]==v for k,v in timing(core/'fit').items())
    summary=(core/'fit/board.sta.rpt').read_text(errors='replace').split('; Unconstrained Paths Summary')[1]
    rows={}
    for line in summary.split('; Clock Status Summary')[0].splitlines():
        cols=[v.strip() for v in line.split(';') if v.strip()]
        if len(cols)==3 and cols[1].isdigit() and cols[2].isdigit():
            rows[cols[0]]=list(map(int,cols[1:]))
    assert rows==prior['unconstrained_setup_hold']
    report['unconstrained_setup_hold']=rows
    before=OUT/'base'
    changes=[]
    for f in (BASE/'m4v').rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(BASE)
        assert f.read_bytes()==(before/rel).read_bytes()
        if f.read_bytes()!=(core/rel).read_bytes():changes.append(rel.as_posix())
    report['rtl_changes']=sorted(changes)
    assert set(changes)=={'m4v/nes_native_frame201.sv','m4v/nes_native_raster181.sv'}
    for f in (sim/'m4v').rglob('*'):
        if f.is_file() and f.name!='nes_native_raster181.sv':
            assert f.read_bytes()==(core/f.relative_to(sim)).read_bytes()
    trace=(OUT/'resume.trace').read_bytes()
    raw=(OUT/'scroll.trace').read_bytes()
    assert trace.count(b'END_NMI')==199 and raw.startswith(trace)
    writes=[list(map(int,v.split())) for v in raw[len(trace):].splitlines()]
    wave=[r for r in writes if 126<=r[1]<=142]
    assert len(writes)==7128 and len(wave)==6732 and min(v[2] for v in wave)==204
    assert {v[0] for v in wave}==set(range(202,400))
    report['scroll']=dict(reference=199,frames=len({v[0] for v in wave}),writes=len(wave),
                          earliest=min(v[2] for v in wave),latest=max(v[2] for v in wave))
    report['monitor_cases']=monitor(core)
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        for tag in ('progress','game-last','frame','stop'):
            assert (f'nes-{tag}-debug1316'.encode() in fw)==(mode=='debug')
        assert b'debug1315' not in fw
    report['menu']={k:next(line for line in (arm/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    report['slot']=physical(arm)
    saved=(sim/'f310-gameplay.bin').read_bytes()
    assert len(saved)==21264
    save_pair(arm,0x98,rom('dec').read_bytes(),False,saved,baseline=PRIOR/'trial01')
    report['save']=passed(sim,'f310','SAVE STOP cold LOAD 64 fetches 61440 pixels')
    report['slot_1315_1316_both_directions']=True
    report['frames']={}
    for key in (*NEW,'f310',*OLD):
        src=before if key in NEW else sim if key=='f310' else BASE
        assert (core/(key+'-pins.txt')).read_bytes()==(src/(key+'-pins.txt')).read_bytes()
        log='replay-1316-'+key
        result=frame(core,arm,key)
        if key in NEW:
            assert passed(before,log,'replay normal=').endswith('valid=0')
            assert 'errors=0000000 patcherr=08' in (before/(log+'-vsim.log')).read_text(errors='replace')
            result['before']='patcherr=08'
            assert len(result['rows'])>7
        if key in OLD:assert result['arm']['debug']['reconstructed_mismatches']==0
        result['after']=passed(core,log,'replay normal=')
        assert result['after'].endswith('valid=1')
        if key!='f372':assert result['arm']['debug']['verified_raw_pixels']==1792
        report['frames'][key]=result
    report['guards']={}
    for key in ('sprite','clip','left','early','mask','edge'):
        log='replay-1316-'+key
        result=passed(core,log,'replay normal=')
        if key=='edge':
            assert result.endswith('valid=1') and 'raw=7' in result
        else:
            assert 'errors=0000000 patcherr=08' in (core/(log+'-vsim.log')).read_text(errors='replace')
            assert result.endswith('valid=0')
        report['guards'][key]=result
    report['controls']=controls(core,arm,edition=1316,encode=stable)
    report['scope']='199 Mesen NMIs, right from imported generation 5. Four selected checkpoints replayed through the collector and linked ARM with per-line scroll approximation only after the raw limit. The hardware output itself and FPS are unmeasured.'
    return prior,report


def package(arm,core):
    prior,report=verify(arm,core)
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=set(),target=set(prior['installed_images']),filename='nes-m4v.bi3',expected_count=64)
    for meta in report['archives'].values():
        with ZipFile(OUT/'handoff'/meta['zip']) as z:
            assert len(z.namelist())==len(json.loads(z.read('manifest.json'))['files'])+2
            assert not any('RESTORE' in k.upper() for k in z.namelist())
    (REPO/'analysis/nes-boards1316.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['check','menu','image','package']:
        if action=='check':check(arm,1316)
        elif action=='menu':menu(arm,['m4v'],settle=True,client_root=PROBES)
        elif action=='image':print(image(arm,core,tree='m4v',filename='nes-m4v.bi3'))
        elif action=='package':package(arm,core)
        else:raise ValueError(action)
