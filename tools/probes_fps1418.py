# SPDX-License-Identifier: MIT
"""Exercise both transition windows in the linked debug ELF. Synthetic clock only."""
import struct
from check_nes_hybrid1275 import W
from stream_fps1417 import Trial,layout
from stream_fps1417 import blocks,frame,state
from prepare_fps1418 import ARM
from decode_cart1155 import decode

def test(scene,tick,count,base,edition=1418):
    class Meter(Trial):
        def transfer(self,u,addr,size,user):
            u.mem_write(0xe0001004,struct.pack('<I',(1+len(self.calls))*2048))
            super().transfer(u,addr,size,user)
    m=Meter(ARM,'debug',layout(ARM,'debug'))
    seq=[blocks([[0]*33,[0]*224,[],[],[0]*224,[15]*32,[],[]],generation=i) for i in range(1,9)]
    start,step=(668,3) if scene=='entry' else (2988,4)
    last=None
    for k in range(start,start+step*count,step):
        mem=state('u'+str(k+1))[784:8976]
        packets=blocks(frame(k),generation=len(seq)+1)
        if mem==last:
            b=bytearray(packets[0]);b[11]|=8;packets[0]=bytes(b)
        seq.append(packets)
        last=mem
    m.restart(seq)
    m.uc.mem_write(m.symbols['nes_board_id'],bytes([164]))
    # Session began at tick zero. Keep the first eight blank frames outside the window.
    m.uc.mem_write(W-16,bytes.fromhex('02 48 70 47'))
    m.uc.ctl_remove_cache(W-16,W)
    for g in range(1,count+9):
        m.uc.mem_write(W-4,struct.pack('<I',tick if g>8 else 1))
        assert m.play_frame(g)
    data=m.uc.mem_read(m.symbols['ptrcache'],7616)
    struct.pack_into('<8I',data,0,0x3531425a,edition,g,0,84000000,0,0,g)
    struct.pack_into('<I',data,464,g)
    struct.pack_into('<I',data,1568+1400,g)
    struct.pack_into('<H',data,1568+1412,g)
    result=decode(data,board=164)
    peaks={r['slot']:r for r in result['peaks']}
    for i in range(count):
        q=peaks[base+i]
        r=q['tile_probe']
        assert q['frame']==9+i and r['first_e9_ms'] and r['last_receipt_ms']>=r['first_e9_ms'] and r['map_rows']>0,(i,q)
    struct.pack_into('<I',data,(1868+3*base)*4,65)
    try:decode(data,board=164)
    except ValueError as e:assert str(e)=='tile probe range'
    else:raise AssertionError('invalid map count accepted')
    print('PASS',scene,count)

if __name__=='__main__':
    test('entry',1095,2,7)
    test('wipe',4947,7,0)
