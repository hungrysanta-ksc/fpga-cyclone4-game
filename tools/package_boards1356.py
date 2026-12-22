# SPDX-License-Identifier: MIT
"""Validate the fitted input tree and both ARM links before distributing 33 boards."""
import json
import sys
from zipfile import ZipFile
from prepare_boards1356 import REPO,OUT,PRIOR,TREE,NAME,MODES,E,M
from cross_boards1356 import SAMPLES,origin,eq,mc
from play_boards1356 import ALL
from check_boards1356 import IMAGE,RETIRED,run,rom,GAMES,CARTS
from package_boards1311 import image,package_pair,passed,sha,decode
from package_boards1320 import paths,ports,timing


def read(p):
    return json.loads(p.read_bytes())


def setup(arm,core):
    fit=image(arm,core,tree=TREE,filename=NAME)
    # Compare the merged design against both actual shipped implementations.
    baseline={}
    current=paths(core/'fit')
    for name,src in [('mc3',M),('m4eq',E)]:
        ref=src.parent
        old=paths(ref)
        assert all(a<=b for a,b in zip(ports(core/'fit'),ports(ref)))
        baseline[name]=dict(fit=timing(ref),unconstrained_setup_hold=old,rbf=sha((ref/'board.rbf').read_bytes()))
    assert all(all(v<=max(r['unconstrained_setup_hold'][k][i] for r in baseline.values())
                   for i,v in enumerate(vals)) for k,vals in current.items())
    assert current['Unconstrained Clocks']==[0,0]
    assert (core/TREE/'board.sdc').read_bytes().startswith((E/'board.sdc').read_bytes())
    assert (core/TREE/'sink-program.hex').read_bytes()==(E/'sink-program.hex').read_bytes()
    prior=read(REPO/'analysis/nes-boards1355.json')
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        retired={}
        for name,old in [('nes-mc3.bi3',M),('nes-m4eq.bi3',E)]:
            raw=z.read('sd2snes/'+name)
            assert decode(raw)==(old.parent/'board.rbf').read_bytes()
            retired[name]=len(raw)
    assert set(retired)==RETIRED
    changes=[]
    for f in (core/TREE).rglob('*'):
        if f.is_file():
            rel=f.relative_to(core/TREE)
            if f.read_bytes()!=(E/rel).read_bytes():changes.append(rel.as_posix())
    assert set(changes)=={'board.sdc','rtl/ppu.sv','nes_live_joint.sv',
        'cdc576.sdc','initial576.sdc','nes_rom_boot.sv','nes_rom_service.sv',
        'nes_rom_loader.sv','nes_source_epoch207.sv','nes_probe.sv','nes_rom_spi.sv','nes_spi_boot.sv','rtl/nes.v'}
    report=dict(edition=1356,baseline=1355,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted((set(prior['installed_images'])-RETIRED)|{NAME}),
                fit=fit,previous_fits=baseline,rtl_changes_vs_m4eq=sorted(changes),unconstrained_setup_hold=paths(core/'fit'),
                storage=dict(retired_bytes=retired,shared_bytes=fit['image_bytes']),
                hardware_1355='Both VRC games confirmed for play and quick load',hardware_1356='pending')
    (core/'setup.json').write_text(json.dumps(report,indent=2))
    print(report['storage'])


