"""Verify display-only changes on the stage-2 controls before SD packaging."""
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile
import check_cart_stage1057 as stage
from package_boards1311 import image,package_pair,passed,sha,timing
from package_boards1313 import physical,save_pair,check,menu,REPO,PROBES
from test_boards1314 import OUT,BASE,PRIOR
from test_boards1312 import rom
from check_boards1314 import frame
from package_boards1313 import controls,frame as previous_frame


def verify(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1313.json').read_bytes())
    report=dict(edition=1314,baseline=1313,arm=json.loads((arm/'checks.json').read_bytes()),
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
    assert sorted(changes)==['m4v/nes_native_frame201.sv','m4v/nes_native_planes165.sv','m4v/nes_native_raster181.sv']
    report['menu']={k:next(line for line in (arm/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    report['slot']=physical(arm)
    saved=(before/'f530-gameplay.bin').read_bytes()
    assert len(saved)==21264
    save_pair(arm,0x98,rom('dec').read_bytes(),False,saved,baseline=PRIOR/'trial03')
    report['stage_save']=passed(before,'f530','SAVE STOP cold LOAD 64 fetches 61440 pixels')
    report['frames']={}
    for key in ('f480','f530','f830'):
        raw=(before/(key+'-pins.txt')).read_bytes()
        assert raw==(core/(key+'-pins.txt')).read_bytes()
        log='replay-1314-'+key
        assert passed(before,log,'replay normal=').endswith('valid=0')
        assert 'errors=0000000 patcherr=08' in (before/(log+'-vsim.log')).read_text(errors='replace')
        result=frame(core,arm,key)
        assert all(p['valid'] and not p['reconstructed_mismatches'] for p in result['arm'].values()) and len(result['arm'])==2
        result['before']='patcherr=08'
        result['after']=passed(core,log,'replay normal=')
        assert 'raw=7' in result['after'] and result['after'].endswith('valid=1')
        report['frames'][key]=result
    report['guards']={}
    for key in ('sprite','clip'):
        log='replay-1314-'+key
        assert 'errors=0000000 patcherr=08' in (core/(log+'-vsim.log')).read_text(errors='replace')
        assert passed(core,log,'replay normal=').endswith('valid=0')
        report['guards'][key]='eighth raw row rejected'
    # Empty mask edges can now use normal BG rows in earlier scenes too.
    # Test the pixels on both links, including any such changed records.
    report['controls']=controls(core,arm,edition=1314)
    for key in ('roundtrip','f372'):
        report['controls'][key]=previous_frame(core,key,arm,edition=1314)
    for key in ('roundtrip','f372','gun','dec','wood'):
        assert (BASE/(key+'-pins.txt')).read_bytes()==(core/(key+'-pins.txt')).read_bytes()
        def words(root,edition):
            log=root/f'replay-{edition}-{key}-vsim.log'
            return [x for x in log.read_bytes().splitlines() if x.startswith(b'# WORD ')]
        data=words(core,1314)
        assert data
        report['controls'][key]['same_records']=data==words(BASE,1313)
    report['scope']='A presses in Mesen from the imported slot. Individual NMI checkpoints, unchanged PPU pins and linked ARM reconstruction. Mesen RGB differences counted separately. No continuous console or performance measurement.'
    return prior,report


def package(arm,core):
    prior,report=verify(arm,core)
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=set(),target=set(prior['installed_images']),filename='nes-m4v.bi3',expected_count=64)
    for meta in report['archives'].values():
        with ZipFile(OUT/'handoff'/meta['zip']) as z:
            assert len(z.namelist())==len(json.loads(z.read('manifest.json'))['files'])+2
            assert not any('RESTORE' in k.upper() for k in z.namelist())
    (REPO/'analysis/nes-boards1314.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['check','menu','image','package']:
        if action=='check':check(arm,1314)
        elif action=='menu':menu(arm,['m4v'],settle=True,client_root=PROBES)
        elif action=='image':print(image(arm,core,tree='m4v',filename='nes-m4v.bi3'))
        elif action=='package':package(arm,core)
        else:raise ValueError(action)
