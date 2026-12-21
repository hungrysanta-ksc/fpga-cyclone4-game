# SPDX-License-Identifier: MIT
"""Check exact inputs, historical slots and game traces before making both SD trees."""
from zipfile import ZipFile
import json
import sys
from prepare_boards1352 import REPO,OUT,PROBES,PRIOR,TREE,NAME,BASE
from test_boards1352 import LARGE,SMALL
from check_boards1351 import IMAGE,RETIRED,run,rom
from package_boards1311 import image,package_pair,passed,sha,decode
from package_boards1320 import paths,ports,timing

def read(p):
    return json.loads(p.read_bytes())


def setup(arm,core):
    fit=image(arm,core,tree=TREE,filename=NAME,chr_sram=True)
    assert ports(LARGE.parent)==ports(core/'fit')==ports(SMALL.parent)
    assert paths(core/'fit')==paths(LARGE.parent)
    assert paths(core/'fit')['Unconstrained Clocks']==[0,0]
    assert (core/TREE/'board.sdc').read_bytes().startswith((LARGE/'board.sdc').read_bytes())
    prior=read(REPO/'analysis/nes-boards1351.json')
    changes=[]
    for f in (core/TREE).rglob('*'):
        if f.is_file():
            rel=f.relative_to(core/TREE)
            if f.read_bytes()!=(BASE/rel).read_bytes():changes.append(rel.as_posix())
    assert set(changes)=={'cart_nrom.sv','nes_native_compact181.sv','nes_native_raster181.sv','sink-program.hex'}
    report=dict(edition=1352,baseline=1351,arm_trial=arm.name,core_trial=core.name,
                installed_images=prior['installed_images'],fit=fit,changes=sorted(changes),
                unconstrained_setup_hold=paths(core/'fit'),hardware_1351='Both boot, three reported scene failures',
                hardware_1352='pending')
    (core/'setup.json').write_text(json.dumps(report,indent=2))
    print(fit['min_slack_ns'],fit['image_bytes'])


def package(arm,core):
    prior=read(REPO/'analysis/nes-boards1351.json')
    report=read(core/'setup.json')
    assert (arm.name,core.name)==(report['arm_trial'],report['core_trial'])
    assert all(report['fit'][k]==v for k,v in timing(core/'fit').items())
    for name,f in [('arm','checks'),('saves','slot-checks'),('routes','routes')]:
        report[name]=read(arm/(f+'.json'))
    assert all(row['changed']==0 and row['images']==36 for row in report['routes'].values())
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report['pictures']={}
    report['irq']={t:passed(core,t+'-irq','vector pair') for t in ('separate','merged','fixed')}
    report['tests']={tag:{k:passed(core,tag+'-'+k if k!='boot' else 'boot-'+tag,'')
                    for k in ('map1160','bounds','boot','shadow1160')} for tag in ('gaiden','z2')}
    for k in ('slot1','slot2','gaiden17'):
        d=read(core/(k+'.json'))
        assert d['ack']['debug']==d['ack']['release'] and len(d['ack']['debug'])==3
        assert d['plans']['debug']==d['plans']['release']
        assert d['plans']['debug']['valid'] and d['plans']['debug']['reconstructed_pixels']==57344
        assert d['debug_reference_diff']==d['release_reference_diff']==0
        if k=='slot1':
            assert d['reference_diff']==2 and d['differing_lines']==[161]
        else:
            assert d['status']=='match',d
        log=(core/('legacy-'+k+'-vsim.log')).read_text(errors='replace')
        d['legacy_capture']=next(line for line in log.splitlines() if line.startswith('# CAPTURE '))
        assert {'slot1':'valid=1','slot2':'errors=0000800','gaiden17':'patcherr=08'}[k] in d['legacy_capture']
        report['pictures'][k]=d
    report['scope']='Replayed PPU pins, snapshot held stable. Linked ARM and three 65816 ACKs per scene with fixture tile payloads. Virtual FatFS, no physical test.'

    target=set(report['installed_images'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=set(),target=target,filename=NAME,expected_count=36)
    for mode,item in report['archives'].items():
        assert item['images']==36
        with ZipFile(OUT/'handoff'/item['zip']) as z:
            assert not any('RESTORE' in k.upper() for k in z.namelist())
            files=set(json.loads(z.read('manifest.json'))['files'])
            assert not files&RETIRED
            if mode!='release':continue
            for key,chip in [('gaiden',0xb8),('z2',0xb9)]:
                args=dict(raw=rom(key).read_bytes(),image=IMAGE)
                assert run(chip,arm,1,installed=files,**args)['menu_released']
                assert run(chip,arm,1,installed=(files|RETIRED)-{NAME},**args)['rejected_before_start']
    (REPO/'analysis/nes-boards1352.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    for action in sys.argv[3:]:
        {'setup':setup,'package':package}[action](*(OUT/t for t in sys.argv[1:3]))