def review_previous():
    """Recheck both published builds against the last 36-board archives."""
    result={}
    for mode in ('debug','release'):
        summaries=[]
        for edition,boards in [(1352,36),(1354,35),(1355,34)]:
            data=read(REPO/f'analysis/nes-boards{edition}.json')
            archive=data['archives'][mode]
            path=OUT.parent/f'nes-window{edition}'/'handoff'/archive['zip']
            assert sha(path.read_bytes())==archive['sha256']
            with ZipFile(path) as z:
                manifest=json.loads(z.read('manifest.json'))['files']
                assert all(sha(z.read('sd2snes/'+k))==v for k,v in manifest.items())
                current={k:v for k,v in manifest.items() if k.startswith('nes-') and k.endswith('.bi3')}
                assert len(current)==boards and set(current)==set(data['installed_images'])
                total=sum(z.getinfo('sd2snes/'+k).file_size for k in current)
                assert total==archive['image_bytes']
            ids=data['arm'][mode]['ids']
            if edition!=1352:
                assert ids==previous_ids and all(s['bidirectional'] for s in data['saves'].values())
                retained=set(previous)&set(current)
                assert all(previous[k]==current[k] for k in retained)
                assert set(previous)-retained==set(data['storage']['retired_bytes'])
                added,=set(current)-retained
                assert current[added]==data['fit']['image_sha256']
                assert size-total==archive['saved_bytes']
                summaries.append(dict(edition=edition,added=added,unchanged=len(retained),
                                      saved_bytes=size-total,old_slots_verified=sorted(data['saves'])))
            previous,previous_ids,size=current,ids,total
        result[mode]=summaries
    assert result['debug']==result['release']
    return result


