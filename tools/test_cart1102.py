"""Seed at a gameplay NMI, then test native save, interrupted restore and replay."""
from pathlib import Path
from play_cart1102 import OUT,GAMES,rom
from prepare_cart1102 import CARTS
from replay_cart1088 import BIN,TESTS,bench
import sys,struct,re,subprocess,tempfile

def seed(key,*,OUT=OUT,mmc5_ram=False):
    mmc5_ram=mmc5_ram or key=='dqk' or key.startswith('dq3')
    meta,data=(OUT/(key+".trace")).read_bytes().split(b'\n',1)
    frame,pc,sp,ps,a,x,y,ctrl,mask,sel,mir,ram,latch,irq,bank,v,t,line,dot,*reg=map(int,meta.split())
    assert 240<=line<=242 and len(reg)==8 and (mask&24 or (OUT.name=='nes-cart1146' and key.startswith('yoshi')) or key in ('banana','star','wood'))
    state=bytearray(21264)
    def wd(n,w):struct.pack_into('<Q',state,n*8,w)
    wd(0,5316<<32)
    wd(1,0xe000000000ea0000 | (sp<<24) | pc)
    wd(2,1|(ps<<2)|(a<<10)|(x<<18)|(y<<26)|(7<<34))
    wd(5,((ctrl>>2)&14)|((ctrl&128)>>3)|(mask<<5)|(1<<13))
    wd(7,dot | 512 | (line<<14) | (1<<26))
    wd(12,((ctrl>>2)&1)|(v<<1)|(t<<16))
    wd(20,0x87fff)
    if mmc5_ram:
        wd(33,sum(reg[i]<<(2*i) for i in range(4))|(reg[4]<<8)|(reg[5]<<16)|(reg[6]<<24)|(bank<<32)|(reg[7]<<40))
    elif key.startswith('jesus') or key in ('dq','cocoron','hokuto','herc','dqj','ikari','simon','chip','lion','tsubasa','title','dream'):
        wd(33,reg[0]|(reg[1]<<5)|(reg[2]<<10)|(reg[3]<<15)|(16<<20))
    elif key in ('duck','friday','argos','momo'):wd(33,bank&15)
    elif key in ('air','contra','twin'):wd(33,bank&7)
    elif key=='city':wd(33,bank&1)
    elif key in ('moai','tetris'):wd(33,bank&3)
    else:
        hk=(((sel&32)>>2)|((ram&48)>>3)) if key=='star' else 0
        wd(33,hk|((sel&7)<<7)|((sel&192)<<4)|((1-(mir&1))<<12)|(irq<<13)|(latch<<15)|
           (15*((ram>>7)&1)<<31)|(15*((ram>>6)&1)<<35)|((reg[0]>>1)<<39)|((reg[1]>>1)<<47)|(reg[2]<<55))
        wd(34,reg[3]|(reg[4]<<8)|(reg[5]<<16)|((reg[6]&63)<<24)|((reg[7]&63)<<30)|(62<<36))
    state[11024:13072]=data[:2048]
    state[8976:11024]=data[2048:4096]
    state[520:776]=data[4096:4352]
    for i,value in enumerate(data[4352:4384]):state[64+8*(i%4)+i//4]=value&63
    rest=data[4384:]
    for i in range(3):
        size=struct.unpack_from('<I',rest)[0]
        if size:
            pos=784 if i==2 else 13072
            state[pos:pos+min(8192,size)]=rest[4:4+min(8192,size)]
        rest=rest[4+size:]
    if mmc5_ram:
        state[97*8:98*8]=rest[:1024]
        rest=rest[1024:]
        wd(0,5570<<32)
    assert rest.startswith(b'\x89PNG') and len(state)==(22280 if mmc5_ram else 21264)
    return state

def run(key,*,OUT=OUT,GAMES=GAMES,CARTS=CARTS,seed=seed,rom=rom,pins_only=False,exrom=False,buttons=None,adapt=None,record_trace=False,boot_only=False,extra_output=None,extended_chr_ram=False):
    name=GAMES[key][0]
    large_mmc5=OUT.name=='nes-cart1160' or name in ('m5w','n19r')
    mmc5_ram=extended_chr_ram or large_mmc5 or key=='dqk' or key.startswith(('dq3','dq1'))
    board=OUT/name if key!='dq' else OUT.parent/'nes-cart1092/su'
    _,p,c,_=CARTS.get(name,(0x8f,19,13,0))
    tb=bench(board,True)
    tb=tb[:tb.index("initial begin\n core.core.ppu.spriteeval")]+(TESTS/"play1102.svh").read_text()
    if OUT.name in ('nes-cart1145','nes-cart1147') or (OUT.name=='nes-cart1129' and name=='uorb'):
        tb=tb.replace("nes_probe core(",f"nes_probe core(.ux_direct(1'b{int(key=='momo' or name=='ax256')}),")
    elif name=='unh' and OUT.name=='nes-cart1134':
        tb=tb.replace('nes_probe core(',"nes_probe core(.ux_config(4'd9),")
    elif OUT.name=='nes-cart1129':
        cfg={'air':8,'contra':9,'duck':15}[key]
        p=15+(cfg>>2)
        tb=tb.replace("nes_probe core(",f"nes_probe core(.ux_config(4'd{cfg}),")
    if OUT.name in ('nes-cart1140','nes-cart1141'):
        tb=tb.replace("nes_probe core(", "nes_probe core(.taito_config(2'b00)," if key in ('don','entry','over','endgame') else "nes_probe core(.taito_config(2'b10),")
    if OUT.name=='nes-cart1133':tb=tb.replace("nes_probe core(","nes_probe core(.taito_config(2'b10),")
    if OUT.name=='nes-cart1130':tb=tb.replace("nes_probe core(","nes_probe core(.nr_config(5'b01001),")
    if OUT.name=='nes-cart1127':tb=tb.replace("nes_probe core(","nes_probe core(.nr_config(5'b11001),")
    if OUT.name in ("nes-cart1125","nes-cart1126"):tb=tb.replace("nes_probe core(","nes_probe core(.nr_config(2'b01),")
    tb=tb.replace("nes_probe core(","nes_probe core(.cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),")
    # Instrnew marks the last bus cycle (often a stack access), not SYNC.
    tb=tb.replace("core.core.cpu_ce && core.core.cpu_Instrnew && !paused","core.core.cpu_ce && core.core.cpu.ss_2_back[39:37]==0 && !paused")
    tb=tb.replace("prg[0:262143]",f"prg[0:{2**p-1}]").replace("pattern[0:131071]",f"pattern[0:{2**c-1}]")
    tb=tb.replace("prg[p[17:0]]",f"prg[p[{p-1}:0]]").replace("ca<262144",f"ca<{2**p}").replace("prg[ca[17:0]]",f"prg[ca[{p-1}:0]]")
    tb=tb.replace("pattern[{p[17:4]",f"pattern[{{p[{c-1}:4]").replace("pattern[pa[16:0]]",f"pattern[pa[{c-1}:0]]")
    tb=tb.replace('   $display("FF3 restored','   if($countones(colors)<2)$fatal(1,"blank");\n   $display("Game restored')
    raw=rom(key).read_bytes()
    chr_ram=mmc5_ram or name in ('axd','axu','m7','au256','au','ms','m1','su','sxu','sx','sx16') or key.startswith('jesus') or OUT.name in ('nes-cart1145','nes-cart1147','nes-cart1151') or key in ('dq','cocoron','hokuto','herc','dqj','dqk','twin','duck','argos','air','contra','momo')
    if chr_ram:
        tb=tb.replace(".chr_plane1(plane1),","").replace(".cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),","")
        tb=tb.replace(".CHR_RAM(0)",".CHR_RAM(1),.DEVICE_CHR(1)")
        tb=tb.replace(f'if(!ppu_valid || ppu_rom_data!==pattern[pa[{c-1}:0]])','if($isunknown(pq))')
    if OUT.name=='nes-cart1117' or name in ('mx195u','sh2u','m165','m165x'):
        if name=='mx195u':
            assert tb.count("reader(")==1
            tb=tb.replace("reader(",f"reader(.mx_small(1'b{int(c==17)}),")
        tb=tb.replace('2658','2146').replace('5316','4292').replace('.chr_plane1(plane1),','')
        tb=tb.replace('.CHR_RAM(0)',".CHR_RAM(1),.DEVICE_CHR(1)")
        tb=tb.replace('wire rom_idle;', "wire from_rom; assign ppu_valid=from_rom || (init_done && pa[21:12]==10'h200); wire rom_idle;")
        tb=tb.replace('.ppu_valid(ppu_valid)', '.ppu_valid(from_rom)')
        tb=tb.replace('if(!ppu_valid || ppu_rom_data!==pattern[', "if(!ppu_valid || (pa[21:12]==10'h200 ? $isunknown(pq) : ppu_rom_data!==pattern[").replace(']])$fatal(1,"CHR mismatch',']]))$fatal(1,"CHR mismatch')
    if mmc5_ram:
        tb=tb.replace('2658','2785').replace('5316','5570')
        tb=tb.replace("[21:18]==8","[21:20]==2").replace("[21:18]==4'h8","[21:20]==2")
    if key=='deja':
        tb=tb.replace("[21:18]==8","[21:19]==4").replace("[21:18]==4'h8","[21:19]==4")
    if key=='kirby':
        tb=tb.replace('integer cpu_reads=0,', '''always @(posedge clk) if(!core_reset && !boot_hold && !paused && !sleeping &&
 (core_req!==1'b0 && $isunknown(core_key)))
 $fatal(1,"unknown ROM request ca=%h pa=%h chr=%h hint=%h line=%d dot=%d y=%h flip=%b oam=%h",ca,pa,
 core.core.ppu.sprite_vram_addr,core.game148_hint_physical,core.core.ppu.scanline,core.core.ppu.cycle,
 core.core.ppu.address_gen.temp_y,core.core.ppu.address_gen.flip_y,core.core.ppu.oam_bus);
integer cpu_reads=0,''')
    if OUT.name=='nes-cart1105':
        tb=tb.replace('integer cpu_reads=0,', (TESTS/'cart1105_watch.svh').read_text()+'\ninteger cpu_reads=0,')
        tb=tb.replace('$fatal(1,"CHR mismatch %h",pa);','bad_chr();')
    if key in ('city','friday'):
        tb=tb.replace('reg tracking=0;',"""reg tracking=0;
integer writes=0;
always @(posedge clk) if(tracking && core.core.cart_ce && core.core.prg_write && core.core.prg_addr[15])begin
 if(!cpu_valid || !core.rom_cpu_sample || core.core.prg_din!==(core.core.dbus & prg[ca[14:0]]))
  $fatal(1,"CNROM conflict %h",ca);
 writes++;
end
""").replace('if(cpu_reads<64', 'if(writes<2)$fatal(1,"no bank changes"); $display("BANK checks=%0d",writes); if(cpu_reads<64')
    if exrom:
        tb=tb.replace('2658','2785').replace('5316','5570').replace('.chr_plane1(plane1),','')
        # This board shifts eight checked bytes into the walker itself.
        tb=tb.replace(' nes_probe core(',''' bit push;
 logic [7:0] restore_byte;
 always @(negedge clk)begin
   push=rnw && reply_delay>=2 && reply_delay<=9;
   if(push)restore_byte=get[8*(9-reply_delay)+:8];
 end
 nes_probe core(.state_push(push),.state_byte(restore_byte),''')
        tb=tb.replace('reply_delay=1+(idx%7);','reply_delay=10+(idx%7);')
        tb=tb.replace('.stream_read(get)', '.stream_read(put)')
        tb=tb.replace("[21:18]==8","[21:20]==2").replace("[21:18]==4'h8","[21:20]==2")
        if p==19:
            tb=tb.replace('.cpumem_addr(ca),.cpumem_read(cr),.cpu_sample',".cpumem_addr({ca[24:20],1'b0,ca[18:0]}),.cpumem_read(cr),.cpu_sample")
            tb=tb.replace('ca<524288','ca<1048576')
    record_pins=record_trace or mmc5_ram or key=='deja' or exrom or OUT.name in ('nes-cart1106','nes-cart1107','nes-cart1108','nes-cart1109','nes-cart1110','nes-cart1111','nes-cart1115','nes-cart1116','nes-cart1117','nes-cart1118','nes-cart1122','nes-cart1123','nes-cart1124','nes-cart1125','nes-cart1126','nes-cart1127','nes-cart1128','nes-cart1129','nes-cart1130','nes-cart1131','nes-cart1132','nes-cart1133','nes-cart1134','nes-cart1135','nes-cart1136','nes-cart1137','nes-cart1138','nes-cart1139','nes-cart1140','nes-cart1141','nes-cart1142','nes-cart1143','nes-cart1144','nes-cart1145','nes-cart1146','nes-cart1147','nes-cart1148','nes-cart1149','nes-cart1150','nes-cart1151','nes-cart1159')
    if record_pins:
        pins=(TESTS/'pins1106.svh').read_text()
        if (OUT.name=='nes-cart1137' and name=='paired') or OUT.name=='nes-cart1138':
            # Preserve exact unknown bits in unused OBJ slots. A hex digit
            # can also contain adjacent valid BG attribute bits.
            pins=pins.replace('%d %h %h %h %h','%d %b %h %h %h')
        if chr_ram and key!='dq':
            pins=pins.replace("pr,ppu_valid,","pr,(init_done && pa[21:13]==9'h100),")
            if not mmc5_ram:pins=pins.replace('sample1106={core.scanline','sample1106={core.native_addr_write,pq,core.scanline')
        tb=tb.replace('reg tracking=0;', 'reg tracking=0;\n'+pins)
    if buttons is not None:
        assert 0<=buttons<256
        lo=tb.index(' wire [7:0] buttons=')
        hi=tb.index(';',lo)
        tb=tb[:lo]+f" wire [7:0] buttons=8'h{buttons:02x}"+tb[hi:]
    if pins_only:
        assert 'recording=0;complete=1;' in tb
        tb=tb.replace(' compare_resumed_picture(0);',' wait(complete); $display("PASS pin capture"); $finish;')
    if adapt:tb=adapt(tb)
    with tempfile.TemporaryDirectory(prefix='play1102-') as temp:
        w=Path(temp)
        (w/'tb.sv').write_text(tb)
        (w/'imports.sv').write_text("import regs_savestates::*;")
        (w/'prg.bin').write_bytes(raw[16:16+2**p])
        pattern_offset=1800 if mmc5_ram else 784
        (w/'chr.bin').write_bytes(seed(key)[pattern_offset:pattern_offset+(262144 if large_mmc5 else 65536 if name=='m5d' else (1<<c) if name in ('sxu','sx','sx16') else 8192)] if chr_ram else raw[16+2**p:])
        (w/'slot.hex').write_text(''.join(f'{x:016x}\n' for x, in struct.iter_unpack('<Q',seed(key))))
        def tool(n,*args):
            log_key=key+'-pins' if pins_only and key=='duck' else key
            path=OUT/f'{log_key}-{n}.log'
            with path.open('wb') as fp:
                result=subprocess.run([BIN/(n+'.exe'),*args],cwd=w,stdout=fp,stderr=subprocess.STDOUT,timeout=1800)
            s=path.read_text(errors='replace')
            assert not result.returncode and '** Error' not in s and '** Fatal' not in s,s[-600:]
            return s
        qsf=(board/'board.qsf').read_text()
        tool('vlib','work')
        tool('vcom','-2008',*[board/n for n in re.findall(r'^set_global_assignment -name VHDL_FILE (rtl/\S+)',qsf,re.M)])
        files=re.findall(r'^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)',qsf,re.M)
        files+='cart_nrom.sv nes_probe.sv nes_local_memory.sv nes_native_ciram165.sv nes_checkpoint_memory.sv nes_checkpoint_spi.sv nes_rom_service.sv nes_native_arbiter165.sv nes_rom_physical.sv'.split()
        if exrom:files.append('nes_exrom_voyage1073.sv')
        tool('vlog','-mfcu','-sv','+define+FF3_FITTED',board/files[0],'imports.sv',*[board/n for n in files[1:]],'tb.sv')
        s=tool('vsim','-c','-L','altera_mf_ver','-suppress','3009','ff3_checkpoint_tb','+move_up','-do','onerror {quit -code 1}; run -all; quit -f')
        if boot_only:
            assert '# PASS reset vector and 256 ROM reads' in s
            return
        assert ('# PASS pin capture' if pins_only else '# PASS SAVE STOP cold LOAD') in s
        if extra_output:
            (OUT/(key+'-'+extra_output)).write_bytes((w/extra_output).read_bytes())
        if record_pins:
            pins=(w/'pins.txt').read_bytes()
            assert len(pins.splitlines())>76000
            (OUT/(key+'-pins.txt')).write_bytes(pins)
            if pins_only:return
        words=[int(l,16) for l in (w/'gameplay.hex').read_text().splitlines() if re.fullmatch('[a-fA-F0-9]{16}',l)]
        (OUT/(key+'-gameplay.bin')).write_bytes(struct.pack(f'<{len(seed(key))//8}Q' if large_mmc5 or name in ('sxu','sx','sx16','m5j','fk','cool','m5f') else '<9953Q' if name=='m5d' else '<2785Q' if exrom or mmc5_ram else '<2146Q' if OUT.name=='nes-cart1117' or name in ('mx195u','sh2u','m165','m165x') else '<2658Q',*words))

if __name__=='__main__':
    for key in sys.argv[1:] or ['adv','usa','cap','kirby','moai','dq']:run(key)
