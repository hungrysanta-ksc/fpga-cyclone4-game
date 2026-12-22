# SPDX-License-Identifier: MIT
"""Gate the 28-image SD roots on the fitted sources and both final ARM links."""
import json,sys
from zipfile import ZipFile
from unittest.mock import patch
import check_cart_stage1057 as stage
from package_boards1311 import passed,sha,decode,package_pair
from package_boards1320 import timing,paths,ports
from prepare_boards1364 import CDX,S1,OUT,PRIOR,REPO,TREE,NAME
from check_boards1364 import GAMES,CARTS,SCENES,PREV,TARGET,RETIRED,SAMPLES,prior,mm
from package_boards1362 import inputs,read

def audit(arm,core):
    fit=core/'fit'
    r=dict(edition=1364,baseline=1362,arm_trial=arm.name,core_trial=core.name,
           installed_images=sorted(TARGET),arm=read(arm/'checks.json'),fit=read(core/'verified.json'),
           geometry=read(arm/'geometry.json'),recent=read(arm/'recent.json'),reselect=read(arm/'reselect.json'),
           saves=read(arm/'slot-checks.json'))
    board=inputs(core/TREE)
    assert board==inputs(fit/'inputs')
    r['source_files']=len(board)
    r['source_sha256']=sha(json.dumps(board,sort_keys=True).encode())
    assert all(r['fit'][k]==v for k,v in timing(fit).items())
    assert r['fit']['rbf_sha256']==sha((fit/'board.rbf').read_bytes())
    assert ports(fit)==ports(CDX.parent/'fit') and paths(fit)==paths(CDX.parent/'fit')
    r['unconstrained_setup_hold']=paths(fit)
    assert r['unconstrained_setup_hold']['Unconstrained Clocks']==[0,0]
    assert r['arm']['variants']==55 and len(r['saves'])==12
    assert [v['game'] for v in r['reselect']]==SAMPLES+SAMPLES[:1]
    assert r['saves']['lion']['battery_bytes']==8192
    for mode in ('debug','release'):
        assert r['geometry'][mode]==353 and r['recent'][mode]['recent']
        assert r['arm'][mode]['routes']==dict(accepted=114,unsupported_headers=3,changed=12,images=28)
        assert r['arm'][mode]['ids']==PREV['arm'][mode]['ids']
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    r['release_timer_and_reset']=True
    r['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                          if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    r['retired_bytes']={}
    with ZipFile(PRIOR/'handoff'/PREV['archives']['release']['zip']) as z:
        for src in (CDX,S1):
            blob=z.read('sd2snes/nes-'+src.name+'.bi3')
            assert decode(blob)==(src.parent/'fit/board.rbf').read_bytes()
            assert (src/'sink-program.hex').read_bytes()==(core/TREE/'sink-program.hex').read_bytes()
            r['retired_bytes'][src.name]=len(blob)
    r['boot']={k:passed(core,'boot-'+k,'1343 debug and fast boot') for k in CARTS}
    r['boundary']=passed(core,'boundary','dual-clock geometry 112')
    r['registers']={k:passed(core,k,'') for k in ('registers','registers-s1rom','registers-ser32','partial')}
    r['streams']={k:passed(core,'stream-'+k,'') for k in GAMES}
    r['writes']=sum(int(v.split('writes=')[1]) for v in r['streams'].values())
    assert r['writes']==1878051 and all('frames=7212 ' in v for v in r['streams'].values())
    return r

def verify(arm,core):
    r=audit(arm,core)
    r['acceptance']=read(core/'begin.json')
    args={k:set(v['arguments']) for k,v in r['acceptance'].items()}
    assert not args['cdx']&args['s1u'] and args[TREE]==args['cdx']|args['s1u'] and len(args[TREE])==56
    assert r['acceptance'][TREE]['sha256']==sha((core/TREE/'nes_rom_spi.sv').read_bytes())
    r['readback']=passed(core,'readback','readback 10 modes')
    r['full_load']=passed(core,'full-load-ser32','163840 writes')
    r['cold']={k:passed(core,k,'pin capture') if k in mm.GAMES else
                   passed(core,'cold-'+k,'reset vector and 256 ROM reads') for k in GAMES}
    r['cases']={}
    for key,k in [*SCENES.items(),('title','dream')]:
        case=read(arm/(key+'-picture.json'))
        play=core/'gameplay'
        pic=case['picture']
        assert pic['reference_diff']==(7628 if k=='simon' else 0)
        assert pic['pin_sha256']==sha((play/(key+'-pins.txt')).read_bytes())==sha((prior(k)/(key+'-pins.txt')).read_bytes())
        assert all(p['reconstructed_pixels']==57344 and not p['reconstructed_mismatches'] for p in pic['plans'].values())
        assert all(case['ack'][mode]['new']==case['ack'][mode]['old'] for mode in ('debug','release'))
        if key!='title':
            case['roundtrip']=passed(play,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels')
            case['spi']=passed(core,key+'-checkpoint','cart SPI 2658 words')
            assert r['saves'][k]['gameplay_payload']==sha((core/(key+'-gameplay.bin')).read_bytes())
        r['cases'][key]=case
    r['scope']='Reused Mesen scripts and NMI inputs. New RTL slots and raster for each game. ARM FAT simulation and 65816 fixed-tile replay. Physical validation and FPS pending.'
    return r

def pack(arm,core):
    r=verify(arm,core)
    package_pair(arm,core,r,work=OUT,source=PRIOR,archives=PREV['archives'],retired=RETIRED,
                 target=TARGET,filename=NAME,expected_count=28)
    for mode,item in r['archives'].items():
        assert item['saved_bytes']==sum(r['retired_bytes'].values())-r['fit']['image_bytes']
        with ZipFile(OUT/'handoff'/item['zip']) as z, ZipFile(PRIOR/'handoff'/PREV['archives'][mode]['zip']) as old:
            common=TARGET-{NAME}
            assert len(common)==27 and all(z.read('sd2snes/'+k)==old.read('sd2snes/'+k) for k in common)
            assert not any('RESTORE' in k.upper() for k in z.namelist())
            files=set(json.loads(z.read('manifest.json'))['files'])
            assert not files&RETIRED and sorted(files)==r['arm']['files']
    (REPO/'analysis/nes-boards1364.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])

if __name__=='__main__':
    arm,core=[OUT/k for k in sys.argv[1:3]]
    if 'audit' in sys.argv[3:]:print(audit(arm,core)['retired_bytes'])
    else:pack(arm,core)
