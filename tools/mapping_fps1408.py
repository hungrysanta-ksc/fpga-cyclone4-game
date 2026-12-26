# SPDX-License-Identifier: MIT
"""Check live mapper outputs from representative writes, without an SD or ROM."""
from play_fps1408 import OUT
from loader_cart1102 import run
TESTS={
'fk':('fk02','',"""
 wr('ha001,'hac);cpu('h6000,'h3c0000);cpu('h5000,'h3c3000);
 wr('h8000,6);wr('h8001,26);cpu('h8000,26*8192);
 wr('h8000,2);wr('h8001,7);pattern('h1000,'h201c00,1);
 wr('h8001,8);pattern('h1000,'h202000,0);
 wr('h8001,255);pattern('h1000,'h23fc00,0);
"""),
'm5j':('m5j03',".mw_small(1'b0),.render(1'b0),.line(9'd0),.dot(9'd0),","""
 wr('h5100,1);wr('h5115,'hb4);wr('h5117,'hbe);
 cpu('h8000,52*8192);cpu('ha200,53*8192+512);cpu('hfffc,64*8192-4);
 wr('h5113,0);cpu('h6000,'h3c0000);wr('h5113,4);cpu('h6000,'h3c2000);
 pattern('h1fff,'h201fff,1);
"""),
'b153':('jp02','',"""
 cpu('hfffc,'h3fffc);wr('h8000,1);cpu('hfffc,'h7fffc);
 wr('h8008,10);cpu('h8000,'h68000);wr('h8006,1);wr('h8000,0);cpu('h8000,'h68000);
 wr('h8006,0);cpu('h8000,'h28000);wr('h800d,32);cpu('h7000,'h3c1000);
 pattern('h1fff,'h201fff,1);
"""),
'm5a':('m5a01',".sprite_window(1'b1),.tall_sprites(1'b0),.restore_bank(1'b0),.ppu_fetch(1'b0),","""
 wr('h5100,3);wr('h5114,'hba);wr('h5115,'h93);wr('h5116,'hbe);wr('h5117,63);
 cpu('h8000,58*8192);cpu('ha200,19*8192+512);cpu('hfffc,64*8192-4);
 wr('h5101,3);wr('h5130,1);wr('h5120,30);pattern(0,'h200000+286*1024,0);
""")}
def check(name):
    folder,ports,body=TESTS[name]
    tb="""module map_tb;
 reg clk=0,reset=1,w=0;
 reg [15:0] a=0;reg [7:0] d=0;reg [13:0] p=0;
 wire [24:0] prg;wire [21:0] pat;wire allow,ca;
 always #5 clk=~clk;
 cart_top dut(@PORTS@
 .clk(clk),.reset(reset),.ce(1'b1),.cpu_ce(1'b0),.paused(1'b0),.flags(64'd0),
 .prg_ain(a),.prg_din(d),.prg_write(w),.prg_read(!w),.prg_aout(prg),.prg_allow(allow),
 .prg_mask(21'hfffff),.chr_mask(20'hfffff),.chr_ain_orig(p),.chr_read(1'b1),.chr_aout(pat),.chr_allow(ca),
 .SaveStateBus_Din(64'd0),.SaveStateBus_load(1'b0),.SaveStateBus_wren(1'b0),.SaveStateBus_rst(1'b0),
 .Savestate_MAPRAMactive(1'b0),.Savestate_MAPRAMWrEn(1'b0),.game158_preview_write(1'b0));
 task automatic wr(input [15:0] addr,input [7:0] v);
   a=addr;d=v;w=1;@(negedge clk);w=0;@(negedge clk);
 endtask
 task automatic cpu(input [15:0] addr,input [24:0] refaddr);
   a=addr;#1;if(allow!==1 || prg!==refaddr)$fatal(1,"CPU %h got %h allow %b want %h",addr,prg,allow,refaddr);@(negedge clk);
 endtask
 task automatic pattern(input [13:0] addr,input [21:0] refaddr,input bit ram);
   p=addr;#1;if(ca!==ram || pat!==refaddr)$fatal(1,"PPU %h got %h allow %b want %h",addr,pat,ca,refaddr);@(negedge clk);
 endtask
 initial begin
 repeat(3)@(negedge clk);reset=0;@(negedge clk);
 @BODY@
 $display("PASS mapper PRG and CHR");$finish;
 end
endmodule""".replace('@PORTS@',ports).replace('@BODY@',body)
    board=OUT/folder/name
    files='cart_nrom'+(' nes_exrom_voyage1073' if name=='m5a' else '')
    if name=='fk':
        tb=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(board/'cart_nrom.sv').read_text()+'\n'+tb
        files=''
    run('map-'+name,board,'map_tb',tb,files,OUT=OUT)
