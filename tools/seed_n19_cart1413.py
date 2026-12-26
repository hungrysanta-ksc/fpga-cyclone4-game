# SPDX-License-Identifier: MIT
"""Seed a 256 KiB N163 pattern SRAM image from the play1102 NMI trace.

The reference write stream supplies the bank registers, IRQ ports and wave
RAM writes, not the phase of the audio sequencer. The round-trip proof starts
from a native save made by the running hardware model after the NMI.
"""
import struct
from scene_cart1160 import adapt as external_sram
from n19_cart1413 import OUT as WORK


def seed(key, *, OUT):
    ref = WORK/'ref'/key
    if (OUT/(key+'.trace')).exists():
        raw = (OUT/(key+'.trace')).read_bytes()
    else:
        raw = (ref/'state').read_bytes()[:-1024]+b'\x89PNG'
    meta,data = raw.split(b'\n',1)
    frame,pc,sp,ps,a,x,y,ctrl,mask,_,_,_,_,_,_,v,t,line,dot,*_ = map(int,meta.split())
    assert ctrl&128 and 241<=line<261 and mask&24
    state=bytearray(34529*8)
    def wd(i,w):
        struct.pack_into('<Q',state,i*8,w)
    wd(0,(len(state)//4)<<32)
    wd(1,0xe000000000ea0000 | (sp<<24) | pc)
    wd(2,1|(ps<<2)|(a<<10)|(x<<18)|(y<<26)|(5<<34))
    wd(5,((ctrl>>2)&14)|((ctrl&128)>>3)|(mask<<5)|(1<<13))
    wd(7,dot | 512 | (line<<14) | (1<<26))
    wd(12,((ctrl>>2)&1)|(v<<1)|(t<<16))
    wd(20,0x87fff)
    banks=bytearray(16)
    banks[8:12]=bytes([224,225,224,225])
    pointer=0
    irq=bytearray(2)
    for stamp,addr,val in struct.iter_unpack('<HHB',(ref/'events').read_bytes()):
        assert stamp<=frame
        reg=addr&0xf800
        if reg>=0x8000:
            banks[(reg>>11)&15]=val
            if reg==0xf800:
                pointer=val
        elif reg in (0x5000,0x5800):
            irq[reg==0x5800]=val
        elif reg==0x4800:
            state[97*8+(pointer&127)]=val
            if pointer&128:
                pointer=128|((pointer+1)&127)
    assert not (irq[1]&128), 'Need an IRQ counter sampled at the NMI'
    state[33*8:35*8]=banks
    state[35*8:35*8+2]=irq
    state[35*8+2]=pointer
    state[35*8+4]=0x70
    state[520:776]=data[4096:4352]
    for i,value in enumerate(data[4352:4384]):
        state[64+8*(i%4)+i//4]=value&63
    rest=data[4384:]
    for pos,size in [(33505*8,8192),(0,0),(225*8,262144)]:
        assert struct.unpack_from('<I',rest)[0]==size
        state[pos:pos+size]=rest[4:4+size]
        rest=rest[4+size:]
    assert rest.startswith(b'\x89PNG')
    state[32993*8:33505*8]=data[2048:4096]+data[:2048]
    return state


def adapt(tb):
    tb = external_sram(tb,'gaiden')
    # Capture the state of the running mapper on both sides of the actual
    # checkpoint bus. A successful SPI load alone cannot prove that the
    # register mux was selected or the 896 padding bytes were ignored.
    for anchor in ('if(loads!=WORDS)', 'if(saves!=WORDS'):
        assert tb.count(anchor)==1
        tb = tb.replace(anchor, 'verify_namco();\n  '+anchor)
    marker = 'task automatic reload(input bit cancel);'
    assert tb.count(marker)==1
    return tb.replace(marker, """task automatic verify_namco;
  for(int b=0;b<16;b++) begin
    if(core.core.multi_mapper.bank[b]!==checkpoint[33+b/8][(b%8)*8+:8])
      $fatal(1,"N163 mapper bank %d",b);
  end
  if(core.core.multi_mapper.misc!=={checkpoint[36],checkpoint[35]})
    $fatal(1,"N163 IRQ or audio state %h vs %h",core.core.multi_mapper.misc,{checkpoint[36],checkpoint[35]});
  for(int k=0;k<128;k++) begin
    if(core.core.multi_mapper.wave[k]!==checkpoint[97+k/8][(k%8)*8+:8])
      $fatal(1,"N163 wave byte %d",k);
  end
  for(int w=113;w<225;w++) if(checkpoint[w]!==64'd0)$fatal(1,"N163 padding %d",w);
  $display("N163 state 16 banks, IRQ and audio, 128 wave bytes, 896 padding bytes verified");
endtask
""" + marker)
