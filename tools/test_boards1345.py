# SPDX-License-Identifier: MIT
"""MMC5 transition, checkpoint and transport checks on the fitted RTL."""
import sys,shutil,struct
from test_cart1102 import seed
from prepare_boards1345 import OUT,TREE
from play_boards1345 import GAMES,CARTS,SCENES,ORIGINAL,rom,payload
from test_cart1102 import run
from test_boards1311 import change
from test_cart1112 import display
import loader_cart1102 as spi


def play(root,key,legacy=False,boot=False):
    game=SCENES[key]
    old,crc=GAMES[game]
    small=int(game=='castle')
    board=old if legacy else TREE
    folder=root/'legacy' if legacy else root/'cold' if boot else root
    if legacy or boot:
        shutil.copytree(ORIGINAL[game] if legacy else root/TREE,folder/board,dirs_exist_ok=True)
    def adapt(tb):
        if not legacy:
            tb=change(tb,'nes_probe core(',f"nes_probe core(.mz_small(1'b{small}),")
        # A live CPU slot already fetched the current opcode. Use the next fetch
        # from the legacy board and check both address and opcode.
        fetch="e0548a" if small else "dcd74c"
        tb=change(tb,'resume_fetch[0][23:8]!==checkpoint[1][15:0]',"resume_fetch[0][23:0]!==24'h"+fetch)
        tb=change(tb,'reg tracking=0;',f"""reg tracking=0;
 always @(posedge clk)if(!reset && !boot_hold)begin
  if(sleeping && core_req)$fatal(1,"ROM issued during save/load");
  if(core_req && !(core_key<{1<<CARTS[old][1]} || (core_key>='h200000 && core_key<{'%d'%(0x200000+(1<<CARTS[old][2]))})))
    $fatal(1,"ROM outside selected cartridge %h",core_key);
 end""")
        if not boot:return tb
        vector=(1<<CARTS[old][1])-4
        tb=change(tb,'reg tracking=0;',f"""reg tracking=0;
 bit vec_lo,vec_hi;
 always @(posedge clk)if(tracking && core.rom_cpu_sample)begin
  if(ca=={vector})vec_lo<=1;
  if(ca=={vector+1} && vec_lo)vec_hi<=1;
 end""")
        return tb[:tb.index(' $readmemh("slot.hex",checkpoint);')]+"""
 repeat(8)@(negedge clk);reset=0;
 wait(init_done);repeat(4)@(negedge clk);boot_hold=0;tracking=1;
 wait(cpu_reads>=256);
 if(!vec_hi || loads || restored)$fatal(1,"invalid reset capture");
 $display("PASS reset vector and 256 ROM reads");$finish;
end
initial begin repeat(360000)@(posedge clk);$fatal(1,"no ROM reads");end
endmodule"""
    run(key,OUT=folder,GAMES={key:(board,crc)},CARTS={board:CARTS[old]},seed=payload,rom=lambda _:rom(game),
        buttons=16 if small else 0,adapt=adapt,exrom=True,boot_only=boot)
    if not boot:display(key,OUT=folder,name=board,edition=1345)
    print('PASS',folder.name,key,'boot' if boot else 'scene',flush=True)


def turn(key):
    state=seed(key,OUT=OUT/'capture',mmc5_ram=True)
    state[20]&=~8
    regs=(OUT/'capture'/(key+'.regs')).read_bytes()
    upper,last=struct.unpack('<IB',regs[-5:])
    state[270:272]=bytes([regs[6],regs[7]&3])
    state[272:284]=regs[32:44]
    state[284:288]=bytes([regs[261],regs[262],last*2+(regs[1]&3)*4+(regs[4]&3)*16+(regs[48]&3)*64,regs[259]])
    struct.pack_into('<Q',state,288,(upper<<32)|(0x3fff<<12)|((regs[260]>>7)<<1))
    return state


def combat(root,key):
    run(key,OUT=root,CARTS={TREE:CARTS['m5z']},GAMES={key:(TREE,GAMES['zrev'][1])},seed=turn,
        rom=lambda _:rom('zrev'),adapt=lambda tb:change(tb,'nes_probe core(', "nes_probe core(.mz_small(1'b0),"),
        exrom=True,buttons=0,pins_only=True)
    display(key,OUT=root,name=TREE,edition=1345)


