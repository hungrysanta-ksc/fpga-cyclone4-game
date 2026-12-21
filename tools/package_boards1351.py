# SPDX-License-Identifier: MIT
"""Check exact inputs, historical slots and game traces before making both SD trees."""
from zipfile import ZipFile
import json
import sys
from prepare_boards1351 import REPO,OUT,PROBES,PRIOR,TREE,NAME,LARGE,SMALL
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
    prior=read(REPO/'analysis/nes-boards1350.json')
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        retired={}
        for name,old in [('nes-m5g.bi3',SMALL),('nes-m5p.bi3',LARGE)]:
            raw=z.read('sd2snes/'+name)
            assert decode(raw)==(old.parent/'board.rbf').read_bytes()
            retired[name]=len(raw)
    assert set(retired)==RETIRED
    changes=[]
    for f in (core/TREE).rglob('*'):
        if f.is_file():
            rel=f.relative_to(core/TREE)
            if f.read_bytes()!=(LARGE/rel).read_bytes():changes.append(rel.as_posix())
    assert set(changes)=={'board.sdc','cart_nrom.sv','nes_checkpoint_spi.sv','nes_live_joint.sv',
        'nes_probe.sv','nes_rom_spi.sv','nes_spi_boot.sv','rtl/nes.v','rtl/savestates.vhd'}
    report=dict(edition=1351,baseline=1350,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted((set(prior['installed_images'])-RETIRED)|{NAME}),
                fit=fit,rtl_changes=sorted(changes),unconstrained_setup_hold=paths(core/'fit'),
                storage=dict(retired_bytes=retired,shared_bytes=fit['image_bytes']),
                hardware_1350_tmnt_stage2=True,hardware_1351='pending')
    (core/'setup.json').write_text(json.dumps(report,indent=2))
    print(report['storage'])


def package(arm,core):
    prior=read(REPO/'analysis/nes-boards1350.json')
    report=read(core/'setup.json')
    assert (arm.name,core.name)==(report['arm_trial'],report['core_trial'])
    assert all(report['fit'][k]==v for k,v in timing(core/'fit').items())
    for f in (core/TREE).rglob('*'):
        if f.is_file():assert f.read_bytes()==(core/'fit/inputs'/f.relative_to(core/TREE)).read_bytes()
    report.update(arm=read(arm/'checks.json'),saves=read(arm/'slot-checks.json'),pictures=read(arm/'pictures.json'),
                  recent=read(arm/'recent.json'),geometry=read(arm/'geometry.json'),file_choices=read(arm/'routes.json'))
    assert report['arm']['debug']['ids']==report['arm']['release']['ids']==prior['arm']['debug']['ids']
    assert all(v['images']==36 and v['changed']==2 for v in report['file_choices'].values())
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report['cases']={}
    old=PROBES/'nes-cart1160'
    for tag in ('gaiden','z2'):
        stage={name:passed(core,tag+'-'+name,'') for name in ('map1160','walker1160','shadow1160','bounds')}
        stage['boot']=passed(core,'boot-'+tag,'1153')
        key=tag+'30'
        stage['gameplay']=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels')
        assert (core/(key+'-vsim.log')).read_text(errors='replace').count('visible pixels=61440')==3
        save=report['saves'][tag]
        assert save['wrong_ram_size_rejected'] and save['rejected_short_by']==[1,8192]
        picture=report['pictures'][tag]['picture']
        for suffix,digest in [('-gameplay.bin',save['gameplay_payload']),('-pins.txt',picture['pin_sha256'])]:
            data=(core/(key+suffix)).read_bytes()
            assert sha(data)==digest and data==(old/(key+suffix)).read_bytes()
        assert picture['status']=='match' and picture['reference_diff']==0
        report['cases'][tag]=stage
    report['scope']='Post-start NMI 1800 replays. Same pins and slot as separate boards. ARM planner and 65816 packet fixture checks separate. Virtual FatFS. No hardware timing or FPS claim.'
    target=set(report['installed_images'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=36)
    for mode,item in report['archives'].items():
        assert item['saved_bytes']==sum(report['storage']['retired_bytes'].values())-report['fit']['image_bytes']
        with ZipFile(OUT/'handoff'/item['zip']) as z:
            assert not any('RESTORE' in k.upper() for k in z.namelist())
            files=set(json.loads(z.read('manifest.json'))['files'])
            assert not files&RETIRED
            if mode!='release':continue
            for key,chip in [('gaiden',0xb8),('z2',0xb9)]:
                args=dict(raw=rom(key).read_bytes(),image=IMAGE)
                assert run(chip,arm,1,installed=files,**args)['menu_released']
                assert run(chip,arm,1,installed=(files|RETIRED)-{NAME},**args)['rejected_before_start']
    (REPO/'analysis/nes-boards1351.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    for action in sys.argv[3:]:
        {'setup':setup,'package':package}[action](*(OUT/t for t in sys.argv[1:3]))
