"""Bind four replacement bitstreams to their routes and six in-game replays."""
import json
from zipfile import ZipFile
from prepare_cart1102 import ROOT,PRIOR,OUT,CARTS
from play_cart1102 import GAMES
from test_cart1102 import seed
from check_cart1102 import reload,menu_ids
from package_nes_kirby1027 import programmer,timing,digest,decode
from package_surom1085 import archives

ROUTES={'m4-32':'04','tf':'02','chrrom':'03','m3':'01'}
SCENES={'adv':'field near ladder','usa':'first door','cap':'post-opening meeting',
        'kirby':'Vegetable Valley','moai':'first stage','dq':'chapter 1 castle'}

def passed(name,needle):
    log=(OUT/(name+'-vsim.log')).read_text(errors='replace')
    assert '# Errors: 0,' in log and '** Fatal' not in log and needle in log,name
    return [s[2:] for s in log.splitlines() if s.startswith(('# PASS ','# SCENE ','# Game restored=','# SAVE '))]

def package():
    prior=json.loads((ROOT/'analysis/nes-cart1101.json').read_bytes())
    arm=json.loads((OUT/'arm.json').read_bytes())
    fw={k:digest((OUT/k/'link/src/obj-nes-100/firmware.stm').read_bytes()) for k in prior['archives']}
    reports,images,trials={},{},[]
    su=OUT.parent/'nes-cart1092/su'
    routed=su.parent/'route-su'
    for f in su.rglob('*'):
        if f.is_file():assert f.read_bytes()==(routed/'inputs'/f.relative_to(su)).read_bytes(),f
    for mode in prior['archives'].values():
        with ZipFile(PRIOR/mode['zip']) as z:
            assert decode(z.read('sd2snes/nes-su.bi3'))==(routed/'board.rbf').read_bytes()
    for n,i in ROUTES.items():
        route=OUT/f'fit-{n}-{i}'
        for common in ('nes_checkpoint_spi.sv','sink-program.hex'):
            assert (OUT/n/common).read_bytes()==(su/common).read_bytes()
        for f in (OUT/n).rglob('*'):
            if f.is_file():assert f.read_bytes()==(route/'inputs'/f.relative_to(OUT/n)).read_bytes(),f
        report=reports[n]=timing(route)
        report['loader']=passed('loader-'+n,'retained restart, STOP')
        image,proof=programmer(route,route,1102)
        report.update(route=route.name,rbf_sha256=proof['rbf_sha256'],board_sha256=digest(image))
        images['nes-'+n+'.bi3']=image
    for key,(n,crc) in GAMES.items():
        assert arm[key]['menu']['menu_released'] and arm[key]['debug']==arm[key]['release']==21264
        data=(OUT/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and data!=seed(key)
        trace=passed(key,'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels')
        assert len([l for l in trace if 'visible pixels=61440' in l])==3
        assert 'SAVE gameplay words=2658' in trace
        fingerprint=reports[n]['board_sha256'] if n!='su' else prior['archives']['debug']['files']['nes-su.bi3']
        trials.append(dict(game=key,rom_crc32=f'{crc:08x}',scene=SCENES[key],continued=True,cold_load=True,
            saved_bytes=len(data),saved_sha256=digest(data),compared_pixels=61440,cpu_fetches=64,trace=trace,
            firmware=fw,board_sha256=fingerprint,reloaded={m:reload(key,m,data) for m in fw}))
    incident=[passed('incident-'+str(i),f'fixed={i} trials=32') for i in (0,1)]
    menu={k:next(l for l in (OUT/f'menu-{k}.log').read_text(errors='replace').splitlines()
                 if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report=dict(edition=1102,baseline=1101,archives={},arm=arm,boards=reports,menu=menu,incident=incident,
        gameplay_roundtrips=trials,scope='Mesen pre-roll at NMI. CPU, RAM, mapper and PPU initialization for native SAVE/STOP/LOAD. Separate ARM FAT, SNES menu and physical ROM bus tests. No physical 1102 results yet.')
    report['spi']=passed('checkpoint','PASS cart SPI 2658 words each way')
    report['menu_board_ids']={mode:menu_ids(mode) for mode in fw}
    report['surom_rbf_sha256']=digest((routed/'board.rbf').read_bytes())
    archives(report,PRIOR,OUT,prior,images,'nes-cart1102')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert old.keys()==item['files'].keys()
        assert {f for f in old if old[f]!=item['files'][f]}==set(images)|{'firmware.stm'}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in old)
    (ROOT/'analysis/nes-cart1102.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':package()