def checkpoint(root,key):
    board=root/TREE
    tb=(spi.TESTS/'ff3_spi_tb.sv').read_text().split(' initial if(LINK)')[0]
    tb+=(spi.TESTS/'cart1102_spi.svh').read_text()
    tb=tb.replace('2657','2784').replace('2658','2785').replace('2659','2786')
    tb=tb.replace(' nes_checkpoint_spi #',''' wire state_push;
 wire [7:0] state_byte;
 always @(posedge clk)if(state_push)stream_write<={state_byte,stream_write[63:8]};
 nes_checkpoint_spi #''')
    spi.run('checkpoint',board,'ff3_spi_tb',tb,'nes_checkpoint_spi nes_run_observer134',OUT=root,scene=key)
    for tool in ('vlib','vlog','vsim'):
        (root/f'checkpoint-{tool}.log').replace(root/f'{key}-checkpoint-{tool}.log')


def boot(root,name):
    small=name=='ex5s'
    size,prg,ident,arg=(0x60000,0x40000,'9c',70) if small else (0x100000,0x80000,'b7',66)
    bus=(spi.TESTS/'namco1099_loader.sv').read_text()
    tb=bus[:bus.index(' nes_rom_spi_check')].replace("8'h92","8'h"+ident).replace('[20:0]', '[21:0]')
    tb+="""
 bit nes=0;
 always #23 nes=!nes;
 wire mem_ready,immutable,writing;
 wire [31:0] epoch;
 wire local_reset=reset || !running;
 nes_spi_boot top(.clk(nes),.mem_clk(clk),.reset(reset),.source_local_reset207(local_reset),
  .read_reset(local_reset),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.spi_miso(miso),
  .load_ready(ready),.loaded(loaded),.run_enable(running),.loaded_bytes(count),
  .boot_fault(failed),.spi_fault(spi_failed),.boot_error(error),
  .source_ready204(mem_ready),.source_rom204(immutable),.source_write204(writing),.source_epoch204(epoch),
  .rom_request(1'b0),.rom_address(22'b0),.psram_oe(oe),.psram_data(psram_data));
 wire check_fault_wire=top.check_fault;
 bit capture,owned,send,retire;
 bit [15:0] gen;
 wire fault,lease,permit;
 nes_capture_lease201 view(.clk(nes),.reset(local_reset),.stop(!running),.capture_begin(capture),
  .frame_owned(owned),.geometry_valid(owned),.frame_generation(gen),.export_release(send),.export_error(4'b0),
  .source_ready(mem_ready),.source_is_rom(immutable),.source_writing(writing),.live_epoch(epoch),
  .reader_drained(1'b1),.retire_commit(retire),.retire_generation(gen),
  .lease_valid(lease),.retire_permitted(permit),.fault(fault));
"""
    tb+=bus[bus.index(' byte rx'):bus.index(' int prg,n,seen;')].replace('|| check_fault','|| check_fault_wire')
    tb+="""
 localparam int N=SIZE_VALUE,P=PRG_VALUE;
 always @(posedge clk)if(!reset && top.check_response)begin
   int a,c,expected;
   a=top.check_address;
   c=a-P;
   expected=a<P ? a : 'h200000+ (c & ~15)+((c & 7)<<1)+((c>>3)&1);
   if(top.boot.check_pins!==expected[21:0] || top.check_response_address!==a[21:0])
     $fatal(1,"read mapping %h %h %h",a,top.boot.check_pins,expected);
 end
 task automatic frame;
  @(negedge nes);capture=1;
  @(negedge nes);capture=0;owned=1;gen++;
  @(negedge nes);send=1;
  @(negedge nes);send=0;owned=0;
   if(fault!==0 || lease!==1 || permit!==1)$fatal(1,"capture blocked");
   retire=1;@(negedge nes);retire=0;
   if(lease!==0 || fault!==0)$fatal(1,"retire");
 endtask
 initial begin
  for(int k=0;k<256;k++)if(k!=66 && k!=67 && k!=70 && k!=71)begin
    restart();packet('h60,0,k);
    if(!spi_failed || running || top.control.mz_bound)$fatal(1,"bad BEGIN %h",k);
  end
  for(int fast=0;fast<=1;fast++)begin
   restart();packet('h60,0,MODE_ARG+fast);packet('h60,0,(MODE_ARG^4)+fast);
   if(!spi_failed || top.mz_small!==(N=='h60000))$fatal(1,"rebind");
   restart();packet('h65,0,0);if(rx[1]!==8'hd3)$fatal(1,"family");
   packet('h60,0,MODE_ARG+fast);
   if(top.mz_small!==(N=='h60000))$fatal(1,"selector");
   // Skip the middle writes, then issue the last real write and checked read.
   if(!fast)begin
    @(negedge clk);top.boot.loader.loaded_bytes=N-1;top.boot.loader.low_full=1;
    packet('h61,N-1,'h5a);#1000;
   end
   packet('h62,N,0);
   if(!fast)begin
    status(2,N);packet('h66,0,0);readback(0);
    for(int a=P-1;a<=P+16;a++)begin
     @(negedge clk);top.control.check_next=a;readback(a);
    end
    @(negedge clk);top.control.check_next=N-1;
    readback(N-1);packet('h69,N,0);
   end
   status('h82,N);
   if(mem_ready!==0)$fatal(1,"early");
   repeat(2)begin
    packet('h63,N,0);status('h86,N);
    repeat(16)@(negedge nes);
    $display("START fast=%d bytes=%h ready=%b write=%b epoch=%h",fast,count,mem_ready,writing,epoch);
    if(mem_ready!==1'b1 || immutable!==1'b1 || writing!==1'b0 || epoch!==1)$fatal(1,"lifetime");
    frame();frame();
    packet('h64,N,1);status('h82,N);
    if(mem_ready!==0 || lease!==0 || fault!==0)$fatal(1,"STOP");
   end
   packet('h63,N,0);status('h86,N);
   force top.loaded_bytes=N-1;
   #1;if(mem_ready!==0)$fatal(1,"partial");
   release top.loaded_bytes;
   repeat(16)@(negedge nes);
   if(mem_ready!==1'b1)$fatal(1,"recovery");
   packet('h64,N,0);status(2,N);
   if(mem_ready!==0 || lease!==0)$fatal(1,"exit");
  end
  $display("PASS 1345 debug and fast boot, capture, retire, retained restart, wrong length, STOP");
  $finish;
 end
endmodule
"""
    files='nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi nes_domain_reset124 nes_source_epoch207 nes_spi_boot nes_capture_lease201'
    tb=tb.replace('SIZE_VALUE',str(size)).replace('PRG_VALUE',str(prg)).replace('MODE_ARG',str(arg))
    spi.run('boot-'+name,root/TREE,'namco1099_loader',tb,files,OUT=root)


