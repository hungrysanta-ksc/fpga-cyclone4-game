"""Compare the released plans to PPU samples and bind the Bandai image to the ZIPs."""
import json
import check_cart_stage1057 as stage
from check_cart1134 import FOLDERS
from play_cart1135 import ROOT,OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1135 import scene
from package_cart1104 import passed,package
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1135-{key}','PASS replay normal=',OUT)
    assert 'valid=1' in replay[-1],replay
    parts=fields(key,OUT=OUT,edition=1135)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    _,p,c,_=CARTS['b159']
    pattern=rom(key).read_bytes()[16+2**p:]
    assert len(pattern)==2**c
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['mask']==0x1e and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(planner=plans,replay=replay,reference_pixels=picture(OUT,key))



def verify():
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    assert 'PASS 4096 files' in (OUT/'check.log').read_text(errors='replace')
    audit=[r for f in OUT.glob('audit*.json') for r in json.loads(f.read_bytes())]
    assert len(audit)==91 and sum(r['result']=='loader_pass' for r in audit)==82
    assert [r['crc32'] for r in audit if r['prior_id']!=r['header_id']]==['fea7de5c']
    ref=json.loads((OUT.with_name('nes-cart1122')/'reference.json').read_bytes())
    for row in json.loads((ROOT/'analysis/nes-cart1133-nes5.json').read_bytes())['nes5']:
        ref[row['crc32']]=dict(frames=1200,trace_sha256=row['reference']['trace_sha256'])
    (OUT/'reference.json').write_text(json.dumps(ref))
    for i,path in enumerate([OUT,OUT/'following']):
        assert (path/'knight.trace').read_bytes().startswith(f'{3900+i} '.encode())
    # This CHR ROM board keeps EEPROM in an internal M9K only.
    route=OUT/'ram-b159'
    assert len((route/'sram.tsv').read_bytes().splitlines())==1
    assert "assign RAM_OE=1;assign RAM_WE=1;assign RAM_DATA=8'hzz;" in (OUT/'b159/fxpak_nes_screen137_top.sv').read_text()
    log=(route/'map.log').read_text(errors='replace')
    assert all(f'Pin "RAM_{pin}" is stuck at VCC' in log for pin in ('OE','WE'))
    assert passed('loader-b159','PASS b159 00060000 write, readback, bank fault, retained restart, STOP',OUT)
    return dict(knight=render('knight'),battery_bytes=128,external_sram_disabled=True,
                release_timer_and_reset=True,serial=passed('registers-b159','128 ACK, 1024 data bits',OUT),
                cache=passed('cache','PASS 65536 cache comparisons',OUT))

if __name__=='__main__':
    package(edition=1135,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'knight':'SD Gundam Gaiden 1 Rev 1, party inside castle after dialogue, NMI 3900'},
            register_pass='PASS Bandai',collections=FOLDERS,extra=verify(),fit_prefix='ram-')
