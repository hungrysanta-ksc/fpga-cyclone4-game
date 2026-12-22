# SPDX-License-Identifier: MIT
"""Validate MMC6 RAM isolation and the remaining MMC3 profiles before packaging."""
from zipfile import ZipFile
import json
import sys
from check_boards1361 import (ALL, CARTS, H, IMAGE, KEYS, M, MODES, NAME, OUT, PRIOR,
                              REPO, RETIRED, STANDARD, TARGET, TREE, rom, run)
from package_boards1311 import passed,sha,decode,package_pair
from package_boards1320 import paths,ports,timing


def read(path):
    return json.loads(path.read_bytes())


prior=read(REPO/'analysis/nes-boards1360.json')


def installed(arm):
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        files=(set(json.loads(z.read('manifest.json'))['files'])-RETIRED)|{NAME}
    ok=[]
    for key,(name,_) in ALL.items():
        chip=CARTS[name][0]
        args=dict(raw=rom(key).read_bytes(),image=IMAGE)
        assert run(chip,arm,1,installed=files,**args)['menu_released']
        assert run(chip,arm,1,installed=(files|RETIRED)-{NAME},**args)['rejected_before_start']
        ok.append(key)
        print('PASS installed',key,flush=True)
    result=dict(files=sorted(files),checked=ok,firmware=sha((arm/'release/link/src/obj-nes-100/firmware.stm').read_bytes()))
    (arm/'installed.json').write_text(json.dumps(result,indent=2)+'\n')

def verify(arm,core):
    report=dict(edition=1361,baseline=1360,core_trial=core.name,arm_trial=arm.name,
        installed_images=sorted(TARGET),fit=read(core/'verified.json'),arm=read(arm/'checks.json'),
        saves=read(arm/'slot-checks.json'),reselect=read(arm/'reselect.json'),installation=read(arm/'installed.json'))
    assert all(report['fit'][k]==v for k,v in timing(core/'fit').items())
    assert report['fit']['min_slack_ns']>0 and report['fit']['STA_checks']==57
    assert paths(core/'fit')==paths(M.parent/'fit')
    assert all(a<=b for a,b in zip(ports(core/'fit'),ports(M.parent/'fit')))
    report['unconstrained_setup_hold']=paths(core/'fit')
    def inputs(folder):
        return {p.relative_to(folder).as_posix():sha(p.read_bytes()) for p in folder.rglob('*') if p.is_file()}
    sources=inputs(core/TREE)
    assert sources==inputs(core/'fit/inputs')
    report['fitted_sources']=dict(count=len(sources),sha256=sha(json.dumps(sources,sort_keys=True).encode()))
    assert (core/TREE/'board.sdc').read_bytes()==(M/'board.sdc').read_bytes()
    report['retired_bytes']={}
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        for old,src,rbf in [('mcu',M,M.parent/'fit/board.rbf'),('hkrom',H,H.parent/'board.rbf')]:
            blob=z.read('sd2snes/nes-'+old+'.bi3')
            assert decode(blob)==rbf.read_bytes()
            report['retired_bytes'][old]=len(blob)
            assert (core/TREE/'sink-program.hex').read_bytes()==(src/'sink-program.hex').read_bytes()
    for mode in ('debug','release'):
        assert report['arm'][mode]['flag_cases']==512
        assert report['arm'][mode]['local_header_cases']==117
        assert report['arm'][mode]['routes']==dict(accepted=114,unsupported_headers=3,images=30,changed=13)
    assert report['installation']['checked']==list(ALL)
    assert report['installation']['firmware']==report['arm']['release']['sha256']
    assert [r['board'] for r in report['reselect']]==[0x99,0x7c,0x8b,0x89,0x89,0x96,0x99]
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report['streams']={k:passed(core,'stream-'+k,'MMC3 stream frames=7212') for k in STANDARD}
    report['mapper_writes']=sum(int(row.split('writes=')[1].split()[0]) for row in report['streams'].values())
    report['addresses']=passed(core,'addresses','MMC3 2097152')
    report['boundary']=passed(core,'boundary','dual-clock geometry 54 starts 54 retained resumes 54 revoked restarts')
    report['profiles']={}
    for name,begin in MODES.items():
        _,p,c,_=CARTS[name]
        strobes=32*(((1<<p)+(1<<c))//65536)
        report['profiles'][name]=dict(debug_begin=begin,release_begin=begin+1,
            write_strobes=passed(core,'writes-'+name,f'{strobes} boundary writes'),
            loader=passed(core,'boot-'+name,'1356 debug'),
            registers=passed(core,'registers-'+name,'MMC6 PRG' if name=='hkrom' else 'MMC3 PRG mask'))
    report['cases']={}
    for key in KEYS+['field','npc']:
        stage=read(arm/(key+'-picture.json'))
        assert stage['picture']['reference_diff']==(7 if key=='kirby' else 0)
        assert sha((core/(key+'-pins.txt')).read_bytes())==stage['picture']['pin_sha256']
        for mode in ('debug','release'):
            assert not stage['picture']['plans'][mode]['reconstructed_mismatches']
            assert stage['ack'][mode+'-prior']==stage['ack'][mode+'-merged']
        if key in KEYS:
            stage['cold']=passed(core,'cold-'+key,'reset vector')
            save=report['saves'][key]
            assert save['bidirectional'] and save['wrong_geometry_rejected'] and save['crc32']==f'{ALL[key][1]:08x}'
            assert sha((core/(key+'-gameplay.bin')).read_bytes())==save['gameplay_payload']
        if key in ('star','kirby'):
            src=core if key=='star' else core/'full'
            assert inputs(src/TREE)==sources
            log=(src/(key+'-vsim.log')).read_text(errors='replace')
            assert log.count('visible pixels=61440')==3 and 'Game restored=1 visible pixels=61440' in log
            for suffix in ('-gameplay.bin','-pins.txt'):
                assert (src/(key+suffix)).read_bytes()==(core/(key+suffix)).read_bytes()
            stage['restore']=passed(src,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels')
            stage['spi']=passed(src,key+'-checkpoint','cart SPI')
        report['cases'][key]=stage
    report['scope']='Fresh MMC6 and Kirby RTL checkpoints. Other four MMC3 gameplay traces from 1356 replayed through the new collector. Linked ARM virtual SD, static-screen ACK comparison with modeled tile delivery. No physical FPS measurement.'
    return report


def pack(arm,core):
    report=verify(arm,core)
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],retired=RETIRED,
                 target=TARGET,filename=NAME,expected_count=30)
    for item in report['archives'].values():
        assert item['saved_bytes']==sum(report['retired_bytes'].values())-report['fit']['image_bytes']
        with ZipFile(OUT/'handoff'/item['zip']) as z:
            assert not any('RESTORE' in k.upper() for k in z.namelist())
            files=set(json.loads(z.read('manifest.json'))['files'])
            assert not files&RETIRED and sorted(files)==report['installation']['files']
    (REPO/'analysis/nes-boards1361.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])

if __name__=='__main__':
    arm,core=map(lambda k:OUT/k,sys.argv[1:3])
    if sys.argv[3]=='installed':
        installed(arm)
    elif sys.argv[3]=='pack':
        pack(arm,core)
    else:
        raise ValueError(sys.argv[3])