def registers(root,name):
    small=name=='ex5s'
    tb=(spi.TESTS/'cart1113_tb.sv').read_text()
    tb=change(tb,' cart_top dut(',f""" localparam bit SMALL={int(small)};
 wire [21:0] hint;
 cart_top dut(.prg_mask(SMALL ? 21'h3ffff:21'h7ffff),.chr_mask(SMALL ? 20'h1ffff:20'h7ffff),
 .game148_hint_physical(hint),""")
    tb=change(tb,"prg!=='h3ffff","prg!==(SMALL ? 'h3ffff : 'h7ffff)")
    tb=change(tb,"if(ok)$fatal(1,\"RAM exposed\");","""if(ok!==!SMALL)$fatal(1,"RAM policy");
  for(int prot=0;prot<16;prot++)begin
    write_reg('h5102,prot>>2);write_reg('h5103,prot&3);
    for(int k=0;k<=1;k++)begin
     addr=k ? 'h8000 : 'h6000;wr=1;#1;
     if(ok!==(!SMALL && prot==9))$fatal(1,"write policy %h",prot);
     wr=0;#1;
     if(ok!==!SMALL || prg!==(SMALL ? 'h3fffff : 'h3c0000))$fatal(1,"RAM decode %h",prg);
    end
  end
  write_reg('h5100,1);write_reg('h5115,'hb2);addr='h8000;#1;
  if(!ok || prg!==(SMALL ? 'h24000 : 'h64000))$fatal(1,"PRG wrap %h",prg);
  write_reg('h5101,3);write_reg('h5130,1);write_reg('h5120,'h23);write_reg('h5128,'h23);
  ppu='h155;tick();
  if(chr!==(SMALL ? 'h208d55 : 'h248d55) || hint!==chr)$fatal(1,"CHR %h hint %h",chr,hint);""")
    tb=change(tb,'and no WRAM','PRG, CHR prediction and WRAM protection')
    spi.run('registers-'+name,root/TREE,'ex5s_tb',tb,'nes_exrom_voyage1073 cart_nrom',OUT=root)


