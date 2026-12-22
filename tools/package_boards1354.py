# SPDX-License-Identifier: MIT
"""Validate the fitted input tree and both ARM links before distributing 35 boards."""
import json
import sys
from zipfile import ZipFile
from prepare_boards1354 import REPO,OUT,PRIOR,TREE,NAME,EEP,FCG
from check_boards1354 import IMAGE,RETIRED,run,rom,GAMES,CARTS
from package_boards1311 import image,package_pair,passed,sha,decode
from package_boards1320 import paths,ports,timing


def read(p):
    return json.loads(p.read_bytes())


def setup(arm,core):
    fit=image(arm,core,tree=TREE,filename=NAME)
    assert ports(FCG.parent)==ports(core/'fit')
    assert paths(core/'fit')==paths(FCG.parent)
    assert (core/TREE/'board.sdc').read_bytes().startswith((FCG/'board.sdc').read_bytes())
    assert (FCG/'board.sdc').read_bytes().startswith((EEP/'board.sdc').read_bytes())
    prior=read(REPO/'analysis/nes-boards1352.json')
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        retired={}
        for name,old in [('nes-b16e.bi3',EEP),('nes-f16.bi3',FCG)]:
            raw=z.read('sd2snes/'+name)
            assert decode(raw)==(old.parent/'board.rbf').read_bytes()
            retired[name]=len(raw)
    assert set(retired)==RETIRED
    changes=[]
    for f in (core/TREE).rglob('*'):
        if f.is_file():
            rel=f.relative_to(core/TREE)
            if f.read_bytes()!=(FCG/rel).read_bytes():changes.append(rel.as_posix())
    assert set(changes)=={'board.sdc','cart_nrom.sv','nes_live_joint.sv',
        'nes_probe.sv','nes_rom_spi.sv','nes_spi_boot.sv','rtl/nes.v'}
    report=dict(edition=1354,baseline=1352,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted((set(prior['installed_images'])-RETIRED)|{NAME}),
                fit=fit,rtl_changes_vs_f16=sorted(changes),unconstrained_setup_hold=paths(core/'fit'),
                storage=dict(retired_bytes=retired,shared_bytes=fit['image_bytes']),
                hardware_1352='Gaiden opening, Z2 command and battle confirmed',hardware_1354='pending')
    (core/'setup.json').write_text(json.dumps(report,indent=2))
    print(report['storage'])


def package(arm,core):
    prior=read(REPO/'analysis/nes-boards1352.json')
    report=read(core/'setup.json')
    assert (arm.name,core.name)==(report['arm_trial'],report['core_trial'])
    assert all(report['fit'][k]==v for k,v in timing(core/'fit').items())
    report.update(arm=read(arm/'checks.json'),saves=read(arm/'slot-checks.json'),
                  recent=read(arm/'recent.json'),geometry=read(arm/'geometry.json'),routes=read(arm/'routes.json'))
    assert report['arm']['debug']['ids']==report['arm']['release']['ids']==prior['arm']['debug']['ids']
    assert all(v['images']==35 and v['changed']==4 for v in report['routes'].values())
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report['reselect']=read(arm/'reselect.json')
    assert [r['board'] for r in report['reselect']]==[0xac,0xab,0xaa,0xa9,0xaa]
    report['cases']={}
    for game,(name,crc) in GAMES.items():
        key=game if game=='z3' else game+'16'
        chip,p,c,_=CARTS[name]
        stage=dict(loader=passed(core,'loader-'+name,f'{TREE} {(1<<p)+(1<<c):08x}'),
                   differential=passed(core,'diff-'+name,'old/new cart outputs'),
                   registers=passed(core,'registers-'+name,'Bandai'),
                   restore=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                   spi=passed(core,key+'-checkpoint','cart SPI'),**read(arm/(game+'-picture.json')))
        assert (core/(key+'-vsim.log')).read_text(errors='replace').count('visible pixels=61440')==3
        save=report['saves'][game]
        assert save['bidirectional'] and save['crc32']==f'{crc:08x}'
        assert sha((core/(key+'-gameplay.bin')).read_bytes())==save['gameplay_payload']
        assert sha((core/(key+'-pins.txt')).read_bytes())==stage['picture']['pin_sha256']
        for mode in ('debug','release'):
            assert stage['final_ack'][mode+'-legacy']==stage['final_ack'][mode+'-merged']
        report['cases'][game]=stage
    report['frieza']=read(arm/'battle-picture.json')
    assert report['frieza']['picture']['pin_sha256']==sha((core/'battle-pins.txt').read_bytes())
    report['scope']='Three gameplay NMI samples with SAVE STOP cold LOAD, linked ARM planner, separate 65816 packet replay with fixture tiles and virtual FatFS. Z3 retains the same 18 Mesen pixel differences as 1142. Additional Frieza pin replay and legacy battle slot retain 1143 pin hash and 24 Mesen pixel differences. No physical FPS claim.'
    target=set(report['installed_images'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=35)
    for mode,item in report['archives'].items():
        assert item['saved_bytes']==sum(report['storage']['retired_bytes'].values())-report['fit']['image_bytes']
        with ZipFile(OUT/'handoff'/item['zip']) as z:
            assert not any('RESTORE' in k.upper() for k in z.namelist())
            files=set(json.loads(z.read('manifest.json'))['files'])
            assert not files&RETIRED
            if mode!='release':continue
            for key,(name,_) in GAMES.items():
                chip=CARTS[name][0]
                args=dict(raw=rom(key).read_bytes(),image=IMAGE)
                assert run(chip,arm,1,installed=files,**args)['menu_released']
                assert run(chip,arm,1,installed=(files|RETIRED)-{NAME},**args)['rejected_before_start']
    (REPO/'analysis/nes-boards1354.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    for action in sys.argv[3:]:
        {'setup':setup,'package':package}[action](*(OUT/t for t in sys.argv[1:3]))
