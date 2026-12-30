# SPDX-License-Identifier: MIT
"""NMI checkpoint seeding for gameplay, then native SAVE/STOP/cold LOAD."""
import struct
from prepare_cart1445 import GAMES,OUT,rom
from test_cart1445 import CARTS,folder as working
import test_cart1102 as play

def snapshot(k):
    folder=working(k)
    cap=OUT/'ref'/(k+('7800' if k=='lag' else '3000'))
    d=(cap/'state').read_bytes()
    data=d if k=='jbr' else d[:-1024]+(bytes(1024) if k=='lag' else b'')
    (folder/(k+'.trace')).write_bytes(data+b'\x89PNG')
    state=play.seed(k,OUT=folder,mmc5_ram=k!='gim')
    state[20]&=~8
    state[33*8:40*8]=bytes(56)
    def word(n,v):struct.pack_into('<Q',state,n*8,v)
    regs={}
    cmd=0
    for f,a,v in struct.iter_unpack('<HHB',(cap/'events').read_bytes()):
        if k=='gim':
            if a>>13==4:cmd=v&15
            if a>>13==5:regs[cmd]=v
        else:regs[a]=v
    def r(a):return regs.get(a,0)
    if k=='gim':
        state[264:272]=bytes(map(r,range(8)))
        word(34,(r(9)&31)|((r(10)&31)<<5)|((r(11)&31)<<10)|(r(8)<<15)|(cmd<<23)|
             ((r(12)&3)<<27)|((r(14)|r(15)<<8)<<29)|((r(13)>>7)<<45)|((r(13)&1)<<46))
    if k=='jbr':
        assert (r(0x5100),r(0x5101),r(0x5105))==(3,3,68)
        state[264:272]=bytes([3|((r(0x5102)&3)<<2)|((r(0x5103)&3)<<4),68,
                         *map(r,range(0x5114,0x5118)),0,r(0x5015)&3])
        state[272:280]=bytes(map(r,range(0x5120,0x5128)))
        state[284:288]=bytes([r(0x5205),r(0x5206),12|((r(0x5104)&3)<<4),r(0x5203)])
        word(36,(0x3fff<<12)|((r(0x5204)>>7)<<1))
    if k=='lag':
        mode=r(0xe000)
        word(33,(r(0x8000)&63)|((r(0x8010)&63)<<6)|((r(0x9000)&63)<<12)|
             (r(0xe010)<<18)|(r(0xe010)<<26)|(341<<34)|((r(0xf000)&7)<<43)|
             ((mode&3)<<47)|((mode>>7)<<49)|(((mode>>6)&1)<<50))
        state[272:280]=bytes(r(0xa000+(i>>1)*4096+(i%2)*16)&7 for i in range(8))
    return state

def scene(k,kind):
    def adapt(tb):
        if k=='jbr':
            tb=tb.replace('nes_probe core(',"nes_probe core(.mz_small(1'b0),")
        else:
            cfg=".mu_small(1'b1)," if k=='lag' else ".fm_small(1'b0),"
            for tag in ('nes_probe core(','nes_rom_early service('):
                assert tag in tb
                tb=tb.replace(tag,tag+cfg)
        if k=='lag':
            from replay_cart1088 import TESTS
            mem=(TESTS/'sxrom_sram1065.svh').read_text()
            mem+="\nwire [7:0] sx_out;wire sx_drive;assign sx_data=sx_drive?sx_out:8'bz;\n"
            ports='.sx_addr(sx_addr),.sx_oe(sx_oe),.sx_we(sx_we),.sx_data(sx_data),.sx_out(sx_out),.sx_drive(sx_drive),'
            tb=tb.replace(' nes_checkpoint_memory #',mem+' nes_checkpoint_memory #').replace(' mem(.clk(clk)', ' mem('+ports+'.clk(clk)')
            tb=tb.replace('repeat(44000)@(negedge clk);','wait(init_done);repeat(5)@(negedge clk);')
        if kind=='boot':
            vector=(1<<CARTS[k][1])-4
            tb=tb.replace('reg tracking=0;',f"""reg tracking=0;
 bit lo,hi;
 always @(posedge clk)if(tracking && core.rom_cpu_sample)begin
  if(ca=={vector})lo<=1;
  if(ca=={vector+1} && lo)hi<=1;
 end""")
            return tb[:tb.index(' $readmemh("slot.hex",checkpoint);')]+"""
 repeat(8)@(negedge clk);reset=0;
 wait(init_done);repeat(4)@(negedge clk);boot_hold=0;tracking=1;
 wait(cpu_reads>=256);
 if(!hi || loads || restored)$fatal(1,"invalid reset capture");
 $display("PASS reset vector and 256 ROM reads");$finish;
end
initial begin repeat(480000)@(posedge clk);$fatal(1,"no ROM reads");end
endmodule"""
        assert kind=='play'
        return tb
    state=snapshot(k)
    assert len(state)==GAMES[k][2]*8
    play.run(k,OUT=working(k),GAMES={k:(k,0)},CARTS=CARTS,seed=lambda _:state,
             rom=rom,adapt=adapt,buttons=0,boot_only=kind=='boot',record_trace=True,
             exrom=k=='jbr',extended_chr_ram=k=='lag')
    print((working(k)/(k+'-vsim.log')).read_text(errors='replace').split('# PASS')[-1][:120])
