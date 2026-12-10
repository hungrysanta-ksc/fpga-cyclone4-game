"""Restore live NMI captures, then use the core's own post-start SAVE for replay."""
from play_cart1160 import OUT, RAM, rom
from test_cart1102 import run
import struct,sys,traceback

def scene(tag,key):
    meta,data=(OUT/(key+'.trace')).read_bytes().split(b'\n',1)
    frame,pc,sp,ps,a,x,y,ctrl,mask,_,_,_,_,_,_,v,t,line,dot,*_=map(int,meta.split())
    lines=(OUT/(tag+'.states')).read_text().split(f'FRAME {frame}\n')[1].split('FRAME ')[0]
    r=dict(row.split('=',1) for row in lines.splitlines() if '=' in row)
    state=bytearray(33505*8+RAM[tag])
    def wd(i,w):struct.pack_into('<Q',state,i*8,w)
    wd(0,(len(state)//4)<<32)
    wd(1,0xe000000000ea0000 | (sp<<24) | pc)
    # Mesen stops at the handler's first opcode, after NMI entry.
    # T65 SS_2[35] is the previous (active low) NMI pin. Seeding it
    # high would create a second edge although the PPU is still in VBlank.
    assert ctrl&128 and 241<=line<261
    wd(2,1|(ps<<2)|(a<<10)|(x<<18)|(y<<26)|(5<<34))
    wd(5,((ctrl>>2)&14)|((ctrl&128)>>3)|(mask<<5)|(1<<13))
    wd(7,dot | 512 | (line<<14) | (1<<26))
    wd(12,((ctrl>>2)&1)|(v<<1)|(t<<16))
    wd(20,0x87fff)
    nt=int(r['mapper.nametableMapping'])
    banks=[int(r['mapper.prgBanks'+str(i)])&127 for i in range(5)]
    for i in range(4):
        expected=(banks[2 if i<2 else 4]&126)+(i&1) if tag=='z2' else banks[i+1]
        assert int(r[f'page{i}'])==expected
    wd(33,sum(banks[i+1]<<(7*i) for i in range(4)) |
       sum(((nt>>(2*i))&1)<<(28+i) for i in range(4)) |
       ((r['mapper.prgRamProtect1']=='2')<<32)|((r['mapper.prgRamProtect2']=='1')<<33)|
       (int(r['mapper.irqCounterTarget'])<<34)|((r['mapper.irqEnabled']=='true')<<42)|
       ((r['mapper.irqPending']=='true')<<43)|((banks[0]&1)<<44))
    wd(34,sum(int(r['mapper.chrBanks'+str(i)])<<(8*i) for i in range(8)))
    state[520:776]=data[4096:4352]
    for i,value in enumerate(data[4352:4384]):state[64+8*(i%4)+i//4]=value&63
    rest=data[4384:]
    for pos,size in [(33505*8,RAM[tag]),(0,0),(1800,262144)]:
        assert struct.unpack_from('<I',rest)[0]==size
        state[pos:pos+size]=rest[4:4+size]
        rest=rest[4+size:]
    assert rest[1024:].startswith(b'\x89PNG')
    state[97*8:225*8]=rest[:1024]
    state[32993*8:33505*8]=data[2048:4096]+data[:2048]
    return state

def adapt(tb,tag):
    words=33505+RAM[tag]//8
    tb=tb.replace('2785',str(words)).replace('5570',str(2*words)).replace('44000','1060000').replace('5200000','19000000')
    tb=tb.replace("pa[21:13]==9'h100","pa[21:18]==4'h8").replace('pa[21:20]==2',"pa[21:18]==4'h8")
    tb=tb.replace('!ppu_valid || ppu_rom_data!==pattern[pa[17:0]]', '$isunknown(pq) || pq!==sram[pa[17:0]]')
    tb=tb.replace(' nes_checkpoint_memory #',""" wire [18:0] ext;
 wire oe,we,en;
 wire [7:0] value;
 reg [7:0] sram[0:524287];
 wire [7:0] qmem;
 reg slot;
 always @(posedge clk)slot<=ce;
 // External SRAM and the FPGA output share the same physical pins.
 assign qmem=en?value:8'hzz;
 assign #3 qmem=oe?8'hzz:sram[ext];
 always @(negedge clk) if(!we)begin
   if(!oe || !en || qmem!==value)$fatal(1,"write control");
   sram[ext]=qmem;
 end
 always @(posedge clk) if(init_done && !reset && mem.region[3].pattern.patterns.new_write && mem.region[3].pattern.patterns.phase!=0)$fatal(1,"lost write");
 nes_checkpoint_memory #""")
    tb=tb.replace('reg tracking=0;', """reg tracking=0;
 integer notices=0;
 integer nmi_entries=0;
 bit initial_frame=1;
 always @(posedge clk)if(tracking && ce && line_no==239 && dot==256)begin
    if(initial_frame && nmi_entries!=1)$fatal(1,"NMI count %d",nmi_entries);
    initial_frame<=0;
 end
 always @(posedge clk)if(tracking && !paused && core.core.cpu_ce &&
      core.core.cpu.ss_2_back[39:37]==0 && core.core.prg_addr==checkpoint[1][15:0] && initial_frame)begin
   if(nmi_entries!=0)$fatal(1,"spurious NMI entry");
   nmi_entries++;
 end
 always @(posedge clk) if(tracking && core.core.cart_ce && core.core.prg_write &&
      (core.core.prg_addr==16'h5203 || core.core.prg_addr==16'h5105 ||
       core.core.prg_addr==16'h5204 || core.core.prg_addr==16'h5c01))
   $display("SPLIT y=%0d dot=%0d reg=%h value=%h",line_no,dot,core.core.prg_addr,core.core.prg_din);
 always @(posedge clk) if(tracking && ce && line_no<240 && notices<24)begin
  if((pr && $isunknown({pa,pq})) || (pw && $isunknown({pa,pd})) || (dot>=1 && dot<=256 &&
       $isunknown({core.core.ppu.pram_addr,core.core.ppu.color2})))begin
    $display("DIAG y=%d x=%d pr=%b pa=%h pq=%h ext=%h phase=%d bg=%b obj=%b pixel=%b pal=%b color=%b",line_no,dot,pr,pa,pq,ext,mem.region[3].pattern.patterns.phase,core.core.ppu.bg_pixel,core.core.ppu.obj_pixel,core.core.ppu.pixel,core.core.ppu.pram_addr,core.core.ppu.color2);
    $display("FETCH nam=%h addr=%h sprite=%h pins=%h dbus=%h pw=%b pd=%h",core.core.ppu.bg_name_table,core.core.ppu.vram_a,core.core.ppu.sprite_vram_addr,core.core.ppu.vram_pins,core.core.ppu.vram_din,pw,pd);
    notices++;
  end
 end""")
    return tb.replace(' mem(.clk(clk)' ,""" mem(.slot(slot && !(paused||boot_hold)),.request(1'b0),
 .held(1'b0),.ram_addr(ext),.ram_q(qmem),.oe_n(oe),.we_n(we),.drive_data(en),.write_data(value),.ppumem_read(pr),.clk(clk)""").replace('if(loads!=WORDS)',"""for(int k=0;k<262144;k++)if(sram[k]!==checkpoint[225+k/8][8*(k%8)+:8])$fatal(1,"state CHR %d",k);
  if(loads!=WORDS)""")

def trial(tag):
    key=tag+'30'
    run(key,OUT=OUT,CARTS={tag:(185 if tag=='z2' else 184,20,18,1)},GAMES={key:(tag,0)},
        rom=lambda _:rom(tag),seed=lambda _:scene(tag,key),buttons=0,adapt=lambda tb:adapt(tb,tag))
if __name__=='__main__':
    for tag in sys.argv[1:] or RAM:
        try:trial(tag)
        except Exception:
            (OUT/(tag+'-scene-error.log')).write_text(traceback.format_exc())
            raise
