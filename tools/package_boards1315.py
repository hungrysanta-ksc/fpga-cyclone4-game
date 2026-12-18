"""Verify display-only changes on the stage-2 controls before SD packaging."""
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile
import check_cart_stage1057 as stage
from package_boards1311 import image,package_pair,passed,timing
from package_boards1313 import save_pair,check,menu,REPO,PROBES
from test_boards1315 import OUT,BASE,PRIOR,stable,monitor
from test_boards1312 import rom
from check_boards1315 import frame,physical
from package_boards1313 import controls


def unchanged(before,after,key):
    a=(before/(key+'-pins.txt')).read_bytes().splitlines()
    b=(after/(key+'-pins.txt')).read_bytes().splitlines()
    assert len(a)==len(b)==77151
    for line,other in zip(a,b):
        g,s,r,x,c=line.split()
        v,t,y,d,z=other.split()
        assert (g,r,x,c)==(v,y,d,z) and s[:-207]==t[:-207] and s[-204:]==t[-204:]


def offsets(root,key,old):
    rows=set()
    for line in (root/(key+'-pins.txt')).read_bytes().splitlines():
        _,b,y,x,_=line.split()
        y,x=int(y,16),int(x,16)
        if not 8<=y<232:continue
        fine=int(b[-207:-204],2)
        if x==1:start=fine if old else 0
        if 2<=x<=256 and fine!=start:rows.add(y)
    return sorted(rows)


def verify(arm,core):
    sim=OUT/'trial01'
    prior=json.loads((REPO/'analysis/nes-boards1314.json').read_bytes())
    report=dict(edition=1315,baseline=1314,arm=json.loads((arm/'checks.json').read_bytes()),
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
    downstream={'m4v/'+f for f in ('fxpak_nes_screen137_top.sv','nes_native_frame201.sv','nes_native_raster181.sv')}
    assert set(changes)==downstream|{'m4v/rtl/ppu.sv'}
    assert {p.relative_to(sim).as_posix() for p in (sim/'m4v').rglob('*') if p.is_file() and
            p.read_bytes()!=(core/p.relative_to(sim)).read_bytes()}==downstream
    report['monitor_cases']=monitor(core)
    for mode in ('debug','release'):
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        for tag in ('progress','game-last','frame','stop'):
            assert (f'nes-{tag}-debug1315'.encode() in fw)==(mode=='debug')
        assert b'debug1314' not in fw
    report['menu']={k:next(line for line in (arm/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    report['slot']=physical(arm)
    saved=(before/'f295-gameplay.bin').read_bytes()
    assert len(saved)==21264
    save_pair(arm,0x98,rom('dec').read_bytes(),False,saved,baseline=PRIOR/'trial01')
    report['stage_save_1314']=passed(before,'f295','SAVE STOP cold LOAD 64 fetches 61440 pixels')
    report['stage_save_1314_1315_both_directions']=True
    report['frames']={}
    for key in ('f240','f295','f370','f260','f480','f372','f339'):
        replay=core
        if key!='f339':assert (sim/(key+'-pins.txt')).read_bytes()==(core/(key+'-pins.txt')).read_bytes()
        old=before if key in ('f240','f295','f370') else BASE
        if key not in ('f260','f339'):unchanged(old,replay,key)
        log='replay-1315-'+key
        result=frame(replay,arm,key)
        assert len(result['arm'])==2 and result['arm']['debug']==result['arm']['release']
        assert all(p['valid'] and not p['reconstructed_mismatches'] for p in result['arm'].values())
        if old==before:
            result['old_fine_change_rows']=offsets(before,key,True)
            result['new_mismatch_rows']=offsets(replay,key,False)
            assert len(result['old_fine_change_rows'])>7 and len(result['new_mismatch_rows'])==7
            assert passed(before,log,'replay normal=').endswith('valid=0')
            assert 'errors=0000000 patcherr=08' in (before/(log+'-vsim.log')).read_text(errors='replace')
            result['before']='patcherr=08'
        result['after']=passed(replay,log,'replay normal=')
        if key=='f260':
            assert 'patcherr=08' in (sim/(log+'-vsim.log')).read_text(errors='replace')
            result['bg_only']='patcherr=08'
        assert result['after'].endswith('valid=1')
        if key!='f372':assert result['arm']['debug']['verified_raw_pixels']==1792
        report['frames'][key]=result
    report['guards']={}
    for key in ('sprite','clip','left'):
        log='replay-1315-'+key
        assert 'errors=0000000 patcherr=08' in (core/(log+'-vsim.log')).read_text(errors='replace')
        assert passed(core,log,'replay normal=').endswith('valid=0')
        report['guards'][key]='eighth raw row rejected'
    report['controls']=controls(core,arm,edition=1315,encode=stable)
    report['scope']='Right and jump from imported stage slot in Mesen. Individual NMI checkpoints in Questa and linked ARM reconstruction. f260 uses the alternate button. Other game controls replay fixed fine X at collector input. Not continuous hardware playback.'
    return prior,report


def package(arm,core):
    prior,report=verify(arm,core)
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=set(),target=set(prior['installed_images']),filename='nes-m4v.bi3',expected_count=64)
    for meta in report['archives'].values():
        with ZipFile(OUT/'handoff'/meta['zip']) as z:
            assert len(z.namelist())==len(json.loads(z.read('manifest.json'))['files'])+2
            assert not any('RESTORE' in k.upper() for k in z.namelist())
    (REPO/'analysis/nes-boards1315.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['check','menu','image','package']:
        if action=='check':check(arm,1315)
        elif action=='menu':menu(arm,['m4v'],settle=True,client_root=PROBES)
        elif action=='image':print(image(arm,core,tree='m4v',filename='nes-m4v.bi3'))
        elif action=='package':package(arm,core)
        else:raise ValueError(action)
