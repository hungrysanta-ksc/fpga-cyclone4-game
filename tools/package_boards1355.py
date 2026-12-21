# SPDX-License-Identifier: MIT
"""Validate the fitted input tree and both ARM links before distributing 34 boards."""
import json
import sys
from zipfile import ZipFile
from prepare_boards1355 import REPO,OUT,PRIOR,TREE,NAME,LARGE,SMALL
from test_boards1355 import SAMPLES
from check_boards1355 import IMAGE,RETIRED,run,rom,GAMES,CARTS
from package_boards1311 import image,package_pair,passed,sha,decode
from package_boards1320 import paths,ports,timing


def read(p):
    return json.loads(p.read_bytes())


def setup(arm,core):
    fit=image(arm,core,tree=TREE,filename=NAME)
    # Regenerate both original reports and bind them to the shipped RBFs.
    baseline={}
    current=paths(core/'fit')
    for board,src in [('m21',LARGE),('vrc2a',SMALL)]:
        ref=OUT/('ref-'+board)
        old=paths(ref)
        assert (ref/'board.rbf').read_bytes()==(src.parent/'board.rbf').read_bytes()
        assert all(a<=b for a,b in zip(ports(core/'fit'),ports(ref)))
        assert all(len(current[k])==len(v) and all(a<=b for a,b in zip(current[k],v)) for k,v in old.items())
        baseline[board]=dict(fit=timing(ref),unconstrained_setup_hold=old,rbf=sha((ref/'board.rbf').read_bytes()))
    assert paths(core/'fit')['Unconstrained Clocks']==[0,0]
    assert (core/TREE/'board.sdc').read_bytes().startswith((SMALL/'board.sdc').read_bytes())
    assert (SMALL/'board.sdc').read_bytes().startswith((LARGE/'board.sdc').read_bytes())
    prior=read(REPO/'analysis/nes-boards1354.json')
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        retired={}
        for name,old in [('nes-m21.bi3',LARGE),('nes-vrc2a.bi3',SMALL)]:
            raw=z.read('sd2snes/'+name)
            assert decode(raw)==(old.parent/'board.rbf').read_bytes()
            retired[name]=len(raw)
    assert set(retired)==RETIRED
    changes=[]
    for f in (core/TREE).rglob('*'):
        if f.is_file():
            rel=f.relative_to(core/TREE)
            if f.read_bytes()!=(SMALL/rel).read_bytes():changes.append(rel.as_posix())
    assert set(changes)=={'board.sdc','cart_nrom.sv','nes_live_joint.sv',
        'cdc576.sdc','initial576.sdc','nes_rom_boot.sv','nes_rom_service.sv',
        'nes_rom_loader.sv','nes_source_epoch207.sv','nes_probe.sv','nes_rom_spi.sv','nes_spi_boot.sv','rtl/nes.v'}
    report=dict(edition=1355,baseline=1354,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted((set(prior['installed_images'])-RETIRED)|{NAME}),
                fit=fit,previous_fits=baseline,rtl_changes_vs_vrc2a=sorted(changes),unconstrained_setup_hold=paths(core/'fit'),
                storage=dict(retired_bytes=retired,shared_bytes=fit['image_bytes']),
                hardware_1354='All four Bandai games confirmed for play and quick load',hardware_1355='pending')
    (core/'setup.json').write_text(json.dumps(report,indent=2))
    print(report['storage'])


def package(arm,core):
    prior=read(REPO/'analysis/nes-boards1354.json')
    report=read(core/'setup.json')
    assert (arm.name,core.name)==(report['arm_trial'],report['core_trial'])
    assert all(report['fit'][k]==v for k,v in timing(core/'fit').items())
    def inputs(folder):
        return {p.relative_to(folder).as_posix():sha(p.read_bytes()) for p in folder.rglob('*') if p.is_file()}
    sources=inputs(core/TREE)
    assert sources==inputs(core/'fit/inputs')
    report['fitted_sources']=dict(count=len(sources),sha256=sha(json.dumps(sources,sort_keys=True).encode()))

    report.update(arm=read(arm/'checks.json'),saves=read(arm/'slot-checks.json'),
                  recent=read(arm/'recent.json'),geometry=read(arm/'geometry.json'),routes=read(arm/'routes.json'))
    assert report['arm']['debug']['ids']==report['arm']['release']['ids']==prior['arm']['debug']['ids']
    assert all(v['images']==34 and v['changed']==2 for v in report['routes'].values())
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report['reselect']=read(arm/'reselect.json')
    assert [r['board'] for r in report['reselect']]==[0x83,0xa1,0x83]
    report['cases']={}
    for game,(name,crc) in GAMES.items():
        key=SAMPLES[game]
        chip,p,c,_=CARTS[name]
        stage=dict(loader=passed(core,'boot-'+name,'1355 debug'),
                   writes=passed(core,'full-load-'+name,f'{(1<<p)+(1<<c)} writes'),
                   differential=passed(core,'diff-'+name,'old/new cart outputs'),
                   registers=passed(core,'stream-'+game,'VRC stream'),
                   restore=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                   spi=passed(core,key+'-checkpoint','cart SPI'),**read(arm/(game+'-picture.json')))
        assert (core/(key+'-vsim.log')).read_text(errors='replace').count('visible pixels=61440')==3
        assert stage['picture']['reference_diff']==8
        assert 'snapshots=240' in stage['registers']
        save=report['saves'][game]
        assert save['bidirectional'] and save['crc32']==f'{crc:08x}'
        assert sha((core/(key+'-gameplay.bin')).read_bytes())==save['gameplay_payload']
        assert sha((core/(key+'-pins.txt')).read_bytes())==stage['picture']['pin_sha256']
        for mode in ('debug','release'):
            assert stage['final_ack'][mode+'-legacy']==stage['final_ack'][mode+'-merged']
        report['cases'][game]=stage
    report['scope']='Two 120 second Mesen mapper traces. Two gameplay NMI samples with SAVE STOP cold LOAD, linked ARM planner, separate 65816 packet replay with fixture tiles and virtual FatFS. Both retain their 8 Mesen pixel differences. Boot guards sample boundary writes and reads. No physical FPS claim.'
    target=set(report['installed_images'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=34)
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
    (REPO/'analysis/nes-boards1355.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    for action in sys.argv[3:]:
        {'setup':setup,'package':package}[action](*(OUT/t for t in sys.argv[1:3]))
