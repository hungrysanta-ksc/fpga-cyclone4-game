// SPDX-License-Identifier: MIT
// Fixed 128 KiB PRG and CHR ROM geometry. This profile has no cartridge RAM,
// battery or voice samples. The selection is constant throughout a RUN.
module jh1424(
 input wire irem, checkpoint, state_write, input wire [9:0] state_reg,
 input wire [2:0] state_lane, input wire [63:0] state_word,
 output wire [7:0] state_byte,
 input wire clk, reset, ce, write_cpu, preview_write,
 input wire [15:0] cpu, input wire [7:0] data,
 input wire [13:0] ppu, lookahead,
 output wire [19:0] prg, output wire [17:0] chr, predicted_chr,
 output wire nt_page, irq
);
 reg [3:0] p0,p1,p2;
 reg [6:0] pages[0:7];
 reg [1:0] mirror,width_sel;
 reg [15:0] reload,counter;
 reg enabled,pending;

 wire [3:0] bank=cpu[14:13]==3 ? 4'hf : cpu[14:13]==2 ? p2 : cpu[13] ? p1 : p0;
 assign prg={3'd0,bank,cpu[12:0]};
 assign nt_page=mirror[1] ? mirror[0] : mirror[0] ? ppu[10] : ppu[11];
 assign irq=pending;

 // JF boards decode only A15..12, A1 and A0. PRG high nibble writes
 // have no physical address lines in this geometry. H3001 decodes all bits.
 wire [5:0] jport={cpu[15:12],cpu[1:0]};
 wire chr_port=irem ? (cpu[15:3]==13'h1600) : (cpu[15:13]==5 || cpu[15:13]==6);
 wire [2:0] index=irem ? cpu[2:0] : {~cpu[13],cpu[12],cpu[1]};
 wire low_write=irem || !cpu[0];
 wire high_write=irem || cpu[0];
 wire [2:0] upper=irem ? data[6:4] : data[2:0];
 wire [6:0] ahead=pages[checkpoint ? state_lane : lookahead[12:10]];
 wire forward_write=preview_write && chr_port && index==lookahead[12:10];
 assign predicted_chr={1'b0,forward_write && high_write ? upper : ahead[6:4],
                       forward_write && low_write ? data[3:0] : ahead[3:0],lookahead[9:0]};
 assign chr={1'b0,pages[ppu[12:10]],ppu[9:0]};

 // The stopped checkpoint reuses the PPU predictor's register read port.
 wire [63:0] control={14'd0,pending,enabled,counter,reload,width_sel,mirror,p2,p1,p0};
 assign state_byte=state_reg==32 ? control[8*state_lane+:8] :
                   state_reg==33 ? {1'b0,ahead} : 8'd0;

 // Both decrement once per CPU cycle. JF holds the unused upper nibbles
 // and continues counting after zero. H3001 is a full-width one shot.
 wire [15:0] mask={ {4{width_sel==0}}, {4{!width_sel[1]}}, {4{width_sel!=3}}, 4'hf };
 wire [15:0] down=counter-16'd1;
 integer i;
 always @(posedge clk)begin
   if(reset)begin
     p0<=0;p1<={3'b0,irem};p2<=irem ? 14 : 0;mirror<=0;
     for(i=0;i<8;i=i+1)pages[i]<=0;
     reload<=0;counter<=0;width_sel<=0;enabled<=0;pending<=0;
   end else if(state_write && state_reg==32)begin
     {pending,enabled,counter,reload,width_sel,mirror,p2,p1,p0}<=state_word[49:0];
   end else if(state_write && state_reg==33)begin
     for(i=0;i<8;i=i+1)pages[i]<=state_word[8*i+:7];
   end else if(ce)begin
     if(enabled)begin
       counter<=(counter & ~mask) | (down & mask);
       if((counter & mask)==1)begin pending<=1;if(irem)enabled<=0;end
     end
     if(write_cpu)begin
       if(chr_port)begin
         if(low_write)pages[index][3:0]<=data[3:0];
         if(high_write)pages[index][6:4]<=upper;
       end
       if(irem)case(cpu)
         16'h8000:p0<=data[3:0];
         16'ha000:p1<=data[3:0];
         16'hc000:p2<=data[3:0];
         16'h9001:mirror<={1'b0,!data[7]};
         16'h9003:begin pending<=0;enabled<=data[7];end
         16'h9004:begin pending<=0;counter<=reload;end
         16'h9005:reload[15:8]<=data;
         16'h9006:reload[7:0]<=data;
       endcase
       else case(jport)
         6'h20:p0<=data[3:0];
         6'h22:p1<=data[3:0];
         6'h24:p2<=data[3:0];
         6'h38,6'h39,6'h3a,6'h3b:reload[4*cpu[1:0]+:4]<=data[3:0];
         6'h3c:begin pending<=0;counter<=reload;end
         6'h3d:begin
           pending<=0;enabled<=data[0];
           width_sel<=data[3] ? 3 : data[2] ? 2 : {1'b0,data[1]};
         end
         6'h3e:mirror<=data[1:0];
       endcase
     end
   end
 end
endmodule
