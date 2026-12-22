# SPDX-License-Identifier: MIT
"""Gate the 31-image installation on both links, the fitted board and six native slots."""
import json,sys
from zipfile import ZipFile
from prepare_boards1359 import REPO,PROBES,OUT,PRIOR,TREE,NAME,E,M,MODES
from play_boards1359 import rom,GAMES,CARTS,SCENES,payload,FRAMES
from check_boards1359 import IMAGE,RETIRED,run,KEYS
from package_boards1311 import image,package_pair,passed,sha,decode
from package_boards1320 import paths,ports,timing
from plan_cart1106 import fields


def read(p):
    return json.loads(p.read_bytes())


def setup(arm,core):
    fit=image(arm,core,tree=TREE,filename=NAME)
    assert ports(M.parent)==ports(core/'fit')
    assert (core/TREE/'board.sdc').read_bytes().startswith((M/'board.sdc').read_bytes())
    assert paths(core/'fit')['Unconstrained Clocks']==[0,0]
    assert (M/'sink-program.hex').read_bytes()==(E/'sink-program.hex').read_bytes()==(core/TREE/'sink-program.hex').read_bytes()
    prior=read(REPO/'analysis/nes-boards1357.json')
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        retired={}
        for name,old in [('nes-ex5w.bi3',E),('nes-m5r.bi3',M)]:
            raw=z.read('sd2snes/'+name)
            assert decode(raw)==(old.parent/'board.rbf').read_bytes()
            retired[name]=len(raw)
    assert set(retired)==RETIRED
    changes=[]
    for f in (core/TREE).rglob('*'):
        if f.is_file():
            rel=f.relative_to(core/TREE)
            if f.read_bytes()!=(M/rel).read_bytes():changes.append(rel.as_posix())
    assert set(changes)=={'board.sdc','cart_nrom.sv','cdc576.sdc','initial576.sdc',
        'rtl/nes.v','nes_live_joint.sv','nes_native_capture201.sv',
        'nes_native_compact181.sv','nes_native_frame201.sv','nes_probe.sv','nes_rom_boot.sv',
        'nes_rom_loader.sv','nes_rom_service.sv','nes_rom_spi.sv','nes_source_epoch207.sv','nes_spi_boot.sv'}
    report=dict(edition=1359,baseline=1357,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted((set(prior['installed_images'])-RETIRED)|{NAME}),
                fit=fit,rtl_changes_vs_m5r=sorted(changes),unconstrained_setup_hold=paths(core/'fit'),
                storage=dict(retired_bytes=retired,shared_bytes=fit['image_bytes']),
                hardware_1357='All five Bandai games confirmed for play and quick load',hardware_1359='pending')
    (core/'setup.json').write_text(json.dumps(report,indent=2))
    print(report['storage'])


def endpoints(core):
    def rows(d):
        pairs=set((d/'outputs1327.tsv').read_text().splitlines())
        assert len(pairs)>5000
        return pairs
    old=OUT/'ref-ex5w'
    now=OUT/'probe'
    assert (old/'board.rbf').read_bytes()==(E.parent/'board.rbf').read_bytes()
    assert (now/'board.rbf').read_bytes()==(core/'fit/board.rbf').read_bytes()
    assert ports(old)==ports(now)==ports(M.parent)
    new,large,regular=rows(now),rows(old),rows(M.parent)
    assert not new-(large|regular)
    return dict(extra_vs_m5r=sorted(new-regular),extra_vs_ex5w=sorted(new-large),
                new_vs_union=sorted(new-(large|regular)),ex5w=paths(old),m5r=paths(M.parent),
                scope='Separate register to output pin audit on matching RBF. Not a full board-level I/O constraint.')