def full_load(root,name):
    small=int(name=="ex5s")
    # Keep the production write pulse widths. Verify address, chip and lane
    # independently of the readback mux over every byte of the new shape.
    tb="""`timescale 1ns/1ps
module full_load_tb;
 bit clk,reset=1,begin_load,valid,end_load;
 bit [7:0] data;
 wire [21:0] count;
 wire [21:0] address;
 wire [15:0] pins;
 wire fault,ready,loaded,ce1,ce2,we,oe,hi,lo,drive;
 nes_rom_loader dut(.mem_clk(clk),.reset(reset),.commands_blocked(1'b0),
  .short_prg(1'bSMALL),.load_chr32(1'b0),
  .load_begin(begin_load),.load_valid(valid),.load_end(end_load),.load_data(data),
  .start(1'b0),.stop(1'b0),.load_ready(ready),.loaded(loaded),.loaded_bytes(count),
  .fault(fault),.load_address(address),.load_pin_data(pins),.load_drive(drive),
  .load_1ce(ce1),.load_2ce(ce2),.load_we(we),.load_oe(oe),.load_bhe(hi),.load_ble(lo));
 task tick;#2.976;clk=1;#2.976;clk=0;endtask
 int cycles,strobe,p,off;
 initial begin
  repeat(4)tick();reset=0;repeat(8)tick();begin_load=1;tick();begin_load=0;
  repeat(5)tick();
  for(int i=0;i<163840;i++)begin
   if(ready!==1 || count!==i || fault)$fatal(1,"not ready %h",i);
   off=i-32768;
   p=i<32768 ? i : 'h200000+(off & ~15)+((off&7)<<1)+((off>>3)&1);
   data=i^(i>>8)^(i>>16);valid=1;tick();valid=0;
   strobe=0;cycles=0;
   while(count==i && cycles<160)begin
    if(!we)begin
     strobe++;
     if({drive,oe,ce1,ce2,hi,lo}!=={2'b11,p[1],~p[1],p[0],~p[0]} ||
        address!==(p>>2) || pins!=={data,data})$fatal(1,"pin %h",i);
    end
    tick();cycles++;
   end
   if(fault || strobe!=64 || count!==i+1)$fatal(1,"write %h %d",i,strobe);
  end
  end_load=1;tick();end_load=0;repeat(5)tick();
  if(loaded!==1 || fault || count!==163840)$fatal(1,"end");
  $display("PASS 163840 writes, address chip lane data and 64 clocks");$finish;
 end
endmodule"""
    tb=tb.replace('163840',str(393216 if small else 1048576)).replace('32768',str(262144 if small else 524288))
    tb=tb.replace('SMALL',str(small))
    spi.run('full-load-'+name,root/TREE,'full_load_tb',tb,'nes_rom_loader',OUT=root,timeout=1200)


def epoch(root):
    tb="""`timescale 1ns/1ps
module epoch_tb;
 bit clk,rst,go;
 nes_source_epoch207 dut(.mem_clk(clk),.nes_clk(clk),.reset(rst),.local_reset(rst),.load_begin(go),
  .load_valid(1'b0),.loaded(1'b1),.run_enable(1'b1),.loader_fault(1'b0),.short_prg(1'b0),.loaded_bytes(22'h100000));
 task tick;#5;clk=1;#5;clk=0;endtask
 initial begin
  rst=1;tick();rst=0;
  dut.serial=32'hfffffffd;go=1;
  tick();if(dut.serial!=='hfffffffe || dut.at_limit || dut.exhausted)$fatal(1,"near");
  tick();if(dut.serial!=='hffffffff || !dut.at_limit || dut.exhausted)$fatal(1,"last");
  tick();if(dut.serial!=='hffffffff || !dut.exhausted)$fatal(1,"wrap");
  go=0;repeat(12)tick();if(dut.source_ready!==0)$fatal(1,"admit");
  rst=1;tick();rst=0;go=1;tick();go=0;repeat(12)tick();
  if(dut.exhausted || dut.at_limit || dut.serial!==1 || dut.source_ready!==1)$fatal(1,"reset");
  $display("PASS serial exhaustion and reset");$finish;
 end
endmodule"""
    spi.run('epoch',root/TREE,'epoch_tb',tb,'nes_domain_reset124 nes_source_epoch207',OUT=root)




if __name__=='__main__':
    root=OUT/sys.argv[1]
    errors=[]
    for key in sys.argv[2:]:
        try:
            if key=='cold':
                for k in SCENES:play(root,k,boot=True)
            elif key in ('boot','registers'):
                for name in ('ex5s','m5z'):
                    (boot if key=='boot' else registers)(root,name)
            elif key=='epoch':epoch(root)
            elif key=='writes':
                for name in ('ex5s','m5z'):full_load(root,name)
            elif key=='stairs':
                import test_cart1114 as ref
                ref.OUT=OUT/'stairs'
                run(key,OUT=root,CARTS={TREE:CARTS['ex5s']},GAMES={key:(TREE,GAMES['castle'][1])},
                    seed=lambda _:ref.scene('castle'),rom=lambda _:rom('castle'),
                    adapt=lambda tb:change(tb,'nes_probe core(',"nes_probe core(.mz_small(1'b1),"),
                    exrom=True,buttons=16,pins_only=True)
                display(key,OUT=root,name=TREE,edition=1345)
            elif key=='checkpoint':
                for k in SCENES:checkpoint(root,k)
            elif key.startswith('n'):combat(root,key)
            elif key.startswith('old-'):play(root,key[4:],legacy=True)
            else:play(root,key)
        except Exception:
            import traceback
            traceback.print_exc()
            errors.append(key)
    if errors:raise SystemExit(str(errors))
