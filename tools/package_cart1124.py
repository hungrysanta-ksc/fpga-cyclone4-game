"""Compare the released plans to PPU samples and bind the FME-7 image to the ZIPs."""
import json,struct
from play_cart1124 import FRAME,verify_control
from prepare_cart1124 import OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1124 import scene
from package_cart1104 import passed,package
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1124-{key}','PASS replay normal=',OUT)
    assert replay[-1]=='PASS replay normal=224 blank=0 raw=0 clip=224 valid=1'
    parts=fields(key,OUT=OUT,edition=1124)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    _,p,c,_=CARTS[GAMES[key][0]]
    pattern=rom(key).read_bytes()[16+2**p:]
    assert len(pattern)==2**c
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['mask']==0x1a and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(planner=plans,replay=replay,reference_pixels=picture(OUT,key))


def verify():
    key='bat'
    for folder,n in ((OUT,FRAME),(OUT/'following',FRAME+1)):
        assert (folder/'bat.trace').read_bytes().startswith(f'{n} '.encode())
    entries=list(struct.iter_unpack('<HBB',(OUT/'bat.trace').read_bytes().rsplit(b'FMELOG',1)[1]))
    assert set(c for _,c,v in entries)==set(range(16))
    assert {v for _,c,v in entries if c==8}=={0}
    irq=sum(c==13 and v==129 for _,c,v in entries)
    assert irq>0 and any(c==13 and v==0 for _,c,v in entries)
    # CHR ROM uses PSRAM. The auxiliary SRAM interface must be inactive.
    route=OUT/'clip-fm1'
    top=(route/'inputs/fxpak_nes_screen137_top.sv').read_text()
    assert "assign RAM_ADDR=0;assign RAM_OE=1;assign RAM_WE=1;assign RAM_DATA=8'hzz;" in top
    fit=(route/'fit.log').read_text(errors='replace')
    assert all(f'Pin RAM_DATA[{i}] has a permanently disabled output enable' in fit for i in range(8))
    assert len((route/'sram.tsv').read_text().splitlines())==1
    for suffix in ('','-nes2','-nes3','-nes4'):
        path='audit'+suffix+'.json'
        before,after=[json.loads((base/path).read_bytes()) for base in (PRIOR,OUT)]
        assert [(r['crc32'],r['header_id']) for r in before]==[(r['crc32'],r['prior_id']) for r in after]
        assert all(r['result']=='loader_pass' for r in after if r['prior_id'])
        assert {int(r['crc32'],16) for r in after if r['header_id']!=r['prior_id']}==({GAMES[key][1]} if suffix=='-nes4' else set())
    for mode,expected in [('debug',1),('release',0)]:
        blob=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert len(blob)<=212992 and b'debug1123' not in blob
        for log in ('progress','game-last','stop','frame'):
            assert blob.count(('nes-'+log+'-debug1124.').encode())==expected
    # Check the exact same capture/65816 interface used by the independent window implementation.
    for file in ('nes_sink_bridge165.sv','nes_sink_bus165.sv','nes_sink_spi165.sv','sink-program.hex'):
        assert (OUT/'fm1'/file).read_bytes()==(OUT.with_name('nes-cart1106')/'m4sc'/file).read_bytes()
    masks=verify_control()
    return {key:dict(frame_end_masks={hex(v):masks.count(v) for v in sorted(set(masks))},mapper_writes=len(entries),irq_enables=irq,low_window=[0],
                     external_sram=False,**render(key))}

if __name__=='__main__':
    package(edition=1124,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'bat':f'Batman (J), stage 1 after Start, NMI {FRAME}'},register_pass='PASS FME-7',fit_prefix='clip-',
            collections=('test','nes2','nes3','nes4'),extra=verify(),reference_dir=OUT.with_name('nes-cart1122'))
