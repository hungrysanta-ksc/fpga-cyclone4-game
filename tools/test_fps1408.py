# SPDX-License-Identifier: MIT
"""Run via the Starter FLOAT wrapper only. ROMs and snapshots stay local."""
import shutil,struct,sys,traceback
from play_fps1408 import OUT,rom
from test_cart1102 import run,seed

def bandai_inputs(tb):
    return (tb.replace('nes_probe core(', "nes_probe core(.band159(1'b0),.fcg_small(1'b0),.fcg_eeprom(1'b1),")
            .replace('nes_rom_early service(', "nes_rom_early service(.band159(1'b0),.fcg_small(1'b0),")
            .replace(' mem(.clk(clk)'," mem(.band159(1'b0),.clk(clk)"))

def boot(game,board,folder):
    tree,p,c,key={'jp':('b153',19,13,'cocoron'),'jk':('m5j',20,13,'dqk'),'adv':('m5a',20,19,'adv'),'chaos':('fk',19,18,'chaos'),'jump':('bnd',18,18,'jump')}[game]
    root=OUT/folder
    root.mkdir(exist_ok=True)
    if not (root/tree).exists():shutil.copytree(OUT/board/tree,root/tree)
    def adapt(tb):
        if game=='jump':
            tb=bandai_inputs(tb)
        if game=='adv':
            tb=tb.replace("nes_rom_early service(","nes_rom_early service(.mz_ext(1'b1),").replace("nes_probe core(","nes_probe core(.mz_ext(1'b1),.mz_small(1'b0),")
        if game in ('jk','chaos'):
            from scene_cart1160 import adapt
            tb=adapt(tb,'z2')
            tb=tb.replace('k<262144','k<8192')
            if game=='jk':tb=tb.replace('nes_probe core(',"nes_probe core(.mw_small(1'b0),")
            else:tb=tb.replace('.chr_plane1(plane1),','').replace('.CHR_RAM(0)',".CHR_RAM(1),.DEVICE_CHR(1)")
        # Mapper 153 powers up in the first 256 KiB half.
        p=18 if game in ('jp','jump') else (19 if game=='chaos' else 20)
        tb=tb.replace('reg tracking=0;',f"""reg tracking=0;
 bit vec_lo,vec_hi;
 always @(posedge clk)if(tracking && core.rom_cpu_sample)begin
  if(ca=={(1<<p)-4})vec_lo<=1;
  if(ca=={(1<<p)-3} && vec_lo)vec_hi<=1;
 end""")
        tb=tb[:tb.index(' $readmemh("slot.hex",checkpoint);')]+"""
 repeat(8)@(negedge clk);reset=0;
 wait(init_done);repeat(4)@(negedge clk);boot_hold=0;tracking=1;
 wait(cpu_reads>=256);
 if(!vec_hi || loads || restored)$fatal(1,"invalid reset capture");
 $display("PASS reset vector and 256 ROM reads");$finish;
end
initial begin repeat(600000)@(posedge clk);$fatal(1,"no ROM reads");end
endmodule"""
        if game=='jp':
            tb=tb.replace('wait(init_done);repeat(4)',"""wait(init_done);
 for(int i=0;i<8192;i++)if(mem.region[2].local_ram.ram.mem[i]!==8'hff)$fatal(1,"battery clear");
 for(int i=0;i<2048;i++)if(mem.region[0].local_ram.ram.mem[i]!==0)$fatal(1,"CPU clear");
 $display("Checked erased battery and zero CPU RAM");
 repeat(4)""")
        return tb
    run(key,OUT=root,CARTS={tree:(0,p,c,1)},GAMES={key:(tree,0)},seed=lambda _:bytes(3809*8),rom=lambda _:rom(game),adapt=adapt,boot_only=True,exrom=game=='adv')

