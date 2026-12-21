# SPDX-License-Identifier: MIT
"""Validate the fitted input tree and both ARM links before distributing 32 boards."""
import json
import sys
from zipfile import ZipFile
from prepare_boards1357 import REPO,OUT,PRIOR,TREE,NAME,B159,B16
from check_boards1357 import IMAGE,RETIRED,run,rom,GAMES,CARTS,KEYS,scene
from package_boards1311 import image,package_pair,passed,sha,decode
from package_boards1320 import paths,ports,timing


def read(p):
    return json.loads(p.read_bytes())


def setup(arm,core):
    fit=image(arm,core,tree=TREE,filename=NAME)
    assert ports(B159.parent)==ports(B16.parent)==ports(core/'fit')
    assert paths(core/'fit')==paths(B16.parent)
    assert (core/TREE/'board.sdc').read_bytes().startswith((B16/'board.sdc').read_bytes())
    assert paths(core/'fit')['Unconstrained Clocks']==[0,0]
    assert (B16/'sink-program.hex').read_bytes()==(B159/'sink-program.hex').read_bytes()==(core/TREE/'sink-program.hex').read_bytes()
    prior=read(REPO/'analysis/nes-boards1356.json')
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        retired={}
        for name,old in [('nes-b159u.bi3',B159),('nes-b16u.bi3',B16)]:
            raw=z.read('sd2snes/'+name)
            assert decode(raw)==(old.parent/'board.rbf').read_bytes()
            retired[name]=len(raw)
    assert set(retired)==RETIRED
    changes=[]
    for f in (core/TREE).rglob('*'):
        if f.is_file():
            rel=f.relative_to(core/TREE)
            if f.read_bytes()!=(B16/rel).read_bytes():changes.append(rel.as_posix())
    assert set(changes)=={'board.sdc','cart_nrom.sv','cdc576.sdc','initial576.sdc',
        'nes_checkpoint_memory.sv','nes_live_joint.sv','nes_native_capture201.sv',
        'nes_native_compact181.sv','nes_native_frame201.sv','nes_probe.sv','nes_rom_boot.sv',
        'nes_rom_loader.sv','nes_rom_service.sv','nes_rom_spi.sv','nes_source_epoch207.sv','nes_spi_boot.sv'}
    report=dict(edition=1357,baseline=1356,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted((set(prior['installed_images'])-RETIRED)|{NAME}),
                fit=fit,rtl_changes_vs_b16u=sorted(changes),unconstrained_setup_hold=paths(core/'fit'),
                storage=dict(retired_bytes=retired,shared_bytes=fit['image_bytes']),
                hardware_1356='All five MMC3 games confirmed for play and quick load',hardware_1357='pending')
    (core/'setup.json').write_text(json.dumps(report,indent=2))
    print(report['storage'])


def package(arm,core):
    prior=read(REPO/'analysis/nes-boards1356.json')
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
    assert all(v==dict(accepted=114,unsupported_headers=3,images=32,changed=5) for v in report['routes'].values())
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report['reselect']=read(arm/'reselect.json')
    assert [r['board'] for r in report['reselect']]==[0xa9,0xa9,0xaa,0xab,0xac,0xa9]
    assert [r['game'] for r in report['reselect']]==KEYS+KEYS[:1]
    report['padding']=passed(core,'padding','EEPROM 128-256-128')
    report['addresses']=passed(core,'addresses','Bandai 1179648 loader')
    report['boundary']=passed(core,'boundary','dual-clock geometry 45 starts 45 retained resumes 45 revoked restarts')
    report['cases']={}
    for game,(name,crc) in GAMES.items():
        key=scene(game)
        chip,p,c,_=CARTS[name]
        stage=dict(loader=passed(core,'boot-'+name,'1357 debug'),
                   writes=passed(core,'writes-'+name,f'{32*(((1<<p)+(1<<c))//65536)} boundary writes'),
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
        edition=1323 if chip==0xa9 else 1354
        old=read(REPO/f'analysis/nes-boards{edition}.json')['cases'][game]['picture']
        assert old['reference_diff']==stage['picture']['reference_diff']
        assert old['arm' if chip==0xa9 else 'plans']==stage['picture']['plans']
        source=B159 if chip==0xa9 else B16
        assert sha((source.parents[1]/(key+'-pins.txt')).read_bytes())==stage['picture']['pin_sha256']
        if chip==0xa9:stage['layout']=passed(core,'layout-'+name,'256 mixed layouts')
        report['cases'][game]=stage
    report['frieza']=read(arm/'battle-picture.json')
    prev=read(REPO/'analysis/nes-boards1354.json')['frieza']
    assert report['frieza']['picture']==prev['picture']
    assert report['frieza']['picture']['pin_sha256']==sha((core/'battle-pins.txt').read_bytes())
    report['scope']='Five gameplay NMI samples with SAVE STOP cold LOAD, linked ARM planner, separate 65816 packet replay with fixture tiles and virtual FatFS. Z3 retains the 18 Mesen pixel differences from 1354, and 24 in its additional battle sample. No physical FPS claim.'
    target=set(report['installed_images'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=32)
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
    (REPO/'analysis/nes-boards1357.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    for action in sys.argv[3:]:
        {'setup':setup,'package':package}[action](*(OUT/t for t in sys.argv[1:3]))
