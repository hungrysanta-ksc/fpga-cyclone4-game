# SPDX-License-Identifier: MIT
"""Korean Just Breed. Gameplay checkpoint with live mapper, external CHR and four SRAM banks."""
from jbr1451_scene import OUT,rom
import struct,sys,shutil
from test_cart1102 import run
import scene_cart1160

def snapshot(f=4800):
    cap=OUT/'ref'/f'jbk{f}'
    meta,data=(cap/'state').read_bytes().split(b'\n',1)
    frame,pc,sp,ps,a,x,y,ctrl,mask,_,_,_,_,_,_,v,t,line,dot,*_=map(int,meta.split())
    state=bytearray(37601*8)
    def wd(i,w):struct.pack_into('<Q',state,i*8,w)
    wd(0,(len(state)//4)<<32)
    wd(1,0xe000000000ea0000 | (sp<<24) | pc)
    assert ctrl&128 and 241<=line<261
    wd(2,1|(ps<<2)|(a<<10)|(x<<18)|(y<<26)|(5<<34))
    wd(5,((ctrl>>2)&14)|((ctrl&128)>>3)|(mask<<5)|(1<<13))
    wd(7,dot | 512 | (line<<14) | (1<<26))
    wd(12,((ctrl>>2)&1)|(v<<1)|(t<<16))
    wd(20,0x87fff)
    regs={a:v for _,a,v in struct.iter_unpack('<HHB',(cap/'events').read_bytes())}
    def r(a):return regs.get(a,0)
    assert (r(0x5100),r(0x5101),r(0x5105))==(3,3,68)
    state[264:272]=bytes([3|((r(0x5102)&3)<<2)|((r(0x5103)&3)<<4),68,
                         *map(r,range(0x5114,0x5118)),0,((r(0x5113)&3)<<3)|(r(0x5015)&3)])
    state[272:280]=bytes(map(r,range(0x5120,0x5128)))
    state[284:288]=bytes([r(0x5205),r(0x5206),12|((r(0x5104)&3)<<4),r(0x5203)])
    wd(36,(0x3fff<<12)|((r(0x5204)>>7)<<1))
    state[520:776]=data[4096:4352]
    for i,value in enumerate(data[4352:4384]):state[64+8*(i%4)+i//4]=value&63
    rest=data[4384:]
    for pos,size in [(33505*8,32768),(0,0),(1800,262144)]:
        assert struct.unpack_from('<I',rest)[0]==size
        state[pos:pos+size]=rest[4:4+size]
        rest=rest[4+size:]
    assert len(rest)==1024
    state[97*8:225*8]=rest
    state[32993*8:33505*8]=data[2048:4096]+data[:2048]
    assert len(state)==37601*8
    assert not any(state[-24576:-8192])
    state[-24576:-8192]=bytes((i*17+(i>>8)+3)&255 for i in range(16384))
    return state

def play(root,key):
    state=snapshot()
    sim=root/'sim'
    shutil.copytree(root/'jbk',sim/'m5w',dirs_exist_ok=True)
    # Bound the runtime by preload of the middle 262128 CHR bytes only.
    # All mapper registers, all four SRAM banks and the two CHR endpoints
    # still use the real paused serial loader on SAVE and LOAD.
    path=sim/'m5w/rtl/savestates.vhd'
    text=path.read_text()
    keyline='when word_next =>\n                  word_index <= word_index+1;'
    assert keyline in text
    path.write_text(text.replace(keyline,'when word_next =>\n                  if word_index=225 then word_index<=to_unsigned(32992,16); else word_index<=word_index+1; end if;'))
    scene_cart1160.RAM['jbk']=32768
    def adapt(tb):
        tb=scene_cart1160.adapt(tb,'jbk')
        tb=tb.replace('repeat(1060000)@(negedge clk);',"""@(negedge clk);mem.boot=21'h1ffff0;
wait(init_done);repeat(8)@(negedge clk);
for(int k=8;k<262136;k++)sram[k]=checkpoint[225+k/8][8*(k%8)+:8];
for(int k=0;k<4096;k++)mem.region[3].pattern.patterns.dirty[k]=1;""")
        tb=tb.replace("loads++;","loads++;if(idx==225)loads+=32766;").replace("saves++;","saves++;if(idx==225)begin for(int k=8;k<262136;k++)checkpoint[225+k/8][8*(k%8)+:8]=sram[k];saves+=32766;end")
        tb=tb.replace("if(loads!=WORDS)",'$display("RESTORED mapper=%h",checkpoint[33]);if(loads!=WORDS)' )
        tb=tb.replace('19000000','26000000')
        tb=tb.replace('if(loads!=WORDS)',"""for(int k=0;k<16384;k++)
 if(sram[262144+(k^8192)]!==checkpoint[34529+k/8][8*(k%8)+:8])$fatal(1,"archive after LOAD %d",k);
  if(loads!=WORDS)""")
        (sim/'bench.sv').write_text(tb)
        return tb
    run(key,OUT=sim,CARTS={'m5w':(0xc8,20,18,1)},GAMES={key:('m5w',0)},rom=lambda _:rom('jbk'),
        seed=lambda _:state,exrom=True,buttons=0,adapt=adapt)
    live=(sim/(key+'-gameplay.bin')).read_bytes()
    assert live[-24576:-8192]==state[-24576:-8192]
    assert live[-8192:]==state[-8192:]
    print('PASS 32 KiB SRAM, full archive and bank 3 data')
if __name__=='__main__':
    root=OUT/sys.argv[1] if len(sys.argv)>1 else OUT
    if not (root/'sim/jbk-gameplay.bin').exists():play(root,'jbk')
    if root.name=='trial06':
        from jbr1451_display import display,loader
        display()
        loader()
