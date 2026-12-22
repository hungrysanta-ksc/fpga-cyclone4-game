# SPDX-License-Identifier: MIT
"""Gate both 27-image SD roots on the fitted sources and the final linked firmware."""
import json,sys
from zipfile import ZipFile
from unittest.mock import patch
import check_cart_stage1057 as stage
from package_boards1311 import passed,sha,decode,package_pair
from package_boards1320 import timing,paths,ports
from prepare_boards1365 import M,N,OUT,PRIOR,REPO,TREE,NAME
from check_boards1365 import GAMES,SCENES,PREV,TARGET,RETIRED,SAMPLES,mm
from picture_boards1365 import prior,check_pins
from package_boards1362 import inputs,read

def audit(arm,core):
    fit=core/'fit'
    r=dict(edition=1365,baseline=1364,arm_trial=arm.name,core_trial=core.name,
           installed_images=sorted(TARGET),arm=read(arm/'checks.json'),fit=read(core/'verified.json'),
           geometry=read(arm/'geometry.json'),recent=read(arm/'recent.json'),reselect=read(arm/'reselect.json'),
           legacy=read(arm/'old-slots.json'),galaga=read(arm/'galaga-compare.json'))
    board=inputs(core/TREE)
    assert board==inputs(fit/'inputs')
    r['source_files']=len(board)
    r['source_sha256']=sha(json.dumps(board,sort_keys=True).encode())
    assert all(r['fit'][k]==v for k,v in timing(fit).items())
    assert r['fit']['rbf_sha256']==sha((fit/'board.rbf').read_bytes())
    assert ports(fit)==ports(M.parent/'fit') and paths(fit)==paths(M.parent/'fit')
    r['unconstrained_setup_hold']=paths(fit)
    assert r['unconstrained_setup_hold']['Unconstrained Clocks']==[0,0]
    assert r['arm']['variants']==4 and set(r['legacy']['compatibility'])==set(mm.GAMES)
    assert [v['game'] for v in r['reselect']]==SAMPLES+SAMPLES[:1]
    assert r['legacy']['compatibility']['wood']['battery_bytes']==8192
    for mode in ('debug','release'):
        assert r['geometry'][mode]==353 and r['recent'][mode]['recent']
        assert r['arm'][mode]['routes']==dict(accepted=114,unsupported_headers=3,changed=13,images=27)
        assert r['arm'][mode]['ids']==PREV['arm'][mode]['ids']
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    r['release_timer_and_reset']=True
    r['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                          if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    r['retired_bytes']={}
    with ZipFile(PRIOR/'handoff'/PREV['archives']['release']['zip']) as z:
        for k,src,folder in (('m4u',M,M.parent/'fit'),('nr0',N,N.parent)):
            blob=z.read('sd2snes/nes-'+k+'.bi3')
            assert decode(blob)==(folder/'board.rbf').read_bytes()
            assert (src/'sink-program.hex').read_bytes()==(core/TREE/'sink-program.hex').read_bytes()
            r['retired_bytes'][k]=len(blob)
    r['acceptance']=read(core/'begin.json')
    args={k:set(v['arguments']) for k,v in r['acceptance'].items()}
    assert not args['m4u']&args['nr0'] and args[TREE]==args['m4u']|args['nr0'] and len(args[TREE])==18
    for key,src in [('m4u',M),('nr0',N),(TREE,core/TREE)]:
        assert r['acceptance'][key]['sha256']==sha((src/'nes_rom_spi.sv').read_bytes())
    r['loaders']={k:passed(core,'loader-'+k,'mn4 ') for k in mm.CARTS}
    r['registers']={k:passed(core,'registers-'+k,'MMC3 PRG mask') for k in mm.CARTS}
    r['oam']=passed(core,'obj','fixed OAM replay frames=3600 overflow=0')
    g=r['galaga']
    assert len(g)==6 and sum(d['frames'] for d in g.values())==1487
    assert all(d['frames']==d['ea'] and d['stop'] and d['identity'] for d in g.values())
    return r

def verify(arm,core):
    r=audit(arm,core)
    r['saves']=read(arm/'gameplay-slots.json')
    assert r['saves']['wood']['battery_bytes']==8192
    r['fixed']=passed(core,'fixed','fixed NROM 524288')
    passed(core,'loader-nr0','mn4 ')
    r['fixed_loaders']=[s[2:] for s in (core/'loader-nr0-vsim.log').read_text(errors='replace').splitlines()
                        if s.startswith('# PASS mn4 ')]
    assert len(r['fixed_loaders'])==4
    r['readback']=passed(core,'readback','readback 4 sizes')
    r['epoch']=passed(core,'epoch','epoch 4 shapes')
    r['nrom_writes']=[passed(core,'full-load-'+str(p),str(p+8192)+' writes') for p in (16384,32768)]
    r['cold']={k:passed(core,'cold-'+k,'reset vector and 256 ROM reads') for k in GAMES}
    reference=read(REPO/'analysis/nes-boards1322.json')
    r['guards']={k:passed(core,'replay-1322-'+k,'replay normal=') for k in (*mm.GUARDS,'overflow')}
    assert r['guards']==reference['guards']
    old=reference['scenes']
    r['cases']={}
    for key,k in SCENES.items():
        case=read(arm/(key+'-picture.json'))
        assert case['identical_pins'] and case['identical_fields']
        assert case['pin_sha256']==sha(check_pins(core,key))
        case['prior_pin_sha256']=sha((prior(key)/(key+'-pins.txt')).read_bytes())
        if key!='galaga':assert case['picture']==old[key],key
        assert all(p['reconstructed_pixels']==57344 and p['reconstructed_mismatches']==(66 if key=='f310' else 0)
                   for p in case['picture']['arm'].values())
        assert all(case['ack'][mode]['new']==case['ack'][mode]['old'] for mode in ('debug','release'))
        case['roundtrip']=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels')
        case['spi']=passed(core,key+'-checkpoint','cart SPI 2658 words')
        payload=(core/(key+'-gameplay.bin')).read_bytes()
        assert r['saves'][k]['gameplay_payload']==sha(payload)
        ref=prior(key)/(key+'-gameplay.bin')
        if key=='wood':ref=OUT.parent/'nes-window1312/trial01/wood-gameplay.bin'
        if ref.is_file():
            assert ref.read_bytes()==payload,key
            case['identical_prior_slot']=True
        r['cases'][key]=case
    r['scope']='Gameplay fixtures, RTL capture and cold restore, ARM FAT model, fixed-tile 65816 replay. SPI counts are not timed physical runs. Console validation pending.'
    return r

def pack(arm,core):
    r=verify(arm,core)
    package_pair(arm,core,r,work=OUT,source=PRIOR,archives=PREV['archives'],retired=RETIRED,
                 target=TARGET,filename=NAME,expected_count=27)
    for mode,item in r['archives'].items():
        assert item['saved_bytes']==sum(r['retired_bytes'].values())-r['fit']['image_bytes']
        with ZipFile(OUT/'handoff'/item['zip']) as z, ZipFile(PRIOR/'handoff'/PREV['archives'][mode]['zip']) as old:
            common=TARGET-{NAME}
            assert len(common)==26 and all(z.read('sd2snes/'+k)==old.read('sd2snes/'+k) for k in common)
            assert not any('RESTORE' in k.upper() for k in z.namelist())
            files=set(json.loads(z.read('manifest.json'))['files'])
            assert not files&RETIRED and sorted(files)==r['arm']['files']
    (REPO/'analysis/nes-boards1365.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])

if __name__=='__main__':
    arm,core=[OUT/k for k in sys.argv[1:3]]
    if 'audit' in sys.argv[3:]:print(audit(arm,core)['retired_bytes'])
    else:pack(arm,core)
