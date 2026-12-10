"""Require a physical SPI reproducer, not only the fast state-word test."""
from test_cart1154 import scene,SAMPLES,SAVE,pad
from prepare_cart1155 import OUT,PRIOR,ARGS,CARTS,GAMES,rom
from package_cart1104 import passed
from package_cart1148 import verify_boards
from compare_cart120 import render
from verify_cart1151 import regression
import json

def picture(key,*,blank_chr=False):
    live=key=='zrev'+str(SAVE)
    root=OUT if live else PRIOR
    if live:assert (OUT/(key+'-pins.txt')).read_bytes()==(PRIOR/(key+'-pins.txt')).read_bytes()
    pattern=rom('zrev').read_bytes()[16+524288:]
    return render(root,key,1155 if live else 1154,OUT,CARTS,GAMES['zrev'],bytes(len(pattern)) if blank_chr else pattern)

def evidence():
    def files(root):return {f.relative_to(root):f.read_bytes() for f in root.rglob('*') if f.is_file()}
    old,new=files(PRIOR/'m5z'),files(OUT/'m5z')
    assert old.keys()==new.keys()
    changed=sorted(str(k) for k in old if old[k]!=new[k])
    assert changed==['nes_live_joint.sv','nes_source_epoch207.sv']
    for mode in ('debug','release'):
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert (b'ZB15' in fw)==(mode=='debug')
    oldlog=(OUT/'old-vsim.log').read_text(errors='replace')
    assert 'REPRO checkpoint refused word=2' in oldlog and 'idle=0 paused=1 pending=0' in oldlog
    full=passed('full','PASS physical slot 2785 SPI words',OUT)
    assert (OUT/'zrev50-gameplay.bin').read_bytes()==(PRIOR/'zrev50-gameplay.bin').read_bytes()
    assert 'TRANSIENT' not in (OUT/'full-vsim.log').read_text(errors='replace')
    from bus_cart1155 import slot_arm
    slot=(OUT/'slot-old-vsim.log').read_text(errors='replace')
    assert 'REPRO checkpoint refused word=2 after address=07dcd9' in slot
    assert 'DENIED index=    2 idle=0 paused=1 pending=0' in slot
    assert 'TRANSIENT' not in (OUT/'slot-full-vsim.log').read_text(errors='replace')
    verified={root.name+'-'+m:slot_arm(root,m) for root in (PRIOR,OUT) for m in ('debug','release')}
    assert len(set(verified.values()))==1
    user=dict(linked_load=verified,prior=[l[2:] for l in slot.splitlines() if l.startswith(('# TRANSIENT','# DENIED','# REPRO'))],
              partial=passed('slot-cancel','PASS STOP during restore',OUT),
              fixed=passed('slot-full','PASS physical slot 2785 SPI words',OUT))
    profile=json.loads((OUT/'profile.json').read_text())
    assert [r['second'] for r in profile]==SAMPLES
    return dict(user_slot=user,changed=changed,prior_replay=[l[2:] for l in oldlog.splitlines() if l.startswith(('# TRANSIENT','# DENIED','# REPRO'))],
        physical_spi=full,partial=passed('cancel','PASS STOP during restore',OUT),
        epoch=passed('limit','PASS epoch boundary and reset',OUT),
        boot=passed('boot-nes-cart1155','PASS 1155 debug and fast boot',OUT),
        admission=passed('admit-nes-cart1155','PASS 1155 live capture and retirement',OUT),
        reused_1154_raster=[i for i in SAMPLES if i!=SAVE],legacy_matches=regression(OUT),
        same_image_repeated=profile)
if __name__=='__main__':
    from shutil import copyfile
    (OUT/'following').mkdir(exist_ok=True)
    copyfile(PRIOR/'following/zrev50.png',OUT/'following/zrev50.png')
    verify_boards(1155,PRIOR,ARGS,{'zrev':SAMPLES},{'zrev':SAVE},picture,scene,pad,
        routes={'m5z':'fit-m5zb'},variant='MMC5-512x512',mmc5_rom=True,
        offsets=(),control='zrev50',expected=110,end=0xb8,paired={'zrev':119},wiring=evidence,
        reference=PRIOR,replace_images=('nes-m5z.bi3',))
