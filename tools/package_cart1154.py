"""Validate the MMC5 profile against the recorded CPU ports and the two ARM links."""
from test_cart1154 import OUT,PRIOR,pad,history,rom,scene,SAMPLES,SAVE,CARTS,GAMES,struct
from compare_cart120 import render
from package_cart1104 import passed
from package_cart1148 import verify_boards
from check_cart1154 import ARGS
from verify_cart1151 import regression
from collections import Counter


def picture(key,*,blank_chr=False):
    pattern=rom('zrev').read_bytes()[16+524288:]
    assert len(pattern)==524288
    return render(OUT,key,1154,OUT,CARTS,GAMES['zrev'],bytes(len(pattern)) if blank_chr else pattern)

def wiring():
    records=(OUT/'zrev.states').read_text().split('FRAME ')[1:]
    assert len(records)==239
    high=Counter()
    for item in records:
        frame=int(item.splitlines()[0])
        r=dict(row.split('=',1) for row in item.splitlines()[1:])
        regs,upper,_=history()[frame]
        assert regs[0x5100]==1 and regs[0x5101]==3 and regs[0x5113]==0
        for i in range(4):
            bank=regs[0x5115 if i<2 else 0x5117]
            assert bank&128 and (bank&62)+(i&1)==int(r['page'+str(i)])
        for i in range(8):
            assert int(r['mapper.chrBanks'+str(i)])==regs.get(0x5120+i,0)+(((upper>>(2*i))&3)<<8)
        high[regs[0x5130]]+=1
    assert set(high)=={0,1}
    return dict(prg_windows=len(records)*4,chr_registers=len(records)*8,upper_at_nmi=high,
        legacy_matches=regression(OUT),
        boot=passed('boot-nes-cart1154','PASS 1154 debug and fast boot',OUT),
        admission=passed('admit-nes-cart1154','PASS 1154 live capture and retirement',OUT))

if __name__=='__main__':
    verify_boards(1154,PRIOR,ARGS,{'zrev':SAMPLES},{'zrev':SAVE},picture,scene,pad,
        routes={'m5z':'fit-m5z'},variant='MMC5-512x512',mmc5_rom=True,
        offsets=(),control='zrev50',expected=110,end=0xb8,paired={'zrev':119},wiring=wiring)