def package(arm,core):
    prior=read(REPO/'analysis/nes-boards1355.json')
    report=read(core/'setup.json')
    assert (arm.name,core.name)==(report['arm_trial'],report['core_trial'])
    assert all(report['fit'][k]==v for k,v in timing(core/'fit').items())
    def inputs(folder):
        return {p.relative_to(folder).as_posix():sha(p.read_bytes()) for p in folder.rglob('*') if p.is_file()}
    sources=inputs(core/TREE)
    assert sources==inputs(core/'fit/inputs')
    # The CPU/PPU checkpoint bench in test_cart1102 elaborates the
    # mapper, ROM service and physical port directly. It omits SPI boot
    # and source admission. Retain its run only for identical inputs.
    play=OUT/'trial01'
    first=inputs(play/TREE)
    if core!=play:
        delta=sorted(k for k in sources.keys()|first.keys() if first.get(k)!=sources.get(k))
        assert delta==['nes_rom_boot.sv','nes_rom_spi.sv','nes_source_epoch207.sv']
        original=(play/TREE/'nes_rom_boot.sv').read_bytes()
        assert original.replace(b'loader(.tv_small',b'loader(.wide(wide),.tv_small')==(core/TREE/'nes_rom_boot.sv').read_bytes()
        def logic(folder):
            return [l for l in (folder/TREE/'nes_source_epoch207.sv').read_bytes().splitlines()
                    if not l.strip().startswith(b'//')]
        assert logic(play)==logic(core)
        report['replay_provenance']=dict(gameplay=play.name,boot=core.name,
            changes_outside_gameplay=delta,reason='Corrected loader selector and predecoded SPI offset. Only independent gameplay and mapper benches reused.')
    assert b'offset_nonzero' in (core/TREE/'nes_rom_spi.sv').read_bytes()
    assert b'loader(.wide(wide),.tv_small' in (core/TREE/'nes_rom_boot.sv').read_bytes()
    report['fitted_sources']=dict(count=len(sources),sha256=sha(json.dumps(sources,sort_keys=True).encode()))

    report.update(arm=read(arm/'checks.json'),saves=read(arm/'slot-checks.json'),
                  recent=read(arm/'recent.json'),geometry=read(arm/'geometry.json'),routes=read(arm/'routes.json'))
    assert report['arm']['debug']['ids']==report['arm']['release']['ids']==prior['arm']['debug']['ids']
    assert all(v==dict(accepted=114,unsupported_headers=3,images=33,changed=12) for v in report['routes'].values())
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report['reselect']=read(arm/'reselect.json')
    assert [r['board'] for r in report['reselect']]==[0x7c,0x8b,0x89,0x89,0x96,0x7c]
    report['previous_pair']=review_previous()
    report['cross']=read(OUT/'cross.json')
    assert set(report['cross'])==set(SAMPLES+['lickle','cap'])
    report['cross_ack']={}
    for key,values in report['cross'].items():
        lines={}
        for tag,expected in values.items():
            events=(OUT/'cross'/key/tag/'events').read_text().splitlines()
            ends=[list(map(int,row.split()[1:])) for row in events if row.startswith('final ')]
            assert [r[0] for r in ends]==expected and [r[2] for r in ends]==[1,2,3]
            lines[tag]=[r[1] for r in ends]
        old='mc3' if origin(key)==mc else 'm4eq'
        for a,b,u,v in zip(values['mc3'],values['m4eq'],lines['mc3'],lines['m4eq']):
            assert abs(b-a)<1364 and abs((b-a)-(v-u)*1364)<1364
        report['cross_ack'][key]=dict(previous=old,lines=lines,
            delta_from_previous=[b-a for a,b in zip(values[old],values['m4eq'])])
    report['cases']={}
    report['streams']={k:passed(core if k=='felix' else play,'stream-'+k,'MMC3 stream frames=7212') for k in ALL}
    report['mapper_writes']=sum(int(row.split('writes=')[1].split()[0]) for row in report['streams'].values())
    report['addresses']=passed(core,'addresses','MMC3 1572864')
    report['boundary']=passed(core,'boundary','dual-clock geometry')
    report['profiles']={}
    for name,begin in MODES.items():
        _,p,c,_=CARTS[name]
        strobes=32*(((1<<p)+(1<<c))//65536)
        report['profiles'][name]=dict(debug_begin=begin,release_begin=begin+1,
            write_strobes=passed(core,'writes-'+name,f'{strobes} boundary writes'),
            loader=passed(core,'boot-'+name,'1356 debug'),registers=passed(core,'registers-'+name,'MMC3 PRG mask'))
    for key in SAMPLES:
        name,crc=GAMES[key]
        stage=dict(cold=passed(play,'cold-'+key,'reset vector'),
                   restore=passed(play,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                   spi=passed(play,key+'-checkpoint','cart SPI'),**read(arm/(key+'-picture.json')))
        assert (play/(key+'-vsim.log')).read_text(errors='replace').count('visible pixels=61440')==3
        assert stage['picture']['reference_diff']==(7 if key=='kirby' else 0)
        save=report['saves'][key]
        assert save['bidirectional'] and save['crc32']==f'{crc:08x}'
        assert sha((play/(key+'-gameplay.bin')).read_bytes())==save['gameplay_payload']
        assert sha((play/(key+'-pins.txt')).read_bytes())==stage['picture']['pin_sha256']
        for mode in ('debug','release'):
            now=stage['final_ack'][mode+'-merged']
            then=stage['final_ack'][mode+'-legacy']
            assert now==report['cross'][key]['m4eq']
            assert then==report['cross'][key]['mc3' if origin(key)==mc else 'm4eq']
        report['cases'][key]=stage
    report['scope']='12 Mesen write traces compared at frame ends. Five gameplay NMI samples with SAVE STOP cold LOAD, linked ARM planner, separate 65816 packet replay with fixture tiles and virtual FatFS. Kirby retains 7 reference pixel differences. Cup uses the valid alternate frame. The old 128-OBJ overflow frame is not fixed. No physical FPS claim.'
    target=set(report['installed_images'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=33)
    for mode,item in report['archives'].items():
        assert item['saved_bytes']==sum(report['storage']['retired_bytes'].values())-report['fit']['image_bytes']
        with ZipFile(OUT/'handoff'/item['zip']) as z:
            assert not any('RESTORE' in k.upper() for k in z.namelist())
            files=set(json.loads(z.read('manifest.json'))['files'])
            assert not files&RETIRED
            if mode!='release':continue
            for key,(name,_) in ALL.items():
                chip=CARTS[name][0]
                args=dict(raw=rom(key).read_bytes(),image=IMAGE)
                assert run(chip,arm,1,installed=files,**args)['menu_released']
                assert run(chip,arm,1,installed=(files|RETIRED)-{NAME},**args)['rejected_before_start']
    (REPO/'analysis/nes-boards1356.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    for action in sys.argv[3:]:
        {'setup':setup,'package':package}[action](*(OUT/t for t in sys.argv[1:3]))