def replay(key,board,folder):
    if key=='admit':
        from test_cart1153 import admission
        def bandai(tb):
            tb=tb.replace('nes_source_epoch207 guard(', "nes_source_epoch207 guard(.band159(1'b0),.fcg_small(1'b0),")
            return tb.replace(".snapshot_conflict(1'b0)",".band159(1'b0)")
        return admission(root=OUT/folder,name=board,key='jump440',size=len(rom('jump').read_bytes())-16,adapt=bandai)
    if key=='map':
        from mapping_fps1408 import check
        return check(board)
    if key=='late':
        from late_fps1408 import late
        return late()
    if key.endswith('-boot'):return boot(key[:-5],board,folder)
    root=OUT/folder
    root.mkdir(exist_ok=True)
    game=key.rstrip('0123456789')
    cap=OUT/'ref'/key
    raw=(cap/'state').read_bytes()
    meta,data=raw.split(b'\n',1)
    r=list(map(int,meta.split()))
    regs={}
    for _,a,v in struct.iter_unpack('<HHB',(cap/'events').read_bytes()):
        regs[a]=v
    if game=='jp':
        # Track actual $0000..$1fff PPU writes. NES-153's legacy
        # reference RAM dump can stay empty even after pattern writes.
        assert len(raw)-len(meta)-1==21804+8196 and int.from_bytes(raw[-4:],'little')>8192
        raw=raw[:-8196-8192-1024]+raw[-8196:-4]+bytes(1024)
    (root/(key+'.trace')).write_bytes(raw[:-1024]+b'\x89PNG')
    state=seed(key,OUT=root)
    def word(n,v):struct.pack_into('<Q',state,8*n,v)
    def adapt(tb):return tb
    if game=='jump':
        tree='bnd'
        source=OUT.parent/'nes-window1357/trial01/bnd' if board=='original' else OUT/board/tree
        cfg=0xaa,18,18,1
        val=lambda n:regs.get(0x8000+n,0)
        word(33,sum(val(i)<<(8*i) for i in range(8)))
        word(34,(val(12)<<24)|(val(11)<<16)|(val(10)&1)<<32|(1<<59))
        word(35,val(8)|(val(9)<<4))
        def adapt(tb):
            tb=bandai_inputs(tb)
            tb=tb.replace('reg tracking=0;', '''reg tracking=0;
 // Cyclone IV initializes both flops low on configuration. The old
 // HDL omits initial values and this title reads $4016 before writing it.
 initial begin core.core.joy_latch=0;core.core.joy_out=0;end
 integer bad_cpu=0;
 integer misses=0;
 always @(posedge clk) if(tracking && core.core.sprite_wait && core.core.wait_eligible && !ppu_valid && !(core.core.sprite_preview699 && !core.core.cycle[0]))begin
   if(!misses)$display("BG WAIT %h",pa);misses++;
 end
 final $display("BG hold clocks=%d",misses);
 always @(posedge clk) if(tracking && cw && ca[24:11]==14'h700 && $isunknown(cd) && bad_cpu<10) begin
  $display("UNKNOWN store ca=%h cd=%h t=%t",ca,cd,$time);bad_cpu++;$fflush();
 end
 ''')
            return tb
    elif game=='jp':
        tree='b153'
        source=OUT/board/tree
        cfg=0xba,19,13,1
        bank=lambda n:regs.get(0x8000+n,0)
        outer=sum((bank(i)&1)<<i for i in range(8))
        latch=bank(11)|(bank(12)<<8)
        word(33,latch|(latch<<16)|((bank(10)&1)<<32)|((bank(8)&15)<<34)|((bank(9)&3)<<38)|(((bank(13)>>5)&1)<<40)|(outer<<41))
    elif game=='adv':
        tree='m5a'
        source=OUT/board/tree
        cfg=0xbc,20,19,1
        from test_cart1112 import scene
        (root/'reference').mkdir(exist_ok=True)
        shutil.copyfile(cap/(game+'.trace'),root/'reference'/(key+'.trace'))
        state=scene(key,OUT=root,exram=raw[-1024:])
        def adapt(tb):
            return tb.replace("nes_rom_early service(","nes_rom_early service(.mz_ext(1'b1),").replace("nes_probe core(","nes_probe core(.mz_ext(1'b1),.mz_small(1'b0),")
    elif game in ('jk','chaos'):
        pair=game=='jk'
        tree='m5j' if pair else 'fk'
        source=OUT/board/tree
        cfg=(0xbb,20,13,1) if pair else (0xbd,19,18,1)
        if pair:
            get=lambda a:regs.get(a,0)
            nt=sum(((get(0x5105)>>(i*2))&1)<<i for i in range(4))
            word(33,sum((get(0x5114+i)&127)<<(i*7) for i in range(4))|(nt<<28)|
                 ((get(0x5102)==2)<<32)|((get(0x5103)==1)<<33)|(get(0x5203)<<34)|
                 ((get(0x5204)>>7)<<42)|(((get(0x5113)>>2)&1)<<44))
            word(34,0)
            state[97*8:98*8]=raw[-1024:]
            state[225*8:225*8+8192]=data[-9216:-1024]
        else:
            field=struct.unpack_from('<Q',state,264)[0]
            a=regs.get(0xa001,0)
            word(33,(field&~(255<<31))|((((a>>4)|((a&15)<<4)))<<31)|(((regs.get(0xa000,0)>>1)&1)<<63))
        ram=data[4384:]
        assert int.from_bytes(ram[:4],'little')==(8192 if pair else 16384)
        state[-8192:]=ram[4:8196]+(ram[8200:16392] if pair else ram[8196:16388])
        word(0,(len(state)//4)<<32)
        def adapt(tb):
            from scene_cart1160 import adapt as external
            from play_cart1160 import RAM
            tb=external(tb,'z2').replace('k<262144','k<8192').replace('repeat(1060000)@(negedge clk);','wait(init_done);repeat(8)@(negedge clk);')
            if pair:
                tb=tb.replace(str(33505+RAM['z2']//8),'3809').replace(str(2*(33505+RAM['z2']//8)),'7618')
                tb=tb.replace("nes_probe core(","nes_probe core(.mw_small(1'b0),")
                tb=tb.replace("if($isunknown(pq))","if($isunknown(pq) || pq!==sram[pa[12:0]])")
            else:
                tb=tb.replace('2658','3682').replace('5316','7364').replace('225+k/8','98+k/8')
                tb=tb.replace('.chr_plane1(plane1),','').replace('.CHR_RAM(0)',".CHR_RAM(1),.DEVICE_CHR(1)")
                tb=tb.replace('wire rom_idle;', "wire from_rom; assign ppu_valid=from_rom || (init_done && pa[21:13]==9'h100); wire rom_idle;")
                tb=tb.replace('.ppu_valid(ppu_valid)', '.ppu_valid(from_rom)')
                tb=tb.replace('$isunknown(pq) || pq!==sram[pa[17:0]]', "(!ppu_valid || (pa[21:13]==9'h100 ? ($isunknown(pq) || pq!==sram[pa[12:0]]) : ppu_rom_data!==pattern[pa[17:0]]))")
            return tb
    else:raise KeyError(game)
    if not (root/tree).exists():shutil.copytree(source,root/tree)
    state[20]&=~8
    if game=='jp':key='cocoron'
    if game=='jk':key='dqk'
    run(key,OUT=root,GAMES={key:(tree,0)},CARTS={tree:cfg},seed=lambda _:state,rom=lambda _:rom(game),adapt=adapt,exrom=game=="adv",record_trace=game=="jump",buttons=1)
if __name__=='__main__':
    bad=[]
    for case in sys.argv[1:]:
        try:
            replay(*case.split(':'))
            print('PASS',case,flush=True)
        except Exception:
            traceback.print_exc()
            bad.append(case)
    if bad:raise SystemExit(str(bad))
