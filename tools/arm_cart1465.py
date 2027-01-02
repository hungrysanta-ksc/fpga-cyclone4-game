# SPDX-License-Identifier: MIT
"""Exercise linked ARM input, planner, queue retirement and HDMA, with a simulated peer."""
from prepare_cart1465 import OUT
from verify_fps1371 import layout,Replay,blocks,V
import struct,json

def test(mode,chip):
    root=OUT/'trial'
    l=layout(root,mode)
    a=Replay(root,mode,l)
    result=[]
    mask=[30,30,6,30,6,30,30,6,6,30,30]
    def fields(x):
        # Constant synthetic tile. Validate full backdrop with nonuniform
        # unused colors as at both Tenchi field boundaries.
        pal=[15,39,25,41]*8
        if x==6:return [[0]*33,[0]*224,[],[],[0]*224,pal,[],[]]
        return [[1]*33,[y%8 for y in range(224)],[],[],[30<<36]*224,pal,[],[]]
    a.restart([blocks(fields(x),generation=g) for g,x in enumerate(mask,1)])
    a.uc.mem_write(a.symbols['nes_board_id'],bytes([chip]))
    v=l['nes_native_video165']
    def get(field,n):return bytes(a.uc.mem_read(V+v[field],n))
    for i,x in enumerate(mask,1):
        assert a.play_frame(i) and a.peer.active_gen==i and a.peer.sent==a.peer.retired,(mode,chip,i)
        raw=get('hdma',int.from_bytes(get('hdma_size',2),'little'))
        assert raw[-1]==0 and len(raw)%5==1
        ys=[]
        for count,hofs,vofs in struct.iter_unpack('<BHH',raw[:-1]):
            assert 1<=count<=127
            ys.extend([vofs]*count)
        assert len(ys)==224
        hidden=all(((y+dy+1)&255)>>3==31 for y,dy in enumerate(ys))
        assert hidden==(x==6),(hidden,i)
        if hidden:assert not any(get('map',4096)[31*64:32*64])
        result.append(int(hidden))
    print('PASS',mode,chip,result,flush=True)
    return result
if __name__=='__main__':
    report={mode:{chip:test(mode,chip) for chip in (132,191)} for mode in ('debug','release')}
    (OUT/'arm.json').write_text(json.dumps(report))
