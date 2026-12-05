// SPDX-License-Identifier: MIT
// Two 256+128 KiB cartridge layouts. Each fitted board selects one decoder.
module nes_cart1086 #(parameter integer MAPPER=10)(
 input wire state_write,input wire [9:0] state_reg,input wire [2:0] state_lane,
 input wire [63:0] state_word,output wire [7:0] state_byte,
 input wire clk, reset, ce, write_cpu, preview_write, ppu_read,
 input wire [15:0] cpu, input wire [7:0] data,
 input wire [13:0] ppu, lookahead,
 output wire [19:0] prg, output wire [17:0] chr, predicted_chr,
 output wire nt_page, irq
);
 reg [3:0] program_bank;
 reg [23:0] pages;
 reg [1:0] latch;
 reg horizontal;
 wire [31:0] state={1'b0,horizontal,latch,pages,program_bank};
 assign state_byte=(state_reg==32 && !state_lane[2]) ? state[8*state_lane[1:0]+:8] : 0;
 wire [3:0] page=cpu[15:12];
 wire [1:0] write_index=MAPPER==10 ? cpu[13:12]+2'd1 : cpu[1:0];
 wire write_chr=MAPPER==10 ? page>=11 && page<=14 : cpu[15] && cpu[13];
 wire [5:0] write_value=MAPPER==10 ? {1'b0,data[4:0]} : data[5:0];
 wire trigger=ppu_read && !ppu[13] && (ppu[11:3]==9'h1fb || ppu[11:3]==9'h1fd);
 always @(posedge clk) begin
   if(reset)begin
     program_bank<=0;horizontal<=0;latch<=2'b11;
     pages<=MAPPER==10 ? 24'd0 : {6'd3,6'd2,6'd1,6'd0};
   end else if(state_write && state_reg==32)begin
     {horizontal,latch,pages,program_bank}<=state_word[30:0];
   end else begin
     if(ce && write_cpu)begin
       if(write_chr)pages[6*write_index+:6]<=write_value;
       if(MAPPER==10)begin
         if(page==10)program_bank<=data[3:0];
         if(page==15)horizontal<=data[0];
       end else if(cpu[15] && !cpu[13])program_bank<={cpu[14],data[2:0]};
     end
     // The triggering read sees the previous page. Commit at its sampling edge.
     if(MAPPER==10 && trigger)latch[ppu[12]]<=ppu[5];
   end
 end
 wire [1:0] current=MAPPER==10 ? {ppu[12],latch[ppu[12]]} : ppu[12:11];
 wire select_next=(trigger && ppu[12]==lookahead[12]) ? ppu[5] : latch[lookahead[12]];
 wire [1:0] future=MAPPER==10 ? {lookahead[12],select_next} : lookahead[12:11];
 wire [5:0] live_page=pages[6*current+:6];
 wire [5:0] next_page=(preview_write && write_chr && write_index==future) ?
                     write_value : pages[6*future+:6];
 assign prg={2'd0,cpu[14] ? (MAPPER==10 ? 4'hf : 4'd0) : program_bank,cpu[13:0]};
 assign chr=MAPPER==10 ? {1'b0,live_page[4:0],ppu[11:0]} : {1'b0,live_page,ppu[10:0]};
 assign predicted_chr=MAPPER==10 ? {1'b0,next_page[4:0],lookahead[11:0]} :
                                  {1'b0,next_page,lookahead[10:0]};
 assign nt_page=MAPPER==10 && horizontal ? ppu[11] : ppu[10];
 assign irq=1'b0;
endmodule