def package(arm,core):
    prior=read(REPO/'analysis/nes-boards1357.json')
    report=read(core/'setup.json')
    assert (arm.name,core.name)==(report['arm_trial'],report['core_trial'])
    assert all(report['fit'][k]==v for k,v in timing(core/'fit').items())
    report['output_probe']=endpoints(core)
    def inputs(folder):
        return {p.relative_to(folder).as_posix():sha(p.read_bytes()) for p in folder.rglob('*') if p.is_file()}
    sources=inputs(core/TREE)
    assert sources==inputs(core/'fit/inputs')
    report['fitted_sources']=dict(count=len(sources),sha256=sha(json.dumps(sources,sort_keys=True).encode()))
    report.update(arm=read(arm/'checks.json'),saves=read(arm/'slot-checks.json'),
                  recent=read(arm/'recent.json'),geometry=read(arm/'geometry.json'),routes=read(arm/'routes.json'))
    assert report['arm']['debug']['ids']==report['arm']['release']['ids']==prior['arm']['debug']['ids']
    assert all(v==dict(accepted=114,unsupported_headers=3,images=31,changed=6) for v in report['routes'].values())
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report['reselect']=read(arm/'reselect.json')
    assert [r['board'] for r in report['reselect']]==[0x90,0x90,0x90,0x90,0x9c,0xb7,0x90]
    assert [r['game'] for r in report['reselect']]==KEYS+KEYS[:1]
    report['addresses']=passed(core,'addresses','MMC5 5111808 loader')
    report['boundary']=passed(core,'boundary','dual-clock geometry 36 starts 36 retained resumes 36 revoked restarts')
    report['diff']={n:passed(core,'diff-'+n,'MMC5 old/new cart outputs') for n in ('ex5w','m5r')}
    report['registers']={n:passed(core,'registers-'+n,'MMC5 ExRAM 1024 cells') for n in ('m5g','m5p')}
    report['modes']={}
    for name in MODES:
        _,p,c,_=CARTS[name]
        report['modes'][name]=dict(loader=passed(core,'boot-'+name,'1359 debug'),
            writes=passed(core,'writes-'+name,f'{32*(((1<<p)+(1<<c))//65536)} boundary writes'))
    report['cases']={}
    for key,game in SCENES.items():
        name,crc=GAMES[game]
        stage=dict(restore=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                   reset=passed(core/'cold',key,'reset vector and 256 ROM reads'),
                   spi=passed(core,key+'-checkpoint','cart SPI 2785 words each way'),
                   input_sha256=sha(payload(key)),plans=read(core/(game+'-plans.json')))
        assert (core/(key+'-vsim.log')).read_text(errors='replace').count('visible pixels=61440')==3
        save=report['saves'][game]
        assert save['bidirectional'] and save['crc32']==f'{crc:08x}'
        assert sha((core/(key+'-gameplay.bin')).read_bytes())==save['gameplay_payload']
        stage['pin_sha256']=sha((core/(key+'-pins.txt')).read_bytes())
        stage['final_ack']={}
        cpu=read(core/(game+'-cpu.json'))
        for mode in ('debug','release'):
            assert stage['plans'][mode]['reconstructed_mismatches']==0
            for profile in ('unified','legacy'):
                label=mode+'-'+profile
                lines=(core/'cpu'/game/label/'events').read_text().splitlines()
                final=[list(map(int,line.split()[1:])) for line in lines if line.startswith('final ')]
                assert [g for _,_,g in final]==[1,2,3] and all(225<=y<=261 for _,y,_ in final)
                assert [c for c,_,_ in final]==[r['final'] for r in cpu[label]]
                stage['final_ack'][label]=final
            assert stage['final_ack'][mode+'-legacy']==stage['final_ack'][mode+'-unified']
        if game in ('castle','zrev'):
            legacy=M.parents[1]
            for suffix in ('-pins.txt','-gameplay.bin'):
                assert (core/(key+suffix)).read_bytes()==(legacy/(key+suffix)).read_bytes()
            assert fields(key,OUT=core,edition=1359)==fields(key,OUT=legacy,edition=1345)
            stage['m5r_pins_save_and_capture_match']=True
        if game in FRAMES:
            for role in ('old','new'):
                log=(core/f'event-{role}-{game}.log').read_text(errors='replace')
                assert '# PASS MMC5 IRQ and pins' in log
                stage[role+'_event']=next(s[2:] for s in log.splitlines() if s.startswith('# RESULT '))
            assert (core/f'event-new-{game}.pins').read_bytes()==(core/f'event-old-{game}.pins').read_bytes()
        report['cases'][game]=stage
    report['split']={}
    for key in ('stairs','n5940','n7200'):
        assert fields(key,OUT=core,edition=1359)==fields(key,OUT=PROBES/'nes-window1345/trial01',edition=1345)
        report['split'][key]=passed(core,'replay-1359-'+key,'replay')
    report['scope']='Six live or NMI-seeded gameplay snapshots. Cold reset and save/restore, SPI, capture, independent pixel reconstruction. Separate 65816 replay uses fixture tiles on identical screen inputs. The three extra compact-mode transitions use recorded pins. Virtual FAT and menu tests. No physical FPS claim.'
    target=set(report['installed_images'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=31)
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
    (REPO/'analysis/nes-boards1359.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    for action in sys.argv[3:]:
        {'setup':setup,'package':package}[action](*(OUT/t for t in sys.argv[1:3]))
