"""Gate both 1103 roots on match replay, final links, routed inputs and STOP."""
import json
from prepare_fme1103 import ROOT,OUT,BOARD,PRIOR
from test_fme1103 import seed
from check_fme1103 import ARGS,menu_ids
from check_cart1102 import reload
from package_nes_kirby1027 import programmer,timing,digest,decode
from package_surom1085 import archives

def passed(name,needle):
    log=(OUT/(name+'-vsim.log')).read_text(errors='replace')
    assert '# Errors: 0,' in log and '** Fatal' not in log and needle in log,name
    return [s[2:] for s in log.splitlines() if s.startswith(('# PASS ','# SCENE ','# Game restored=','# SAVE '))]

def package():
    prior=json.loads((ROOT/'analysis/nes-cart1102.json').read_bytes())
    arm=json.loads((OUT/'arm.json').read_bytes())
    path=OUT/'fit01'
    for f in BOARD.rglob('*'):
        if f.is_file():assert f.read_bytes()==(path/'inputs'/f.relative_to(BOARD)).read_bytes(),f
    board=timing(path)
    board['loader']=passed('loader-fme','retained restart, STOP')
    board['registers']=passed('mapper','PASS FME-7')
    image,proof=programmer(path,path,1103)
    assert decode(image)==(path/'board.rbf').read_bytes()
    board.update(route=path.name,rbf_sha256=proof['rbf_sha256'],board_sha256=digest(image))
    key='danpei'
    assert arm[key]['menu']['menu_released'] and arm[key]['debug']==arm[key]['release']==21264
    data=(OUT/'danpei-gameplay.bin').read_bytes()
    assert len(data)==21264 and data!=seed(key)
    trace=passed(key,'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels')
    assert len([l for l in trace if 'visible pixels=61440' in l])==3
    assert 'SAVE gameplay words=2658' in trace
    fw={k:digest((OUT/k/'link/src/obj-nes-100/firmware.stm').read_bytes()) for k in prior['archives']}
    trials=[dict(game=key,rom_crc32='4f565c1e',scene='First match after selecting teams, frame 2700',
        continued=True,cold_load=True,saved_bytes=len(data),saved_sha256=digest(data),
        compared_pixels=61440,cpu_fetches=64,trace=trace,firmware=fw,board_sha256=digest(image),
        reloaded={m:reload(key,m,data,**ARGS) for m in fw})]
    menu={k:next(l for l in (OUT/f'menu-{k}.log').read_text(errors='replace').splitlines()
                 if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report=dict(edition=1103,baseline=1102,archives={},arm=arm,boards={'fme':board},menu=menu,
        gameplay_roundtrips=trials,scope='Mesen first match NMI seed. RTL SAVE/STOP/cold LOAD playback. Separate ARM FAT and SNES menu tests. No Sunsoft 5B audio or physical results.')
    report['spi']=passed('checkpoint','PASS cart SPI 2658 words each way')
    report['menu_board_ids']={mode:menu_ids(mode,OUT,0x94) for mode in fw}
    report['castle_reference']=json.loads((OUT/'castle.json').read_bytes())
    archives(report,PRIOR,OUT,prior,{'nes-fme.bi3':image},'nes-cart1103')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert set(old)|{'nes-fme.bi3'}==set(item['files'])
        assert {f for f in old if old[f]!=item['files'][f]}=={'firmware.stm'}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in item['files'])
    (ROOT/'analysis/nes-cart1103.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':package()
