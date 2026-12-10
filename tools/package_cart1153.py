"""Validate the MMC5 profile against the recorded CPU ports and the two ARM links."""
from test_cart1153 import OUT,PRIOR,pad,regs,scene,SAMPLES,SAVE,CARTS,GAMES,struct
from compare_cart120 import render
from package_cart1104 import passed
from package_cart1148 import verify_boards
from check_cart1153 import ARGS
from verify_cart1151 import regression
from collections import Counter

def picture(key,*,blank_chr=False):
    frame=int(key[3:])*60+1
    pattern=scene(key,OUT/'following')[1800:67336]
    if key=='dq1'+str(SAVE):
        saved=(OUT/(key+'-gameplay.bin')).read_bytes()
        assert saved[1800:67336]==pattern
    bank=int(regs(frame)['mapper.chrBanks7'])&7
    page=pattern[8192*bank:8192*(bank+1)]
    assert len(page)==8192
    return render(OUT,key,1153,OUT,CARTS,GAMES['dq1'],bytes(8192) if blank_chr else page)

def wiring():
    writes=list(struct.iter_unpack('<HHB',(OUT/'dq1.ports').read_bytes()))
    values={}
    for _,a,v in writes:
        if a<0x6000:values.setdefault(a,set()).add(v)
    for a,v in {0x5100:3,0x5101:0,0x5102:2,0x5103:1,0x5105:68,0x5130:0,0x5203:150,0x5204:128}.items():
        assert values[a]=={v}
    assert values[0x5127]==set(range(8))
    assert all(a<0x5c00 for a in values)
    records=(OUT/'dq1.states').read_text().split('FRAME ')[1:]
    assert len(records)==240
    bank_hist=Counter()
    for item in records:
        frame=int(item.splitlines()[0])
        r=dict(row.split('=',1) for row in item.splitlines()[1:])
        for i in range(4):
            reg=int(r['mapper.prgBanks'+str(i+1)])
            assert (i==3 or reg&128) and reg&31==int(r['page'+str(i)])
        bank_hist[int(r['mapper.chrBanks7'])&7]+=1
    lines=[l.split() for l in (OUT/'banks.trace').read_text().splitlines()]
    glyph=[r for r in lines if r[3]=='2007' and int(r[7],16)<8192]
    assert glyph and all(int(r[5])==4 and int(r[1])>=240 for r in glyph)
    assert 'PASS CHR glyph restored and updated' in (OUT/'dq122-vsim.log').read_text(errors='replace')
    return dict(prg_windows=960,pattern_banks=bank_hist,vblank_pattern_writes=len(glyph),
                changed_glyph_bytes_checked=8,
                legacy_matches=regression(OUT),
                snapshot=passed('snapshot','PASS SRAM display snapshot',OUT),
                boot=passed('boot-nes-cart1153','PASS 1153 debug and fast boot',OUT),
                admission=passed('admit-nes-cart1153','PASS 1153 live capture and retirement',OUT))

if __name__=='__main__':
    verify_boards(1153,PRIOR,ARGS,{'dq1':[*SAMPLES,SAVE]},{'dq1':SAVE},picture,scene,pad,
        routes={'m5d':'fit-m5d'},variant='MMC5-256',mmc5_ram=True,banked_chr=True,
        offsets=(),control='dq137',expected=109,end=0xb7,paired={},wiring=wiring)
