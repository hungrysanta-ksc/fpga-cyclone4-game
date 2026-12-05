// Test the physical bank decoder before enabling a larger board in the loader.
module exrom1085_tb;
 reg clk=0,reset=1,wr=0,scan=0,loading=0,restore=0,large_sprites=0;
 reg [9:0] lane=0;
 reg [1:0] word_id=0;
 reg [63:0] words[1:3];
 reg [15:0] cpu=0;
 reg [7:0] data=0;
 reg [13:0] ppu=0;
 wire [7:0] state_byte;
 wire [19:0] chr,hint;
 wire [19:0] set_b_chr;
 wire [17:0] small_chr;
 nes_exrom_voyage1073 #(.LARGE_CHR(1)) dut(
   .clk(clk),.reset(reset),.cpu_tick(wr),.cpu_read(1'b0),.cpu_write(wr),.cpu(cpu),.data(data),
   .state_bank_write(loading),.state_regs(scan),.state_active(1'b0),.state_store(1'b0),
   .state_load(restore),.state_address(lane),.state_reg(word_id),.state_word(words[word_id]),
   .state_data(data),.state_byte(state_byte),.ppu_fetch(1'b0),.sprite_window(1'b0),
   .tall_sprites(large_sprites),.ppu(ppu),.preview(ppu),.chr(chr),.predicted_chr(hint));
 nes_exrom_voyage1073 legacy(
   .clk(clk),.reset(reset),.cpu_tick(wr),.cpu_read(1'b0),.cpu_write(wr),.cpu(cpu),.data(data),
   .state_bank_write(1'b0),.state_regs(1'b0),.state_active(1'b0),.state_store(1'b0),
   .state_load(1'b0),.state_address(10'b0),.state_reg(2'b0),.state_word(64'b0),
   .state_data(8'b0),.ppu_fetch(1'b0),.sprite_window(1'b0),
   .tall_sprites(large_sprites),.ppu(ppu),.preview(ppu),.chr(small_chr));
 // End-of-frame samples do not say which sprite window was active. Drive
 // a separate in-frame background lookup to measure both possibilities.
 reg frame_event=0;
 nes_exrom_voyage1073 #(.LARGE_CHR(1)) background(
   .clk(clk),.reset(reset),.cpu_tick(wr),.cpu_read(1'b0),.cpu_write(wr),.cpu(cpu),.data(data),
   .state_bank_write(1'b0),.state_regs(1'b0),.state_active(1'b0),.state_store(1'b0),
   .state_load(1'b0),.state_address(10'b0),.state_reg(2'd0),
   .state_word(64'd0),.state_data(8'b0),
   .ppu_fetch(frame_event),.sprite_window(1'b0),.tall_sprites(1'b1),
   .ppu(frame_event ? 14'h2000 : ppu),.preview(ppu),.chr(set_b_chr));
 task tick; #2;clk=1;#2;clk=0;#1;endtask
 task write_reg(input int address,value);
   cpu=address;data=value;wr=1;tick();wr=0;
 endtask
 task check_pages;
   for(int i=0;i<12;i++)begin
     large_sprites=i>=8;ppu=((i&7)<<10)|'h321;#1;
     if(chr!==(((i&3)<<18)|(i<<10)|'h321) || chr!==hint)$fatal(1,"bank %d got %h",i,chr);
   end
 endtask
 int k,a,v,t,fd,count=0,above=0,writes=0,mismatch=0,other=0;
 string path;
 initial begin
   tick();reset=0;
   if(!$value$plusargs("trace=%s",path))$fatal;
   fd=$fopen(path,"r");if(!fd)$fatal;
   while($fscanf(fd,"%h %h %h %h",k,a,v,t)==4)begin
     if(k==0 && a>='h5100 && a<='h5130)begin write_reg(a,v);writes++;end
     if(k==2)begin
       ppu=a;#1;count++;
       if(chr!==v)begin
         mismatch++;
         frame_event=1;repeat(5)tick();frame_event=0;#1;
         if(set_b_chr===v)other++;
       end
       if(chr!==hint || chr[17:0]!==small_chr)$fatal(1,"preview or low bits");
       if(v>='h40000)above++;
     end
   end
   $fclose(fd);
   if(count!=28800 || writes==0)$fatal;
   $display("TRACE writes=%0d setA=%0d onlyB=%0d unmatched=%0d above=%0d",writes,count-mismatch,other,mismatch-other,above);
   if(mismatch!=other)$fatal(1,"mapped page outside both sets");
   reset=1;tick();reset=0;
   write_reg('h5101,3);
   for(int i=0;i<12;i++)begin write_reg('h5130,i);write_reg('h5120+i,i);end
   write_reg('h5130,2);
   check_pages();
   scan=1;
   for(int r=1;r<=3;r++)for(int j=0;j<8;j++)begin
     word_id=r;lane=j;#1;words[r][8*j+:8]=state_byte;
   end
   scan=0;reset=1;tick();reset=0;
   loading=1;
   for(int r=1;r<=2;r++)for(int j=0;j<8;j++)begin
     word_id=r;lane=j;data=words[r][8*j+:8];tick();
   end
   loading=0;restore=1;word_id=3;tick();restore=0;
   check_pages();
   write_reg('h5120,'h22);large_sprites=0;ppu=0;#1;
   if(chr!==20'h88800)$fatal(1,"restored upper latch");
   for(int i=0;i<4;i++)begin
     write_reg('h5101,i);write_reg('h5130,1);write_reg('h5127,'hff);
     ppu='h1fff;#1;
     if(chr!==(20'hfffff >> (i==3)))$fatal(1,"mode %d got %h",i,chr);
   end
   $display("PASS MMC5 per-register upper bits, preview, modes, snapshot and restore");$finish;
 end
endmodule
