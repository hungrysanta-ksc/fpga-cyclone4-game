from compare_cart120 import index,render
from play_cart1151 import *
from test_cart1151 import seed,SAVE as WALK,SAMPLES as CHECKS
from collections import Counter
import struct

SAMPLES={'dq3':[*CHECKS,WALK]}
SAVE={'dq3':WALK}

def picture(key,*,blank_chr=False):
    pattern=seed(key,OUT=OUT/'following')[1800:9992]
    if key=='dq3'+str(WALK):
        assert (OUT/(key+'-gameplay.bin')).read_bytes()[1800:9992]==pattern
    if blank_chr:pattern=bytes(len(pattern))
    return render(OUT,key,1151,OUT,CARTS,GAMES['dq3'],pattern)

def regression(firmware=OUT):
    """Send the two preceding editions' captured inputs to both new ARM links."""
    import verify_cart1150 as a,verify_cart1149 as b
    matches=[]
    for edition,m in [(1150,a),(1149,b)]:
        for game,seconds in m.SAMPLES.items():
            board=m.GAMES[game]
            data=m.rom(game).read_bytes()[16+(1<<m.CARTS[board[0]][1]):]
            for sec in seconds:
                key=game+str(sec)
                result=render(m.OUT,key,edition,firmware,m.CARTS,board,data)
                assert result['status']=='match',(key,result)
                matches.append(key)
    import play_cart1136 as m
    pattern=seed('dqk',OUT=m.OUT/'following')[1800:9992]
    result=render(m.OUT,'dqk',1136,firmware,m.CARTS,m.GAMES['dqk'],pattern)
    assert result['status']=='match',result
    return matches+['dqk']

def wiring(firmware=OUT):
    # Compare the port trace with independently resolved CPU addresses at each NMI.
    writes=list(struct.iter_unpack('<HHB',(OUT/'dq3.ports').read_bytes()))
    expected={0x5100:1,0x5101:0,0x5102:2,0x5103:1,0x5104:2,0x5105:0x44,0x5113:0,
              0x5117:0xbe,0x5127:0,0x512b:0,0x5130:0,0x5200:0,0x5204:0}
    regs=Counter()
    for _,addr,v in writes:
        if addr<0x5c00:
            regs[f'{addr:04x}']+=1
            if addr==0x5115:assert v&128
            else:assert expected[addr]==v
    assert all(f'{a:04x}' in regs for a in expected)
    memory={}
    j=0
    checks=0
    records=(OUT/'dq3.states').read_text().split('FRAME ')[1:]
    assert len(records)==240
    for item in records:
        frame=int(item.splitlines()[0])
        while j<len(writes) and writes[j][0]<frame:
            _,addr,value=writes[j]
            memory[addr]=value
            j+=1
        pages=[int(line.split('=')[1]) for line in item.splitlines() if line.startswith('page')]
        bank=memory[0x5115]&62
        assert pages==[bank,bank+1,62,63],(frame,pages,bank)
        base=OUT/'following' if frame%60 else OUT
        meta,raw=(base/f'dq3{frame//60}.trace').read_bytes().split(b'\n',1)
        assert int(meta.split()[25])==memory[0x5115]
        raw=raw[4384:]
        for k,expected_size in enumerate((8192,0,8192)):
            size=struct.unpack_from('<I',raw)[0]
            assert size==expected_size,(size,expected_size)
            if k==0:sram=raw[4:4+size]
            raw=raw[4+size:]
        state=raw[:1024]+sram
        for a,v in memory.items():
            if a<0x5c00:continue
            pos=a-0x5c00
            assert state[pos]==v,(frame,a,state[pos],v)
            checks+=1
    return dict(legacy_matches=regression(firmware),writes=len(writes),registers=regs,prg_windows=4*len(records),known_ram_bytes_checked=checks,
                exram_writes=sum(0x5c00<=a<0x6000 for _,a,_ in writes),sram_writes=sum(a>=0x6000 for _,a,_ in writes))

if __name__=='__main__':
    print(wiring())
    for i in SAMPLES['dq3']:print(i,picture('dq3'+str(i))['status'])
