// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module gun1460;
 reg clk=0,reset=1,wr=0,tall=0;
 reg sample_tall=0,fetch=0,sprite=0;
 reg [15:0] cpu=0;
 reg [13:0] ppu=0;
 reg [7:0] data=0;
 wire [24:0] prg;
 wire [21:0] chr;
 wire allow;
 wire mz_ext=0,mz_small=1,elrom=1;
 always #5 clk=!clk;
 cart_top dut(.clk(clk),.ce(1'b1),.cpu_ce(1'b1),.paused(1'b0),.reset(reset),
  .restore_bank(1'b0),.ppu_fetch(fetch),.sprite_window(sprite),.tall_sprites(sample_tall),
  .game148_hint_logic(14'b0),.prg_ain(cpu),.prg_din(data),.prg_write(wr),.prg_read(!wr),
  .prg_aout(prg),.prg_allow(allow),.chr_ain_orig(ppu),.chr_aout(chr),.chr_read(fetch),.chr_write(1'b0),
  @MASKS@
  .SaveStateBus_Adr(10'b0),.SaveStateBus_load(1'b0),.SaveStateBus_wren(1'b0),
  .Savestate_MAPRAMactive(1'b0),.Savestate_MAPRAMWrEn(1'b0));
 integer f,kind,a,v,w=0,p=0,c=0,alternate=0,live=0,diff=0,line_no,max_line=-1,visible=0;
 bit current_ok,other_ok;
 initial begin
  repeat(4) @(negedge clk);
  reset=0;
  f=$fopen("pins.txt","r");
  while($fscanf(f,"%x %x %x",kind,a,v)==3)begin
   cpu=a;data=v;ppu=a;wr=(kind==0);
   fetch=(kind>=4 && kind<=6);sprite=(kind==5);
   sample_tall=tall;
   #2;
   case(kind)
    0:w++;
    1:begin
     if(!allow || prg!==v)$fatal(1,"PRG %d %h got %h want %h",p,a,prg,v);
     p++;
    end
    2:begin
     // Mesen updates its CHR mapping on bank writes / PPU fetches,
     // not on every PPUCTRL write. Compare the entire 8-page set as
     // a unit and report which snapshots require the other context.
     if(!a)begin current_ok=1;other_ok=1;end
     current_ok &= chr===('h200000|v);
     sample_tall=!tall; #1;
     other_ok &= chr===('h200000|v);
     if(a=='h1c00 && !current_ok)begin
      if(!other_ok)$fatal(1,"unmatched CHR set %d",c/8);
      $display("alternate PPU context at frame %0d",c/8+3);
      alternate++;
     end
     c++;
    end
    3:tall=v[5];
    4,5:begin
     line_no=(a>>16)-1;
     if(line_no>=8 && line_no<232)visible++;
     if(chr!==('h200000|v))begin
      if(diff<10)$display("mismatch live %d frame %d addr %h got %h want %h tall=%b sprite=%b in_frame=%b",live,c/8+3,a,chr,v,tall,sprite,dut.in_frame);
      if(line_no>max_line)max_line=line_no;
      if(line_no>=1 || c/8+3!=1518)$fatal(1,"unexpected difference line %0d",line_no);
      diff++;
     end
     live++;
    end
    6:begin end
    7:repeat(3)@(negedge clk);
    default:$fatal(1,"trace");
   endcase
   @(negedge clk);
  end
  if(w<10000 || p<9500 || c!=2398*8)$fatal(1,"short replay");
  $display("pattern samples=%0d different=%0d",live,diff);
  if(live<82000 || visible<75000 || diff!=86)$fatal(1,"live pattern reads");
  if(alternate!=10)$fatal(1,"review PPU context changes %d",alternate);
  $display("PASS writes=%0d PRG=%0d CHR=%0d alternate_sets=%0d live=%0d visible=%0d outside_diff=%0d last_diff_line=%0d",w,p,c,alternate,live,visible,diff,max_line);
  $finish;
 end
endmodule
