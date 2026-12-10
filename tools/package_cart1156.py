"""Require a physical SPI reproducer, not only the fast state-word test."""
from prepare_cart1154 import OUT as REF
from test_cart1154 import scene,SAMPLES,SAVE,pad
from prepare_cart1156 import OUT,PRIOR,ARGS,CARTS,GAMES,rom
from package_cart1104 import passed
from package_cart1148 import verify_boards
from compare_cart120 import render
from verify_cart1151 import regression
from pathlib import Path

def picture(key,*,blank_chr=False):
    live=key=='zrev'+str(SAVE)
    root=OUT if live else REF
    if live:assert (OUT/(key+'-pins.txt')).read_bytes()==(PRIOR/(key+'-pins.txt')).read_bytes()
    pattern=rom('zrev').read_bytes()[16+524288:]
    return render(root,key,1156 if live else 1154,OUT,CARTS,GAMES['zrev'],bytes(len(pattern)) if blank_chr else pattern)

def evidence():
    def files(root):return {f.relative_to(root):f.read_bytes() for f in root.rglob('*') if f.is_file()}
    old,new=files(PRIOR/'m5z'),files(OUT/'m5z')
    assert old.keys()==new.keys()
    changed=sorted(str(k) for k in old if old[k]!=new[k])
    assert changed==[str(Path('rtl/nes.v'))]
    for mode in ('debug','release'):
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert (b'ZB15' in fw)==(mode=='debug')
    from bus_cart1156 import slot_arm
    from edge_cart1156 import recorded,transitions
    data=recorded(*[(Path.home()/'Downloads'/f'nes-{f}-debug1155.bin').read_bytes() for f in ('stop','frame')])
    data['reference_writes_21_to_22_extended']=transitions()
    assert data['reference_writes_21_to_22_extended']==1208
    checks={}
    for root in (PRIOR,OUT):
        for suffix in ('','-phase2'):
            key='edge-'+root.name+suffix
            checks[key]=passed(key,'PASS background ROM deadline matrix',OUT)
            raw=(OUT/(key+'-vsim.log')).read_text(errors='replace')
            if root==PRIOR:assert 'snap b202cc2016262003 01b5a800400c0c0e' in raw.lower()
            else:assert 'PASS STOP on new page' in raw
    assert (OUT/'zrev50-gameplay.bin').read_bytes()==(PRIOR/'zrev50-gameplay.bin').read_bytes()
    verified={m:slot_arm(OUT,m) for m in ('debug','release')}
    assert len(set(verified.values()))==1
    for prefix in ('','slot-'):
        checks[prefix+'cancel']=passed(prefix+'cancel','PASS STOP during restore',OUT)
        checks[prefix+'full']=passed(prefix+'full','PASS physical slot 2785 SPI words',OUT)
        assert 'TRANSIENT' not in (OUT/(prefix+'full-vsim.log')).read_text(errors='replace')
    return dict(debug1155=data,linked_slot=verified,changed=changed,checks=checks,
        epoch=passed('limit','PASS epoch boundary and reset',OUT),
        boot=passed('boot-nes-cart1156','PASS 1156 debug and fast boot',OUT),
        admission=passed('admit-nes-cart1156','PASS 1156 live capture and retirement',OUT),
        reused_1154_raster=[i for i in SAMPLES if i!=SAVE],legacy_matches=regression(OUT))
if __name__=='__main__':
    from shutil import copyfile
    (OUT/'following').mkdir(exist_ok=True)
    copyfile(REF/'following/zrev50.png',OUT/'following/zrev50.png')
    verify_boards(1156,PRIOR,ARGS,{'zrev':SAMPLES},{'zrev':SAVE},picture,scene,pad,
        routes={'m5z':'fit-m5z'},variant='MMC5-512x512',mmc5_rom=True,
        offsets=(),control='zrev50',expected=110,end=0xb8,paired={'zrev':119},wiring=evidence,
        reference=REF,replace_images=('nes-m5z.bi3',))
