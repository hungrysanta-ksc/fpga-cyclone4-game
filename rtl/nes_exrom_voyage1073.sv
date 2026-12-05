// SPDX-License-Identifier: MIT
// PPU and CPU register extension for the 256 KiB CHR ROM / two 8 KiB
// PRG RAM ExROM board. The parent mapper supplies the PRG address pins.
module nes_exrom_voyage1073 #(parameter bit LARGE_CHR=0, SCANLINE_IRQ=0) (
 input wire clk, reset, cpu_tick, cpu_read, cpu_write,
 input wire [15:0] cpu, input wire [7:0] data,
 input wire state_bank_write, state_regs, state_active, state_store, state_load,
 input wire [9:0] state_address, input wire [1:0] state_reg,
 input wire [63:0] state_word, input wire [7:0] state_data,
 output wire [7:0] state_byte, state_q,
 input wire ppu_fetch, sprite_window, tall_sprites,
 input wire [13:0] ppu, preview,
 output logic [(LARGE_CHR ? 19 : 17):0] chr, predicted_chr, output wire hint_valid,
 output wire attr_override, output wire [7:0] attr_data,
 output wire cpu_override, output wire [7:0] cpu_data,
 output reg low_window_work, output reg in_frame, output wire irq
);
 reg [1:0] chr_mode, ex_mode, idle;
 reg [7:0] chr_bank[0:11];
 // Each $512x register latches its own pair. $5130 alone must never
 // change a page previously selected in either sprite or BG set.
 reg [1:0] chr_upper;
 reg [23:0] bank_upper;
 reg last_set_b;
 reg [7:0] factor_a, factor_b;
 wire [15:0] product = factor_a * factor_b;
 wire nt = ppu[13:12] == 2'b10;
 wire nt_tile = nt && ppu[9:6] != 4'hf;
 reg [13:0] last_addr;
 reg [1:0] nt_run;
 reg frame_pending;
 reg [7:0] irq_target, line_count;
 reg irq_enabled, irq_pending;
 wire nmi_vector=cpu_tick && cpu_read && cpu[15:1]==15'h7ffd;
 wire line_edge=ppu_fetch && nt_run==3;
 assign irq=SCANLINE_IRQ && irq_enabled && irq_pending;
 reg [9:0] tile_cell;
 reg [7:0] metadata, cpu_exram;
 (* ramstyle="M9K" *) reg [7:0] exram[0:1023];
 // ExRAM can drive a background pattern fetch before the game writes that cell.
 // Define the configuration-time M9K image; checkpoint and live writes still own the ports.
 initial begin
   for (int cell_index=0; cell_index<1024; cell_index++) exram[cell_index]=8'h00;
 end
 wire ex_select = cpu[15:10] == 6'h17;
 wire [9:0] ex_address = state_active ? state_address : cpu[9:0];
 wire [31:0] saved_fetch={frame_pending,in_frame,idle,nt_run,last_addr,tile_cell,irq_enabled,irq_pending};
 wire [31:0] saved_config={irq_target,chr_upper,ex_mode,chr_mode,last_set_b,low_window_work,factor_b,factor_a};
 wire [31:0] state_tail=state_reg==2 ? saved_config :
                        (!state_address[2] ? saved_fetch : {line_count,bank_upper});
 wire read_bank_state=state_regs && (state_reg==1 || (state_reg==2 && !state_address[2]));
 assign state_q=cpu_exram;
 always @(posedge clk) begin
   if(!reset && state_active && state_store) exram[ex_address]<=state_data;
   else if (!reset && !state_active && cpu_tick && cpu_write && ex_select && ex_mode != 3)
     exram[ex_address] <= (ex_mode==2 || in_frame) ? data : 8'd0;
   cpu_exram <= exram[ex_address];
   metadata <= exram[tile_cell];
 end
 wire write_cpu_reg=cpu_tick && cpu_write;
 wire bank_byte=state_reg==1 || (state_reg==2 && !state_address[2]);
 wire [3:0] wr_index=state_bank_write ? {state_reg==2,state_address[2:0]} : cpu[3:0];
 wire [7:0] wr_byte=state_bank_write ? state_data : data;
 always @(posedge clk) begin
   if(reset || !LARGE_CHR) begin
     chr_upper<=0;
     bank_upper<=0;
   end else if(state_load && state_reg==3) begin
     bank_upper<=state_word[55:32];
   end else if(state_bank_write) begin
     if(state_reg==2 && state_address[2:0]==6) chr_upper<=state_data[7:6];
   end else if(write_cpu_reg) begin
     if(cpu==16'h5130) chr_upper<=data[1:0];
     if(cpu>=16'h5120 && cpu<=16'h512b) bank_upper[2*cpu[3:0]+:2]<=chr_upper;
   end
 end
 always @(posedge clk) begin
   if(reset) begin
     chr_mode<=0; ex_mode<=0; low_window_work<=0; last_set_b<=0;
     factor_a<=0; factor_b<=0;
     for(int i=0;i<12;i++) chr_bank[i]<=0;
   end else begin
     if((state_bank_write && bank_byte) ||
        (write_cpu_reg && cpu>=16'h5120 && cpu<=16'h512b)) chr_bank[wr_index]<=wr_byte;
     if(state_bank_write && state_reg==2)case(state_address[2:0])
       4:factor_a<=state_data;
       5:factor_b<=state_data;
       6:{ex_mode,chr_mode,last_set_b,low_window_work}<=state_data[5:0];
     endcase
     else if(write_cpu_reg)case(cpu)
       16'h5101:chr_mode<=data[1:0];
       16'h5104:ex_mode<=data[1:0];
       16'h5113:low_window_work<=data[2];
       16'h5205:factor_a<=data;
       16'h5206:factor_b<=data;
       default:if(cpu>=16'h5120 && cpu<=16'h512b)last_set_b<=cpu[3];
     endcase
   end
 end
 always @(posedge clk) begin
   // The first read after the three equal NT reads clocks the line counter.
   // Disabling delivery masks the pin only. A status read samples then clears.
   if(reset || !SCANLINE_IRQ) begin
     irq_target<=0; irq_enabled<=0; irq_pending<=0; line_count<=0;
   end else if(state_load && state_reg==3) begin
     {irq_enabled,irq_pending}<=state_word[1:0];
     line_count<=state_word[63:56];
   end else if(state_bank_write) begin
     if(state_reg==2 && state_address[2:0]==7) irq_target<=state_data;
   end else begin
     if(write_cpu_reg && cpu==16'h5203) irq_target<=data;
     if(write_cpu_reg && cpu==16'h5204) irq_enabled<=data[7];
     if(nmi_vector) begin line_count<=0; irq_pending<=0; end
     else begin
       if(cpu_tick && cpu_read && cpu==16'h5204) irq_pending<=0;
       if(line_edge) begin
         if(!in_frame && !frame_pending) line_count<=0;
         else begin
           line_count<=line_count+8'd1;
           if(line_count+8'd1==irq_target) irq_pending<=1;
         end
       end
     end
   end
 end
 always @(posedge clk) begin
   if (reset || nmi_vector) begin
     in_frame<=0; idle<=0; nt_run<=0; frame_pending<=0;
     last_addr<=14'h3fff; tile_cell<=0;
   end else if(state_load && state_reg==3)begin
     {frame_pending,in_frame,idle,nt_run,last_addr,tile_cell}<=state_word[31:2];
   end else if(ppu_fetch) begin
     idle<=3;
     if(nt_tile && !sprite_window) tile_cell<=ppu[9:0];
     if(frame_pending && nt_tile) begin in_frame<=1; frame_pending<=0; end
     if(nt_run==3 && !in_frame && !frame_pending) frame_pending<=1;
     if(!nt) nt_run<=0;
     else if(ppu!=last_addr) nt_run<=1;
     else if(nt_run!=3) nt_run<=nt_run+1'b1;
     last_addr<=ppu;
   end else if(cpu_tick && idle!=0) begin
     idle<=idle-1'b1;
     if(idle==1) begin in_frame<=0; nt_run<=0; frame_pending<=0; end
   end
 end
 wire extended_bg = in_frame && !sprite_window && ex_mode==1;
 wire set_b = tall_sprites && (in_frame ? !sprite_window : last_set_b);
 // A nametable read leaves the CHR decoder available for the next pattern.
 // While paused, its same byte selector serializes the saved CHR registers.
 wire [13:0] lookup=ppu[13] ? preview : ppu;
 wire [2:0] bank_mask=3'b111 >> chr_mode;
 wire [2:0] page=lookup[12:10] | bank_mask;
 wire [3:0] bank_index=read_bank_state ? {state_reg==2,state_address[2:0]} :
                       (set_b ? {2'b10,page[1:0]} : {1'b0,page});
 wire [9:0] bank={bank_upper[2*bank_index+:2],chr_bank[bank_index]};
 assign state_byte=read_bank_state ? bank[7:0] : state_tail[8*state_address[1:0]+:8];
 logic [19:0] physical;
 always_comb begin
   case(chr_mode)
     0:physical={bank[6:0],lookup[12:0]};
     1:physical={bank[7:0],lookup[11:0]};
     2:physical={bank[8:0],lookup[10:0]};
     3:physical={bank,lookup[9:0]};
   endcase
   if(extended_bg)physical={chr_upper,metadata[5:0],lookup[11:0]};
   chr=physical[$bits(chr)-1:0];
   predicted_chr=extended_bg ? {chr[$bits(chr)-1:12],preview[11:0]} :
                               {chr[$bits(chr)-1:10],preview[9:0]};
 end
 assign hint_valid=extended_bg || ppu[13] || ppu[12:10]==preview[12:10];
 assign attr_override=extended_bg && nt && !nt_tile;
 assign attr_data={4{metadata[7:6]}};
 assign cpu_override=(ex_select && ex_mode[1]) || cpu==16'h5204 ||
                     cpu==16'h5205 || cpu==16'h5206;
 assign cpu_data=ex_select ? cpu_exram : cpu==16'h5204 ? {irq_pending,in_frame,6'd0} :
                 cpu==16'h5205 ? product[7:0] : product[15:8];
endmodule
