"""Use synchronized 1151 references and retest the changed boot boundary."""
from prepare_cart1152 import OUT,PRIOR
from play_cart1151 import pad,CARTS,GAMES
from verify_cart1151 import SAMPLES,SAVE,wiring,render,seed
from check_cart1152 import ARGS
from test_cart1151 import scene
from package_cart1104 import passed
from package_cart1148 import verify_boards

def evidence():
    before,after=PRIOR/'m5s',OUT/'m5s'
    def paths(p):return {f.relative_to(p) for f in p.rglob('*') if f.is_file()}
    assert paths(before)==paths(after)
    changed=[str(f) for f in paths(before) if (before/f).read_bytes()!=(after/f).read_bytes()]
    assert changed==['nes_source_epoch207.sv']
    return dict(boot_before=passed('boot-nes-cart1151','PASS reproduced 1151 blocked capture',OUT),
                boot_after=passed('boot-nes-cart1152','PASS 1152 debug and fast boot',OUT),
                gameplay_before=passed('admit-nes-cart1151','PASS 1151 lease fault',OUT),
                gameplay_after=passed('admit-nes-cart1152','PASS 1152 live capture and retirement',OUT),
                changed=changed,reused_raster_samples=[1,7,29,39],new_gameplay_sample=37,
                reference=wiring(OUT))

def picture(key,*,blank_chr=False):
    walking=key=='dq3'+str(SAVE['dq3'])
    root=OUT if walking else PRIOR
    pattern=seed(key,OUT=PRIOR/'following')[1800:9992]
    if walking:
        assert (OUT/(key+'-gameplay.bin')).read_bytes()[1800:9992]==pattern
        assert (OUT/(key+'-pins.txt')).read_bytes()==(PRIOR/(key+'-pins.txt')).read_bytes()
    if blank_chr:pattern=bytes(len(pattern))
    return render(root,key,1152 if walking else 1151,OUT,CARTS,GAMES['dq3'],pattern)

if __name__=='__main__':
    # Consume the live ownership replay, including the epoch check, for the new frame.
    from shutil import copyfile
    passed('admit-nes-cart1152','PASS 1152 live capture and retirement',OUT)
    copyfile(OUT/'admit-nes-cart1152-vsim.log',OUT/'replay-1152-dq337-vsim.log')
    verify_boards(1152,PRIOR,ARGS,SAMPLES,SAVE,picture,scene,pad,
                  routes={'m5s':'fit-m5s'},variant='MMC5-512',mmc5_ram=True,
                  offsets=(),control='dq337',expected=108,end=0xb6,paired={},wiring=evidence,
                  reference=PRIOR,replace_images=('nes-m5s.bi3',))
